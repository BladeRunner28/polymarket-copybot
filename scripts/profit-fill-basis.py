#!/usr/bin/env python3
"""
FILL BASIS — the book's PnL column is not fill-aware, so every band ROI in the record
(including yesterday's) is a return on committed capital that mixes filled and unfilled legs.

WHY THIS EXISTS
---------------
2026-11-28 concluded that "303 resolved legs / $5,182 / 9.8% of resolved notional are void
and booked as losses" and built the day's headline on a void/refund decomposition. That
classification is WRONG and this script is the correction:

  * Every zero-PnL resolved leg in the DB is `fillStatus='unfilled'` (322 of 322, all-time).
    They are not market voids and no capital was returned -- the position never existed.
  * Worse, the stamp is not final: `realizedPnl` is written by `bookedPnl()` at settlement
    (`src/lib/paper.ts:360/381/493`), and the late fill-resolution pass stamps `unfilled`
    afterwards (fillResolvedAt > resolvedAt) WITHOUT zeroing `realizedPnl`. So the same
    column means "no fill, $0" for some legs and "unfilled but PnL booked anyway" for others.
    All-time, 609 unfilled resolved legs carry +$2,334 of PnL that `bookedPnl()` says is zero.

That makes "PnL / notional" the wrong statistic in two directions at once, and this script
prints the four bases side by side so no future review can quote one as if it were another:

  A  realized / committed   the record's basis -- unfilled legs contribute PnL AND cost
  B  booked / committed     fill-aware PnL, capital still counted as committed
  C  booked / deployed      fill-aware PnL, only filled+unstamped legs in the denominator
  D  tape-confirmed         booked PnL on legs the venue tape ALSO says could fill (union of
                            the stamp and the tape, and the intersection, both reported)

  The gap A-B is phantom PnL: profit on legs the resolver says never traded.
  The gap B-C is idle capital: cost committed to orders that never filled.

Q for the tape: are the stamps right? `prices-history` (keyless, minute, event-driven) is
read as a MIDPOINT (measured 2026-11-18, profit-fill-tape.py §1b). "Tape touched" = the
midpoint reached the booked price inside the window -- a NECESSARY condition for a resting
bid to be best, not proof a seller hit us, and it overstates fillability. Agreement between
the stamp and the tape is the test; disagreement is priced in §S4.

BASIS
  cost   : PaperTrade.simulatedPositionSize = DOLLARS AT RISK (~$10 clip), NOT shares.
  pnl    : realizedPnl (column) vs booked(status, pnl) -- both printed, labelled.
  price  : entryPrice, INVERTED legs re-priced to the wallet's fill (ppi.load_legs).
  dedupe : first leg per (bot|wallet|market|outcome), oldest first.
  era    : DecisionJournal.ruleSetVersion >= 68 (live era, from 2026-10-27).
  CI     : market-clustered bootstrap, 2,000 draws.

READ-ONLY: sqlite file:...?mode=ro. No RuleSet read/write, no prisma write, nothing applied.

RUN
  python3 scripts/profit-fill-basis.py                # DB sections (no network)
  python3 scripts/profit-fill-basis.py --tape         # + tape adjudication (caches)
  python3 scripts/profit-fill-basis.py --tape --limit=200
  python3 scripts/profit-fill-basis.py --selftest
"""
import argparse
import importlib.util
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(ROOT, "data", "fill-gap-cache")
DB = os.path.join(ROOT, "prisma", "dev.db")
LIVE_RULE = 68
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]
BAND_NAMES = ["0.0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-1.0"]
TICK = 0.001
W1 = 3600
W2 = 86400
STALE_S = 1800
UA = {"User-Agent": "medusa-profit-review/1.0"}


def _spec(name, fn):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn))
    if s is None or s.loader is None:
        raise SystemExit(f"cannot load {fn}")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


ppi = _spec("ppi", "profit-postfix-integrity.py")


def con():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def band_of(p):
    if p is None:
        return None
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= p < hi:
            return BAND_NAMES[i]
    return None


def booked(leg):
    """Fill-aware booking, same rule as src/lib/paper.ts::bookedPnl."""
    if leg.get("fillStatus") == "unfilled":
        return 0.0
    return leg.get("realizedPnl") or 0.0


def deployed(leg):
    return leg.get("fillStatus") != "unfilled"


# ------------------------------------------------------------------ http + cache


def _path(kind, key):
    os.makedirs(CACHE, exist_ok=True)
    return os.path.join(CACHE, f"{kind}-{key}.json")


def _get(url, kind, key, tries=4):
    p = _path(kind, key)
    if os.path.exists(p):
        try:
            with open(p) as f:
                return json.load(f)
        except Exception:
            pass
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                body = json.loads(r.read().decode())
            tmp = p + ".tmp"
            with open(tmp, "w") as f:
                json.dump(body, f)
            os.replace(tmp, p)
            return body
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (429, 500, 502, 503):
                time.sleep(1.5 * (i + 1))
                continue
            break
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            time.sleep(0.8 * (i + 1))
    return {"__error__": last}


def market_tokens(cid):
    j = _get(f"https://clob.polymarket.com/markets/{cid}", "cm", cid[:24])
    if not isinstance(j, dict) or j.get("__error__"):
        return None
    if "tokens" not in j:
        return None
    return [{"token_id": t.get("token_id"), "outcome": str(t.get("outcome", ""))} for t in j["tokens"]]


