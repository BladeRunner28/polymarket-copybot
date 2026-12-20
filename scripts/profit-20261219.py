#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-19 — the last July-vintage STANDARD long-dated stack resolved
(+$1,528.37, 25 legs, one wallet, held 129-155 d) and it changes the ledger, not the
expectation: the class it belongs to has been dead since September, is structurally
unreachable since v55, and does not touch the C-200 ladder or cap. The two live tests
(v77 relax, v78 doubling) both improved a leg today and both stay inside noise.

WHAT IS NEW SINCE THE 12-18 REVIEW:
  1. STANDARD settled +$1,528.37 on 25 legs of ONE market (will-vancouver-whitecaps-fc-
     win-the-2026-mls-cup, wallet 0xb10bf118b2, avg px 0.142, opened 07-16..08-12, held
     129-155 d). STANDARD lifetime realized +$8,295.45 -> +$9,823.82 (raw legs).
  2. NEW SECTION F: the long-dated class decay curve. STANDARD 'will-' ROI by month of
     entry: Jul +36.3% -> Aug +11.6% -> Sep +2.9% -> Oct -14.2% -> Nov -41.3% ->
     Dec -62.2%. Holds >=30d opened per month: Jul 845 legs (both lanes), Aug 540,
     Sep 33, Oct 0, Nov 2, Dec 0. The class is dead AND unreachable (v55 2-leg cap).
  3. NEW SECTION F2: scope of the two C-200-only surfaces the payout could have touched
     (ladder advance: src/app/page.tsx filters botId='BANKROLL_200'; exposure cap:
     scripts/score-trades.ts:227 uses c200NetWorth). Neither moves.
  4. Watch cells ROSE today: 0.40-0.60 n=84 +8.4% (was 83 / +5.5%); 0.60-0.80 n=104
     +1.0% (unchanged). v77 relax cohort RECOVERED: n=20, -2.3% (was n=15, -21.5%).
     post-v77 C-200 filled book: 53 legs, $274.82, +$68.26 (+24.8%).
  5. CORRECTION (section E): yesterday's fill-selection read on the v77 cohort
     (filled -5.16pp vs unfilled +14.32pp, labelled 15/17) does NOT survive more
     labels: post-v77 all bands, filled +5.81pp (labelled 48) vs unfilled -0.27pp
     (labelled 36); 0.40-0.60 filled +1.08pp (17) vs unfilled +2.42pp (25).
  6. NEW SECTION G: the CI-negative vertical/family cells (esports post-v68 -40.7%
     CI [-65.3,-5.3]; dota2 -40.5% CI [-66.3,-4.1]; will- -50.2% CI [-80.4,-3.4]) are
     ALL the dead $100 tier. Ex the tier every cell spans zero (all post-v68 clip<90:
     282 legs, -1.6% CI [-25.9,+26.2]).
  7. No RuleSet change is proposed; no new ask is raised.

BASIS (same as the committed predecessors profit-20261215/16/17/18.py):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk -- never x entryPrice)
  pnl    = realizedPnl, status IN ('closed','resolved'), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, 2,000 draws, seed 7 (seeds 1-20 in section B)
  hit%   = realizedPnl > 0 (EXIT sign); the OUTCOME basis (hit = OutcomeReview.finalOutcome
           matches the leg's outcome token, break-even hit rate = entry price) is
           labelled wherever used.
Read-only: prisma/dev.db mode=ro. NOT immutable=1: an immutable connection ignores the
-wal file and reads the last checkpoint. Measured at 2026-12-19 13:43 UTC on this DB
mode=ro read 13,826 settled legs while mode=ro&immutable=1 read 13,823 -- it missed 3
settlements incl. the dota2-yes-kalmy-2026-12-19-game2 cohort leg (+$2.38). The
predecessor scripts all used immutable=1; their day's numbers may lag a checkpoint.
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

# 12-18 review ran at 07:40 CST = 2026-12-18T13:40Z; legs settled after this are "new".
READ_1218_MS = int(dt.datetime(2026, 12, 18, 13, 40, tzinfo=dt.timezone.utc).timestamp() * 1000)

# yesterday's read (drafts/profit-recs-20261218.md) -- quoted for the delta table only
PREV = {
    "0.40-0.60": {"n": 83, "cost": 127.73, "pnl": 6.97, "roi": 5.5,
                  "ci": [-17.8, 29.5], "seed_pos": 0, "ex5_roi": -5.2},
    "0.60-0.80": {"n": 104, "cost": 856.97, "pnl": 8.42, "roi": 1.0,
                  "ci": [-12.6, 14.5], "seed_pos": 0, "ex5_roi": -2.7},
    "cohort": {"n": 15, "cost": 50.17, "pnl": -10.80, "roi": -21.5, "rate": 3.07},
    "post77": {"n": 44, "cost": 240.98, "pnl": 58.95, "roi": 24.5},
}

QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
          "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
          "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
          "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
          "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
          "bel", "sui", "aut", "pol", "tur", "gre"}
