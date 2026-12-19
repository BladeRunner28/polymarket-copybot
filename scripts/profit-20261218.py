#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-18 — the v78 clip doubling has had its first contact (a full
$19.85 loss) and its pre-registered revert bar (100 filled legs) sits ~87 days out at
the cell's own fill rate; the 0.40-0.60 watch cell fell a 5th consecutive read.

WHAT IS NEW SINCE THE 12-17 REVIEW:
  1. v78 first contact: dota2-modus-mnsp-2026-12-17-game2, px 0.6613, clip $19.85
     (the doubled clip) -> -$19.85. The 0.60-0.80 filled cell fell +3.4% -> +1.0%,
     ex-top-5 -0.4% -> -2.7%.
  2. The 0.40-0.60 short-TTR C-200 watch cell fell a 5th consecutive read:
     +9.7% -> +5.5%, ex-top-5 -1.4% -> -5.2%.
  3. The v77 relax cohort is n=15, -21.5% (was n=13, -8.3% at 12-17); its own
     ROI stop (ROI < -10% at n>=25) needs 10 more settled fills (~3.3 d).
  4. NEW SECTION D: the v78 pre-registered exit bar (100 filled legs) measured
     against the cell's own fill rate -> when does it actually speak?
  5. NEW SECTION E: fill selection in the v77 relax cohort — does the fill status
     select winners or losers (outcome basis on filled vs unfilled intents)?
  6. NEW SECTION J: the $100-tier that carries 92.6% of the filled book's loss —
     what is it, and is it still live?