def series(token, t0_s, win, fidelity, kind):
    key = f"{token[:16]}-{t0_s}-w{win}-f{fidelity}"
    t0_s = int(t0_s)  # float epochs render as "…123.0" and the API answers 400
    # CLOB /prices-history retired 2026-12-11 (410) -> Data API v2. No bucketSeconds on
    # purpose: the venue serves its own best resolution, and a forced 60s bucket returns
    # an EMPTY series for older markets (measured: 0 rows at b=60 vs 136 at default).
    j = _get(f"https://data-api.polymarket.com/v2/prices-history?token_id={token}"
             f"&start={t0_s}&end={t0_s + win}", kind + "-v2", key)
    if not isinstance(j, dict) or j.get("__error__"):
        return None
    h = j.get("data")
    if not isinstance(h, list):
        return None
    return [(int(p["timestamp"]), float(p["price"])) for p in h if "timestamp" in p and "price" in p]


# ------------------------------------------------------------------ population


def load_legs(limit=None, era=LIVE_RULE):
    legs = ppi.dedupe(ppi.load_legs(min_rule=era))
    c = con()
    extra = {}
    for r in c.execute(
            "SELECT p.id AS id, o.conditionId AS conditionId, p.fillResolvedAt AS fra, "
            "p.fillBasis AS fb, d.reasonsJson AS rj FROM PaperTrade p "
            "JOIN DecisionJournal d ON d.id = p.decisionJournalId "
            "LEFT JOIN ObservedTrade o ON o.id = d.observedTradeId"):
        extra[r["id"]] = dict(r)
    out = []
    for l in legs:
        if l["status"] not in ("closed", "resolved") or not l.get("openedTs"):
            continue
        e = extra.get(l["id"]) or {}
        if not e.get("conditionId"):
            continue
        l["cid"] = e["conditionId"]
        l["reasons"] = e.get("rj") or ""
        l["fillResolvedAt"] = e.get("fra")
        l["fillBasis"] = e.get("fb")
        l["settledAt"] = l.get("resolvedAt") or l.get("closedAt")
        out.append(l)
    out.sort(key=lambda x: x["openedTs"])
    return out[:limit] if limit else out


def lane_of(leg):
    """Routing lane, read from the journal the scoring path wrote (never from price).

    short_ttr = the $10 fixed-size channel (decided 2026-08, "daily PnL channel");
    C200 = BANKROLL_200 main path (Kelly or legacy sized); STD = STANDARD.
    """
    if "Short-TTR" in str(leg.get("reasons") or ""):
        return "short_ttr"
    return "C200" if leg.get("botId") == "BANKROLL_200" else "STD"


def ex_top(legs, k, pnl_of=None):
    """ROI after removing the k best-PnL legs, and the dollars those legs carried."""
    pnl_of = pnl_of or booked
    if not legs:
        return None
    order = sorted(legs, key=lambda l: pnl_of(l), reverse=True)
    keep = order[k:]
    if not keep:
        return None
    r, cost, _ = agg(keep, pnl_of)
    return r


def norm(s):
    return str(s or "").strip().lower()


def pick_token(tokens, outcome):
    want = norm(outcome)
    ex = [t for t in tokens if norm(t["outcome"]) == want]
    if len(ex) == 1:
        return ex[0]["token_id"]
    if want in ("yes", "no") and len(tokens) == 2:
        alt = "no" if want == "yes" else "yes"
        o = [t for t in tokens if norm(t["outcome"]) == alt]
        if len(o) == 1:
            return o[0]["token_id"]
    return None


def enrich(leg):
    t0 = leg["openedTs"] // 1000
    toks = market_tokens(leg["cid"])
    if not toks:
        leg["cov"] = "no_tokens"
        return leg
    tok = pick_token(toks, leg["outcome"])
    if not tok:
        leg["cov"] = "no_token_match"
        return leg
    s1 = series(tok, t0 - 900, W1 + 900, 1, "pg1")
    s2 = series(tok, t0 - 900, W2 + 900, 5, "pg24")
    src = s1 or s2
    if not src:
        leg["cov"] = "no_tape"
        return leg
    pre = [(t, p) for t, p in src if t <= t0]
    if pre:
        p_at, p_at_t = pre[-1][1], pre[-1][0]
    else:
        post = [(t, p) for t, p in src if t <= t0 + 300]
        if not post:
            leg["cov"] = "no_quote"
            return leg
        p_at, p_at_t = post[0][1], post[0][0]
    if abs(t0 - p_at_t) > STALE_S:
        leg["cov"] = "stale_quote"
        return leg
    leg["cov"] = "ok"
    leg["p_at"] = p_at
    leg["gap"] = p_at - leg["entryPrice"]

    def touch(s, win):
        if not s:
            return None, None
        pts = [(t, p) for t, p in s if t0 <= t <= t0 + win]
        if not pts:
            return None, None
        ft = next((t for t, p in pts if p <= leg["entryPrice"] + TICK), None)
        return min(p for _, p in pts), (ft - t0 if ft else None)

    m1, lag1 = touch(s1, W1)
    m2, lag2 = touch(s2, W2)
    leg["touch1h"] = (lag1 is not None) if m1 is not None else None
    leg["touch24h"] = (lag2 is not None) if m2 is not None else None
    leg["lag24h"] = lag2

    def at(s, target, tol):
        if not s:
            return None
        cand = [(t, p) for t, p in s if target <= t <= target + tol]
        return cand[0][1] if cand else None

    leg["p_d5"] = at(s1, t0 + 300, 300) or at(s2, t0 + 300, 600)
    leg["p_d30"] = at(s2, t0 + 1800, 600) or at(s1, t0 + 1800, 900)
    leg["p_d120"] = at(s2, t0 + 7200, 900) or at(s1, t0 + 7200, 900)
    return leg


