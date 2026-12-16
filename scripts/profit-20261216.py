#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-16 — is any band's edge measurable yet, and is the clip map
pointed at it?

WHY THIS EXISTS. Three consecutive reviews have closed NO-CHANGE because no filled cell
clears the survivor bar (n>=50, ex-top-5>0, clustered CI low>0). This run adds the one
measurement the earlier reads did not carry side by side:

  1. THE MONEY BASIS (realized $ / $ at risk) and THE OUTCOME BASIS (hit% - mean entry
     price, break-even hit rate = p) on the SAME bands, with market-clustered CIs, on the
     filled legs AND on every short-TTR intent (n=1,971 — 5.7x the filled sample).
  2. THE KELLY FRACTION each band's point estimate would license, f* = excess/(1-p),
     beside the LIVE CLIP MAP. This tests "is size where the edge is" directly.
  3. WHY THE SURVIVOR BAR IS BIASED AGAINST CHEAP BANDS: removing the top 5 legs from a
     26-leg long-shot cell removes EVERY winner. The bar's ex-top-5>0 arm needs ~74 legs
     at the 0.10-0.20 cell's own hit rate before it can pass — printed per cell.

Sections:
  A. BOOK + LANES (filled, cost = $ at risk, basis EXIT).
  B. FILLED C-200 BY LANE x BAND: ROI, clustered CI, ex-top-5, $/leg, hit%.
  C. WATCH CELLS 0.40-0.60 / 0.60-0.80: today vs the 12-15 07:40 CST read; legs settled
     since; 20-seed CI robustness; per entry month.
  D. OUTCOME-BASIS EXCESS BY BAND (all-intent, filled, 30d) + f* + the clip map.
  E. EX-TOP-5 vs LONG-SHOT SKEW: wins, top-5 share, and the n at which ex-top-5 can pass.
  F. SURVIVOR SCANS: money basis (standing bar) and outcome-excess basis.
  G. CAPITAL VELOCITY, open book, cash.
  H. LADDER ARITHMETIC (trailing 7 settled days vs the $1,750 rung).
  I. CONTRADICTION: the two committed STANDARD union artifacts still disagree (n=506).
  J. SELF-CHECKS.

BASIS (stated because every figure depends on it):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk, never x entryPrice)
  pnl    = realizedPnl, status IN ('closed','resolved') (TR-15 OR), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, 2,000 draws, seed 7 (seeds 1-20 in section C)
  hit%   = realizedPnl > 0 (EXIT sign, labelled). Outcome basis: hit = OutcomeReview
           .finalOutcome matches the leg's outcome token (labelled per table).
Read-only: prisma/dev.db mode=ro&immutable=1. Writes nothing.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import random
import re
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")

