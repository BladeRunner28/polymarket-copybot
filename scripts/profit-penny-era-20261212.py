#!/usr/bin/env python3
"""Does the v62 longshot sizing (c200LongshotBandFactor 2.5 -> 3.5) still sit on an edge?

v62 (2026-10-12) raised the sub-0.20 size factor on the claim "<0.20 is the only
significantly positive band: excess +18.73pp, z=+6.38". On 2026-12-12 that claim was
re-measured at +7.20pp lifetime / -1.74pp over 30d (STANDARD), and the FILL-CONFIRMED
sub-0.10 cell printed -71.6% (n=23). An independent population study (Tradytics,
2026-12-01: 34,308 Polymarket finance markets, 10.9M taker fills) reports takers at
1-5c recover $0.26 per $1.00 and 6-10c $0.59. So: is the band we SIZED UP still a band
we should be buying, and are we still buying it?

Basis (identical to scripts/profit-path-research.py, so the two agree):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS AT RISK, not notional)
  pnl    = realizedPnl, status IN ('closed','resolved'), isDemo=0  (TR-15 OR)
  dedupe = first leg per (botId, walletAddress, marketId, outcome)
  clock  = entry vintage (openedAt) vs the RuleSet.createdAt of v62 / v75
  CI     = market-clustered bootstrap (resample markets, 2,000 draws)

Read-only. Writes data/profit-penny-era.json. Changes no rule.
"""
from __future__ import annotations

import collections
import json
import os
import random
import sqlite3

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "profit-penny-era.json")

V62_MS = 1791804021072   # 2026-10-12 11:20:21 UTC, RuleSet v62 createdAt
V75_MS = 1796321133253   # 2026-12-03 18:05:33 UTC, RuleSet v75 createdAt

BASE = """
WITH legs AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, openedAt, closedAt, resolvedAt
  FROM PaperTrade
  WHERE isDemo=0 AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1
"""


def load():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(BASE)]
    con.close()
    return rows