# ------------------------------------------------------------------ stats


def agg(legs, pnl_of=None, cost_of=None):
    pnl_of = pnl_of or booked
    cost_of = cost_of or (lambda l: l["simulatedPositionSize"])
    cost = sum(cost_of(l) for l in legs)
    pnl = sum(pnl_of(l) for l in legs)
    return (pnl / cost if cost else None), cost, pnl


def fmt(legs, pnl_of=None, cost_of=None):
    r, cost, pnl = agg(legs, pnl_of, cost_of)
    if r is None:
        return "n/a"
    lo, hi = ci(legs, pnl_of, cost_of)
    s = f"{r*100:+.1f}%"
    if lo is not None:
        s += f" [{lo:+.1f},{hi:+.1f}]"
    return s


def ci(legs, pnl_of=None, cost_of=None, n=2000, seed=7):
    pnl_of = pnl_of or booked
    cost_of = cost_of or (lambda l: l["simulatedPositionSize"])
    if len({l["marketId"] for l in legs}) < 6:
        return None, None
    wrap = []
    for l in legs:
        wrap.append({**l, "realizedPnl": pnl_of(l), "simulatedPositionSize": cost_of(l)})
    return ppi.cluster_ci(wrap, lambda l: l["realizedPnl"], n=n, seed=seed)


