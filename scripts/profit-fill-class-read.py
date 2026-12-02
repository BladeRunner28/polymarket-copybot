#!/usr/bin/env python3
"""Where does the 'unfilled' profit come from — a better price, or the absence of a print?

Basis identical to scripts/profit-path-research.py:
  cost   = PaperTrade.simulatedPositionSize (dollars at risk)
  pnl    = realizedPnl, status IN ('closed','resolved')  (TR-15 OR), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome)
  clock  = entry vintage (openedAt)
Book reference: the nearest MarketSnapshot in [-1m, +15m] of openedAt, whose
bestBid/bestAsk are the market's YES-token touch. Our side is read from WHERE the
booked price sits: inside [bid,ask] -> we hold the YES token (we would pay ask);
inside [1-ask,1-bid] -> we hold NO (we would pay 1-bid). Legs inside both bands
(wide book) or neither are counted as ambiguous and excluded, never guessed.

Read-only. Changes no rule and no threshold. Prints S1..S5.
"""
from __future__ import annotations

import os
import sqlite3
import statistics as st
from collections import defaultdict

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")

LEGS = """
WITH l AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, fillBasis, fillResolvedAt, openedAt, status
  FROM PaperTrade
  WHERE isDemo=0 AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL
), d AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY botId, walletAddress, marketId, outcome
                               ORDER BY openedAt) rn FROM l
)
SELECT * FROM d WHERE rn=1
"""


def load():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    legs = [dict(r) for r in con.execute(LEGS)]
    snap = defaultdict(list)
    for r in con.execute(
        "SELECT marketId, collectedAt, bestBid, bestAsk FROM MarketSnapshot "
        "WHERE bestAsk IS NOT NULL AND bestBid IS NOT NULL"
    ):
        snap[r["marketId"]].append((r["collectedAt"], r["bestBid"], r["bestAsk"]))
    residue = defaultdict(int)
    for r in con.execute(
        "SELECT COALESCE(fillStatus,'NULL') f, COALESCE(fillBasis,'(none)') b, COUNT(*) n "
        "FROM PaperTrade WHERE isDemo=0 AND status IN ('closed','resolved') "
        "AND realizedPnl IS NOT NULL GROUP BY f, b"
    ):
        residue[(r["f"], r["b"])] += r["n"]
    con.close()
    return legs, snap, residue


def book_at(snap, market_id, ts):
    best = None
    for ct, bid, ask in snap.get(market_id, ()):
        if ct is None or ts is None:
            continue
        lag = (ct - ts) / 60000.0
        if -1 <= lag <= 15 and (best is None or abs(lag) < abs(best[2])):
            best = (bid, ask, lag)
    return best


