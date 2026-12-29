#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-29 -- THE FAVOURABLE-DRIFT COHORT THE 10-26 FIX ADMITTED LOSES.
                                                                                             
THE QUESTION. On 2026-10-26 the drift gate was made DIRECTIONAL (Lane A): adverse drift
(currentPrice > walletEntryPrice) is still skipped at maxPriceDrift=0.004, but FAVOURABLE
drift (price below the wallet's own fill) is admitted. That fix rested on the gate's shadow
counterfactual (data/drift-shadow.jsonl, read 2026-10-20: favourable +29.9% net, adverse
-19.0%). Eight weeks later the lane has acted on that cohort. Does the acted book confirm
the shadow, or does the fix put the lane into its worst cohort?

THE MEASUREMENT (section C/D). The C-200 live-era acted book (ruleSetVersion >= 68, filled,
settled, deduped, non-demo), split by signed drift = detectedPrice - walletEntryPrice, on
BOTH bases: OUTCOME (hit vs entryPrice, market-clustered CI, fee hurdle) and EXIT
(realizedPnl / simulatedPositionSize). Controls: band, category, top wallet, short-TTR
lane, halves, and the post-10-26 sub-window where the directional gate is the only drift
regime.

THE SECOND HALF (section E). Re-run the 10-20 shadow read (scripts/drift-direction-read.py)
on today's shadow file and reconcile it against the acted book: where does the +25.8% live,
and does the lane's own exit (168h hard max-age) explain the gap?

THE ANSWER: see the VERDICT block printed at the end. Verdict is carried in the draft, not
     hard-coded here; this script prints, it does not decide.

BASIS. OUTCOME: hit = OutcomeReview.finalOutcome names the leg's own token, else (resolved
legs only) realizedPnl sign (<= -0.99*cost => loss, >0 => win); px = mean entryPrice (the
price WE booked, incl. the -0.02 maker fill); excess = hit% - px; hurdle = mean
rate*p*(1-p) in pp; ex_net = excess - hurdle. EXIT: realizedPnl GROSS and NET = gross -
(feeUsd + feeExitUsd) over simulatedPositionSize (DOLLARS at risk). Dedupe: first leg per
(botId, walletAddress, marketId, outcome) by openedAt. Clock = openedAt. CI =
market-clustered bootstrap 2,000/seed 7. DB = prisma/dev.db mode=ro. Read-only: no RuleSet,
prisma or approval write.

SECTIONS
  A  the ruleset and the drift gate as it exists in src/lib/scoring/trade.ts
  B  the population and coverage
  C  the acted book split by signed drift (the finding)
  D  controls: band, category, wallet, lane, era, halves, hold time
  E  the shadow read today (drift-direction-read.py numbers, re-derived here) and where it lives
  F  capital velocity: open book, hold times, capital-days
  G  self-checks

RUN
  python3 scripts/profit-20261229.py
  python3 scripts/profit-20261229.py --selftest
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
SHADOW = os.path.join(ROOT, "data", "drift-shadow.jsonl")
FEE_RATE = 0.05

LEGS = """
SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.side, p.entryPrice,
       p.intentPrice, p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
       p.closedAt, p.resolvedAt, p.status, p.feeUsd, p.feeExitUsd, p.feeRate,
       j.reasonsJson rj, j.ruleSetVersion rv, j.copyScore cs, j.confidence conf,
       o.walletEntryPrice wep, o.detectedPrice det, o.marketCategoryFine fine,
       o.marketCategoryClass cls, o.timestamp ots
FROM PaperTrade p
LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
LEFT JOIN ObservedTrade o ON o.id = j.observedTradeId
WHERE p.isDemo = 0
"""