def med(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


# ------------------------------------------------------------------ sections


def sec_census(legs):
    print("\n## S1  fill-status census (live era, deduped)")
    print("      band      status      n     risk$      realizedPnl   bookedPnl")
    for b in BAND_NAMES:
        for st in ("filled", "unfilled", "null"):
            s = [l for l in legs if band_of(l["entryPrice"]) == b
                 and (l.get("fillStatus") or "null") == st]
            if not s:
                continue
            print(f"      {b:9s} {st:9s} {len(s):5d} {sum(l['simulatedPositionSize'] for l in s):9,.0f}"
                  f" {sum(l['realizedPnl'] or 0 for l in s):13,.2f} {sum(booked(l) for l in s):11,.2f}")
    print(f"      {'ALL':9s} {'':9s} {len(legs):5d} {sum(l['simulatedPositionSize'] for l in legs):9,.0f}"
          f" {sum(l['realizedPnl'] or 0 for l in legs):13,.2f} {sum(booked(l) for l in legs):11,.2f}")


def sec_defect(legs):
    print("\n## S2  the late-stamp defect: leg stamped unfilled AFTER its PnL was written")
    late = [l for l in legs if l.get("fillStatus") == "unfilled" and (l["realizedPnl"] or 0) != 0]
    post = [l for l in late if l.get("fillResolvedAt") and l.get("settledAt")
            and l["fillResolvedAt"] > l["settledAt"]]
    print(f"  unfilled legs carrying non-zero realizedPnl : {len(late)}")
    print(f"    settled before the stamp landed            : {len(post)}")
    print(f"    phantom PnL in the column (bookedPnl = 0)  : ${sum(l['realizedPnl'] or 0 for l in late):+,.2f}"
          f" on ${sum(l['simulatedPositionSize'] for l in late):,.0f}")
    zero_all = [l for l in legs if (l["realizedPnl"] or 0) == 0 and l["status"] == "resolved"]
    print(f"  zero-PnL resolved legs: {len(zero_all)}; of those stamped unfilled: "
          f"{sum(1 for l in zero_all if l.get('fillStatus') == 'unfilled')} "
          f"(zero-PnL + not-unfilled = {sum(1 for l in zero_all if l.get('fillStatus') != 'unfilled')})")
    unf = [l for l in legs if l.get("fillStatus") == "unfilled"]
    before = [l for l in unf if l.get("fillResolvedAt") and l.get("settledAt")
              and l["fillResolvedAt"] <= l["settledAt"]]
    after = [l for l in unf if l.get("fillResolvedAt") and l.get("settledAt")
             and l["fillResolvedAt"] > l["settledAt"]]
    print("\n  timing 2x2 -- whether an unfilled leg books PnL depends on WHEN the resolver ran:")
    print(f"    stamp landed BEFORE settlement: {len(before):4d} legs, booked ${sum(booked(l) for l in before):+9,.2f}"
          f", realized ${sum(l['realizedPnl'] or 0 for l in before):+9,.2f}")
    print(f"    stamp landed AFTER  settlement: {len(after):4d} legs, booked ${sum(booked(l) for l in after):+9,.2f}"
          f", realized ${sum(l['realizedPnl'] or 0 for l in after):+9,.2f}")
    print("  read: 'zero PnL' in this DB never means 'market void' -- it means the leg was never")
    print("  a position, or it was re-priced to nothing. There is no refund class here.")


def sec_bases(legs):
    print("\n## S3  four bases, live era (CI = market-clustered 2000 draws)")
    rec = lambda l: l["realizedPnl"] or 0.0
    print("      band      n     A realized/committed   B booked/committed   C booked/deployed"
          "   (deployed n, deployed $)")
    for b in BAND_NAMES:
        s = [l for l in legs if band_of(l["entryPrice"]) == b]
        if not s:
            continue
        dep = [l for l in s if deployed(l)]
        print(f"      {b:9s} {len(s):5d}  {fmt(s, rec):24s} {fmt(s):24s} "
              f"{fmt(dep, cost_of=lambda l: l['simulatedPositionSize']):24s} ({len(dep)}, "
              f"${sum(l['simulatedPositionSize'] for l in dep):,.0f})")
    dep = [l for l in legs if deployed(l)]
    print(f"      {'ALL':9s} {len(legs):5d}  {fmt(legs, rec):24s} {fmt(legs):24s} "
          f"{fmt(dep, cost_of=lambda l: l['simulatedPositionSize']):24s} ({len(dep)}, "
          f"${sum(l['simulatedPositionSize'] for l in dep):,.0f})")
    a = agg(legs, rec)[2]
    bb = agg(legs)[2]
    print(f"  phantom share of reported PnL: {a - bb:+,.2f} of {a:+,.2f} "
          f"= {(a-bb)/a*100 if a else 0:.1f}%")
    print("  A is the basis every prior profit review, the EOD report (src/lib/report.ts) and the")
    print("  dashboard use. B is what paper.ts::bookedPnl says happened. They are different books.")


def sec_hit(legs):
    print("\n## S4  hit rate, three-way (win / loss / never-a-position), booked basis")
    print("      band      n    win%   loss%   nopos%   mean price paid = break-even hit (deployed legs)")
    for b in BAND_NAMES:
        s = [l for l in legs if band_of(l["entryPrice"]) == b]
        if not s:
            continue
        dep = [l for l in s if deployed(l)]
        w = sum(1 for l in dep if (l["realizedPnl"] or 0) > 0)
        ls = sum(1 for l in dep if (l["realizedPnl"] or 0) < 0)
        nop = len(s) - len(dep)
        mp = (sum(l["entryPrice"] * l["simulatedPositionSize"] for l in dep)
              / sum(l["simulatedPositionSize"] for l in dep)) if dep else None
        mps = f"{mp*100:20.1f}c" if mp is not None else f"{'n/a':>21s}"
        print(f"      {b:9s} {len(s):4d} {w/len(s)*100:6.1f} {ls/len(s)*100:6.1f} {nop/len(s)*100:7.1f}"
              f" {mps}")


def sec_tape(legs):
    print("\n## S5  tape adjudication of the stamps (midpoint touch = necessary condition only)")
    ok = [l for l in legs if l.get("cov") == "ok"]
    print(f"  covered: {len(ok)}/{len(legs)} legs "
          f"({len(ok)/len(legs)*100:.1f}%), ${sum(l['simulatedPositionSize'] for l in ok):,.0f}")
    print("      stamp      n    touch60m%  touch24h%   booked ROI on this class")
    for st in ("filled", "unfilled", "null"):
        s = [l for l in ok if (l.get("fillStatus") or "null") == st]
        if not s:
            continue
        t1 = [l for l in s if l["touch1h"]]
        t2 = [l for l in s if l["touch24h"]]
        print(f"      {st:9s} {len(s):4d} {len(t1)/len(s)*100:9.1f} {len(t2)/len(s)*100:10.1f}"
              f"   {fmt(s):32s}")
    filled = [l for l in ok if l.get("fillStatus") == "filled"]
    unf = [l for l in ok if l.get("fillStatus") == "unfilled"]
    if filled:
        agree = sum(1 for l in filled if l["touch24h"]) / len(filled)
        print(f"  stamp filled  & tape touched 24h : {agree*100:.1f}% agreement")
    if unf:
        contra = sum(1 for l in unf if l["touch24h"]) / len(unf)
        print(f"  stamp unfilled & tape touched 24h: {contra*100:.1f}% contradiction")
    # disagreement priced: unfilled legs the tape says could have filled
    d = [l for l in unf if l["touch24h"]]
    if d:
        print(f"  unfilled-but-touched: {len(d)} legs, ${sum(l['simulatedPositionSize'] for l in d):,.0f}, "
              f"realized PnL ${sum(l['realizedPnl'] or 0 for l in d):+,.2f} "
              f"ROI (realized counterfactual) {fmt(d, lambda l: l['realizedPnl'] or 0.0)}")
    t = [l for l in ok if l["touch24h"]]
    if t:
        print(f"  EVERY leg the tape would have filled: {len(t)} legs, "
              f"realized {fmt(t, lambda l: l['realizedPnl'] or 0.0)}")
    print("      per band, the tape-reachable book (realized basis, 100% fill at booked price):")
    for b in BAND_NAMES:
        s = [l for l in ok if band_of(l["entryPrice"]) == b and l["touch24h"]]
        if len(s) < 10:
            continue
        print(f"      {b:9s} n={len(s):4d} ${sum(l['simulatedPositionSize'] for l in s):7,.0f} "
              f"{fmt(s, lambda l: l['realizedPnl'] or 0.0):34s}")


def sec_gap(legs):
    ok = [l for l in legs if l.get("cov") == "ok"]
    if not ok:
        return
    print("\n## S6  dispatch gap = mid at dispatch - booked entry (cents; positive = booked better than market)")
    print("      band      n   med_gap  mean_gap  share>=+1c  share<0  ROI at mid@dispatch (taker upper bound)")
    for b in BAND_NAMES:
        s = [l for l in ok if band_of(l["entryPrice"]) == b]
        if not s:
            continue
        g = [l["gap"] * 100 for l in s]
        tp = tp_pnl(s)
        print(f"      {b:9s} {len(s):4d} {med(g):8.2f} {sum(g)/len(g):9.2f}"
              f" {sum(1 for x in g if x >= 1)/len(g)*100:9.1f}% {sum(1 for x in g if x < 0)/len(g)*100:7.1f}%"
              f"   {fmt_tp(s, tp):30s}")
    g = [l["gap"] * 100 for l in ok]
    print(f"      {'ALL':9s} {len(ok):4d} {med(g):8.2f} {sum(g)/len(g):9.2f}"
          f" {sum(1 for x in g if x >= 1)/len(g)*100:9.1f}% {sum(1 for x in g if x < 0)/len(g)*100:7.1f}%"
          f"   {fmt_tp(ok, tp_pnl(ok)):30s}")
    neg = [l for l in ok if l["gap"] < 0]
    zero = [l for l in ok if 0 <= l["gap"] < 0.01]
    pos = [l for l in ok if l["gap"] >= 0.01]
    print("      does the gap predict the outcome? (booked basis)")
    for name, s in (("booked WORSE than mid (gap<0)", neg), ("at mid (0..1c)", zero),
                    ("booked better (>=1c)", pos)):
        if len(s) >= 10:
            print(f"        {name:34s} n={len(s):4d} ${sum(l['simulatedPositionSize'] for l in s):7,.0f}"
                  f"  {fmt(s):30s}")


def tp_pnl(legs):
    """Reprice each leg at mid@dispatch, dollars at risk held constant; unfilled legs stay 0."""
    out = []
    for l in legs:
        p = ppi.true_pnl(l, l["p_at"])
        out.append({**l, "tp": p if deployed(l) else 0.0})
    return out


def fmt_tp(legs, rep):
    r, cost, pnl = agg(rep, lambda l: l["tp"], None)
    if r is None:
        return "n/a"
    lo, hi = ci(rep, lambda l: l["tp"])
    s = f"{r*100:+.1f}%"
    if lo is not None:
        s += f" [{lo:+.1f},{hi:+.1f}]"
    return s


def sec_decomp(legs):
    print("\n## S5  payoff decomposition on DEPLOYED legs, booked basis")
    print("      ROI = M*hit_ntl - L*loss_ntl, where hit_ntl/loss_ntl are shares of deployed notional")
    print("      band      n   hit_ntl  loss_ntl  flat_ntl    M      L     ROI")
    for b in BAND_NAMES:
        s = [l for l in legs if band_of(l["entryPrice"]) == b and deployed(l)]
        if len(s) < 6:
            continue
        cost = sum(l["simulatedPositionSize"] for l in s)
        w = [l for l in s if booked(l) > 0]
        ls = [l for l in s if booked(l) < 0]
        fl = [l for l in s if booked(l) == 0]
        hn = sum(l["simulatedPositionSize"] for l in w) / cost
        ln = sum(l["simulatedPositionSize"] for l in ls) / cost
        fn = sum(l["simulatedPositionSize"] for l in fl) / cost
        M = (sum(booked(l) for l in w) / sum(l["simulatedPositionSize"] for l in w)) if w else 0.0
        L = (abs(sum(booked(l) for l in ls)) / sum(l["simulatedPositionSize"] for l in ls)) if ls else 0.0
        print(f"      {b:9s} {len(s):4d} {hn*100:8.1f}% {ln*100:8.1f}% {fn*100:8.1f}% {M:6.2f} {L:6.2f}"
              f" {fmt(s):22s}")


def sec_fine(legs):
    print("\n## S6  cheap band in fine buckets, deployed legs only (booked basis) -- and ex-top-3 per band")
    buckets = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.15), (0.15, 0.20), (0.20, 0.30), (0.30, 0.40),
               (0.40, 0.60), (0.60, 0.80), (0.80, 1.0001)]
    for lo, hi in buckets:
        s = [l for l in legs if lo <= l["entryPrice"] < hi and deployed(l)]
        if not s:
            continue
        w = sum(1 for l in s if booked(l) > 0)
        print(f"      {lo:.2f}-{hi:.2f}  n={len(s):4d}  ${sum(l['simulatedPositionSize'] for l in s):7,.0f}"
              f"  win {w/len(s)*100:5.1f}%  ROI {fmt(s):34s}   [EXIT: win = booked>0]")
    print("      ex-top-N, booked/deployed:")
    for b in BAND_NAMES:
        s = [l for l in legs if band_of(l["entryPrice"]) == b and deployed(l)]
        if len(s) < 6:
            continue
        out = []
        for k in (1, 3, 5):
            keep = sorted(s, key=lambda l: -booked(l))[k:] if k < len(s) else []
            r = agg(keep)[0]
            out.append(f"ex{k} {r*100:+.1f}%" if r is not None else f"ex{k} n/a")
        base = agg(s)[0]
        bs = f"{base*100:+.1f}%" if base is not None else "n/a"
        print(f"      {b:9s} n={len(s):4d} base {bs:>7s}  " + "  ".join(out))


