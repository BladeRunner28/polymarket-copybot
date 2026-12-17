#!/usr/bin/env python3
"""OUTCOME-TRUTH vs MARK-TRUTH — which basis each band verdict is really resting on.

WHY THIS EXISTS
---------------
Every band ROI in the record pools two populations that are not the same measurement:

  resolved : the market decided the leg (price -> 1.0/0.0).  No mark, no exit policy.
  closed   : WE closed it at a mark (stale exit, 404 dead-slug expiry, early exit).

`closed` is selected for losers by construction -- an adverse-only stop only fires on legs that
have already gone against us -- so a blended number's SIGN is set by how many legs happened to be
cut rather than settled.  The 2026-11-27 review read "negative headroom in every band" off a
carried/filled population that is mostly the closed class; this script asks the same question on
the population where the outcome is known, and prints both so the difference is visible.

It also tests the arithmetic behind the "headroom = hit% - paid" statistic.  For a BUY at price p
a win pays (1-p)/p per dollar risked and a loss pays -1, so the per-leg expectation is

    E[roi] = P(win) * (1-p)/p - (1-P(win))

The record compares hit% (a COUNT-weighted statistic) with paid (a COUNT-weighted mean price).
That is only a break-even test if p does not vary inside the cell AND wins do not cluster at low p.
Inside 0.0-0.2, p varies 50x (0.004 -> 0.20) so the payoff ratio varies by more than an order of
magnitude; within that band the statistic is not a test, it is an average of two different weights.
Section 2 measures how far the count-weighted break-even sits from the notional-weighted one and
from the measured ROI.

BASIS (stated on every line)
  cost   : PaperTrade.simulatedPositionSize = DOLLARS AT RISK (~$10-13 clip). Not shares.
  pnl    : realizedPnl for decided legs; unrealizedPnl for the open census.
  dedupe : first leg per (bot|wallet|market|outcome), oldest openedAt first.
  era    : DecisionJournal.ruleSetVersion >= 68 = live era (started 2026-10-27).
  CI     : market-clustered bootstrap of notional-weighted ROI, 3000 draws; n/a below 6 clusters.
  hit%   : realizedPnl > 0 on EVERY decided leg = the EXIT sign, NOT venue settlement.  A leg that
           settled a win but booked realizedPnl == 0 (void / refund) counts as a LOSS here.  S1b
           prints the OutcomeReview venue label beside it on the resolved population.

READ-ONLY: sqlite file:...?mode=ro. No RuleSet read/write, no prisma write, nothing applied.

RUN
  python3 scripts/profit-truth-basis.py
  python3 scripts/profit-truth-basis.py --selftest
"""
import re
import sqlite3
import sys
import time

import numpy as np

DB = "prisma/dev.db"
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]
BAND_NAMES = ["0.0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-1.0"]
LIVE_RULE = 68


def band_of(p):
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= p < hi:
            return BAND_NAMES[i]
    return None


def dnorm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _con():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def load_decided(days=None, bot=None):
    """Deduped decided legs with hold time, entry TTR and journal version."""
    con = _con()
    since = int((time.time() - days * 86400) * 1000) if days else 0
    sql = """
        SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.side,
               p.entryPrice, p.simulatedPositionSize, p.realizedPnl, p.status,
               p.fillStatus, p.openedAt, p.closedAt, p.resolvedAt,
               j.ruleSetVersion, o.walletEntryPrice
        FROM PaperTrade p
        LEFT JOIN DecisionJournal j ON p.decisionJournalId = j.id
        LEFT JOIN ObservedTrade o ON j.observedTradeId = o.id
        WHERE p.isDemo = 0 AND p.status IN ('closed','resolved')
          AND p.realizedPnl IS NOT NULL AND p.simulatedPositionSize > 0
          AND p.openedAt >= ?
    """
    params = [since]
    if bot:
        sql += " AND p.botId = ?"
        params.append(bot)
    sql += " ORDER BY p.openedAt ASC"
    rows = con.execute(sql, params).fetchall()
    labels = {}
    for lr in con.execute(
        "SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE finalOutcome IS NOT NULL"
    ):
        if lr["paperTradeId"]:
            labels[lr["paperTradeId"]] = lr["finalOutcome"]
    seen, out = set(), []
    for r in rows:
        if not r["entryPrice"] or r["entryPrice"] <= 0:
            continue
        k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        end = r["resolvedAt"] or r["closedAt"] or r["openedAt"]
        hold_h = max(0.0, (end - r["openedAt"]) / 3_600_000.0)
        out.append({
            "bot": r["botId"], "wallet": r["walletAddress"], "market": r["marketId"],
            "px": r["entryPrice"], "ntl": float(r["simulatedPositionSize"]),
            "pnl": float(r["realizedPnl"]), "status": r["status"], "fill": r["fillStatus"],
            "hold_h": hold_h, "cap_days": float(r["simulatedPositionSize"]) * hold_h / 24.0,
            "ver": r["ruleSetVersion"], "ms": r["openedAt"],
            "wpx": r["walletEntryPrice"], "band": band_of(r["entryPrice"]),
            "won": 1 if r["realizedPnl"] > 0 else 0,
            "won_out": (1 if dnorm(labels.get(r["id"])) == dnorm(r["outcome"]) else 0)
                       if labels.get(r["id"]) else None,
            "win_px": r["entryPrice"] if r["realizedPnl"] > 0 else None,
        })
    con.close()
    return out


