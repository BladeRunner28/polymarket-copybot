#!/usr/bin/env python3
"""What does the PUBLISHED fee schedule cost this book, category by category?

WHY THIS EXISTS
---------------
Every net-of-fee figure in the record (and every ask priced against it) used a single proxy rate
of 0.05. Polymarket's own schedule is not single: docs.polymarket.com/trading/fees.md (read
2026-12-07) sets a taker coefficient of 0.05 for Sports, Finance, Tech, elections and "Other",
0.01 for non-election Politics, Economics, Culture, Weather and Mentions, and 0 for Geopolitics.
Our book is 74% sports flow, so the proxy is right where the book trades and 5x too expensive on
the question class -- which is the class the record accuses of being unprofitable.

fee law (venue): fee = C * rate * p * (1-p), C = shares = dollars_at_risk / p
             ->  fee = dollars_at_risk * rate * (1 - p)
Entry only (we are charged once); an exit fee, if charged as taker, would add rate * p per unit,
which this script does not book and says so.

BASIS: identical to scripts/profit-path-research.py (imported, not re-implemented):
  cost = simulatedPositionSize dollars at risk; pnl = realizedPnl, status IN (closed,resolved),
  isDemo=0, dedupe first leg per bot|wallet|market|outcome, entry vintage, market-clustered CI.

RUN  python3 scripts/profit-fee-category.py [--days 30] [--selftest]
Read-only. Changes no rule.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pp", os.path.join(HERE, "profit-path-research.py"))
assert spec is not None and spec.loader is not None
pp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pp)

# docs.polymarket.com/trading/fees.md, read 2026-12-07
RATE = {"sports": 0.05, "esports": 0.05, "other": 0.05, "question": 0.01}
RATE_ELECTION = 0.05   # sensitivity: question legs that are elections pay the 0.05 coefficient


def fee_usd(leg, rate):
    cost = leg["simulatedPositionSize"] or 0.0
    p = leg["entryPrice"] or 0.0
    if cost <= 0 or not (0 < p < 1):
        return 0.0
    return cost * rate * (1.0 - p)


def net_ci(rows, rate_by_leg, iters=2000, seed=11):
    """Market-clustered bootstrap of NET ROI (pnl - fee) / cost, resampling markets."""
    import collections
    by = collections.defaultdict(list)
    for r in rows:
        by[r["marketId"]].append(r)
    keys = list(by)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        c = p = 0.0
        for _ in range(len(keys)):
            for r in by[keys[rng.randrange(len(keys))]]:
                c += r["simulatedPositionSize"] or 0
                p += (r["realizedPnl"] or 0) - fee_usd(r, rate_by_leg(r))
        if c:
            out.append(100.0 * p / c)
    out.sort()
    return [round(out[int(0.025 * len(out))], 1), round(out[int(0.975 * len(out))], 1)]


def row(rows, rate_by_leg):
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    fee = sum(fee_usd(r, rate_by_leg(r)) for r in rows)
    return dict(n=len(rows), cost=cost, pnl=pnl, fee=fee,
                gross=100.0 * pnl / cost if cost else None,
                net=100.0 * (pnl - fee) / cost if cost else None,
                fee_pct=100.0 * fee / cost if cost else None)


def selftest():
    bad = []
    leg = dict(simulatedPositionSize=100.0, entryPrice=0.10, realizedPnl=0.0, marketId="x")
    f = fee_usd(leg, 0.05)
    if abs(f - 4.5) > 1e-9:
        bad.append(f"fee on $100 @0.10 rate .05 = {f}, want 4.50")
    f2 = fee_usd(leg, 0.01)
    if abs(f2 - 0.9) > 1e-9:
        bad.append(f"fee on $100 @0.10 rate .01 = {f2}, want 0.90")
    leg2 = dict(simulatedPositionSize=100.0, entryPrice=0.50, realizedPnl=10.0, marketId="x")
    if abs(fee_usd(leg2, 0.05) - 2.5) > 1e-9:
        bad.append("fee at p=0.5 should be 2.50")
    print("SELF-TEST")
    for b in bad:
        print("  [FAIL]", b)
    print("  [PASS] fee identity cost*rate*(1-p)" if not bad else "  FAILED")
    return 0 if not bad else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0, help="0 = all settled legs")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    legs = pp.load()
    if a.days:
        mx = max(r["openedAt"] for r in legs)
        legs = [r for r in legs if r["openedAt"] >= mx - a.days * 86400000]
    filled = [r for r in legs if r.get("fillStatus") == "filled"]
    print(f"\nFEE BY PUBLISHED CATEGORY — {len(legs)} settled deduped legs, "
          f"{len(filled)} fill-confirmed, window={a.days or 'all'}d")
    print("  rate: sports/esports/other 0.05, question 0.01 (geopolitics 0; exit fee not booked)\n")

    for label, ratef in (("as published", lambda r: RATE[pp.vertical(r)]),
                         ("question priced as election (0.05)",
                          lambda r: RATE_ELECTION if pp.vertical(r) == "question" else RATE[pp.vertical(r)])):
        print(f"=== FILLED book, {label} ===")
        print(f"  {'cell':<10}{'n':>5}{'cost':>9}{'gross':>8}{'fee%':>7}{'net':>8}   net CI95")
        for cell in ("question", "sports", "esports", "other"):
            sub = [r for r in filled if pp.vertical(r) == cell]
            if not sub:
                continue
            s = row(sub, ratef)
            ci = net_ci(sub, ratef)
            print(f"  {cell:<10}{s['n']:>5}{s['cost']:>9,.0f}{s['gross']:>+7.1f}%"
                  f"{s['fee_pct']:>+6.2f}%{s['net']:>+7.1f}%   {ci}")
        allr = row(filled, ratef)
        print(f"  {'ALL':<10}{allr['n']:>5}{allr['cost']:>9,.0f}{allr['gross']:>+7.1f}%"
              f"{allr['fee_pct']:>+6.2f}%{allr['net']:>+7.1f}%   {net_ci(filled, ratef)}\n")

    print("=== FILLED book by entry band, as published ===")
    ratef = lambda r: RATE[pp.vertical(r)]
    print(f"  {'band':<10}{'n':>5}{'cost':>9}{'gross':>8}{'fee%':>7}{'net':>8}")
    for band in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", "0.80-1.01"):
        sub = [r for r in filled if pp.band(r["entryPrice"]) == band]
        if not sub:
            continue
        s = row(sub, ratef)
        print(f"  {band:<10}{s['n']:>5}{s['cost']:>9,.0f}{s['gross']:>+7.1f}%"
              f"{s['fee_pct']:>+6.2f}%{s['net']:>+7.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