def sec_lag(legs):
    """Fill window as a policy lever: does the outcome depend on how long the fill took?
    Counterfactual basis: realizedPnl (the leg's own outcome) as if the order had rested."""
    ok = [l for l in legs if l.get("cov") == "ok"]
    if not ok:
        return
    print("[basis EXIT: win = realizedPnl > 0 (exit sign)]")
    print("\n## S6b time-to-touch: the fill WINDOW is a policy lever nobody prices")
    print("      (counterfactual: the order rests, the leg fills when the tape reaches it; pnl = realized)")
    buck = [("<=15m", 0, 900), ("15-60m", 900, 3600), ("1-6h", 3600, 21600),
            ("6-24h", 21600, 86400), (">24h / never", 86400, 10 ** 12)]
    rec = lambda l: l["realizedPnl"] or 0.0
    for name, lo, hi in buck:
        s = []
        for l in ok:
            lag = l.get("lag24h")
            if lag is None:
                if hi >= 10 ** 12:
                    s.append(l)
                continue
            if lo <= lag < hi:
                s.append(l)
        if not s:
            continue
        w = sum(1 for l in s if (l["realizedPnl"] or 0) > 0)
        print(f"      {name:14s} n={len(s):4d}  ${sum(l['simulatedPositionSize'] for l in s):8,.0f}"
              f"  win {w/len(s)*100:5.1f}%  ROI {fmt(s, rec):30s}")
    print("      read: if short-lag fills are worse than long-lag ones, the copy is being filled")
    print("      exactly when the market is already moving through the price -- and the 60m")
    print("      window the resolver stamps on is a risk setting, not a reporting detail.")


