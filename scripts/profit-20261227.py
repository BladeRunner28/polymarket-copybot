#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-27 -- TWO THINGS THE BOOK SAYS OUT LOUD TODAY, BOTH LANE A PROPOSALS:

THE PRE-REGISTERED SUB-0.20 RULE WILL REVERT THE CAP ON A NULL RESULT (sec E), AND THE LIVE FLOW
IS STACKING 2-4 LEGS ON ONE MATCH SO THE UNIT OF RISK IS 4x THE CLIP (sec D).

  1. THE DECISION RULE THE OPERATOR APPROVED (apr-rec-471f07be55d0, 2026-12-22 10:15Z; restated
     2026-12-25 in apr-rec-51b9d2983c5c) READS: "keep the cap/block ONLY IF the 14-day followed
     cohort's excess is negative with a market-clustered CI excluding zero, ELSE REVERT." At 30
     filled legs -- the bar -- a fair market cannot prove a negative: simulated on the actual
     post-v81 price mix, the rule KEEPS the cap 8.1% of the time and REVERTS it 91.9% of the time
     on a zero-EXCESS band (leg-level bootstrap, the narrowest CI, so market-clustered is worse).
     Concretely it keeps only at <= 4/30 wins (13.3% hit) and reverts at 5/30 (16.7% hit, ex_net
     -0.8pp -- still a loss). A revert restores c200LongshotBandFactor 3.5, a $17.37 clip on a
     sub-0.20 leg: +$50/day of stake at today's 4.0 filled legs/day. The bar lands in ~6 days.

  2. THE FEE IS NOT BAND-NEUTRAL. Verbatim law (src/lib/fee.ts, feeUsdAtEntry): fee = sizeUsd *
     rate * (1 - price), so the fee as a FRACTION OF DOLLARS AT RISK is rate*(1-p) -- it is
     MAXIMAL at cheap prices (5% at p=0), not at p=0.50 where the per-share fee peaks. Every
     sub-0.20 leg at p~0.17 therefore needs hit >= 0.17 + 0.0415 = 21.2% to break even, a 25%
     relative edge over the price, while a 0.62 favourite needs 0.62 + 0.019 = 63.9%. The live
     flow moved entirely into the band with the highest proportional fee in the same week the
     clip was cut. Sec C prints required-vs-realised hit per band.

  3. THE UNIT OF RISK IS THE MATCH, NOT THE LEG (sec D). No family-level cap exists: the only
     per-market cap is maxMarketLegsPerMarketId=2 and maxMarketSlugPositions counts the research
     CATEGORY (src/lib/exposure-cap.ts). The post-v83 flow is 19 dota2 legs across 10 match
     families -- 4 legs on TEAM TIDEBOUND in 3 markets of one match, 3 on POTN9KI, 2 on LEGENDS,
     2 on 4PIRATES, 2 on SPIRIT ACADEMY, 2 on TEAM RESILIENCE. The bot books $4.96 a leg and
     believes it is risking $4.96; it is risking $19.85 on one team's match. And every sibling leg
     pays its own fee, so extra legs on the same view are pure fee at zero edge.

VERDICT: two Lane A proposals, no application. Both are about the SAME thing -- the clip is
controlled and the exposure it is supposed to bound is not.

BASIS: cost = PaperTrade.simulatedPositionSize (DOLLARS at risk); gross = realizedPnl (GROSS of
fee); fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0); NET = gross - fee; dedupe = first leg per
(botId,walletAddress,marketId,outcome) by openedAt; clock = openedAt; level = one deduped leg;
CIs = bootstrap 2,000 draws seed 7 (market-clustered unless a section says otherwise);
excess = hit% - mean entryPrice (pp); hurdle = mean rate*p*(1-p) (pp); ex_net = excess - hurdle;
hit = OutcomeReview.finalOutcome naming the leg's own token, resolved legs with no review row
inferred from the payoff sign (count printed). family = eventFamily() in src/lib/event-family.ts
(ISO-date prefix, else first 3 dash tokens), re-implemented here verbatim.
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

