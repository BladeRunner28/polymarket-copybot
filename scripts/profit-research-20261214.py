#!/usr/bin/env python3
"""Profit research 2026-12-14 -- price the 07:40 proposal (x2 clip on short-TTR C-200 0.60-0.80)
on the FILL-CONFIRMED basis, the only basis where the trade is proven to have happened.

Why this exists. The 07:40 review (drafts/profit-recs-20261214.md) proposed a Lane A change --
double the clip on C-200 short-TTR legs priced 0.60-0.80 -- from an OUTCOME-basis read
(hit(outcome) - mean entry price: 30d +8.72pp CI [+2.77,+14.36]). The standing finding of this
ledger is that the outcome basis is not the book: 96-99% of the outcome-class profit sits in
legs with no fill evidence, and the fill-confirmed class is -14.6%. So any sizing proposal must
be checked on the filled class before it can rank.

Basis (identical to scripts/profit-path-research.py so numbers reconcile to the cent):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk)
  pnl    = realizedPnl, status IN ('closed','resolved')  (TR-15 OR), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt)
  CI     = market-clustered bootstrap, 2000 draws, seed 7
Read-only. Prints only; writes nothing.
"""
from __future__ import annotations

import collections
import random
import sqlite3
import sys

DB = "prisma/dev.db"

BASE = """
WITH legs AS (
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
         p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
         j.reasonsJson AS rj, j.risksJson AS rk
  FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
  WHERE p.isDemo=0 AND p.status IN ('closed','resolved') AND p.realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1
"""

