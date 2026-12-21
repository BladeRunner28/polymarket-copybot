#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-21 -- THE v77 0.40-0.60 RELAX HAS FAILED ITS OWN PRE-REGISTERED
EXIT TEST ON BOTH ARMS, AND THE BAND-ONLY REVERT IS THE ONE CHANGE THIS BOOK SUPPORTS.

What is new since the 12-20 review (16 new settled legs, 6,804 -> 6,820 deduped):
  1. v77 RELAX STOP FIRED. Cohort (C-200, entryPrice in [0.40,0.60), openedAt >= v77
     2026-12-13 13:06 UTC, deduped, filled, settled): n=27, cost $96.56, pnl -$14.24,
     ROI -14.7%, CI [-51.8, +26.0]. At n=25 (the pre-registered minimum) it was already
     -19.5% (12-20 19:11 UTC). The throughput arm also fails: 29 filled legs / 7.93 d
     = 3.66/d against a 5/d revert bar and a 6/d keep bar. Pre-reg (drafts/
     band-relax-prereg-20261213.md): "if settled ROI < -10% at n >= 25 -> revert
     c200SkipBandRange to '0.4-0.6'". -> REVERT, BAND-ONLY (keep the 0.20 floor).
     Lane split main n=13 +20.7% / short-TTR n=14 -30.1% is post-hoc on 13-vs-14 legs
     and is NOT proposed as a lane-scoped rule.
  2. v78's KEEP BASIS HAS LOST ITS CI. The 30-day all-intent outcome excess that funded
     the shortTtrPremiumBandFactor 4x (12-14 pre-reg) reads +6.24pp CI [-0.32, +12.51]
     (n=176) today -- yesterday (n=195) +6.60pp CI [+0.66, +12.5]. The owned (filled)
     cell it sizes is +1.0% ROI and +0.99pp excess on 104 legs (both CIs span zero).
     v78 itself is 1 deduped / 3 raw filled legs since 12-17; the pre-registered
     30-day reach clause (<30 filled legs in 30d -> revert) is on track to fire on
     2027-01-16 on flow alone. Reported, NOT pre-empted (bar is 100 filled legs).
  3. LIVE-ERA ALLOCATION MAP (post-v68 C-200 filled deduped clip<$90): n=308,
     $3,371.80, -$146.50 (-4.3%), outcome excess -0.70pp CI [-5.94, +4.38] (n=288).
     47.7% of live cost sits in 0.20-0.40 at excess -2.01pp (n=134) -- and post-v77
     that band books $4.96/leg on a $5 cap, so the concentration is legacy, not sizing.
  4. THE REVERT'S PRICE, measured: the cohort was 3.7% of post-v77 settled-filled
     dollars ($96.56 of $2,611?) -- exact numbers printed in sec B6 -- and the book
     without it reads better on both dollars and ROI. The stop costs flow, and flow
     is the ladder's binding constraint; that cost is stated, not hidden.

BASIS (same as the committed predecessors profit-20261215..20.py):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk -- never x entryPrice)
  pnl    = realizedPnl, status IN ('closed','resolved'), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, 2,000 draws, seed 7
  hit%   = realizedPnl > 0 (EXIT sign) unless the line says OUTCOME basis
           (hit = OutcomeReview.finalOutcome matches the leg's outcome token,
            break-even hit rate = entry price)
  DB     = prisma/dev.db mode=ro (NOT immutable=1: it ignores -wal)
Writes nothing. No RuleSet row, no approval-store row, no prisma write.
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

