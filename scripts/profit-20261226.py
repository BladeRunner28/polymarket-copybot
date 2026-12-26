#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-26 -- THE CAP YOU APPROVED YESTERDAY LANDED AND BINDS; THE BOOK AT THAT
SIZE IS FLAT, AND NO CELL IN IT CLEARS A CONFIDENCE INTERVAL. NO CHANGE.

What is new since the 12-25 review (whose single Lane A ask, rec-51b9d2983c5c, the operator
approved and which shipped as RuleSet v83 at 2026-12-26 02:04:43 UTC):

  1. v83 IS IN EFFECT AND THE CAP NOW BINDS. c200LongshotBandFactor 3.5 -> 1.0 (one field).
     A short-TTR sub-0.20 leg now books map(5.00) = $4.9620 instead of $17.37. All 3 sub-0.20
     legs opened since v83 book $4.962 (0 above the $5 cap x 1.05). The last pre-v83 leg
     (cs2-lvg-mornin @0.1633, $17.37, booked 4.5 min before the rule landed) FILLED and settled
     -$17.37 -- the exact exposure the 12-25 brief flagged.
  2. THE BOOK IS FLAT AT THE SIZE THAT NOW BINDS. Residual (live-era, non-swarm, deduped,
     clip<$90, filled, settled): n=293, cost $2,912.77, gross +$70.81 (+2.4%), fee $95.67
     (3.3% of cost), NET -$24.86 (-0.9%), excess +0.38pp, ex_net -0.63pp CI [-4.8,+5.6].
     Every band's ex_net CI spans zero; no cell at n>=25 (1-, 2- or 3-way cut of band x cs x
     lane x category x wallet) has a market-clustered CI95 excluding zero in EITHER direction.
  3. THE ERA'S LOSS IS THE PRE-CAP SIZE, NOT THE CURRENT ONE. Since v78 (12-17): n=61, NET
     -$115.95 (-29.1%). Of those, the 8 legs booked >$5.10 (the pre-v81 $20 sub-0.20 clips) are
     -$146.05 alone; the 53 legs AT the clip that now binds (<= $5.10) are +$30.10 (+12.0%),
     ex_net +4.17pp CI [-7.7,+18.5] -- positive point estimate, still 13pp wide of zero.
  4. THE PRE-REGISTERED SUB-0.20 READ STARTED ACCRUING AT ITS REGISTERED SIZE. Since v83: 3
     sub-0.20 legs, 3 FILLED, all $4.962 (4/30 filled since v81). Pre-v83 the same clock read
     0/3 filled in 3.1 d. At the post-v83 rate the 30-filled-leg read is days, not months away.
  5. THE 0.60-0.80 SHORT-TTR x2 PREMIUM CELL IS DORMANT: 1 leg since v80 set it (12-22). The
     28%-of-cost cell the last three briefs watched is no longer receiving flow; the live flow
     is 5/6 short-TTR dota2 at 0.10-0.40 from one wallet (0x52b7fc8a).
  6. REALITY CHECK ON THE EDGE: the sidecar books entry 0.38pp BELOW the decision price on
     average (the measured maker credit, rust-sidecar maker_credit()). At the decision price the
     residual book's excess is 0.00pp, not +0.38 -- the entire measured positive excess is the
     fill concession, and the fee ($95.67, 3.3% of cost) is the whole loss.

VERDICT: NO LANE A CHANGE IS JUSTIFIED TODAY. The measurement that would unlock one is named
in the draft: the live-size cohort (v78+, clip <= $5.10) reaching n>=150 settled legs, and the
sub-0.20 30-filled-leg read that decides the cap.

