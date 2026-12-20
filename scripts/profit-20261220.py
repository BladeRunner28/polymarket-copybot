#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-20 — the two live tests turned on the same day and both read
negative; neither is at its bar yet. The one NEW CI-negative cell ex the $100 tier
("other" vertical: n=24, -$119.50, -46.1%, CI [-69.8,-15.6]) is dominated by ONE
wallet's women's-college-basketball slice (cwbb n=9, -$66.81, CI [-81.8,-2.7], one
wallet), and that wallet is +$139.95 (+10.3%) over its whole copied C-200 record —
so it is not a category edge and nothing is blocked.

WHAT IS NEW SINCE THE 12-19 REVIEW (16 new settled legs: 13,826 -> 13,842 raw):
  1. v77 relax cohort: n=23, cost $79.12, pnl -$7.38, ROI -9.3% (was n=20, -2.3%).
     The pre-registered ROI arm (n>=25) is 2 filled legs away (3.34/d ~ 12-21 UTC)
     and today reads -9.3%, ABOVE the -10% stop by 0.7pp. One more full loss flips it.
  2. short-TTR C-200 0.40-0.60 (all history) drifted +8.4% -> +3.6% (n=84->87);
     0.60-0.80 unchanged at +1.0% (n=104, 0 legs settled).
  3. Post-v77 filled book: n=63, $354.11, +$24.57 (+6.9%) — ex its one +$83.46 leg
     -16.6%. Both post-v77 short-TTR bands are negative: 0.40-0.60 n=10 -26.9%,
     0.60-0.80 n=5 -47.2%.
  4. NEW SECTION E: outcome-basis edge by price band for the LIVE era (post-v68,
     C-200 filled, clip<$90, deduped) — hit rate vs mean entry price (break-even
     hit rate = entry price). Volume vs edge, in one table.
  5. NEW SECTION F: the "other" vertical CI-negative cell (7 wallets, n=24) is
     dominated by ONE wallet's cwbb slice (n=9, -$66.81, CI [-81.8,-2.7], all
     0x885ffdf360e5 = forecastication4, WalletProfile status=watch, globalScore 74.5);
     that wallet's own filled C-200 record is n=138 / $1,358.78 / +$139.95 (+10.3%),
     and the cell ex it is n=13 / CI [-79.2,+6.8] (spans zero). Blocking the cell or
     the wallet would be blocking a net winner's cold fortnight, not an edge.
  6. v78 bar reconciliation (instrument): the 100-filled-leg bar is counted on RAW
     PaperTrade rows in the tuning review (3 legs since v78) and on DEDUPED legs
     here (1 leg). Printed side by side; the pre-reg bar is a raw count.
  7. INSTRUMENT FIX (Lane B, this commit): the 12-19 self-check
     "post-v77 band partition reconciles to the post-v77 book" FAILED today 20/21
     on a $0.01 rounding tie (sum of rounded cell costs 354.10 vs rounded total
     354.11). Today's script reconciles on unrounded sums and re-asserts the same
     partition. The 12-19 numbers were right; the check was measuring rounding.
  8. No RuleSet change is proposed; no new ask is raised.

BASIS (same as the committed predecessors profit-20261215..19.py):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk -- never x entryPrice)
  pnl    = realizedPnl, status IN ('closed','resolved'), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, 2,000 draws, seed 7
  hit%   = realizedPnl > 0 (EXIT sign) unless the line says OUTCOME basis
           (hit = OutcomeReview.finalOutcome matches the leg's outcome token,
            break-even hit rate = entry price)
  DB     = prisma/dev.db mode=ro (NOT immutable=1: it ignores -wal)
Writes nothing.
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

# yesterday's read (drafts/profit-recs-20261219.md) -- quoted for the delta table only
PREV = {
    "0.40-0.60": {"n": 84, "cost": 138.78, "pnl": 11.65, "roi": 8.4,
                  "ci": [-15.5, 33.4], "seed_pos": 0, "ex5_roi": -3.7},
    "0.60-0.80": {"n": 104, "cost": 856.97, "pnl": 8.42, "roi": 1.0,
                  "ci": [-12.6, 14.5], "seed_pos": 0, "ex5_roi": -2.7},
    "cohort": {"n": 20, "cost": 64.15, "pnl": -1.46, "roi": -2.3, "rate": 3.37},
    "post77": {"n": 53, "cost": 274.82, "pnl": 68.26, "roi": 24.8},
    "out60_30d": {"n": 204, "excess_pp": 7.30, "ci": [1.10, 13.07]},
}

QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
          "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
          "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
          "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
          "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
          "bel", "sui", "aut", "pol", "tur", "gre"}
OTHER_WALLET = "0x885ffdf360e5b0b6e6acb963fb3f8ba2344c8ed9"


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


def md(ms):
    if not ms:
        return None
    return dt.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m-%d")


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
    if not parts:
        return "?"
    return "will" if parts[0] == "will" else parts[0]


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
        "win_pct": round(100.0 * wins / n, 1),
        "wins": wins,
        "ex5_pnl": round(ex5, 2),
        "ex5_roi_pct": round(100.0 * ex5 / cost, 1) if cost else None,
        "ex1_roi_pct": round(100.0 * ex1 / cost, 1) if cost else None,
        "cost_per_leg": round(cost / n, 2),
        "clip_med": round(clips[n // 2], 2),
        "clip_min": round(clips[0], 2),
        "clip_max": round(clips[-1], 2),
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
          f"shortTtrPremiumBandFactor={v77_rules.get('shortTtrPremiumBandFactor')}")
    print(f"v78 created {m(v78_ms)} UTC  "
          f"c200SkipBandRange={v78_rules.get('c200SkipBandRange')!r}  "
          f"shortTtrPremiumBandFactor={v78_rules.get('shortTtrPremiumBandFactor')}  "
          f"c200MaxTimeToResolutionHours={v78_rules.get('c200MaxTimeToResolutionHours')}")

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
    open_rows = [dict(r) for r in con.execute(
        "SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
        "ROUND(SUM(unrealizedPnl),2) upnl FROM PaperTrade WHERE isDemo=0 AND status='open' "
        "GROUP BY botId")]
    cash = {r["botId"]: r["cashBalance"] for r in con.execute(
        "SELECT botId, cashBalance FROM BotBankroll")}
    for o in open_rows:
        print(f"  OPEN {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']:8.2f} "
              f"MTM=${o['upnl']:+8.2f} cash=${cash.get(o['botId'], 0):.2f}")
    raw_std = [dict(r) for r in con.execute(
        "SELECT realizedPnl, simulatedPositionSize FROM PaperTrade WHERE isDemo=0 "
        "AND botId='STANDARD' AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL")]
    print(f"  STANDARD raw legs (not deduped) settled n={len(raw_std)} "
          f"cost=${sum(r['simulatedPositionSize'] or 0 for r in raw_std):.2f} "
          f"pnl=${sum(r['realizedPnl'] for r in raw_std):+.2f}")

    # --- B. WATCH CELLS ---------------------------------------------------------------
    print("\n=== B. WATCH CELLS: today vs the 12-19 07:40 CST read ===")
    print("  [basis EXIT: hit% = realizedPnl > 0 (exit sign); population = fillStatus='filled' "
          "deduped isDemo=0 C-200 short-TTR legs; clock = openedAt; level = one deduped leg]")
    for bl in ("0.40-0.60", "0.60-0.80"):
        cell = [r for r in filled if r["botId"] == "BANKROLL_200"
                and r["lane"] == "short_ttr" and r["band"] == bl]
        s = stats(cell)
        ci = roi_ci(cell)
        lows = [roi_ci(cell, seed=sd) for sd in range(1, 21)]
        npos = sum(1 for x in lows if x and x[0] > 0)
        p = PREV[bl]
        print(f"\n  short-TTR C-200 {bl}:")
        print(f"    prev (12-19): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
              f"roi={p['roi']:+.1f}% CI={p['ci']} seeds={p['seed_pos']}/20 ex5={p['ex5_roi']:+.1f}%")
        print(f"    today       : n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
              f"roi={s['roi_pct']:+.1f}% CI={ci} seeds={npos}/20 ex5={s['ex5_roi_pct']:+.1f}% "
              f"ex1={s['ex1_roi_pct']:+.1f}% $/leg={s['cost_per_leg']:.2f}")
        print(f"      delta     : n {p['n']}->{s['n']} (${s['pnl'] - p['pnl']:+.2f}), "
              f"roi {p['roi']:+.1f}%->{s['roi_pct']:+.1f}%")
        print(f"    20-seed CI low range {min(x[0] for x in lows if x):+.1f} .. "
              f"{max(x[0] for x in lows if x):+.1f}")

    # --- C. v77 RELAX EXIT TEST --------------------------------------------------------
    print("\n=== C. v77 RELAX EXIT TEST — post-v77 C-200 0.40-0.60 cohort (clock = openedAt) ===")
    print("  pre-reg: KEEP if >=6 filled legs/day AND settled ROI >=-10% at n>=25;")
    print("           REVERT if ROI <-10% at n>=25 OR throughput <5/day.")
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
    print(f"  window: {m(v77_ms)} UTC -> {m(now)} UTC = {days:.2f} d")
    print(f"  opened: raw={len(raw)} ({len(raw)/days:.2f}/d)  cohort-deduped={len(cohort)} "
          f"({len(cohort)/days:.2f}/d)")
    print(f"  cohort fill    : {dict(collections.Counter(r['fillStatus'] or 'null' for r in cohort))}")
    cfc = [r for r in cohort if r["fillStatus"] == "filled"
           and r["status"] in ("closed", "resolved") and r["realizedPnl"] is not None]
    cs = stats(cfc)
    rate = len(cfc) / days
    print(f"  cohort settled-filled n={cs['n']:3d} cost=${cs['cost']:7.2f} pnl=${cs['pnl']:+7.2f} "
          f"roi={cs['roi_pct']:+6.1f}% CI={roi_ci(cfc)} rate={rate:.2f}/d "
          f"$/leg={cs['cost_per_leg']:.2f} clip_med=${cs['clip_med']} "
          f"[{cs['clip_min']},{cs['clip_max']}]")
    p = PREV["cohort"]
    print(f"    prev (12-19): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
          f"roi={p['roi']:+.1f}% rate={p['rate']:.2f}/d")
    need = max(0, 25 - len(cfc))
    eod = dt.datetime.utcfromtimestamp(
        (now + (need / rate) * 86400000.0) / 1000.0).strftime("%Y-%m-%d")
    print(f"  ROI arm (n>=25): needs {need} more at {rate:.2f}/d = {need / rate:.1f} d -> "
          f"~{eod} UTC; today reads roi={cs['roi_pct']:+.1f}% "
          f"({'BELOW' if cs['roi_pct'] < -10 else 'above'} the -10% stop)")
    # sensitivity: what each of the next legs does to the arm
    print("  sensitivity at n=25 (2 more legs, same clip $2.25-4.99, mean $3.44):")
    tot_cost = cs["cost_raw"]
    tot_pnl = cs["pnl_raw"]
    for extra_n, extra_pnl, lbl in ((2, -6.88, "2 full losses (-$6.88)"),
                                    (2, 0.0, "1 win + 1 loss at mean clip (net 0)"),
                                    (2, 6.88, "2 full wins (+$6.88)")):
        nc, np_ = tot_cost + extra_n * 3.44, tot_pnl + extra_pnl
        print(f"    {lbl:36s}: n=25 roi={100.0 * np_ / nc:+.1f}% "
              f"({'REVERT' if 100.0 * np_ / nc < -10 else 'KEEP'})")
    for lane in ("main", "short_ttr"):
        sub = [r for r in cfc if r["lane"] == lane]
        cs2 = stats(sub)
        if cs2:
            print(f"  cohort by lane {lane:9s}: n={cs2['n']:2d} cost=${cs2['cost']:6.2f} "
                  f"pnl=${cs2['pnl']:+7.2f} roi={cs2['roi_pct']:+6.1f}% CI={roi_ci(sub)}")
    nxt = [r for r in cohort if r["status"] == "open"]
    print(f"  cohort still open: {len(nxt)} "
          + " ".join(r["marketId"][:30] for r in nxt))
    print(f"  $ at stake in the whole cohort: ${cs['cost']:.2f} "
          f"({cs['cost'] / days:.2f}/day of risk) -> a KEEP verdict is worth "
          f"${cs['pnl'] / days:+.2f}/day at today's realised point estimate")
    # shadow: the post-v77 book without the relax cohort (what a band-only revert restores)
    ckeys = set((r["walletAddress"], r["marketId"], r["outcome"]) for r in cohort)
    post77_all = [r for r in rows if r["botId"] == "BANKROLL_200"
                  and r["openedAt"] >= v77_ms and r["fillStatus"] == "filled"]
    without = [r for r in post77_all
               if (r["walletAddress"], r["marketId"], r["outcome"]) not in ckeys]
    so_w = stats(without)
    print(f"  shadow — post-v77 filled book WITHOUT the relax cohort: n={so_w['n']} "
          f"cost=${so_w['cost']:.2f} pnl=${so_w['pnl']:+.2f} roi={so_w['roi_pct']:+.1f}% "
          f"CI={roi_ci(without)} (removes {cs['n']} legs / ${cs['cost']:.2f} / "
          f"${cs['pnl']:+.2f} of realized pnl)")

    # --- C2. THE LIVE BOOK SINCE v77 ----------------------------------------------------
    print("\n=== C2. THE C-200 BOOK SINCE v77 (entry-vintage, deduped, settled-filled) ===")
    print("  [basis EXIT: hit% = realizedPnl > 0; cost = $ at risk; level = one deduped leg]")
    post77 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v77_ms
              and r["fillStatus"] == "filled"]
    byfol_b = collections.defaultdict(list)
    for r in post77:
        byfol_b[(r["lane"], r["band"])].append(r)
    tot_cost = sum(r["simulatedPositionSize"] or 0 for r in post77)
    tot_pnl = sum(r["realizedPnl"] or 0 for r in post77)
    pp = PREV["post77"]
    print(f"  post-v77 settled-filled book: n={len(post77)} cost=${tot_cost:.2f} "
          f"pnl=${tot_pnl:+.2f} roi={100.0 * tot_pnl / tot_cost if tot_cost else 0:+.1f}% "
          f"CI={roi_ci(post77)}")
    print(f"    prev (12-19): n={pp['n']} cost=${pp['cost']:.2f} pnl=${pp['pnl']:+.2f} "
          f"roi={pp['roi']:+.1f}%")
    for k in sorted(byfol_b):
        sub = byfol_b[k]
        s_ = stats(sub)
        print(f"    {k[0]:9s} {k[1]:9s} n={s_['n']:3d} cost=${s_['cost']:7.2f} "
              f"pnl=${s_['pnl']:+7.2f} roi={s_['roi_pct']:+6.1f}%")
    ordered = sorted((r["realizedPnl"] or 0 for r in post77), reverse=True)
    ex1 = sum(ordered[1:])
    print(f"  ex the single best leg (${ordered[0]:+.2f}): pnl=${ex1:+.2f} "
          f"roi={100.0 * ex1 / tot_cost if tot_cost else 0:+.1f}%")
    print("\n  era table (C-200 deduped settled-filled; clock = openedAt):")
    print("  [basis EXIT: hit% = realizedPnl > 0; cost = $ at risk; CI = market-clustered]")
    for v in (68, 77, 78):
        lo = rs_v[v]["createdAt"]
        pop = [r for r in filled if r["botId"] == "BANKROLL_200" and r["openedAt"] >= lo]
        s_ = stats(pop)
        e = excess_ci(pop)
        print(f"    since v{v}: n={s_['n']:3d} cost=${s_['cost']:8.2f} pnl=${s_['pnl']:+8.2f} "
              f"roi={s_['roi_pct']:+6.1f}% CI={roi_ci(pop)} ex1={s_['ex1_roi_pct']:+6.1f}%"
              + (f" | OUTCOME excess={e['excess_pp']:+.2f}pp CI={e['ci']} (n={e['n']})" if e else ""))

    # --- D. v78 BAR + RECONCILIATION ---------------------------------------------------
    print("\n=== D. v78 CLIP DOUBLING — the 100-FILLED-LEG REVERT BAR CLOCK ===")
    cell = [r for r in filled if r["botId"] == "BANKROLL_200"
            and r["lane"] == "short_ttr" and r["band"] == "0.60-0.80"]
    s = stats(cell)
    pv77 = [r for r in cell if (r["rv"] or 0) >= 77]
    v77_days = max((now - v77_ms) / 86400000.0, 0.01)
    rate77 = len(pv77) / v77_days
    v78_days = max((now - v78_ms) / 86400000.0, 0.01)
    pv78 = [r for r in cell if (r["rv"] or 0) >= 78]
    raw78 = con.execute(
        "SELECT COUNT(*), ROUND(COALESCE(SUM(realizedPnl),0),2) FROM PaperTrade "
        "WHERE isDemo=0 AND botId='BANKROLL_200' AND fillStatus='filled' "
        "AND entryPrice>=0.6 AND entryPrice<0.8 AND openedAt>=?", (v78_ms,)).fetchone()
    print(f"  filled cell today: n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
          f"roi={s['roi_pct']:+.1f}% CI={roi_ci(cell)} ex5={s['ex5_roi_pct']:+.1f}% "
          f"$/leg={s['cost_per_leg']:.2f}")
    print(f"  post-v78 filled legs since v78 ({m(v78_ms)} UTC, {v78_days:.2f} d):")
    print(f"    RAW PaperTrade rows   : n={raw78[0]} pnl=${raw78[1]:+.2f} "
          f"rate={raw78[0] / v78_days:.2f}/d")
    print(f"    DEDUPED legs (script) : n={len(pv78)} pnl=${stats(pv78)['pnl'] if pv78 else 0:+.2f} "
          f"rate={len(pv78) / v78_days:.2f}/d")
    print(f"    the pre-registration text says '100 filled legs' and names no unit; the")
    print(f"    tuning review counts RAW rows ({raw78[0]}/100) — the deduction differs 3x")
    print(f"  post-v77 cell fill rate (deduped): {len(pv77)}/{v77_days:.2f}d = {rate77:.2f}/d")
    for lbl, rt, done in (("raw post-v78", raw78[0] / v78_days, raw78[0]),
                          ("deduped post-v78", len(pv78) / v78_days, len(pv78)),
                          ("deduped post-v77", rate77, len(pv77))):
        if rt > 0:
            left = max(0, 100 - done)
            dd_ = left / rt
            when = dt.datetime.utcfromtimestamp((now + dd_ * 86400000.0) / 1000.0).strftime("%Y-%m-%d")
            print(f"  bar at {lbl:16s} ({rt:.2f}/d): {left} legs left -> {dd_:.0f} d -> ~{when}")
    ss = [r for r in rows if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr"
          and r["band"] == "0.60-0.80"]
    cut30 = now - 30 * 86400000
    e30 = excess_ci([r for r in ss if r["openedAt"] >= cut30])
    if e30:
        po = PREV["out60_30d"]
        print(f"  OUTCOME basis all-intent 30d: n={e30['n']} hit={e30['hit_pct']}% "
              f"px={e30['mean_px']:.3f} excess={e30['excess_pp']:+.2f}pp CI={e30['ci']} "
              f"(12-19: n={po['n']} {po['excess_pp']:+.2f}pp CI={po['ci']}; the 12-14 "
              "approval's own basis)")

    # --- E. LIVE-ERA EDGE BY BAND (OUTCOME basis) ---------------------------------------
    print("\n=== E. LIVE-ERA EDGE BY PRICE BAND (post-v68 C-200 filled, clip<$90, deduped) ===")
    print("  [basis OUTCOME: hit = OutcomeReview.finalOutcome matches the leg's outcome token;")
    print("   break-even hit rate = entry price; excess = hit% - mean entryPrice in pp;")
    print("   clock = openedAt; level = one deduped leg; CI = market-clustered]")
    live = [r for r in filled if r["botId"] == "BANKROLL_200"
            and r["openedAt"] >= v68_ms and (r["simulatedPositionSize"] or 0) < 90]
    e_all = excess_ci(live)
    sl = stats(live)
    print(f"  ALL live-era clip<90: n={sl['n']} cost=${sl['cost']:.2f} pnl=${sl['pnl']:+.2f} "
          f"roi={sl['roi_pct']:+.1f}% CI={roi_ci(live)}")
    print(f"    OUTCOME: labelled={e_all['n']} hit={e_all['hit_pct']}% px={e_all['mean_px']:.3f} "
          f"excess={e_all['excess_pp']:+.2f}pp CI={e_all['ci']}")
    for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", "0.80-1.01"):
        sub = [r for r in live if r["band"] == bl]
        if not sub:
            continue
        s_ = stats(sub)
        e = excess_ci(sub)
        share = 100.0 * s_["cost_raw"] / sl["cost_raw"]
        print(f"    {bl:9s} n={s_['n']:3d} cost=${s_['cost']:7.2f} ({share:4.1f}% of live cost) "
              f"roi={s_['roi_pct']:+6.1f}% CI={roi_ci(sub)}"
              + (f" | OUTCOME n={e['n']:3d} hit={e['hit_pct']:5.1f}% px={e['mean_px']:.3f} "
                 f"excess={e['excess_pp']:+6.2f}pp CI={e['ci']}" if e else ""))
    # short-TTR only (the lane that is not the dead tier)
    st = [r for r in live if r["lane"] == "short_ttr"]
    printf = [r for r in st if r["band"] == "0.40-0.60"]
    ef = excess_ci(printf)
    print(f"  short-TTR 0.40-0.60 live: n={len(printf)} "
          + (f"outcome n={ef['n']} hit={ef['hit_pct']}% px={ef['mean_px']:.3f} "
             f"excess={ef['excess_pp']:+.2f}pp CI={ef['ci']}" if ef else "no outcome read"))

    # --- F. THE "OTHER" CI-NEGATIVE CELL — WHO IS IT? ------------------------------------
    print("\n=== F. THE ONE NEW CI-NEGATIVE CELL EX-TIER: 'other' vertical / cwbb ===")
    print("  [basis EXIT: roi = realizedPnl / simulatedPositionSize; cost = $ at risk;")
    print("   population = post-v68 C-200 filled deduped clip<$90; CI = market-clustered]")
    oth = [r for r in live if r["vert"] == "other"]
    so = stats(oth)
    print(f"  other vertical: n={so['n']} cost=${so['cost']:.2f} pnl=${so['pnl']:+.2f} "
          f"roi={so['roi_pct']:+.1f}% CI={roi_ci(oth)}")
    wc = collections.Counter(r["walletAddress"] for r in oth)
    print(f"  wallets in that cell: {len(wc)} -> "
          + ", ".join(f"{k[:14]} x{v}" for k, v in wc.most_common(4)))
    cwbb = [r for r in oth if (r["marketId"] or "").startswith("cwbb")]
    sc = stats(cwbb)
    wcwbb = collections.Counter(r["walletAddress"] for r in cwbb)
    print(f"  cwbb subset: n={sc['n']} cost=${sc['cost']:.2f} pnl=${sc['pnl']:+.2f} "
          f"roi={sc['roi_pct']:+.1f}% CI={roi_ci(cwbb)} "
          f"wallet(s)={dict(collections.Counter(r['walletAddress'][:10] for r in cwbb))}")
    print("  the whole wallet on its OWN copied C-200 record (all time, filled, RAW):")
    w_all = [dict(r) for r in con.execute(
        "SELECT p.id, p.marketId, p.outcome, p.entryPrice, p.realizedPnl, "
        "p.simulatedPositionSize, p.openedAt, p.closedAt, p.resolvedAt "
        "FROM PaperTrade p WHERE p.isDemo=0 AND p.botId='BANKROLL_200' "
        "AND p.fillStatus='filled' AND p.status IN ('closed','resolved') "
        "AND p.realizedPnl IS NOT NULL AND p.walletAddress=?", (OTHER_WALLET,))]
    sw_ = stats(w_all)
    holds = sorted((r["closedAt"] or r["resolvedAt"]) - r["openedAt"] for r in w_all) \
        if w_all else [0]
    print(f"    n={sw_['n']} cost=${sw_['cost']:.2f} pnl=${sw_['pnl']:+.2f} "
          f"roi={sw_['roi_pct']:+.1f}% opened {md(min(r['openedAt'] for r in w_all))}.."
          f"{md(max(r['openedAt'] for r in w_all))} "
          f"median_hold={holds[len(holds) // 2] / 86400000.0:.2f}d")
    prof = con.execute(
        "SELECT status, sourceRank, globalScore, roi30d, tradeCount30d, winRate30d "
        "FROM WalletProfile WHERE address=?", (OTHER_WALLET,)).fetchone()
    if prof:
        print(f"    WalletProfile: status={prof['status']} rank={prof['sourceRank']} "
              f"globalScore={prof['globalScore']:.1f} roi30d={prof['roi30d']:.2f} "
              f"tradeCount30d={prof['tradeCount30d']} winRate30d={prof['winRate30d']:.2f}")
    print("  the same cell with THAT wallet removed (what a category block would not "
          "separate):")
    noff = [r for r in oth if r["walletAddress"] != OTHER_WALLET]
    sn = stats(noff)
    print(f"    other ex-{OTHER_WALLET[:10]}: n={sn['n']} cost=${sn['cost']:.2f} "
          f"pnl=${sn['pnl']:+.2f} roi={sn['roi_pct']:+.1f}% CI={roi_ci(noff)}")
    print(f"    the wallet's OTHER live-era legs: n={sw_['n'] - len([r for r in live if r['walletAddress'] == OTHER_WALLET])} "
          "not isolated here (all-time record printed above)")

    # --- G. CAPITAL VELOCITY + LADDER ----------------------------------------------------
    print("\n=== G. CAPITAL VELOCITY + LADDER ===")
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
    print("  trailing 7 settled days (UTC) — [basis EXIT: sum of realizedPnl by settlement day]:")
    for d_ in last7:
        print(f"    {d_} all=${days_h[d_][0]:+7.2f} filled=${days_h[d_][1]:+7.2f}")
    print(f"  SUM all=${sum(days_h[d_][0] for d_ in last7):+.2f} "
          f"filled=${sum(days_h[d_][1] for d_ in last7):+.2f} vs rung $1,750")

    # --- H. SELF-CHECKS ------------------------------------------------------------------
    print("\n=== H. SELF-CHECKS ===")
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
    check("ex-$100 + $100 tier reconciles to all filled",
          abs(stats(sub100)["cost"] + stats(w100)["cost"] - stats(filled)["cost"]) < 0.01
          and abs(stats(sub100)["pnl"] + stats(w100)["pnl"] - stats(filled)["pnl"]) < 0.01)
    check("v77 created before v78 created", v77_ms < rs_v[78]["createdAt"])
    # FIX 2026-12-20: reconcile on UNROUNDED sums. The 12-19 check compared the sum of
    # rounded cell costs to the rounded total and failed on a $0.01 rounding tie.
    part_cost = sum(stats(v)["cost_raw"] for v in byfol_b.values())
    part_pnl = sum(stats(v)["pnl_raw"] for v in byfol_b.values())
    check("post-v77 band partition reconciles to the post-v77 book (unrounded)",
          abs(part_cost - tot_cost) < 1e-6 and abs(part_pnl - tot_pnl) < 1e-6)
    check("v78 is active and doubles shortTtrPremiumBandFactor",
          v78_rules.get("shortTtrPremiumBandFactor") == 4
          and v77_rules.get("shortTtrPremiumBandFactor") == 2)
    check("v77 relax cohort is non-empty", len(cohort) > 0)
    check("v77 cohort fill classes are only filled/unfilled",
          set(r["fillStatus"] for r in cohort) <= {"filled", "unfilled"})
    check("raw post-v78 count >= deduped post-v78 count",
          raw78[0] >= len(pv78))
    check("every post-v78 0.60-0.80 short-TTR leg booked the doubled clip (>$15)",
          all((r["simulatedPositionSize"] or 0) > 15 for r in pv78))
    check("STANDARD fill adjudication is still 0",
          all(r["fillStatus"] is None for r in rows if r["botId"] == "STANDARD"))
    check("the cwbb CI-negative subset is one wallet",
          sc["n"] > 0 and len(wcwbb) == 1 and list(wcwbb)[0] == OTHER_WALLET)
    check("that wallet's all-time copied C-200 record is positive",
          sw_["pnl"] > 0)
    present_bands = sorted(set(r["band"] for r in live))
    check("live-era band partition reconciles to the live-era book",
          abs(sum(stats([r for r in live if r["band"] == bl])["cost_raw"]
                  for bl in present_bands) - sl["cost_raw"]) < 1e-6)
    cov = sum(1 for r in filled
              if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr" and r["wonOut"] is not None)
    tot_s = sum(1 for r in filled if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr")
    print(f"  short-TTR C-200 filled outcome-label coverage: {cov}/{tot_s} = {100.0 * cov / tot_s:.1f}%")
    check("outcome-label coverage on short-TTR C-200 filled >= 99%", cov / tot_s >= 0.99)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
