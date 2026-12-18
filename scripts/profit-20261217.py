#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-17 — the v77 0.40-0.60 relax has already failed its own
pre-registered revert arm, and the 0.40-0.60 watch cell fell a fourth read.

WHAT IS NEW SINCE THE 12-16 REVIEW (which closed NO-CHANGE):
  1. RuleSet v78 went live 07:08 CST (shortTtrPremiumBandFactor 2 -> 4): C-200 short-TTR
     0.60-0.80 clip $9.92 -> $19.84. Section E prices what that is worth.
  2. THE v77 RELAX EXIT TEST (apr-rec-6897b1c880fc, pre-registered 12-13): read once on
     12-27; KEEP if the post-v77 C-200 0.40-0.60 cohort reaches >=6 filled legs/day AND
     settles at >=-10% notional-weighted ROI at n>=25; REVERT if ROI <-10% at n>=25 OR
     throughput <5/day. Section C measures the cohort on the entry-vintage clock.
  3. The 0.40-0.60 fill-cell watch has slipped a fourth consecutive read.
  4. Vertical attribution fresh (2026-12-16 research's esports unlock bar) + filled
     esports decomposition into the legacy sub-0.20 clip tier.

BASIS (same as the committed predecessors profit-20261215/16.py):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk -- never x entryPrice)
  pnl    = realizedPnl, status IN ('closed','resolved') (TR-15 OR), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, 2,000 draws, seed 7 (seeds 1-20 in section B)
  hit%   = realizedPnl > 0 (EXIT sign); outcome basis (hit = OutcomeReview.finalOutcome
           matches the leg's outcome token, break-even hit rate = entry price) is
           labelled wherever used.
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

# 12-16 review ran at 07:40 CST = 2026-12-16T13:40Z; legs settled after this are "new".
READ_1216_MS = int(dt.datetime(2026, 12, 16, 13, 40, tzinfo=dt.timezone.utc).timestamp() * 1000)

# yesterday's read (drafts/profit-recs-20261216.md) -- quoted for the delta table only
PREV = {
    "0.40-0.60": {"n": 80, "cost": 112.77, "pnl": 13.50, "roi": 12.0,
                  "ci": [-12.4, 37.4], "seed_pos": 0, "ex5_roi": 1.4},
    "0.60-0.80": {"n": 102, "cost": 827.20, "pnl": 22.22, "roi": 2.7,
                  "ci": [-10.9, 16.3], "seed_pos": 0, "ex5_roi": -1.2},
}

QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
          "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
          "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
          "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
          "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
          "bel", "sui", "aut", "pol", "tur", "gre"}


def band(p):
    if p is None:
        return "?"
    for lo, hi in BANDS:
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "?"


def dnorm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def m(ms):
    if not ms:
        return None
    return dt.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m-%d %H:%M")


def vertical(r):
    mm = re.match(r"^([a-z0-9]+)", (r["marketId"] or "").lower())
    c = mm.group(1) if mm else "?"
    if c in QUESTION:
        return "question"
    if c in ESPORTS:
        return "esports"
    if c in SPORTS:
        return "sports"
    return "other"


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
    if mean_px is None or mean_px >= 1:
        return None
    return round(100.0 * (excess_pp / 100.0) / (1.0 - mean_px), 1)