def load_open():
    con = _con()
    rows = con.execute("""
        SELECT botId, walletAddress, marketId, outcome, entryPrice, currentPrice,
               simulatedPositionSize, unrealizedPnl, openedAt
        FROM PaperTrade WHERE isDemo = 0 AND status = 'open'
          AND simulatedPositionSize > 0 AND openedAt > 0
        ORDER BY openedAt ASC
    """).fetchall()
    seen, out = set(), []
    for r in rows:
        k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        age_h = (time.time() * 1000 - r["openedAt"]) / 3_600_000.0
        out.append({
            "bot": r["botId"], "market": r["marketId"], "px": r["entryPrice"],
            "cur": r["currentPrice"], "ntl": float(r["simulatedPositionSize"]),
            "upnl": float(r["unrealizedPnl"] or 0.0), "age_h": age_h,
            "cap_days": float(r["simulatedPositionSize"]) * age_h / 24.0,
            "band": band_of(r["entryPrice"] or 0.0),
        })
    con.close()
    return out


# ---------------------------------------------------------------- statistics
def roi(legs):
    n = sum(l["ntl"] for l in legs)
    return 100.0 * sum(l["pnl"] for l in legs) / n if n else 0.0


def pnl(legs):
    return sum(l["pnl"] for l in legs)


def risk(legs):
    return sum(l["ntl"] for l in legs)


def hit(legs):
    return 100.0 * sum(l["won"] for l in legs) / len(legs) if legs else 0.0


def paid_count(legs):
    return 100.0 * sum(l["px"] for l in legs) / len(legs) if legs else 0.0


def paid_ntl(legs):
    n = sum(l["ntl"] for l in legs)
    return 100.0 * sum(l["px"] * l["ntl"] for l in legs) / n if n else 0.0


def win_px(legs):
    w = [l for l in legs if l["won"]]
    n = sum(l["ntl"] for l in w)
    return 100.0 * sum(l["px"] * l["ntl"] for l in w) / n if n else 0.0


def ci(legs, key="market", reps=3000, seed=71, min_k=6):
    if not legs:
        return None
    by = {}
    for l in legs:
        c = by.setdefault(l[key], [0.0, 0.0])
        c[0] += l["pnl"]
        c[1] += l["ntl"]
    keys = list(by)
    if len(keys) < min_k:
        return None
    rng = np.random.default_rng(seed)
    out = np.empty(reps)
    for i in range(reps):
        p = n = 0.0
        for j in rng.integers(0, len(keys), len(keys)):
            p += by[keys[j]][0]
            n += by[keys[j]][1]
        out[i] = 100.0 * p / n if n else 0.0
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def ci_str(c):
    return "      n/a      " if c is None else f"[{c[0]:>+7.1f},{c[1]:>+7.1f}]"


def table(headers, rows, width=None):
    print("  " + " | ".join(f"{h}" for h in headers))
    print("  " + "-" * (len(" | ".join(headers)) + 2))
    for r in rows:
        print("  " + " | ".join(str(x) for x in r))