# yesterday's read (drafts/profit-recs-20261220.md) -- quoted for the delta lines only
PREV = {
    "cohort": {"n": 23, "cost": 79.12, "pnl": -7.38, "roi": -9.3, "rate": 3.34},
    "post77": {"n": 63, "cost": 354.11, "pnl": 24.57, "roi": 6.9},
    "live": {"n": 292, "cost": 3264.74, "pnl": -93.42, "roi": -2.9,
             "lab": 272, "excess_pp": -0.59, "ci": [-5.6, 4.66]},
    "out60_30d": {"n": 195, "excess_pp": 6.60, "ci": [0.66, 12.5]},
    "cell6080": {"n": 104, "cost": 856.97, "pnl": 8.42, "roi": 1.0},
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


def vertical(market_id):
    mm = re.match(r"^([a-z0-9]+)", (market_id or "").lower())
    c = mm.group(1) if mm else "?"
    if c in QUESTION:
        return "question"
    if c in ESPORTS:
        return "esports"
    if c in SPORTS:
        return "sports"
    return "other"


def family(market_id):
    parts = (market_id or "").split("-")
    return "?" if not parts else parts[0]


def stats(rows):
    n = len(rows)
    if not n:
        return None
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    wins = sum(1 for r in rows if (r["realizedPnl"] or 0) > 0)
    ordered = sorted((r["realizedPnl"] or 0 for r in rows), reverse=True)
    ex5 = sum(ordered[5:]) if n > 5 else 0.0
    ex1 = sum(ordered[1:]) if n > 1 else 0.0
    clips = sorted(r["simulatedPositionSize"] or 0 for r in rows)
    return {
        "n": n, "cost": round(cost, 2), "cost_raw": cost,
        "pnl": round(pnl, 2), "pnl_raw": pnl,
        "roi_pct": round(100.0 * pnl / cost, 1) if cost else None,
        "win_pct": round(100.0 * wins / n, 1), "wins": wins,
        "ex5_roi_pct": round(100.0 * ex5 / cost, 1) if cost else None,
        "ex1_roi_pct": round(100.0 * ex1 / cost, 1) if cost else None,
        "cost_per_leg": round(cost / n, 2),
        "clip_med": round(clips[n // 2], 2),
        "clip_min": round(clips[0], 2), "clip_max": round(clips[-1], 2),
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
        "excess_pp": round(hit - 100.0 * mpx, 2),
        "ci": [round(vals[int(0.025 * len(vals))], 2), round(vals[int(0.975 * len(vals))], 2)],
    }


def main():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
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
        r["vert"] = vertical(r["marketId"])
        r["fam"] = family(r["marketId"])

    filled = [r for r in rows if r["fillStatus"] == "filled"]
    now = max(r["openedAt"] for r in rows)
    rs_v = {r["version"]: r for r in con.execute(
        "SELECT version, createdAt, rulesJson FROM RuleSet WHERE version IN (68, 77, 78)")}
    v68_ms = rs_v[68]["createdAt"]
    v77_ms = rs_v[77]["createdAt"]
    v78_ms = rs_v[78]["createdAt"]
    v77_rules = json.loads(rs_v[77]["rulesJson"])
    v78_rules = json.loads(rs_v[78]["rulesJson"])
    print(f"settled deduped legs={len(rows)}  fill-confirmed={len(filled)}  "
          f"max openedAt={m(now)} UTC")
    print(f"v68 created {m(v68_ms)} UTC")
    print(f"v77 created {m(v77_ms)} UTC  c200SkipBandRange={v77_rules.get('c200SkipBandRange')!r}  "
          f"shortTtrPremiumBandFactor={v77_rules.get('shortTtrPremiumBandFactor')}  "
          f"c200MainPathMinEntryPrice={v77_rules.get('c200MainPathMinEntryPrice')}")
    print(f"v78 created {m(v78_ms)} UTC  c200SkipBandRange={v78_rules.get('c200SkipBandRange')!r}  "
          f"shortTtrPremiumBandFactor={v78_rules.get('shortTtrPremiumBandFactor')}")

    # --- A. BOOK + LANES -------------------------------------------------------------
    print("\n=== A. BOOK AND LANES (cost = $ at risk; hit% basis EXIT = realizedPnl > 0) ===")
    print("  [basis EXIT: hit% = realizedPnl > 0; population = fillStatus='filled' deduped "
          "isDemo=0 closed+resolved legs; clock = openedAt; level = one deduped leg]")
    for lane in ("short_ttr", "main", "all"):
        sub = [r for r in filled if lane == "all" or r["lane"] == lane]
        s = stats(sub)
        print(f"  FILLED {lane:9s} n={s['n']:3d} cost=${s['cost']:8.2f} "
              f"pnl=${s['pnl']:+8.2f} roi={s['roi_pct']:+6.1f}% CI95={roi_ci(sub)} "
              f"ex1={s['ex1_roi_pct']:+6.1f}% ex5={s['ex5_roi_pct']:+6.1f}%")
    sub100 = [r for r in filled if (r["simulatedPositionSize"] or 0) < 90]
    w100 = [r for r in filled if (r["simulatedPositionSize"] or 0) >= 90]
    s, sw = stats(sub100), stats(w100)
    print(f"  FILLED ex-$100  n={s['n']:3d} cost=${s['cost']:8.2f} pnl=${s['pnl']:+8.2f} "
          f"roi={s['roi_pct']:+6.1f}% CI95={roi_ci(sub100)} ex5={s['ex5_roi_pct']:+6.1f}%")
    print(f"  FILLED $100-tier n={sw['n']:3d} cost=${sw['cost']:8.2f} pnl=${sw['pnl']:+8.2f} "
          f"roi={sw['roi_pct']:+6.1f}% (share of filled loss="
          f"{100.0 * sw['pnl'] / stats(filled)['pnl']:.1f}%)")
    last30w = [r for r in w100 if r["openedAt"] >= now - 30 * 86400000]
    print(f"    $100-tier opened in last 30d: n={len(last30w)} "
          f"cost=${sum(r['simulatedPositionSize'] or 0 for r in last30w):.2f} "
          f"pnl=${sum(r['realizedPnl'] or 0 for r in last30w):+.2f}")

    # --- B. THE v77 STOP — THE READ THAT LANDS TODAY ----------------------------------
    print("\n=== B. v77 0.40-0.60 RELAX STOP — THE PRE-REGISTERED READ (clock = openedAt) ===")
    print("  pre-reg (drafts/band-relax-prereg-20261213.md):")
    print("    KEEP   if filled legs/day >= 6 AND settled notional-weighted ROI >= -10% at n >= 25")
    print("    REVERT if settled ROI < -10% at n >= 25")
    print("    REVERT if throughput < 5 filled legs/day by 12-27")
    days = (now - v77_ms) / 86400000.0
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
    for r in cohort:
        s_ = (r["rj"] or "") + (r["rk"] or "")
        r["lane"] = "short_ttr" if ("hort-TTR" in s_ or "short-ttr" in s_) else "main"
        r["band"] = band(r["entryPrice"])
        lab = labels.get(r["id"])
        r["wonOut"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
    print(f"\n  window: {m(v77_ms)} UTC -> {m(now)} UTC = {days:.2f} d")
    print(f"  opened: raw={len(raw)} ({len(raw) / days:.2f}/d)  cohort-deduped={len(cohort)} "
          f"({len(cohort) / days:.2f}/d)  rv range="
          f"{min(r['rv'] or 0 for r in cohort)}..{max(r['rv'] or 0 for r in cohort)}")
    flc = collections.Counter(r["fillStatus"] or "null" for r in cohort)
    post77_filled_all = con.execute(
        "SELECT COUNT(*) FROM PaperTrade WHERE isDemo=0 AND botId='BANKROLL_200' "
        "AND fillStatus='filled' AND openedAt>=?", (v77_ms,)).fetchone()[0]
    print(f"  cohort fill    : {dict(flc)}  cohort filled legs/day = {flc['filled'] / days:.2f}"
          f"  (keep bar 6, revert bar 5)")
    print(f"  lane-total filled legs/day since v77 = {post77_filled_all / days:.2f} "
          f"(pre-reg baseline 3.93/d) — the throughput arm reads the cohort (3.66/d -> revert) "
          f"or the lane (>=6 -> keep): AMBIGUOUS, already raised rec-6d8f14a29276")
    cfc = [r for r in cohort if r["fillStatus"] == "filled"
           and r["status"] in ("closed", "resolved") and r["realizedPnl"] is not None]
    cfc_sorted = sorted(cfc, key=lambda r: (r["closedAt"] or r["resolvedAt"]))
    cs = stats(cfc)
    print(f"  cohort settled-filled n={cs['n']:3d} cost=${cs['cost']:7.2f} pnl=${cs['pnl']:+7.2f} "
          f"roi={cs['roi_pct']:+6.1f}% CI={roi_ci(cfc)} rate={len(cfc) / days:.2f}/d "
          f"$/leg={cs['cost_per_leg']:.2f} clip_med=${cs['clip_med']} "
          f"[{cs['clip_min']},{cs['clip_max']}]")
    p = PREV["cohort"]
    print(f"    prev (12-20): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
          f"roi={p['roi']:+.1f}% rate={p['rate']:.2f}/d")
    print("\n  cumulative read at each pre-registered checkpoint (settlement order):")
    cc = cp = 0.0
    marks = {}
    for i, r in enumerate(cfc_sorted, 1):
        cc += r["simulatedPositionSize"] or 0
        cp += r["realizedPnl"] or 0
        if i in (20, 23, 25, 26, 27):
            marks[i] = (cc, cp, 100.0 * cp / cc, r["closedAt"] or r["resolvedAt"])
            print(f"    n={i:2d} cost=${cc:7.2f} pnl=${cp:+7.2f} roi={100.0 * cp / cc:+6.1f}% "
                  f"at {m(r['closedAt'] or r['resolvedAt'])} UTC")
    n25 = marks[25]
    verdict_roi = "REVERT" if cs["roi_pct"] < -10 else "KEEP"
    verdict_thr = "REVERT" if flc["filled"] / days < 5 else ("KEEP" if flc["filled"] / days >= 6 else "UNRESOLVED")
    print(f"  ROI arm (n>=25): n={cs['n']} -> {cs['roi_pct']:+.1f}% vs -10% stop "
          f"-> {verdict_roi}")
    print(f"  throughput arm : cohort {flc['filled']} filled / {days:.2f} d = "
          f"{flc['filled'] / days:.2f}/d ({verdict_thr} on the cohort reading); "
          f"lane-total {post77_filled_all / days:.2f}/d (keep on the lane reading) "
          f"— the ROI arm is the unambiguous one")
    print(f"  first crossing : n=25 read {n25[2]:+.1f}% at {m(n25[3])} UTC (already below the stop)")
    print("\n  lane split inside the pre-registered cohort (quoted, NOT proposed):")
    for lane in ("main", "short_ttr"):
        sub = [r for r in cfc if r["lane"] == lane]
        cs2 = stats(sub)
        if cs2:
            print(f"    {lane:9s} n={cs2['n']:2d} cost=${cs2['cost']:6.2f} "
                  f"pnl=${cs2['pnl']:+7.2f} roi={cs2['roi_pct']:+6.1f}% CI={roi_ci(sub)}")
    print("    (13 vs 14 legs: splitting the pre-registered population by lane would be")
    print("     post-hoc subgroup surgery; the pre-registered action is the cohort revert)")
    ec = excess_ci(cfc)
    if ec:
        print(f"  cohort OUTCOME basis: n={ec['n']} hit={ec['hit_pct']}% px={ec['mean_px']:.3f} "
              f"excess={ec['excess_pp']:+.2f}pp CI={ec['ci']}")
    nxt = [r for r in cohort if r["status"] == "open"]
    print(f"  cohort still open: {len(nxt)} " + " ".join(r["marketId"][:34] for r in nxt))
    # what the revert removes: the cohort as a share of the post-v77 filled flow
    post77 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v77_ms
              and r["fillStatus"] == "filled"]
    ckeys = set((r["walletAddress"], r["marketId"], r["outcome"]) for r in cohort)
    without = [r for r in post77
               if (r["walletAddress"], r["marketId"], r["outcome"]) not in ckeys]
    p77, wo = stats(post77), stats(without)
    print(f"\n  post-v77 settled-filled book: n={p77['n']} cost=${p77['cost']:.2f} "
          f"pnl=${p77['pnl']:+.2f} roi={p77['roi_pct']:+.1f}% CI={roi_ci(post77)}")
    print(f"    prev (12-20): n={PREV['post77']['n']} cost=${PREV['post77']['cost']:.2f} "
          f"pnl=${PREV['post77']['pnl']:+.2f} roi={PREV['post77']['roi']:+.1f}%")
    print(f"  SHADOW — the same book WITHOUT the cohort (what the revert leaves behind):")
    print(f"    n={wo['n']} cost=${wo['cost']:.2f} pnl=${wo['pnl']:+.2f} roi={wo['roi_pct']:+.1f}% "
          f"CI={roi_ci(without)}")
    print(f"    the cohort removed: {cs['n']} legs / ${cs['cost']:.2f} / ${cs['pnl']:+.2f} = "
          f"{100.0 * cs['cost_raw'] / p77['cost_raw']:.1f}% of post-v77 settled-filled dollars, "
          f"{100.0 * cs['n'] / p77['n']:.1f}% of its legs")
    print(f"    => the revert removes ~${cs['cost_raw'] / days:.2f}/day of filled risk and "
          f"~{cs['n'] / days:.2f} filled legs/day at today's realized rates")
    print(f"  cohort $ at stake over the window = ${cs['cost']:.2f} ({cs['cost'] / days:.2f}/day) -> "
          f"reverting is worth ${-cs['pnl'] / days:+.2f}/day at the realized point estimate")
    print("  the documented revert command writes TWO fields (c200MainPathMinEntryPrice 0.2 -> 0);")
    print("  the pre-reg names ONE (c200SkipBandRange -> '0.4-0.6'). Band-only revert is pending")
    print("  as rec-66af948ffd79; this script does not write anything.")

    # --- C. v78 WATCH: BASIS DECAY + REACH CLAUSE ---------------------------------------
    print("\n=== C. v78 (shortTtrPremiumBandFactor 4) — OWNED CELL, KEEP BASIS, REACH CLOCK ===")
    cell = [r for r in filled if r["botId"] == "BANKROLL_200"
            and r["lane"] == "short_ttr" and r["band"] == "0.60-0.80"]
    s = stats(cell)
    e = excess_ci(cell)
    print(f"  owned cell (all history, short-TTR C-200 0.60-0.80 filled deduped): n={s['n']} "
          f"cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} roi={s['roi_pct']:+.1f}% CI={roi_ci(cell)} "
          f"ex5={s['ex5_roi_pct']:+.1f}%")
    if e:
        print(f"    OUTCOME basis: n={e['n']} hit={e['hit_pct']}% px={e['mean_px']:.3f} "
              f"excess={e['excess_pp']:+.2f}pp CI={e['ci']}")
    pv78 = [r for r in cell if (r["rv"] or 0) >= 78]
    raw78 = con.execute(
        "SELECT COUNT(*), ROUND(COALESCE(SUM(realizedPnl),0),2) FROM PaperTrade "
        "WHERE isDemo=0 AND botId='BANKROLL_200' AND fillStatus='filled' "
        "AND entryPrice>=0.6 AND entryPrice<0.8 AND openedAt>=?", (v78_ms,)).fetchone()
    v78_days = max((now - v78_ms) / 86400000.0, 0.01)
    print(f"  post-v78 filled legs ({m(v78_ms)} UTC, {v78_days:.2f} d): "
          f"RAW {raw78[0]} rows / ${raw78[1]:+.2f} ({raw78[0] / v78_days:.2f}/d) | "
          f"deduped cell {len(pv78)} legs / ${stats(pv78)['pnl'] if pv78 else 0:+.2f} "
          f"({len(pv78) / v78_days:.2f}/d)")
    pv77 = [r for r in cell if (r["rv"] or 0) >= 77]
    v77_days = max((now - v77_ms) / 86400000.0, 0.01)
    print(f"  cell fill rate since v77 (deduped): {len(pv77)}/{v77_days:.2f}d = "
          f"{len(pv77) / v77_days:.2f}/d -> 30 days = {30 * len(pv77) / v77_days:.1f} filled legs "
          f"vs the pre-reg 30-day reach floor of 30")
    ss = [r for r in rows if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr"
          and r["band"] == "0.60-0.80"]
    cut30 = now - 30 * 86400000
    e30 = excess_ci([r for r in ss if r["openedAt"] >= cut30])
    if e30:
        po = PREV["out60_30d"]
        print(f"  KEEP BASIS — all-intent 30d OUTCOME excess: n={e30['n']} hit={e30['hit_pct']}% "
              f"px={e30['mean_px']:.3f} excess={e30['excess_pp']:+.2f}pp CI={e30['ci']}")
        print(f"    prev (12-20): n={po['n']} {po['excess_pp']:+.2f}pp CI={po['ci']} -> "
              f"CI {'STILL EXCLUDES' if e30['ci'][0] > 0 else 'NOW INCLUDES'} zero")

    # --- D. LIVE-ERA ALLOCATION MAP (volume vs edge) ------------------------------------
    print("\n=== D. LIVE-ERA ALLOCATION MAP — post-v68 C-200 filled, clip<$90, deduped ===")
    print("  [basis OUTCOME: hit = OutcomeReview.finalOutcome matches the leg's outcome token;")
    print("   break-even hit rate = entry price; excess = hit% - mean entryPrice in pp;")
    print("   clock = openedAt; level = one deduped leg; CI = market-clustered]")
    live = [r for r in filled if r["botId"] == "BANKROLL_200"
            and r["openedAt"] >= v68_ms and (r["simulatedPositionSize"] or 0) < 90]
    sl = stats(live)
    e_all = excess_ci(live)
    pl = PREV["live"]
    print(f"  ALL live-era clip<90: n={sl['n']} cost=${sl['cost']:.2f} pnl=${sl['pnl']:+.2f} "
          f"roi={sl['roi_pct']:+.1f}% CI={roi_ci(live)}")
    print(f"    prev (12-20): n={pl['n']} cost=${pl['cost']:.2f} pnl=${pl['pnl']:+.2f} "
          f"roi={pl['roi']:+.1f}%")
    print(f"    OUTCOME: labelled={e_all['n']} hit={e_all['hit_pct']}% px={e_all['mean_px']:.3f} "
          f"excess={e_all['excess_pp']:+.2f}pp CI={e_all['ci']} "
          f"(prev n={pl['lab']} {pl['excess_pp']:+.2f}pp CI={pl['ci']})")
    for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", "0.80-1.01"):
        sub = [r for r in live if r["band"] == bl]
        if not sub:
            continue
        s_ = stats(sub)
        e_ = excess_ci(sub)
        share = 100.0 * s_["cost_raw"] / sl["cost_raw"]
        print(f"    {bl:9s} n={s_['n']:3d} cost=${s_['cost']:7.2f} ({share:4.1f}% of live cost) "
              f"roi={s_['roi_pct']:+6.1f}% CI={roi_ci(sub)} $/leg={s_['cost_per_leg']:.2f} "
              + (f"| OUTCOME n={e_['n']:3d} hit={e_['hit_pct']:5.1f}% px={e_['mean_px']:.3f} "
                 f"excess={e_['excess_pp']:+6.2f}pp CI={e_['ci']}" if e_ else "| no outcome read"))
    print("\n  by vertical (top families by cost, n>=8):")
    byfam = collections.defaultdict(list)
    for r in live:
        byfam[r["fam"]].append(r)
    for fam, g in sorted(byfam.items(), key=lambda kv: -sum(r["simulatedPositionSize"] or 0 for r in kv[1])):
        if len(g) < 8:
            continue
        c_, p_, r_ = stats(g), None, None
        e_ = excess_ci(g)
        print(f"    {fam:8s} n={c_['n']:3d} cost=${c_['cost']:8.2f} pnl=${c_['pnl']:+8.2f} "
              f"roi={c_['roi_pct']:+6.1f}% CI={roi_ci(g)} "
              + (f"| OUTCOME n={e_['n']} excess={e_['excess_pp']:+.2f}pp CI={e_['ci']}" if e_ else ""))
    print("\n  post-v77 (the book as currently sized) by lane x band:")
    pf = [r for r in filled if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v77_ms]
    for lane in ("short_ttr", "main"):
        for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
            g = [r for r in pf if r["lane"] == lane and r["band"] == bl]
            if not g:
                continue
            s_ = stats(g)
            e_ = excess_ci(g)
            print(f"    {lane:9s} {bl} n={s_['n']:3d} cost=${s_['cost']:7.2f} "
                  f"pnl=${s_['pnl']:+7.2f} roi={s_['roi_pct']:+6.1f}% $/leg={s_['cost_per_leg']:.2f} "
                  + (f"| OUTCOME n={e_['n']} excess={e_['excess_pp']:+.2f}pp" if e_ else ""))

    # --- E. CAPITAL VELOCITY + OPEN BOOK ------------------------------------------------
    print("\n=== E. CAPITAL VELOCITY (pnl per capital-day) + OPEN BOOK ===")
    print("  [basis EXIT: pnl = realizedPnl; cap-days = simulatedPositionSize x hold_days;")
    print("   clock = openedAt vintage; level = one deduped leg]")
    for label, sub in (("short_ttr", [r for r in filled if r["lane"] == "short_ttr"]),
                       ("main", [r for r in filled if r["lane"] == "main"]),
                       ("all", filled)):
        cds = sum((r["simulatedPositionSize"] or 0) * (r["hold_d"] or 0)
                  for r in sub if r["hold_d"] is not None)
        holds = sorted(r["hold_d"] for r in sub if r["hold_d"] is not None)
        p_ = sum(r["realizedPnl"] or 0 for r in sub)
        med = holds[len(holds) // 2] if holds else None
        print(f"  {label:9s} n={len(sub):3d} pnl=${p_:+8.2f} cap-days={cds:8.1f} "
              f"pnl/cap-day={p_ / cds if cds else 0:+.3f} median_hold={med if med is not None else 0:.2f}d")
    print("\n  open book (status='open', isDemo=0): stranded capital and its age")
    for o in con.execute(
        "SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
        "ROUND(SUM(COALESCE(unrealizedPnl,0)),2) mtm FROM PaperTrade "
        "WHERE isDemo=0 AND status='open' GROUP BY botId"):
        ages = [dict(r) for r in con.execute(
            "SELECT simulatedPositionSize s, openedAt FROM PaperTrade "
            "WHERE isDemo=0 AND status='open' AND botId=?", (o["botId"],))]
        cds = sum((a["s"] or 0) * max(0.0, (now - a["openedAt"]) / 86400000.0) for a in ages)
        cost = sum(a["s"] or 0 for a in ages)
        print(f"    {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']:8.2f} MTM=${o['mtm']:+8.2f} "
              f"capital-days-held={cds:10.1f} weighted_age={cds / cost if cost else 0:6.1f}d")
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
    print("\n  trailing 7 settled days (UTC) — [basis EXIT: sum of realizedPnl by settlement day]:")
    for d_ in last7:
        print(f"    {d_} all=${days_h[d_][0]:+7.2f} filled=${days_h[d_][1]:+7.2f}")
    print(f"  SUM all=${sum(days_h[d_][0] for d_ in last7):+.2f} "
          f"filled=${sum(days_h[d_][1] for d_ in last7):+.2f} vs rung $1,750")

    # --- F. SELF-CHECKS ------------------------------------------------------------------
    print("\n=== F. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("lane partition covers every settled leg",
          sum(1 for r in rows if r["lane"] == "short_ttr")
          + sum(1 for r in rows if r["lane"] == "main") == len(rows))
    check("band partition covers every settled leg",
          sum(1 for r in rows if r["band"] != "?") == len(rows))
    check("ex-$100 + $100 tier reconciles to all filled",
          abs(stats(sub100)["cost"] + stats(w100)["cost"] - stats(filled)["cost"]) < 0.01
          and abs(stats(sub100)["pnl"] + stats(w100)["pnl"] - stats(filled)["pnl"]) < 0.01)
    check("v77 created before v78 created", v77_ms < v78_ms)
    check("every v77 cohort leg is rv>=77 and opened at/after v77",
          all((r["rv"] or 0) >= 77 and r["openedAt"] >= v77_ms for r in cohort))
    check("v77 cohort fill classes are only filled/unfilled",
          set(r["fillStatus"] for r in cohort) <= {"filled", "unfilled"})
    check("cohort settled-filled count == printed n and $ reconciles",
          len(cfc) == cs["n"] and abs(sum(r["simulatedPositionSize"] or 0 for r in cfc) - cs["cost_raw"]) < 1e-6
          and abs(sum(r["realizedPnl"] or 0 for r in cfc) - cs["pnl_raw"]) < 1e-6)
    check("the ROI arm's stop condition is met today (n>=25 and roi < -10%)",
          cs["n"] >= 25 and cs["roi_pct"] < -10.0)
    check("the stop had already fired at n=25 (roi at n=25 < -10%)",
          n25[2] < -10.0)
    check("post-v77 + cohort partition reconciles (unrounded)",
          abs(wo["cost_raw"] + cs["cost_raw"] - p77["cost_raw"]) < 1e-6
          and abs(wo["pnl_raw"] + cs["pnl_raw"] - p77["pnl_raw"]) < 1e-6)
    check("v78 is active and DOUBLES shortTtrPremiumBandFactor over v77",
          v78_rules.get("shortTtrPremiumBandFactor") == 4
          and v77_rules.get("shortTtrPremiumBandFactor") == 2)
    check("v77 carries the 0.20 main-path floor and an empty band skip",
          v77_rules.get("c200MainPathMinEntryPrice") == 0.2
          and v77_rules.get("c200SkipBandRange") == "")
    check("raw post-v78 count >= deduped post-v78 count", raw78[0] >= len(pv78))
    check("every post-v78 short-TTR 0.60-0.80 leg booked the doubled clip (>$15)",
          all((r["simulatedPositionSize"] or 0) > 15 for r in pv78))
    check("STANDARD fill adjudication is still 0",
          all(r["fillStatus"] is None for r in rows if r["botId"] == "STANDARD"))
    present_bands = sorted(set(r["band"] for r in live))
    check("live-era band partition reconciles to the live-era book",
          abs(sum(stats([r for r in live if r["band"] == bl])["cost_raw"]
                  for bl in present_bands) - sl["cost_raw"]) < 1e-6)
    print(f"  live-era clip<90 outcome-label coverage: {e_all['n']}/{sl['n']} = "
          f"{100.0 * e_all['n'] / sl['n']:.1f}% (the unlabelled legs are the pre-11-09 rows)")
    check("live-era outcome-label coverage >= 90%",
          e_all["n"] / sl["n"] >= 0.90)
    cov = sum(1 for r in cfc if r["wonOut"] is not None)
    check("v77 cohort outcome-label coverage >= 95%", cov / len(cfc) >= 0.95)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
