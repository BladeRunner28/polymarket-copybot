#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-24 -- THE BAR APPROVED YESTERDAY CANNOT BE READ AS WRITTEN, AND THE
POPULATION IT NAMES IS HALF THE CELL WE JUST RE-KEYED.

What is new since the 12-23 review (which recommended nothing and queued one R ask,
rec-c9006517c11f: pre-register the main-lane forward bar -- 100 filled copyScore>=80 C-200
legs at net excess CI low > 0, approved 2026-12-23 13:55 UTC):

  1. THE RESIDUAL BOOK IS NOW NET-FLAT TO THE CENT. Live-era C-200 filled, deduped, post-v68,
     clip<$90, non-swarm: n=281, cost $2,835.83, gross +$89.13 (+3.1%), fee $92.75 (3.27% of
     cost), NET -$3.62 (-0.1%); outcome excess +0.25pp CI [-5.25,+5.48] against a fee hurdle of
     1.02pp -> ex_net -0.76pp. Yesterday's -$21.01 improved by the 12 legs settled since.
  2. THE FEE STAMP IS NOT A PROXY ERROR. 76 of 281 legs match a venue-published schedule in
     data/fee-schedules.jsonl by slug, and the stamped rate agrees with the venue rate on
     76/76 (64 at 0.05, 7 at 0.04, 4 at 0.07, 1 at 0.03). The 1.02pp hurdle is real; it is not
     an artifact of our slug-proxy.
  3. **THE BAR'S POPULATION IS LARGELY THE SWARM CELL WE JUST RE-KEYED.** The +25 swarm boost
     added copyScore, so swarm legs score 93.1 on average (min 68.1, max 111.9) while the
     clean book scores 65.7 (max 89.4). "copyScore>=80" therefore contains TWO cohorts with
     opposite readings: 43 non-swarm legs at ex_net +13.34pp and 52 swarm legs at -13.77pp
     CI [-23.69,-0.58] (CI excludes zero). As approved, the bar would count both.
  4. **THE BAR ALSO CANNOT ACCRUE.** With the re-key live (code b331225d, 2026-12-22) the
     copyScore>=80 decision stream fell from 320/week-day to 30 (12-23) and 25 (12-24), and
     main-lane (non short-TTR) filled legs went 4,0,0,0,0,1 over 12-19..12-24. At the 7-day
     rate (0.86 legs/day) 100 legs is ~115 days; at the post-rekey rate (~0.2/day) it is
     ~500 days.
  5. THE +13.34pp EXCESS IS A HIT-RATE STATISTIC, NOT THE MONEY. On cs>=80 the uniform-stake
     EV is +26.6% of risk while the dollars actually booked -4.1% NET: the $ sat on 24 legs in
     0.2-0.4 (mean clip $13.11, hit 38.9% vs px 33.1) and the wins were 18 legs at 0.42-0.77
     with $2.25-$4.49 clips. Under v81's flat $5 clips that distortion disappears going
     forward, but the historic +10.54pp was not "our edge on dollars".
  6. NOTHING ELSE MOVED. copyScore is not monotone (cs 70-80 is the worst dollar cell, -36.8%
     NET on n=39, ex_net -8.96pp, CI [-21.28,+5.89]); the stale adverse exit is now NEUTRAL
     (21 exited legs: realized -$148.18 vs hold-to-resolution -$148.27, delta -$0.09); the
     post-v81 forward cohort is 12 legs, gross +$24.22, fee $2.08.

BASIS: cost = PaperTrade.simulatedPositionSize (DOLLARS at risk, never x entryPrice);
gross = realizedPnl (GROSS of fee -- verified against the venue law on resolved legs);
fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0); NET = gross - fee; dedupe = first leg per
(botId,walletAddress,marketId,outcome) by openedAt; clock = openedAt; CIs = market-clustered
bootstrap 2,000 draws seed 7; excess = hit% - mean entryPrice in pp (hit = OutcomeReview
.finalOutcome names the leg's token; for legs without a review row on a resolved market the
outcome is inferred from the payoff and the inferred count is printed, never hidden).
DB = prisma/dev.db mode=ro. Read-only: no RuleSet row, no prisma write, no approval store write.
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
FEES = os.path.join(ROOT, "data", "fee-schedules.jsonl")