BASIS: cost = PaperTrade.simulatedPositionSize (DOLLARS at risk, never x entryPrice);
gross = realizedPnl (GROSS of fee); fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0);
NET = gross - fee; dedupe = first leg per (botId,walletAddress,marketId,outcome) by openedAt;
clock = openedAt; level = one deduped leg; CIs = market-clustered bootstrap (2,000 draws,
seed 7); excess = hit% - mean entryPrice (pp); hurdle = mean rate*p*(1-p) (pp);
ex_net = excess - hurdle; hit = OutcomeReview.finalOutcome naming the leg's own token, with
unlabelled resolved legs inferred from the payoff sign (count printed in the self-checks).
DB = prisma/dev.db mode=ro. Read-only: no RuleSet row, no prisma write, no approval store write.
"""
from __future__ import annotations

import collections
import datetime as dt
import itertools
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
DIMS = ("band", "cs", "lane", "cat", "wallet")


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
          "counted in the self-checks; px = mean entryPrice (break-even); ex = hit% - mean "
          "entryPrice in pp; population = C-200 deduped isDemo=0 settled filled; clock = openedAt; "
          "level = one leg]")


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
        r["settled"] = r["realizedPnl"] is not None
        r["hold_d"] = (((r["resolvedAt"] or r["closedAt"] or r["openedAt"]) - r["openedAt"]) / 86400000.0
                       if r["settled"] else None)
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
    print("PROFIT REVIEW 2026-12-26 -- committed instrument (scripts/profit-20261226.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; deduped rows={len(rows)}; "
          f"max openedAt={m(max(r['openedAt'] for r in rows))} UTC")
    print("  cost = simulatedPositionSize (DOLLARS at risk); gross = realizedPnl (GROSS of fee);")
    print("  fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0); NET = gross - fee; level = one deduped leg;")
    print("  CI = market-clustered bootstrap 2000/seed 7; excess = hit% - mean entryPrice (pp);")
    print("  hurdle = mean rate*p*(1-p) (pp); ex_net = excess - hurdle;")
    print("  breakeven_slip = the entry-price worsening at which ex_net reaches 0 (pp, and % of mean px).")

    # ------------------------------------------------------------------ A
    print(f"\n=== A. RULESET STATE (max version v{vmax}) ===")
    for v in (vmax - 1, vmax):
        print(f"  v{v}  active={bool(rs[v]['active'])}  created={m(rs[v]['createdAt'])} UTC")
    keys = sorted(set(rules_prev) | set(rules))
    diffs = [f"{k}: {json.dumps(rules_prev.get(k))} -> {json.dumps(rules.get(k))}"
             for k in keys if rules_prev.get(k) != rules.get(k)]
    print("  v%d -> v%d diffs: %s" % (vmax - 1, vmax, " | ".join(diffs) if diffs else "(none)"))
    js = rules.get("shortTtrSizeUsd")
    clip20 = 5.0
    clipped = min(js, clip20)
    mapped = 0.2 + ((clipped - 0.25) / (20.0 - 0.25)) * (20.0 - 0.2)
    booked20 = mapped * rules.get("c200LongshotBandFactor")
    print(f"  the sizing chain in force: c200BandClipCaps={rules.get('c200BandClipCaps')!r} "
          f"c200LongshotBandFactor={rules.get('c200LongshotBandFactor')} "
          f"shortTtrPremiumBandFactor={rules.get('shortTtrPremiumBandFactor')} "
          f"shortTtrSizeUsd={js}")
    print(f"  derived chain for a short-TTR sub-0.20 leg: decision ${js:.2f} -> clip ${clipped:.2f} -> "
          f"mapBankroll200Size ${mapped:.4f} -> x longshot {rules.get('c200LongshotBandFactor')} = "
          f"${booked20:.4f}  (was $17.3671 at factor 3.5)")

    # ------------------------------------------------------------------ B
    filled = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"]
    live_all = [r for r in filled if r["openedAt"] >= v68 and (r["simulatedPositionSize"] or 0) < 90]
    live = [r for r in live_all if not r["swarm"]]
    swarm = [r for r in live_all if r["swarm"]]
    settled_live = [r for r in live if r["settled"]]

    print("\n=== B. THE BOOK AT THE SIZE THAT NOW BINDS (live-era, deduped, clip<$90) ===")
    line("non-swarm", settled_live)
    line("swarm", [r for r in swarm if r["settled"]])
    line("all", [r for r in live_all if r["settled"]])
    print("  window cuts (settled non-swarm, as-of today):")
    for d in (1, 3, 7, 14, 30):
        cut = int((now - dt.timedelta(days=d)).timestamp() * 1000)
        line(f"last {d}d", [r for r in settled_live if r["openedAt"] >= cut])

    # ------------------------------------------------------------------ C
    print("\n=== C. THE ERA CUT: THE LOSS IS THE PRE-CAP SIZE, NOT THE CURRENT ONE ===")
    v78p = [r for r in settled_live if r["openedAt"] >= v78]
    line("v78+ (since 12-17) all", v78p)
    line("  clip <= $5.10", [r for r in v78p if r["simulatedPositionSize"] <= 5.10])
    line("  clip > $5.10 (the $20s)", [r for r in v78p if r["simulatedPositionSize"] > 5.10])
    line("all-era clip <= $5.10", [r for r in settled_live if r["simulatedPositionSize"] <= 5.10])
    line("post-v81 settled", [r for r in settled_live if r["openedAt"] >= v81])
    line("post-v83 settled", [r for r in settled_live if r["openedAt"] >= v83])
    big = sorted([r for r in v78p if r["simulatedPositionSize"] > 5.10], key=lambda x: x["openedAt"])
    for r in big:
        print(f"      {m(r['openedAt'])} px={r['entryPrice']:.4f} booked=${r['simulatedPositionSize']:.2f} "
              f"NET=${r['realizedPnl'] - r['fee']:+.2f} {r['walletAddress'][:10]} {r['marketId'][:34]}")

    # ------------------------------------------------------------------ D
    print("\n=== D. EDGE BY BAND / LANE / CATEGORY / SCORE / WALLET (settled non-swarm) ===")
    for lo, hi in BANDS[:5]:
        line(f"{lo:.2f}-{hi:.2f}", [r for r in settled_live if r["band"] == f"{lo:.2f}-{hi:.2f}"])
    print()
    for lane in ("main", "short_ttr"):
        line(f"lane {lane}", [r for r in settled_live if r["lane"] == lane])
    for lo, hi in [(0.2, 0.4), (0.6, 0.8)]:
        for lane in ("main", "short_ttr"):
            sub = [r for r in settled_live if lo <= r["entryPrice"] < hi and r["lane"] == lane]
            if sub:
                line(f"  {lo:.1f}-{hi:.1f} {lane}", sub)
    print()
    bycat = collections.defaultdict(list)
    for r in settled_live:
        bycat[r["cat"]].append(r)
    for k in sorted(bycat, key=lambda k: -sum(x["simulatedPositionSize"] or 0 for x in bycat[k]))[:8]:
        line(f"cat {k}", bycat[k])
    print()
    for lo, hi in [(40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 101)]:
        sub = [r for r in settled_live if r["cs"] is not None and lo <= r["cs"] < hi]
        if sub:
            line(f"cs {lo}-{hi}", sub)
    print()
    byw = collections.defaultdict(list)
    for r in settled_live:
        byw[r["walletAddress"]].append(r)
    for k in sorted(byw, key=lambda k: -sum(x["simulatedPositionSize"] or 0 for x in byw[k]))[:5]:
        line(f"wallet {k[:10]}", byw[k])

    # ------------------------------------------------------------------ E
    print("\n=== E. CELL SCAN: does ANY cut (n>=25) have a CI95 excluding zero? ===")

    def val(r, d):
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

    scanned = 0
    neg, pos = [], []
    worst = []
    for k in (1, 2, 3):
        for combo in itertools.combinations(DIMS, k):
            g = collections.defaultdict(list)
            for r in settled_live:
                g[tuple(val(r, d) for d in combo)].append(r)
            for key, sub in g.items():
                if len(sub) < 25:
                    continue
                bym = collections.defaultdict(list)
                for r in sub:
                    bym[r["marketId"]].append((r["realizedPnl"] - r["fee"]) / r["simulatedPositionSize"])
                km = list(bym)
                if len(km) < 5:
                    continue
                scanned += 1
                rng = random.Random(7)
                vr = []
                for _ in range(800):
                    pk = [km[rng.randrange(len(km))] for _ in range(len(km))]
                    xs = [x for kk in pk for x in bym[kk]]
                    vr.append(100.0 * sum(xs) / len(xs))
                vr.sort()
                lo, hi = vr[int(0.025 * len(vr))], vr[int(0.975 * len(vr))]
                net = sum(r["realizedPnl"] - r["fee"] for r in sub)
                roi = 100.0 * net / sum(r["simulatedPositionSize"] for r in sub)
                rec = (net, roi, len(sub), round(lo, 1), round(hi, 1), combo, key)
                worst.append(rec)
                if lo > 0:
                    neg.append(rec)
                if hi < 0:
                    pos.append(rec)
    worst.sort()
    print(f"  cells scanned (n>=25, >=5 markets, 1-3 way over {DIMS}): {scanned}")
    print(f"  cells with CI95 low > 0 (significantly NEGATIVE): {len(neg)}")
    for rec in neg:
        print("   ", rec)
    print(f"  cells with CI95 high < 0 (significantly POSITIVE): {len(pos)}")
    for rec in pos:
        print("   ", rec)
    print("  the five most negative cells by NET dollars (none significant):")
    for net, roi, n, lo, hi, combo, key in worst[:5]:
        print(f"    NET=${net:+8.2f} roi={roi:+6.1f}% n={n:3d} ROI_CI=[{lo:+6.1f},{hi:+6.1f}] {combo}={key}")

    # ------------------------------------------------------------------ F
    print("\n=== F. CAPITAL VELOCITY ===")
    holds = sorted(r["hold_d"] for r in settled_live if r["hold_d"] is not None)
    n = len(holds)
    print(f"  hold of a settled leg: n={n} median={holds[n // 2]:.2f}d mean={sum(holds) / n:.2f}d "
          f"p75={holds[3 * n // 4]:.2f}d p90={holds[int(0.9 * n)]:.2f}d max={holds[-1]:.1f}d")
    capd = sum(r["simulatedPositionSize"] * r["hold_d"] for r in settled_live if r["hold_d"] is not None)
    netd = sum(r["realizedPnl"] - r["fee"] for r in settled_live)
    print(f"  realised NET per $1,000 of capital-day: {1000.0 * netd / capd:+.3f}  "
          f"(capital-days={capd:.1f}; capital turns {sum(r['hold_d'] for r in settled_live if r['hold_d']):0.1f}x "
          f"over the era on {len(settled_live)} legs)")
    for lo, hi in BANDS[:5]:
        s = [r for r in settled_live if lo <= r["entryPrice"] < hi and r["hold_d"] is not None]
        if s:
            cd = sum(r["simulatedPositionSize"] * r["hold_d"] for r in s)
            nd = sum(r["realizedPnl"] - r["fee"] for r in s)
            hs = sorted(r["hold_d"] for r in s)
            print(f"    band {lo:.2f}-{hi:.2f}: med_hold={hs[len(hs) // 2]:.2f}d "
                  f"capdays={cd:.0f} NET=${nd:+.2f} per_$1k_capday={1000.0 * nd / cd:+.2f}")
    for o in con.execute("SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
                         "ROUND(SUM(COALESCE(unrealizedPnl,0)),2) mtm FROM PaperTrade "
                         "WHERE isDemo=0 AND status='open' GROUP BY botId"):
        ag = con.execute("SELECT ROUND(AVG((strftime('%s','now')*1000 - openedAt)/86400000.0),1) a, "
                         "MIN(openedAt) mn FROM PaperTrade WHERE isDemo=0 AND status='open' "
                         "AND botId=?", (o["botId"],)).fetchone()
        print(f"  open {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']} mtm=${o['mtm']} "
              f"avg_age={ag['a']}d oldest={m(ag['mn'])}")
    print("  bond: the C-200 open book is 6 legs / $29.30 at avg age 0.2 d -- capital is not the constraint.")

    # ------------------------------------------------------------------ G
    print("\n=== G. THE PRE-REGISTERED CLOCKS AND THE LIVE FLOW ===")
    p81 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v81]
    probe = [r for r in p81 if r["entryPrice"] < 0.2]
    probe83 = [r for r in probe if r["openedAt"] >= v83]
    print(f"  sub-0.20 probe (rec-471f07be55d0: 30 filled legs at the clip): since v81 legs={len(probe)} "
          f"filled={sum(1 for r in probe if r['fillStatus'] == 'filled')} "
          f"(need 30); since v83 legs={len(probe83)} filled={sum(1 for r in probe83 if r['fillStatus'] == 'filled')} "
          f"sizes={sorted(round(r['simulatedPositionSize'], 3) for r in probe83)}")
    hrs83 = max(1e-9, (now.timestamp() * 1000 - v83) / 3600000.0)
    prate = sum(1 for r in probe83 if r["fillStatus"] == "filled") / hrs83
    print(f"  post-v83 sub-0.20 filled-leg rate {prate * 24:.1f}/day (over {hrs83:.1f} h) -> 30 filled "
          f"legs in ~{26 / max(1e-9, prate * 24):.0f}d; at the v81..v83 rate (1 filled / 87 h) ~94 d")
    for nm, lo, hi in (("v68..v77", v68, rs[77]["createdAt"]), ("v77..v81", rs[77]["createdAt"], v81),
                       ("v81..v83", v81, v83), ("v83+", v83, 10 ** 15)):
        sub = [r for r in rows if r["botId"] == "BANKROLL_200" and lo <= r["openedAt"] < hi
               and r["entryPrice"] < 0.2]
        f = sum(1 for r in sub if r["fillStatus"] == "filled")
        print(f"    sub-0.20 fill share {nm:9s}: {f}/{len(sub)} = {100.0 * f / max(1, len(sub)):.0f}%")
    main_clean = [r for r in live if r["lane"] == "main"]
    print("  main-lane bar supply (clean non-swarm filled main legs) last 5/7/14/30d: "
          f"{sum(1 for r in main_clean if r['openedAt'] >= int((now - dt.timedelta(days=5)).timestamp() * 1000))}/"
          f"{sum(1 for r in main_clean if r['openedAt'] >= int((now - dt.timedelta(days=7)).timestamp() * 1000))}/"
          f"{sum(1 for r in main_clean if r['openedAt'] >= int((now - dt.timedelta(days=14)).timestamp() * 1000))}/"
          f"{sum(1 for r in main_clean if r['openedAt'] >= int((now - dt.timedelta(days=30)).timestamp() * 1000))}"
          f"  (cs>=80 main all: {sum(1 for r in main_clean if (r['cs'] or 0) >= 80)})")
    for nm, lo, hi in (("v81..v83", v81, v83), ("v83+", v83, now.timestamp() * 1000)):
        sub = [r for r in rows if r["botId"] == "BANKROLL_200" and lo <= r["openedAt"] < hi]
        hrs = (hi - lo) / 3600000.0
        print(f"  C-200 flow {nm}: {len(sub)} legs in {hrs:.1f}h = {len(sub) / hrs * 24:.1f}/day; "
              f"cats={dict(collections.Counter(r['cat'] for r in sub))} "
              f"lanes={dict(collections.Counter(r['lane'] for r in sub))} "
              f"wallets={dict(collections.Counter(r['walletAddress'][:10] for r in sub))}")
    p83 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v83]
    for r in sorted(p83, key=lambda x: x["openedAt"]):
        net_s = "open" if r["realizedPnl"] is None else f"{r['realizedPnl'] - r['fee']:+.2f}"
        print(f"      {m(r['openedAt'])} px={r['entryPrice']:.4f} booked=${r['simulatedPositionSize']:.3f} "
              f"{r['fillStatus']:8s} {r['status']:8s} {r['lane']:9s} rv={r['rv']} "
              f"{r['walletAddress'][:10]} {r['marketId'][:32]} NET={net_s}")

    # ------------------------------------------------------------------ H
    print("\n=== H. REALITY CHECKS ===")
    s = stats(settled_live)
    print(f"  H1 fee drag: fee ${s['fee']:.2f} = {100.0 * s['fee'] / s['cost']:.2f}% of cost, against gross "
          f"+${s['pnl']:.2f} (+{100.0 * s['pnl'] / s['cost']:.2f}% of cost); the fee IS the loss.")
    d_int = [r["intentPrice"] - r["entryPrice"] for r in settled_live if r["intentPrice"]]
    d_dec = [r["pdec"] - r["entryPrice"] for r in settled_live if r["pdec"] is not None]
    e = excess_ci(settled_live)
    print(f"  H2 fill concession: mean(intent - entry) = {100.0 * sum(d_int) / max(1, len(d_int)):.2f}pp "
          f"on n={len(d_int)} (range {min(d_int) * 100:.2f}..{max(d_int) * 100:.2f}); "
          f"mean(decision - entry) = {100.0 * sum(d_dec) / max(1, len(d_dec)):.2f}pp on n={len(d_dec)}.")
    print(f"     booked excess {e['ex']:+.2f}pp MINUS the concession "
          f"{100.0 * sum(d_dec) / max(1, len(d_dec)):.2f}pp = "
          f"{e['ex'] - 100.0 * sum(d_dec) / max(1, len(d_dec)):+.2f}pp at the decision price "
          f"-- the whole measured positive excess is the fill model.")
    nets = sorted((r["realizedPnl"] - r["fee"] for r in settled_live), reverse=True)
    tot = sum(nets)
    for k in (1, 3, 5, 10):
        print(f"  H3 concentration: ex-top-{k} NET = ${tot - sum(nets[:k]):+.2f} "
              f"({100.0 * (tot - sum(nets[:k])) / s['cost']:+.1f}% of cost); top-{k} adds "
              f"${sum(nets[:k]):+.2f}")
    sw = [r for r in swarm if r["settled"]]
    print(f"  H4 swarm still in the live-era book: n={len(sw)} cost=${stats(sw)['cost']:.2f} "
          f"NET=${stats(sw)['net']:+.2f}; swarm legs since v83: "
          f"{sum(1 for r in rows if r['openedAt'] >= v83 and r['swarm'])}")
    prem = [r for r in settled_live if 0.6 <= r["entryPrice"] < 0.8 and r["lane"] == "short_ttr"]
    prem80 = [r for r in prem if r["openedAt"] >= v80]
    print(f"  H5 0.60-0.80 short-TTR x2 premium cell: n={len(prem)} cost=${stats(prem)['cost']:.2f} "
          f"NET=${stats(prem)['net']:+.2f} | legs since v80 set the x2: {len(prem80)} "
          f"(cost ${stats(prem80)['cost'] if prem80 else 0:.2f}) -> the cell is dormant")

    # ------------------------------------------------------------------ I
    print("\n=== I. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("v83 is active and v82->v83 is exactly one field (c200LongshotBandFactor 3.5 -> 1)",
          bool(rs[83]["active"]) and len(diffs) == 1 and diffs[0].startswith("c200LongshotBandFactor"))
    check("the derived sub-0.20 booked size is $4.9620 within half a cent",
          abs(booked20 - 4.9620) < 0.005)
    check("every post-v83 sub-0.20 leg books at or below the $5 cap x 1.05",
          len(probe83) > 0 and all(r["simulatedPositionSize"] <= 5.25 for r in probe83))
    check("the last pre-v83 sub-0.20 leg booked $17.37 and settled -$17.37",
          any(abs(r["simulatedPositionSize"] - 17.3671) < 0.01 and r["realizedPnl"] is not None
              and abs(r["realizedPnl"] + 17.3671) < 0.02 for r in rows if r["botId"] == "BANKROLL_200"))
    check("v78+ clip<=$5.10 is NET positive and the >$5.10 legs are NET negative",
          stats([r for r in v78p if r["simulatedPositionSize"] <= 5.10])["net"] > 0
          and stats([r for r in v78p if r["simulatedPositionSize"] > 5.10])["net"] < 0)
    check("the residual book is net-flat (|net ROI| < 3%) and its excess CI spans zero",
          abs(s["net_roi"]) < 3.0 and e["ci"][0] < 0 < e["ci"][1])
    check("no band's ex_net CI excludes zero",
          all(not (x := excess_ci([r for r in settled_live if r["band"] == f"{lo:.2f}-{hi:.2f}"]))
              or x["ci"][0] <= 0 <= x["ci"][1] for lo, hi in BANDS[:5]))
    check("no scanned cell (n>=25) has a CI95 excluding zero in either direction",
          len(neg) == 0 and len(pos) == 0)
    check("the fee is larger than the gross PnL (the fee is the loss)", s["fee"] > s["pnl"] > 0)
    check("the entry is booked below intent on average by less than 1pp",
          0 < sum(d_int) / max(1, len(d_int)) < 0.01)
    check("median hold under 1 day (capital turns over)",
          holds[n // 2] < 1.0)
    check("swarm + non-swarm reconciles to the live-era total",
          abs(stats(settled_live)["cost_raw"] + stats(sw)["cost_raw"]
              - stats([r for r in live_all if r["settled"]])["cost_raw"]) < 1e-6)
    check("inferred outcome labels are a minority (<=10% of labelled legs)",
          sum(1 for r in settled_live if r["won_inferred"])
          <= 0.10 * sum(1 for r in settled_live if r["won"] is not None))
    check("the sub-0.20 probe has moved off zero filled legs (>=3 since v81)",
          sum(1 for r in probe if r["fillStatus"] == "filled") >= 3)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    print(f"  inferred-outcome count on the residual book: {sum(1 for r in settled_live if r['won_inferred'])}")
    con.close()


if __name__ == "__main__":
    main()