# ---------------------------------------------------------------- sections
def sec1_basis(legs):
    print("\n" + "=" * 98)
    print("S1. THE TWO POPULATIONS -- same dedupe, same lanes, split by WHO DECIDED THE LEG")
    print("=" * 98)
    rows = []
    for bot in ("BANKROLL_200", "STANDARD"):
        for st in ("resolved", "closed"):
            s = [l for l in legs if l["bot"] == bot and l["status"] == st]
            if not s:
                continue
            rows.append([bot, st, len(s), f"${risk(s):,.0f}", f"{roi(s):+.1f}%",
                         f"{hit(s):.1f}", f"{paid_count(s):.1f}", ci_str(ci(s)),
                         f"{sum(l['hold_h'] for l in s)/len(s):.0f}"])
    table(["lane", "basis", "legs", "at risk", "ROI", "hit%", "paid(c)", "mkt CI", "hold(h)"], rows)
    print("  closed = cut at a mark (stale exit / 404 expiry / early exit); it is selected for")
    print("  losers by construction. resolved = the venue decided the leg. Blending them sets the")
    print("  sign of a band verdict from the exit policy, not from the entry.")


def sec1b_labels(resolved):
    print("\n" + "=" * 98)
    print("S1b. THE VENUE LABEL ON THE RESOLVED POPULATION -- is `hit% = realizedPnl>0` settlement?")
    print("=" * 98)
    print("  [basis OUTCOME: won_out = OutcomeReview.finalOutcome matches the leg's outcome token;"
          " unlabelled legs EXCLUDED; coverage printed per row]")
    lab = [l for l in resolved if l["won_out"] is not None]
    if not lab:
        print("  no labelled resolved legs")
        return
    agree = sum(1 for l in lab if l["won"] == l["won_out"])
    dis = [l for l in lab if l["won"] != l["won_out"]]
    zero = sum(1 for l in resolved if l["pnl"] == 0.0)
    print(f"  resolved legs {len(resolved)}  labelled {len(lab)} ({100.0*len(lab)/len(resolved):.1f}%)"
          f"  realizedPnl==0 (void/refund): {zero} ({100.0*zero/len(resolved):.1f}%)")
    print(f"  realizedPnl>0 AGREES with the venue label on {agree}/{len(lab)} ="
          f" {100.0*agree/len(lab):.2f}%  DISAGREES {len(dis)} = {100.0*len(dis)/len(lab):.2f}%"
          f"  (exit=0/outcome=1 {sum(1 for l in dis if l['won'] == 0)};"
          f" exit=1/outcome=0 {sum(1 for l in dis if l['won'] == 1)})")
    rows = []
    for b in BAND_NAMES:
        s = [l for l in resolved if l["band"] == b]
        sl = [l for l in s if l["won_out"] is not None]
        if not s or not sl:
            continue
        ex = 100.0 * sum(l["won"] for l in s) / len(s)
        ou = 100.0 * sum(l["won_out"] for l in sl) / len(sl)
        rows.append([b, len(s), len(sl), f"{100.0*len(sl)/len(s):.1f}%",
                     f"{ex:.1f}", f"{ou:.1f}", f"{ex-ou:+.1f}"])
    table(["band", "resolved n", "labelled", "cov", "hit% EXIT", "hit% OUTCOME", "delta pp"], rows)


def sec2_weighting(legs):
    print("\n" + "=" * 98)
    print("S2. THE HEADROOM STATISTIC -- count-weighted break-even vs the measured ROI")
    print("=" * 98)
    rows = []
    for b in BAND_NAMES:
        s = [l for l in legs if l["band"] == b]
        if not s:
            continue
        rows.append([b, len(s), f"{hit(s):.1f}", f"{paid_count(s):.1f}",
                     f"{hit(s)-paid_count(s):+.1f}", f"{paid_ntl(s):.1f}",
                     f"{hit(s)-paid_ntl(s):+.1f}", f"{win_px(s):.1f}", f"{roi(s):+.1f}%"])
    table(["band", "legs", "hit%", "paid CW", "headroom CW", "paid NW", "headroom NW",
           "mean win px", "measured ROI"], rows)
    print("  CW = count-weighted, NW = notional-weighted. 'headroom' = hit% - paid(c).  The signed")
    print("  error of the CW statistic vs the measured ROI is what makes it unsafe as a verdict:")
    print("  it averages a count with a payoff that scales as (1-p)/p inside the same band.")