def main():
    legs, snap, residue = load()
    print(f"settled deduped legs: {len(legs)}")

    # ---------- S1: the fill classes, with the stamp's own provenance ----------
    print("\n=== S1. FILL CLASSES (dedupe, both bots) — is 'unfilled' the same as 'unaudited'? ===")
    agg = defaultdict(lambda: {"n": 0, "cost": 0.0, "pnl": 0.0, "stamped": 0})
    for leg in legs:
        c = leg["fillStatus"] or "NULL"
        a = agg[c]
        a["n"] += 1
        a["cost"] += leg["simulatedPositionSize"] or 0
        a["pnl"] += leg["realizedPnl"] or 0
        if leg["fillResolvedAt"] is not None:
            a["stamped"] += 1
    print(f"{'class':9} {'n':>5} {'cost':>9} {'pnl':>9} {'roi%':>7} {'has fillResolvedAt':>19}")
    for c in ("filled", "unfilled", "NULL"):
        a = agg.get(c)
        if not a:
            continue
        print(f"{c:9} {a['n']:5d} {a['cost']:9.0f} {a['pnl']:9.0f} "
              f"{100 * a['pnl'] / a['cost'] if a['cost'] else 0:7.1f} "
              f"{a['stamped']:8d}/{a['n']:<5d} ({100 * a['stamped'] / a['n']:.1f}%)")
    print("  stamp provenance (all settled, incl. duplicates):")
    for (f, b), n in sorted(residue.items(), key=lambda kv: -kv[1])[:6]:
        print(f"    {f:9} basis={b:12} n={n}")

    # ---------- S2: booked price vs the taker's ask ----------
    print("\n=== S2. BOOKED PRICE vs THE ASK THAT SIDE HAD TO PAY (nearest snapshot -1..+15m) ===")
    groups = defaultdict(list)
    amb = defaultdict(int)
    nosnap = defaultdict(int)
    for leg in legs:
        c = leg["fillStatus"] or "NULL"
        b = book_at(snap, leg["marketId"], leg["openedAt"])
        if not b:
            nosnap[c] += 1
            continue
        bid, ask, _ = b
        p = leg["entryPrice"]
        if not p or p <= 0 or ask <= bid:
            amb[c] += 1
            continue
        in_yes = bid - 1e-9 <= p <= ask + 1e-9
        in_no = (1 - ask) - 1e-9 <= p <= (1 - bid) + 1e-9
        if in_yes == in_no:
            amb[c] += 1
            continue
        leg["_pay"] = ask if in_yes else 1 - bid
        leg["_gap_c"] = (leg["_pay"] - p) * 100.0
        leg["_spread_c"] = (ask - bid) * 100.0
        groups[c].append(leg)
    print(f"{'class':9} {'n':>5} {'cost':>8} {'pnl':>8} {'roi%':>7} {'gap_c':>7} {'spread_c':>9} {'amb':>6} {'nosnap':>7}")
    for c in ("filled", "unfilled", "NULL"):
        g = groups.get(c, [])
        if not g:
            continue
        cost = sum(x["simulatedPositionSize"] or 0 for x in g)
        pnl = sum(x["realizedPnl"] or 0 for x in g)
        print(f"{c:9} {len(g):5d} {cost:8.0f} {pnl:8.0f} {100 * pnl / cost if cost else 0:7.1f} "
              f"{st.mean([x['_gap_c'] for x in g]):7.2f} {st.mean([x['_spread_c'] for x in g]):9.2f} "
              f"{amb[c]:6d} {nosnap[c]:7d}")
    allg = [x for g in groups.values() for x in g]
    inside = sum(1 for x in allg if x["_gap_c"] > 0.25)
    print(f"  booked INSIDE the spread: {inside}/{len(allg)} legs ({100 * inside / len(allg):.1f}%) "
          f"— the book has no 'crossed' cohort at all")

    # ---------- S3: what the mid-fill assumption is worth ----------
    print("\n=== S3. VALUE OF THE MID-FILL ASSUMPTION (if the same contracts paid the ask) ===")
    tot_cost = tot_sub = 0.0
    print(f"{'class':9} {'cost':>8} {'sub$':>7} {'sub%risk':>9} {'mean_px':>8} {'gap%px':>7}")
    for c in ("filled", "unfilled", "NULL"):
        g = groups.get(c, [])
        if not g:
            continue
        cost = sum(x["simulatedPositionSize"] or 0 for x in g)
        sub = sum(max(0.0, x["_gap_c"] / 100.0) * ((x["simulatedPositionSize"] or 0) / x["entryPrice"])
                  for x in g if x["entryPrice"])
        px = st.mean([x["entryPrice"] for x in g])
        tot_cost += cost
        tot_sub += sub
        print(f"{c:9} {cost:8.0f} {sub:7.0f} {100 * sub / cost if cost else 0:8.2f}% {px:8.3f} "
              f"{st.mean([x['_gap_c'] for x in g]) / px:6.2f}%")
    print(f"  ALL: ${tot_sub:.0f} on ${tot_cost:.0f} booked risk = {100 * tot_sub / tot_cost:.2f}% of capital")

    # ---------- S4: the profit legs of the unfilled class ----------
    print("\n=== S4. THE UNFILLED CLASS'S LARGEST PROFIT LEGS (stamped, so not 'unaudited') ===")
    u = sorted([x for x in legs if x["fillStatus"] == "unfilled"],
               key=lambda x: -(x["realizedPnl"] or 0))[:5]
    for x in u:
        print(f"  {x['botId']:13} {x['marketId'][:42]:42} px={x['entryPrice']:.4f} "
              f"clip=${x['simulatedPositionSize']:.0f} pnl={x['realizedPnl']:+.2f} basis={x['fillBasis']}")

    # ---------- S5: the arithmetic bound on item 1 ----------
    print("\n=== S5. ARITHMETIC BOUND ON ITEM 1 (maker) — spread capture alone, on the filled cohort ===")
    g = groups.get("filled", [])
    if g:
        cost = sum(x["simulatedPositionSize"] or 0 for x in g)
        pnl = sum(x["realizedPnl"] or 0 for x in g)
        gap = st.mean([x["_gap_c"] for x in g])
        px = st.mean([x["entryPrice"] for x in g])
        saved = gap / 100.0 * sum(((x["simulatedPositionSize"] or 0) / x["entryPrice"]) for x in g)
        print(f"  filled cohort: n={len(g)} cost=${cost:.0f} pnl=${pnl:.0f} roi={100 * pnl / cost:+.1f}%")
        print(f"  mean gap-to-ask {gap:.2f}c on mean price {px:.3f} = {gap / px:.2f}% of stake by "
              f"arithmetic mean, {100 * saved / cost:.2f}% dollar-weighted")
        print(f"  a PERFECT mid fill on the same legs returns ${saved:.0f} = {100 * saved / cost:.2f}pp of ROI")
        print(f"  => best case {100 * (pnl + saved) / cost:+.1f}% vs the +5pp bar (needs >= "
              f"{100 * pnl / cost + 5:+.1f}%)")
        print("  this bounds PRICE improvement only; a maker that also avoids adverse prints can beat it")


if __name__ == "__main__":
    main()
