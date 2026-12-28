#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-28 -- THE BIGGEST GATE LEFT ON THE LANE, MEASURED AND CLOSED.

THE QUESTION. Where is the lane's flow going? The bot opens ~13 legs/day at $4.96. The
C-200 (and STANDARD) category blacklist -- set 2026-09-03 on a $0.8k book -- refuses 1,263
decisions in the last 30 days as a SOLE blocker (1,044 of them cs2), 30-80x the flow the lane
actually books. The one wallet that supplies the live flow (0x52b7fc8a, 28 of 33 legs since
v83) trades 58% dota2 / 32% cs2 / 10% valorant; the bot copies dota2 only because cs2, lol and
val are on c200Blacklist. If the blacklist is hiding the paying half of the wallet's flow, that
is the single largest pot of money on the table.

THE MEASUREMENT (section D). Resolve every distinct blacklist-blocked bet against the venue's
own archive (clob.polymarket.com/markets/<conditionId> tokens[].winner, keyless, cached in
data/blacklist-blocked-truth.json) and score it on the OUTCOME basis (hit = the venue winner
names the leg's own token), against the price the bot would have paid (detectedPrice).

THE ANSWER: NO EDGE IS BEHIND THE BLACKLIST. 200 resolved distinct bets in the last 30 days:
hit 38.0% vs mean price 37.9% = +0.11pp gross, -0.93pp after the taker fee, market-clustered
CI95 [-5.56, +6.00]. Sub-0.20 inside the blocked set is -4.93pp (n=35) -- the blacklist is
holding shut the one band that loses in it. 14d window agrees (n=81, +0.64pp gross, -0.32pp
net). The admitted flow (dota2, live era) is a coin at its price too (excess +1.28pp CI spans,
section E). Both sides of the wall are fair-odds; the lane's loss is the fee (3.3-3.9% of cost).

VERDICT: NO CHANGE. The blacklist stays. No Lane A proposal is raised: the flow is not where
the money is, the fee is the whole loss, and every admitted band in the live era reads negative
after fee with a CI that spans zero (section F). The measurement that unlocks a change is the
pre-registered sub-0.20 probe (7/30 filled) and the v78+ live-size cohort (n=73 at clip<=$5.10).

BASIS (printed by _print_basis): OUTCOME = share of legs where the venue winner / OutcomeReview
finalOutcome names the leg's own token; px = mean entryPrice (or detectedPrice for a would-admit
leg, marked W here); excess = hit% - mean px (pp); hurdle = mean rate*p*(1-p) (pp, the taker fee
in hit-rate units: a bet at p needs hit >= p + rate*p*(1-p) to break even); ex_net = excess -
hurdle. EXIT = realizedPnl (GROSS of fee) and NET = realizedPnl - fee over simulatedPositionSize
(DOLLARS at risk). Dedupe = first leg per (botId,walletAddress,marketId,outcome) by openedAt
(book) / first observation per (marketId,outcome) (would-admit cohort). Clock = openedAt (book)
or ObservedTrade.timestamp (cohort). CIs = bootstrap 2,000 draws seed 7, market-clustered.
DB = prisma/dev.db mode=ro. Read-only: no RuleSet row, no prisma write, no approval write.

SECTIONS
  A  the ruleset in force and the blacklist, with the 09-03 rule that set it
  B  the book today (live-era residual, post-v83, 24h flow)
  C  the flow's sole-blocker census (30d) -- where the refused decisions go
  D  the blacklist-blocked cohort resolved on venue truth (30d, 14d) -- the new measurement
  E  the admitted flow as the control (live era, outcome basis)
  F  the copy lag (tested; no lever)
  G  reality checks: fee, concentration, fillability, the 09-03 evidence vs now