def sec3_fine(legs, min_n=15):
    print("\n" + "=" * 98)
    print("S3. RESOLVED ONLY, 0.05 PRICE BUCKETS -- resolved (venue-decided) legs; hit% is the"
          " EXIT sign (S1b has the label basis)")
    print("=" * 98)
    rows = []
    for k in range(0, 20):
        lo = k * 0.05
        s = [l for l in legs if lo <= l["px"] < lo + 0.05]
        if len(s) < min_n:
            continue
        rows.append([f"{lo:.2f}-{lo+0.05:.2f}", len(s), len({l['market'] for l in s}),
                     f"${risk(s):,.0f}", f"{hit(s):.1f}", f"{paid_ntl(s):.1f}",
                     f"{win_px(s):.1f}", f"{roi(s):+.1f}%", ci_str(ci(s))])
    table(["bucket", "legs", "mkts", "at risk", "hit%", "paid NW", "win px", "ROI", "mkt CI"], rows)


def sec4_era(legs):
    print("\n" + "=" * 98)
    print("S4. ERA CUT ON RESOLVED LEGS -- resolved legs only, deduped; hit% is the EXIT sign")
    print("=" * 98)
    rows = []
    for era, pred in (("pre-v68", lambda v: v is not None and v < LIVE_RULE),
                      ("v68+", lambda v: v is not None and v >= LIVE_RULE)):
        for b in BAND_NAMES:
            s = [l for l in legs if l["status"] == "resolved" and pred(l["ver"]) and l["band"] == b]
            if len(s) < 5:
                continue
            rows.append([era, b, len(s), f"${risk(s):,.0f}", f"{hit(s):.1f}",
                         f"{paid_ntl(s):.1f}", f"{roi(s):+.1f}%", ci_str(ci(s))])
    table(["era", "band", "legs", "at risk", "hit%", "paid NW", "ROI", "mkt CI"], rows)


def sec5_live(legs):
    print("\n" + "=" * 98)
    print("S5. THE LIVE ERA, BOTH BASES SIDE BY SIDE -- what actually differs from the record")
    print("=" * 98)
    live = [l for l in legs if l["ver"] is not None and l["ver"] >= LIVE_RULE]
    rows = []
    for label, sel in (("all decided", live),
                       ("resolved", [l for l in live if l["status"] == "resolved"]),
                       ("closed", [l for l in live if l["status"] == "closed"])):
        if not sel:
            continue
        rows.append([label, len(sel), f"${risk(sel):,.0f}", f"{roi(sel):+.1f}%",
                     ci_str(ci(sel))])
    table(["live-era basis", "legs", "at risk", "ROI", "mkt CI"], rows)
    if live:
        days = sorted(l["ms"] for l in live)
        span = max(1.0, (time.time() * 1000 - days[0]) / 86_400_000.0)
        rpd = risk(live) / span
        print(f"  span {span:.1f}d  risk/day ${rpd:,.0f}  legs/day {len(live)/span:.1f}")
        res = [l for l in live if l["status"] == "resolved"]
        if res:
            rr = ci(res)
            print(f"  resolved live ROI {roi(res):+.1f}% CI {ci_str(rr)} on {len(res)} legs --"
                  f" {'CI EXCLUDES 0' if rr and (rr[0] > 0 or rr[1] < 0) else 'CI INCLUDES 0'}")
            print(f"  at {roi(res):+.1f}% edge the live book earns ${rpd*roi(res)/100:,.2f}/day of risk.")
            shifted = []
            for l in res:
                p = min(0.999, l["px"] + 0.01)
                shifted.append(dict(l, px=p, pnl=l["ntl"] * (1.0 - p) / p if l["won"] else -l["ntl"]))
            print(f"  same live resolved legs re-marked at +1c entry: {roi(shifted):+.1f}%"
                  f"  -> ${rpd*roi(shifted)/100:,.2f}/day of risk")


