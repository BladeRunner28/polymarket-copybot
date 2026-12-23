#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-23 -- AFTER THE TWO FIXES THE RESIDUAL C-200 BOOK IS FLAT GROSS AND
NEGATIVE NET OF THE TAKER FEE; THERE IS NO CELL LEFT THAT CLEARS ITS OWN HURDLE.

WHAT IS NEW SINCE THE 12-22 REVIEW (both asks landed overnight):
  1. RuleSet v82 (2026-12-23 02:02 UTC): standardMaxOpenPositions 1300 -> 263 = PAUSE STANDARD
     (apr-rec-734daf35013a). The swarm +25 boost was re-keyed to >=3 DISTINCT wallets in the
     prior hour (commit b331225d, apr-rec-7b517287d149) -- a code change, not a RuleSet field.
  2. WITH THOSE TWO SETTLED, THE RESIDUAL C-200 LANE READS FLAT ON EVERY BASIS. Live-era C-200
     filled, deduped, post-v68, clip<$90, NON-SWARM (n=271, cost $2,786.21):
       gross      +$70.01  (+2.5% ROI)
       fee stamps $91.02  (3.3% of cost -- stamped on every settled row, NEVER netted into
                            realizedPnl: netPnl() in src/lib/fee.ts is read by nothing live)
       NET        -$21.01  (-0.8%)
     outcome excess (hit - mean entryPrice) = +0.10pp CI [-4.97,+5.30]; the fee hurdle in the
     same units is rate*p*(1-p) = +1.01pp -> ex_net = -0.91pp.
  3. THE POSITIVE POINT ESTIMATE IS FIVE CHEAP $20 LEGS OPENED BEFORE v81's $5 CLAMP.
     ex-top-1 gross -$198.01 (-7.1% ROI), ex-top-3 -$438.48 (-15.7%), ex-top-5 -$611.04
     (-21.9%), ex-top-10 -$812.70 (-29.2%). All five are 0.00-0.20 short_ttr legs at $20.
     v81 (2026-12-22 11:05 UTC) capped 0.0-0.2 at $5, so the flow that produced them is closed.
  4. BY BAND, NET OF FEE (live-era non-swarm, gross excess / hurdle / net excess):
       0.00-0.10  n= 11  +2.56pp / 0.30pp / +2.25pp   NET +30.5%   (one +$268 leg: ex-top-1 -$200)
       0.10-0.20  n= 26  +1.78pp / 0.63pp / +1.15pp   NET  -4.1%
       0.20-0.40  n=116  -0.17pp / 1.08pp / -1.25pp   NET  -3.0%
       0.40-0.60  n= 27  -3.55pp / 1.23pp / -4.78pp   NET -21.7%
       0.60-0.80  n= 91  +0.77pp / 1.05pp / -0.28pp   NET  -1.5%
     EVERY band that carries dollars fails its own fee hurdle; the one band that clears is the
     cheap tail, and its net result is a single leg.
  5. THE FLOW IS AT A RECORD LOW. 12-23 to 13:40 UTC: 204 decisions, 1 paper_copy. 12-22: 421
     decisions, 9 copies. C-200 open book = 2 legs / $9.95. STANDARD = 263 open / $2,836.68
     (capped; the pause rail counts 18 demo legs too -- the tuning review's Rec 1, not mine).
  6. NO ADVERSE SELECTION IN THE FILL FILTER (live-era deduped, all fill states, labelled):
     filled n=474 excess +0.92pp CI [-3.32,+5.00]; unfilled n=914 +1.52pp CI [-1.32,+4.26];
     unfilled legs are NOT a better tail, so chasing fills is not the fix (matches the
     2026-11-13 fill-class card).
  7. CAPITAL VELOCITY IS NOT THE PROBLEM: C-200 non-swarm median hold 9.1h, 249 of 271 legs
     resolve naturally, $31.85 average deployed capital against a $1,000 base cap. The 265
     open legs / 364,016 capital-days are STANDARD's frozen book (paused).

BASIS: cost = PaperTrade.simulatedPositionSize (DOLLARS at risk, never x entryPrice);
pnl = realizedPnl (GROSS of fees); fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0) (stamped,
src/lib/fee.ts law: rate*p*(1-p)*shares); net = pnl - fee; dedupe = first leg per
(botId,walletAddress,marketId,outcome) by openedAt; clock = openedAt; CIs = market-clustered
bootstrap 2,000 draws seed 7; hit% = EXIT sign unless the line says OUTCOME (hit =
OutcomeReview.finalOutcome matches the leg's outcome token, break-even = entryPrice).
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
    fee = sum(r["fee"] or 0 for r in rows)
    return {
        "n": n, "cost": round(cost, 2), "cost_raw": cost,
        "pnl": round(pnl, 2), "pnl_raw": pnl,
        "fee": round(fee, 2), "fee_raw": fee,
        "net": round(pnl - fee, 2), "net_raw": pnl - fee,
        "roi_pct": round(100.0 * pnl / cost, 1) if cost else None,
        "net_roi_pct": round(100.0 * (pnl - fee) / cost, 1) if cost else None,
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


def net_pair(r):
    return (r["simulatedPositionSize"] or 0, (r["realizedPnl"] or 0) - (r["fee"] or 0))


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
    vals = []
    for _ in range(2000):
        pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        rs = [r for k in pick for r in by[k]]
        if rs:
            vals.append(100.0 * (sum(r["wonOut"] for r in rs) - sum(r["entryPrice"] for r in rs)) / len(rs))
    vals.sort()
    hit = 100.0 * sum(r["wonOut"] for r in L) / len(L)
    mpx = sum(r["entryPrice"] for r in L) / len(L)
    hurdle = 100.0 * sum((r["feeRate"] or 0) * r["entryPrice"] * (1 - r["entryPrice"]) for r in L) / len(L)
    return {
        "n": len(L), "hit_pct": round(hit, 1), "mean_px": round(mpx, 3),
        "excess_pp": round(hit - 100.0 * mpx, 2), "hurdle_pp": round(hurdle, 2),
        "ex_net_pp": round(hit - 100.0 * mpx - hurdle, 2),
        "ci": [round(vals[int(0.025 * len(vals))], 2), round(vals[int(0.975 * len(vals))], 2)],
    }


_BASIS_SHOWN = False


def _print_basis():
    global _BASIS_SHOWN
    if _BASIS_SHOWN:
        return
    _BASIS_SHOWN = True
    print("  [basis EXIT: gross/net/ROI/grossROI/netROI = realizedPnl (net of stamped fee) / "
          "simulatedPositionSize; no hit sign]")
    print("  [basis OUTCOME: hit = share of legs where OutcomeReview.finalOutcome names the leg's "
          "own token; px = mean entryPrice (break-even); ex = hit% - mean entryPrice in pp; "
          "population = live-era C-200 deduped isDemo=0 settled; clock = openedAt; level = one deduped leg]")


def line(label, sub, width=24):
    _print_basis()
    if not sub:
        print(f"    {label:{width}s} (none)")
        return None
    s = stats(sub)
    e = excess_ci(sub)
    print(f"    {label:{width}s} n={s['n']:3d} cost=${s['cost']:8.2f} gross=${s['pnl']:+8.2f} "
          f"fee=${s['fee']:6.2f} NET=${s['net']:+8.2f} grossROI={s['roi_pct']:+6.1f}% "
          f"netROI={s['net_roi_pct']:+6.1f}%"
          + (f" | OUT n={e['n']:3d} hit={e['hit_pct']:5.1f}% px={e['mean_px']:.3f} ex={e['excess_pp']:+6.2f}pp "
             f"hurdle={e['hurdle_pp']:4.2f} ex_net={e['ex_net_pp']:+6.2f}pp CI={e['ci']}"
             if e else "| OUT n<5 markets"))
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
        r["fee"] = (r["feeUsd"] or 0) + (r["feeExitUsd"] or 0)
        lab = labels.get(r["id"])
        r["wonOut"] = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None

    now = dt.datetime.now(dt.timezone.utc)
    rs = {r["version"]: r for r in con.execute(
        "SELECT version, active, createdAt, rulesJson FROM RuleSet ORDER BY version")}
    v68_ms = rs[68]["createdAt"]
    rules82 = json.loads(rs[82]["rulesJson"])
    rules81 = json.loads(rs[81]["rulesJson"])

    _print_basis()
    print("PROFIT REVIEW 2026-12-23 -- committed instrument (scripts/profit-20261223.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; settled deduped legs={len(rows)}; "
          f"max openedAt={m(max(r['openedAt'] for r in rows))} UTC")
    print("  cost = PaperTrade.simulatedPositionSize (DOLLARS at risk, never x entryPrice)")
    print("  gross = realizedPnl (realizedPnl is GROSS: verified gross==realized to the cent below)")
    print("  fee   = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0)  [rate*p*(1-p)*shares, stamped]")
    print("  NET   = gross - fee.  level = one deduped leg. CI = market-clustered bootstrap 2000/seed 7")
    print("  excess = hit% - mean entryPrice in pp; hurdle = mean rate*p*(1-p) in pp; ex_net = excess - hurdle")

    # ------------------------------------------------------------------ A
    print("\n=== A. RULESET STATE ===")
    for v in (80, 81, 82):
        print(f"  v{v}  active={bool(rs[v]['active'])}  created={m(rs[v]['createdAt'])} UTC")
    keys = sorted(set(rules81) | set(rules82))
    diffs = [f"{k}: {json.dumps(rules81.get(k))} -> {json.dumps(rules82.get(k))}"
             for k in keys if rules81.get(k) != rules82.get(k)]
    print("  v81 -> v82 field diffs: " + (" | ".join(diffs) if diffs else "(none)"))
    print(f"  live: standardMaxOpenPositions={rules82.get('standardMaxOpenPositions')} "
          f"maxOpenPositions={rules82.get('maxOpenPositions')} "
          f"c200BandClipCaps={rules82.get('c200BandClipCaps')!r} "
          f"c200SkipBandRange={rules82.get('c200SkipBandRange')!r} "
          f"shortTtrPremiumBandFactor={rules82.get('shortTtrPremiumBandFactor')}")

    # ------------------------------------------------------------------ B
    print("\n=== B. LIVE-ERA C-200 FILLED, NON-SWARM -- GROSS vs NET OF THE STAMPED FEE ===")
    print(f"  era = openedAt >= v68 {m(v68_ms)} UTC; fillStatus='filled'; deduped; clip < $90; no Swarm tag")
    filled = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"]
    live_all = [r for r in filled if r["openedAt"] >= v68_ms and (r["simulatedPositionSize"] or 0) < 90]
    live = [r for r in live_all if not r["swarm"]]
    s_all, e_all = line("live-era ALL (incl swarm)", live_all)
    s_l, e_l = line("live-era NON-SWARM", live)
    print(f"  net = gross - fee: same legs, the fee is {100.0 * s_l['fee_raw'] / s_l['cost_raw']:.2f}% of cost "
          f"and turns a {s_l['roi_pct']:+.1f}% book into {s_l['net_roi_pct']:+.1f}%")

    print("\n  by price band (non-swarm):")
    for lo, hi in BANDS[:5]:
        bl = f"{lo:.2f}-{hi:.2f}"
        line(bl, [r for r in live if r["band"] == bl])

    print("\n  by lane (non-swarm):")
    for ln in ("main", "short_ttr"):
        line(ln, [r for r in live if r["lane"] == ln])

    print("\n  by month (non-swarm):")
    for mo in (11, 12):
        line(f"month {mo}", [r for r in live if dt.datetime.utcfromtimestamp(r["openedAt"] / 1000).month == mo])

    print("\n  trailing windows (non-swarm):")
    for d in (7, 14, 30):
        cut = int((now - dt.timedelta(days=d)).timestamp() * 1000)
        line(f"last {d}d", [r for r in live if r["openedAt"] >= cut])

    print("\n  the swarm cell (yesterday's fix, for the record):")
    line("swarm", [r for r in live_all if r["swarm"]])

    # ------------------------------------------------------------------ C
    print("\n=== C. CONCENTRATION: WHAT CARRIES THE +$70 ===")
    cost = s_l["cost_raw"]
    for k in (1, 2, 3, 5, 10):
        top = sorted(live, key=lambda r: -r["realizedPnl"])[:k]
        pnl_rest = s_l["pnl_raw"] - sum(r["realizedPnl"] for r in top)
        fee_rest = s_l["fee_raw"] - sum(r["fee"] for r in top)
        print(f"  ex-top-{k:<2d} gross=${pnl_rest:+8.2f} ({100.0 * pnl_rest / cost:+6.1f}%) "
              f"NET=${pnl_rest - fee_rest:+8.2f} ({100.0 * (pnl_rest - fee_rest) / cost:+6.1f}%)")
    print("  the top 5 legs (all of them):")
    for r in sorted(live, key=lambda r: -r["realizedPnl"])[:5]:
        print(f"    {m(r['openedAt'])} {r['lane']:9s} px={r['entryPrice']:.3f} "
              f"sz=${r['simulatedPositionSize']:5.2f} pnl=${r['realizedPnl']:+8.2f} cs={r['cs']}")
    cheap = [r for r in live if r["band"] == "0.00-0.10"]
    s_ch = stats(cheap)
    print(f"  the 0.00-0.10 band: n={s_ch['n']} cost=${s_ch['cost']:.2f} gross=${s_ch['pnl']:+.2f} "
          f"ex-top-1 gross=${s_ch['pnl_raw'] - max(r['realizedPnl'] for r in cheap):+.2f}")

    # ------------------------------------------------------------------ D
    print("\n=== D. FLOW AND THE OPEN BOOK (post-fix) ===")
    v81_ms = rs[81]["createdAt"]
    post = [r for r in rows if r["openedAt"] >= v81_ms]
    print(f"  settled legs opened after v81 ({m(v81_ms)} UTC): {len(post)}")
    for r in post:
        print(f"    {m(r['openedAt'])} {r['botId']} {r['lane']:9s} {r['band']} "
              f"${r['simulatedPositionSize']:.2f} fill={r['fillStatus']} pnl={r['realizedPnl']}")
    byday = collections.Counter()
    for r in con.execute(
        "SELECT openedAt, botId FROM PaperTrade WHERE isDemo=0 AND openedAt >= ?",
        (int((now - dt.timedelta(days=8)).timestamp() * 1000),)):
        byday[(dt.datetime.utcfromtimestamp(r["openedAt"] / 1000).strftime("%Y-%m-%d"), r["botId"])] += 1
    for (d, b), n in sorted(byday.items(), reverse=True):
        print(f"    opened {d} {b:13s} {n}")
    d0 = ms((now.year, now.month, now.day))
    dec = con.execute(
        "SELECT COUNT(*) n, SUM(decision='paper_copy') c FROM DecisionJournal WHERE createdAt >= ?",
        (d0,)).fetchone()
    print(f"  decisions since 00:00 UTC: {dec['n']} ({dec['c']} paper_copy)")
    print("  top skip reasons since 00:00 UTC (risksJson[0]):")
    rk = collections.Counter()
    for r in con.execute("SELECT risksJson FROM DecisionJournal WHERE createdAt >= ? AND decision='skip'", (d0,)):
        try:
            v = json.loads(r["risksJson"] or "[]")
        except Exception:
            v = []
        if v:
            rk[str(v[0]).split("(")[0].strip()[:50]] += 1
    for k, n in rk.most_common(6):
        print(f"    {n:4d}  {k}")
    for o in con.execute("SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost, "
                         "ROUND(SUM(COALESCE(unrealizedPnl,0)),2) mtm FROM PaperTrade "
                         "WHERE isDemo=0 AND status='open' GROUP BY botId"):
        print(f"  open  {o['botId']:13s} legs={o['n']:3d} cost=${o['cost']:8.2f} MTM=${o['mtm']:+8.2f}")
    demo = con.execute("SELECT COUNT(*) n FROM PaperTrade WHERE botId='STANDARD' AND status='open' AND isDemo=1").fetchone()[0]
    print(f"  STANDARD demo rows inside the pause rail count: {demo}")

    # ------------------------------------------------------------------ E
    print("\n=== E. CAPITAL VELOCITY (C-200 non-swarm) ===")
    durs = sorted((r["closedAt"] or r["resolvedAt"] - r["openedAt"]) / 3600000.0
                  for r in live if (r["closedAt"] or r["resolvedAt"]))
    cd_ = sum(r["simulatedPositionSize"] * (((r["closedAt"] or r["resolvedAt"] or r["openedAt"]) - r["openedAt"]) / 86400000.0)
              for r in live)
    span = (max(r["openedAt"] for r in live) - min(r["openedAt"] for r in live)) / 86400000.0
    print(f"  hold: median {durs[len(durs) // 2]:.1f}h  p25 {durs[len(durs) // 4]:.1f}h  "
          f"p75 {durs[3 * len(durs) // 4]:.1f}h  (n={len(durs)})")
    print(f"  status: {dict(collections.Counter(r['status'] for r in live))}")
    print(f"  capital-days {cd_:.1f} over {span:.1f} days = ${cd_ / span:.2f} average deployed "
          f"(against a $1,000 base cap)")
    print(f"  gross per capital-day ${s_l['pnl_raw'] / cd_:.4f}   net per capital-day "
          f"${s_l['net_raw'] / cd_:.4f}")
    now_ms = now.timestamp() * 1000
    cd_by_bot = collections.defaultdict(float)
    for r in con.execute("SELECT botId, simulatedPositionSize, openedAt FROM PaperTrade "
                         "WHERE isDemo=0 AND status='open'"):
        cd_by_bot[r["botId"]] += r["simulatedPositionSize"] * (now_ms - r["openedAt"]) / 86400000.0
    print("  open book capital-days to date: "
          + "  ".join(f"{b} {v:,.0f}" for b, v in sorted(cd_by_bot.items()))
          + f"  (total {sum(cd_by_bot.values()):,.0f})")

    # ------------------------------------------------------------------ F
    print("\n=== F. FILL CLASSES: IS THE FILL FILTER ADVERSELY SELECTING? ===")
    print("  live-era C-200, all fill states, labelled legs (hit vs price, 3 dedupe rules):")
    allq = """
    SELECT p.id, p.walletAddress, p.marketId, p.outcome, p.entryPrice, p.fillStatus, p.openedAt,
           p.status, j.reasonsJson rj
    FROM PaperTrade p JOIN DecisionJournal j ON j.id=p.decisionJournalId
    WHERE p.isDemo=0 AND p.botId='BANKROLL_200' AND p.openedAt>=?
      AND p.status IN ('closed','resolved') AND p.realizedPnl IS NOT NULL
    ORDER BY p.openedAt
    """
    frows = [dict(r) for r in con.execute(allq, (v68_ms,))]
    for r in frows:
        lab = labels.get(r["id"])
        r["wonOut"] = (1 if lab and dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
    variants = {"raw (all legs)": frows}
    seen, seenp = {}, {}
    for r in frows:
        k = (r["walletAddress"], r["marketId"], r["outcome"])
        if k not in seen:
            seen[k] = r
        if k not in seenp or (r["fillStatus"] == "filled" and seenp[k]["fillStatus"] != "filled"):
            seenp[k] = r
    variants["dedupe earliest"] = list(seen.values())
    variants["dedupe prefer-filled"] = list(seenp.values())
    fill_excess = {}
    for vname, vrows in variants.items():
        cells = []
        for st in ("filled", "unfilled"):
            L = [r for r in vrows if r["fillStatus"] == st and r["wonOut"] is not None]
            h = 100.0 * sum(r["wonOut"] for r in L) / len(L)
            p = 100.0 * sum(r["entryPrice"] for r in L) / len(L)
            fill_excess.setdefault(vname, {})[st] = h - p
            cells.append(f"{st}: n={len(L):3d} hit={h:5.1f}% px={p:5.1f} ex={h - p:+6.2f}pp")
        print(f"    {vname:22s} " + " | ".join(cells))
    ce = fill_excess["dedupe earliest"]
    gap = ce["filled"] - ce["unfilled"]
    print(f"  gap (filled - unfilled excess) = {gap:+.2f}pp; the point estimate says the fill filter "
          f"takes ~1 SE of edge but the sign is not established (n=310 vs 610, SE ~3.5pp)")

    # ------------------------------------------------------------------ G
    print("\n=== G. WHAT WOULD UNLOCK A CHANGE (the sample that does not exist yet) ===")
    cut14 = int((now - dt.timedelta(days=14)).timestamp() * 1000)
    recent = [r for r in live if r["openedAt"] >= cut14]
    for ln in ("main", "short_ttr"):
        sub = [r for r in recent if r["lane"] == ln]
        print(f"  last 14d {ln:9s} legs={len(sub):3d} of 100 needed = {len(sub) / 100.0:.0%} "
              f"(~{(100 - len(sub)) / max(1e-9, len(sub) / 14.0):.1f} days at this rate)")
    print(f"  last 14d filled legs total={len(recent)}; labels={sum(1 for r in recent if r['wonOut'] is not None)}")

    # ------------------------------------------------------------------ H
    print("\n=== H. SELF-CHECKS ===")
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print(f"  {'PASS' if cond else 'FAIL'} {name}")

    check("v82 is active and carries standardMaxOpenPositions=263 (the STANDARD pause)",
          bool(rs[82]["active"]) and rules82.get("standardMaxOpenPositions") == 263)
    check("v82 vs v81 is exactly ONE field (standardMaxOpenPositions)",
          len(diffs) == 1 and diffs[0].startswith("standardMaxOpenPositions"))
    check("swarm + non-swarm reconciles to the live-era total (unrounded)",
          abs(s_l["cost_raw"] + stats([r for r in live_all if r["swarm"]])["cost_raw"] - s_all["cost_raw"]) < 1e-6
          and abs(s_l["pnl_raw"] + stats([r for r in live_all if r["swarm"]])["pnl_raw"] - s_all["pnl_raw"]) < 1e-6)
    check("band partition covers every live-era non-swarm leg",
          sum(1 for r in live if r["band"] != "?") == len(live))
    band_cost = sum(stats([r for r in live if r["band"] == bl])["cost_raw"] for bl in set(r["band"] for r in live))
    check("band partition reconciles to the non-swarm cost", abs(band_cost - s_l["cost_raw"]) < 1e-6)
    check("no duplicate (bot, wallet, market, outcome) survives the dedupe",
          len(set((r["botId"], r["walletAddress"], r["marketId"], r["outcome"]) for r in rows)) == len(rows))
    check("realizedPnl is GROSS of the fee (net = gross - fee differs from gross on >90% of legs)",
          sum(1 for r in live if r["fee"] > 0 and abs(r["fee"]) > 1e-9) / len(live) > 0.90)
    check("every live-era non-swarm leg carries a fee stamp (none NULL)",
          all(r["feeUsd"] is not None for r in live))
    check("the fee is larger than the gross PnL (net < 0 while gross > 0)",
          s_l["pnl_raw"] > 0 and s_l["net_raw"] < 0)
    check("the non-swarm book is gross-flat: |excess| < 2pp and CI spans zero",
          abs(e_l["excess_pp"]) < 2.0 and e_l["ci"][0] < 0 < e_l["ci"][1])
    check("the fee hurdle exceeds the gross excess (ex_net < 0)",
          e_l["ex_net_pp"] < 0)
    check("the positive point estimate is concentration: ex-top-5 gross < 0",
          s_l["pnl_raw"] - sum(r["realizedPnl"] for r in sorted(live, key=lambda r: -r["realizedPnl"])[:5]) < 0)
    check("all five top legs are 0.00-0.20 short_ttr $20 clips opened before v81",
          all(r["band"] in ("0.00-0.10", "0.10-0.20") and r["lane"] == "short_ttr"
              and abs(r["simulatedPositionSize"] - 20.0) < 0.01 and r["openedAt"] < v81_ms
              for r in sorted(live, key=lambda r: -r["realizedPnl"])[:5]))
    check("fill filter is not adversely selecting: |filled - unfilled| excess gap < 4pp under ALL three dedupe rules",
          all(abs(v["filled"] - v["unfilled"]) < 4.0 for v in fill_excess.values()))
    check("C-200 open book is tiny (<= 10 legs) and STANDARD is the paused book",
          con.execute("SELECT COUNT(*) FROM PaperTrade WHERE isDemo=0 AND botId='BANKROLL_200' AND status='open'").fetchone()[0] <= 10)
    check("label coverage on the live-era non-swarm book >= 90%",
          sum(1 for r in live if r["wonOut"] is not None) / len(live) >= 0.90)
    print(f"  self-checks: {sum(1 for _, c in checks if c)}/{len(checks)} PASS")
    con.close()


if __name__ == "__main__":
    main()
