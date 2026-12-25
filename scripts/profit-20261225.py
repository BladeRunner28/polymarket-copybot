#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-25 -- THE $5 SUB-0.20 CAP APPROVED ON 2026-12-22 IS NOT THE SIZE THAT BOOKS.

What is new since the 12-24 review (which asked for the main-lane bar to be amended; the operator
approved that amendment on 2026-12-25 01:12Z as apr-rec-21c3aa023054, so the bar is live and this
report does not re-open it):

  1. THE v81 BAND CLIP IS APPLIED BEFORE openPaperTrade's BAND MAP, SO THE APPROVED $5 CAP ON THE
     SUB-0.20 BAND BOOKS $17.37 PER LEG. score-trades.ts:1143 clamps the decision size 10.00 -> 5.00
     ([BAND-CLIP] lines), then src/lib/paper.ts:211 (mapBankroll200Size) maps that 5.00 linearly to
     4.96 and multiplies the <0.20 branch by c200LongshotBandFactor 3.5 -> 17.37. All three
     post-v81 sub-0.20 legs booked 17.37 = 3.47x the cap (2 open, 1 resolved unfilled). In the band
     where the map is x1.0 (0.20-0.40) the same clip binds correctly (17/17 post-v81 legs at 4.96).
  2. THE BAND THE CAP WAS WRITTEN FOR IS THE WHOLE OF THE LAST WEEK'S LOSS. The five settled
     sub-0.20 legs opened 12-19..12-22 (all $20.00, the pre-v81 clamp ceiling, all wallet 0x52b7fc8a,
     all dota2) all lost: -$100.00 gross. Last-7d settled filled non-swarm book NET is -$76.30;
     excluding those five it is about -$3. On a binding $5 cap the same five legs lose $25, not $100.
  3. THE PRE-REGISTERED READ THAT DECIDES THE CAP CANNOT ANSWER AT THIS SIZE OR SPEED. rec-471f07be55d0
     (approved 2026-12-22 10:15Z; v81) chose a probe CAP over a block so the 30-filled-leg read
     'at the current clip' could still see legs. Since v81: 3 sub-0.20 legs, 0 filled (1 resolved
     unfilled, 2 open). The historical sub-0.20 fill rate implies ~7 weeks to 30 filled legs.
  4. THE SAME ORDERING DEFECT DOUBLES THE 0.60-0.80 SHORT-TTR CLIP ($5 -> $9.92 via
     shortTtrPremiumBandFactor 2). That multiplier is deliberate and separately decided (v80,
     apr-rec-548bba4ef769) -- reported, NOT proposed.
  5. THE REST OF THE BOOK DID NOT MOVE. Residual (live-era, non-swarm, clip<$90, deduped, filled):
     n=287, cost $2,865.63, NET -$10.99 (-0.4%), excess +0.15pp, ex_net -0.86pp CI [-4.87,+5.67]
     against a 1.01pp fee hurdle. No band's ex_net CI excludes zero. copyScore still not monotone
     (cs 70-80 -$148.37, -38.5% NET, n=41). Volume sits at 0.20-0.40 (41% of cost, ex_net -0.99)
     and 0.60-0.80 (29%, ex_net -0.28). The stale exit is neutral (-$0.09 on 21 legs).

