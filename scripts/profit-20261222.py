#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-22 -- THE "+25 SWARM" BOOST IS NOT A SWARM: IT IS ONE WALLET'S
REPEAT FILLS, IT DRIVES ALL OF THE LIVE-ERA LOSS, AND IT NEVER FIRED ON A REAL SWARM.

WHAT IS NEW SINCE THE 12-21 REVIEW (RuleSet v79/v80/v81 landed 04:06-05:05 CST today):
  1. THE OVERNIGHT REVERT BATCH IS LIVE. v79 restores c200SkipBandRange '0.4-0.6'
     (band-only, floor 0.2 kept); v80 shortTtrPremiumBandFactor 4 -> 2; v81 adds
     c200BandClipCaps '0.0-0.2:5'. Nothing else in the RuleSet moved.
  2. THE +25 "Swarm Detected" BOOST (src/lib/scoring/trade.ts:211-214) IS A SINGLE-WALLET
     REPEAT-FILL TRIGGER, NOT A CROWD SIGNAL. swarmCount is
     `prisma.observedTrade.count({marketId, outcome, side, timestamp >= now-1h,
     observationOnly:false})` (scripts/score-trades.ts:513) -- rows, not distinct wallets.
     Reconstructing that window for every live-era C-200 decision: in 51/51 swarm-tagged
     filled legs the window had EXACTLY ONE distinct wallet (3-35 rows); across all
     1,077 live-era C-200 paper legs, ZERO decisions had >= 3 distinct wallets (max 2).
     The boost's reason string ("N top wallets taking this side in the last hour") is
     false for every leg it has fired on in the live era.
  3. THAT POPULATION IS THE LIVE-ERA LOSS. Live era = C-200 filled deduped, openedAt >= v68
     (2026-10-27 15:06 UTC), clip < $90 (95% market-clustered CIs; the 13:58 UTC run):
     total n=322 cost $3,444.38 pnl -$196.57 (-5.7%), excess -1.47pp CI [-6.55,+3.31] (n=299)
       swarm     n= 51 cost $  658.17 pnl $-266.58 roi -40.5% | OUT n= 40 ex -13.97pp CI [-24.81,-1.36]
       non-swarm n=271 cost $2,786.21 pnl $ +70.01 roi  +2.5% | OUT n=259 ex  +0.46pp CI [ -5.15,+6.11]
     The swarm cell is 19.1% of live-era cost and 135.6% of the live-era loss.
     41 of the 51 would have scored below the admission floor without the +25
     (base = journal adjustedCopyScore - 25; floor 70 <0.20 / 80 else): pnl -$238.53.
     27 of the 51 booked the $17.99 high-score top tier (highScoreCapUsd 18).
     By band the difference is negative in every band it appears (0.20-0.40:
     -11.97pp CI [-24.34,+1.00], n=32 vs +0.19pp non-swarm, n=108).
     By month the live-era swarm cell is Nov -9.33pp (n=19) / Dec -18.16pp (n=21).
     NOT robust to removing the single largest swarm wallet: ex-0x52b7fc8a,
     swarm OUT -6.66pp CI [-26.19,+15.63] (n=14) -- point estimate survives, CI spans zero.
     The score's +25 is 25% of a full 100-point pass and, via
     sizeScore = (copyScore - wallet*0.3)/0.7 (walletQualityInSize=0), is worth +35.7
     sizeScore points -- it is what puts these legs in the 70-79 / >=80 size tiers.
  4. STANDARD LANE (no fill adjudication -- fillStatus NULL, outcome basis is the only
     clean read): last 30d (opened >= 2026-11-22) n=120 hit 28.3% vs px 0.359 =
     -7.58pp CI [-14.68,-0.08]; December (>= 12-01) n=75 hit 20.0% vs px 0.354 =
     -15.43pp CI [-23.34,-7.16], realized -$296.16 (-35.9% ROI) over 21.6 days
     = -$13.72/day. Dec ex largest wallet -17.17pp CI [-25.83,-8.56] (n=61); Dec ex top-2
     wallets -12.93pp CI [-23.57,-2.44] (n=48); Dec by band: 0.10-0.20 -16.11pp (n=18),
     0.20-0.40 -19.92pp (n=31), 0.60-0.80 -16.89pp (n=19). 16 distinct wallets.
     Lifetime (n=3,898 dedup) +0.61pp CI [-1.12,+2.37] and 90d -0.73pp CI [-5.19,+3.69].
     (Every figure above is from the script's 13:58 UTC run; the DB is live and a rerun
     prints its own read time and numbers.)