def stats(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    wins = [r["realizedPnl"] for r in rows if (r["realizedPnl"] or 0) > 0]
    losses = [r["realizedPnl"] for r in rows if (r["realizedPnl"] or 0) <= 0]
    return {
        "n": n,
        "markets": len({r["marketId"] for r in rows}),
        "cost": round(cost, 2),
        "pnl": round(pnl, 2),
        "roi_pct": round(100.0 * pnl / cost, 1) if cost else None,
        "win_pct": round(100.0 * len(wins) / n, 1),
        "mean_clip": round(cost / n, 2),
        "mean_entry": round(sum(r["entryPrice"] or 0 for r in rows) / n, 4),
        "avg_win": round(sum(wins) / len(wins), 2) if wins else None,
        "avg_loss": round(sum(losses) / len(losses), 2) if losses else None,
    }


def cluster_ci(rows, iters=2000, seed=7):
    by_market = collections.defaultdict(list)
    for r in rows:
        by_market[r["marketId"]].append(r)
    keys = list(by_market)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        cost = pnl = 0.0
        for k in pick:
            for r in by_market[k]:
                cost += r["simulatedPositionSize"] or 0
                pnl += r["realizedPnl"] or 0
        if cost:
            out.append(100.0 * pnl / cost)
    out.sort()
    if not out:
        return None
    return [round(out[int(0.025 * len(out))], 1), round(out[int(0.975 * len(out))], 1)]


def band(p):
    if p is None:
        return "?"
    if p < 0.05:
        return "0.00-0.05"
    if p < 0.10:
        return "0.05-0.10"
    if p < 0.20:
        return "0.10-0.20"
    if p < 0.40:
        return "0.20-0.40"
    if p < 0.60:
        return "0.40-0.60"
    return "0.60+"


def era(opened_ms):
    if opened_ms is None:
        return "?"
    if opened_ms < V62_MS:
        return "pre-v62"
    if opened_ms < V75_MS:
        return "v62-v74"
    return "v75+"


def main():
    rows = load()
    art = {"basis": __doc__.split("Basis")[1].split("Read-only")[0].strip(),
           "n_all": len(rows), "v62_ms": V62_MS, "v75_ms": V75_MS,
           "bands": {}, "penny_fill_status": {}, "lanes": {}}

    print(f"settled deduped legs: {len(rows)}")
    # Lane B (2026-12-12): the census caught `win=` in section 4 printed with no basis token.
    # Every win rate in this file is the EXIT sign -- realizedPnl > 0 on a closed/resolved leg --
    # so ONE banner names the whole file and cannot drift from the arithmetic below it.
    print(f"[basis EXIT: win% = share of legs with realizedPnl > 0 (TR-15 OR: closed|resolved, "
          f"isDemo=0); cost = simulatedPositionSize; clock = openedAt entry vintage; "
          f"level = one deduped leg. This is an EXIT read, not a settlement call]")

    # ---- 1. the band, by era, all lanes -------------------------------------------------
    print("\n=== LONG SHOT BAND BY ERA (all lanes, booked PnL basis) ===")
    print(f"{'band':10s} {'era':8s} {'n':>5s} {'cost':>8s} {'pnl':>8s} {'roi%':>7s} "
          f"{'win%':>6s} {'clip':>6s} {'mean_px':>7s}  CI")
    for b in ("0.00-0.05", "0.05-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60+"):
        for e in ("pre-v62", "v62-v74", "v75+"):
            sub = [r for r in rows if band(r["entryPrice"]) == b and era(r["openedAt"]) == e]
            if len(sub) < 8:
                if sub:
                    s = stats(sub)
                    print(f"{b:10s} {e:8s} {s['n']:5d} {s['cost']:8.0f} {s['pnl']:8.0f} "
                          f"{s['roi_pct'] if s['roi_pct'] is not None else 0:7.1f} "
                          f"   n<8, no CI")
                continue
            s = stats(sub)
            ci = cluster_ci(sub)
            art["bands"].setdefault(b, {})[e] = {**s, "ci95": ci}
            print(f"{b:10s} {e:8s} {s['n']:5d} {s['cost']:8.0f} {s['pnl']:8.0f} "
                  f"{s['roi_pct']:7.1f} {s['win_pct']:6.1f} {s['mean_clip']:6.0f} "
                  f"{s['mean_entry']:7.3f}  {ci}")

    # ---- 2. did the x3.5 factor actually size the band up? ------------------------------
    print("\n=== CLIP DISTRIBUTION IN sub-0.20, pre-v62 vs after (did the factor bite?) ===")
    for e in ("pre-v62", "v62-v74", "v75+"):
        sub = [r for r in rows if (r["entryPrice"] or 1) < 0.20 and era(r["openedAt"]) == e]
        if not sub:
            continue
        clips = sorted(r["simulatedPositionSize"] or 0 for r in sub)
        s = stats(sub)
        print(f"  {e:8s} n={s['n']:5d} mean_clip=${s['mean_clip']:5.2f} "
              f"p50=${clips[len(clips)//2]:.2f} p90=${clips[int(0.9*len(clips))]:.2f} "
              f"max=${clips[-1]:.2f}  roi={s['roi_pct']}%")

    # ---- 3. is the PENNY cell filled at all after the gate? -----------------------------
    print("\n=== sub-0.10 LEGS by fill status and era (a gate that does not gate?) ===")
    for b in ("0.00-0.05", "0.05-0.10"):
        for e in ("pre-v62", "v62-v74", "v75+"):
            sub = [r for r in rows if band(r["entryPrice"]) == b and era(r["openedAt"]) == e]
            if not sub:
                continue
            by = collections.Counter(r["fillStatus"] or "null" for r in sub)
            filled = [r for r in sub if r["fillStatus"] == "filled"]
            s_all, s_f = stats(sub), stats(filled) if filled else {"n": 0}
            art["penny_fill_status"][f"{b}|{e}"] = {
                "n": len(sub), "by_fill": dict(by), "all": s_all, "filled": s_f}
            print(f"  {b:10s} {e:8s} n={len(sub):4d} " +
                  " ".join(f"{k}={v}" for k, v in sorted(by.items())) +
                  (f"  filled_roi={s_f['roi_pct']}% cost=${s_f['cost']:.0f}" if filled else ""))

    # ---- 4. the same split per lane ----------------------------------------------------
    print("\n=== sub-0.20 by LANE and era ===")
    for lane in ("BANKROLL_200", "STANDARD"):
        for e in ("pre-v62", "v62-v74", "v75+"):
            sub = [r for r in rows if r["botId"] == lane
                   and (r["entryPrice"] or 1) < 0.20 and era(r["openedAt"]) == e]
            if len(sub) < 8:
                continue
            s = stats(sub)
            ci = cluster_ci(sub)
            art["lanes"].setdefault(lane, {})[e] = {**s, "ci95": ci}
            print(f"  {lane:13s} {e:8s} n={s['n']:5d} cost=${s['cost']:6.0f} "
                  f"pnl={s['pnl']:+8.0f} roi={s['roi_pct']:7.1f}% win={s['win_pct']:5.1f}% "
                  f"clip=${s['mean_clip']:5.2f} CI {ci}")

    # ---- 5. is the post-v62 loss just the $100 clip wearing a price label? --------------
    print("\n=== sub-0.20 EXCLUDING $100 clips, by era (tail dependence of the sign) ===")
    for e in ("pre-v62", "v62-v74", "v75+"):
        sub = [r for r in rows if (r["entryPrice"] or 1) < 0.20 and era(r["openedAt"]) == e]
        ex = [r for r in sub if (r["simulatedPositionSize"] or 0) < 90]
        if not ex:
            continue
        s, sx = stats(sub), stats(ex)
        ci = cluster_ci(ex)
        art.setdefault("ex100", {})[e] = {**sx, "ci95": ci}
        print(f"  {e:8s} all n={s['n']:4d} roi={s['roi_pct']:7.1f}%  |  "
              f"ex-$100 n={sx['n']:4d} cost=${sx['cost']:6.0f} pnl={sx['pnl']:+7.0f} "
              f"roi={sx['roi_pct']:7.1f}% CI {ci}")

    print("\n=== post-v62 sub-0.20: largest contributors (is one market/wallet carrying it?) ===")
    post = [r for r in rows if (r["entryPrice"] or 1) < 0.20 and era(r["openedAt"]) != "pre-v62"]
    car = sorted(post, key=lambda r: -(r["simulatedPositionSize"] or 0))[:6]
    for r in car:
        print(f"  cost=${r['simulatedPositionSize'] or 0:6.2f} px={r['entryPrice']:.3f} "
              f"pnl={r['realizedPnl'] or 0:+8.2f} fill={r['fillStatus']} "
              f"{r['marketId'][:58]}")
    art["post_v62_top_cost"] = [{"cost": r["simulatedPositionSize"],
                                 "px": r["entryPrice"], "pnl": r["realizedPnl"],
                                 "fill": r["fillStatus"], "market": r["marketId"]} for r in car]

    with open(OUT, "w") as fh:
        json.dump(art, fh, indent=1)
    print(f"\nartifact -> {os.path.relpath(OUT, os.path.join(os.path.dirname(__file__), '..'))}")


if __name__ == "__main__":
    main()
