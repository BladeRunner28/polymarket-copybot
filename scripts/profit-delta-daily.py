#!/usr/bin/env python3
"""Day-over-day delta of the fill-confirmed book, on the same basis as profit-path-research.py.

Why this exists: profit-path prints the level; the daily report needs the DELTA and the identity of
the legs that moved it, so a rounding-equal PnL ("+$173 -> +$173 on 10 more legs") can be explained
rather than repeated. Read-only.

Basis: cost=simulatedPositionSize (dollars at risk); pnl=realizedPnl, status IN ('closed','resolved');
isDemo=0; dedupe first leg per (botId,walletAddress,marketId,outcome); clock = entry vintage when
sorting by open, fillResolvedAt when sorting by verdict arrival.
Usage: python3 scripts/profit-delta-daily.py [--since ISO8601] [--hours 24]
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sqlite3

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")

BASE = """
WITH legs AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, fillResolvedAt, openedAt, closedAt, resolvedAt, status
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


def ts(v):
    """Store accepts ISO strings or unix-ms ints; normalise to epoch seconds."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) / 1000.0 if v > 1e11 else float(v)
    s = str(v).replace("Z", "+00:00")
    try:
        return dt.datetime.fromisoformat(s).timestamp()
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--since", default=None, help="ISO8601 cutoff for verdict arrival")
    a = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    cutoff = (dt.datetime.fromisoformat(a.since.replace("Z", "+00:00")).timestamp()
              if a.since else (now - dt.timedelta(hours=a.hours)).timestamp())

    rows = load()
    filled = [r for r in rows if (r.get("fillStatus") or "").lower() == "filled"]
    f100 = [r for r in filled if abs((r["simulatedPositionSize"] or 0) - 100.0) < 0.005]
    rest = [r for r in filled if not (abs((r["simulatedPositionSize"] or 0) - 100.0) < 0.005)]

    def agg(rs):
        c = sum(r["simulatedPositionSize"] or 0 for r in rs)
        p = sum(r["realizedPnl"] or 0 for r in rs)
        return len(rs), c, p, (100.0 * p / c if c else 0.0)

    n, c, p, roi = agg(filled)
    print(f"FILLED          n={n:4d} cost=${c:9.2f} pnl=${p:9.2f} roi={roi:7.2f}%")
    n2, c2, p2, roi2 = agg(rest)
    print(f"  ex-$100       n={n2:4d} cost=${c2:9.2f} pnl=${p2:9.2f} roi={roi2:7.2f}%")
    n3, c3, p3, roi3 = agg(f100)
    print(f"  $100 clip     n={n3:4d} cost=${c3:9.2f} pnl=${p3:9.2f} roi={roi3:7.2f}%")

    print(f"\nFILLED legs whose VERDICT arrived since {dt.datetime.fromtimestamp(cutoff, dt.timezone.utc).isoformat(timespec='seconds')}:")
    new = [r for r in filled if (ts(r.get("fillResolvedAt")) or 0) >= cutoff]
    new.sort(key=lambda r: ts(r["fillResolvedAt"]) or 0.0)
    for r in new:
        print(f"  {dt.datetime.fromtimestamp(ts(r['fillResolvedAt']) or 0.0, dt.timezone.utc).strftime('%m-%d %H:%M')}"
              f" clip=${r['simulatedPositionSize']:7.2f} px={r['entryPrice']:7.4f} "
              f"pnl=${r['realizedPnl']:8.2f} {r['status']:8s} {r['marketId'][:46]}")
    nn, nc, npnl, nroi = agg(new)
    print(f"  NEW SUBTOTAL  n={nn} cost=${nc:.2f} pnl=${npnl:.2f} roi={nroi:.2f}%")

    # legs whose verdict existed 24h ago -> the stable core, so "same PnL, 10 more legs" decomposes
    old = [r for r in filled if (ts(r.get("fillResolvedAt")) or 0) < cutoff]
    on, oc, op, oroi = agg(old)
    print(f"  CORE (verdict before cutoff) n={on} cost=${oc:.2f} pnl=${op:.2f} ")
    d100 = [r for r in new if abs((r["simulatedPositionSize"] or 0) - 100.0) < 0.005]
    print(f"  of the new legs, $100-clip: {len(d100)}  pnl=${sum(r['realizedPnl'] or 0 for r in d100):.2f}")

    print("\nOPEN $100-clip legs (the live exposure the cap would bound):")
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    q = """SELECT id, marketId, outcome, entryPrice, simulatedPositionSize, openedAt, status,
                  COALESCE(fillStatus,'(null)') fillStatus
           FROM PaperTrade
           WHERE isDemo=0 AND status='open' AND ABS(simulatedPositionSize-100)<0.005
           ORDER BY openedAt"""
    rows_open = [dict(r) for r in con.execute(q)]
    con.close()
    if not rows_open:
        print("  none")
    for r in rows_open:
        print(f"  opened={r['openedAt']} px={r['entryPrice']} fill={r['fillStatus']} {r['marketId'][:50]}")
    print(f"  open $100 legs: {len(rows_open)}  dollars at risk: ${sum(r['simulatedPositionSize'] for r in rows_open):.2f}")


if __name__ == "__main__":
    main()