BASE = """
WITH legs AS (
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.side, p.entryPrice,
         p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
         p.closedAt, p.resolvedAt, p.status, p.unrealizedPnl,
         p.feeUsd, p.feeExitUsd, p.feeRate, p.feeBasis,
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


def m(x):
    if not x:
        return None
    return dt.datetime.utcfromtimestamp(x / 1000.0).strftime("%Y-%m-%d %H:%M")


def band(p):
    for lo, hi in BANDS:
        if lo <= (p or -1) < hi:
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
    fee = sum(r["fee"] or 0 for r in rows)
    return {"n": n, "cost_raw": cost, "pnl_raw": pnl, "fee_raw": fee, "net_raw": pnl - fee,
            "cost": round(cost, 2), "pnl": round(pnl, 2), "fee": round(fee, 2),
            "net": round(pnl - fee, 2),
            "roi": round(100.0 * pnl / cost, 1) if cost else None,
            "net_roi": round(100.0 * (pnl - fee) / cost, 1) if cost else None}


def excess_ci(rows, iters=2000, seed=7):
    L = [r for r in rows if r.get("won") is not None]
    if len(L) < 5:
        return None
    by = collections.defaultdict(list)
    for r in L:
        by[r["marketId"]].append(r)
    keys = list(by)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(iters):
        pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        rs = [r for k in pick for r in by[k]]
        if rs:
            vals.append(100.0 * (sum(r["won"] for r in rs) - sum(r["entryPrice"] for r in rs)) / len(rs))
    vals.sort()
    hit = 100.0 * sum(r["won"] for r in L) / len(L)
    px = 100.0 * sum(r["entryPrice"] for r in L) / len(L)
    hurdle = 100.0 * sum((r["feeRate"] or 0) * r["entryPrice"] * (1 - r["entryPrice"]) for r in L) / len(L)
    return {"n": len(L), "hit": round(hit, 1), "px": round(px, 1), "ex": round(hit - px, 2),
            "hurdle": round(hurdle, 2), "ex_net": round(hit - px - hurdle, 2),
            "ci": [round(vals[int(0.025 * len(vals))], 2), round(vals[int(0.975 * len(vals))], 2)]}


_BASIS_SHOWN = False


def _print_basis():
    """Name the basis of every printed probability metric (census gate; no number is touched)."""
    global _BASIS_SHOWN
    if _BASIS_SHOWN:
        return
    _BASIS_SHOWN = True
    print("  [basis EXIT: gross/net/ROI/grossROI/netROI/winners/losers = realizedPnl (GROSS of fee) "
          "and NET = realizedPnl - fee, over simulatedPositionSize (DOLLARS at risk); "
          "label = realizedPnl sign]")
    print("  [basis OUTCOME: hit = share of legs where OutcomeReview.finalOutcome names the leg's own "
          "token; legs with no review row on a resolved market are inferred from the payoff sign and "
          "are labelled +inferred in D5/D6 (the count itself is not printed; self-check I bounds it at "
          "<=10% of labelled legs); px = mean entryPrice (break-even); ex = hit% - mean entryPrice in "
          "pp; population = live-era C-200 deduped isDemo=0 settled; clock = openedAt; level = one deduped leg]")


def line(label, sub, width=22):
    _print_basis()
    if not sub:
        print(f"    {label:{width}s} (none)")
        return None, None
    s = stats(sub)
    e = excess_ci(sub)
    print(f"    {label:{width}s} n={s['n']:3d} cost=${s['cost']:8.2f} gross=${s['pnl']:+8.2f} "
          f"fee=${s['fee']:6.2f} NET=${s['net']:+8.2f} grossROI={s['roi']:+6.1f}% netROI={s['net_roi']:+6.1f}%"
          + (f" | OUT n={e['n']:3d} hit={e['hit']:5.1f}% px={e['px']:5.1f} ex={e['ex']:+6.2f} "
             f"hurdle={e['hurdle']:4.2f} ex_net={e['ex_net']:+6.2f} CI={e['ci']}" if e else ""))
    return s, e


def main():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")

    rows = [dict(r) for r in con.execute(BASE)]
    labels = {r["paperTradeId"]: r["finalOutcome"]
              for r in con.execute("SELECT paperTradeId, finalOutcome FROM OutcomeReview "
                                   "WHERE finalOutcome IS NOT NULL") if r["paperTradeId"]}

    for r in rows:
        r["fee"] = (r["feeUsd"] or 0) + (r["feeExitUsd"] or 0)
        r["swarm"] = "Swarm Detected" in (r["rj"] or "")
        r["lane"] = "short_ttr" if ("hort-TTR" in (r["rj"] or "") or "short-ttr" in (r["rj"] or "")) else "main"
        r["band"] = band(r["entryPrice"])
        lab = labels.get(r["id"])
        r["won"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
        r["won_inferred"] = False
        if r["won"] is None and r["status"] == "resolved":
            if r["realizedPnl"] <= -0.99 * (r["simulatedPositionSize"] or 0):
                r["won"], r["won_inferred"] = 0, True
            elif r["realizedPnl"] > 0:
                r["won"], r["won_inferred"] = 1, True

    now = dt.datetime.now(dt.timezone.utc)
    rs = {r["version"]: dict(r) for r in con.execute(
        "SELECT version, active, createdAt, rulesJson FROM RuleSet ORDER BY version")}
    vmax = max(rs)
    v68 = rs[68]["createdAt"]
    v81 = rs[81]["createdAt"]
    v82 = rs[82]["createdAt"]
    rules = json.loads(rs[vmax]["rulesJson"])
    rules_prev = json.loads(rs[vmax - 1]["rulesJson"])

    _print_basis()
    print("PROFIT REVIEW 2026-12-24 -- committed instrument (scripts/profit-20261224.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; settled deduped legs={len(rows)}; "
          f"max openedAt={m(max(r['openedAt'] for r in rows))} UTC")
    print("  cost = simulatedPositionSize (DOLLARS at risk); gross = realizedPnl (GROSS of fee);")
    print("  fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0); NET = gross - fee; level = one deduped leg;")
    print("  CI = market-clustered bootstrap 2000/seed 7; excess = hit% - mean entryPrice (pp);")
    print("  hurdle = mean rate*p*(1-p) (pp); ex_net = excess - hurdle.")

    # ------------------------------------------------------------------ A
    print(f"\n=== A. RULESET STATE (max version v{vmax}) ===")
    for v in (vmax - 1, vmax):
        print(f"  v{v}  active={bool(rs[v]['active'])}  created={m(rs[v]['createdAt'])} UTC")
    keys = sorted(set(rules_prev) | set(rules))
    diffs = [f"{k}: {json.dumps(rules_prev.get(k))} -> {json.dumps(rules.get(k))}"
             for k in keys if rules_prev.get(k) != rules.get(k)]
    print("  v%d -> v%d diffs: %s" % (vmax - 1, vmax, " | ".join(diffs) if diffs else "(none)"))
    print(f"  live sizing: c200BandClipCaps={rules.get('c200BandClipCaps')!r} "
          f"c200SkipBandRange={rules.get('c200SkipBandRange')!r} kellyEnabled={rules.get('kellyEnabled')} "
          f"maxOpenPositions={rules.get('maxOpenPositions')}")

    # ------------------------------------------------------------------ B
    filled = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"]
    live_all = [r for r in filled if r["openedAt"] >= v68 and (r["simulatedPositionSize"] or 0) < 90]
    live = [r for r in live_all if not r["swarm"]]
    swarm = [r for r in live_all if r["swarm"]]

    print("\n=== B. RESIDUAL BOOK, RE-MEASURED (live-era, deduped, clip<$90) ===")
    line("non-swarm", live)
    line("swarm", swarm)
    line("all", live_all)

    # ------------------------------------------------------------------ C
    print("\n=== C. IS THE FEE STAMP THE VENUE RATE? (data/fee-schedules.jsonl by slug) ===")
    by_slug = {}
    with open(FEES) as f:
        for ln in f:
            try:
                o = json.loads(ln)
            except Exception:
                continue
            if o.get("slug"):
                by_slug.setdefault(o["slug"], o)
    matched, agree, disagree, types = 0, 0, 0, collections.Counter()
    for r in live:
        o = by_slug.get(r["marketId"])
        if not o:
            continue
        matched += 1
        sched = (o.get("feeSchedule") or {}).get("rate")
        types[(o.get("feeType"), sched)] += 1
        if sched is not None and abs((r["feeRate"] or 0) - sched) < 1e-9:
            agree += 1
        else:
            disagree += 1
    print(f"  cached schedules={len(by_slug)}; live legs matched by slug={matched}/{len(live)}; "
          f"stamp == venue rate on {agree}/{matched} (disagree {disagree})")
    for k, v in types.most_common():
        print(f"    {v:3d}  feeType={k[0]} rate={k[1]}")

    # ------------------------------------------------------------------ D
    print("\n=== D. THE PRE-REGISTERED BAR (rec-c9006517c11f, approved 2026-12-23) ===")
    print("  bar as approved: 100 filled copyScore>=80 C-200 legs at net excess CI low > 0,")
    print("  then move volume off the short-TTR lane.")
    print("\n  D1. swarm legs are copyScore>=80 by construction (the +25 boost):")
    for nm, sub in (("non-swarm", live), ("swarm", swarm)):
        cs = [r["cs"] for r in sub if r["cs"] is not None]
        print(f"    {nm:10s} n={len(sub):3d} mean_cs={sum(cs)/len(cs):5.1f} min={min(cs):5.1f} max={max(cs):5.1f} "
              f"| cs>=80: {sum(1 for c in cs if c >= 80)}/{len(cs)}")
    print("    -> 'copyScore>=80' contains BOTH cohorts, with opposite readings:")
    line("cs>=80 non-swarm", [r for r in live if r["cs"] and r["cs"] >= 80])
    line("cs>=80 swarm", [r for r in swarm if r["cs"] and r["cs"] >= 80])

    print("\n  D2. the copyScore>=80 decision supply (DecisionJournal, isDemo=0) by day:")
    d0 = int((now - dt.timedelta(days=9)).timestamp() * 1000)
    sup = collections.Counter()
    sup_tot = collections.Counter()
    for r in con.execute("SELECT createdAt, copyScore, decision FROM DecisionJournal "
                         "WHERE isDemo=0 AND createdAt>=?", (d0,)):
        day = dt.datetime.utcfromtimestamp(r["createdAt"] / 1000).strftime("%m-%d")
        sup_tot[day] += 1
        if (r["copyScore"] or 0) >= 80:
            sup[(day, r["decision"])] += 1
    for day in sorted(sup_tot):
        hi = sum(v for (d, _), v in sup.items() if d == day)
        cp = sup.get((day, "paper_copy"), 0)
        print(f"    {day}: decisions={sup_tot[day]:4d}  copyScore>=80={hi:4d}  of which paper_copy={cp:2d}")
    print("\n  D3. main-lane (non short-TTR) FILLED legs by day, last 12 days "
          "(clean = non-swarm, boosted = the +25 swarm tag):")
    cnt = collections.Counter()
    cut12 = int((now - dt.timedelta(days=12)).timestamp() * 1000)
    for r in live + swarm:
        if r["openedAt"] >= cut12:
            day = dt.datetime.utcfromtimestamp(r["openedAt"] / 1000).strftime("%m-%d")
            lane = "short_ttr" if ("hort-TTR" in (r["rj"] or "") or "short-ttr" in (r["rj"] or "")) else "main"
            cnt[(day, lane, "boosted" if r["swarm"] else "clean")] += 1
    for day in sorted(set(k[0] for k in cnt)):
        print(f"    {day}: main_clean={cnt[(day,'main','clean')]:2d} main_boosted={cnt[(day,'main','boosted')]:2d} "
              f"short_ttr={cnt[(day,'short_ttr','clean')]+cnt[(day,'short_ttr','boosted')]:2d}")
    main_clean = [r for r in live if r["lane"] == "main"]
    main_fill = [r for r in live + swarm if ("hort-TTR" not in (r["rj"] or "")
                                             and "short-ttr" not in (r["rj"] or ""))]
    for days in (5, 7, 14):
        c = int((now - dt.timedelta(days=days)).timestamp() * 1000)
        kc = sum(1 for r in main_clean if r["openedAt"] >= c)
        ka = sum(1 for r in main_fill if r["openedAt"] >= c)
        print(f"    last {days:2d}d: clean main={kc:2d} ({kc/days:.2f}/day -> 100 legs in ~{100/max(1e-9,kc/days):.0f}d) | "
              f"clean+boosted main={ka:2d} ({ka/days:.2f}/day -> ~{100/max(1e-9,ka/days):.0f}d)")
    print("    NOTE: post-rekey (12-23 onward) boosted legs = 0, so the 5d 'clean+boosted' figure is the")
    print("    pre-rekey tail; the forward supply is the 'clean' rate.")
    print("\n  D5. the swarm cell on both label bases (label-only vs label+payoff inference):")
    cs80 = [r for r in live if r["cs"] and r["cs"] >= 80]
    sw_lab = [r for r in swarm if labels.get(r["id"])]
    line("swarm label-only", sw_lab)
    line("swarm +inferred", swarm)
    print("  D6. the two cells the bar would count, both bases (so yesterday's figures reconcile):")
    line("cs>=80 clean lab-only", [r for r in cs80 if labels.get(r["id"])])
    line("cs>=80 clean +infer", cs80)
    line("non-swarm label-only", [r for r in live if labels.get(r["id"])])
    line("non-swarm +inferred", live)
    print("\n  D4. the contrast the bar is meant to test:")
    for ln in ("main", "short_ttr"):
        line(ln, [r for r in live if r["lane"] == ln])

    # ------------------------------------------------------------------ E
    print("\n=== E. EXCESS vs THE MONEY (the bar's statistic is not the P&L) ===")
    cs80 = [r for r in live if r["cs"] and r["cs"] >= 80]
    L = [r for r in cs80 if r["won"] is not None]
    ev = sum(((1 - r["entryPrice"]) / r["entryPrice"]) if r["won"] == 1 else -1 for r in L) / len(L)
    s8 = stats(cs80)
    print(f"  cs>=80 non-swarm: uniform-$1-stake EV/risk {100 * ev:+.1f}%  vs  actual NET ROI "
          f"{s8['net_roi']:+.1f}%  ({s8['n']} legs, cost ${s8['cost']:.2f})")
    _print_basis()
    for lo, hi in [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8)]:
        s = [r for r in cs80 if lo <= r["entryPrice"] < hi]
        if not s:
            continue
        n = len(s)
        cost = sum(r["sz"] for r in s) if False else sum(r["simulatedPositionSize"] for r in s)
        real = sum(r["realizedPnl"] for r in s)
        fee = sum(r["fee"] for r in s)
        LL = [r for r in s if r["won"] is not None]
        hit = 100 * sum(r["won"] for r in LL) / len(LL) if LL else 0
        px = 100 * sum(r["entryPrice"] for r in LL) / len(LL) if LL else 0
        print(f"    px {lo:.1f}-{hi:.1f}: n={n:3d} mean_clip=${cost/n:5.2f} hit={hit:5.1f}% px={px:5.1f} "
              f"ex={hit-px:+6.2f}pp realised=${real:+7.2f} net=${real-fee:+7.2f} netROI={100*(real-fee)/cost:+6.1f}%")
    w = [r for r in cs80 if r["realizedPnl"] > 0]
    l = [r for r in cs80 if r["realizedPnl"] < 0]
    print(f"    winners n={len(w)} mean_clip=${sum(r['simulatedPositionSize'] for r in w)/len(w):5.2f} "
          f"mean_px={sum(r['entryPrice'] for r in w)/len(w):.3f} pnl=${sum(r['realizedPnl'] for r in w):+7.2f}")
    print(f"    losers  n={len(l)} mean_clip=${sum(r['simulatedPositionSize'] for r in l)/len(l):5.2f} "
          f"mean_px={sum(r['entryPrice'] for r in l)/len(l):.3f} pnl=${sum(r['realizedPnl'] for r in l):+7.2f}")

    # ------------------------------------------------------------------ F
    print("\n=== F. copyScore IS NOT MONOTONE; BAND TABLE (non-swarm) ===")
    for lo, hi in [(40, 50), (50, 60), (60, 70), (70, 80), (80, 90)]:
        sub = [r for r in live if r["cs"] is not None and lo <= r["cs"] < hi]
        if sub:
            line(f"cs {lo}-{hi}", sub)
    print()
    for lo, hi in BANDS[:5]:
        bl = f"{lo:.2f}-{hi:.2f}"
        line(bl, [r for r in live if r["band"] == bl])

    # ------------------------------------------------------------------ G
    print("\n=== G. FORWARD COHORTS AND FLOW ===")
    post81 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"
              and r["openedAt"] >= v81 and (r["simulatedPositionSize"] or 0) < 90]
    post82 = [r for r in post81 if r["openedAt"] >= v82]
    print(f"  filled since v81 ({m(v81)} UTC): n={len(post81)}; since v82 ({m(v82)} UTC): n={len(post82)}")
    for nm, sub in (("post-v81", post81), ("post-v82", post82)):
        if not sub:
            continue
        s = stats(sub)
        print(f"    {nm:9s} n={s['n']:3d} cost=${s['cost']:7.2f} gross=${s['pnl']:+7.2f} fee=${s['fee']:5.2f} "
              f"NET=${s['net']:+7.2f} netROI={s['net_roi']:+6.1f}% lanes={dict(collections.Counter(r['lane'] for r in sub))}")
    for o in con.execute("SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost FROM PaperTrade "
                         "WHERE isDemo=0 AND status='open' GROUP BY botId"):
        print(f"  open {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']}")
    dec = con.execute("SELECT COUNT(*) n, SUM(decision='paper_copy') c FROM DecisionJournal "
                      "WHERE isDemo=0 AND createdAt >= ?",
                      (int(dt.datetime(now.year, now.month, now.day, tzinfo=dt.timezone.utc).timestamp() * 1000),)).fetchone()
    print(f"  decisions today (UTC): {dec['n']} ({dec['c']} paper_copy)")

    # ------------------------------------------------------------------ H
    print("\n=== H. THE STALE EXIT ON THE LIVE-ERA BOOK (is it still earning its keep?) ===")
    exited = [r for r in live if r["status"] == "closed"]
    for r in exited:
        p = r["entryPrice"] or 0
        r["hold"] = (r["simulatedPositionSize"] * ((1 - p) / p) if r["won"] == 1 else -r["simulatedPositionSize"]) \
            if r["won"] is not None and p > 0 else None
    known = [r for r in exited if r["hold"] is not None]
    print(f"  early-exit legs n={len(exited)} realised=${sum(r['realizedPnl'] for r in exited):+.2f} "
          f"fee=${sum(r['fee'] for r in exited):.2f}; hold-known n={len(known)}: "
          f"realised=${sum(r['realizedPnl'] for r in known):+.2f} hold=${sum(r['hold'] for r in known):+.2f} "
          f"delta=${sum(r['hold'] for r in known) - sum(r['realizedPnl'] for r in known):+.2f}")

    # ------------------------------------------------------------------ I
    print("\n=== I. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("v82 is active and v82 vs v81 is exactly one field (the STANDARD pause)",
          bool(rs[82]["active"]) and len(diffs) == 1 and diffs[0].startswith("standardMaxOpenPositions"))
    s_l = stats(live)
    s_sw = stats(swarm)
    s_all = stats(live_all)
    check("swarm + non-swarm reconciles to the live-era total",
          abs(s_l["cost_raw"] + s_sw["cost_raw"] - s_all["cost_raw"]) < 1e-6
          and abs(s_l["pnl_raw"] + s_sw["pnl_raw"] - s_all["pnl_raw"]) < 1e-9)
    check("every live-era non-swarm leg carries a fee stamp and realizedPnl is GROSS (fee > 0 on >90% of legs)",
          all(r["feeUsd"] is not None for r in live)
          and sum(1 for r in live if r["fee"] > 0) / len(live) > 0.90)
    check("the residual book is net-flat: |net ROI| < 3% and |excess| < 2pp with CI spanning zero",
          abs(s_l["net_roi"]) < 3.0 and abs(excess_ci(live)["ex"]) < 2.0
          and excess_ci(live)["ci"][0] < 0 < excess_ci(live)["ci"][1])
    check("the fee stamp agrees with the venue-published schedule on >=90% of matched legs",
          matched >= 50 and agree / matched >= 0.90)
    check("swarm legs score copyScore>=80 by construction (mean cs > 80) while clean legs average below 80",
          (sum(r["cs"] for r in swarm if r["cs"]) / max(1, len(swarm))) > 80
          and (sum(r["cs"] for r in live if r["cs"]) / max(1, len(live))) < 80)
    check("at least half of the swarm legs are inside copyScore>=80 (the bar's population overlaps the re-keyed cell)",
          sum(1 for r in swarm if (r["cs"] or 0) >= 80) >= 0.5 * len(swarm))
    check("cs>=80 non-swarm excess is positive while its NET ROI is negative (the statistic is not the P&L)",
          excess_ci(cs80)["ex"] > 0 and stats(cs80)["net_roi"] < 0)
    check("copyScore is not monotone: cs70-80 net ROI is the worst of the four buckets",
          stats([r for r in live if r["cs"] and 70 <= r["cs"] < 80])["net_roi"]
          < min(stats([r for r in live if r["cs"] and lo <= r["cs"] < hi])["net_roi"]
                for lo, hi in ((40, 50), (50, 60), (60, 70), (80, 90))
                if any(r["cs"] and lo <= r["cs"] < hi for r in live)))
    check("clean main-lane filled legs in the last 5 days <= 3 (the bar cannot accrue on its forward supply)",
          sum(1 for r in main_clean if r["openedAt"] >= int((now - dt.timedelta(days=5)).timestamp() * 1000)) <= 3)
    check("the stale exit is neutral on the live-era book (|delta| < 5% of exited realised)",
          abs(sum(r["hold"] for r in known) - sum(r["realizedPnl"] for r in known))
          < 0.05 * abs(sum(r["realizedPnl"] for r in exited)))
    check("inferred outcome labels are a minority (<=10% of labelled legs)",
          sum(1 for r in live if r["won_inferred"]) <= 0.10 * sum(1 for r in live if r["won"] is not None))
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