def main():
    print(f"READ_1216_MS = {READ_1216_MS} -> {m(READ_1216_MS)} UTC (12-16 review)")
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
        r["vert"] = vertical(r)

    filled = [r for r in rows if r["fillStatus"] == "filled"]
    now = max(r["openedAt"] for r in rows)
    rs_v = {r["version"]: r for r in con.execute(
        "SELECT version, createdAt, rulesJson FROM RuleSet WHERE version IN (77, 78)")}
    v77_ms = rs_v[77]["createdAt"]
    v77_rules = json.loads(rs_v[77]["rulesJson"])
    v78_rules = json.loads(rs_v[78]["rulesJson"])
    print(f"settled deduped legs={len(rows)}  fill-confirmed={len(filled)}  "
          f"max openedAt={m(now)} UTC")
    print(f"v77 created {m(v77_ms)} UTC  c200SkipBandRange={v77_rules.get('c200SkipBandRange')!r}  "
          f"shortTtrPremiumBandFactor={v77_rules.get('shortTtrPremiumBandFactor')}")
    print(f"v78 created {m(rs_v[78]['createdAt'])} UTC  "
          f"c200SkipBandRange={v78_rules.get('c200SkipBandRange')!r}  "
          f"shortTtrPremiumBandFactor={v78_rules.get('shortTtrPremiumBandFactor')}")

    # --- A. BOOK + LANES -------------------------------------------------------------
    print("\n=== A. BOOK AND LANES (cost = $ at risk; basis EXIT for win%) ===")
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
          f"roi={s['roi_pct']:+6.1f}% CI95={roi_ci(sub100)} ex5={s['ex5_roi_pct']:+6.1f}%")
    print(f"  FILLED $100-tier n={sw['n']:3d} cost=${sw['cost']:8.2f} pnl=${sw['pnl']:+8.2f} "
          f"roi={sw['roi_pct']:+6.1f}% (share of filled loss="
          f"{100.0 * sw['pnl'] / stats(filled)['pnl']:.1f}%)")
    open_rows = [dict(r) for r in con.execute(
        "SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
        "ROUND(SUM(unrealizedPnl),2) upnl FROM PaperTrade WHERE isDemo=0 AND status='open' "
        "GROUP BY botId")]
    cash = {r["botId"]: r["cashBalance"] for r in con.execute(
        "SELECT botId, cashBalance FROM BotBankroll")}
    for o in open_rows:
        print(f"  OPEN {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']:8.2f} "
              f"MTM=${o['upnl']:+8.2f} cash=${cash.get(o['botId'], 0):.2f}")

    # --- B. WATCH CELLS ---------------------------------------------------------------
    print("\n=== B. WATCH CELLS: today vs the 12-16 07:40 CST read; legs settled since ===")
    print("  [basis EXIT: hit% = realizedPnl > 0 (exit sign, NOT venue outcome); "
          "population = fillStatus='filled' deduped isDemo=0 closed+resolved legs; "
          "clock = openedAt; level = one deduped leg]")
    for bl in ("0.40-0.60", "0.60-0.80"):
        cell = [r for r in filled if r["botId"] == "BANKROLL_200"
                and r["lane"] == "short_ttr" and r["band"] == bl]
        s = stats(cell)
        ci = roi_ci(cell)
        lows = [roi_ci(cell, seed=sd) for sd in range(1, 21)]
        npos = sum(1 for x in lows if x and x[0] > 0)
        p = PREV[bl]
        print(f"\n  short-TTR C-200 {bl}:")
        print(f"    prev (12-16): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
              f"roi={p['roi']:+.1f}% CI={p['ci']} seeds={p['seed_pos']}/20 ex5={p['ex5_roi']:+.1f}%")
        print(f"    today       : n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
              f"roi={s['roi_pct']:+.1f}% CI={ci} seeds={npos}/20 ex5={s['ex5_roi_pct']:+.1f}% "
              f"$/leg={s['cost_per_leg']:.2f} hit%={s['win_pct']:.1f}")
        print(f"      delta     : n {p['n']}->{s['n']} (${s['pnl'] - p['pnl']:+.2f}), "
              f"roi {p['roi']:+.1f}%->{s['roi_pct']:+.1f}%")
        print(f"    20-seed CI low range {min(x[0] for x in lows if x):+.1f} .. "
              f"{max(x[0] for x in lows if x):+.1f}")
        new = sorted([r for r in cell
                      if (r["closedAt"] or r["resolvedAt"] or 0) >= READ_1216_MS],
                     key=lambda r: (r["closedAt"] or r["resolvedAt"] or 0))
        print(f"    legs in this cell SETTLED since 12-16 13:40Z: {len(new)}")
        for r in new:
            print(f"      opened {m(r['openedAt'])} UTC settled "
                  f"{m(r['closedAt'] or r['resolvedAt'])} UTC "
                  f"{r['marketId'][:38]:38s} px={r['entryPrice']:.3f} "
                  f"clip=${r['simulatedPositionSize']:.2f} pnl={r['realizedPnl']:+.2f} "
                  f"rv={r['rv']}")

    # --- C. v77 RELAX EXIT TEST (pre-registered 12-13; read once on 12-27) ------------
    print("\n=== C. v77 RELAX EXIT TEST — post-v77 C-200 0.40-0.60 cohort (clock = openedAt) ===")
    print("  pre-reg: KEEP if >=6 filled legs/day AND settled ROI >=-10% at n>=25;")
    print("           REVERT if ROI <-10% at n>=25 OR throughput <5/day.")
    days = (now - v77_ms) / 86400000.0
    # raw and cohort-deduped populations opened since v77 created
    raw = [dict(r) for r in con.execute(
        "SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice, "
        "p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.status, p.openedAt, "
        "p.closedAt, p.resolvedAt, j.reasonsJson rj, j.risksJson rk, j.ruleSetVersion rv "
        "FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id=p.decisionJournalId "
        "WHERE p.isDemo=0 AND p.botId='BANKROLL_200' AND p.entryPrice>=0.4 AND p.entryPrice<0.6 "
        "AND p.openedAt>=?", (v77_ms,))]
    seen, cohort = set(), []
    for r in sorted(raw, key=lambda x: x["openedAt"]):
        k = (r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        cohort.append(r)
    print(f"  window: {m(v77_ms)} UTC -> {m(now)} UTC = {days:.2f} d")
    print(f"  opened: raw={len(raw)} ({len(raw)/days:.2f}/d)  cohort-deduped={len(cohort)} "
          f"({len(cohort)/days:.2f}/d)")
    print(f"  raw fill classes: {dict(collections.Counter(r['fillStatus'] or 'null' for r in raw))}")
    print(f"  cohort status  : {dict(collections.Counter(r['status'] for r in cohort))}")
    print(f"  cohort fill    : {dict(collections.Counter(r['fillStatus'] or 'null' for r in cohort))}")
    print(f"  cohort rv      : {dict(collections.Counter(r['rv'] for r in cohort))}")
    for r in cohort:
        s = (r.get("rj") or "") + (r.get("rk") or "")
        r["lane_"] = "short_ttr" if ("hort-TTR" in s or "short-ttr" in s) else "main"
    print(f"  cohort lane    : {dict(collections.Counter(r['lane_'] for r in cohort))}")
    # the documented revert command reverts BOTH v77 fields -- check it in the source
    ap_src = open(os.path.join(ROOT, "scripts", "apply-v77-mainpath-floor-band-relax.ts")).read()
    both = ('const nextFloor = revert ? 0 : 0.2;' in ap_src
            and 'const nextBand = revert ? "0.4-0.6" : "";' in ap_src)
    print(f"  REVERT TRAP: the pre-reg names one field back; --revert writes TWO "
          f"(c200MainPathMinEntryPrice 0.2->0 AND c200SkipBandRange ''->'0.4-0.6'): "
          f"script sets both = {both}")
    for label, pop in (("raw", raw), ("cohort", cohort)):
        fc = [r for r in pop if r["fillStatus"] == "filled"
              and r["status"] in ("closed", "resolved") and r["realizedPnl"] is not None]
        cost = sum(r["simulatedPositionSize"] or 0 for r in fc)
        pnl = sum(r["realizedPnl"] or 0 for r in fc)
        ci_ = roi_ci(fc) if len(fc) >= 5 else None
        print(f"  {label:7s} settled-filled n={len(fc):3d} cost=${cost:7.2f} pnl=${pnl:+7.2f} "
              f"roi={(100.0 * pnl / cost) if cost else 0:+6.1f}% CI={ci_} "
              f"rate={len(fc)/days:.2f}/d  ->12-27 n~{len(fc)/days*14:.1f}")
    # ROI-arm read at the current rate
    print("  ROI arm needs n>=25; at the cohort rate the 12-27 read lands at "
          f"n~{sum(1 for r in cohort if r['fillStatus']=='filled' and r['status'] in ('closed','resolved') and r['realizedPnl'] is not None)/days*14:.0f}")
    cfc = [r for r in cohort if r["fillStatus"] == "filled"
           and r["status"] in ("closed", "resolved") and r["realizedPnl"] is not None]
    c_cost = sum(r["simulatedPositionSize"] or 0 for r in cfc)
    c_pnl = sum(r["realizedPnl"] or 0 for r in cfc)
    print(f"  cohort $/day: cost ${c_cost/days:.2f}/d, pnl ${c_pnl/days:+.2f}/d at the point estimate "
          f"(throughput {len(cfc)/days:.2f}/d; pre-reg expected 3.9/d -> n~40-55 by 12-27; "
          f"keep bar >=6/d, revert trigger <5/d -> cohort reading fires REVERT)")
    # lane-level throughput: what the exit test's PURPOSE named (3.93 -> ~7.8 filled legs/day)
    print("  LANE-level C-200 settled-filled rate (entry vintage, deduped) — the other reading of the arm:")
    for lbl, lo, hi in (("post-v77", v77_ms, now + 1),
                        ("pre-v77 7d", v77_ms - 7 * 86400000, v77_ms),
                        ("pre-v77 high-fill regime (12-09..12-12)", v77_ms - 4 * 86400000, v77_ms),
                        ("pre-v77 14d", v77_ms - 14 * 86400000, v77_ms)):
        sub = [r for r in rows if r["botId"] == "BANKROLL_200" and lo <= r["openedAt"] < hi]
        f = [r for r in sub if r["fillStatus"] == "filled"]
        dd = (min(hi, now) - lo) / 86400000.0
        print(f"    {lbl:40s} d={dd:5.2f} settled-opened={len(sub):3d} filled={len(f):3d} "
              f"({len(f)/dd:4.2f}/d) fill_share={100.0 * len(f) / max(1, len(sub)):4.1f}%")
    # fill-share level shift by day (context for the confound)
    byday = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        if r["botId"] != "BANKROLL_200" or r["openedAt"] < now - 14 * 86400000:
            continue
        dk = dt.datetime.utcfromtimestamp(r["openedAt"] / 1000).strftime("%m-%d")
        byday[dk][0] += 1
        if r["fillStatus"] == "filled":
            byday[dk][1] += 1
    print("  fill share of settled C-200 legs by entry day (last 14 d): " + " ".join(
        f"{d}:{100.0 * v[1] / max(1, v[0]):.0f}%" for d, v in sorted(byday.items())))
    print("  cohort filled legs:")
    for r in sorted([r for r in cohort if r["fillStatus"] == "filled"], key=lambda x: x["openedAt"]):
        pnl_s = f"{r['realizedPnl']:+.2f}" if r["realizedPnl"] is not None else "None"
        print(f"    {m(r['openedAt'])} {r['marketId'][:40]:40s} px={r['entryPrice']:.3f} "
              f"clip=${r['simulatedPositionSize']:.2f} pnl={pnl_s:>7s} {r['status']}")

    # --- D. VERTICAL ATTRIBUTION + ESPORTS UNLOCK CHECK -------------------------------
    print("\n=== D. FILLED BY VERTICAL (all lanes) + FLOW MIGRATION ===")
    for v in ("question", "sports", "esports", "other"):
        sub = [r for r in filled if r["vert"] == v]
        s = stats(sub)
        print(f"  {v:9s} n={s['n']:3d} cost=${s['cost']:8.2f} pnl=${s['pnl']:+8.2f} "
              f"roi={s['roi_pct']:+6.1f}% CI95={roi_ci(sub)} ex5={s['ex5_roi_pct']:+6.1f}%")
    esp = [r for r in filled if r["vert"] == "esports"]
    sub20 = [r for r in esp if r["entryPrice"] < 0.2]
    ge20 = [r for r in esp if r["entryPrice"] >= 0.2]
    s20, sg20 = stats(sub20), stats(ge20)
    print(f"  esports sub-0.20 (legacy $100/$20 tier): n={s20['n']:3d} cost=${s20['cost']:8.2f} "
          f"pnl=${s20['pnl']:+8.2f} = {100.0 * s20['pnl'] / stats(esp)['pnl']:.1f}% of esports loss")
    print(f"  esports >=0.20 (live clips)            : n={sg20['n']:3d} cost=${sg20['cost']:8.2f} "
          f"pnl=${sg20['pnl']:+8.2f} roi={sg20['roi_pct']:+6.1f}% CI95={roi_ci(ge20)} "
          f"ex5={sg20['ex5_roi_pct']:+6.1f}%")
    e14 = [r for r in esp if r["openedAt"] >= now - 14 * 86400000]
    s14 = stats(e14)
    print(f"  esports last 14d entry-vintage filled  : n={s14['n']:3d} cost=${s14['cost']:8.2f} "
          f"pnl=${s14['pnl']:+8.2f} roi={s14['roi_pct']:+6.1f}%")
    for lbl, cut in (("7d", now - 7 * 86400000), ("30d", now - 30 * 86400000)):
        allv = [r for r in rows if r["openedAt"] >= cut]
        b2 = [r for r in allv if r["botId"] == "BANKROLL_200"]
        cv = collections.Counter(r["vert"] for r in allv)
        cb = collections.Counter(r["vert"] for r in b2)
        print(f"  flow {lbl:3s} all lanes n={len(allv):4d} {dict(cv)}")
        print(f"  flow {lbl:3s} BANKROLL_200 n={len(b2):4d} {dict(cb)} "
              f"esports share={100.0 * cb['esports'] / max(1, len(b2)):.1f}%")
    se = stats(esp)
    b7 = [r for r in rows if r["openedAt"] >= now - 7 * 86400000 and r["botId"] == "BANKROLL_200"]
    unlock = collections.Counter(r["vert"] for r in b7)["esports"] / max(1, len(b7))
    print(f"  12-16 research unlock bar (all three: 7d B200 esports share>=40%, filled esports "
          f"CI low<0 at n>=150, ex-top5<0):")
    print(f"    share={100.0 * unlock:.1f}% (>=40 OK)  n={se['n']} (>=150: "
          f"{'OK' if se['n'] >= 150 else 'NOT MET'})  ex-top5={se['ex5_roi_pct']:+.1f}%  "
          f"CI={roi_ci(esp)}")

    # --- E. v78 x2 — WHAT THE CLIP DOUBLING IS WORTH -----------------------------------
    print("\n=== E. v78 CLIP DOUBLING (short-TTR C-200 0.60-0.80 $9.92 -> $19.84) — realised shadow ===")
    cell = [r for r in filled if r["botId"] == "BANKROLL_200"
            and r["lane"] == "short_ttr" and r["band"] == "0.60-0.80"]
    s = stats(cell)
    ci = roi_ci(cell)
    rv77 = [r for r in cell if (r["rv"] or 0) >= 77]
    v77_days = max((now - v77_ms) / 86400000.0, 0.01)
    rate = len(rv77) / v77_days
    clip = 19.84
    mean_per_leg = clip * s["roi_pct"] / 100.0
    lo_per_leg = clip * ci[0] / 100.0
    hi_per_leg = clip * ci[1] / 100.0
    print(f"  filled cell: n={s['n']} roi={s['roi_pct']:+.1f}% CI={ci} $/leg(30d)={s['cost_per_leg']:.2f} "
          f"(pre-v78 nominal $9.92, post-v78 nominal ${clip:.2f})")
    print(f"  post-v77 fill rate: {len(rv77)}/{v77_days:.2f}d = {rate:.2f} filled legs/day")
    print(f"  EXPECTED $/leg at $19.84 clip (roi x clip): point ${mean_per_leg:+.2f}  "
          f"CI [${lo_per_leg:+.2f}, ${hi_per_leg:+.2f}]")
    print(f"  EXPECTED $/day at {rate:.2f} filled/d: point ${mean_per_leg * rate:+.2f}  "
          f"CI [${lo_per_leg * rate:+.2f}, ${hi_per_leg * rate:+.2f}]  vs $250/day rung "
          f"({100.0 * mean_per_leg * rate / 250.0:+.2f}% of it)")
    print(f"  clip doubling delta vs $9.92: point ${mean_per_leg - 9.92 * s['roi_pct'] / 100.0:+.2f}/leg, "
          f"${(mean_per_leg - 9.92 * s['roi_pct'] / 100.0) * rate:+.2f}/day")

    # --- F. SIZING: BAND CLIP MAP vs FILLED EXCESS / f* / CAPITAL-DAYS ----------------
    print("\n=== F. SIZING vs EDGE (short-TTR C-200 filled; basis OUTCOME for excess) ===")
    print("  [basis OUTCOME: hit% = OutcomeReview.finalOutcome matches the leg's outcome; "
          "excess = hit - mean entryPrice in pp; break-even hit rate = entry price; "
          "population = short-TTR C-200 (all-intent and filled subsets); clock = openedAt; "
          "level = one deduped leg]")
    print("  band       n    hit%   px     excess   CI95            f*%   live$/leg  roi%   pnl/cap-day")
    ss = [r for r in rows if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr"]
    sf = [r for r in ss if r["fillStatus"] == "filled"]
    for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
        sub = [r for r in sf if r["band"] == bl]
        if not sub:
            continue
        e = excess_ci(sub)
        s = stats(sub)
        fstar = kelly_f(e["excess_pp"], e["mean_px"]) if e else None
        cds = sum((r["simulatedPositionSize"] or 0) * (r["hold_d"] or 0) for r in sub
                  if r["hold_d"] is not None)
        live = sum(r["simulatedPositionSize"] for r in sub
                   if r["openedAt"] >= now - 30 * 86400000) / max(1, len(
                       [r for r in sub if r["openedAt"] >= now - 30 * 86400000]))
        print(f"  {bl:10s} {s['n']:3d} {e['hit_pct']:5.1f} {e['mean_px']:.3f} "
              f"{e['excess_pp']:+6.2f}pp [{e['ci'][0]:+6.2f},{e['ci'][1]:+6.2f}] "
              f"{fstar:+5.1f}  ${live:5.2f}    {s['roi_pct']:+5.1f}% "
              f"${s['pnl'] / cds if cds else 0:+.3f} (cd={cds:.0f})")
    lane_e = excess_ci(sf)
    lane_all = excess_ci(ss)
    print(f"  LANE all-intent n={lane_all['n']} hit={lane_all['hit_pct']}% px={lane_all['mean_px']:.3f} "
          f"excess={lane_all['excess_pp']:+.2f}pp CI={lane_all['ci']} headroom={lane_all['headroom_c']:+.1f}c")
    print(f"  LANE filled     n={lane_e['n']} hit={lane_e['hit_pct']}% px={lane_e['mean_px']:.3f} "
          f"excess={lane_e['excess_pp']:+.2f}pp CI={lane_e['ci']} headroom={lane_e['headroom_c']:+.1f}c")

    # --- G. SURVIVOR SCANS + VELOCITY + LADDER ----------------------------------------
    print("\n=== G. SURVIVOR SCAN (money: n>=50, ex-top5>0, CI low>0) ===")
    surv = []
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
                surv.append((lane, bl, s["n"]))
    print(f"  SURVIVORS (money): {surv if surv else 'NONE'}")

    print("\n=== H. CAPITAL VELOCITY + LADDER ===")
    for label, sub in (("short_ttr", [r for r in filled if r["lane"] == "short_ttr"]),
                       ("main", [r for r in filled if r["lane"] == "main"]),
                       ("all", filled)):
        cds = sum((r["simulatedPositionSize"] or 0) * (r["hold_d"] or 0)
                  for r in sub if r["hold_d"] is not None)
        holds = sorted(r["hold_d"] for r in sub if r["hold_d"] is not None)
        p = sum(r["realizedPnl"] or 0 for r in sub)
        med = holds[len(holds) // 2] if holds else None
        print(f"  {label:9s} n={len(sub):3d} pnl=${p:+8.2f} cap-days={cds:8.1f} "
              f"pnl/cap-day={p / cds if cds else 0:+.3f} median_hold={med if med is not None else 0:.2f}d")
    days_h = collections.defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        ts = r["closedAt"] or r["resolvedAt"]
        if not ts or ts < now - 9 * 86400000:
            continue
        key = dt.datetime.utcfromtimestamp(ts / 1000).strftime("%Y-%m-%d")
        days_h[key][0] += r["realizedPnl"] or 0
        if r["fillStatus"] == "filled":
            days_h[key][1] += r["realizedPnl"] or 0
    last7 = sorted(days_h)[-7:]
    print("  trailing 7 settled days (UTC):")
    for d in last7:
        print(f"    {d} all=${days_h[d][0]:+7.2f} filled=${days_h[d][1]:+7.2f}")
    print(f"  SUM all=${sum(days_h[d][0] for d in last7):+.2f} "
          f"filled=${sum(days_h[d][1] for d in last7):+.2f} vs rung $1,750")

    # --- I. CONTRADICTION -------------------------------------------------------------
    print("\n=== I. STANDARD FILL UNION (two committed artifacts, opposite verdicts) ===")
    with open(os.path.join(ROOT, "data", "standard-fill-stamp.jsonl")) as fh:
        o = json.loads(fh.readline())
    ur = o.get("unionRefutation") or {}
    with open(os.path.join(ROOT, "data", "standard-fill-stamp-union-refutation.json")) as fh:
        rr = json.load(fh)
    w = rr.get("widest") or {}
    print(f"  merge block (FIRST snapshot): n={ur.get('n')} meanMidC={ur.get('meanMidC')} fired={ur.get('fired')}")
    print(f"  refutation json (WIDEST)   : n={w.get('midN')} meanMidC={w.get('meanMidC')} fired={rr.get('fired')}")
    print(f"  agree on fired? {bool(ur.get('fired')) == bool(rr.get('fired'))}")

    # --- J. SELF-CHECKS ---------------------------------------------------------------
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
    check("vertical partition covers every settled leg",
          sum(1 for r in rows if r["vert"] in ("question", "sports", "esports", "other")) == len(rows))
    check("vertical pnl reconciles to filled book",
          abs(sum(stats([r for r in filled if r["vert"] == v])["pnl"]
                  for v in ("question", "sports", "esports", "other")) - stats(filled)["pnl"]) < 0.02)
    check("esports sub-0.20 + >=0.20 reconciles to esports cell",
          abs(s20["cost"] + sg20["cost"] - stats(esp)["cost"]) < 0.01
          and abs(s20["pnl"] + sg20["pnl"] - stats(esp)["pnl"]) < 0.01)
    check("ex-$100 + $100 tier reconciles to all filled",
          abs(stats(sub100)["cost"] + stats(w100)["cost"] - stats(filled)["cost"]) < 0.01
          and abs(stats(sub100)["pnl"] + stats(w100)["pnl"] - stats(filled)["pnl"]) < 0.01)
    check("v77 created before v78 created", v77_ms < rs_v[78]["createdAt"])
    check("v78 is active and doubles shortTtrPremiumBandFactor",
          v78_rules.get("shortTtrPremiumBandFactor") == 4
          and v77_rules.get("shortTtrPremiumBandFactor") == 2)
    check("v77 relax cohort is non-empty", len(cohort) > 0)
    check("v77 revert script writes BOTH fields (flagged as a trap)", both)
    check("STANDARD fill adjudication is still 0",
          all(r["fillStatus"] is None for r in rows if r["botId"] == "STANDARD"))
    cov = sum(1 for r in sf if r["wonOut"] is not None)
    print(f"  short-TTR C-200 filled outcome-label coverage: {cov}/{len(sf)} = {100.0 * cov / len(sf):.1f}%")
    check("outcome-label coverage on short-TTR C-200 filled >= 99%", cov / len(sf) >= 0.99)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
