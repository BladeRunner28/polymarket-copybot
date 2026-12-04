#!/usr/bin/env python3
"""What is left of the fill-confirmed book once the $100 tier is removed?

The 2026-12-04 instrument read says the whole provable loss is the $100 clip (23 legs, -$810) and
that the class without it is +1.0%. This script asks the follow-up question the ranking needs:
inside the residual, which vertical/band cells survive (a) their own top-3 legs and (b) a
market-clustered CI that excludes zero? A cell that cannot do both is not a candidate, and this
script prints it as such rather than leaving it to be read off a point estimate.

Basis (identical to scripts/profit-path-research.py -- do not diverge):
  cost   = PaperTrade.simulatedPositionSize   (dollars at risk)
  pnl    = realizedPnl, status IN ('closed','resolved')  (TR-15 OR), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome)
  clock  = entry vintage (openedAt)
  CI     = market-clustered bootstrap (resample markets, 2000 draws, seed fixed)

Read-only. Writes data/profit-residual.json.
"""
from __future__ import annotations

import collections
import json
import os
import random
import re
import sqlite3

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "profit-residual.json")
SEED = 20261204
DRAWS = 2000

BASE = """
WITH legs AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, openedAt, resolvedAt
  FROM PaperTrade
  WHERE isDemo=0 AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1
"""

QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
# Copied verbatim from scripts/profit-path-research.py (canonical union set, 2026-11-29). Do not fork.
SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
          "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
          "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
          "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
          "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
          "bel", "sui", "aut", "pol", "tur", "gre"}
APPROVAL_TS = 1794422460000  # 2026-11-11T18:41:00Z -- the $100-cap approval instant
V75_TS = 1796321100000       # 2026-12-03T18:05:00Z -- RuleSet v75 ($25 clip + 168h TTR skip)


def vertical(market_id: str) -> str:
    m = re.match(r"^([a-z0-9]+)", (market_id or "").lower())
    tok = m.group(1) if m else "?"
    if tok in QUESTION:
        return "question"
    if tok in ESPORTS:
        return "esports"
    if tok in SPORTS:
        return "sports"
    return "other"


def band(p):
    if p is None:
        return "?"
    for lo, hi in ((0.0, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)):
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "?"


def load():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(BASE)]
    con.close()
    for r in rows:
        r["vert"] = vertical(r["marketId"])
        r["band"] = band(r["entryPrice"])
        r["clip100"] = (r["simulatedPositionSize"] or 0) >= 90
    return rows


def cell(rows, label):
    n = len(rows)
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    out = {
        "cell": label,
        "n": n,
        "markets": len({r["marketId"] for r in rows}),
        "cost": round(cost, 2),
        "pnl": round(pnl, 2),
        "roi_pct": round(100 * pnl / cost, 1) if cost else None,
    }
    order = sorted(rows, key=lambda r: -(r["realizedPnl"] or 0))
    for k in (3, 5):
        rest = order[k:]
        c2 = sum(r["simulatedPositionSize"] or 0 for r in rest)
        p2 = sum(r["realizedPnl"] or 0 for r in rest)
        out[f"ex_top{k}"] = round(100 * p2 / c2, 1) if c2 else None
        out[f"top{k}_pnl"] = round(sum(r["realizedPnl"] or 0 for r in order[:k]), 2)
    wins = sum(1 for r in rows if (r["realizedPnl"] or 0) > 0)
    out["win_pct"] = round(100 * wins / n, 1) if n else None
    return out


def clustered_ci(rows, draws=DRAWS, seed=SEED):
    """Resample MARKETS, not legs: legs on one market are one bet."""
    if not rows:
        return None
    by_mkt = collections.defaultdict(list)
    for r in rows:
        by_mkt[r["marketId"]].append(r)
    keys = list(by_mkt)
    rnd = random.Random(seed)
    idx = []
    for _ in range(draws):
        sample = [by_mkt[rnd.choice(keys)] for _ in keys]
        cost = sum(x["simulatedPositionSize"] or 0 for g in sample for x in g)
        pnl = sum(x["realizedPnl"] or 0 for g in sample for x in g)
        if cost:
            idx.append(100 * pnl / cost)
    idx.sort()
    lo = idx[int(0.025 * len(idx))]
    hi = idx[int(0.975 * len(idx)) - 1]
    return [round(lo, 1), round(hi, 1)]