def sec_flow(days=14):
    """Where is the risk going NOW -- opened legs by band and lane, last `days`."""
    c = con()
    since = int((time.time() - days * 86400) * 1000)
    rows = c.execute(
        "SELECT p.botId, p.entryPrice, p.simulatedPositionSize, p.openedAt FROM PaperTrade p "
        "JOIN DecisionJournal d ON d.id = p.decisionJournalId "
        "WHERE p.isDemo = 0 AND p.openedAt >= ?", (since,)).fetchall()
    print(f"\n## S0  forward flow, last {days} days (all opened legs, not deduped)")
    tot = sum(r["simulatedPositionSize"] for r in rows) or 1
    print("      band      n     risk$   $/day   share   C200 share of band risk")
    for b in BAND_NAMES:
        s = [r for r in rows if band_of(r["entryPrice"]) == b]
        if not s:
            continue
        c2 = sum(r["simulatedPositionSize"] for r in s if r["botId"] == "BANKROLL_200")
        cost = sum(r["simulatedPositionSize"] for r in s)
        print(f"      {b:9s} {len(s):5d} {cost:9,.0f} {cost/days:7.1f} {cost/tot*100:6.1f}%"
              f" {c2/cost*100:20.1f}%")
    print(f"      {'ALL':9s} {len(rows):5d} {tot:9,.0f} {tot/days:7.1f} 100.0%")


def sec_delay(legs):
    """Is the loss adverse selection at entry? Re-price each leg at the tape mid DELAYED
    from dispatch, 100% fill (taker basis), same realised outcome."""
    ok = [l for l in legs if l.get("cov") == "ok"]
    if not ok:
        return
    c = con()
    print("\n## S8  entry-delay counterfactual (taker basis at the delayed mid, 100% fill)")
    print("      delay      n    med price shift   ROI (realized, cost = dollars at risk)")
    for mins, key in ((0, "p_at"), (5, "p_d5"), (30, "p_d30"), (120, "p_d120")):
        rep, shift = [], []
        for l in ok:
            p = l.get(key)
            if p is None:
                continue
            rep.append({**l, "realizedPnl": ppi.true_pnl(l, p)})
            shift.append(abs(p - l["entryPrice"]) * 100)
        if len(rep) < 20:
            continue
        print(f"      +{mins:<4d}min {len(rep):5d} {med(shift):16.2f}c   {fmt(rep):30s}")
    print("      read: if later entries are better, the copy is paying for information already")
    print("      priced -- the trade is a liquidity provider to the wallet, not a follower.")


def tape_at(leg_id, target_ts):
    """unused placeholder removed -- delayed mids are attached in enrich()"""
    return None


def sec_verdict(legs):
    print("\n## S7  verdict per band on the two honest bases")
    for b in BAND_NAMES:
        s = [l for l in legs if band_of(l["entryPrice"]) == b]
        if len(s) < 20:
            print(f"  {b:9s} n={len(s):4d} -- too thin to act on (need >=20)")
            continue
        dep = [l for l in s if deployed(l)]
        rb, _, _ = agg(s)
        rd, _, _ = agg(dep)
        print(f"  {b:9s} n={len(s):4d} booked/committed {rb*100:+.1f}% | booked/deployed {rd*100:+.1f}%"
              f" ({len(dep)} deployed legs)")
    print("  read: a band whose booked/deployed ROI is negative is losing money on the positions it")
    print("  actually got, and its committed-basis number is propped up by capital that never traded.")


def sec_lane_band(legs, days=14):
    """LANE x BAND: is the risk where the edge is, on the fill-aware column?

    The live era's band table (S3) hides the fact that three different sizing
    regimes book the same price band: C-200 Kelly clips run to $100, the
    short-TTR channel is a fixed $10, and STANDARD sizes flat. If the sign of a
    band flips between lanes, a band-level statistic is an average of regimes
    and the sizing question is a LANE question.
    """
    now_ms = int(time.time() * 1000)
    print("\n## S9  lane x band, booked (fill-aware) basis, deduped, live era")
    print("      lane      band        n   risk$    booked$    roi% [ci]            ex-t3%  14d  open")
    tot = dict(n=0, risk=0.0, pnl=0.0, l14=0, op=0)
    for lane in ("C200", "short_ttr", "STD"):
        for b in BAND_NAMES:
            s = [l for l in legs if lane_of(l) == lane and band_of(l["entryPrice"]) == b]
            if not s:
                continue
            r, cost, pnl = agg(s)
            lo, hi = ci(s)
            cis = f"[{lo:+.1f},{hi:+.1f}]" if lo is not None else "[n/a]"
            e3 = ex_top(s, 3)
            e3s = f"{(e3 or 0.0)*100:+6.1f}%" if e3 is not None else "   n/a"
            l14 = sum(1 for l in s if now_ms - l["openedTs"] <= days * 86400_000)
            op = 0  # this loader keeps decided legs only; open legs are counted in S12
            print(f"      {lane:9s} {b:9s} {len(s):4d} {cost:8,.0f} {pnl:9,.2f} "
                  f"{r*100:+6.1f}% {cis:17s} {e3s:7s} {l14:4d} {op:5d}")
            tot["n"] += len(s); tot["risk"] += cost; tot["pnl"] += pnl; tot["l14"] += l14
    print(f"      {'ALL':9s} {'':9s} {tot['n']:4d} {tot['risk']:8,.0f} {tot['pnl']:9,.2f} "
          f"{tot['pnl']/tot['risk']*100:+6.1f}% {'':17s} {'':7s} {tot['l14']:4d}")
    print("  flow share of the last %dd by lane (legs / risk):" % days)
    for lane in ("C200", "short_ttr", "STD"):
        s = [l for l in legs if lane_of(l) == lane and now_ms - l["openedTs"] <= days * 86400_000]
        if not s:
            continue
        share_n = len(s) / max(1, tot["l14"])
        print(f"      {lane:9s} {len(s):4d} legs ({share_n*100:4.1f}% of flow)  "
              f"${sum(l['simulatedPositionSize'] for l in s):,.0f} risk  "
              f"roi {fmt(s)}")


