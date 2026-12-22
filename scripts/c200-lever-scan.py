#!/usr/bin/env python3
"""c200-lever-scan — rank every filled-cell we can measure and say which ones would MOVE the lane.

The gap this closes (2026-12-22): the daily tuning/profit jobs test whichever lever was already on
the agenda, so "no lever on any axis" was a statement about the agenda, not about the book. This
scans the filled book along every dimension the DB actually carries, ranks cells by how far their
outcome excess sits from zero (market-clustered bootstrap CI), and keeps a ledger of the nulls.

READ-ONLY. Writes data/c200-lever-scan.json (latest) and appends to data/c200-lever-ledger.jsonl.
It never writes a RuleSet and never raises an approval ask: the caller decides. A cell is a
CANDIDATE when n >= 30, |excess| >= 5pp, and the 90% clustered CI excludes zero.
"""
from __future__ import annotations

import json
import random
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "prisma" / "dev.db"
OUT = ROOT / "data" / "c200-lever-scan.json"
LEDGER = ROOT / "data" / "c200-lever-ledger.jsonl"

MIN_N = 30
MIN_EXCESS = 0.05
CLUSTER_DRAWS = 400


def band(px: float) -> str:
    if px < 0.20:
        return "<0.20"
    if px < 0.40:
        return "0.20-0.40"
    if px < 0.60:
        return "0.40-0.60"
    if px < 0.80:
        return "0.60-0.80"
    return "0.80+"


def score_bucket(cs) -> str:
    if cs is None:
        return "noscore"
    if cs < 60:
        return "<60"
    if cs < 70:
        return "60-70"
    if cs < 80:
        return "70-80"
    return "80+"


def bootstrap_ci(rows, draws=CLUSTER_DRAWS, seed=7):
    """Cluster bootstrap over marketId: the legs of one market are not independent draws."""
    rng = random.Random(seed)
    by_mkt = {}
    for m, e in rows:
        by_mkt.setdefault(m, []).append(e)
    keys = list(by_mkt)
    if not keys:
        return (None, None)
    means = []
    for _ in range(draws):
        picked = [by_mkt[rng.choice(keys)] for _ in keys]
        flat = [e for c in picked for e in c]
        means.append(sum(flat) / len(flat))
    means.sort()
    lo = means[int(0.05 * draws)]
    hi = means[int(0.95 * draws) - 1]
    return (lo, hi)


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    rows = cur.execute(
        """
        SELECT PT.marketId, PT.entryPrice, PT.simulatedPositionSize, PT.realizedPnl,
               DJ.copyScore, COALESCE(OT.marketCategory,'unknown')
        FROM PaperTrade PT
        JOIN DecisionJournal DJ ON DJ.id = PT.decisionJournalId
        LEFT JOIN ObservedTrade OT ON OT.id = DJ.observedTradeId
        WHERE PT.botId='BANKROLL_200' AND PT.isDemo=0
          AND PT.status IN ('closed','resolved') AND PT.fillStatus='filled'
        """
    ).fetchall()

    legs = []
    for mkt, px, size, pnl, cs, cat in rows:
        if px is None:
            continue
        legs.append({"mkt": mkt, "px": px, "size": size or 0.0, "pnl": pnl or 0.0,
                     "win": 1.0 if (pnl or 0) > 0 else 0.0, "excess": (1.0 if (pnl or 0) > 0 else 0.0) - px,
                     "band": band(px), "score": score_bucket(cs), "cat": cat})

    cells = {}
    for leg in legs:
        for dim, key in (("band", leg["band"]), ("band_x_score", f"{leg['band']} | {leg['score']}"),
                         ("band_x_cat", f"{leg['band']} | {leg['cat']}")):
            cells.setdefault((dim, key), []).append(leg)

    out = []
    for (dim, key), ls in cells.items():
        if len(ls) < MIN_N:
            continue
        n = len(ls)
        ex = sum(x["excess"] for x in ls) / n
        cost = sum(x["size"] for x in ls) or 1.0
        pnl = sum(x["pnl"] for x in ls)
        lo, hi = bootstrap_ci([(x["mkt"], x["excess"]) for x in ls])
        out.append({
            "dim": dim, "cell": key, "n": n,
            "win_pct": round(100 * sum(x["win"] for x in ls) / n, 1),
            "mean_price": round(sum(x["px"] for x in ls) / n, 4),
            "excess_pp": round(100 * ex, 2),
            "excess_ci90_pp": [round(100 * lo, 2) if lo is not None else None,
                               round(100 * hi, 2) if hi is not None else None],
            "pnl": round(pnl, 2), "roi_pct": round(100 * pnl / cost, 1),
        })
    out.sort(key=lambda c: -abs(c["excess_pp"]))
    candidates = [c for c in out if abs(c["excess_pp"]) >= 100 * MIN_EXCESS
                  and c["excess_ci90_pp"][0] is not None
                  and (c["excess_ci90_pp"][1] < 0 or c["excess_ci90_pp"][0] > 0)]

    doc = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "population": {"legs": len(legs), "basis": "C-200 filled, isDemo=0, closed|resolved"},
        "thresholds": {"min_n": MIN_N, "min_abs_excess_pp": 100 * MIN_EXCESS,
                       "ci": "90%% cluster bootstrap over marketId, %d draws" % CLUSTER_DRAWS},
        "cells_scanned": len(out),
        "candidates": candidates,
        "ranked": out[:40],
        "note": ("a CANDIDATE here is a hypothesis with a measured excess and a CI excluding zero. "
                 "It is not a lever: the forward read is what decides. Nulls are kept in the ledger."),
    }
    OUT.write_text(json.dumps(doc, indent=1))
    with LEDGER.open("a") as fh:
        fh.write(json.dumps({"at": doc["generatedAt"], "legs": len(legs),
                             "cells": len(out),
                             "candidates": [{k: c[k] for k in ("dim", "cell", "n", "excess_pp", "excess_ci90_pp")}
                                            for c in candidates]}) + "\n")

    print("[basis EXIT: win = realizedPnl>0 on C-200 filled closed|resolved legs, isDemo=0]")
    print(f"C-200 lever scan — {len(legs)} filled legs, {len(out)} cells (n>={MIN_N})")
    print(f"candidates (|excess|>={100*MIN_EXCESS:.0f}pp, CI90 excludes 0): {len(candidates)}")
    for c in candidates[:12]:
        print(f"  {c['dim']:<12} {c['cell']:<28} n={c['n']:<4} win={c['win_pct']:<5} px={c['mean_price']:<7}"
              f" excess={c['excess_pp']:+6.2f}pp CI{c['excess_ci90_pp']} pnl={c['pnl']:>9} ROI={c['roi_pct']}%")
    print("\ntop |excess| cells overall:")
    for c in out[:8]:
        print(f"  {c['dim']:<12} {c['cell']:<28} n={c['n']:<4} excess={c['excess_pp']:+6.2f}pp CI{c['excess_ci90_pp']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