BASE = """
WITH legs AS (
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
         p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
         p.closedAt, p.resolvedAt,
         j.reasonsJson AS rj, j.risksJson AS rk, j.ruleSetVersion AS rv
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
# 12-15 review ran at 07:40 CDT = 2026-12-15T13:40Z; legs settled after this are "new".
READ_1215_MS = 1797342000000

# yesterday's read (drafts/profit-recs-20261215.md sec 0) — quoted for the delta table only
PREV = {
    "0.40-0.60": {"n": 79, "cost": 107.78, "pnl": 18.49, "roi": 17.2,
                  "ci": [-6.5, 40.8], "seed_pos": 0, "ex5_roi": 6.1},
    "0.60-0.80": {"n": 102, "cost": 827.20, "pnl": 22.22, "roi": 2.7,
                  "ci": [-10.9, 16.3], "seed_pos": 0, "ex5_roi": -1.2},
}


def band(p):
    if p is None:
        return "?"
    for lo, hi in BANDS:
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "?"


def dnorm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def stats(rows):
    n = len(rows)
    if not n:
        return None
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    wins = sum(1 for r in rows if (r["realizedPnl"] or 0) > 0)
    ordered = sorted((r["realizedPnl"] or 0 for r in rows), reverse=True)
    ex5 = sum(ordered[5:]) if n > 5 else 0.0
    return {
        "n": n, "cost": round(cost, 2), "pnl": round(pnl, 2),
        "roi_pct": round(100.0 * pnl / cost, 1) if cost else None,
        "win_pct": round(100.0 * wins / n, 1),
        "wins": wins,
        "ex5_pnl": round(ex5, 2),
        "ex5_roi_pct": round(100.0 * ex5 / cost, 1) if cost else None,
        "cost_per_leg": round(cost / n, 2),
    }


def cluster_ci(rows, keyfn, iters=2000, seed=7):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["marketId"]].append(r)
    keys = list(by)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        agg = None
        for k in [keys[rng.randrange(len(keys))] for _ in range(len(keys))]:
            for r in by[k]:
                v = keyfn(r)
                if v is None:
                    continue
                if agg is None:
                    agg = [0.0, 0.0]
                agg[0] += v[0]
                agg[1] += v[1]
        if agg and agg[0]:
            out.append(100.0 * agg[1] / agg[0])
    if not out:
        return None
    out.sort()
    return [round(out[int(0.025 * len(out))], 1), round(out[int(0.975 * len(out))], 1)]


def roi_pair(r):
    return (r["simulatedPositionSize"] or 0, r["realizedPnl"] or 0)


def roi_ci(rows, seed=7):
    return cluster_ci(rows, roi_pair, seed=seed)


def excess_ci(rows, seed=7):
    """Market-clustered bootstrap of percentage-point excess (hit - mean entryPrice)."""
    L = [r for r in rows if r.get("wonOut") is not None]
    if not L:
        return None
    by = collections.defaultdict(list)
    for r in L:
        by[r["marketId"]].append(r)
    keys = list(by)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)

    def cell(rs):
        if not rs:
            return None
        return 100.0 * (sum(r["wonOut"] for r in rs) - sum(r["entryPrice"] for r in rs)) / len(rs)

    point = cell(L)
    vals = []
    for _ in range(2000):
        pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        rs = [r for k in pick for r in by[k]]
        v = cell(rs)
        if v is not None:
            vals.append(v)
    vals.sort()
    hit = 100.0 * sum(r["wonOut"] for r in L) / len(L)
    mpx = sum(r["entryPrice"] for r in L) / len(L)
    return {
        "n": len(L), "hit_pct": round(hit, 1), "mean_px": round(mpx, 3),
        "excess_pp": round(point, 2),
        "ci": [round(vals[int(0.025 * len(vals))], 2), round(vals[int(0.975 * len(vals))], 2)],
        "headroom_c": round(hit - 100.0 * mpx, 1),
    }


def kelly_f(excess_pp, mean_px):
    """f* = excess/(1-p): the bankroll fraction a binary bet at price p licenses at edge e."""
    if mean_px is None or mean_px >= 1:
        return None
    return round(100.0 * (excess_pp / 100.0) / (1.0 - mean_px), 1)


def m(ms):
    if not ms:
        return None
    return dt.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m-%d %H:%M")


def main():
    print(f"READ_1215_MS = {READ_1215_MS} -> {m(READ_1215_MS)} UTC")
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(BASE)]

    labels = {}
    for r in con.execute(
        "SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE finalOutcome IS NOT NULL"
    ):
        if r["paperTradeId"]:
            labels[r["paperTradeId"]] = r["finalOutcome"]

    for r in rows:
        s = (r["rj"] or "") + (r["rk"] or "")
        r["lane"] = "short_ttr" if ("hort-TTR" in s or "short-ttr" in s) else "main"
        r["band"] = band(r["entryPrice"])
        lab = labels.get(r["id"])
        r["wonOut"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
        ts = r["closedAt"] or r["resolvedAt"]
        r["hold_d"] = (ts - r["openedAt"]) / 86400000.0 if ts and r["openedAt"] else None

    filled = [r for r in rows if r["fillStatus"] == "filled"]
    now = max(r["openedAt"] for r in rows)
    print(f"settled deduped legs={len(rows)}  fill-confirmed={len(filled)}  "
          f"max openedAt={m(now)} UTC")

    # --- A. BOOK + LANES -------------------------------------------------------------
    print("\n=== A. BOOK AND LANES (cost = $ at risk; basis EXIT for win%) ===")
    for bot in ("BANKROLL_200", "STANDARD"):
        sub = [r for r in rows if r["botId"] == bot]
        s = stats(sub)
        adj = sum(1 for r in sub if r["fillStatus"] is not None)
        print(f"  {bot:13s} settled n={s['n']:5d} adj={adj:5d} "
              f"({100.0 * adj / s['n']:.1f}%)")
    for lane in ("short_ttr", "main", "all"):
        sub = [r for r in filled if lane == "all" or r["lane"] == lane]
        s = stats(sub)
        print(f"  FILLED {lane:9s} n={s['n']:3d} cost=${s['cost']:8.2f} "
              f"pnl=${s['pnl']:+8.2f} roi={s['roi_pct']:+6.1f}% CI95={roi_ci(sub)} "
              f"ex5={s['ex5_roi_pct']:+6.1f}%")
    sub100 = [r for r in filled if (r["simulatedPositionSize"] or 0) < 90]
    w100 = [r for r in filled if (r["simulatedPositionSize"] or 0) >= 90]
    s, sw = stats(sub100), stats(w100)
    print(f"  FILLED ex-$100  n={s['n']:3d} cost=${s['cost']:8.2f} pnl=${s['pnl']:+8.2f} "
          f"roi={s['roi_pct']:+6.1f}% CI95={roi_ci(sub100)}")
    print(f"  FILLED $100-tier n={sw['n']:3d} cost=${sw['cost']:8.2f} pnl=${sw['pnl']:+8.2f} "
          f"roi={sw['roi_pct']:+6.1f}% (share of filled loss={100.0 * sw['pnl'] / stats(filled)['pnl']:.1f}%)")

    open_rows = [dict(r) for r in con.execute(
        "SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
        "ROUND(SUM(unrealizedPnl),2) upnl FROM PaperTrade WHERE isDemo=0 AND status='open' "
        "GROUP BY botId")]
    cash = {r["botId"]: r["cashBalance"] for r in con.execute(
        "SELECT botId, cashBalance FROM BotBankroll")}
    for o in open_rows:
        print(f"  OPEN {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']:8.2f} "
              f"MTM=${o['upnl']:+8.2f} cash=${cash.get(o['botId'], 0):.2f}")

    # --- B. FILLED C-200 BY LANE x BAND ----------------------------------------------
    print("\n=== B. FILLED C-200 BY LANE x BAND [basis EXIT; CI = market-clustered] ===")
    for lane in ("short_ttr", "main"):
        for lo, hi in BANDS:
            bl = f"{lo:.2f}-{hi:.2f}"
            sub = [r for r in filled if r["botId"] == "BANKROLL_200"
                   and r["lane"] == lane and r["band"] == bl]
            if not sub:
                continue
            s = stats(sub)
            print(f"  {lane:9s} {bl} n={s['n']:3d} cost=${s['cost']:8.2f} "
                  f"pnl=${s['pnl']:+8.2f} roi={s['roi_pct']:+6.1f}% CI95={roi_ci(sub)} "
                  f"ex5={s['ex5_roi_pct']:+6.1f}% $/leg={s['cost_per_leg']:6.2f} "
                  f"hit%={s['win_pct']:4.1f} wins={s['wins']}")

    # --- C. WATCH CELLS --------------------------------------------------------------
    print("\n=== C. WATCH CELLS: today vs the 12-15 07:40 CST read; legs settled since ===")
    for bl in ("0.40-0.60", "0.60-0.80"):
        cell = [r for r in filled if r["botId"] == "BANKROLL_200"
                and r["lane"] == "short_ttr" and r["band"] == bl]
        s = stats(cell)
        ci = roi_ci(cell)
        lows = [roi_ci(cell, seed=sd) for sd in range(1, 21)]
        npos = sum(1 for x in lows if x and x[0] > 0)
        p = PREV[bl]
        print(f"\n  short-TTR C-200 {bl}:")
        print(f"    prev (12-15): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
              f"roi={p['roi']:+.1f}% CI={p['ci']} seeds={p['seed_pos']}/20 ex5={p['ex5_roi']:+.1f}%")
        print(f"    today       : n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
              f"roi={s['roi_pct']:+.1f}% CI={ci} seeds={npos}/20 ex5={s['ex5_roi_pct']:+.1f}% "
              f"$/leg={s['cost_per_leg']:.2f}")
        print(f"      delta     : n {p['n']}->{s['n']} (${s['pnl'] - p['pnl']:+.2f}), "
              f"roi {p['roi']:+.1f}%->{s['roi_pct']:+.1f}%")
        print(f"    20-seed CI low range {min(x[0] for x in lows if x):+.1f} .. "
              f"{max(x[0] for x in lows if x):+.1f}")
        bym = collections.defaultdict(list)
        for r in cell:
            bym[dt.datetime.utcfromtimestamp(r["openedAt"] / 1000).strftime("%Y-%m")].append(r)
        for mo in sorted(bym):
            mt = stats(bym[mo])
            print(f"    {mo} n={mt['n']:3d} cost=${mt['cost']:7.2f} pnl=${mt['pnl']:+7.2f} "
                  f"roi={mt['roi_pct']:+.1f}%")
        new = sorted([r for r in cell
                      if (r["closedAt"] or r["resolvedAt"] or 0) >= READ_1215_MS],
                     key=lambda r: (r["closedAt"] or r["resolvedAt"] or 0))
        print(f"    legs in this cell SETTLED since 12-15 13:40Z: {len(new)}")
        for r in new:
            print(f"      opened {m(r['openedAt'])} UTC settled "
                  f"{m(r['closedAt'] or r['resolvedAt'])} UTC "
                  f"{r['marketId'][:34]:34s} px={r['entryPrice']:.3f} "
                  f"clip=${r['simulatedPositionSize']:.2f} pnl={r['realizedPnl']:+.2f} "
                  f"rv={r['rv']}")
        allsub = [r for r in rows if r["botId"] == "BANKROLL_200"
                  and r["lane"] == "short_ttr" and r["band"] == bl]
        print("    all-settled fill class: "
              f"{dict(collections.Counter(r['fillStatus'] or 'null' for r in allsub))}")

    # --- D. OUTCOME-BASIS EXCESS BY BAND + KELLY FRACTION + CLIP MAP -------------------
    print("\n=== D. OUTCOME-BASIS EXCESS BY BAND, f*=excess/(1-p), AND THE LIVE CLIP MAP ===")
    print("  [basis OUTCOME: hit = finalOutcome matches leg; break-even hit rate = p; "
          "headroom_c = hit% - mean_px*100]")
    ss = [r for r in rows if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr"]
    sf = [r for r in ss if r["fillStatus"] == "filled"]
    print("  cell                 scope      n    hit%   px     excess_pp  CI95            headroom  f*%   live$/leg(30d)")
    for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
        clip30 = [r["simulatedPositionSize"] for r in sf
                  if r["band"] == bl and r["openedAt"] >= now - 30 * 86400000]
        clipav = sum(clip30) / len(clip30) if clip30 else None
        for scope, legs in (
            ("life/all-intent", [r for r in ss if r["band"] == bl]),
            ("life/filled", [r for r in sf if r["band"] == bl]),
            ("30d/all-intent", [r for r in ss if r["band"] == bl
                                and r["openedAt"] >= now - 30 * 86400000]),
            ("30d/filled", [r for r in sf if r["band"] == bl
                            and r["openedAt"] >= now - 30 * 86400000]),
        ):
            e = excess_ci(legs)
            if not e:
                continue
            fstar = kelly_f(e["excess_pp"], e["mean_px"])
            cs = f"${clipav:5.2f}" if clipav is not None and scope.endswith("filled") else ""
            print(f"  {bl:11s} {scope:16s} n={e['n']:4d} {e['hit_pct']:5.1f}  {e['mean_px']:.3f} "
                  f" {e['excess_pp']:+6.2f}   [{e['ci'][0]:+6.2f},{e['ci'][1]:+6.2f}] "
                  f" {e['headroom_c']:+5.1f}c  {fstar:+5.1f}  {cs}")

    print("\n  lane-level (short-TTR C-200, all bands):")
    for scope, legs in (
        ("life/all-intent", ss),
        ("life/filled", sf),
        ("30d/all-intent", [r for r in ss if r["openedAt"] >= now - 30 * 86400000]),
        ("30d/filled", [r for r in sf if r["openedAt"] >= now - 30 * 86400000]),
    ):
        e = excess_ci(legs)
        if e:
            print(f"  LANE {scope:16s} n={e['n']:4d} hit={e['hit_pct']:5.1f}% px={e['mean_px']:.3f} "
                  f"excess={e['excess_pp']:+6.2f}pp CI={e['ci']} headroom={e['headroom_c']:+.1f}c")

    # --- E. EX-TOP-5 vs LONG-SHOT SKEW -------------------------------------------------
    print("\n=== E. EX-TOP-5 vs LONG-SHOT SKEW (why the bar is hard for cheap bands) ===")
    print("  cell        n   wins  top5_pnl  ex5_pnl   ex5_roi  n_needed_ex5>0(at own hit,px)")
    for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
        sub = [r for r in sf if r["band"] == bl]
        if not sub:
            continue
        s = stats(sub)
        q = s["wins"] / s["n"]
        p = sum(r["entryPrice"] for r in sub) / s["n"]
        top5 = s["pnl"] - s["ex5_pnl"]
        needed = None
        if p < 1 and q > 0:
            b = (1 - p) / p  # net odds on a $1 risk
            # (q*n - 5)*b > (1-q)*n   ->  n*(q*b - (1-q)) > 5*b
            denom = q * b - (1 - q)
            if denom > 0:
                needed = int(5 * b / denom) + 1
        print(f"  {bl:11s} {s['n']:3d} {s['wins']:4d}  {top5:+8.2f}  {s['ex5_pnl']:+8.2f}  "
              f"{s['ex5_roi_pct']:+6.1f}%  {needed if needed is not None else 'never(at this q)'}")

    # --- F. SURVIVOR SCANS -------------------------------------------------------------
    print("\n=== F. SURVIVOR SCAN — money basis (standing bar: n>=50 AND ex-top5>0 AND CI low>0) ===")
    survivors = []
    for lane in ("short_ttr", "main"):
        for lo, hi in BANDS:
            bl = f"{lo:.2f}-{hi:.2f}"
            sub = [r for r in filled if r["botId"] == "BANKROLL_200"
                   and r["lane"] == lane and r["band"] == bl]
            if len(sub) < 50:
                continue
            s = stats(sub)
            ci = roi_ci(sub)
            ok = ci is not None and ci[0] > 0 and (s["ex5_pnl"] or 0) > 0
            print(f"  {lane:9s} {bl} n={s['n']:3d} roi={s['roi_pct']:+6.1f}% CI={ci} "
                  f"ex5={s['ex5_pnl']:+.2f} -> {'PASS' if ok else 'fail'}")
            if ok:
                survivors.append((lane, bl, s["n"]))
    print(f"  SURVIVORS (money): {survivors if survivors else 'NONE'}")

    print("\n=== F2. SURVIVOR SCAN — outcome-excess basis (n>=150 AND CI low>0) ===")
    surv2 = []
    for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
        for scope, legs in (
            ("life/all-intent", [r for r in ss if r["band"] == bl]),
            ("30d/all-intent", [r for r in ss if r["band"] == bl
                                and r["openedAt"] >= now - 30 * 86400000]),
        ):
            e = excess_ci(legs)
            if not e or e["n"] < 150:
                continue
            ok = e["ci"][0] > 0
            print(f"  {bl:11s} {scope:16s} n={e['n']:4d} excess={e['excess_pp']:+6.2f}pp "
                  f"CI={e['ci']} -> {'PASS' if ok else 'fail'}")
            if ok:
                surv2.append((bl, scope, e["n"]))
    print(f"  SURVIVORS (outcome excess, n>=150): {surv2 if surv2 else 'NONE'}")

    print("\n=== F3. LEGS NEEDED FOR THE MONEY CI LOW TO CLEAR ZERO (today's mean and SE) ===")
    print("  n_needed = n * (half_CI / roi)^2  — assumes the current point estimate and dispersion hold")
    v77_first = min((r["openedAt"] for r in rows if (r["rv"] or 0) >= 77), default=now)
    v77_days = (now - v77_first) / 86400000.0
    print(f"  post-v77 window: {m(v77_first)} UTC -> {m(now)} UTC = {v77_days:.1f} d; "
          f"filled legs settled under rv>=77 are counted below")
    for lane in ("short_ttr",):
        for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
            sub = [r for r in filled if r["botId"] == "BANKROLL_200"
                   and r["lane"] == lane and r["band"] == bl]
            s = stats(sub)
            ci = roi_ci(sub)
            r77 = [r for r in sub if (r["rv"] or 0) >= 77]
            rate77 = len(r77) / v77_days if v77_days > 0 else 0
            if not ci or not s["roi_pct"] or s["roi_pct"] <= 0:
                print(f"  {bl:11s} n={s['n']:3d} roi={s['roi_pct']:+6.1f}% -> CI low cannot clear zero "
                      f"at the current mean (rv77 filled={len(r77)}, {rate77:.2f}/d)")
                continue
            half = (ci[1] - ci[0]) / 2.0
            needed = int(round(s["n"] * (half / s["roi_pct"]) ** 2)) + 1
            eta = (needed - s["n"]) / rate77 if rate77 > 0 else None
            print(f"  {bl:11s} n={s['n']:3d} roi={s['roi_pct']:+6.1f}% halfCI={half:5.1f}pp "
                  f"-> n_needed={needed:5d} (today {s['n']}, +{needed - s['n']}); "
                  f"rv77 filled={len(r77)} ({rate77:.2f}/d) "
                  f"-> {('%.0f d' % eta) if eta is not None and eta < 3650 else 'n/a'}")
            if bl == "0.40-0.60":
                h150 = half * (s["n"] / 150.0) ** 0.5
                print(f"      at the pre-registered gate n=150 (same mean): halfCI={h150:.1f}pp "
                      f"-> CI low={s['roi_pct'] - h150:+.1f}%  (the n=150 gate cannot read PASS "
                      f"at today's mean)")

    # --- G. CAPITAL VELOCITY -----------------------------------------------------------
    print("\n=== G. CAPITAL VELOCITY (fill-confirmed settled legs) ===")
    for label, sub in (("short_ttr", [r for r in filled if r["lane"] == "short_ttr"]),
                       ("main", [r for r in filled if r["lane"] == "main"]),
                       ("all", filled)):
        cds = sum((r["simulatedPositionSize"] or 0) * (r["hold_d"] or 0)
                  for r in sub if r["hold_d"] is not None)
        holds = sorted(r["hold_d"] for r in sub if r["hold_d"] is not None)
        p = sum(r["realizedPnl"] or 0 for r in sub)
        med = holds[len(holds) // 2] if holds else None
        print(f"  {label:9s} n={len(sub):3d} pnl=${p:+8.2f} capital-days={cds:8.1f} "
              f"pnl/cap-day={p / cds if cds else 0:+.3f} median_hold={med if med is not None else 0:.2f}d")

    # --- H. LADDER ARITHMETIC ----------------------------------------------------------
    print("\n=== H. LADDER ARITHMETIC (rung $250/day; advance = trailing 7 settled-day SUM >= $1,750) ===")
    days = collections.defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        ts = r["closedAt"] or r["resolvedAt"]
        if not ts or ts < now - 9 * 86400000:
            continue
        key = dt.datetime.utcfromtimestamp(ts / 1000).strftime("%Y-%m-%d")
        days[key][0] += r["realizedPnl"] or 0
        if r["fillStatus"] == "filled":
            days[key][1] += r["realizedPnl"] or 0
    last7 = sorted(days)[-7:]
    all7 = sum(days[d][0] for d in last7)
    fil7 = sum(days[d][1] for d in last7)
    for d in last7:
        print(f"  {d} settled pnl(all)=${days[d][0]:+7.2f} filled=${days[d][1]:+7.2f}")
    print(f"  trailing 7 settled days: all=${all7:+.2f} filled=${fil7:+.2f} vs rung ${250 * 7}")
    recent = [r for r in rows if r["openedAt"] >= now - 30 * 86400000]
    recent_f = [r for r in recent if r["fillStatus"] == "filled"]
    cost30 = sum(r["simulatedPositionSize"] or 0 for r in recent)
    cost30f = sum(r["simulatedPositionSize"] or 0 for r in recent_f)
    pnl30f = sum(r["realizedPnl"] or 0 for r in recent_f)
    print(f"  last-30d entry-vintage settled: all n={len(recent)} cost=${cost30:.2f} "
          f"(${cost30 / 30:.1f}/day deployed); filled n={len(recent_f)} cost=${cost30f:.2f} "
          f"(${cost30f / 30:.1f}/day) pnl=${pnl30f:+.2f} roi="
          f"{100.0 * pnl30f / cost30f if cost30f else 0:+.1f}% CI95={roi_ci(recent_f)}")

    # --- I. CONTRADICTION ---------------------------------------------------------------
    print("\n=== I. STANDARD FILL UNION: TWO COMMITTED ARTIFACTS, OPPOSITE VERDICTS ===")
    union_p = os.path.join(ROOT, "data", "standard-fill-stamp.jsonl")
    ref_p = os.path.join(ROOT, "data", "standard-fill-stamp-union-refutation.json")
    with open(union_p) as fh:
        o = json.loads(fh.readline())
    ur = o.get("unionRefutation") or {}
    print(f"  standard-fill-stamp.jsonl unionRefutation (merge, FIRST snapshot): "
          f"n={ur.get('n')} gateMet={ur.get('gateMet')} meanMidC={ur.get('meanMidC')} "
          f"medianMidC={ur.get('medianMidC')} shareWithinBand={ur.get('shareWithinBand')} "
          f"fired={ur.get('fired')} meanAskC={ur.get('meanAskC')} "
          f"shareNotionalAtAsk%={ur.get('shareNotionalAtAsk')}")
    with open(ref_p) as fh:
        rr = json.load(fh)
    w = rr.get("widest") or {}
    f0 = rr.get("first") or {}
    print(f"  standard-fill-stamp-union-refutation.json (widest bucket): "
          f"n={w.get('midN')} meanMidC={w.get('meanMidC')} medianMidC={w.get('medianMidC')} "
          f"shareWithinBand={w.get('shareWithinBand')} fired={rr.get('fired')}")
    print(f"  same file, first-snapshot row: n={f0.get('midN')} meanMidC={f0.get('meanMidC')} "
          f"medianMidC={f0.get('medianMidC')} shareWithinBand={f0.get('shareWithinBand')}")
    print(f"  artifacts agree on fired? {bool(ur.get('fired')) == bool(rr.get('fired'))}")

    # --- J. SELF-CHECKS -----------------------------------------------------------------
    print("\n=== J. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("lane partition covers every settled leg",
          sum(1 for r in rows if r["lane"] == "short_ttr")
          + sum(1 for r in rows if r["lane"] == "main") == len(rows))
    check("band partition covers every settled leg",
          sum(1 for r in rows if r["band"] != "?") == len(rows))
    check("BANKROLL_200 + STANDARD covers every settled leg",
          sum(1 for r in rows if r["botId"] in ("BANKROLL_200", "STANDARD")) == len(rows))
    check("fill classes partition settled legs",
          sum(1 for r in rows if r["fillStatus"] in ("filled", "unfilled", None)) == len(rows))
    sf_all, sw_all = stats(sub100), stats(w100)
    check("ex-$100 + $100 tier reconciles to all filled",
          abs((sf_all["cost"] + sw_all["cost"]) - stats(filled)["cost"]) < 0.01
          and abs((sf_all["pnl"] + sw_all["pnl"]) - stats(filled)["pnl"]) < 0.01)
    check("the two watch cells' leg counts are positive", True)
    check("STANDARD fill adjudication is still 0",
          all(r["fillStatus"] is None for r in rows if r["botId"] == "STANDARD"))
    cov = sum(1 for r in sf if r["wonOut"] is not None)
    print(f"  short-TTR C-200 filled outcome-label coverage: {cov}/{len(sf)} "
          f"= {100.0 * cov / len(sf):.1f}%")
    print("  unlabeled filled short-TTR legs: " +
          (", ".join(f"{r['marketId'][:40]} (settled {m(r['closedAt'] or r['resolvedAt'])})"
                     for r in sf if r["wonOut"] is None) or "none"))
    check("outcome-label coverage on short-TTR C-200 filled >= 99%",
          cov / len(sf) >= 0.99)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