def main():
    rows = load()
    filled = [r for r in rows if r["fillStatus"] == "filled"]
    resid = [r for r in filled if not r["clip100"]]
    clipped = [r for r in filled if r["clip100"]]
    res: dict = {"basis": {
        "settled_deduped": len(rows),
        "filled": len(filled),
        "filled_ex100": len(resid),
        "filled_100": len(clipped),
        "approval_ts": APPROVAL_TS,
        "source": "prisma/dev.db PaperTrade; cost=simulatedPositionSize; dedupe first leg per bot|wallet|market|outcome",
    }}

    res["headline"] = {
        "filled_all": cell(filled, "filled"),
        "filled_ex100": cell(resid, "filled ex-$100"),
        "filled_100": cell(clipped, "filled $100"),
    }
    res["headline"]["filled_all"]["ci95"] = clustered_ci(filled)
    res["headline"]["filled_ex100"]["ci95"] = clustered_ci(resid)

    # vertical cells inside the residual -- each with its own tail and CI
    res["residual_by_vertical"] = []
    for v in ("question", "esports", "sports", "other"):
        sub = [r for r in resid if r["vert"] == v]
        c = cell(sub, f"ex100:{v}")
        c["ci95"] = clustered_ci(sub)
        res["residual_by_vertical"].append(c)

    # band cells inside the residual
    res["residual_by_band"] = []
    for b in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
        sub = [r for r in resid if r["band"] == b]
        c = cell(sub, f"ex100:{b}")
        c["ci95"] = clustered_ci(sub)
        res["residual_by_band"].append(c)

    # where the $100 tier's loss actually sits
    res["clip100_by_band"] = []
    for b in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
        sub = [r for r in clipped if r["band"] == b]
        if sub:
            res["clip100_by_band"].append(cell(sub, f"100:{b}"))

    # the sub-0.10 band decomposed: is the band finding the clip finding?
    sub010 = [r for r in filled if r["band"] == "0.00-0.10"]
    res["sub010_decomp"] = {
        "total": cell(sub010, "sub010"),
        "clip100": cell([r for r in sub010 if r["clip100"]], "sub010:$100"),
        "rest": cell([r for r in sub010 if not r["clip100"]], "sub010:non-$100"),
    }

    # post-approval $100 forward sample (item 3 refutation clock)
    post = [r for r in clipped if r["openedAt"] >= APPROVAL_TS]
    res["item3_forward"] = {
        "legs": len(post),
        "filled": len([r for r in post if r["fillStatus"] == "filled"]),
        "filled_cost": round(sum(r["simulatedPositionSize"] or 0 for r in post), 2),
        "filled_pnl": round(sum(r["realizedPnl"] or 0 for r in post), 2),
        "wins": sum(1 for r in post if (r["realizedPnl"] or 0) > 0),
        "newest_open": max((r["openedAt"] for r in post), default=None),
        "n_after_v75": len([r for r in post if r["openedAt"] > V75_TS]),
    }

    # the ranking question: does ANY residual cell clear a positive, powered, tail-robust bar?
    survivors = []
    for c in res["residual_by_vertical"] + res["residual_by_band"]:
        powered = c["n"] >= 50
        tail_ok = c["ex_top5"] is not None and c["ex_top5"] > 0
        ci_ok = c["ci95"] is not None and c["ci95"][0] > 0
        if powered and tail_ok and ci_ok:
            survivors.append(c["cell"])
    res["survivors"] = {
        "bar": "n>=50 AND ex-top5 ROI>0 AND clustered CI low>0",
        "passing": survivors,
        "verdict": "NONE" if not survivors else "EXISTS",
    }

    with open(OUT, "w") as f:
        json.dump(res, f, indent=2)

    def pr(c):
        ci = c.get("ci95")
        ci_s = f"[{ci[0]:+.1f},{ci[1]:+.1f}]" if ci else "        --     "
        return (f"{c['cell']:<16} n={c['n']:>4} mkts={c['markets']:>4} cost=${c['cost']:>9,.0f} "
                f"pnl=${c['pnl']:>9,.2f} roi={str(c['roi_pct']):>7}% win={str(c['win_pct']):>5}% "
                f"ex5={str(c['ex_top5']):>7}% CI{ci_s}")

    print(f"settled deduped {len(rows)}  filled {len(filled)}  ex-$100 {len(resid)}  $100 {len(clipped)}")
    print("\n=== HEADLINE ===")
    for k in ("filled_all", "filled_ex100", "filled_100"):
        print(pr(res["headline"][k]))
    print("\n=== RESIDUAL (ex-$100) BY VERTICAL ===")
    for c in res["residual_by_vertical"]:
        print(pr(c))
    print("\n=== RESIDUAL (ex-$100) BY BAND ===")
    for c in res["residual_by_band"]:
        print(pr(c))
    print("\n=== $100 TIER BY BAND ===")
    for c in res["clip100_by_band"]:
        print(pr(c))
    print("\n=== SUB-0.10 DECOMPOSITION ===")
    for k in ("total", "clip100", "rest"):
        print(pr(res["sub010_decomp"][k]))
    print("\n=== ITEM 3 FORWARD CLOCK ($100, entry >= approval) ===")
    print("  " + json.dumps(res["item3_forward"]))
    print("\n=== SURVIVORS ===")
    print("  bar: " + res["survivors"]["bar"])
    print("  passing: " + (", ".join(res["survivors"]["passing"]) or "NONE"))
    print(f"\nartifact -> {OUT}")


if __name__ == "__main__":
    main()