BANDS = [(0.0, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]


def band(p):
    for lo, hi in BANDS:
        if lo <= (p or -1) < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "?"


def stats(rows):
    n = len(rows)
    if not n:
        return None
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    wins = [r["realizedPnl"] for r in rows if (r["realizedPnl"] or 0) > 0]
    ordered = sorted((r["realizedPnl"] or 0 for r in rows), reverse=True)
    ex3 = sum(ordered[3:]) if n > 3 else 0.0
    return {
        "n": n, "cost": round(cost, 2), "pnl": round(pnl, 2),
        "roi_pct": round(100.0 * pnl / cost, 1) if cost else None,
        "win_pct": round(100.0 * len(wins) / n, 1),
        "ex_top3_pnl": round(ex3, 2),
        "ex_top3_roi_pct": round(100.0 * ex3 / cost, 1) if cost else None,
        "cost_per_leg": round(cost / n, 2),
    }


def cluster_ci(rows, iters=2000, seed=7):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["marketId"]].append(r)
    keys = list(by)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        cost = pnl = 0.0
        for k in [keys[rng.randrange(len(keys))] for _ in range(len(keys))]:
            for r in by[k]:
                cost += r["simulatedPositionSize"] or 0
                pnl += r["realizedPnl"] or 0
        if cost:
            out.append(100.0 * pnl / cost)
    out.sort()
    if not out:
        return None
    return [round(out[int(0.025 * len(out))], 1), round(out[int(0.975 * len(out))], 1)]


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(BASE)]
    con.close()
    filled = [r for r in rows if r["fillStatus"] == "filled"]
    for r in filled:
        s = (r["rj"] or "") + (r["rk"] or "")
        r["lane"] = "short_ttr" if ("hort-TTR" in s or "short-ttr" in s) else "main"
        r["band"] = band(r["entryPrice"])
    print(f"settled deduped: {len(rows)}  filled: {len(filled)}")
    print("[basis EXIT: win% = realizedPnl > 0 (exit sign, not venue outcome); population = deduped isDemo=0 closed+resolved legs, filled in S1-S2; clock = openedAt; level = leg]")

    # 1. The proposal cell on the filled basis, all lanes and C-200 only.
    print("\n=== 1. FILLED legs in the 0.60-0.80 band, by botId x lane ===")
    for lane in ("short_ttr", "main", "all"):
        for bot in ("BANKROLL_200", "STANDARD", "all"):
            sub = [r for r in filled if r["band"] == "0.60-0.80"
                   and (lane == "all" or r["lane"] == lane)
                   and (bot == "all" or r["botId"] == bot)]
            if not sub:
                continue
            st = stats(sub)
            assert st is not None
            st["ci95"] = cluster_ci(sub)
            req = None
            if st["ci95"] and st["roi_pct"] and st["roi_pct"] > 0:
                hw = (st["ci95"][1] - st["ci95"][0]) / 2.0
                if hw > 0:
                    req = int(round(st["n"] * (hw / st["roi_pct"]) ** 2))
            print(f"  lane={lane:9s} bot={bot:12s} n={st['n']:3d} cost=${st['cost']:7.2f} "
                  f"pnl=${st['pnl']:+7.2f} roi={st['roi_pct']:+6.1f}% CI={st['ci95']} "
                  f"ex-top3={st['ex_top3_roi_pct']:+6.1f}% $/leg={st['cost_per_leg']:.2f} "
                  f"win={st['win_pct']:.1f}% n_needed_CI>0={req}")

    # 2. All filled bands split by lane, so the 0.60-0.80 cell is read against its neighbours.
    print("\n=== 2. FILLED by band x lane (CI = market-clustered) ===")
    for lane in ("short_ttr", "main"):
        for lo, hi in BANDS:
            bl = f"{lo:.2f}-{hi:.2f}"
            sub = [r for r in filled if r["lane"] == lane and r["band"] == bl]
            if not sub:
                continue
            st = stats(sub)
            print(f"  {lane:9s} {bl} n={st['n']:3d} cost=${st['cost']:7.2f} "
                  f"pnl=${st['pnl']:+7.2f} roi={st['roi_pct']:+6.1f}% "
                  f"CI={cluster_ci(sub)} ex-top3={st['ex_top3_roi_pct']:+6.1f}% "
                  f"$/leg={st['cost_per_leg']:.2f}")

    # 3. Fill class of the proposal cell (post-L2, ALL settled legs, incl. unfilled/null).
    print("\n=== 3. The proposal cell's FILL CLASS (all settled legs, same band x lane) ===")
    for lane in ("short_ttr", "main"):
        sub = [r for r in rows if band(r["entryPrice"]) == "0.60-0.80"
               and (("hort-TTR" in ((r["rj"] or "") + (r["rk"] or ""))
                     or "short-ttr" in ((r["rj"] or "") + (r["rk"] or ""))) == (lane == "short_ttr"))
               and r["botId"] == "BANKROLL_200"]
        by = collections.Counter(r["fillStatus"] or "null" for r in sub)
        cost = sum(r["simulatedPositionSize"] or 0 for r in sub)
        pnl = sum(r["realizedPnl"] or 0 for r in sub)
        print(f"  lane={lane:9s} C-200 n={len(sub)} cost=${cost:8.2f} pnl=${pnl:+8.2f} "
              f"by_fill={dict(by)}")

    # 4. What x2 would cost in dollars: band-level clip in the proposal cell (recent entry vintage).
    print("\n=== 4. Clip actually booked in the proposal cell by entry month (filled only) ===")
    import datetime as dt
    bymonth = collections.defaultdict(list)
    for r in filled:
        if r["lane"] != "short_ttr" or r["band"] != "0.60-0.80" or r["botId"] != "BANKROLL_200":
            continue
        v = r["openedAt"]
        ms = float(v) if not isinstance(v, str) else None
        m = dt.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m") if ms else str(v)[:7]
        bymonth[m].append(r)
    for w in sorted(bymonth):
        sub = bymonth[w]
        c = sum(x["simulatedPositionSize"] or 0 for x in sub)
        print(f"  {w} n={len(sub):3d} cost=${c:7.2f} $/leg={c / len(sub):6.2f} "
              f"pnl=${sum(x['realizedPnl'] or 0 for x in sub):+7.2f} "
              f"roi={100.0 * sum(x['realizedPnl'] or 0 for x in sub) / c:+6.1f}%")

    # 5. Does any FILLED cell clear the standing bar? n>=50, ex-top5>0, clustered CI low>0.
    print("\n=== 5. SURVIVORS on the filled basis (n>=50 AND ex-top5>0 AND CI low>0) ===")
    cells = []
    for lane in ("short_ttr", "main", "all"):
        for lo, hi in BANDS:
            bl = f"{lo:.2f}-{hi:.2f}"
            for bot in ("BANKROLL_200", "STANDARD", "all"):
                sub = [r for r in filled if r["band"] == bl
                       and (lane == "all" or r["lane"] == lane)
                       and (bot == "all" or r["botId"] == bot)]
                if len(sub) < 50:
                    continue
                ci = cluster_ci(sub)
                ordered = sorted((r["simulatedPositionSize"] or 0 for r in sub))
                cost = sum(ordered)
                ex5 = sum(sorted((r["realizedPnl"] or 0 for r in sub), reverse=True)[5:])
                ex5_roi = 100.0 * ex5 / cost if cost else 0.0
                if ex5_roi > 0 and ci and ci[0] > 0:
                    cells.append((lane, bot, bl, len(sub), ex5_roi, ci))
    for c in cells:
        print("  PASS", c)
    if not cells:
        print("  NONE")

    # 6. Robustness of any passing cell: CI low across 20 seeds, ex-top-1/3/5, entry months.
    print("\n=== 6. SEED ROBUSTNESS of passing cells (how often does the clustered CI low stay > 0?) ===")
    for lane, bot, bl, n, ex5, ci7 in cells:
        lo, hi = bl.split("-")
        sub = [r for r in filled if r["lane"] == (lane if lane != "all" else r["lane"])
               and r["band"] == bl and (bot == "all" or r["botId"] == bot)]
        lows = [cluster_ci(sub, seed=s) for s in range(1, 21)]
        n_pos = sum(1 for x in lows if x and x[0] > 0)
        print(f"  cell {lane}/{bot}/{bl} n={n}: 20 seeds -> CI low > 0 on {n_pos} of 20; "
              f"lows min={min(x[0] for x in lows if x)} max={max(x[0] for x in lows if x)}")
        cost = sum(r["simulatedPositionSize"] or 0 for r in sub)
        for k in (1, 3, 5):
            ex = sum(sorted((r["realizedPnl"] or 0 for r in sub), reverse=True)[k:])
            print(f"    ex-top{k}: pnl=${ex:+.2f} roi={100.0 * ex / cost:+.1f}%")
        bym = collections.defaultdict(list)
        for r in sub:
            v = r["openedAt"]
            ms = float(v) if not isinstance(v, str) else None
            import datetime as dt2
            key = dt2.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m") if ms else str(v)[:7]
            bym[key].append(r)
        for m in sorted(bym):
            c2 = sum(x["simulatedPositionSize"] or 0 for x in bym[m])
            p2 = sum(x["realizedPnl"] or 0 for x in bym[m])
            print(f"    {m} n={len(bym[m]):3d} cost=${c2:7.2f} pnl=${p2:+7.2f} "
                  f"roi={100.0 * p2 / c2:+6.1f}%")
        # fill class of the same cell over ALL settled legs
        allsub = [r for r in rows if band(r["entryPrice"]) == bl
                  and (lane == "all" or (("hort-TTR" in ((r["rj"] or "") + (r["rk"] or ""))
                       or "short-ttr" in ((r["rj"] or "") + (r["rk"] or ""))) == (lane == "short_ttr")))
                  and (bot == "all" or r["botId"] == bot)]
        print("    fill class (all settled): "
              f"{dict(collections.Counter(x['fillStatus'] or 'null' for x in allsub))}")


if __name__ == "__main__":
    main()