def sec6_velocity(legs, opens):
    print("\n" + "=" * 98)
    print("S6. CAPITAL VELOCITY -- edge per capital-day, and what the open book is holding")
    print("=" * 98)
    rows = []
    for bot in ("BANKROLL_200", "STANDARD"):
        s = [l for l in legs if l["bot"] == bot]
        if not s:
            continue
        cd = sum(l["cap_days"] for l in s)
        rows.append([bot, len(s), f"{sum(l['hold_h'] for l in s)/len(s):.0f}",
                     f"${risk(s)/ (sum(l['hold_h'] for l in s)/len(s)/24):,.0f}",
                     f"{pnl(s)/cd*1000 if cd else 0:+.2f}"])
    table(["lane", "legs", "mean hold h", "risk turned/mean-hold $", "$pnl per $1k capital-day"], rows)
    if not opens:
        return
    tot_cd = sum(o["cap_days"] for o in opens)
    rows = []
    for bot in ("BANKROLL_200", "STANDARD"):
        s = [o for o in opens if o["bot"] == bot]
        if not s:
            continue
        rows.append([bot, len(s), f"${risk([{'ntl': o['ntl']} for o in s]):,.0f}",
                     f"{sum(o['age_h'] for o in s)/len(s)/24:.0f}",
                     f"${sum(o['upnl'] for o in s):,.0f}",
                     f"{sum(o['upnl'] for o in s)/sum(o['ntl'] for o in s)*100:+.1f}%",
                     len({o["market"] for o in s})])
    table(["open lane", "legs", "at risk", "mean age d", "unrealised", "uPnL%", "mkts"], rows)
    pin = [o for o in opens if o["cur"] is not None and (o["cur"] <= 0.02 or o["cur"] >= 0.98)]
    if pin:
        print(f"  decided-but-unbooked: {len(pin)} legs, ${risk([{'ntl': o['ntl']} for o in pin]):,.0f}"
              f" at risk, ${sum(o['upnl'] for o in pin):+,.0f} unrealised, mean age "
              f"{sum(o['age_h'] for o in pin)/len(pin)/24:.0f}d")
        lo = [o for o in pin if o["cur"] <= 0.02]
        hi = [o for o in pin if o["cur"] >= 0.98]
        print(f"    at <=0.02: {len(lo)} legs ${sum(o['upnl'] for o in lo):+,.0f}   "
              f"at >=0.98: {len(hi)} legs ${sum(o['upnl'] for o in hi):+,.0f}")
    print(f"  open capital-days {tot_cd:,.0f} vs decided capital-days"
          f" {sum(l['cap_days'] for l in legs):,.0f}")


def selftest():
    legs = [
        {"bot": "B", "wallet": "w", "market": "m1", "outcome": "YES", "px": 0.10, "ntl": 10.0,
         "pnl": 90.0, "status": "resolved", "won": 1, "hold_h": 24.0, "cap_days": 10.0,
         "ver": 70, "ms": 1, "band": "0.0-0.2", "fill": "filled", "wpx": 0.11},
        {"bot": "B", "wallet": "w", "market": "m2", "outcome": "YES", "px": 0.90, "ntl": 10.0,
         "pnl": -10.0, "status": "resolved", "won": 0, "hold_h": 24.0, "cap_days": 10.0,
         "ver": 70, "ms": 2, "band": "0.8-1.0", "fill": None, "wpx": 0.89},
    ]
    assert abs(roi(legs) - 400.0) < 1e-9, roi(legs)          # (90-10)/20 = +400%
    assert abs(hit(legs) - 50.0) < 1e-9
    assert abs(paid_count(legs) - 50.0) < 1e-9
    assert abs(paid_ntl(legs) - 50.0) < 1e-9
    # the count-weighted "headroom" is 0 while the book makes +400%: the statistic is blind to payoff
    assert abs((hit(legs) - paid_count(legs)) - 0.0) < 1e-9
    # notional weighting diverges from count weighting when clips differ
    legs2 = [dict(legs[0], ntl=100.0), dict(legs[1], ntl=10.0)]
    assert paid_count(legs2) == 50.0 and paid_ntl(legs2) < 50.0 and paid_ntl(legs2) != 50.0
    assert abs(win_px(legs) - 10.0) < 1e-9
    assert ci(legs) is None                                   # <6 clusters -> no fake interval
    assert band_of(0.5999) == "0.4-0.6" and band_of(1.0) == "0.8-1.0" and band_of(0.0) == "0.0-0.2"
    print("selftest PASS: roi/hit/paid weighting, payoff-blind headroom, k<6 guard")


def sec7_conditional(legs):
    print("\n" + "=" * 98)
    print("S7. WHERE THE WINS ARE -- entry price of winners vs losers, and the arithmetic check")
    print("=" * 98)
    rows = []
    for bot in ("BANKROLL_200", "STANDARD"):
        for st in ("resolved", "closed"):
            s = [l for l in legs if l["bot"] == bot and l["status"] == st]
            if len(s) < 20:
                continue
            w = [l for l in s if l["won"]]
            lo = [l for l in s if not l["won"]]
            if not w or not lo:
                continue
            rows.append([bot, st, len(s), f"{100.0*len(w)/len(s):.1f}", f"{paid_ntl(w):.1f}",
                         f"{paid_ntl(lo):.1f}", f"{paid_ntl(s):.1f}", f"{roi(s):+.1f}%"])
    table(["lane", "basis", "legs", "hit%", "win px", "loss px", "all px", "ROI"], rows)
    print("  A winner entered far below the book's average price is the whole reason a band can show")
    print("  hit < paid and still print a positive ROI. That is convexity, not a counting error --")
    print("  but it is exactly what a count-weighted 'headroom' column cannot see.")