BASE = """
WITH legs AS (
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.side, p.entryPrice,
         p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
         p.closedAt, p.resolvedAt, p.status, p.unrealizedPnl,
         p.feeUsd, p.feeExitUsd, p.feeRate, p.feeBasis, p.intentPrice,
         j.reasonsJson AS rj, j.ruleSetVersion AS rv, j.copyScore AS cs, j.createdAt AS jc,
         j.simulatedPositionSize AS jsz, j.priceAtDecision AS pdec
  FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
  WHERE p.isDemo=0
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


def event_family(market_id):
    """Verbatim port of src/lib/event-family.ts eventFamily()."""
    mid = market_id or ""
    dated = re.match(r"^(.*?-\d{4}-\d{2}-\d{2})(?:-|$)", mid)
    if dated:
        return dated.group(1)
    toks = mid.split("-")
    return "-".join(toks[:3]) if len(toks) >= 3 else mid


def stats(rows):
    n = len(rows)
    if not n:
        return None
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows if r["realizedPnl"] is not None)
    fee = sum(r["fee"] or 0 for r in rows if r["realizedPnl"] is not None)
    return {"n": n, "cost_raw": cost, "pnl_raw": pnl, "fee_raw": fee, "net_raw": pnl - fee,
            "cost": round(cost, 2), "pnl": round(pnl, 2), "fee": round(fee, 2),
            "net": round(pnl - fee, 2),
            "net_roi": round(100.0 * (pnl - fee) / cost, 1) if cost else None}


def excess_ci(rows, iters=2000, seed=7, cluster="marketId"):
    L = [r for r in rows if r.get("won") is not None]
    if len(L) < 5:
        return None
    by = collections.defaultdict(list)
    for r in L:
        by[r[cluster]].append(r)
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
    global _BASIS_SHOWN
    if _BASIS_SHOWN:
        return
    _BASIS_SHOWN = True
    print("  [basis EXIT: gross/NET/netROI = realizedPnl (GROSS of fee) and NET = realizedPnl - fee, "
          "over simulatedPositionSize (DOLLARS at risk); label = realizedPnl sign]")
    print("  [basis OUTCOME: hit = share of legs where OutcomeReview.finalOutcome names the leg's own "
          "token, resolved legs with no review row inferred from the payoff sign (count printed); "
          "px = mean entryPrice (break-even); ex = hit% - mean entryPrice in pp; "
          "population = C-200 deduped isDemo=0 settled filled; clock = openedAt; level = one leg]")


def line(label, sub, width=26):
    _print_basis()
    if not sub:
        print(f"    {label:{width}s} (none)")
        return None, None
    s = stats(sub)
    e = excess_ci(sub)
    be = ""
    if e and e["px"]:
        be = f" breakeven_slip={e['ex_net']:+.2f}pp ({100.0 * e['ex_net'] / e['px']:+.0f}% of px)"
    print(f"    {label:{width}s} n={s['n']:3d} cost=${s['cost']:8.2f} gross=${s['pnl']:+8.2f} "
          f"fee=${s['fee']:6.2f} NET=${s['net']:+8.2f} netROI={s['net_roi']:+6.1f}%"
          + (f" | OUT n={e['n']:3d} hit={e['hit']:5.1f}% px={e['px']:5.1f} ex={e['ex']:+6.2f} "
             f"h={e['hurdle']:4.2f} ex_net={e['ex_net']:+6.2f} CI={e['ci']}{be}" if e else ""))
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
        r["cat"] = re.split(r"[-_]", r["marketId"] or "?")[0].lower()
        r["family"] = event_family(r["marketId"])
        r["settled"] = r["realizedPnl"] is not None
        lab = labels.get(r["id"])
        r["won"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
        r["won_inferred"] = False
        if r["won"] is None and r["status"] == "resolved":
            p = r["simulatedPositionSize"] or 0
            if r["realizedPnl"] is not None and r["realizedPnl"] <= -0.99 * p:
                r["won"], r["won_inferred"] = 0, True
            elif (r["realizedPnl"] or 0) > 0:
                r["won"], r["won_inferred"] = 1, True

    now = dt.datetime.now(dt.timezone.utc)
    rs = {r["version"]: dict(r) for r in con.execute(
        "SELECT version, active, createdAt, rulesJson FROM RuleSet ORDER BY version")}
    vmax = max(rs)
    v68, v78, v80, v81, v82, v83 = (rs[v]["createdAt"] for v in (68, 78, 80, 81, 82, 83))
    rules = json.loads(rs[vmax]["rulesJson"])
    rules_prev = json.loads(rs[vmax - 1]["rulesJson"])

    _print_basis()
    print("PROFIT REVIEW 2026-12-27 -- committed instrument (scripts/profit-20261227.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; deduped rows={len(rows)}; "
          f"max openedAt={m(max(r['openedAt'] for r in rows))} UTC")
    print("  cost = simulatedPositionSize (DOLLARS at risk); gross = realizedPnl (GROSS of fee);")
    print("  fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0); NET = gross - fee; level = one leg;")
    print("  CI = market-clustered bootstrap 2000/seed 7 elsewhere; excess = hit% - mean entryPrice;")
    print("  hurdle = mean rate*p*(1-p); ex_net = excess - hurdle.")

    # ------------------------------------------------------------------ A
    print(f"\n=== A. RULESET STATE (max version v{vmax}) ===")
    for v in (vmax - 1, vmax):
        print(f"  v{v}  active={bool(rs[v]['active'])}  created={m(rs[v]['createdAt'])} UTC")
    keys = sorted(set(rules_prev) | set(rules))
    diffs = [f"{k}: {json.dumps(rules_prev.get(k))} -> {json.dumps(rules.get(k))}"
             for k in keys if rules_prev.get(k) != rules.get(k)]
    print("  v%d -> v%d diffs: %s" % (vmax - 1, vmax, " | ".join(diffs) if diffs else "(none)"))
    print(f"  exposure rails in force: maxMarketLegsPerMarketId={rules.get('maxMarketLegsPerMarketId')} "
          f"maxMarketSlugPositions={rules.get('maxMarketSlugPositions')} "
          f"maxCategoryPositions={rules.get('maxCategoryPositions')} "
          f"maxMarketNotionalPctOfCap={rules.get('maxMarketNotionalPctOfCap')}")
    print("  -> there is no field whose unit is the EVENT/FAMILY; the per-market cap is 2 legs and")
    print("     maxMarketSlugPositions counts the research CATEGORY (src/lib/exposure-cap.ts:40).")

    # ------------------------------------------------------------------ B
    filled = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"]
    live_all = [r for r in filled if r["openedAt"] >= v68 and (r["simulatedPositionSize"] or 0) < 90]
    live = [r for r in live_all if not r["swarm"]]
    swarm = [r for r in live_all if r["swarm"]]
    settled_live = [r for r in live if r["settled"]]

    print("\n=== B. THE BOOK (live-era, deduped, clip<$90, filled, settled) ===")
    line("non-swarm", settled_live)
    line("  since v83", [r for r in settled_live if r["openedAt"] >= v83])
    line("  since v81", [r for r in settled_live if r["openedAt"] >= v81])
    line("  v78+ clip<=$5.10", [r for r in settled_live if r["openedAt"] >= v78
                                and r["simulatedPositionSize"] <= 5.10])
    line("  swarm", [r for r in swarm if r["settled"]])
    cut24 = max(r["openedAt"] for r in settled_live) - 86400000
    line("  settled, opened last 24h", [r for r in settled_live if r["openedAt"] >= cut24])
    d24 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= cut24]
    print(f"  flow last 24h (C-200, all statuses): {len(d24)} legs, "
          f"filled={sum(1 for r in d24 if r['fillStatus'] == 'filled')}, "
          f"unfilled={sum(1 for r in d24 if r['fillStatus'] == 'unfilled')}, "
          f"no_status={sum(1 for r in d24 if not r['fillStatus'])}")

    # ------------------------------------------------------------------ C
    _print_basis()
    print("\n=== C. THE FEE-HURDLE LAW: fee/size = rate*(1-p) -- MAXIMAL AT CHEAP PRICES ===")
    print("  price   rate  fee%of_cost  required_hit  realised_hit  gap(pp)   n")
    for lo, hi in BANDS[:5]:
        sub = [r for r in settled_live if lo <= (r["entryPrice"] or -1) < hi and r.get("won") is not None]
        if not sub:
            continue
        rate = sum((r["feeRate"] or 0) for r in sub) / len(sub)
        px = sum(r["entryPrice"] for r in sub) / len(sub)
        fee_frac = sum(r["fee"] for r in sub) / max(1e-9, sum(r["simulatedPositionSize"] for r in sub))
        req = 100.0 * (px + rate * (1 - px))
        hit = 100.0 * sum(r["won"] for r in sub) / len(sub)
        print(f"  {lo:.2f}-{hi:.2f} {rate:5.2f}  {100.0 * fee_frac:6.2f}%      {req:6.1f}%       "
              f"{hit:6.1f}%   {hit - req:+7.2f}   {len(sub)}")
    flow = [r for r in settled_live if r["openedAt"] >= v83]
    if flow:
        px = sum(r["entryPrice"] for r in flow) / len(flow)
        rate = sum((r["feeRate"] or 0) for r in flow) / len(flow)
        hit = 100.0 * sum(r["won"] for r in flow if r.get("won") is not None) / max(
            1, sum(1 for r in flow if r.get("won") is not None))
        print(f"  post-v83 settled: mean px {px:.3f}, rate {rate:.2f} -> break-even hit "
              f"{100.0 * (px + rate * (1 - px)):.1f}%, realised {hit:.1f}% "
              f"({sum(1 for r in flow if r.get('won') is not None)} labelled legs)")
    # the flow's own price mix, what the book pays per $100 of stake
    allf = [r for r in filled if r["openedAt"] >= v83]
    if allf:
        ffrac = sum(r["fee"] for r in allf if r["settled"]) / max(
            1e-9, sum(r["simulatedPositionSize"] for r in allf if r["settled"]))
        print(f"  post-v83 fee as % of cost on settled legs: {100.0 * ffrac:.2f}% -> "
              f"$100 of stake costs ${ffrac * 100:.2f} in fee, before any market view")

    # ------------------------------------------------------------------ D
    print("\n=== D. THE UNIT OF RISK IS THE MATCH, NOT THE LEG ===")
    p83 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v83]
    fam = collections.defaultdict(list)
    for r in p83:
        fam[r["family"]].append(r)
    print(f"  post-v83 C-200 legs: {len(p83)} across {len(fam)} match families "
          f"(legs/family max={max(len(v) for v in fam.values())})")
    for k in sorted(fam, key=lambda k: (-len(fam[k]), k)):
        v = sorted(fam[k], key=lambda x: x["openedAt"])
        net = sum((x["realizedPnl"] or 0) - x["fee"] for x in v if x["settled"])
        cost = sum(x["simulatedPositionSize"] for x in v)
        outs = sorted({x["outcome"] for x in v})
        fl = sum(1 for x in v if x["fillStatus"] == "filled")
        print(f"    {k:34s} legs={len(v)} filled={fl} cost=${cost:6.2f} NET=${net:+7.2f} "
              f"outcomes={','.join(outs)[:30]}")
    # per-family notional of FILLED legs (the exposure the bot actually holds)
    fexp = sorted(((sum(x["simulatedPositionSize"] for x in v if x["fillStatus"] == "filled"),
                    k, sum(1 for x in v if x["fillStatus"] == "filled"))
                   for k, v in fam.items()), reverse=True)
    print("  filled exposure per family (top 5): " + " | ".join(
        f"{k[:26]} ${c:.2f} on {n} legs" for c, k, n in fexp[:5]))

    def split_first_extra(sub):
        by = collections.defaultdict(list)
        for r in sorted(sub, key=lambda x: x["openedAt"]):
            by[r["family"]].append(r)
        first, extra = [], []
        for v in by.values():
            first.append(v[0])
            extra.extend(v[1:])
        return first, extra

    print("\n  LIVE ERA (v68+, settled, non-swarm, deduped) -- first leg of a family vs the stacking:")
    f1, ex = split_first_extra(settled_live)
    line("first leg in family", f1)
    line("extra legs (2nd..nth)", ex)
    line("  extra, same outcome token", [r for r in ex if any(
        o["outcome"] == r["outcome"] and o["family"] == r["family"] and o["openedAt"] < r["openedAt"]
        for o in settled_live)])
    # shadow: keep only the first leg per family
    s_all = stats(settled_live)
    s_sh = stats(f1)
    s_ex = stats(ex)
    print(f"  SHADOW 'one leg per family': {s_sh['n']} legs (was {s_all['n']}) -> "
          f"NET ${s_sh['net']:+.2f} vs ${s_all['net']:+.2f} = DELTA ${s_sh['net'] - s_all['net']:+.2f}; "
          f"fee ${s_sh['fee']:.2f} vs ${s_all['fee']:.2f} (saved ${s_all['fee'] - s_sh['fee']:.2f})")
    print(f"  the {s_ex['n']} dropped legs carried ${s_ex['cost']:.2f} of stake and "
          f"${s_ex['net']:+.2f} NET ({s_ex['net_roi']:+.1f}%)")
    exn = sorted((r["realizedPnl"] - r["fee"] for r in ex), reverse=True)
    if exn:
        print(f"  its concentration: ex-top-1 ${sum(exn) - exn[0]:+.2f}, ex-top-2 ${sum(exn) - exn[0] - exn[1]:+.2f}, "
              f"top-1 ${exn[0]:+.2f} (leg {max(ex, key=lambda r: r['realizedPnl'] - r['fee'])['marketId'][:34]})")
    # post-v83 version of the same shadow (all statuses, settled only for PnL)
    f83, e83 = split_first_extra([r for r in settled_live if r["openedAt"] >= v83])
    line("  post-v83 first leg", f83)
    line("  post-v83 extra legs", e83)
    # event-level clustering for the residual book -- does the CI move?
    e_mkt = excess_ci(settled_live, cluster="marketId")
    e_fam = excess_ci(settled_live, cluster="family")
    print(f"  clustering check on the residual book: market-CI {e_mkt['ci']} vs family-CI {e_fam['ci']} "
          f"(ex_net {e_mkt['ex_net']:+.2f}pp)")

    # ------------------------------------------------------------------ E
    print("\n=== E. THE SUB-0.20 PROBE AND THE DECISION RULE THE OPERATOR ACTUALLY APPROVED ===")
    p81 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v81]
    probe = [r for r in p81 if (r["entryPrice"] or 9) < 0.2]
    pf = [r for r in probe if r["fillStatus"] == "filled"]
    pfs = [r for r in pf if r["settled"] and r.get("won") is not None]
    print(f"  probe clock: since v81 sub-0.20 legs={len(probe)} filled={len(pf)} (bar 30); "
          f"settled&labelled={len(pfs)} hit={sum(r['won'] for r in pfs)}/{len(pfs)}")
    if pfs:
        px = sum(r["entryPrice"] for r in pfs) / len(pfs)
        print(f"    those {len(pfs)} filled legs: mean px {px:.3f}, hits {sum(r['won'] for r in pfs)}, "
              f"NET ${sum(r['realizedPnl'] - r['fee'] for r in pfs):+.2f} on "
              f"${sum(r['simulatedPositionSize'] for r in pfs):.2f} cost")
    hrs83 = max(1e-9, (now.timestamp() * 1000 - v83) / 3600000.0)
    p83f = [r for r in probe if r["openedAt"] >= v83 and r["fillStatus"] == "filled"]
    rate_day = len(p83f) / hrs83 * 24.0
    print(f"  post-v83 sub-0.20 filled rate {rate_day:.1f}/day ({len(p83f)} in {hrs83:.1f}h) -> "
          f"bar 30 reaches in ~{max(0, 30 - len(pf)) / max(1e-9, rate_day):.0f}d")
    prices = sorted(r["entryPrice"] for r in probe if r["fillStatus"] == "filled")
    print(f"  the post-v81 filled price pool (n={len(prices)}): "
          f"{[round(x, 3) for x in prices]}")

    # Simulate the approved decision rule at n=30 on that price pool.
    # Rule (apr-rec-471f07be55d0 verbatim): "keep the cap/block ONLY IF the 14-day followed
    # cohort's excess is negative with a market-clustered CI excluding zero, else revert."
    # Under a ZERO-EDGE band, P(95% CI excludes 0) = 2.5% one-sided -> the rule reverts ~97.5%.
    rate = 0.05
    pool = prices if prices else [0.19]
    rng = random.Random(7)
    # (a) null simulation: wins ~ Bernoulli(p), 30 legs, bootstrap CI
    rev = 0
    T = 2000
    for _ in range(T):
        sim = [pool[rng.randrange(len(pool))] for _ in range(30)]
        won = [1 if rng.random() < p else 0 for p in sim]
        vals = []
        for _ in range(200):
            idx = [rng.randrange(30) for _ in range(30)]
            vals.append(100.0 * (sum(won[i] for i in idx) - sum(sim[i] for i in idx)) / 30.0
                        - 100.0 * rate * sum(sim[i] * (1 - sim[i]) for i in idx) / 30.0)
        vals.sort()
        hi = vals[int(0.975 * len(vals))]
        if hi < 0:
            rev += 1
    print(f"  NULL simulation (zero-edge band, 30 legs, {T} trials, leg-level bootstrap = the NARROWEST")
    print(f"  CI available, so the true market-clustered revert rate is >= this): the approved rule "
          f"KEEPS the cap {100.0 * rev / T:.1f}% of the time and REVERTS {100.0 * (T - rev) / T:.1f}% of the time")
    # (b) what the rule demands: CI-upper<0 by wins out of 30
    print("  what the rule demands of the 30-leg read (leg-level bootstrap, the mean px of the pool):")
    for w in range(0, 9):
        hit = w / 30.0
        ex_net = 100.0 * (hit - sum(pool) / len(pool)) - 100.0 * rate * sum(
            p * (1 - p) for p in pool) / len(pool)
        vals = []
        for _ in range(500):
            idx = [rng.randrange(len(pool)) for _ in range(30)]
            vals.append(100.0 * (hit - sum(pool[i] for i in idx) / 30.0)
                        - 100.0 * rate * sum(pool[i] * (1 - pool[i]) for i in idx) / 30.0)
        vals.sort()
        hi = vals[int(0.975 * len(vals))]
        print(f"    {w:2d}/30 wins (hit {100 * hit:4.1f}%): ex_net {ex_net:+6.1f}pp  CI95_hi {hi:+6.1f}  "
              f"-> rule verdict: {'KEEP' if hi < 0 else 'REVERT'}  "
              f"(break-even hit {100.0 * (sum(pool) / len(pool) + rate * (1 - sum(pool) / len(pool))):.1f}%)")
    # (c) the two-sided bar: from what win count does the OPPOSITE rule (revert only on
    # evidence of profit, CI_low > 0) fire at n=30 on this price pool?
    need_w = None
    for w in range(0, 26):
        hit = w / 30.0
        vals = []
        for _ in range(400):
            idx = [rng.randrange(len(pool)) for _ in range(30)]
            vals.append(100.0 * (hit - sum(pool[i] for i in idx) / 30.0)
                        - 100.0 * rate * sum(pool[i] * (1 - pool[i]) for i in idx) / 30.0)
        vals.sort()
        lo = vals[int(0.025 * len(vals))]
        if lo > 0:
            need_w = w
            break
    print(f"  the mirror rule (revert only on evidence the band PAYS: CI95_low > 0) fires at "
          f"{need_w if need_w is not None else '>25'}/30 wins = {100.0 * (need_w or 0) / 30:.1f}% hit "
          f"against a 21.0% break-even -> NEITHER branch is decisive at n=30; the rule as written "
          f"resolves the null by reverting.")
    # (d) is 0/6 damning? exact binomial tail at the pool's mean price
    pm = sum(pool) / len(pool)
    tail = sum(__import__("math").comb(6, k) * pm ** k * (1 - pm) ** (6 - k) for k in range(0, 1))
    print(f"  reality check on the probe's 0/6: at p={pm:.3f} a fair coin loses all six "
          f"{100.0 * tail:.0f}% of the time -- 6 legs cannot separate the band from its price.")

    # (e) the probe's sample unit: distinct match-families among the filled legs
    for nm, sub in (("since v81", [r for r in probe if r["fillStatus"] == "filled"]),
                    ("since v83", [r for r in probe if r["openedAt"] >= v83 and r["fillStatus"] == "filled"])):
        fams = collections.Counter(r["family"] for r in sub)
        print(f"  probe sample unit {nm}: {len(sub)} filled legs on {len(fams)} distinct families "
              f"(max {max(fams.values()) if fams else 0} legs on one)")
    big = [r for r in settled_live if r["openedAt"] >= v68 and (r["entryPrice"] or 9) < 0.2
           and r["simulatedPositionSize"] > 5.10]
    bn = sorted((r["realizedPnl"] - r["fee"] for r in big), reverse=True)
    print(f"  what REVERT restores: sub-0.20 legs booked >$5.10 in the live era: n={len(big)} "
          f"cost=${sum(r['simulatedPositionSize'] for r in big):.2f} "
          f"NET=${sum(r['realizedPnl'] - r['fee'] for r in big):+.2f} "
          f"({100.0 * sum(r['realizedPnl'] - r['fee'] for r in big) / max(1e-9, sum(r['simulatedPositionSize'] for r in big)):+.1f}%)")
    if bn:
        print(f"    its concentration: ex-top-1 ${sum(bn) - bn[0]:+.2f}, ex-top-2 ${sum(bn) - bn[0] - bn[1]:+.2f}, "
              f"top-1 ${bn[0]:+.2f} on {sum(1 for r in big if r['openedAt'] >= v78)} legs since v78 "
              f"(those since v78 NET ${sum((r['realizedPnl'] - r['fee']) for r in big if r['openedAt'] >= v78):+.2f})")
    print(f"  the clip the cap holds today: ${min(r['simulatedPositionSize'] for r in p83f) if p83f else float('nan'):.3f} "
          f"-> the 3.5x factor would book ${4.9620 * 3.5:.2f} a leg")
    # the arithmetic of a revert at today's rather than yesterday's fill rate
    if rate_day > 0:
        now_stake = rate_day * 4.9620
        rev_stake = rate_day * 4.9620 * 3.5
        fsh = 0.05 * (1 - pm)
        print(f"  revert arithmetic at {rate_day:.1f} filled sub-0.20 legs/day: stake/day "
              f"${now_stake:.2f} -> ${rev_stake:.2f} (+${rev_stake - now_stake:.2f}); fee/day "
              f"${now_stake * fsh:.2f} -> ${rev_stake * fsh:.2f} at the pool's {100 * fsh:.2f}% of cost; "
              f"at the band's lifetime -25.5% ROI the extra stake is -${(rev_stake - now_stake) * 0.255:.2f}/day")

    # ------------------------------------------------------------------ F
    print("\n=== F. THE LIVE FLOW IS ONE WALLET, ONE CATEGORY, ONE PRICE BAND ===")
    for nm, lo, hi in (("v81..v83", v81, v83), ("v83+", v83, now.timestamp() * 1000)):
        sub = [r for r in rows if r["botId"] == "BANKROLL_200" and lo <= r["openedAt"] < hi]
        hrs = (hi - lo) / 3600000.0
        print(f"  C-200 {nm}: {len(sub)} legs in {hrs:.1f}h = {len(sub) / hrs * 24:.1f}/day; "
              f"cats={dict(collections.Counter(r['cat'] for r in sub))} "
              f"wallets={dict(collections.Counter(r['walletAddress'][:10] for r in sub))}")
    byw = collections.defaultdict(list)
    for r in settled_live:
        byw[r["walletAddress"]].append(r)
    for k in sorted(byw, key=lambda k: -sum(x["simulatedPositionSize"] or 0 for x in byw[k]))[:3]:
        line(f"wallet {k[:10]}", byw[k])
    d2 = [r for r in settled_live if r["cat"] == "dota2"]
    line("cat dota2 (live era)", d2)
    line("  dota2 since v81", [r for r in d2 if r["openedAt"] >= v81])

    # ------------------------------------------------------------------ G
    print("\n=== G. REALITY CHECKS ===")
    s = stats(settled_live)
    e = excess_ci(settled_live)
    print(f"  fee ${s['fee']:.2f} = {100.0 * s['fee'] / s['cost']:.2f}% of cost vs gross "
          f"+${s['pnl']:.2f} ({100.0 * s['pnl'] / s['cost']:.2f}%) -> NET ${s['net']:+.2f}")
    d_dec = [r["pdec"] - r["entryPrice"] for r in settled_live if r["pdec"] is not None]
    print(f"  fill concession: mean(decision - entry) = {100.0 * sum(d_dec) / max(1, len(d_dec)):.2f}pp "
          f"on n={len(d_dec)} -> booked excess {e['ex']:+.2f}pp - concession -> "
          f"{e['ex'] - 100.0 * sum(d_dec) / max(1, len(d_dec)):+.2f}pp at the decision price")
    nets = sorted((r["realizedPnl"] - r["fee"] for r in settled_live), reverse=True)
    tot = sum(nets)
    print(f"  concentration: ex-top-1 NET ${tot - nets[0]:+.2f}; top-1 adds ${nets[0]:+.2f}")
    for o in con.execute("SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
                         "ROUND(SUM(COALESCE(unrealizedPnl,0)),2) mtm FROM PaperTrade "
                         "WHERE isDemo=0 AND status='open' GROUP BY botId"):
        print(f"  open {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']} mtm=${o['mtm']}")

    # ------------------------------------------------------------------ G2
    print("\n=== G2. FILL SELECTION: THE LEGS THAT FILLED vs THE ONES THAT DID NOT (outcome basis) ===")
    # Unfilled legs carry a counterfactual realizedPnl at their booked entryPrice -- so the
    # hit-vs-price question can be asked of BOTH sides, on the same outcome anchor (the token's
    # final resolution, not a mark), which is the anchor the 12-12 audit said the mark-based
    # version was missing. This is the read the sub-0.20 probe is NOT: the probe sees fills only.
    live_any = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v68
                and (r["simulatedPositionSize"] or 0) < 90 and r["entryPrice"]]
    for nm, sub in (("live era", live_any),
                    ("post-v83", [r for r in live_any if r["openedAt"] >= v83]),
                    ("sub-0.20 since v81", [r for r in live_any if r["openedAt"] >= v81
                                            and r["entryPrice"] < 0.2])):
        print(f"  {nm}:")
        for st in ("filled", "unfilled"):
            v = [r for r in sub if r["fillStatus"] == st and r.get("won") is not None]
            if not v:
                continue
            hit = 100.0 * sum(r["won"] for r in v) / len(v)
            px = 100.0 * sum(r["entryPrice"] for r in v) / len(v)
            print(f"    {st:8s} n={len(v):4d} hit={hit:5.1f}% px={px:5.1f} ex={hit - px:+6.2f}pp "
                  f"cost=${sum(r['simulatedPositionSize'] for r in v):8.2f} "
                  f"NET=${sum((r['realizedPnl'] or 0) - r['fee'] for r in v):+8.2f}")

    # ------------------------------------------------------------------ G3
    print("\n=== G3. CELL SCAN ON TODAY'S BOOK (n>=25, 1-2 way over band x cs x lane x cat x wallet) ===")

    def cval(r, d):
        if d == "band":
            return r["band"]
        if d == "cs":
            c = r["cs"]
            return ("cs<50" if (c or 0) < 50 else "cs50-60" if c < 60 else "cs60-70" if c < 70
                    else "cs70-80" if c < 80 else "cs80+")
        if d == "lane":
            return r["lane"]
        if d == "cat":
            return r["cat"]
        return r["walletAddress"][:10]

    dims = ("band", "cs", "lane", "cat", "wallet")
    import itertools
    ncell, nneg, npos = 0, 0, 0
    rows_out = []
    for k in (1, 2):
        for combo in itertools.combinations(dims, k):
            g = collections.defaultdict(list)
            for r in settled_live:
                g[tuple(cval(r, d) for d in combo)].append(r)
            for key, sub in g.items():
                if len(sub) < 25:
                    continue
                bym = collections.defaultdict(list)
                for r in sub:
                    bym[r["marketId"]].append((r["realizedPnl"] - r["fee"]) / r["simulatedPositionSize"])
                km = list(bym)
                if len(km) < 5:
                    continue
                ncell += 1
                rng = random.Random(7)
                vr = []
                for _ in range(600):
                    pk = [km[rng.randrange(len(km))] for _ in range(len(km))]
                    xs = [x for kk in pk for x in bym[kk]]
                    vr.append(100.0 * sum(xs) / len(xs))
                vr.sort()
                lo, hi = vr[int(0.025 * len(vr))], vr[int(0.975 * len(vr))]
                net = sum(r["realizedPnl"] - r["fee"] for r in sub)
                if lo > 0:
                    nneg += 1
                if hi < 0:
                    npos += 1
                rows_out.append((net, len(sub), round(lo, 1), round(hi, 1), combo, key))
    rows_out.sort()
    print(f"  cells scanned: {ncell}; CI95 low>0 (significantly negative): {nneg}; "
          f"CI95 high<0 (significantly positive): {npos}")
    for net, n, lo, hi, combo, key in rows_out[:3]:
        print(f"    worst by NET: ${net:+8.2f} n={n:3d} CI=[{lo:+.1f},{hi:+.1f}] {combo}={key}")

    # ------------------------------------------------------------------ H
    print("\n=== H. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("no RuleSet landed since v83 (v83 is still the max version)", vmax == 83)
    check("the book is still net-flat (|netROI| < 5%) and its excess CI spans zero",
          abs(s["net_roi"]) < 5.0 and e["ci"][0] < 0 < e["ci"][1])
    check("fee is at least 3% of cost on the residual book", s["fee"] / s["cost"] >= 0.03)
    check("post-v83 flow is >= 2 legs per family for the top families (stacking is present)",
          max(len(v) for v in fam.values()) >= 2)
    fam_sums = sum(len(v) for v in fam.values())
    check("every post-v83 C-200 leg maps to exactly one family", fam_sums == len(p83))
    check("first+extra partition the settled live book exactly",
          len(f1) + len(ex) == len(settled_live))
    check("the two shadow families disagree (extra legs are NOT free)",
          abs(s_ex["net_raw"]) > 1e-9)
    check("sub-0.20 probe has filled legs and is short of the 30 bar",
          0 < len(pf) < 30)
    check("the approved rule reverts the cap on >= 90% of zero-edge outcomes",
          100.0 * (T - rev) / T >= 90.0)
    check("no family-level rule field exists in the active RuleSet",
          not any("amily" in k or "event" in k.lower() for k in rules))
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    print(f"  inferred-outcome count on the residual book: "
          f"{sum(1 for r in settled_live if r['won_inferred'])}")
    con.close()


if __name__ == "__main__":
    main()