BASIS (same as the committed predecessors profit-20261215/16/17.py):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS at risk -- never x entryPrice)
  pnl    = realizedPnl, status IN ('closed','resolved') (TR-15 OR), isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, 2,000 draws, seed 7 (seeds 1-20 in section B)
  hit%   = realizedPnl > 0 (EXIT sign); outcome basis (hit = OutcomeReview.finalOutcome
           matches the leg's outcome token, break-even hit rate = entry price) is
           labelled wherever used.
Read-only: prisma/dev.db mode=ro. Writes nothing.
(2026-12-19 Lane B: was mode=ro&immutable=1, which ignores the -wal and reads the last
checkpoint -- measured on 12-19 it missed 3 settlements incl. a cohort leg.)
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

# 12-17 review ran at 07:40 CST = 2026-12-17T13:40Z; legs settled after this are "new".
READ_1217_MS = int(dt.datetime(2026, 12, 17, 13, 40, tzinfo=dt.timezone.utc).timestamp() * 1000)

# yesterday's read (drafts/profit-recs-20261217.md) -- quoted for the delta table only
PREV = {
    "0.40-0.60": {"n": 82, "cost": 122.75, "pnl": 11.96, "roi": 9.7,
                  "ci": [-12.7, 34.9], "seed_pos": 0, "ex5_roi": -1.4},
    "0.60-0.80": {"n": 103, "cost": 837.13, "pnl": 28.27, "roi": 3.4,
                  "ci": [-9.7, 16.6], "seed_pos": 0, "ex5_roi": -0.4},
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


def md(ms):
    if not ms:
        return None
    return dt.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m-%d")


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
    print(f"READ_1217_MS = {READ_1217_MS} -> {m(READ_1217_MS)} UTC (12-17 review)")
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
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
    v78_ms = rs_v[78]["createdAt"]
    v77_rules = json.loads(rs_v[77]["rulesJson"])
    v78_rules = json.loads(rs_v[78]["rulesJson"])
    print(f"settled deduped legs={len(rows)}  fill-confirmed={len(filled)}  "
          f"max openedAt={m(now)} UTC")
    print(f"v77 created {m(v77_ms)} UTC  c200SkipBandRange={v77_rules.get('c200SkipBandRange')!r}  "
          f"shortTtrPremiumBandFactor={v77_rules.get('shortTtrPremiumBandFactor')}")
    print(f"v78 created {m(v78_ms)} UTC  "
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
    print("\n=== B. WATCH CELLS: today vs the 12-17 07:40 CST read; legs settled since ===")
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
        print(f"    prev (12-17): n={p['n']} cost=${p['cost']:.2f} pnl=${p['pnl']:+.2f} "
              f"roi={p['roi']:+.1f}% CI={p['ci']} seeds={p['seed_pos']}/20 ex5={p['ex5_roi']:+.1f}%")
        print(f"    today       : n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
              f"roi={s['roi_pct']:+.1f}% CI={ci} seeds={npos}/20 ex5={s['ex5_roi_pct']:+.1f}% "
              f"$/leg={s['cost_per_leg']:.2f} hit%={s['win_pct']:.1f}")
        print(f"      delta     : n {p['n']}->{s['n']} (${s['pnl'] - p['pnl']:+.2f}), "
              f"roi {p['roi']:+.1f}%->{s['roi_pct']:+.1f}%")
        print(f"    20-seed CI low range {min(x[0] for x in lows if x):+.1f} .. "
              f"{max(x[0] for x in lows if x):+.1f}")
        new = sorted([r for r in cell
                      if (r["closedAt"] or r["resolvedAt"] or 0) >= READ_1217_MS],
                     key=lambda r: (r["closedAt"] or r["resolvedAt"] or 0))
        print(f"    legs in this cell SETTLED since 12-17 13:40Z: {len(new)}")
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
    print(f"  raw fill classes: {dict(collections.Counter(r['fillStatus'] or 'null' for r in raw))}")
    print(f"  cohort status  : {dict(collections.Counter(r['status'] for r in cohort))}")
    print(f"  cohort fill    : {dict(collections.Counter(r['fillStatus'] or 'null' for r in cohort))}")
    print(f"  cohort rv      : {dict(collections.Counter(r['rv'] for r in cohort))}")
    cfc = [r for r in cohort if r["fillStatus"] == "filled"
           and r["status"] in ("closed", "resolved") and r["realizedPnl"] is not None]
    c_cost = sum(r["simulatedPositionSize"] or 0 for r in cfc)
    c_pnl = sum(r["realizedPnl"] or 0 for r in cfc)
    rate = len(cfc) / days
    c_roi = 100.0 * c_pnl / c_cost if c_cost else 0.0
    print(f"  cohort settled-filled n={len(cfc):3d} cost=${c_cost:7.2f} pnl=${c_pnl:+7.2f} "
          f"roi={c_roi:+6.1f}% CI={roi_ci(cfc)} rate={rate:.2f}/d")
    need = max(0, 25 - len(cfc))
    eod = dt.datetime.utcfromtimestamp(
        (now + (need / rate) * 86400000.0) / 1000.0).strftime("%Y-%m-%d")
    print(f"  ROI arm (n>=25): needs {need} more at {rate:.2f}/d = {need / rate:.1f} d -> "
          f"~{eod} UTC; today already reads roi={c_roi:+.1f}% "
          f"({'BELOW' if c_roi < -10 else 'above'} the -10% stop)")
    print("  throughput arms: cohort {:.2f}/d (<5 -> REVERT) vs lane 9.01/d (KEEP) — "
          "unchanged split; R1 (drop throughput arm) is pending".format(rate))
    for lbl, lo, hi in (("post-v77", v77_ms, now + 1),
                        ("pre-v77 7d", v77_ms - 7 * 86400000, v77_ms),
                        ("pre-v77 14d", v77_ms - 14 * 86400000, v77_ms)):
        sub = [r for r in rows if r["botId"] == "BANKROLL_200" and lo <= r["openedAt"] < hi]
        f = [r for r in sub if r["fillStatus"] == "filled"]
        dd = (min(hi, now) - lo) / 86400000.0
        print(f"    lane {lbl:12s} d={dd:5.2f} opened={len(sub):3d} filled={len(f):3d} "
              f"({len(f)/dd:4.2f}/d) fill_share={100.0 * len(f) / max(1, len(sub)):4.1f}%")
    print("  cohort filled legs:")
    for r in sorted([r for r in cohort if r["fillStatus"] == "filled"], key=lambda x: x["openedAt"]):
        pnl_s = f"{r['realizedPnl']:+.2f}" if r["realizedPnl"] is not None else "None"
        print(f"    {m(r['openedAt'])} {r['marketId'][:40]:40s} px={r['entryPrice']:.3f} "
              f"clip=${r['simulatedPositionSize']:.2f} pnl={pnl_s:>7s} {r['status']}")

    # --- C2. THE LIVE BOOK SINCE v77 (C-200, deduped settled-filled) ---------------------
    print("\n=== C2. THE C-200 BOOK SINCE v77 (entry-vintage, deduped, settled-filled) ===")
    post77 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v77_ms
              and r["fillStatus"] == "filled"]
    byfol_b = collections.defaultdict(list)
    for r in post77:
        byfol_b[(r["lane"], r["band"])].append(r)
    tot_cost = sum(r["simulatedPositionSize"] or 0 for r in post77)
    tot_pnl = sum(r["realizedPnl"] or 0 for r in post77)
    print(f"  post-v77 settled-filled book: n={len(post77)} cost=${tot_cost:.2f} "
          f"pnl=${tot_pnl:+.2f}")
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

    # --- D. v78 EXIT BAR CLOCK ----------------------------------------------------------
    print("\n=== D. v78 CLIP DOUBLING — first contact and the 100-FILLED-LEG REVERT BAR CLOCK ===")
    cell = [r for r in filled if r["botId"] == "BANKROLL_200"
            and r["lane"] == "short_ttr" and r["band"] == "0.60-0.80"]
    s = stats(cell)
    ci = roi_ci(cell)
    print(f"  filled cell today: n={s['n']} cost=${s['cost']:.2f} pnl=${s['pnl']:+.2f} "
          f"roi={s['roi_pct']:+.1f}% CI={ci} ex5={s['ex5_roi_pct']:+.1f}% $/leg={s['cost_per_leg']:.2f}")
    pv77 = [r for r in cell if (r["rv"] or 0) >= 77]
    v77_days = max((now - v77_ms) / 86400000.0, 0.01)
    rate77 = len(pv77) / v77_days
    v78_days = max((now - v78_ms) / 86400000.0, 0.01)
    pv78 = [r for r in cell if (r["rv"] or 0) >= 78]
    rate78 = len(pv78) / v78_days
    print(f"  post-v77 cell fill rate: {len(pv77)}/{v77_days:.2f}d = {rate77:.2f} filled legs/day")
    print(f"  post-v78 cell fill rate: {len(pv78)}/{v78_days:.2f}d = {rate78:.2f} filled legs/day "
          f"({len(pv78)} leg of the 100-leg bar)")
    for lbl, rt in (("post-v77 rate", rate77), ("post-v78 rate", rate78)):
        if rt > 0:
            left = max(0, 100 - len(pv78))
            dd_ = left / rt
            when = dt.datetime.utcfromtimestamp((now + dd_ * 86400000.0) / 1000.0).strftime("%Y-%m-%d")
            print(f"  bar at {lbl:13s} ({rt:.2f}/d): {left} legs left -> {dd_:.0f} d -> ~{when}")
    extra = sum((r["simulatedPositionSize"] or 0) - 9.92 for r in pv78)
    print(f"  extra $ risk deployed by the v78 doubling on filled legs so far: "
          f"${extra:+.2f} (nominal +$9.92/leg); realised pnl on those legs: "
          f"${sum(r['realizedPnl'] or 0 for r in pv78):+.2f}")
    # pre-v77 cell fill rate: what the 12-14 decision rule assumed ("1.9 filled legs/day")
    pre_rate = None
    for lbl, lo, hi in (("pre-v77 30d", v77_ms - 30 * 86400000, v77_ms),
                        ("pre-v77 14d", v77_ms - 14 * 86400000, v77_ms),
                        ("pre-v77 7d", v77_ms - 7 * 86400000, v77_ms)):
        sub = [r for r in filled if r["botId"] == "BANKROLL_200"
               and r["lane"] == "short_ttr" and r["band"] == "0.60-0.80"
               and lo <= r["openedAt"] < hi]
        dd = (hi - lo) / 86400000.0
        rt = len(sub) / dd
        if lbl == "pre-v77 30d":
            pre_rate = rt
        print(f"  cell {lbl:11s}: {len(sub)} filled legs / {dd:.0f}d = {rt:.2f}/d")
    import math
    if pre_rate:
        lam = pre_rate * 30.0
        p_lt30 = sum(math.exp(-lam) * (lam ** k) / math.factorial(k) for k in range(30))
        print(f"  reach check in the 12-14 rule ('fewer than 30 filled legs in 30 days'): "
              f"at the cell's pre-v77 rate {pre_rate:.2f}/d (lambda={lam:.1f}) "
              f"P(<30 arrive) = {100.0 * p_lt30:.0f}% -> "
              f"{'MIS-SET (coin-flip)' if 0.25 < p_lt30 < 0.75 else 'ok'}")
    lam_now = rate77 * 30.0
    p_lt30_now = sum(math.exp(-lam_now) * (lam_now ** k) / math.factorial(k) for k in range(30))
    print(f"  same reach check at the cell's CURRENT post-v77 rate {rate77:.2f}/d "
          f"(lambda={lam_now:.1f}): P(<30 arrive) = {100.0 * p_lt30_now:.0f}% -> "
          f"{'MIS-SET (coin-flip)' if 0.25 < p_lt30_now < 0.75 else 'ok'}")
    # cell flow: opened intents pre-v77 vs post-v77 (all C-200 in the band, and short-TTR only)
    for lbl, lo, hi in (("pre-v77 14d", v77_ms - 14 * 86400000, v77_ms), ("post-v77", v77_ms, now + 1)):
        sub = [r for r in con.execute(
            "SELECT fillStatus, status FROM PaperTrade WHERE isDemo=0 AND botId='BANKROLL_200' "
            "AND entryPrice>=0.6 AND entryPrice<0.8 AND openedAt>=? AND openedAt<?", (lo, hi))]
        dd = (min(hi, now) - lo) / 86400000.0
        nf = sum(1 for r in sub if r[0] == "filled")
        print(f"  cell flow {lbl:12s}: opened={len(sub)} ({len(sub)/dd:.2f}/d) "
              f"filled={nf} ({nf/dd:.2f}/d) fill_share={100.0 * nf / max(1, len(sub)):.0f}%")
        st = [r for r in con.execute(
            "SELECT p.fillStatus, j.reasonsJson rj, j.risksJson rk FROM PaperTrade p "
            "LEFT JOIN DecisionJournal j ON j.id=p.decisionJournalId "
            "WHERE p.isDemo=0 AND p.botId='BANKROLL_200' AND p.entryPrice>=0.6 AND p.entryPrice<0.8 "
            "AND p.openedAt>=? AND p.openedAt<?", (lo, hi))
            if "hort-TTR" in ((r["rj"] or "") + (r["rk"] or ""))
            or "short-ttr" in ((r["rj"] or "") + (r["rk"] or ""))]
        print(f"  short-TTR cell flow {lbl:12s}: opened={len(st)} ({len(st)/dd:.2f}/d) "
              f"filled={sum(1 for r in st if r['fillStatus'] == 'filled')}")
    # the keep / revert thresholds written in the 12-14 decision rule (text check)
    d14 = open(os.path.join(ROOT, "drafts", "profit-recs-20261214.md")).read()
    keep_txt = "filled ROI \u2265 +5%" in d14 and "excess \u2265 +3pp" in d14
    rev_txt = "filled ROI \u2264 0" in d14
    print(f"  12-14 decision text present: keep=[ROI>=+5% AND excess>=+3pp]={keep_txt} "
          f"revert=[ROI<=0 or excess<=0]={rev_txt} -> DEAD ZONE (0,+5)={keep_txt and rev_txt}")
    # how much of C-200's post-v77 INTENT flow is the v77 relax band itself
    c200_open = [r for r in con.execute(
        "SELECT entryPrice FROM PaperTrade WHERE isDemo=0 AND botId='BANKROLL_200' "
        "AND openedAt>=? AND openedAt<=?", (v77_ms, now)) if True]
    inband = sum(1 for r in c200_open if r[0] is not None and 0.4 <= r[0] < 0.6)
    print(f"  v77 relax band share of C-200 intents opened since v77: "
          f"{inband}/{len(c200_open)} = {100.0 * inband / max(1, len(c200_open)):.0f}%")
    for lbl, lo, hi in (("pre-v77 7d", v77_ms - 7 * 86400000, v77_ms), ("post-v77", v77_ms, now + 1)):
        n_all = con.execute(
            "SELECT COUNT(*) FROM PaperTrade WHERE isDemo=0 AND botId='BANKROLL_200' "
            "AND openedAt>=? AND openedAt<?", (lo, hi)).fetchone()[0]
        dd = (min(hi, now) - lo) / 86400000.0
        print(f"  C-200 intents {lbl:11s}: {n_all} in {dd:.2f}d = {n_all/dd:.1f}/d")
    # expected $/day of the v78 doubling at the cell's realised filled ROI and clip
    clip = 19.84
    if ci:
        print(f"  v78 expected $/leg at ${clip:.2f} x roi {s['roi_pct']:+.1f}%: "
              f"point ${clip * s['roi_pct'] / 100.0:+.2f}  "
              f"CI [${clip * ci[0] / 100.0:+.2f}, ${clip * ci[1] / 100.0:+.2f}]")
        print(f"  v78 expected $/day at {rate77:.2f} filled/d: "
              f"point ${clip * s['roi_pct'] / 100.0 * rate77:+.2f}  "
              f"CI [${clip * ci[0] / 100.0 * rate77:+.2f}, ${clip * ci[1] / 100.0 * rate77:+.2f}] "
              f"({100.0 * clip * s['roi_pct'] / 100.0 * rate77 / 250.0:+.2f}% of the $250 rung)")
    # outcome basis on the cell (all-intent vs filled) -- the basis the 12-14 approval quoted
    ss = [r for r in rows if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr"
          and r["band"] == "0.60-0.80"]
    sf = [r for r in ss if r["fillStatus"] == "filled"]
    for lbl, pop in (("all-intent", ss), ("filled", sf)):
        e = excess_ci(pop)
        if e:
            print(f"  OUTCOME basis {lbl:10s}: n={e['n']} hit={e['hit_pct']}% px={e['mean_px']:.3f} "
                  f"excess={e['excess_pp']:+.2f}pp CI={e['ci']} coverage="
                  f"{sum(1 for r in pop if r['wonOut'] is not None)}/{len(pop)}")
    cut30 = now - 30 * 86400000
    e30 = excess_ci([r for r in ss if r["openedAt"] >= cut30])
    if e30:
        print(f"  OUTCOME basis all-intent 30d: n={e30['n']} hit={e30['hit_pct']}% "
              f"px={e30['mean_px']:.3f} excess={e30['excess_pp']:+.2f}pp CI={e30['ci']}")

    # --- E. FILL SELECTION IN THE v77 RELAX COHORT -------------------------------------
    print("\n=== E. FILL SELECTION — v77 relax cohort, filled vs unfilled (OUTCOME basis) ===")
    print("  [basis OUTCOME: hit = OutcomeReview.finalOutcome matches the leg's outcome token;")
    print("   excess = hit% - mean entryPrice in pp; break-even hit rate = entry price;")
    print("   level = one deduped intent; clock = openedAt]")
    for lbl, pop in (("filled", [r for r in cohort if r["fillStatus"] == "filled"]),
                     ("unfilled", [r for r in cohort if r["fillStatus"] == "unfilled"]),
                     ("all cohort", cohort)):
        cov = [r for r in pop if r["wonOut"] is not None]
        if not cov:
            print(f"  {lbl:10s} n={len(pop):3d} outcome labels 0 -> no read")
            continue
        e = excess_ci(pop)
        mean_hit = sum(r["wonOut"] for r in cov) / len(cov)
        mean_px = sum(r["entryPrice"] for r in cov) / len(cov)
        print(f"  {lbl:10s} n={len(pop):3d} labels={len(cov):3d} hit={100.0 * mean_hit:.1f}% "
              f"px={mean_px:.3f} excess={100.0 * (mean_hit - mean_px):+.2f}pp "
              f"CI={e['ci'] if e else None}")
    ff = [r for r in cohort if r["fillStatus"] in ("filled", "unfilled")]
    if ff:
        hi_ = [r for r in ff if r["entryPrice"] >= 0.5]
        lo_ = [r for r in ff if r["entryPrice"] < 0.5]
        for lbl, pop in (("px>=0.50", hi_), ("px<0.50", lo_)):
            nf = sum(1 for r in pop if r["fillStatus"] == "filled")
            print(f"  fill rate {lbl:8s}: {nf}/{len(pop)} = {100.0 * nf / max(1, len(pop)):.1f}%")

    # --- F. VERTICAL ATTRIBUTION + ESPORTS UNLOCK CHECK --------------------------------
    print("\n=== F. FILLED BY VERTICAL (all lanes) + FLOW MIGRATION ===")
    for v in ("question", "sports", "esports", "other"):
        sub = [r for r in filled if r["vert"] == v]
        s_ = stats(sub)
        print(f"  {v:9s} n={s_['n']:3d} cost=${s_['cost']:8.2f} pnl=${s_['pnl']:+8.2f} "
              f"roi={s_['roi_pct']:+6.1f}% CI95={roi_ci(sub)} ex5={s_['ex5_roi_pct']:+6.1f}%")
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
    se = stats(esp)
    b7 = [r for r in rows if r["openedAt"] >= now - 7 * 86400000 and r["botId"] == "BANKROLL_200"]
    share7 = 100.0 * collections.Counter(r["vert"] for r in b7)["esports"] / max(1, len(b7))
    print(f"  12-16 research unlock bar (7d B200 esports share>=40%, filled esports n>=150, "
          f"CI low<0, ex-top5<0): share={share7:.1f}% n={se['n']} (>=150: "
          f"{'OK' if se['n'] >= 150 else 'NOT MET'}) ex5={se['ex5_roi_pct']:+.1f}% CI={roi_ci(esp)}")

    # --- G. SIZING: BAND MAP (short-TTR C-200 filled) ---------------------------------
    print("\n=== G. SIZING vs EDGE (short-TTR C-200 filled; basis OUTCOME for excess) ===")
    print("  [basis OUTCOME: hit% = OutcomeReview.finalOutcome matches the leg's outcome; "
          "excess = hit - mean entryPrice in pp; break-even hit rate = entry price; "
          "population = short-TTR C-200; clock = openedAt; level = one deduped leg]")
    print("  band       n    hit%   px     excess   CI95            f*%   live$/leg  roi%   pnl/cap-day")
    ss = [r for r in rows if r["botId"] == "BANKROLL_200" and r["lane"] == "short_ttr"]
    sf = [r for r in ss if r["fillStatus"] == "filled"]
    for bl in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80"):
        sub = [r for r in sf if r["band"] == bl]
        if not sub:
            continue
        e = excess_ci(sub)
        s_ = stats(sub)
        fstar = kelly_f(e["excess_pp"], e["mean_px"]) if e else None
        cds = sum((r["simulatedPositionSize"] or 0) * (r["hold_d"] or 0) for r in sub
                  if r["hold_d"] is not None)
        live = sum(r["simulatedPositionSize"] for r in sub
                   if r["openedAt"] >= now - 30 * 86400000) / max(1, len(
                       [r for r in sub if r["openedAt"] >= now - 30 * 86400000]))
        if e:
            print(f"  {bl:10s} {s_['n']:3d} {e['hit_pct']:5.1f} {e['mean_px']:.3f} "
                  f"{e['excess_pp']:+6.2f}pp [{e['ci'][0]:+6.2f},{e['ci'][1]:+6.2f}] "
                  f"{(fstar if fstar is not None else 0):+5.1f}  ${live:5.2f}    "
                  f"{s_['roi_pct']:+5.1f}% ${s_['pnl'] / cds if cds else 0:+.3f} (cd={cds:.0f})")
        else:
            print(f"  {bl:10s} {s_['n']:3d}  no outcome-basis CI (n<5 markets) "
                  f"roi={s_['roi_pct']:+5.1f}%")
    lane_e = excess_ci(sf)
    lane_all = excess_ci(ss)
    if lane_all and lane_e:
        print(f"  LANE all-intent n={lane_all['n']} hit={lane_all['hit_pct']}% px={lane_all['mean_px']:.3f} "
              f"excess={lane_all['excess_pp']:+.2f}pp CI={lane_all['ci']} headroom={lane_all['headroom_c']:+.1f}c")
        print(f"  LANE filled     n={lane_e['n']} hit={lane_e['hit_pct']}% px={lane_e['mean_px']:.3f} "
              f"excess={lane_e['excess_pp']:+.2f}pp CI={lane_e['ci']} headroom={lane_e['headroom_c']:+.1f}c")

    # --- H. SURVIVOR SCAN ----------------------------------------------------------------
    print("\n=== H. SURVIVOR SCAN (money: n>=50, ex-top5>0, CI low>0) ===")
    surv = []
    for lane in ("short_ttr", "main"):
        for lo, hi in BANDS:
            bl = f"{lo:.2f}-{hi:.2f}"
            sub = [r for r in filled if r["botId"] == "BANKROLL_200"
                   and r["lane"] == lane and r["band"] == bl]
            if len(sub) < 50:
                continue
            s_ = stats(sub)
            ci = roi_ci(sub)
            ok = ci is not None and ci[0] > 0 and (s_["ex5_pnl"] or 0) > 0
            print(f"  {lane:9s} {bl} n={s_['n']:3d} roi={s_['roi_pct']:+6.1f}% CI={ci} "
                  f"ex5={s_['ex5_pnl']:+.2f} -> {'PASS' if ok else 'fail'}")
            if ok:
                surv.append((lane, bl, s_["n"]))
    print(f"  SURVIVORS (money): {surv if surv else 'NONE'}")

    # --- I. CAPITAL VELOCITY + LADDER ---------------------------------------------------
    print("\n=== I. CAPITAL VELOCITY + LADDER ===")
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

    # --- J. THE $100 TIER ------------------------------------------------------------------
    print("\n=== J. THE $100 TIER (>= $90 clip, 92.6% of filled loss) ===")
    by_bot = collections.Counter(r["botId"] for r in w100)
    print(f"  n={len(w100)} by bot={dict(by_bot)}  opened range "
          f"{md(min(r['openedAt'] for r in w100))} .. {md(max(r['openedAt'] for r in w100))}")
    last30 = [r for r in w100 if r["openedAt"] >= now - 30 * 86400000]
    print(f"  opened in last 30d: n={len(last30)} "
          f"cost=${sum(r['simulatedPositionSize'] or 0 for r in last30):.2f} "
          f"pnl=${sum(r['realizedPnl'] or 0 for r in last30):+.2f}")
    parts = []
    for bl in sorted({r["band"] for r in w100}):
        sb = [r for r in w100 if r["band"] == bl]
        parts.append(f"{bl}:{stats(sb)['n']}/{stats(sb)['pnl']:+.0f}")
    print("  by band: " + " ".join(parts))

    # --- K. SELF-CHECKS ---------------------------------------------------------------------
    print("\n=== K. SELF-CHECKS ===")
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
    check("post-v77 band partition reconciles to the post-v77 book",
          abs(sum(stats(v)["cost"] for v in byfol_b.values()) - tot_cost) < 0.01
          and abs(sum(stats(v)["pnl"] for v in byfol_b.values()) - tot_pnl) < 0.01)
    check("v78 is active and doubles shortTtrPremiumBandFactor",
          v78_rules.get("shortTtrPremiumBandFactor") == 4
          and v77_rules.get("shortTtrPremiumBandFactor") == 2)
    check("v77 relax cohort is non-empty", len(cohort) > 0)
    check("v77 cohort fill classes are only filled/unfilled",
          set(r["fillStatus"] for r in cohort) <= {"filled", "unfilled"})
    check("v78 filled legs since v78 exist", len(pv78) > 0)
    check("12-14 v78 keep/revert thresholds parsed from the draft text",
          keep_txt and rev_txt)
    check("every post-v78 cell leg booked the doubled clip (>$15)",
          all((r["simulatedPositionSize"] or 0) > 15 for r in pv78))
    check("STANDARD fill adjudication is still 0",
          all(r["fillStatus"] is None for r in rows if r["botId"] == "STANDARD"))
    cov = sum(1 for r in sf if r["wonOut"] is not None)
    print(f"  short-TTR C-200 filled outcome-label coverage: {cov}/{len(sf)} = {100.0 * cov / len(sf):.1f}%")
    check("outcome-label coverage on short-TTR C-200 filled >= 99%", cov / len(sf) >= 0.99)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