BANDS = [(0.0, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
HORIZON_MS = 168 * 3600 * 1000  # staleExitHardHours, RuleSet v83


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
    fee = sum((r["fee"] or 0) for r in rows if r["realizedPnl"] is not None)
    return {"n": n, "cost": round(cost, 2), "pnl": round(pnl, 2), "fee": round(fee, 2),
            "net": round(pnl - fee, 2),
            "net_roi": round(100.0 * (pnl - fee) / cost, 1) if cost else None,
            "gross_roi": round(100.0 * pnl / cost, 1) if cost else None}


def out_stats(rows, iters=2000, seed=7, cluster="marketId"):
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
    ci = exci = None
    if len(keys) >= 5:
        rng = random.Random(seed)
        vals, exs = [], []
        for _ in range(iters):
            pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
            rr = [y for k in pick for y in by[k]]
            v = 100.0 * (sum(y["won"] for y in rr) - sum(y["px"] for y in rr)) / len(rr)
            vals.append(v)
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
    print("  [basis EXIT: gross = realizedPnl (GROSS of fee), NET = gross - (feeUsd+feeExitUsd),"
          " over simulatedPositionSize = DOLLARS at risk; ROI% = NET/cost]")
    print("  [basis OUTCOME: hit = OutcomeReview.finalOutcome names the leg's own token, else"
          " resolved-only realizedPnl sign; px = mean entryPrice (our booked price); excess ="
          " hit% - px; hurdle = mean rate*p*(1-p); ex_net = excess - hurdle; pp]")
    print("  [dedupe = first leg per bot|wallet|market|outcome; clock = openedAt; CI ="
          " market-clustered bootstrap 2000/seed 7; DB = prisma/dev.db mode=ro]")


def hdr(label, sub, width=34):
    _print_basis()
    s, e = sub["exit"], sub["out"]
    tail = ""
    if e:
        tail = (f" | OUT n={e['n']:3d} hit={e['hit']:5.1f}% px={e['px']:5.1f} ex={e['ex']:+6.2f} "
                f"h={e['hurdle']:4.2f} ex_net={e['ex_net']:+6.2f} CI={e['ci']}")
    if s:
        print(f"    {label:{width}s} n={s['n']:3d} cost=${s['cost']:8.2f} gross=${s['pnl']:+8.2f} "
              f"fee=${s['fee']:6.2f} NET=${s['net']:+8.2f} netROI={s['net_roi']:+6.1f}%" + tail)
    else:
        print(f"    {label:{width}s} (no rows)" + tail)


def drift_bucket(d):
    if d is None:
        return None
    # in hundredths of a dollar: signed, detectedPrice - walletEntryPrice
    if d <= -0.05:
        return "<=-5c"
    if d <= -0.03:
        return "-5..-3c"
    if d <= -0.01:
        return "-3..-1c"
    if d < -0.0005:
        return "-1..0c"
    if d <= 0.004:
        return "0..+0.4c"
    if d <= 0.01:
        return "+0.4..+1c"
    if d <= 0.02:
        return "+1..+2c"
    return ">+2c"


DBUCKETS = ["<=-5c", "-5..-3c", "-3..-1c", "-1..0c", "0..+0.4c", "+0.4..+1c", "+1..+2c", ">+2c"]


def sign(d):
    if d is None:
        return None
    return "fav" if d < -0.0005 else ("adv" if d > 0.004 else "flat")


def selftest():
    ok = 0
    checks = []

    def chk(name, cond):
        nonlocal ok
        checks.append((name, bool(cond)))
        if cond:
            ok += 1

    chk("band 0.05", band(0.05) == "0.00-0.10")
    chk("band 0.30", band(0.30) == "0.20-0.40")
    chk("sign fav", sign(-0.02) == "fav")
    chk("sign flat", sign(0.001) == "flat")
    chk("sign adv", sign(0.01) == "adv")
    chk("dbucket -2c", drift_bucket(-0.02) == "-3..-1c")
    chk("dbucket +1.5c", drift_bucket(0.015) == "+1..+2c")
    r = [{"won": 1, "px": 0.5, "marketId": f"m{i}"} for i in range(20)]
    st = out_stats(r)
    chk("hurdle at p=.5", abs(st["hurdle"] - 1.25) < 1e-6)
    chk("ex_net algebra", abs(st["ex_net"] - 48.75) < 1e-6)
    chk("needs 5", out_stats(r[:4]) is None)
    chk("stats net", stats([{"simulatedPositionSize": 10.0, "realizedPnl": 5.0, "fee": 1.0}])["net"] == 4.0)
    chk("stats gross roi", stats([{"simulatedPositionSize": 10.0, "realizedPnl": 5.0, "fee": 1.0}])["gross_roi"] == 50.0)
    print("\nSELFTEST")
    for n, c in checks:
        print(("  PASS " if c else "  FAIL ") + n)
    print(f"  {ok}/{len(checks)} passed")
    return ok == len(checks)


TOKEN_FIX_TS = "2026-11-09"  # the ObservedTrade price-side write fix (fbf9073)


def load_shadow():
    """Same population rule as scripts/drift-direction-read.py: settled, ex-$0.10 dust,
    earliest poll per (wallet, marketId, outcome). Adds named/post flags so the
    price-side-contaminated rows can be split out (see section E)."""
    cands, res = {}, {}
    with open(SHADOW) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("type") == "candidate":
                key = (r.get("wallet"), r.get("marketId"), r.get("outcome"))
                if key not in cands or (r.get("ts") or "") < (cands[key].get("ts") or ""):
                    cands[key] = r
            elif r.get("type") == "resolve":
                res[(r.get("marketId"), r.get("outcome"))] = r.get("value")
    out = []
    for (w, mid, oc), r in cands.items():
        v = res.get((mid, oc))
        if v is None:
            continue
        p = r.get("currentPrice")
        if p is None or p < 0.10:
            continue
        we = r.get("walletEntryPrice")
        if we is None:
            continue
        out.append({"marketId": mid, "outcome": oc, "wallet": w, "px": p, "wep": we,
                    "drift": p - we, "value": v,
                    "named": oc not in ("YES", "NO"),
                    "post": (r.get("ts") or "") >= TOKEN_FIX_TS,
                    "ttr": r.get("ttrHours"), "otherBlocks": r.get("otherBlocks"),
                    "ts": r.get("ts") or "", "fine": r.get("marketCategoryFine") or ""})
    return out


def truth_check(con):
    """Venue-truth spot check of the named-outcome contamination (5 markets, keyless CLOB archive).
    For each market the shadow recorded a named outcome at a price; we print the venue winner.
    A recorded price >= 0.70 whose outcome LOST is the complement-price signature."""
    import urllib.request
    mids = ["cs2-mouz-nrg-2026-09-17-game2", "cs2-shin-eb1-2026-09-17-game1",
            "cs2-gls1-elemen1-2026-09-17-map-handicap-away-1pt5",
            "itf-faurel1-batsab1-2026-09-17", "itf-dourad1-soares1-2026-09-17"]
    print("\n=== VENUE-TRUTH SPOT CHECK (named-outcome pre-11-09 shadow rows vs clob archive) ===")
    for mid in mids:
        r = con.execute("SELECT conditionId, outcome, detectedPrice, walletEntryPrice, timestamp "
                        "FROM ObservedTrade WHERE marketId=? LIMIT 1", (mid,)).fetchone()
        if not r or not r["conditionId"]:
            print(f"  {mid[:48]}: no conditionId")
            continue
        try:
            req = urllib.request.Request(
                "https://clob.polymarket.com/markets/" + r["conditionId"],
                headers={"User-Agent": "Mozilla/5.0 (compatible; copybot-profit-review/1.0)",
                         "Accept": "application/json"})
            js = json.load(urllib.request.urlopen(req, timeout=20))
            win = [t.get("outcome") for t in js.get("tokens", []) if t.get("winner") is True]
            print(f"  {mid[:48]:48s} recorded {r['outcome'][:20]:20s} @ {r['detectedPrice']:.3f}"
                  f" (wallet {r['walletEntryPrice']:.3f}) | venue winner={win}")
        except Exception as e:
            print(f"  {mid[:48]}: fetch failed {e!r}")


def main():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    now = dt.datetime.now(dt.timezone.utc)
    if "--truth-check" in sys.argv:
        truth_check(con)
        return

    raw = [dict(r) for r in con.execute(LEGS)]
    seen = set()
    rows = []
    for r in raw:
        k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        r["fee"] = (r["feeUsd"] or 0) + (r["feeExitUsd"] or 0)
        r["swarm"] = "Swarm Detected" in (r["rj"] or "")
        r["band"] = band(r["entryPrice"])
        r["cat0"] = (r["marketId"] or "?").split("-")[0].lower()
        r["drift"] = ((r["det"] if r["det"] is not None else None)
                      - (r["wep"] if r["wep"] is not None else None)) \
            if (r["det"] is not None and r["wep"] is not None) else None
        r["sign"] = sign(r["drift"])
        r["db"] = drift_bucket(r["drift"])
        exit_ts = r["resolvedAt"] or r["closedAt"]
        r["hold_h"] = ((exit_ts - r["openedAt"]) / 3600000.0) if exit_ts and r["openedAt"] else None
        r["settled"] = r["realizedPnl"] is not None
        rows.append(r)

    rs = {r["version"]: dict(r) for r in con.execute(
        "SELECT version, active, createdAt, rulesJson FROM RuleSet ORDER BY version")}
    vmax = max(rs)
    rules = json.loads(rs[vmax]["rulesJson"])
    v68 = rs[68]["createdAt"]

    labels = {}
    for r in con.execute("SELECT paperTradeId, finalOutcome FROM OutcomeReview "
                         "WHERE finalOutcome IS NOT NULL"):
        if r["paperTradeId"]:
            labels[r["paperTradeId"]] = r["finalOutcome"]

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

    _print_basis()
    print("PROFIT REVIEW 2026-12-29 -- committed instrument (scripts/profit-20261229.py)")
    print(f"  read at {now.strftime('%Y-%m-%d %H:%M')} UTC; deduped rows={len(rows)}; "
          f"max openedAt={m(max(r['openedAt'] for r in rows))} UTC")

    # ---------------------------------------------------------------- A
    print(f"\n=== A. RULESET (v{vmax} active={bool(rs[vmax]['active'])}) AND THE DRIFT GATE ===")
    for k in ("maxPriceDrift", "longshotDriftPct", "longshotDriftCap", "maxEntryPrice",
              "c200MaxEntryPrice", "c200MainPathMinEntryPrice", "c200SkipBandRange",
              "c200Blacklist", "staleExitHardHours", "standardMaxOpenPositions"):
        print(f"  {k} = {rules.get(k)}")
    try:
        src = open(os.path.join(ROOT, "src", "lib", "scoring", "trade.ts")).read()
        for ln, line in enumerate(src.splitlines(), 1):
            if "adverseDrift > driftTolerance" in line or "const driftSigned" in line:
                print(f"  trade.ts:{ln}: {line.strip()[:110]}")
    except Exception as e:
        print("  (trade.ts unreadable:", e, ")")
    rc = con.execute("SELECT createdAt, reason FROM RuleChange WHERE reason LIKE '%drift%' "
                     "ORDER BY createdAt DESC LIMIT 3").fetchall()
    for x in rc:
        print(f"  RuleChange {m(x['createdAt'])}: {(x['reason'] or '')[:150].replace(chr(10),' ')}")

    # ---------------------------------------------------------------- B
    live = [r for r in rows if r["botId"] == "BANKROLL_200" and r["openedAt"] >= v68
            and (r["simulatedPositionSize"] or 0) < 90]
    filled = [r for r in live if r["fillStatus"] == "filled"]
    print("\n=== B. POPULATION COVERAGE (C-200 live era v68+, deduped) ===")
    print(f"  live legs={len(live)}  filled={len(filled)}  unfilled={sum(1 for r in live if r['fillStatus']=='unfilled')}"
          f"  null={sum(1 for r in live if r['fillStatus'] is None)}")
    print(f"  have detectedPrice+walletEntryPrice: live={sum(1 for r in live if r['drift'] is not None)}"
          f" filled={sum(1 for r in filled if r['drift'] is not None)}")
    print(f"  OutcomeReview label: {sum(1 for r in filled if labels.get(r['id']))}/{len(filled)} filled"
          f" ; settled (realizedPnl not null)={sum(1 for r in filled if r['settled'])}")
    print(f"  168h hard-max exit notes: {sum(1 for r in filled if 'stale' in (r['rj'] or '').lower())}"
          " (reason is on DecisionJournal, informational only)")

    # ---------------------------------------------------------------- C
    print("\n=== C. THE ACTED BOOK BY SIGNED DRIFT = detectedPrice - walletEntryPrice (filled, settled, non-swarm) ===")
    pop = [r for r in filled if r["settled"] and r["drift"] is not None and not r["swarm"]]
    print(f"  population n={len(pop)}; buckets: {dict(collections.Counter(r['db'] for r in pop))}")
    for b in DBUCKETS:
        sub = [r for r in pop if r["db"] == b]
        if sub:
            hdr(b, {"exit": stats(sub), "out": out_stats(with_won(sub))})
    print("  --- collapsed by sign (fav = detected < wallet - $0.005; adv = detected > wallet + $0.004) ---")
    for sg in ("fav", "flat", "adv"):
        sub = [r for r in pop if r["sign"] == sg]
        if sub:
            hdr(sg, {"exit": stats(sub), "out": out_stats(with_won(sub))})
    hdr("ALL filled settled", {"exit": stats(pop), "out": out_stats(with_won(pop))})

    # ---------------------------------------------------------------- D
    print("\n=== D. CONTROLS ===")
    print("  --- by band, fav vs adv ---")
    for b in ("0.00-0.10", "0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", "0.80-1.01"):
        for sg in ("fav", "adv"):
            sub = [r for r in pop if r["band"] == b and r["sign"] == sg]
            if len(sub) >= 5:
                hdr(f"{b} {sg}", {"exit": stats(sub), "out": out_stats(with_won(sub))})
    print("  --- by category class (top fine categories) ---")
    cnt = collections.Counter(r["fine"] or r["cat0"] for r in pop)
    for fine, n in cnt.most_common(6):
        for sg in ("fav", "adv"):
            sub = [r for r in pop if (r["fine"] or r["cat0"]) == fine and r["sign"] == sg]
            if len(sub) >= 10:
                hdr(f"{fine[:18]} {sg}", {"exit": stats(sub), "out": out_stats(with_won(sub))})
    print("  --- ex-top-wallet ---")
    topw = collections.Counter(r["walletAddress"] for r in pop).most_common(1)[0][0]
    for sg in ("fav", "adv"):
        sub = [r for r in pop if r["sign"] == sg and r["walletAddress"] != topw]
        if len(sub) >= 5:
            hdr(f"{sg} ex-top-wallet", {"exit": stats(sub), "out": out_stats(with_won(sub))})
    print("  --- only legs whose journal did NOT carry the short-TTR lane note ---")
    for sg in ("fav", "adv"):
        sub = [r for r in pop if r["sign"] == sg and "short-ttr" not in (r["rj"] or "").lower()]
        if len(sub) >= 5:
            hdr(f"{sg} non-shortttr", {"exit": stats(sub), "out": out_stats(with_won(sub))})
    print("  --- halves by openedAt (chronological) ---")
    pop_s = sorted(pop, key=lambda r: r["openedAt"])
    half = len(pop_s) // 2
    for nm, sl in (("1st half", pop_s[:half]), ("2nd half", pop_s[half:])):
        for sg in ("fav", "adv"):
            sub = [r for r in sl if r["sign"] == sg]
            if len(sub) >= 5:
                hdr(f"{nm} {sg}", {"exit": stats(sub), "out": out_stats(with_won(sub))})
    print("  --- post-2026-10-26 (directional gate in force; first leg opened >=) ---")
    cut = 1792972800000  # 2026-10-26T00:00:00Z in ms
    for sg in ("fav", "adv"):
        sub = [r for r in pop if r["sign"] == sg and r["openedAt"] >= cut]
        if len(sub) >= 5:
            hdr(f"post-10-26 {sg}", {"exit": stats(sub), "out": out_stats(with_won(sub))})
    print("  --- hold time: mean hours open (exit basis) by sign ---")
    for sg in ("fav", "flat", "adv"):
        sub = [r for r in pop if r["sign"] == sg and r["hold_h"] is not None]
        if sub:
            hs = sorted(r["hold_h"] for r in sub)
            print(f"    {sg:5s} n={len(sub):3d} mean={sum(hs)/len(hs):6.1f}h median={hs[len(hs)//2]:6.1f}h"
                  f" p90={hs[int(0.9*len(hs))]:6.1f}h")
    print("  --- acted book by outcome label type x era (named = not YES/NO; 11-09 = token-identity fix) ---")
    cut1109 = 1794182400000  # 2026-11-09T00:00:00Z
    for named in (False, True):
        for post in (False, True):
            sub = [r for r in pop if (r["outcome"] not in ("YES", "NO")) == named
                   and (r["openedAt"] >= cut1109) == post]
            if sub:
                hdr(("named" if named else "YES/NO") + (" post-11-09" if post else " pre-11-09 "),
                    {"exit": stats(sub), "out": out_stats(with_won(sub))})

    # ---------------------------------------------------------------- E
    print("\n=== E. THE DRIFT SHADOW TODAY: THE 10-20 DIRECTIONAL READ IS PRICE-SIDE CONTAMINATED ===")
    try:
        sh = load_shadow()
        print(f"  settled deduped rows ex-$0.10 dust: {len(sh)}")
        print("  calibration by (outcome type, era) -- a calibrated row hits ~= its recorded price:")
        for named in (False, True):
            for post in (False, True):
                sub = [r for r in sh if r["named"] == named and r["post"] == post]
                if not sub:
                    continue
                hit = 100.0 * sum(r["value"] for r in sub) / len(sub)
                px = 100.0 * sum(r["px"] for r in sub) / len(sub)
                tag = ("named" if named else "YES/NO") + (" post-11-09" if post else " pre-11-09 ")
                print(f"    {tag:22s} n={len(sub):5d} hit={hit:5.1f}% px={px:5.1f}%  excess={hit-px:+7.2f}pp")
        bad = [r for r in sh if r["named"] and not r["post"]]
        print(f"  contaminated class (named outcome, pre-2026-11-09): n={len(bad)} = {100.0*len(bad)/len(sh):.1f}% of settled")
        for lo in (0.0, 0.2, 0.6, 0.8):
            sub = [r for r in bad if lo <= r["px"] < lo + 0.2 or (lo == 0.8 and r["px"] >= 0.8)]
            if len(sub) >= 20:
                hit = 100.0 * sum(r["value"] for r in sub) / len(sub)
                px = 100.0 * sum(r["px"] for r in sub) / len(sub)
                print(f"    contaminated at recorded px {lo:.1f}-{min(lo+0.2,1.0):.1f}: n={len(sub):4d}"
                      f" hit={hit:5.1f}% vs px={px:5.1f}% (INVERTED: a 0.90 favourite 'hits' 36%)"[:120])

        def s_stats(rows):
            if len(rows) < 5:
                return None
            hit = 100.0 * sum(r["value"] for r in rows) / len(rows)
            px = 100.0 * sum(r["px"] for r in rows) / len(rows)
            hur = 100.0 * sum(FEE_RATE * r["px"] * (1 - r["px"]) for r in rows) / len(rows)
            by = collections.defaultdict(list)
            for r in rows:
                by[r["marketId"]].append(r)
            keys = list(by)
            ci = None
            if len(keys) >= 5:
                rng = random.Random(7)
                vals = []
                for _ in range(1200):
                    pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
                    rr = [y for k in pick for y in by[k]]
                    vals.append(100.0 * (sum(y["value"] for y in rr) - sum(y["px"] for y in rr)) / len(rr))
                vals.sort()
                ci = [round(vals[int(0.025 * len(vals))], 2), round(vals[int(0.975 * len(vals))], 2)]
            return {"n": len(rows), "hit": round(hit, 1), "px": round(px, 1), "ex": round(hit - px, 2),
                    "hurdle": round(hur, 2), "ex_net": round(hit - px - hur, 2), "ci": ci}

        def show(lbl, rows):
            s = s_stats(rows)
            if not s:
                print(f"    {lbl:34s} n={len(rows)}")
                return
            print(f"    {lbl:34s} n={s['n']:5d} hit={s['hit']:5.1f}% px={s['px']:5.1f}% ex={s['ex']:+6.2f}"
                  f" ex_net={s['ex_net']:+6.2f} CI={s['ci']}")

        clean = [r for r in sh if not (r["named"] and not r["post"])]
        print(f"  --- contaminated rows excluded: clean population n={len(clean)} "
              f"(YES/NO {sum(1 for r in clean if not r['named'])}, named post-11-09 "
              f"{sum(1 for r in clean if r['named'])}) ---")
        show("ALL (as drift-direction-read prints)", sh)
        show("  favourable (contaminated included)", [r for r in sh if r["drift"] < -1e-9])
        show("  adverse   (contaminated included)", [r for r in sh if r["drift"] > 1e-9])
        show("CLEAN favourable", [r for r in clean if r["drift"] < -1e-9])
        show("CLEAN adverse", [r for r in clean if r["drift"] > 1e-9])
        for b in ("0.10-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", "0.80-1.01"):
            sub = [r for r in clean if r["drift"] < -1e-9 and band(r["px"]) == b]
            if len(sub) >= 5:
                show(f"CLEAN fav {b}", sub)
        fav = [r for r in sh if r["drift"] < -1e-9]
        namedfav = [r for r in fav if r["named"] and not r["post"]]
        print(f"  all favourable shadow rows are pre-11-09: post-11-09 favourable n="
              f"{sum(1 for r in sh if r['drift'] < -1e-9 and r['post'])} (admitted by the 10-26 gate,")
        print(f"    so never written to a BLOCKED-candidate shadow). Contaminated share of favourable:"
              f" {len(namedfav)}/{len(fav)} = {100.0*len(namedfav)/max(len(fav),1):.1f}%")
        post_adv = [r for r in sh if r["drift"] > 1e-9 and r["post"]]
        show("post-11-09 adverse (all)", post_adv)
        show("post-11-09 adverse (YES/NO only)", [r for r in post_adv if not r["named"]])
    except Exception as e:
        print("  shadow read failed:", repr(e))

    # ---------------------------------------------------------------- F
    print("\n=== F. CAPITAL VELOCITY (open book, all lanes) ===")
    opn = [dict(r) for r in con.execute(
        "SELECT botId, simulatedPositionSize, openedAt, entryPrice, marketId FROM PaperTrade "
        "WHERE isDemo=0 AND status='open'")]
    by = collections.defaultdict(list)
    for r in opn:
        by[r["botId"]].append(r)
    for bot, L in sorted(by.items()):
        ages = sorted((now.timestamp() * 1000 - r["openedAt"]) / 3600000.0 for r in L)
        usd = sum(r["simulatedPositionSize"] for r in L)
        print(f"  {bot}: open={len(L)} ${usd:.2f} meanAge={sum(ages)/len(ages):.0f}h"
              f" median={ages[len(ages)//2]:.0f}h >90d={sum(1 for a in ages if a > 2160)}"
              f" capital-days={sum(ages)/24.0:.0f}")
    c200 = [r for r in rows if r["botId"] == "BANKROLL_200" and r["settled"]
            and r["openedAt"] >= v68 and (r["simulatedPositionSize"] or 0) < 90]
    cd = sum((r["hold_h"] or 0) * (r["simulatedPositionSize"] or 0) / 24.0 for r in c200)
    net = sum((r["realizedPnl"] or 0) - r["fee"] for r in c200)
    cst = sum(r["simulatedPositionSize"] or 0 for r in c200)
    print(f"  C-200 live era settled: n={len(c200)} cost=${cst:.0f} NET=${net:+.2f}"
          f" capital-days={cd:.0f} NET/capital-day=${net/cd if cd else 0:+.4f}")
    print(f"  mean hold (C-200 live era settled) = "
          f"{(sum(r['hold_h'] or 0 for r in c200)/max(len(c200),1)):.1f}h across {len(c200)} legs")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    main()