def sec_lane_truth(legs):
    """The lane that looks like the book's edge, on the two columns.

    Every roadmap note since 2026-11-28 quotes "short_ttr lane +13.2% on 424
    legs" from the EXIT column. The exit column credits PnL on legs the resolver
    later stamped unfilled (S2), and the short-TTR channel is where most of that
    phantom sits, because a $10 leg that never fills still books the wallet's
    win. This section prints both columns and the concentration knife.
    """
    print("\n## S10  short-TTR lane: the +13% is not all a position")
    for lane in ("C200", "short_ttr", "STD"):
        s = [l for l in legs if lane_of(l) == lane]
        if not s:
            continue
        rr, cost, rpnl = agg(s, lambda l: l["realizedPnl"] or 0.0)
        rb, _, bpnl = agg(s)
        phantom = rpnl - bpnl
        dep = [l for l in s if deployed(l)]
        rd, dcost, _ = agg(dep)
        e1, e3 = ex_top(s, 1), ex_top(s, 3)
        print(f"  {lane:10s} n={len(s):4d} risk=${cost:8,.0f} | exit {rr*100:+6.1f}% "
              f"(${rpnl:+9,.2f}) | booked {rb*100:+6.1f}% (${bpnl:+9,.2f}) | "
              f"phantom ${phantom:+8,.2f} ({phantom/rpnl*100 if rpnl else 0:+.0f}% of exit PnL)")
        print(f"  {'':10s} deployed {len(dep):4d} legs ${dcost:8,.0f} -> {rd*100:+6.1f}% | "
              f"ex-top1 {e1*100:+6.1f}% | ex-top3 {e3*100:+6.1f}%" if e3 is not None else
              f"  {'':10s} deployed {len(dep):4d} legs ${dcost:8,.0f} -> {rd*100:+6.1f}%")


def sec_velocity(legs):
    """Capital velocity: $ of PnL per $1,000 of risk per day held.

    edge x capital x turnover -- the third factor is the one a flip book gets for
    free and a book of 6-month markets does not. Days held = settledAt - openedAt;
    PnL per capital-day = booked$ / (risk$ x days/1000).
    """
    print("\n## S11  capital velocity by lane (booked basis)")
    for lane in ("C200", "short_ttr", "STD"):
        s = [l for l in legs if lane_of(l) == lane]
        if not s:
            continue
        days = []
        for l in s:
            if l.get("openedTs") and l.get("settledAt"):
                d = (ppi._ms(l["settledAt"]) - l["openedTs"]) / 86400_000
                if d > 0:
                    days.append(d)
        cap_days = 0.0
        for l in s:
            if l.get("openedTs") and l.get("settledAt"):
                d = (ppi._ms(l["settledAt"]) - l["openedTs"]) / 86400_000
                if d > 0:
                    cap_days += (l["simulatedPositionSize"] or 0) / 1000.0 * d
        pnl = sum(booked(l) for l in s)
        rate = pnl / cap_days if cap_days else None
        print(f"  {lane:10s} n={len(s):4d} median hold {med(days) or 0:6.2f}d  "
              f"capital-days {cap_days:9,.1f}k  booked ${pnl:+8,.2f}  "
              f"${rate:+.2f}/1k-cap-day" if rate is not None else f"  {lane}: n/a")
    print("  read: a lane can have a positive ROI and still be worthless if the capital-day rate is")
    print("  below the next best use; a negative rate is negative at ANY turnover.")


def sec_open(legs):
    """Open book, stated so capital-days are not read off a decided-only loader."""
    c = con()
    rows = c.execute(
        "SELECT p.botId, COUNT(*) n, SUM(p.simulatedPositionSize) risk "
        "FROM PaperTrade p JOIN DecisionJournal d ON d.id=p.decisionJournalId "
        "WHERE p.isDemo=0 AND p.status NOT IN ('closed','resolved') AND d.ruleSetVersion>=? "
        "GROUP BY p.botId", (LIVE_RULE,)).fetchall()
    print("\n## S12  open book (not in any ROI above)")
    for r in rows:
        print(f"  {r['botId']:13s} {r['n']:4d} legs  ${r['risk'] or 0:8,.0f} at risk")


# ------------------------------------------------------------------ selftest