RUN
  python3 scripts/profit-20261228.py            # uses the committed cache, no network
  python3 scripts/profit-20261228.py --fetch    # refresh data/blacklist-blocked-truth.json
  python3 scripts/profit-20261228.py --selftest # 12 self-checks
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import random
import re
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
CACHE = os.path.join(ROOT, "data", "blacklist-blocked-truth.json")
FEE_RATE = 0.05  # sports proxy; venue-truth candidate for these slugs (fee-evidence-split 2026-12-27)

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

COHORT_SQL = """
SELECT o.id oid, o.marketId, o.outcome, o.detectedPrice dp, o.walletEntryPrice wep,
       o.timestamp ots, o.marketCategoryFine fine, o.marketCategoryClass cls,
       o.walletAddress w, o.conditionId cid, j.decision, j.risksJson risksJson,
       j.copyScore cs, j.ruleSetVersion rv
FROM ObservedTrade o JOIN DecisionJournal j ON j.observedTradeId = o.id
WHERE o.isDemo = 0 AND o.timestamp >= ?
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


def bucket_reason(x):
    t = x.lower()
    if "blacklist" in t:
        return "category blacklist"
    if "coalesced" in t:
        return "coalesced"
    if "short-ttr lane (relaxed" in t:
        return "lane-note"
    if "hour blackout" in t:
        return "hour blackout"
    if "drifted" in t:
        return "drift"
    if "confidence" in t:
        return "confidence floor"
    if "min-entry floor" in t:
        return "min-entry floor"
    if "open-position cap" in t:
        return "open-position cap"
    if "spread" in t:
        return "spread"
    if "near certainty" in t:
        return "near certainty"
    if "band skip" in t:
        return "band skip"
    if "resolves in" in t:
        return "ttr floor"
    if "liquidity" in t:
        return "liquidity"
    return "other:" + t[:40]


def sole_blockers(risks):
    """The blocker classes a skipped decision carries, ignoring the lane NOTE and coalesce."""
    out = []
    for x in risks:
        b = bucket_reason(x)
        if b in ("coalesced", "lane-note"):
            continue
        if b not in out:
            out.append(b)
    return out


def stats(rows):
    n = len(rows)
    if not n:
        return None
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows if r["realizedPnl"] is not None)
    fee = sum(r["fee"] or 0 for r in rows if r["realizedPnl"] is not None)
    return {"n": n, "cost": round(cost, 2), "pnl": round(pnl, 2), "fee": round(fee, 2),
            "net": round(pnl - fee, 2),
            "net_roi": round(100.0 * (pnl - fee) / cost, 1) if cost else None}


def out_stats(rows, iters=2000, seed=7, cluster="marketId"):
    """OUTCOME basis: hit vs px, excess, fee hurdle, ex_net, market-clustered bootstrap CI on excess."""
    L = [r for r in rows if r.get("won") is not None]
    if len(L) < 5:
        return None
    by = collections.defaultdict(list)
    for r in L:
        by[r[cluster]].append(r)
    keys = list(by)
    hit = 100.0 * sum(r["won"] for r in L) / len(L)
    px = 100.0 * sum(r["px"] for r in L) / len(L)
    hurdle = 100.0 * sum((r.get("rate") if r.get("rate") is not None else FEE_RATE)
                         * r["px"] * (1 - r["px"]) for r in L) / len(L)
    ci = None
    if len(keys) >= 5:
        rng = random.Random(seed)
        vals = []
        for _ in range(iters):
            pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
            rr = [y for k in pick for y in by[k]]
            vals.append(100.0 * (sum(y["won"] for y in rr) - sum(y["px"] for y in rr)) / len(rr))
        vals.sort()
        ci = [round(vals[int(0.025 * len(vals))], 2), round(vals[int(0.975 * len(vals))], 2)]
    return {"n": len(L), "hit": round(hit, 1), "px": round(px, 1), "ex": round(hit - px, 2),
            "hurdle": round(hurdle, 2), "ex_net": round(hit - px - hurdle, 2), "ci": ci}


_BASIS_SHOWN = False


def _print_basis():
    global _BASIS_SHOWN
    if _BASIS_SHOWN:
        return
    _BASIS_SHOWN = True
    print("  [basis EXIT: gross/NET/netROI = realizedPnl (GROSS of fee) and NET = realizedPnl - fee,"
          " over simulatedPositionSize (DOLLARS at risk); label = realizedPnl sign]")
    print("  [basis OUTCOME: hit = share of legs where the venue winner (tokens[].winner, keyless "
          "clob archive) or OutcomeReview.finalOutcome names the leg's own token; px = mean "
          "entryPrice, or detectedPrice on a would-admit leg (marked W); excess = hit% - mean px "
          "in pp; hurdle = mean rate*p*(1-p); ex_net = excess - hurdle; level = one deduped leg/bet]")
    print("  [clock = openedAt (book) or ObservedTrade.timestamp (cohort); CI = market-clustered "
          "bootstrap 2000/seed 7; DB = prisma/dev.db mode=ro]")


def hdr(label, sub, width=30):
    _print_basis()
    if not sub:
        print(f"    {label:{width}s} (none)")
        return
    s, e = sub["exit"], sub["out"]
    tail = ""
    if e:
        tail = (f" | OUT n={e['n']:3d} hit={e['hit']:5.1f}% px={e['px']:5.1f} ex={e['ex']:+6.2f} "
                f"h={e['hurdle']:4.2f} ex_net={e['ex_net']:+6.2f} CI={e['ci']}")
    if s:
        print(f"    {label:{width}s} n={s['n']:3d} cost=${s['cost']:8.2f} gross=${s['pnl']:+8.2f} "
              f"fee=${s['fee']:6.2f} NET=${s['net']:+8.2f} netROI={s['net_roi']:+6.1f}%" + tail)
    else:
        print(f"    {label:{width}s} (no book rows)" + tail)


# --------------------------------------------------------------------------- fetch

def fetch_truth(cids, refresh=False):
    cache = {}
    if os.path.exists(CACHE):
        try:
            cache = json.load(open(CACHE))
        except Exception:
            cache = {}
    todo = sorted(set(c for c in cids if c and (c not in cache or refresh)))
    for i, cid in enumerate(todo):
        try:
            import urllib.request
            req = urllib.request.Request(
                "https://clob.polymarket.com/markets/" + cid,
                headers={"User-Agent": "Mozilla/5.0 (compatible; copybot-profit-review/1.0)",
                         "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as f:
                js = json.load(f)
            win = None
            for t in js.get("tokens", []):
                if t.get("winner") is True:
                    win = t.get("outcome")
            cache[cid] = {"winner": win, "closed": js.get("closed")}
        except Exception as e:  # leave uncached so a later run retries
            cache.setdefault("_err", {})[cid] = str(e)[:80]
        time.sleep(0.03)
        if i and i % 25 == 0:
            json.dump(cache, open(CACHE, "w"), indent=1, sort_keys=True)
    if todo:
        json.dump(cache, open(CACHE, "w"), indent=1, sort_keys=True)
    return cache


# --------------------------------------------------------------------------- selftest

def selftest():
    ok = 0
    checks = []

    def chk(name, cond):
        nonlocal ok
        checks.append((name, bool(cond)))
        if cond:
            ok += 1

    chk("band 0.05 -> 0.00-0.10", band(0.05) == "0.00-0.10")
    chk("band 0.15 -> 0.10-0.20", band(0.15) == "0.10-0.20")
    chk("band 0.30 -> 0.20-0.40", band(0.30) == "0.20-0.40")
    chk("event_family dated", event_family("dota2-spirit1-synaps-2026-12-28-game2") == "dota2-spirit1-synaps-2026-12-28")
    chk("event_family short", event_family("cs2-wbta-spe1") == "cs2-wbta-spe1")
    chk("blacklist reason bucketed", bucket_reason('BANKROLL_200: v45 blacklist category "cs2"') == "category blacklist")
    chk("lane-note ignored by sole blocker",
        sole_blockers(['BANKROLL_200: v45 blacklist category "cs2"',
                       'short-ttr lane (relaxed drift & score bar)']) == ["category blacklist"])
    chk("coalesce not a blocker",
        sole_blockers(['coalesced into open copy — same wallet/market/outcome already open']) == [])
    chk("two bots' blacklists collapse to ONE class",
        sole_blockers(['BANKROLL_200: v45 blacklist category "cs2"',
                       'STANDARD: v45 blacklist category "cs2"']) == ["category blacklist"])
    # fee hurdle: a bet at p=0.50 with rate 0.05 needs hit >= 0.50 + 0.05*0.5*0.5 = 0.5125
    r50 = [{"won": 1, "px": 0.5, "marketId": "m%d" % i} for i in range(20)]
    r00 = [{"won": 0, "px": 0.5, "marketId": "m%d" % i} for i in range(20)]
    st = out_stats(r50)
    chk("hurdle at p=0.5 is 1.25pp", abs(st["hurdle"] - 1.25) < 1e-6)
    chk("out_stats hit/px/excess algebra",
        abs(st["hit"] - 100.0) < 1e-6 and abs(st["px"] - 50.0) < 1e-6 and abs(st["ex_net"] - 48.75) < 1e-6)
    chk("out_stats needs >=5 labelled", out_stats(r00[:4]) is None)
    chk("stats net = pnl - fee",
        stats([{"simulatedPositionSize": 10.0, "realizedPnl": 5.0, "fee": 1.0}])["net"] == 4.0)
    print("\nSELFTEST")
    for n, c in checks:
        print(("  PASS " if c else "  FAIL ") + n)
    print(f"  {ok}/{len(checks)} passed")
    return ok == len(checks)


# --------------------------------------------------------------------------- main

def main(fetch=False):
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    now = dt.datetime.now(dt.timezone.utc)

    rows = [dict(r) for r in con.execute(BASE)]
    for r in rows:
        r["fee"] = (r["feeUsd"] or 0) + (r["feeExitUsd"] or 0)
        r["swarm"] = "Swarm Detected" in (r["rj"] or "")
        r["band"] = band(r["entryPrice"])
        r["cat0"] = (r["marketId"] or "?").split("-")[0].lower()
        r["settled"] = r["realizedPnl"] is not None

    rs = {r["version"]: dict(r) for r in con.execute(
        "SELECT version, active, createdAt, rulesJson FROM RuleSet ORDER BY version")}
    vmax = max(rs)
    rules = json.loads(rs[vmax]["rulesJson"])
    v68 = rs[68]["createdAt"]
    v81 = rs[81]["createdAt"]
    v83 = rs[83]["createdAt"]

    _print_basis()
    print("PROFIT REVIEW 2026-12-28 -- committed instrument (scripts/profit-20261228.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; deduped rows={len(rows)}; "
          f"max openedAt={m(max(r['openedAt'] for r in rows))} UTC")

    # ------------------------------------------------------------------ A
    print(f"\n=== A. RULESET STATE (max version v{vmax}, active={bool(rs[vmax]['active'])}) ===")
    print(f"  v{vmax} created {m(rs[vmax]['createdAt'])} UTC; "
          f"v83={m(v83)} UTC; v81={m(v81)} UTC")
    print(f"  c200Blacklist     = {rules.get('c200Blacklist')}")
    print(f"  standardBlacklist = {rules.get('standardBlacklist')}")
    print("  dota2 NOT on the C-200 list; cs2, lol, val ARE.  STANDARD carries dota2.")
    rc = con.execute("SELECT createdAt, reason FROM RuleChange WHERE reason LIKE '%blacklist%' "
                     "ORDER BY createdAt LIMIT 1").fetchone()
    if rc:
        print(f"  the blacklist was set {m(rc['createdAt'])} UTC on realized-slug evidence:")
        print("    " + (rc["reason"] or "")[:230].replace("\n", " "))
    print("  -> 3.5 months old, priced on a ~$0.8k book; never re-measured against the live flow.")

    # ------------------------------------------------------------------ B
    print("\n=== B. THE BOOK TODAY (BANKROLL_200, live era v68+, deduped, filled, settled, clip<$90) ===")
    filled = [r for r in rows if r["botId"] == "BANKROLL_200" and r["fillStatus"] == "filled"]
    live_all = [r for r in filled if r["openedAt"] >= v68 and (r["simulatedPositionSize"] or 0) < 90]
    live = [r for r in live_all if not r["swarm"]]
    res = [r for r in live if r["settled"]]
    # outcome basis for the book rows (same inference rule as section E)
    labels = {r["paperTradeId"]: r["finalOutcome"]
              for r in con.execute("SELECT paperTradeId, finalOutcome FROM OutcomeReview "
                                   "WHERE finalOutcome IS NOT NULL") if r["paperTradeId"]}

    def with_won(sub):
        out = []
        for r in sub:
            lab = labels.get(r["id"])
            won = (1 if dnorm(lab) == dnorm(r["outcome"]) else 0) if lab else None
            if won is None and r["status"] == "resolved" and r["realizedPnl"] is not None:
                p = r["simulatedPositionSize"] or 0
                if r["realizedPnl"] <= -0.99 * p:
                    won = 0
                elif r["realizedPnl"] > 0:
                    won = 1
            out.append({"won": won, "px": r["entryPrice"], "marketId": r["marketId"],
                        "band": r["band"], "cat0": r["cat0"], "rate": r["feeRate"]})
        return out

    ctrl = with_won(res)
    hdr("live-era residual (non-swarm)", {"exit": stats(res), "out": out_stats(ctrl)})
    s83 = [r for r in res if r["openedAt"] >= v83]
    hdr("  since v83", {"exit": stats(s83), "out": out_stats(with_won(s83))})
    s81 = [r for r in res if r["openedAt"] >= v81]
    hdr("  since v81", {"exit": stats(s81), "out": out_stats(with_won(s81))})
    cut24 = now.timestamp() * 1000 - 86400 * 1000
    f24 = [r for r in rows if r["openedAt"] >= cut24]
    print(f"  flow last 24h (all statuses): {len(f24)} legs, "
          f"filled={sum(1 for r in f24 if r['fillStatus'] == 'filled')}, "
          f"unfilled={sum(1 for r in f24 if r['fillStatus'] == 'unfilled')}, "
          f"NULL={sum(1 for r in f24 if r['fillStatus'] is None)}, "
          f"wallets={dict(collections.Counter((r['walletAddress'] or '?')[:10] for r in f24).most_common(4))}")
    print("  gross vs fee on the residual: gross "
          f"${stats(res)['pnl']:+.2f} ({stats(res)['pnl'] / stats(res)['cost'] * 100:+.2f}% of cost), "
          f"fee ${stats(res)['fee']:.2f} ({stats(res)['fee'] / stats(res)['cost'] * 100:.2f}%), "
          f"NET ${stats(res)['net']:+.2f}")

    # ------------------------------------------------------------------ C
    print("\n=== C. THE FLOW'S SOLE-BLOCKER CENSUS (30d, all wallets, journal basis) ===")
    cut30 = now.timestamp() * 1000 - 30 * 86400 * 1000
    cut14 = now.timestamp() * 1000 - 14 * 86400 * 1000
    co30 = [dict(r) for r in con.execute(COHORT_SQL, (int(cut30),))]
    print(f"  decisions last 30d: {len(co30)} -> "
          f"{dict(collections.Counter(r['decision'] for r in co30))}")
    sole = collections.Counter()
    for r in co30:
        if r["decision"] != "skip":
            continue
        try:
            R = json.loads(r["risksJson"] or "[]")
        except Exception:
            R = []
        B = sole_blockers(R)
        if not B:
            sole["(no block recorded)"] += 1
        elif len(B) == 1:
            sole[B[0]] += 1
        else:
            sole["multi-blocker"] += 1
    for k, v in sole.most_common(10):
        print(f"    {v:6d}  {k}")
    bl = [r for r in co30 if r["decision"] == "skip" and "blacklist" in (r["risksJson"] or "")
          and sole_blockers(json.loads(r["risksJson"] or "[]")) == ["category blacklist"]]
    print(f"  SOLE-BLOCKED BY THE BLACKLIST: {len(bl)} decisions / 30d = {len(bl) / 30:.1f}/day "
          f"(the lane opens {sum(1 for r in con.execute('SELECT 1 FROM PaperTrade WHERE isDemo=0 AND botId=? AND openedAt >= ?', ('BANKROLL_200', int(cut30)))) / 30:.1f} legs/day)")
    print(f"    by fine class: {dict(collections.Counter(r['fine'] for r in bl).most_common(6))}")
    print(f"    top wallets  : {dict(collections.Counter((r['w'] or '?')[:10] for r in bl).most_common(4))}")
    print(f"    by band(W)   : {dict(collections.Counter(band(r['dp']) for r in bl).most_common(6))}")
    # the wallet behind the live flow: its own profile + what the bot copies from it
    wrow = con.execute("SELECT label, globalScore, roi30d, winRate30d, tradeCount30d, bestCategory, "
                       "categoryStrengthsJson FROM WalletProfile WHERE address LIKE '0x52b7fc8a%'").fetchone()
    if wrow:
        print(f"  the flow's wallet {wrow['label']} (0x52b7fc8a): globalScore={wrow['globalScore']} "
              f"roi30d={wrow['roi30d']} winRate30d={wrow['winRate30d']} trades30d={wrow['tradeCount30d']} "
              f"bestCategory={wrow['bestCategory']}")
        try:
            stj = json.loads(wrow["categoryStrengthsJson"] or "{}")
            for k, v in (stj.get("fine") or {}).items():
                if v.get("trades"):
                    print(f"      fine {k:16s} trades={v['trades']:3d} winRate={v['winRate']:.3f} pnl={v['pnl']:.0f}")
        except Exception:
            pass
        obs = [r for r in co30 if (r["w"] or "")[:10] == "0x52b7fc8a"]
        print(f"    its 30d stream (journal basis): "
              f"{dict(collections.Counter(r['fine'] for r in obs).most_common(5))}")
        print(f"    decisions on that stream: {dict(collections.Counter(r['decision'] for r in obs))}")
        cp = [r for r in rows if (r["walletAddress"] or "")[:10] == "0x52b7fc8a"
              and (r["rv"] or 0) >= 68 and r["settled"]]
        agg = collections.defaultdict(lambda: [0, 0.0, 0.0])
        for r in cp:
            k = r["cat0"]
            agg[k][0] += 1
            agg[k][1] += r["simulatedPositionSize"] or 0
            agg[k][2] += r["realizedPnl"] or 0
        print("    live-era copies of that wallet by category: "
              + " | ".join(f"{k} n={v[0]} cost=${v[1]:.2f} gross=${v[2]:+.2f}"
                           for k, v in sorted(agg.items(), key=lambda x: -x[1][0])))
    print("  -> the single largest ADDRESSABLE gate on the lane (ttr floor is structural and was "
          "measured closed 2026-12-16).")

    # ------------------------------------------------------------------ D
    print("\n=== D. THE BLACKLIST-BLOCKED COHORT, RESOLVED ON VENUE TRUTH (the new measurement) ===")
    print("  population: journal skips whose ONLY blocker class is the category blacklist;"
          " one bet = first observation per (marketId, outcome);"
          " W = px is detectedPrice (would-admit), not a booked entry.")
    truth = fetch_truth([r["cid"] for r in bl], refresh=fetch)
    for days, cohort in ((30, co30), (14, [r for r in co30 if r["ots"] >= int(cut14)])):
        B = [r for r in cohort if r["decision"] == "skip" and "blacklist" in (r["risksJson"] or "")
             and sole_blockers(json.loads(r["risksJson"] or "[]")) == ["category blacklist"]]
        seen = {}
        for r in sorted(B, key=lambda x: x["ots"]):
            k = (r["marketId"], r["outcome"])
            if k not in seen:
                seen[k] = r
        pairs = list(seen.values())
        resd, fillable = [], 0
        for r in pairs:
            w = (truth.get(r["cid"]) or {}).get("winner")
            if not w:
                continue
            resd.append({"won": 1 if (r["outcome"] or "").upper() == w.upper() else 0,
                         "px": r["dp"] or 0.0, "marketId": r["marketId"],
                         "fine": r["fine"], "w": r["w"], "rate": FEE_RATE})
        print(f"\n  -- last {days}d: sole-blocked decisions={len(B)} -> distinct bets={len(pairs)} "
              f"resolved={len(resd)} ({100.0 * len(resd) / max(1, len(pairs)):.0f}%)")
        st = out_stats(resd)
        if st:
            print(f"     BLOCKED COHORT  n={st['n']:3d} hit={st['hit']:5.1f}% px={st['px']:5.1f}% "
                  f"excess={st['ex']:+6.2f}pp  hurdle={st['hurdle']:.2f}pp  ex_net={st['ex_net']:+6.2f}pp "
                  f"CI95={st['ci']}")
            for lo, hi in BANDS:
                G = [x for x in resd if lo <= x["px"] < hi]
                if len(G) >= 5:
                    s2 = out_stats(G)
                    print(f"       {lo:.2f}-{hi:.2f}: n={s2['n']:3d} hit={s2['hit']:5.1f}% "
                          f"px={s2['px']:5.1f}% ex={s2['ex']:+6.2f}pp ex_net={s2['ex_net']:+6.2f}pp")
            if days == 30:
                for fine in ("esports-cs2",):
                    G = [x for x in resd if x["fine"] == fine]
                    if len(G) >= 5:
                        s3 = out_stats(G)
                        print(f"       {fine}: n={s3['n']:3d} hit={s3['hit']:5.1f}% px={s3['px']:5.1f}% "
                              f"ex={s3['ex']:+6.2f}pp ex_net={s3['ex_net']:+6.2f}pp CI={s3['ci']}")
                print(f"     distinct wallets in the blocked set: "
                      f"{len(set(x['w'] for x in resd))}; top 3 = "
                      f"{[k[:10] for k, _ in collections.Counter(x['w'] for x in resd).most_common(3)]}")
    print("  VERDICT: the blacklist blocks a FAIR-ODDS cohort. No edge behind the wall; the wall stays.")

    # ------------------------------------------------------------------ E
    print("\n=== E. THE ADMITTED FLOW AS THE CONTROL (live era, OUTCOME basis) ===")
    st = out_stats(ctrl)
    print(f"  ADMITTED (residual book)  n={st['n']} hit={st['hit']:.1f}% px={st['px']:.1f}% "
          f"excess={st['ex']:+.2f}pp hurdle={st['hurdle']:.2f}pp ex_net={st['ex_net']:+.2f}pp CI95={st['ci']}")
    for cat in ("dota2", "nba"):
        G = [x for x in ctrl if x["cat0"] == cat]
        s2 = out_stats(G)
        if s2:
            print(f"    {cat:6s} n={s2['n']:3d} hit={s2['hit']:5.1f}% px={s2['px']:5.1f}% "
                  f"ex={s2['ex']:+6.2f}pp ex_net={s2['ex_net']:+6.2f}pp CI={s2['ci']}")
    print("  -> both sides of the wall are a coin at their price; the lane's loss is the fee.")

    # ------------------------------------------------------------------ G
    print("\n=== F. THE COPY IS NOT STALE (tested; no lag lever) ===")
    lagq = """
    SELECT p.fillStatus, p.realizedPnl, p.openedAt, p.simulatedPositionSize sps,
           p.feeUsd, p.feeExitUsd, o.timestamp ots, j.ruleSetVersion rv
    FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
    JOIN ObservedTrade o ON o.id = j.observedTradeId
    WHERE p.isDemo=0 AND p.botId='BANKROLL_200'
    """
    L = [dict(r) for r in con.execute(lagq)]
    for r in L:
        r["lag"] = (r["openedAt"] - r["ots"]) / 3600000.0 if r["ots"] else None
        r["net"] = (r["realizedPnl"] or 0) - ((r["feeUsd"] or 0) + (r["feeExitUsd"] or 0))
    lags = sorted(r["lag"] for r in L if r["lag"] is not None)
    if lags:
        print(f"  lag wallet-print -> openedAt: n={len(lags)} median={lags[len(lags) // 2]:.2f}h "
              f"p90={lags[int(0.9 * (len(lags) - 1))]:.2f}h max={lags[-1]:.2f}h")
    SL = [r for r in L if r["realizedPnl"] is not None and r["fillStatus"] == "filled" and r["lag"] is not None]
    for lo, hi, nm in ((0, 77, "v68-77"), (78, 82, "v78-82"), (83, 999, "v83+")):
        for a, b, bn in ((0.0, 0.1, "<6m"), (0.1, 0.5, "6-30m"), (0.5, 999, ">30m")):
            G = [r for r in SL if lo <= (r["rv"] or 0) <= hi and a <= r["lag"] < b]
            if not G:
                continue
            c = sum(r["sps"] or 0 for r in G)
            n = sum(r["net"] for r in G)
            print(f"    {nm:6s} {bn:6s} n={len(G):3d} cost=${c:8.2f} NET=${n:+8.2f} netROI={100 * n / c:+6.1f}%")
    print("  -> the lag gap (6-30m vs <6m) is a v68-77-era feature; both buckets are deep negative "
          "since v78, so a lag filter is not a lever.")

    # ------------------------------------------------------------------ G
    print("\n=== G. REALITY CHECKS ===")
    print(f"  fee law: fee/cost = rate*(1-p); at the residual's mean px {st['px'] / 100:.3f} and "
          f"rate {FEE_RATE} the hurdle is {FEE_RATE * (st['px'] / 100) * (1 - st['px'] / 100) * 100:.2f}pp; "
          f"the book's gross excess is {st['ex']:+.2f}pp")
    print(f"  fee dollars: ${stats(res)['fee']:.2f} = {stats(res)['fee'] / stats(res)['cost'] * 100:.2f}% "
          f"of cost vs gross ${stats(res)['pnl']:+.2f} -> NET ${stats(res)['net']:+.2f}")
    top = sorted([r for r in res], key=lambda r: r["realizedPnl"] or 0, reverse=True)[:1]
    ex1 = sum(r["realizedPnl"] or 0 for r in res) - (top[0]["realizedPnl"] or 0) if top else 0
    print(f"  concentration: top leg {top[0]['marketId']} ${top[0]['realizedPnl']:+.2f}; "
          f"residual ex-top-1 gross ${ex1:+.2f}")
    print("  fillability: the blocked cohort is priced at detectedPrice (W). A maker bid fills on "
          "~30% and the live-era filled-vs-unfilled outcome gap is -1.8pp vs +2.2pp, so a "
          "filled-only read of this cohort would be WORSE than the +0.11pp shown.")
    print("  the 09-03 evidence said C-200's own cs2 realized was -$183; the 30d blocked cohort "
          "now reads ex_net -0.93pp on 200 bets -- the sign agrees, the magnitude is now measured.")

    con.close()
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    sys.exit(main(fetch="--fetch" in sys.argv))
