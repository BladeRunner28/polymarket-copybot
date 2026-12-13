#!/usr/bin/env python3
"""$100-clip tier, by ENTRY MONTH and by FILL CLASS (deduped).

Question: the $100 tier is 23 provable legs / -$809.85 all-time, but it also books
+$3,267 on 23 settled legs in September. Is the tier's profit a period, a venue
change, or an unaudited artefact? Group it by entry vintage (openedAt) and fill class
before any cap rule is argued from the all-time aggregate.

Basis (identical to scripts/profit-path-research.py so the two reconcile):
  cost   = PaperTrade.simulatedPositionSize  (dollars at risk)
  pnl    = realizedPnl, status IN ('closed','resolved')   (TR-15 OR), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap (resample markets), 2,000 draws, seed 7

Read-only. Prints only; writes nothing.
"""
from __future__ import annotations

import collections
import os
import random
import sqlite3

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")

BASE = """
WITH legs AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, openedAt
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


def month(r):
    t = r["openedAt"]
    if not t:
        return "?"
    # openedAt is Unix ms (prisma DATETIME convention in this DB)
    import datetime
    return datetime.datetime.utcfromtimestamp(t / 1000.0).strftime("%Y-%m")


def fs(r):
    return (r["fillStatus"] or "null").lower()


def stats(rows):
    n = len(rows)
    if not n:
        return None
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    return {"n": n, "cost": cost, "pnl": pnl,
            "roi": 100.0 * pnl / cost if cost else None,
            "markets": len({r["marketId"] for r in rows})}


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
        c = p = 0.0
        for _ in range(len(keys)):
            for r in by_market[keys[rng.randrange(len(keys))]]:
                c += r["simulatedPositionSize"] or 0
                p += r["realizedPnl"] or 0
        if c:
            out.append(100.0 * p / c)
    out.sort()
    return [round(out[int(0.025 * len(out))], 1), round(out[int(0.975 * len(out))], 1)] if out else None


def line(label, s, ci=None):
    if not s:
        print(f"  {label:22s} n=  0")
        return
    roi = f"{s['roi']:7.1f}%" if s["roi"] is not None else "      -"
    extra = f"  CI [{ci[0]:6.1f},{ci[1]:6.1f}]" if ci else ""
    print(f"  {label:22s} n={s['n']:4d} mkts={s['markets']:4d} cost=${s['cost']:9.0f} "
          f"pnl=${s['pnl']:+9.2f} roi={roi}{extra}")


def main():
    rows = load()
    print("[basis: cost=simulatedPositionSize $ at risk; pnl=realizedPnl closed|resolved; isDemo=0;")
    print(" dedupe=first leg per (bot,wallet,market,outcome); clock=entry vintage openedAt;")
    print(f" CI=market-clustered bootstrap 2000 draws seed 7. settled deduped legs={len(rows)}]")

    tier100 = [r for r in rows if (r["simulatedPositionSize"] or 0) == 100.0]
    print(f"\n=== THE $100 TIER, all time: {len(tier100)} legs ===")
    line("all", stats(tier100), cluster_ci(tier100))
    for klass in ("filled", "unfilled", "null"):
        line(f"fill={klass}", stats([r for r in tier100 if fs(r) == klass]))

    print("\n=== $100 TIER by ENTRY MONTH x fill class ===")
    by = collections.defaultdict(list)
    for r in tier100:
        by[(month(r), fs(r))].append(r)
    for (m, k) in sorted(by, reverse=True):
        line(f"{m} {k}", stats(by[(m, k)]))

    print("\n=== $100 TIER, FILLED ONLY, by entry month (CIs) ===")
    fm = collections.defaultdict(list)
    for r in tier100:
        if fs(r) == "filled":
            fm[month(r)].append(r)
    for m in sorted(fm, reverse=True):
        line(m, stats(fm[m]), cluster_ci(fm[m]))

    print("\n=== WHOLE BOOK by ENTRY MONTH x fill class (regime check) ===")
    bm = collections.defaultdict(list)
    for r in rows:
        bm[(month(r), fs(r))].append(r)
    for (m, k) in sorted(bm, reverse=True):
        if m < "2026-09":
            continue
        line(f"{m} {k}", stats(bm[(m, k)]))

    print("\n=== SHARE OF BOOKED PnL THAT SITS ON NULL (never-adjudicated) LEGS, by clip ===")
    for lo, hi, label in ((0, 18, "<$18"), (18, 40, "$18-39"), (40, 99.5, "$40-99"), (99.5, 100.5, "$100")):
        cell = [r for r in rows if lo <= (r["simulatedPositionSize"] or 0) < hi]
        tot = sum(r["realizedPnl"] or 0 for r in cell)
        nul = sum(r["realizedPnl"] or 0 for r in cell if fs(r) == "null")
        fil = stats([r for r in cell if fs(r) == "filled"])
        share = 100.0 * nul / tot if tot else float("nan")
        print(f"  {label:8s} legs={len(cell):4d} booked=${tot:+9.2f} null_leg_pnl=${nul:+9.2f} "
              f"({share:6.1f}% of booked) filled_n={fil['n'] if fil else 0:4d} "
              f"filled_roi={(fil['roi'] if fil else float('nan')):6.1f}%")


if __name__ == "__main__":
    main()