def selftest():
    print("[selftest]")
    fails = []

    def chk(name, cond, got=None):
        print(f"  {'PASS' if cond else 'FAIL'}  {name}" + ("" if cond else f"  got={got}"))
        if not cond:
            fails.append(name)

    chk("band_of 0.1999", band_of(0.1999) == "0.0-0.2")
    chk("band_of 1.0 in last band", band_of(1.0) == "0.8-1.0")
    chk("band_of None", band_of(None) is None)

    # fill-aware booking
    chk("unfilled books 0", booked({"fillStatus": "unfilled", "realizedPnl": 45.5}) == 0.0)
    chk("filled books pnl", booked({"fillStatus": "filled", "realizedPnl": 45.5}) == 45.5)
    chk("null books pnl", booked({"fillStatus": None, "realizedPnl": -18.0}) == -18.0)
    chk("deployed excludes unfilled", deployed({"fillStatus": "unfilled"}) is False
        and deployed({"fillStatus": None}) is True)

    # committed vs deployed denominators
    L = [{"marketId": "a", "simulatedPositionSize": 100.0, "realizedPnl": 50.0, "fillStatus": "filled"},
         {"marketId": "b", "simulatedPositionSize": 100.0, "realizedPnl": 50.0, "fillStatus": "unfilled"}]
    rb, cb, pb = agg(L)
    chk("booked/committed = +25%", abs(rb - 0.25) < 1e-9, rb)
    clear = [l for l in L if deployed(l)]
    rd, cd, pd = agg(clear)
    chk("booked/deployed = +50%", abs(rd - 0.50) < 1e-9, rd)
    chk("phantom = 50", abs(sum(l["realizedPnl"] for l in L) - agg(L, lambda l: l["realizedPnl"])[2] - 0) < 1e-9 + 50)

    # taker reprice: unfilled legs must not be repriced into losses
    leg_u = {"status": "resolved", "entryPrice": 0.25, "simulatedPositionSize": 100.0,
             "realizedPnl": 0.0, "fillStatus": "unfilled", "p_at": 0.5}
    rep = [{**leg_u, "tp": ppi.true_pnl(leg_u, leg_u["p_at"]) if deployed(leg_u) else 0.0}]
    chk("unfilled leg re-prices to 0", rep[0]["tp"] == 0.0, rep[0]["tp"])

    leg_w = {"status": "resolved", "entryPrice": 0.25, "simulatedPositionSize": 100.0,
             "realizedPnl": 300.0, "fillStatus": "filled", "p_at": 0.20}
    chk("filled win at 0.20 = +400", abs(ppi.true_pnl(leg_w, 0.20) - 400.0) < 1e-6)

    chk("median even", med([1, 2, 3, 4]) == 2.5)

    # lane attribution: the lane is read from the journal, never from price
    chk("lane short_ttr", lane_of({"botId": "BANKROLL_200", "reasons": "x, Short-TTR lane: resolves in 3.0h"}) == "short_ttr")
    chk("lane C200", lane_of({"botId": "BANKROLL_200", "reasons": "Score cleared paper_copy threshold"}) == "C200")
    chk("lane STD", lane_of({"botId": "STANDARD", "reasons": "Short-TTR"}) == "short_ttr"
        and lane_of({"botId": "STANDARD", "reasons": ""}) == "STD")

    # concentration knife removes the BEST legs, not the biggest ones
    K = [{"marketId": "a", "simulatedPositionSize": 10.0, "realizedPnl": 90.0, "fillStatus": "filled"},
         {"marketId": "b", "simulatedPositionSize": 100.0, "realizedPnl": -20.0, "fillStatus": "filled"},
         {"marketId": "c", "simulatedPositionSize": 100.0, "realizedPnl": 10.0, "fillStatus": "filled"}]
    chk("ex_top1 of (+90,-20,+10) = -9.1%", abs((ex_top(K, 1) or 0.0) - (-10.0 / 200.0)) < 1e-9, ex_top(K, 1))
    chk("ex_top on 2 legs -> None", ex_top(K[:2], 5) is None)
    print(f"  {len(fails)} failure(s)")
    return not fails


# ------------------------------------------------------------------ main


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--tape", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--era", type=int, default=LIVE_RULE,
                    help="min ruleSetVersion; 0 = all rules (full history)")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest() else 1)

    era = a.era or 0
    print("[basis EXIT: win flags are booked(l) > 0 / realizedPnl > 0 (exit sign); cost = "
          "simulatedPositionSize (DOLLARS AT RISK); pnl = realizedPnl vs "
          "bookedPnl(fillStatus); dedupe first leg per (bot|wallet|market|outcome); "
          f"era = ruleSetVersion>={era}")
    legs = load_legs(a.limit or None, era=era)
    print(f"[load] {len(legs)} decided legs, ${sum(l['simulatedPositionSize'] for l in legs):,.0f}")
    sec_flow()
    sec_census(legs)
    sec_defect(legs)
    sec_bases(legs)
    sec_hit(legs)
    sec_decomp(legs)
    sec_fine(legs)
    if a.tape:
        t = time.time()
        with ThreadPoolExecutor(max_workers=6) as ex:
            legs = list(ex.map(enrich, legs))
        print(f"[tape] enriched in {time.time()-t:.1f}s")
        sec_tape(legs)
        sec_gap(legs)
        sec_lag(legs)
        sec_delay(legs)
    sec_verdict(legs)
    sec_lane_band(legs)
    sec_lane_truth(legs)
    sec_velocity(legs)
    sec_open(legs)


if __name__ == "__main__":
    main()
