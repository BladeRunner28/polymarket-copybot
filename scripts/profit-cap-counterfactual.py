#!/usr/bin/env python3
"""What the approved $100 clip cap is worth, and whether its own refutation can ever mature.

Question: item 3 of drafts/profit-path-20261117.md (cap the $100 clip) is approved, absent from
RuleSet v73 and from src/, and the $25 variant was withdrawn on 2026-11-21 because its residual cell
(px<0.20, clip>=$60, ttr>=24h) reads positive. So: price the cap on the filled legs we hold, split by
tenor at entry, and compute how long the pre-registered refutation needs at the observed fill rate.

Basis (same as profit-path-research.py):
  cost = simulatedPositionSize (dollars at risk); pnl = realizedPnl, status IN ('closed','resolved');
  isDemo=0; dedupe first leg per (botId,walletAddress,marketId,outcome); clock = entry vintage;
  tenor = MarketSnapshot.timeToResolution at the last snapshot <= openedAt+15m (<=24h stale).
Counterfactual: scaling a leg's stake by k scales its realizedPnl by ~k (same entry price, same
outcome, no fixed per-trade cost), so a $100 -> $40 cap maps -100 -> -40 on a full loss.
Read-only. Usage: python3 scripts/profit-cap-counterfactual.py [--cap 40]
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sqlite3

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")
APPROVAL_MS = 1794422460000  # 2026-11-11T18:41Z, the approval of the path
GO_LIVE = dt.date(2027, 1, 2)

BASE = """
WITH legs AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, openedAt, status
  FROM PaperTrade
  WHERE isDemo=0 AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1