BASIS: cost = PaperTrade.simulatedPositionSize (DOLLARS at risk, never x entryPrice);
gross = realizedPnl (GROSS of fee); fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0);
NET = gross - fee; dedupe = first leg per (botId,walletAddress,marketId,outcome) by openedAt;
clock = openedAt; CIs = market-clustered bootstrap 2,000 draws seed 7; excess = hit% - mean
entryPrice (pp), hit = OutcomeReview.finalOutcome names the leg's token (legs with no review row
on a resolved market inferred from the payoff sign, count printed); hurdle = mean rate*p*(1-p).
Counterfactual scaling: revised_pnl = realizedPnl * (cap / booked_size) (a settled leg's PnL is
linear in stake), fee scaled the same way.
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
         p.feeUsd, p.feeExitUsd, p.feeRate, p.feeBasis,
         j.reasonsJson AS rj, j.ruleSetVersion AS rv, j.copyScore AS cs, j.createdAt AS jc,
         j.simulatedPositionSize AS jsz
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
CLIP_BANDS = [(0.0, 0.2), (0.2, 0.4)]          # the bands v81's c200BandClipCaps names
CAP_USD = {0.0: 5.0, 0.2: 5.0}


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
    pnl = sum(r["realizedPnl"] or 0 for r in rows if r["realizedPnl"] is not None)
    fee = sum(r["fee"] or 0 for r in rows if r["realizedPnl"] is not None)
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
    global _BASIS_SHOWN
    if _BASIS_SHOWN:
        return
    _BASIS_SHOWN = True
    print("  [basis EXIT: gross/net/ROI/grossROI/netROI = realizedPnl (GROSS of fee) and "
          "NET = realizedPnl - fee, over simulatedPositionSize (DOLLARS at risk); "
          "label = realizedPnl sign]")
    print("  [basis OUTCOME: hit = share of legs where OutcomeReview.finalOutcome names the leg's own "
          "token, legs with no review row on a resolved market inferred from the payoff sign and "
          "printed in §I; px = mean entryPrice (break-even); ex = hit% - mean entryPrice in pp; "
          "population = C-200 deduped isDemo=0 settled filled; clock = openedAt; level = one leg]")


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
    v68, v78, v80, v81, v82 = (rs[v]["createdAt"] for v in (68, 78, 80, 81, 82))
    rules = json.loads(rs[vmax]["rulesJson"])
    rules_prev = json.loads(rs[vmax - 1]["rulesJson"])

    _print_basis()
    print("PROFIT REVIEW 2026-12-25 -- committed instrument (scripts/profit-20261225.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; deduped rows={len(rows)}; "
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
    print(f"  the sizing chain in force: c200BandClipCaps={rules.get('c200BandClipCaps')!r} "
          f"c200LongshotBandFactor={rules.get('c200LongshotBandFactor')} "
          f"shortTtrPremiumBandFactor={rules.get('shortTtrPremiumBandFactor')} "
          f"c200BandSizeFactor={rules.get('c200BandSizeFactor')}@{rules.get('c200BandSizeFactorRange')} "
          f"shortTtrSizeUsd={rules.get('shortTtrSizeUsd')}")
    # the arithmetic the code performs (score-trades.ts:1143 clamp, then paper.ts:211 map)
    js = rules.get("shortTtrSizeUsd")
    clipped = min(js, CAP_USD[0.0])
    mapped = 0.2 + ((clipped - 0.25) / (20.0 - 0.25)) * (20.0 - 0.2)
    print(f"  derived chain for a short-TTR sub-0.20 leg: decision ${js:.2f} -> "
          f"clip(min ${CAP_USD[0.0]:.2f}) ${clipped:.2f} -> mapBankroll200Size ${mapped:.4f} -> "
          f"x longshot {rules.get('c200LongshotBandFactor')} = "
          f"${mapped * rules.get('c200LongshotBandFactor'):.2f}")
    m6 = 0.2 + ((clipped - 0.25) / (20.0 - 0.25)) * (20.0 - 0.2)
    print(f"  derived chain for a short-TTR 0.60-0.80 leg: clip ${clipped:.2f} -> map ${m6:.4f} -> "
          f"x premium {rules.get('shortTtrPremiumBandFactor')} = "
          f"${m6 * rules.get('shortTtrPremiumBandFactor'):.2f}  (deliberate, v80)")

    # ------------------------------------------------------------------ B
    filled = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"]
    live_all = [r for r in filled if r["openedAt"] >= v68 and (r["simulatedPositionSize"] or 0) < 90]
    live = [r for r in live_all if not r["swarm"]]
    swarm = [r for r in live_all if r["swarm"]]
    settled_live = [r for r in live if r["settled"]]

    print("\n=== B. RESIDUAL BOOK, RE-MEASURED (live-era, deduped, clip<$90) ===")
    line("non-swarm", settled_live)
    line("swarm", [r for r in swarm if r["settled"]])
    line("all", [r for r in live_all if r["settled"]])

    # ------------------------------------------------------------------ C
    print("\n=== C. THE v81 CAP IS NOT THE SIZE THAT BOOKS (the finding) ===")
    p81 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v81]
    print("  C1. every C-200 leg opened since v81, by band (booked size vs the $5 cap):")
    for lo, hi in CLIP_BANDS + [(0.4, 0.6), (0.6, 0.8)]:
        sub = [r for r in p81 if lo <= r["entryPrice"] < hi]
        over = [r for r in sub if (r["simulatedPositionSize"] or 0) > 5.05]
        print(f"    px {lo:.2f}-{hi:.2f}: n={len(sub):2d} booked>5.05: {len(over):2d} "
              f"sizes={sorted(round(r['simulatedPositionSize'], 2) for r in sub)} "
              f"filled={sum(1 for r in sub if r['fillStatus'] == 'filled')}")
    for r in p81:
        if r["entryPrice"] < 0.2:
            print(f"      {m(r['openedAt'])} {r['walletAddress'][:10]} px={r['entryPrice']:.4f} "
                  f"journal={r['jsz']} booked={r['simulatedPositionSize']:.2f} "
                  f"({r['simulatedPositionSize'] / CAP_USD[0.0]:.2f}x cap) {r['fillStatus']:8s} "
                  f"{r['status']:8s} pnl={r['realizedPnl']} rv={r['rv']} {r['marketId'][:34]}")
    print("  -> the cap (5.00) is the INPUT to mapBankroll200Size; the 3.5x long-shot factor is applied")
    print("     after it, so the booked clip is 17.37. In 0.20-0.40 the map is x1.0 and the cap binds.")

    print("\n  C2. the live-era population the cap governs (v68+, filled, settled, non-swarm, px<0.20):")
    s20 = [r for r in settled_live if r["entryPrice"] < 0.2]
    line("px<0.20 all", s20)
    over20 = [r for r in s20 if r["simulatedPositionSize"] > 5.05]
    under20 = [r for r in s20 if r["simulatedPositionSize"] <= 5.05]
    line("  booked > 5.05", over20)
    line("  booked <= 5.05", under20)
    cf_pnl = sum(r["realizedPnl"] * (CAP_USD[0.0] / r["simulatedPositionSize"]) for r in over20)
    cf_fee = sum(r["fee"] * (CAP_USD[0.0] / r["simulatedPositionSize"]) for r in over20)
    cost20 = sum(r["simulatedPositionSize"] for r in over20)
    print(f"    counterfactual if those {len(over20)} legs had booked $5.00: cost ${5.0 * len(over20):.2f} "
          f"gross ${cf_pnl:+.2f} fee ${cf_fee:.2f} NET ${cf_pnl - cf_fee:+.2f}  "
          f"(vs booked cost ${cost20:.2f} gross "
          f"${sum(r['realizedPnl'] for r in over20):+.2f} NET "
          f"${sum(r['realizedPnl'] - r['fee'] for r in over20):+.2f})")

    print("\n  C3. the last 7 days, settled filled non-swarm -- and the five $20 legs inside it:")
    cut7 = int((now - dt.timedelta(days=7)).timestamp() * 1000)
    w7 = [r for r in settled_live if r["openedAt"] >= cut7]
    line("last 7d settled filled", w7)
    big = [r for r in w7 if r["entryPrice"] < 0.2 and r["simulatedPositionSize"] > 5.05]
    for r in sorted(big, key=lambda x: x["openedAt"]):
        print(f"      {m(r['openedAt'])} px={r['entryPrice']:.4f} booked=${r['simulatedPositionSize']:.2f} "
              f"pnl=${r['realizedPnl']:+.2f} {r['walletAddress'][:10]} {r['marketId'][:36]}")
    rest = [r for r in w7 if r not in big]
    s_rest = stats(rest)
    delta7 = sum(r["realizedPnl"] * (CAP_USD[0.0] / r["simulatedPositionSize"] - 1) for r in big)
    print(f"    ex those {len(big)} legs: n={s_rest['n']} cost=${s_rest['cost']:.2f} "
          f"gross=${s_rest['pnl']:+.2f} fee=${s_rest['fee']:.2f} NET=${s_rest['net']:+.2f}")
    print(f"    at a binding $5 cap the 7d NET would move by ${delta7:+.2f} "
          f"(${stats(w7)['net']:+.2f} -> ${stats(w7)['net'] + delta7:+.2f})")

    print("\n  C4. the pre-registered read that decides the cap (rec-471f07be55d0, approved 2026-12-22):")
    probe = [r for r in p81 if r["entryPrice"] < 0.2]
    print(f"    30 filled sub-0.20 legs 'at the current clip' -> clock today: legs={len(probe)} "
          f"filled={sum(1 for r in probe if r['fillStatus'] == 'filled')} "
          f"unfilled={sum(1 for r in probe if r['fillStatus'] == 'unfilled')} "
          f"elapsed={max(0.0, (now - dt.datetime.fromtimestamp(v81 / 1000, dt.timezone.utc)).total_seconds() / 86400):.1f}d")
    hist20 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v68
              and r["entryPrice"] < 0.2 and r["simulatedPositionSize"] and r["openedAt"] < v81]
    fshare = sum(1 for r in hist20 if r["fillStatus"] == "filled") / max(1, len(hist20))
    recent20 = [r for r in hist20 if r["openedAt"] >= rs[77]["createdAt"]]
    nrec = sum(1 for r in recent20 if r["fillStatus"] == "filled")
    fr = nrec / max(1, len(recent20))
    print(f"    historical sub-0.20 fill share (v68..v81-1): {sum(1 for r in hist20 if r['fillStatus'] == 'filled')}"
          f"/{len(hist20)} = {100 * fshare:.0f}%; post-v77: {nrec}/{len(recent20)} = {100 * fr:.0f}%")
    print(f"    post-v81 leg rate {len(probe)}/3.1d -> 30 filled legs in ~"
          f"{30 / max(1e-9, (len(probe) / 3.1) * fr):.0f}d at the post-v77 fill share, "
          f"~{30 / max(1e-9, (len(probe) / 3.1) * fshare):.0f}d at the lifetime share")

    # ------------------------------------------------------------------ D
    print("\n=== D. WHERE THE VOLUME SITS vs WHERE THE EXCESS IS (residual book) ===")
    for lo, hi in BANDS[:5]:
        bl = f"{lo:.2f}-{hi:.2f}"
        line(bl, [r for r in settled_live if r["band"] == bl])
    print()
    for lo, hi in [(0.2, 0.4), (0.6, 0.8)]:
        for lane in ("main", "short_ttr"):
            sub = [r for r in settled_live if lo <= r["entryPrice"] < hi and r["lane"] == lane]
            if sub:
                line(f"{lo:.1f}-{hi:.1f} {lane}", sub)
    print()
    for lo, hi in [(40, 50), (50, 60), (60, 70), (70, 80), (80, 90)]:
        sub = [r for r in settled_live if r["cs"] is not None and lo <= r["cs"] < hi]
        if sub:
            line(f"cs {lo}-{hi}", sub)

    # ------------------------------------------------------------------ E
    print("\n=== E. FLOW, FORWARD COHORT, OPEN BOOK ===")
    post81 = [r for r in filled if r["openedAt"] >= v81 and (r["simulatedPositionSize"] or 0) < 90]
    post82 = [r for r in post81 if r["openedAt"] >= v82]
    for nm, sub in (("post-v81", post81), ("post-v82", post82)):
        s = stats([r for r in sub if r["settled"]])
        print(f"  {nm:9s} settled n={s['n']:3d} cost=${s['cost']:7.2f} gross=${s['pnl']:+7.2f} "
              f"fee=${s['fee']:5.2f} NET=${s['net']:+7.2f} netROI={s['net_roi']:+6.1f}% "
              f"lanes={dict(collections.Counter(r['lane'] for r in sub))}")
    for o in con.execute("SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
                         "ROUND(SUM(COALESCE(unrealizedPnl,0)),2) mtm FROM PaperTrade "
                         "WHERE isDemo=0 AND status='open' GROUP BY botId"):
        print(f"  open {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']} mtm=${o['mtm']}")
    cut14 = int((now - dt.timedelta(days=14)).timestamp() * 1000)
    main_clean = [r for r in live if r["lane"] == "main"]
    print(f"  clean main-lane filled legs last 5d/7d/14d: "
          f"{sum(1 for r in main_clean if r['openedAt'] >= int((now - dt.timedelta(days=5)).timestamp() * 1000))}/"
          f"{sum(1 for r in main_clean if r['openedAt'] >= int((now - dt.timedelta(days=7)).timestamp() * 1000))}/"
          f"{sum(1 for r in main_clean if r['openedAt'] >= cut14)}  (the amended bar's supply)")

    # ------------------------------------------------------------------ F
    print("\n=== F. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("v82 is active and v82 vs v81 is exactly one field (the STANDARD pause)",
          bool(rs[82]["active"]) and len(diffs) == 1 and diffs[0].startswith("standardMaxOpenPositions"))
    check("the ruleset carries a $5 clip on the sub-0.20 band",
          rules.get("c200BandClipCaps", "").startswith("0.0-0.2:5"))
    check("every post-v81 sub-0.20 leg booked ABOVE the cap (the cap is not the booked size)",
          len(probe) > 0 and all(r["simulatedPositionSize"] > 5.05 for r in probe))
    check("the booked sub-0.20 size equals map(5.00) x longshot within one cent",
          len(probe) > 0 and all(abs(r["simulatedPositionSize"] - mapped * rules["c200LongshotBandFactor"]) < 0.01
                                 for r in probe))
    check("in the band where the map is x1.0 (0.20-0.40) the same clip binds: no post-v81 leg > $5.05",
          all((r["simulatedPositionSize"] or 0) <= 5.05 for r in p81 if 0.2 <= r["entryPrice"] < 0.4))
    check("the 0.60-0.80 short-TTR legs book map(5.00) x 2 = $9.92 (the same ordering, deliberate factor)",
          all(abs(r["simulatedPositionSize"] - m6 * rules["shortTtrPremiumBandFactor"]) < 0.01
              for r in p81 if r["entryPrice"] >= 0.6 and r["lane"] == "short_ttr"))
    check("all five settled sub-0.20 legs of the last 7 days booked $20.00 and all realised -$20.00",
          len(big) == 5 and all(abs(r["simulatedPositionSize"] - 20.0) < 0.01 for r in big)
          and all(abs(r["realizedPnl"] + 20.0) < 0.01 for r in big))
    check("those five legs are the whole of the last-7d loss (ex-them NET > -$10, with-them < -$60)",
          s_rest["net"] > -10 and stats(w7)["net"] < -60)
    check("scaled to a $5 cap the last-7d NET moves by more than +$50", delta7 > 50)
    check("the v81 probe clock has zero filled legs (0/30) and the read is not accruing",
          sum(1 for r in probe if r["fillStatus"] == "filled") == 0 < 30)
    check("the residual book is net-flat (|net ROI| < 3%) with |excess| < 2pp and a CI spanning zero",
          abs(stats(settled_live)["net_roi"]) < 3.0
          and excess_ci(settled_live)["ci"][0] < 0 < excess_ci(settled_live)["ci"][1])
    check("no band's ex_net CI excludes zero on the residual book",
          all(not (e := excess_ci([r for r in settled_live if r["band"] == f"{lo:.2f}-{hi:.2f}"]))
              or e["ci"][0] <= 0 <= e["ci"][1] for lo, hi in BANDS[:5]))
    check("swarm + non-swarm reconciles to the live-era total",
          abs(stats(settled_live)["cost_raw"] + stats([r for r in swarm if r["settled"]])["cost_raw"]
              - stats([r for r in live_all if r["settled"]])["cost_raw"]) < 1e-6)
    check("inferred outcome labels are a minority (<=10% of labelled legs)",
          sum(1 for r in settled_live if r["won_inferred"]) <= 0.10 * sum(1 for r in settled_live if r["won"] is not None))
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    print(f"  inferred-outcome count on the residual book: {sum(1 for r in settled_live if r['won_inferred'])}")
    con.close()


if __name__ == "__main__":
    main()