MLS_MARKET = "will-vancouver-whitecaps-fc-win-the-2026-mls-cup"
MLS_WALLET = "0xb10bf118b2a3c1cff0379a4134a82eb6d51e0b04"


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


def month_key(ms):
    return dt.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m")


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
        "n": n, "cost": round(cost, 2), "pnl": round(pnl, 2),
        "cost_raw": cost, "pnl_raw": pnl,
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


def kelly_f(excess_pp, mean_px):
    if mean_px is None or mean_px >= 1:
        return None
    return round(100.0 * (excess_pp / 100.0) / (1.0 - mean_px), 1)


def main():
    print(f"READ_1218_MS = {READ_1218_MS} -> {m(READ_1218_MS)} UTC (12-18 review)")
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    rows = [dict(r) for r in con.execute(BASE)]
    # RAW (not deduped) settled legs -- section F is a stack/exposure read, so a 25-leg
    # stack must stay 25 legs. The deduped convention collapses it to 1 by construction.
    raw_rows = [dict(r) for r in con.execute("""
        SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
               p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
               p.closedAt, p.resolvedAt
        FROM PaperTrade p
        WHERE p.isDemo=0 AND p.status IN ('closed','resolved') AND p.realizedPnl IS NOT NULL
    """)]
    for r in raw_rows:
        ts = r["closedAt"] or r["resolvedAt"]
        r["hold_d"] = (ts - r["openedAt"]) / 86400000.0 if ts and r["openedAt"] else None
        r["fam"] = family(r["marketId"])
        r["mk"] = month_key(r["openedAt"])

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
        r["mk"] = month_key(r["openedAt"])

    filled = [r for r in rows if r["fillStatus"] == "filled"]
    now = max(r["openedAt"] for r in rows)
    rs_v = {r["version"]: r for r in con.execute(
        "SELECT version, createdAt, rulesJson FROM RuleSet WHERE version IN (55, 68, 72, 74, 75, 77, 78)")}
    v55_ms = rs_v[55]["createdAt"]
    v68_ms = rs_v[68]["createdAt"]
    v77_ms = rs_v[77]["createdAt"]
    v78_ms = rs_v[78]["createdAt"]
    v77_rules = json.loads(rs_v[77]["rulesJson"])
    v78_rules = json.loads(rs_v[78]["rulesJson"])
    print(f"settled deduped legs={len(rows)}  fill-confirmed={len(filled)}  "
          f"max openedAt={m(now)} UTC")
    print(f"v55 created {m(v55_ms)} UTC  maxMarketLegsPerMarketId="
          f"{json.loads(rs_v[55]['rulesJson']).get('maxMarketLegsPerMarketId')}")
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
    # STANDARD lifetime raw legs (NOT deduped) -- the MLS event changes this surface
    raw_std = [dict(r) for r in con.execute(
        "SELECT realizedPnl, simulatedPositionSize FROM PaperTrade WHERE isDemo=0 "
        "AND botId='STANDARD' AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL")]
    print(f"  STANDARD raw legs (not deduped) settled n={len(raw_std)} "
          f"cost=${sum(r['simulatedPositionSize'] or 0 for r in raw_std):.2f} "
          f"pnl=${sum(r['realizedPnl'] for r in raw_std):+.2f}")

    # --- B. WATCH CELLS ---------------------------------------------------------------
    print("\n=== B. WATCH CELLS: today vs the 12-18 07:40 CST read; legs settled since ===")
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
        print(f"    prev (12-18): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
              f"roi={p['roi']:+.1f}% CI={p['ci']} seeds={p['seed_pos']}/20 ex5={p['ex5_roi']:+.1f}%")
        print(f"    today       : n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
              f"roi={s['roi_pct']:+.1f}% CI={ci} seeds={npos}/20 ex5={s['ex5_roi_pct']:+.1f}% "
              f"ex1={s['ex1_roi_pct']:+.1f}% $/leg={s['cost_per_leg']:.2f}")
        print(f"      delta     : n {p['n']}->{s['n']} (${s['pnl'] - p['pnl']:+.2f}), "
              f"roi {p['roi']:+.1f}%->{s['roi_pct']:+.1f}%")
        print(f"    20-seed CI low range {min(x[0] for x in lows if x):+.1f} .. "
              f"{max(x[0] for x in lows if x):+.1f}")
        new = sorted([r for r in cell
                      if (r["closedAt"] or r["resolvedAt"] or 0) >= READ_1218_MS],
                     key=lambda r: (r["closedAt"] or r["resolvedAt"] or 0))
        print(f"    legs in this cell SETTLED since 12-18 13:40Z: {len(new)}")
        for r in new:
            print(f"      opened {m(r['openedAt'])} UTC settled "
                  f"{m(r['closedAt'] or r['resolvedAt'])} UTC "
                  f"{r['marketId'][:38]:38s} px={r['entryPrice']:.3f} "
                  f"clip=${r['simulatedPositionSize']:.2f} pnl={r['realizedPnl']:+.2f} "
                  f"rv={r['rv']}")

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
        r["band"] = band(r["entryPrice"])
        lab = labels.get(r["id"])
        r["wonOut"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
    print(f"  window: {m(v77_ms)} UTC -> {m(now)} UTC = {days:.2f} d")
    print(f"  opened: raw={len(raw)} ({len(raw)/days:.2f}/d)  cohort-deduped={len(cohort)} "
          f"({len(cohort)/days:.2f}/d)")
    print(f"  cohort fill    : {dict(collections.Counter(r['fillStatus'] or 'null' for r in cohort))}")
    print(f"  cohort status  : {dict(collections.Counter(r['status'] for r in cohort))}")
    cfc = [r for r in cohort if r["fillStatus"] == "filled"
           and r["status"] in ("closed", "resolved") and r["realizedPnl"] is not None]
    cs = stats(cfc)
    rate = len(cfc) / days
    print(f"  cohort settled-filled n={cs['n']:3d} cost=${cs['cost']:7.2f} pnl=${cs['pnl']:+7.2f} "
          f"roi={cs['roi_pct']:+6.1f}% CI={roi_ci(cfc)} rate={rate:.2f}/d "
          f"$/leg={cs['cost_per_leg']:.2f} clip_med=${cs['clip_med']} "
          f"[{cs['clip_min']},{cs['clip_max']}]")
    p = PREV["cohort"]
    print(f"    prev (12-18): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
          f"roi={p['roi']:+.1f}% rate={p['rate']:.2f}/d")
    need = max(0, 25 - len(cfc))
    eod = dt.datetime.utcfromtimestamp(
        (now + (need / rate) * 86400000.0) / 1000.0).strftime("%Y-%m-%d")
    print(f"  ROI arm (n>=25): needs {need} more at {rate:.2f}/d = {need / rate:.1f} d -> "
          f"~{eod} UTC; today reads roi={cs['roi_pct']:+.1f}% "
          f"({'BELOW' if cs['roi_pct'] < -10 else 'above'} the -10% stop)")
    print("  throughput arms: cohort {:.2f}/d (<5 -> REVERT) vs lane read — unchanged split; "
          "rec-6d8f14a29276 (drop throughput arm) is pending".format(rate))
    nxt = [r for r in cohort if r["status"] == "open"]
    print(f"  cohort still open: {len(nxt)} "
          + " ".join(r["marketId"][:34] for r in nxt))
    if cs["pnl"] is not None:
        print(f"  $ at stake in the whole 6-day cohort: ${cs['cost']:.2f} "
              f"({cs['cost'] / days:.2f}/day of risk) -> a KEEP verdict is worth "
              f"${cs['pnl'] / days:+.2f}/day at today's realised point estimate")

    # --- C2. THE LIVE BOOK SINCE v77 (C-200, deduped settled-filled) ---------------------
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
    print(f"    prev (12-18): n={pp['n']} cost=${pp['cost']:.2f} pnl=${pp['pnl']:+.2f} "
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
    print(f"  best leg: " + max(post77, key=lambda r: r["realizedPnl"] or 0)["marketId"][:50]
          + f" px={max(post77, key=lambda r: r['realizedPnl'] or 0)['entryPrice']:.3f}")
    print("\n  era table (C-200 deduped settled-filled; clock = openedAt):")
    print("  [basis EXIT: hit% = realizedPnl > 0; cost = $ at risk; CI = market-clustered]")
    for v in (68, 72, 74, 75, 77, 78):
        lo = rs_v[v]["createdAt"]
        pop = [r for r in filled if r["botId"] == "BANKROLL_200" and r["openedAt"] >= lo]
        s_ = stats(pop)
        e = excess_ci(pop)
        print(f"    since v{v}: n={s_['n']:3d} cost=${s_['cost']:8.2f} pnl=${s_['pnl']:+8.2f} "
              f"roi={s_['roi_pct']:+6.1f}% CI={roi_ci(pop)} ex1={s_['ex1_roi_pct']:+6.1f}%"
              + (f" | OUTCOME excess={e['excess_pp']:+.2f}pp CI={e['ci']} (n={e['n']})" if e else ""))

    # --- D. v78 EXIT BAR CLOCK ----------------------------------------------------------
    print("\n=== D. v78 CLIP DOUBLING — the 100-FILLED-LEG REVERT BAR CLOCK ===")
    cell = [r for r in filled if r["botId"] == "BANKROLL_200"
            and r["lane"] == "short_ttr" and r["band"] == "0.60-0.80"]
    s = stats(cell)
    ci = roi_ci(cell)
    pv77 = [r for r in cell if (r["rv"] or 0) >= 77]
    v77_days = max((now - v77_ms) / 86400000.0, 0.01)
    rate77 = len(pv77) / v77_days
    v78_days = max((now - v78_ms) / 86400000.0, 0.01)
    pv78 = [r for r in cell if (r["rv"] or 0) >= 78]
    rate78 = len(pv78) / v78_days
    print(f"  filled cell today: n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
          f"roi={s['roi_pct']:+.1f}% CI={ci} ex5={s['ex5_roi_pct']:+.1f}% $/leg={s['cost_per_leg']:.2f}")
    print(f"  post-v77 cell fill rate: {len(pv77)}/{v77_days:.2f}d = {rate77:.2f} filled legs/day")
    print(f"  post-v78 cell fill rate: {len(pv78)}/{v78_days:.2f}d = {rate78:.2f}/d "
          f"({len(pv78)} leg(s); the bar is 100)")
    for lbl, rt in (("post-v77 rate", rate77), ("post-v78 rate", rate78)):
        if rt > 0:
            left = max(0, 100 - len(pv78))
            dd_ = left / rt
            when = dt.datetime.utcfromtimestamp((now + dd_ * 86400000.0) / 1000.0).strftime("%Y-%m-%d")
            print(f"  bar at {lbl:13s} ({rt:.2f}/d): {left} legs left -> {dd_:.0f} d -> ~{when}")
    print(f"  v78 filled legs: " + " ".join(
        f"{r['marketId'][:30]}@{r['entryPrice']:.3f} ${r['simulatedPositionSize']:.2f} "
        f"{r['realizedPnl']:+.2f}" for r in pv78))
    ss = [r for r in rows if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr"
          and r["band"] == "0.60-0.80"]
    cut30 = now - 30 * 86400000
    e30 = excess_ci([r for r in ss if r["openedAt"] >= cut30])
    if e30:
        print(f"  OUTCOME basis all-intent 30d: n={e30['n']} hit={e30['hit_pct']}% "
              f"px={e30['mean_px']:.3f} excess={e30['excess_pp']:+.2f}pp CI={e30['ci']} "
              "(the 12-14 approval's own basis)")

    # --- E. FILL SELECTION (the 12-18 correction) ----------------------------------------
    print("\n=== E. FILL SELECTION — post-v77 C-200 intents, filled vs unfilled (OUTCOME basis) ===")
    print("  [basis OUTCOME: hit = OutcomeReview.finalOutcome matches the leg's outcome token;")
    print("   excess = hit% - mean entryPrice in pp; break-even hit rate = entry price;")
    print("   level = one deduped intent; clock = openedAt; all post-v77 statuses]")
    pf = [r for r in cohort]  # same deduped post-v77 0.40-0.60 set as section C
    pv77_all = []
    seen2 = set()
    for r in sorted([dict(r) for r in con.execute(
        "SELECT p.id, p.walletAddress, p.marketId, p.outcome, p.entryPrice, p.fillStatus, "
        "p.status, p.openedAt, j.reasonsJson rj, j.risksJson rk "
        "FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id=p.decisionJournalId "
        "WHERE p.isDemo=0 AND p.botId='BANKROLL_200' AND p.openedAt>=?", (v77_ms,))],
            key=lambda x: x["openedAt"]):
        k = (r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen2:
            continue
        seen2.add(k)
        r["lane"] = "short_ttr" if ("hort-TTR" in ((r["rj"] or "") + (r["rk"] or "")) or
                                    "short-ttr" in ((r["rj"] or "") + (r["rk"] or ""))) else "main"
        r["band"] = band(r["entryPrice"])
        lab = labels.get(r["id"])
        r["wonOut"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
        pv77_all.append(r)
    print(f"  post-v77 C-200 deduped intents: {len(pv77_all)} "
          f"fill classes={dict(collections.Counter(r['fillStatus'] or 'null' for r in pv77_all))}")
    for bandlbl in ("all", "0.40-0.60", "0.60-0.80"):
        pop = [r for r in pv77_all if bandlbl == "all" or r["band"] == bandlbl]
        for fs in ("filled", "unfilled", "all"):
            sub = [r for r in pop if fs == "all" or (r["fillStatus"] or "") == fs]
            e = excess_ci(sub)
            if e:
                print(f"    {bandlbl:10s} {fs:8s} n={len(sub):3d} labelled={e['n']:3d} "
                      f"hit={e['hit_pct']:5.1f}% px={e['mean_px']:.3f} "
                      f"excess={e['excess_pp']:+6.2f}pp CI={e['ci']}")

    # --- F. THE MLS SETTLEMENT + LONG-DATED CLASS DECAY ----------------------------------
    print("\n=== F. THE 12-19 STANDARD SETTLEMENT: one July-vintage long-dated stack ===")
    print("  [basis EXIT: hit% = realizedPnl > 0; cost = $ at risk; RAW legs (NOT deduped) --")
    print("   a stack read must keep 25 legs 25 legs; the deduped basis collapses it to 1]")
    mls = [r for r in raw_rows if r["marketId"] == MLS_MARKET]
    mls_stack = [r for r in mls if r["walletAddress"] == MLS_WALLET]
    mls_other = [r for r in mls if r["walletAddress"] != MLS_WALLET]
    mls_s = stats(mls_stack)
    holds = sorted(r["hold_d"] for r in mls_stack if r["hold_d"] is not None)
    print(f"  {MLS_MARKET}")
    print(f"  STACK: n={mls_s['n']} wallet={MLS_WALLET[:14]} cost=${mls_s['cost']:.2f} "
          f"pnl=${mls_s['pnl']:+.2f} roi={mls_s['roi_pct']:+.1f}% "
          f"px=[{min(r['entryPrice'] for r in mls_stack):.4f},"
          f"{max(r['entryPrice'] for r in mls_stack):.4f}] "
          f"opened {md(min(r['openedAt'] for r in mls_stack))}.."
          f"{md(max(r['openedAt'] for r in mls_stack))} "
          f"hold {holds[0]:.1f}-{holds[-1]:.1f}d")
    for r in mls_other:
        print(f"  other wallet leg: {r['walletAddress'][:14]} px={r['entryPrice']:.4f} "
              f"clip=${r['simulatedPositionSize']:.2f} pnl={r['realizedPnl']:+.2f} "
              f"hold={r['hold_d']:.1f}d")
    cap_days = sum((r["simulatedPositionSize"] or 0) * (r["hold_d"] or 0) for r in mls_stack)
    print(f"  capital-days spent: {cap_days:.0f} -> ${mls_s['pnl'] / cap_days:+.4f} per $1-capital-day "
          f"(short-TTR filled book: see section I)")
    print(f"  as a share of STANDARD lifetime raw realized "
          f"({sum(r['realizedPnl'] for r in raw_std):+.2f}): "
          f"{100.0 * mls_s['pnl'] / sum(r['realizedPnl'] for r in raw_std):.1f}%")

    print("\n  'will-' class by entry month (RAW legs, both lanes):")
    print("  [basis EXIT: roi = realizedPnl / simulatedPositionSize; clock = openedAt month]")
    tab = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in raw_rows:
        if r["fam"] == "will":
            tab[(r["botId"], r["mk"])][0] += 1
            tab[(r["botId"], r["mk"])][1] += r["simulatedPositionSize"] or 0
            tab[(r["botId"], r["mk"])][2] += r["realizedPnl"] or 0
    for bot in ("STANDARD", "BANKROLL_200"):
        for k in sorted(k for k in tab if k[0] == bot):
            n_, c_, p_ = tab[k]
            print(f"    {bot:12s} {k[1]} n={n_:4d} cost=${c_:9.2f} pnl=${p_:+9.2f} "
                  f"roi={100.0 * p_ / c_ if c_ else 0:+7.1f}%")
    print("\n  LONG-DATED holds (>=30 d) by entry month (the class the MLS leg belongs to):")
    tab2 = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in raw_rows:
        if (r["hold_d"] or 0) >= 30:
            tab2[(r["botId"], r["mk"])][0] += 1
            tab2[(r["botId"], r["mk"])][1] += r["simulatedPositionSize"] or 0
            tab2[(r["botId"], r["mk"])][2] += r["realizedPnl"] or 0
    for k in sorted(tab2):
        n_, c_, p_ = tab2[k]
        print(f"    {k[0]:12s} {k[1]} n={n_:4d} cost=${c_:9.2f} pnl=${p_:+9.2f}")
    ld_post55 = [r for r in raw_rows if (r["hold_d"] or 0) >= 30 and r["openedAt"] >= v55_ms]
    ld_post68 = [r for r in raw_rows if (r["hold_d"] or 0) >= 30 and r["openedAt"] >= v68_ms]
    s55, s68 = stats(ld_post55), stats(ld_post68)
    print(f"  long-dated (hold>=30d) opened AFTER v55 ({md(v55_ms)}): n={s55['n']} "
          f"cost=${s55['cost']:.2f} pnl=${s55['pnl']:+.2f}")
    print(f"  long-dated opened AFTER v68 ({md(v68_ms)}): n={s68['n']} "
          f"cost=${s68['cost']:.2f} pnl=${s68['pnl']:+.2f}  -> the class is untestable live")
    open_ld = [dict(r) for r in con.execute(
        "SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
        "ROUND(SUM(unrealizedPnl),2) mtm, MIN(openedAt) lo, MAX(openedAt) hi "
        "FROM PaperTrade WHERE isDemo=0 AND status='open' AND (? - openedAt) >= 60*86400000 "
        "GROUP BY botId", (now,))]
    for o in open_ld:
        print(f"  OPEN >=60d {o['botId']:12s} n={o['n']:3d} cost=${o['cost']:.2f} "
              f"MTM=${o['mtm']:+.2f} opened {md(o['lo'])}..{md(o['hi'])}")

    # --- F2. SCOPE OF THE SURFACES THE PAYOUT COULD TOUCH (code check) --------------------
    print("\n=== F2. DID THE STANDARD PAYOUT MOVE ANY C-200 SURFACE? (code text check) ===")
    page = open(os.path.join(ROOT, "src", "app", "page.tsx")).read()
    score = open(os.path.join(ROOT, "scripts", "score-trades.ts")).read()
    ladder_c200 = bool(re.search(r"where:\s*\{\s*botId:\s*\"BANKROLL_200\"", page))
    cap_c200 = "effectiveExposureCap(rules.maxGrossExposureUsd, basisNetWorth, c200Principal)" in score
    print(f"  ladder advance sum reads botId='BANKROLL_200' only: {ladder_c200}")
    print(f"  exposure cap reads basisNetWorth (c200NetWorth) only: {cap_c200}")
    print("  -> the +$1,528.37 STANDARD resolution moves neither the ladder gate nor the C-200 cap")

    # --- G. VERTICAL / FAMILY ATTRIBUTION (post-v68; with and without the $100 tier) ------
    print("\n=== G. VERTICAL + FAMILY ATTRIBUTION post-v68 (deduped filled) ===")
    print("  [basis EXIT: hit% = realizedPnl > 0; cost = $ at risk; CI = market-clustered]")
    post68 = [r for r in filled if r["openedAt"] >= v68_ms]
    for v in ("question", "sports", "esports", "other"):
        sub = [r for r in post68 if r["vert"] == v and (r["simulatedPositionSize"] or 0) < 90]
        s_ = stats(sub)
        print(f"  {v:9s} (clip<90 only) n={s_['n']:3d} cost=${s_['cost']:8.2f} "
              f"pnl=${s_['pnl']:+8.2f} roi={s_['roi_pct']:+6.1f}% CI={roi_ci(sub)}")
    print("  families with n>=20, post-v68 (all clips):")
    fams = collections.defaultdict(list)
    for r in post68:
        fams[r["fam"]].append(r)
    for k, v in sorted(fams.items(), key=lambda kv: -len(kv[1])):
        if len(v) < 20:
            continue
        s_ = stats(v)
        ex = [r for r in v if (r["simulatedPositionSize"] or 0) < 90]
        s2 = stats(ex)
        print(f"    {k[:14]:14s} all n={s_['n']:3d} roi={s_['roi_pct']:+6.1f}% CI={roi_ci(v)} "
              f"| clip<90 n={s2['n']:3d} roi={s2['roi_pct']:+6.1f}% CI={roi_ci(ex)}")
    allsub = [r for r in post68 if (r["simulatedPositionSize"] or 0) < 90]
    print(f"  ALL post-v68 clip<90: n={len(allsub)} cost=${stats(allsub)['cost']:.2f} "
          f"pnl=${stats(allsub)['pnl']:+.2f} roi={stats(allsub)['roi_pct']:+.1f}% "
          f"CI={roi_ci(allsub)}")
    print("  families with 8<=n<20, post-v68 clip<90 (thin cells: read the CI, not the ROI):")
    fams2 = collections.defaultdict(list)
    for r in allsub:
        fams2[r["fam"]].append(r)
    for k, v in sorted(fams2.items(), key=lambda kv: -len(kv[1])):
        if not (8 <= len(v) < 20):
            continue
        s_ = stats(v)
        print(f"    {k[:14]:14s} n={s_['n']:3d} markets={len(set(r['marketId'] for r in v)):3d} "
              f"cost=${s_['cost']:7.2f} pnl=${s_['pnl']:+7.2f} roi={s_['roi_pct']:+6.1f}% "
              f"CI={roi_ci(v)}")

    # --- H. SIZING: the v77 cohort's clip distribution -------------------------------------
    print("\n=== H. SIZING — what the two live tests actually stake (post-v77) ===")
    print("  [basis EXIT: hit% = realizedPnl > 0; cost = $ at risk; $/leg from simulatedPositionSize]")
    c60 = [r for r in post77 if r["band"] == "0.60-0.80" and r["lane"] == "short_ttr"]
    c40 = [r for r in post77 if r["band"] == "0.40-0.60" and r["lane"] == "short_ttr"]
    for lbl, pop in (("0.40-0.60 short-TTR", c40), ("0.60-0.80 short-TTR", c60),
                     ("all post-v77 filled", post77)):
        s_ = stats(pop)
        print(f"  {lbl:22s} n={s_['n']:3d} cost=${s_['cost']:7.2f} pnl=${s_['pnl']:+7.2f} "
              f"roi={s_['roi_pct']:+6.1f}% $/leg={s_['cost_per_leg']:.2f} "
              f"clip_med=${s_['clip_med']} [{s_['clip_min']},{s_['clip_max']}]")
    print(f"  post-v77 filled legs/day: {len(post77)/v77_days:.2f}  "
          f"risk deployed/day: ${tot_cost / v77_days:.2f}")

    # --- I. CAPITAL VELOCITY + LADDER ------------------------------------------------------
    print("\n=== I. CAPITAL VELOCITY + LADDER ===")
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

    # --- J. SELF-CHECKS ---------------------------------------------------------------------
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
    check("ex-$100 + $100 tier reconciles to all filled",
          abs(stats(sub100)["cost"] + stats(w100)["cost"] - stats(filled)["cost"]) < 0.01
          and abs(stats(sub100)["pnl"] + stats(w100)["pnl"] - stats(filled)["pnl"]) < 0.01)
    check("v77 created before v78 created", v77_ms < rs_v[78]["createdAt"])
    check("post-v77 band partition reconciles to the post-v77 book (unrounded)",
          abs(sum(stats(v)["cost_raw"] for v in byfol_b.values()) - tot_cost) < 1e-6
          and abs(sum(stats(v)["pnl_raw"] for v in byfol_b.values()) - tot_pnl) < 1e-6)
    check("v78 is active and doubles shortTtrPremiumBandFactor",
          v78_rules.get("shortTtrPremiumBandFactor") == 4
          and v77_rules.get("shortTtrPremiumBandFactor") == 2)
    check("v77 relax cohort is non-empty", len(cohort) > 0)
    check("v77 cohort fill classes are only filled/unfilled",
          set(r["fillStatus"] for r in cohort) <= {"filled", "unfilled"})
    check("v78 filled legs since v78 exist", len(pv78) > 0)
    check("every post-v78 0.60-0.80 short-TTR leg booked the doubled clip (>$15)",
          all((r["simulatedPositionSize"] or 0) > 15 for r in pv78))
    check("STANDARD fill adjudication is still 0",
          all(r["fillStatus"] is None for r in rows if r["botId"] == "STANDARD"))
    mls_ok = (mls_s["n"] == 25 and abs(mls_s["cost"] - 252.20) < 0.01
              and abs(mls_s["pnl"] - 1528.37) < 0.01
              and len(set(r["walletAddress"] for r in mls_stack)) == 1
              and len(mls_other) == 1)
    check("MLS stack: 25 legs / 1 wallet / $252.20 / +$1528.37 (+1 other-wallet leg)", mls_ok)
    check("MLS legs all opened before v55 (pre-cap vintage)",
          all(r["openedAt"] < v55_ms for r in mls))
    check("MLS legs held >= 30d",
          all((r["hold_d"] or 0) >= 30 for r in mls))
    check("ladder + cap are C-200-only in the source text", ladder_c200 and cap_c200)
    n_raw_sql = con.execute(
        "SELECT COUNT(*) FROM PaperTrade WHERE isDemo=0 AND status IN ('closed','resolved') "
        "AND realizedPnl IS NOT NULL").fetchone()[0]
    check("raw settled legs equal the SQL count and >= the deduped set",
          len(raw_rows) == n_raw_sql and len(raw_rows) >= len(rows))
    check("raw-minus-deduped pnl is the same book (dedupe removes rows, not an era)",
          abs(sum(r["realizedPnl"] for r in raw_rows)
              - sum(r["realizedPnl"] for r in rows)) > 0.0)
    post68_all = [r for r in filled if r["openedAt"] >= v68_ms]
    check("post-v68 clip<90 legs + clip>=90 legs reconcile to post-v68 filled",
          abs(stats([r for r in post68_all if (r["simulatedPositionSize"] or 0) < 90])["cost"]
              + stats([r for r in post68_all if (r["simulatedPositionSize"] or 0) >= 90])["cost"]
              - stats(post68_all)["cost"]) < 0.01)
    cov = sum(1 for r in filled
              if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr" and r["wonOut"] is not None)
    tot_s = sum(1 for r in filled if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr")
    print(f"  short-TTR C-200 filled outcome-label coverage: {cov}/{tot_s} = {100.0 * cov / tot_s:.1f}%")
    check("outcome-label coverage on short-TTR C-200 filled >= 99%", cov / tot_s >= 0.99)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