def sec8_breakeven(legs):
    print("\n" + "=" * 98)
    print("S8. THE CORRECT AGGREGATE BREAK-EVEN -- realised payoff multiple, not mean price")
    print("=" * 98)
    print("  Per leg break-even hit = p. Across legs that cannot be averaged, because a win pays")
    print("  (1-p)/p and that is convex in p. The aggregate break-even hit is 1/(1+M), where")
    print("  M = (dollars won by winners) / (dollars risked by winners).")
    print("  RESOLVED legs only: the loss leg is exactly -notional only when the venue decided it.")
    rows = []
    for b in BAND_NAMES:
        s = [l for l in legs if l["band"] == b and l["status"] == "resolved"]
        w = [l for l in s if l["won"]]
        if not s or not w:
            continue
        sw = sum(l["ntl"] for l in w)
        sl = sum(l["ntl"] for l in s if l["pnl"] < 0)
        sv = sum(l["ntl"] for l in s if l["pnl"] == 0)
        m = sum(l["pnl"] for l in w) / sw if sw else 0.0
        hn, ln, vn = (100.0 * x / risk(s) for x in (sw, sl, sv))
        rows.append([b, len(s), f"${risk(s):,.0f}", f"{vn:.1f}", f"{hn:.1f}", f"{m:.2f}x",
                     f"{ln:.1f}", f"{m*hn/100 - ln/100:+.1%}", f"{roi(s):+.1f}%"])
    table(["band", "legs", "at risk", "void ntl%", "hit ntl", "M", "loss ntl", "edge", "ROI"],
          rows)
    print("  ROI = M*hit_ntl - loss_ntl. Void legs (pnl exactly 0 = refund/void) return capital:")
    print("  they are neither wins nor losses, and every `realizedPnl > 0` hit rate counts them as")
    print("  losses. Reference break-even if voids were zero: hit = 100/(1+M).")


def sec9_slippage(legs):
    print("\n" + "=" * 98)
    print("S9. FILLABILITY -- what entry slippage each band survives (outcome held fixed)")
    print("=" * 98)
    print("  Same RESOLVED legs (the payoff identity (1-p)/p holds only there), same outcomes,")
    print("  every entry repriced +1c / +2c / +3c. Dollars at risk held constant (a worse price")
    print("  buys fewer shares). This is the break-even entry slippage, and it is the number that")
    print("  decides whether a thin-book boost is real.")
    rows = []
    for b in BAND_NAMES:
        s = [l for l in legs if l["band"] == b and l["status"] == "resolved"]
        if len(s) < 30:
            continue
        cells = [f"{roi(s):+.1f}%"]
        for d in (0.01, 0.02, 0.03):
            shifted = []
            for l in s:
                p = min(0.999, l["px"] + d)
                pnl = l["ntl"] * (1.0 - p) / p if l["won"] else -l["ntl"]
                shifted.append(dict(l, px=p, pnl=pnl))
            cells.append(f"{roi(shifted):+.1f}%")
        rows.append([b, len(s)] + cells)
    table(["band", "legs", "as booked", "+1c", "+2c", "+3c"], rows)


def main():
    legs = load_decided()
    opens = load_open()
    print("[basis EXIT: hit% = realizedPnl > 0 (realized-PnL sign, NOT venue outcome); cost ="
          " simulatedPositionSize = dollars at risk; pnl = realizedPnl; population = deduped"
          " isDemo=0 closed+resolved legs; clock = openedAt; level = one leg; DB mode=ro]")
    print("  decided legs read:", len(legs))
    sec1_basis(legs)
    sec1b_labels([l for l in legs if l["status"] == "resolved"])
    sec2_weighting(legs)
    sec3_fine(legs)
    sec4_era(legs)
    sec5_live(legs)
    sec6_velocity(legs, opens)
    sec7_conditional(legs)
    sec8_breakeven(legs)
    sec9_slippage(legs)


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        selftest()
    else:
        main()