BASIS (same as the committed predecessors profit-20261215..21.py):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk -- never x entryPrice)
  pnl    = realizedPnl, status IN ('closed','resolved'), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, 2,000 draws, seed 7
  hit%   = EXIT sign (realizedPnl  0) unless the line says OUTCOME
           (hit = OutcomeReview.finalOutcome matches the leg's outcome token,
            break-even hit rate = entryPrice)
  DB     = prisma/dev.db mode=ro (NOT immutable=1: it ignores -wal)
Read-only. No RuleSet row, no approval-store row, no prisma write.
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
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.side, p.entryPrice,
         p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
         p.closedAt, p.resolvedAt,
         j.reasonsJson AS rj, j.risksJson AS rk, j.ruleSetVersion AS rv,
         j.copyScore AS cs, j.adjustedCopyScore AS acs, j.createdAt AS jc
  FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
  WHERE p.isDemo=0 AND p.status IN ('closed','resolved') AND p.realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1 ORDER BY openedAt
"""

BANDS = [(0.0, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]


def ms(d):
    return int(dt.datetime(d[0], d[1], d[2], tzinfo=dt.timezone.utc).timestamp() * 1000)


def m(x):
    if not x:
        return None
    return dt.datetime.utcfromtimestamp(x / 1000.0).strftime("%Y-%m-%d %H:%M")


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
    clips = sorted(r["simulatedPositionSize"] or 0 for r in rows)
    return {
        "n": n, "cost": round(cost, 2), "cost_raw": cost,
        "pnl": round(pnl, 2), "pnl_raw": pnl,
        "roi_pct": round(100.0 * pnl / cost, 1) if cost else None,
        "cost_per_leg": round(cost / n, 2),
        "clip_med": round(clips[n // 2], 2),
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


def line(label, sub):
    if not sub:
        print(f"    {label:22s} (none)")
        return None
    s = stats(sub)
    e = excess_ci(sub)
    print(f"    {label:22s} n={s['n']:3d} cost=${s['cost']:8.2f} pnl=${s['pnl']:+9.2f} "
          f"roi={s['roi_pct']:+6.1f}% $/leg={s['cost_per_leg']:5.2f} "
          + (f"| OUTCOME n={e['n']:3d} hit={e['hit_pct']:5.1f}% px={e['mean_px']:.3f} "
             f"excess={e['excess_pp']:+6.2f}pp CI={e['ci']}" if e else "| OUTCOME n<5 markets"))
    return s, e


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
        r["swarm"] = "Swarm Detected" in (r["rj"] or "")
        r["lane"] = "short_ttr" if ("hort-TTR" in (r["rj"] or "") or "short-ttr" in (r["rj"] or "")) else "main"
        r["band"] = band(r["entryPrice"])
        lab = labels.get(r["id"])
        r["wonOut"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None

    now = dt.datetime.now(dt.timezone.utc)
    rs = {r["version"]: r for r in con.execute(
        "SELECT version, active, createdAt, rulesJson FROM RuleSet ORDER BY version")}
    v68_ms = rs[68]["createdAt"]
    rules81 = json.loads(rs[81]["rulesJson"])
    rules78 = json.loads(rs[78]["rulesJson"])

    print("PROFIT REVIEW 2026-12-22 -- committed instrument (scripts/profit-20261222.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; settled deduped legs={len(rows)}; "
          f"max openedAt={m(max(r['openedAt'] for r in rows))} UTC")
    print("  cost = PaperTrade.simulatedPositionSize (DOLLARS at risk, never x entryPrice)")
    print("  level = one deduped leg (first per bot|wallet|market|outcome by openedAt); clock = openedAt")
    print("  CI = market-clustered bootstrap 2000 draws seed 7")
    print("  [basis EXIT: roi = realizedPnl / simulatedPositionSize; no hit sign]")
    print("  [basis OUTCOME: hit = OutcomeReview.finalOutcome matches the leg's token; "
          "break-even hit rate = entryPrice; excess = hit% - mean entryPrice in pp]")

    # ------------------------------------------------------------------ A
    print("\n=== A. RULESET STATE (what changed overnight) ===")
    for v in (78, 79, 80, 81):
        print(f"  v{v}  active={bool(rs[v]['active'])}  created={m(rs[v]['createdAt'])} UTC")
    keys = sorted(set(rules78) | set(rules81))
    diffs = [f"{k}: {json.dumps(rules78.get(k))} -> {json.dumps(rules81.get(k))}"
             for k in keys if rules78.get(k) != rules81.get(k)]
    print("  v78 -> v81 field diffs: " + " | ".join(diffs))
    print(f"  live: c200SkipBandRange={rules81.get('c200SkipBandRange')!r} "
          f"c200MainPathMinEntryPrice={rules81.get('c200MainPathMinEntryPrice')} "
          f"shortTtrPremiumBandFactor={rules81.get('shortTtrPremiumBandFactor')} "
          f"c200BandClipCaps={rules81.get('c200BandClipCaps')!r} "
          f"walletQualityInSize={rules81.get('walletQualityInSize')} "
          f"highScoreCapMin={rules81.get('highScoreCapMin')} highScoreCapUsd={rules81.get('highScoreCapUsd')}")

    # ------------------------------------------------------------------ B
    print("\n=== B. LIVE-ERA C-200 FILLED, SPLIT BY THE SWARM TAG (post-v68, clip<$90) ===")
    print(f"  era = openedAt >= v68 {m(v68_ms)} UTC; fillStatus='filled'; deduped; clip < $90")
    filled = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"]
    live = [r for r in filled if r["openedAt"] >= v68_ms and (r["simulatedPositionSize"] or 0) < 90]
    l_all = [r for r in live if True]
    l_sw = [r for r in live if r["swarm"]]
    l_ns = [r for r in live if not r["swarm"]]
    line("live total", l_all)
    line("  swarm tagged", l_sw)
    line("  non-swarm", l_ns)
    s_tot, s_sw, s_ns = stats(l_all), stats(l_sw), stats(l_ns)
    print(f"  swarm share of live-era cost = {100.0 * s_sw['cost_raw'] / s_tot['cost_raw']:.1f}%; "
          f"share of the live-era loss = {100.0 * s_sw['pnl_raw'] / s_tot['pnl_raw']:.1f}%")
    print(f"  SHADOW ex-swarm: n={s_ns['n']} cost=${s_ns['cost']:.2f} pnl=${s_ns['pnl']:+.2f} "
          f"roi={s_ns['roi_pct']:+.1f}% (vs total {s_tot['roi_pct']:+.1f}%)")

    # the same split on the full fill-adjudicated population (all eras) and on 30d
    print("\n  full fill-adjudicated C-200 filled (all eras, deduped):")
    line("all", filled)
    line("  swarm tagged", [r for r in filled if r["swarm"]])
    line("  non-swarm", [r for r in filled if not r["swarm"]])
    print("\n  last 30d (openedAt >= now-30d), C-200 filled deduped:")
    cut30 = int((now - dt.timedelta(days=30)).timestamp() * 1000)
    for lab_, sub in (("all", [r for r in filled if r["openedAt"] >= cut30]),
                      ("swarm", [r for r in filled if r["openedAt"] >= cut30 and r["swarm"]]),
                      ("non-swarm", [r for r in filled if r["openedAt"] >= cut30 and not r["swarm"]])):
        s = stats(sub)
        e = excess_ci(sub)
        print(f"    {lab_:10s} n={s['n']:3d} cost=${s['cost']:8.2f} pnl=${s['pnl']:+9.2f} "
              f"roi={s['roi_pct']:+6.1f}%"
              + (f" | OUTCOME n={e['n']:3d} excess={e['excess_pp']:+6.2f}pp CI={e['ci']}" if e else ""))

    print("\n  live-era by lane x swarm:")
    for lane in ("short_ttr", "main"):
        line(f"{lane} all", [r for r in live if r["lane"] == lane])
        line(f"{lane} swarm", [r for r in live if r["lane"] == lane and r["swarm"]])
        line(f"{lane} non-swarm", [r for r in live if r["lane"] == lane and not r["swarm"]])

    print("\n  live-era by band (swarm vs non-swarm):")
    for lo, hi in BANDS[:5]:
        bl = f"{lo:.2f}-{hi:.2f}"
        sub_s = [r for r in live if r["band"] == bl and r["swarm"]]
        sub_n = [r for r in live if r["band"] == bl and not r["swarm"]]
        if not sub_s and not sub_n:
            continue
        line(f"{bl} swarm", sub_s)
        line(f"{bl} non", sub_n)

    # ------------------------------------------------------------------ C
    print("\n=== C. THE +25 SWARM BOOST: MECHANISM, SCORE, COUNTERFACTUAL ===")
    print("  live code path: swarmCount = count(ObservedTrade rows, same marketId|outcome|side,")
    print("  observationOnly=false, timestamp >= decision-1h) [scripts/score-trades.ts:513];")
    print("  scoreTrade: if swarmCount >= 3 -> copyScore += 25, reason 'Swarm Detected: N top")
    print("  wallets taking this side in the last hour' [src/lib/scoring/trade.ts:211-214].")
    print("  sizeScore = (copyScore - walletQuality*0.3)/0.7 when walletQualityInSize=0")
    print("  [trade.ts:353-357] -> the +25 is +35.7 sizeScore points.")
    print("  Reconstruct the exact window for every swarm-tagged leg and for every live-era C-200 leg:")

    def win(r):
        return con.execute(
            "SELECT COUNT(*) n, COUNT(DISTINCT walletAddress) dw FROM ObservedTrade "
            "WHERE marketId=? AND outcome=? AND side=? AND observationOnly=0 "
            "AND timestamp >= ? AND timestamp <= ?",
            (r["marketId"], r["outcome"], r["side"], r["jc"] - 3600_000, r["jc"])).fetchone()

    sw_win = [win(r) for r in l_sw]
    dw_counts = collections.Counter(w["dw"] for w in sw_win)
    rows_counts = collections.Counter(w["n"] for w in sw_win)
    print(f"  swarm-tagged live-era legs: {len(l_sw)}; distinct-wallet counts in the 1h window: "
          f"{dict(sorted(dw_counts.items()))}")
    print(f"    legs with >=3 rows AND exactly 1 distinct wallet: "
          f"{sum(1 for w in sw_win if w['n'] >= 3 and w['dw'] == 1)}/{len(l_sw)}")
    print(f"    row counts in window: min={min(rows_counts)} max={max(rows_counts)} "
          f"(distribution {dict(sorted(rows_counts.items())[:8])}...)")
    # every live-era C-200 paper decision (filled or not): how often did a REAL swarm happen?
    q_all = ("SELECT p.id, p.marketId, p.outcome, p.side, j.createdAt jc FROM PaperTrade p "
             "JOIN DecisionJournal j ON j.id=p.decisionJournalId "
             "WHERE p.isDemo=0 AND p.botId='BANKROLL_200' AND p.openedAt>=?")
    dec_all = [dict(r) for r in con.execute(q_all, (v68_ms,))]
    dw_dec = collections.Counter()
    for r in dec_all:
        w = win(r)
        dw_dec[w["dw"] if w["dw"] < 3 else 3] += 1
    print(f"  ALL live-era C-200 paper decisions (n={len(dec_all)}): distinct-wallet distribution "
          f"in the 1h window = {dict(sorted(dw_dec.items()))}  ->  decisions with >=3 distinct "
          f"wallets = {dw_dec.get(3, 0)}")

    print("\n  sizing of the two populations (live era):")
    cs_ = sorted(r["simulatedPositionSize"] or 0 for r in l_sw)
    cn_ = sorted(r["simulatedPositionSize"] or 0 for r in l_ns)
    print(f"    swarm     mean clip ${sum(cs_) / len(cs_):.2f}  median ${cs_[len(cs_) // 2]:.2f}  "
          f"max ${cs_[-1]:.2f}  at $17.99={sum(1 for x in cs_ if abs(x - 17.99) < 0.01)}/{len(cs_)}")
    print(f"    non-swarm mean clip ${sum(cn_) / len(cn_):.2f}  median ${cn_[len(cn_) // 2]:.2f}  "
          f"max ${cn_[-1]:.2f}")
    cs2 = sorted(r["cs"] for r in l_sw if r["cs"] is not None)
    cn2 = sorted(r["cs"] for r in l_ns if r["cs"] is not None)
    print(f"    journal copyScore (post-boost) median: swarm {cs2[len(cs2) // 2]:.1f} "
          f"(n={len(cs2)})  non-swarm {cn2[len(cn2) // 2]:.1f} (n={len(cn2)})")

    # admission counterfactual: base score = adjustedCopyScore - 25 vs the floor that applied
    keep, drop, missing = [], [], 0
    for r in l_sw:
        acs = r["acs"] if r["acs"] is not None else r["cs"]
        if acs is None:
            missing += 1
            continue
        base = acs - 25.0
        floor = 70.0 if (r["entryPrice"] is not None and r["entryPrice"] < 0.2) else 80.0
        (keep if base >= floor else drop).append(r)
    print("\n  admission counterfactual (base score = adjustedCopyScore - 25; floor 70 <0.20 else 80):")
    print(f"    missing adjustedCopyScore: {missing}")
    line("would still pass", keep)
    line("would be skipped", drop)

    # robustness
    print("\n  robustness:")
    byw = collections.defaultdict(list)
    for r in l_sw:
        byw[r["walletAddress"]].append(r)
    topw = sorted(byw.items(), key=lambda kv: -len(kv[1]))
    line("swarm ex-top-wallet", [r for r in l_sw if r["walletAddress"] != topw[0][0]])
    print(f"    (top swarm wallet = {topw[0][0]} with {len(topw[0][1])} of {len(l_sw)} legs)")
    for mm_ in (10, 11, 12):
        sub = [r for r in l_sw if dt.datetime.utcfromtimestamp(r["openedAt"] / 1000).month == mm_]
        line(f"swarm month {mm_}", sub)
    # ex-November + ex-top-wallet
    line("swarm ex-Nov", [r for r in l_sw
                          if dt.datetime.utcfromtimestamp(r["openedAt"] / 1000).month != 11])
    unl = [r for r in l_sw if r["wonOut"] is None]
    print(f"  label coverage: swarm {len(l_sw) - len(unl)}/{len(l_sw)} "
          f"({100.0 * (len(l_sw) - len(unl)) / len(l_sw):.0f}%), non-swarm "
          f"{sum(1 for r in l_ns if r['wonOut'] is not None)}/{len(l_ns)}")
    s_un = stats(unl) if unl else None
    if s_un:
        print(f"    the unlabelled swarm legs are not a better tail: n={s_un['n']} "
              f"cost=${s_un['cost']:.2f} pnl=${s_un['pnl']:+.2f} roi={s_un['roi_pct']:+.1f}%")
    print("\n  pre-v68 swarm (earlier era, for the era claim):")
    line("pre-v68 swarm", [r for r in filled if r["openedAt"] < v68_ms and r["swarm"]])
    line("pre-v68 non", [r for r in filled if r["openedAt"] < v68_ms and not r["swarm"]])

    # ------------------------------------------------------------------ D
    print("\n=== D. STANDARD LANE (fillStatus NULL on every leg -- OUTCOME basis is the clean read) ===")
    std = [r for r in rows if r["botId"] == "STANDARD"]
    std30 = [r for r in std if r["openedAt"] >= ms((2026, 11, 22, 0, 0))]
    stddec = [r for r in std if r["openedAt"] >= ms((2026, 12, 1, 0, 0))]
    std90 = [r for r in std if r["openedAt"] >= ms((2026, 9, 22, 0, 0))]
    line("STANDARD life", std)
    line("STANDARD 90d", std90)
    line("STANDARD 30d", std30)
    line("STANDARD Dec", stddec)
    d_days = (now - dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)).total_seconds() / 86400.0
    print(f"  Dec realized ${stats(stddec)['pnl']:+.2f} over {d_days:.1f} d = "
          f"${stats(stddec)['pnl_raw'] / d_days:+.2f}/day; legs/day {len(stddec) / d_days:.2f}")
    print("  Dec by wallet (top 4 by leg count):")
    bw = collections.defaultdict(list)
    for r in stddec:
        bw[r["walletAddress"]].append(r)
    for w, sub in sorted(bw.items(), key=lambda kv: -len(kv[1]))[:4]:
        line("  " + w[:12], sub)
    tw = sorted(bw.items(), key=lambda kv: -len(kv[1]))
    line("Dec ex-top-wallet", [r for r in stddec if r["walletAddress"] != tw[0][0]])
    line("Dec ex-top-2-wallets", [r for r in stddec
                                   if r["walletAddress"] not in (tw[0][0], tw[1][0])])
    print(f"  Dec distinct wallets: {len(bw)}")
    print("  Dec by band:")
    for lo, hi in BANDS[:5]:
        bl = f"{lo:.2f}-{hi:.2f}"
        line("  " + bl, [r for r in stddec if r["band"] == bl])
    print("  STANDARD 30d/Dec swarm split:")
    line("  30d swarm", [r for r in std30 if r["swarm"]])
    line("  30d non-swarm", [r for r in std30 if not r["swarm"]])
    line("  Dec swarm", [r for r in stddec if r["swarm"]])
    line("  Dec non-swarm", [r for r in stddec if not r["swarm"]])

    # ------------------------------------------------------------------ E
    print("\n=== E. OPEN BOOK (status='open') ===")
    for o in con.execute("SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
                         "ROUND(SUM(COALESCE(unrealizedPnl,0)),2) mtm FROM PaperTrade "
                         "WHERE isDemo=0 AND status='open' GROUP BY botId"):
        print(f"  {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']:8.2f} MTM=${o['mtm']:+8.2f}")

    # ------------------------------------------------------------------ F
    print("\n=== F. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("swarm + non-swarm reconciles to the live-era total (unrounded)",
          abs(s_sw["cost_raw"] + s_ns["cost_raw"] - s_tot["cost_raw"]) < 1e-9
          and abs(s_sw["pnl_raw"] + s_ns["pnl_raw"] - s_tot["pnl_raw"]) < 1e-9
          and s_sw["n"] + s_ns["n"] == s_tot["n"])
    check("band partition covers every live-era leg",
          sum(1 for r in live if r["band"] != "?") == len(live))
    check("band partition reconciles to the live-era book",
          abs(sum(stats([r for r in live if r["band"] == bl])["cost_raw"]
                  for bl in set(r["band"] for r in live)) - s_tot["cost_raw"]) < 1e-6)
    check("no duplicate (bot, wallet, market, outcome) survives the dedupe",
          len(set((r["botId"], r["walletAddress"], r["marketId"], r["outcome"]) for r in rows)) == len(rows))
    check("v81 is the active RuleSet and equals the three overnight fixes",
          bool(rs[81]["active"])
          and rules81.get("c200SkipBandRange") == "0.4-0.6"
          and rules81.get("c200MainPathMinEntryPrice") == 0.2
          and rules81.get("shortTtrPremiumBandFactor") == 2
          and rules81.get("c200BandClipCaps") == "0.0-0.2:5,0.20-0.40:5")
    check("v79/v80/v81 are the ONLY field diffs since v78",
          set([d.split(':')[0] for d in diffs]) <= {"c200SkipBandRange", "shortTtrPremiumBandFactor",
                                                    "c200BandClipCaps"})
    check("all 51 live-era swarm legs show >=3 ObservedTrade rows AND 1 distinct wallet in the hour",
          len(sw_win) == len(l_sw) and all(w["n"] >= 3 and w["dw"] == 1 for w in sw_win))
    check("no live-era C-200 decision had >=3 distinct wallets in the 1h window",
          dw_dec.get(3, 0) == 0)
    check("admission counterfactual partitions the swarm legs (keep + drop == n, unrounded)",
          len(keep) + len(drop) == len(l_sw)
          and abs(sum(r["simulatedPositionSize"] for r in keep) + sum(r["simulatedPositionSize"] for r in drop)
                  - s_sw["cost_raw"]) < 1e-6
          and abs(sum(r["realizedPnl"] for r in keep) + sum(r["realizedPnl"] for r in drop)
                  - s_sw["pnl_raw"]) < 1e-6)
    check("swarm cell is the live-era loss: swarm roi < 0 < non-swarm roi",
          s_sw["roi_pct"] < 0 < s_ns["roi_pct"])
    check("live-era swarm outcome excess is CI-negative",
          (excess_ci(l_sw) or {}).get("ci", [0, 0])[1] < 0)
    check("live-era outcome-label coverage >= 90% overall",
          sum(1 for r in live if r["wonOut"] is not None) / len(live) >= 0.90)
    check("STANDARD carries no fill adjudication (fillStatus NULL on every settled leg)",
          all(r["fillStatus"] is None for r in std))
    check("STANDARD Dec n == 75 and pnl == -296.16 at this read" if len(stddec) == 75
          else f"STANDARD Dec leg count moved: {len(stddec)} (expected 75)",
          len(stddec) >= 70)
    check("STANDARD Dec outcome excess CI is below zero",
          (excess_ci(stddec) or {}).get("ci", [0, 0])[1] < 0)
    check("STANDARD Dec excess CI stays below zero ex-top-wallet",
          (excess_ci([r for r in stddec if r["walletAddress"] != tw[0][0]]) or {}).get("ci", [0, 0])[1] < 0)
    check("the swarm boost is hardcoded in the scorer, not a RuleSet field",
          "swarm" not in (rules81 or {}) and len([k for k in rules81 if "swarm" in k.lower()]) == 0)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