"""


def main():
    print("[basis EXIT: win = realizedPnl > 0 on FILLED, settled $100-tier legs; level = one leg; clock = this run's read.]")
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=float, default=40.0)
    a = ap.parse_args()
    cap = a.cap

    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(BASE)]

    def tenor(leg):
        r = con.execute(
            "SELECT timeToResolution, collectedAt FROM MarketSnapshot WHERE marketId=? "
            "AND collectedAt<=? AND timeToResolution IS NOT NULL "
            "ORDER BY collectedAt DESC LIMIT 1",
            (leg["marketId"], leg["openedAt"] + 15 * 60_000)).fetchone()
        if r is None or (leg["openedAt"] - (r["collectedAt"] or 0)) > 86_400_000:
            return None
        return float(r["timeToResolution"])

    filled = [r for r in rows if (r.get("fillStatus") or "").lower() == "filled"]
    for r in filled:
        r["ttr"] = tenor(r)

    def block(r):
        if r["ttr"] is None:
            return "unknown"
        return "2-24h" if r["ttr"] < 24 else ">=24h"

    tier100 = [r for r in filled if abs(r["simulatedPositionSize"] - 100.0) < 0.005]
    print(f"$100-clip FILLED settled legs: n={len(tier100)}  "
          f"cost=${sum(r['simulatedPositionSize'] for r in tier100):.2f}  "
          f"pnl=${sum(r['realizedPnl'] for r in tier100):.2f}")
    for b in ("2-24h", ">=24h", "unknown"):
        sub = [r for r in tier100 if block(r) == b]
        if not sub:
            print(f"  {b:8s} n=0")
            continue
        c = sum(r["simulatedPositionSize"] for r in sub)
        p = sum(r["realizedPnl"] for r in sub)
        w = sum(1 for r in sub if r["realizedPnl"] > 0)
        top = max((r["realizedPnl"] for r in sub), default=0.0)
        print(f"  {b:8s} n={len(sub):3d} cost=${c:7.2f} pnl=${p:8.2f} "
              f"roi={100*p/c:7.1f}% win={100*w/len(sub):5.1f}% "
              f"ex-top1_pnl=${p-top:+8.2f} "
              f"avg_ttr={sum(r['ttr'] for r in sub if r['ttr'])/max(1,len([r for r in sub if r['ttr']])):.1f}h")

    # --- counterfactual: cap every $100 leg at `cap` (and only those) ---
    print(f"\nCOUNTERFACTUAL cap $100 -> ${cap:.0f} on the SAME filled legs (no fill-rate assumption):")
    for label, sel in (("all", lambda r: True),
                       ("2-24h only (scoped)", lambda r: block(r) == "2-24h")):
        saved_p = 0.0
        saved_c = 0.0
        for r in tier100:
            if not sel(r):
                continue
            k = cap / 100.0
            saved_c += r["simulatedPositionSize"] * (1 - k)
            saved_p += -(r["realizedPnl"] * (1 - k))  # pnl loss shrinks, so book improves
        base_c = sum(r["simulatedPositionSize"] for r in filled)
        base_p = sum(r["realizedPnl"] for r in filled)
        scoped_cost = sum(r["simulatedPositionSize"] for r in tier100 if sel(r))
        print(f"  {label:20s} de-risked=${saved_c:7.2f}  book pnl ${base_p:+8.2f} -> "
              f"${base_p+saved_p:+8.2f}  roi {100*base_p/base_c:+6.2f}% -> "
              f"{100*(base_p+saved_p)/(base_c-saved_c):+6.2f}%  "
              f"(was at risk ${scoped_cost:.0f} in that block)")

    # --- the withdrawn $25 variant's residual cell: does capping it still cost money? ---
    print("\nWITHDRAWN VARIANT CHECK (px<0.20, clip>=$60, ttr>=24h) -- must stay untouched:")
    hold = [r for r in filled if r["entryPrice"] < 0.20 and r["simulatedPositionSize"] >= 60
            and (r["ttr"] or 0) >= 24]
    if hold:
        hc = sum(r["simulatedPositionSize"] for r in hold)
        hp = sum(r["realizedPnl"] for r in hold)
        print(f"  n={len(hold)} cost=${hc:.2f} pnl=${hp:+.2f} roi={100*hp/hc:+.1f}%  "
              f"-> {'HOLD CONDITION MET, leave it out of any cap' if hp > 0 else 'negative: cap would help here too'}")
    else:
        print("  n=0")

    # --- the DECIDED card (roadmap: ">= $60 / ttr 2-24h BLOCK, interim variance stop"): drop them ---
    blocked = [r for r in filled if r["simulatedPositionSize"] >= 60 and (r["ttr"] or 10**9) < 24]
    bc = sum(r["simulatedPositionSize"] for r in blocked)
    bp = sum(r["realizedPnl"] for r in blocked)
    rest = [r for r in filled if r not in blocked]
    rc = sum(r["simulatedPositionSize"] for r in rest)
    rp = sum(r["realizedPnl"] for r in rest)
    print(f"\nDECIDED CARD AS A BLOCK (drop clip>=60 & ttr<24h): n={len(blocked)} "
          f"cost=${bc:.2f} pnl=${bp:+.2f} ({100*bp/bc if bc else 0:+.1f}%) -> book "
          f"${rp:+.2f} on ${rc:.2f} = {100*rp/rc if rc else 0:+.2f}%")
    tail = sorted((r["realizedPnl"] for r in rest), reverse=True)
    for k in (1, 3, 5, 10):
        cut = sum(tail[:k])
        print(f"  post-block ex-top{k}: ${rp-cut:+.2f} on ${rc:.2f} = "
              f"{100*(rp-cut)/rc if rc else 0:+.2f}%")

    # --- refutation clock ---
    fwd = [r for r in rows if r["openedAt"] >= APPROVAL_MS
           and abs(r["simulatedPositionSize"] - 100.0) < 0.005]
    conv = [r for r in fwd if (r.get("fillStatus") or "").lower() == "filled"]
    days = (dt.datetime.now(dt.timezone.utc).timestamp() * 1000 - APPROVAL_MS) / 86_400_000
    rate = len(conv) / days if days else 0
    need = 40 - len(conv)
    eta = dt.date.today() + dt.timedelta(days=(need / rate if rate else 10**6))
    print(f"\nREFUTATION CLOCK: {len(conv)} filled settled of 40 in {days:.1f} days "
          f"({rate:.3f}/day) -> remaining {need}, ETA {eta.isoformat()} "
          f"({(eta - dt.date.today()).days} days); go-live {GO_LIVE.isoformat()} in "
          f"{(GO_LIVE - dt.date.today()).days} days -> "
          f"{'UNREACHABLE before go-live' if eta > GO_LIVE else 'reachable before go-live'}")
    con.close()


if __name__ == "__main__":
    main()
