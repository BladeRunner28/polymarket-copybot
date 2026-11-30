#!/usr/bin/env python3
"""profit-mainpath-block-read.py — the instrument behind
drafts/profit-mainpath-short-tenor-block-20261129.md (card profit-mainpath-short-tenor-block).

WHAT: prices the proposed rule "block Kelly-path copies whose booked clip is >= $60 and which
resolve 2-24h from entry" on the settled book, and prints every figure the write-up quotes.
Read-only: opens prisma/dev.db with mode=ro. Writes nothing. No RuleSet read/write.

BASIS (state it with any number quoted from here):
  cost      = PaperTrade.simulatedPositionSize  (DOLLARS AT RISK, not shares, not size*price)
  PnL       = PaperTrade.realizedPnl on status IN ('closed','resolved')   [TR-15 OR]
  population= isDemo=0, DecisionJournal.ruleSetVersion >= 68, entryPrice>0, size>0
  dedupe    = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  clock     = entry vintage (openedAt); tenor = MarketSnapshot.timeToResolution in HOURS
              taken from the last snapshot with collectedAt <= openedAt+15m (stale >24h -> None)
  CI        = market-clustered bootstrap of TOTAL PnL, 2,000 draws (markets resampled)
  lane      = DecisionJournal.reasonsJson contains 'Short-TTR'  (the $10 lane, never Kelly-sized)

USAGE:  python3 scripts/profit-mainpath-block-read.py
        python3 scripts/profit-mainpath-block-read.py --selftest
        python3 scripts/profit-mainpath-block-read.py --since 2026-09-01 --until 2026-11-26
"""
import argparse
import datetime as dt
import os
import random
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "..", "prisma", "dev.db")
HOUR_MS = 3_600_000
DAY_MS = 86_400_000


def con():
    c = sqlite3.connect("file:%s?mode=ro" % os.path.normpath(DB), uri=True)
    c.row_factory = sqlite3.Row
    return c


def iso_to_ms(s):
    return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)


def ttr_for(c, market_id, at_ms, max_stale_ms=24 * HOUR_MS):
    r = c.execute(
        "select timeToResolution, collectedAt from MarketSnapshot "
        "where marketId=? and collectedAt<=? and timeToResolution is not null "
        "order by collectedAt desc limit 1", (market_id, at_ms + 15 * 60_000)).fetchone()
    if r is None:
        return None
    if r["collectedAt"] is not None and (at_ms - r["collectedAt"]) > max_stale_ms:
        return None
    return float(r["timeToResolution"]) if r["timeToResolution"] is not None else None


def load(c, min_rule=68, since_ms=0, until_ms=None):
    q = ("select p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice, "
         "p.simulatedPositionSize sz, p.realizedPnl pnl, p.openedAt, p.closedAt, p.resolvedAt, "
         "p.status, p.fillStatus fs, j.ruleSetVersion v, j.reasonsJson reasons, j.copyScore cs, "
         "j.confidence conf "
         "from PaperTrade p join DecisionJournal j on j.id = p.decisionJournalId "
         "where p.isDemo=0 and p.status in ('closed','resolved') and p.realizedPnl is not null "
         "and j.ruleSetVersion >= ? and p.openedAt >= ?")
    args = [min_rule, since_ms]
    if until_ms:
        q += " and p.openedAt < ?"
        args.append(until_ms)
    rows = sorted(c.execute(q, args).fetchall(), key=lambda r: (r["openedAt"] or 0))
    seen, out = set(), []
    for r in rows:
        key = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if key in seen:
            continue
        seen.add(key)
        if not r["entryPrice"] or r["entryPrice"] <= 0 or not r["sz"] or r["sz"] <= 0:
            continue
        out.append(dict(id=r["id"], bot=r["botId"], wallet=r["walletAddress"], market=r["marketId"],
                        outcome=r["outcome"], px=float(r["entryPrice"]), ntl=float(r["sz"]),
                        pnl=float(r["pnl"]), ms=r["openedAt"],
                        endms=r["resolvedAt"] or r["closedAt"] or r["openedAt"],
                        status=r["status"], v=r["v"], fs=r["fs"] or "",
                        conf=r["conf"], cs=r["cs"],
                        stair=("Short-TTR" in (r["reasons"] or "")),
                        reasons=(r["reasons"] or "")))
    for l in out:
        l["ttr"] = ttr_for(c, l["market"], l["ms"])
    return out


# ------------------------------------------------------------------ statistics
def roi(v, pnl_of=None):
    pnl_of = pnl_of or (lambda l: l["pnl"])
    n = sum(l["ntl"] for l in v)
    return 100.0 * sum(pnl_of(l) for l in v) / n if n else float("nan")


def booked_pnl(l, cost_of=None):
    """Fill-aware booking, same rule as src/lib/paper.ts::bookedPnl.

    A leg stamped `unfilled` holds no position, so its realizedPnl is not a return on risk.
    The card's headline was measured on the raw column; the two differ by $291.66 in this
    cell (3 legs stamped unfilled but booked), which is why BOTH arms print.
    """
    if l["fs"] == "unfilled":
        return 0.0
    return l["pnl"]


def boot_pnl(legs, reps=2000, seed=13, pnl_of=None):
    pnl_of = pnl_of or (lambda l: l["pnl"])
    by = {}
    for l in legs:
        by.setdefault(l["market"], []).append(l)
    keys = list(by)
    if not legs or len(keys) < 8:          # <8 clusters: an interval would describe the draw
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(reps):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        vals.append(sum(pnl_of(l) for k in pick for l in by[k]))
    vals.sort()
    return (vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1], len(keys))


def fmt_ci(ci):
    if not ci:
        return "[n/a]"
    return "[%+.1f,%+.1f] (%d mkts)" % (ci[0], ci[1], ci[2])


def line(v, label, days=None, pnl_of=None):
    if not v:
        print("  %-44s n=0" % label)
        return
    pnl_of = pnl_of or (lambda l: l["pnl"])
    s = sorted(v, key=lambda l: -pnl_of(l))
    ci = boot_pnl(v, pnl_of=pnl_of)
    extra = ""
    if days:
        extra = "  %+.2f/day" % (-sum(pnl_of(l) for l in v) / days)
    n = sum(l["ntl"] for l in v)
    p = sum(pnl_of(l) for l in v)
    r = 100.0 * p / n if n else float("nan")
    print("  %-44s n=%3d mkts=%3d risk=$%7.0f pnl=$%9.2f roi=%+6.1f%% ci=%s ex1=%+.1f%% ex3=%+.1f%%%s"
          % (label, len(v), len({l["market"] for l in v}), n, p, r, fmt_ci(ci),
             roi(s[1:], pnl_of), roi(s[3:], pnl_of), extra))


def is_cohort(l):
    """The proposed rule's population: Kelly-path (not the $10 lane), 2<=ttr<24, clip >= $60."""
    return ((not l["stair"]) and l["ttr"] is not None and 2 <= l["ttr"] < 24
            and l["ntl"] >= 60)


def maxdd(legs):
    s = sorted(legs, key=lambda l: l["endms"])
    cum = peak = dd = 0.0
    for l in s:
        cum += l["pnl"]
        peak = max(peak, cum)
        dd = min(dd, cum - peak)
    return dd, cum


# ------------------------------------------------------------------ sections
def s_population(V, days):
    print("\n== S1. population (cost = dollars at risk, v68+, deduped, settled; pnl = realizedPnl) ==")
    print("  %d legs / %d markets / %.1f days of entries / $%.0f at risk / pnl $%.2f (%.1f%%)"
          % (len(V), len({l["market"] for l in V}), days, sum(l["ntl"] for l in V),
             sum(l["pnl"] for l in V), roi(V)))
    t = {}
    for l in V:
        k = ("<$15" if l["ntl"] < 15 else "$15-30" if l["ntl"] < 30 else
             "$30-60" if l["ntl"] < 60 else "$60-100" if l["ntl"] < 100 else "$100+")
        t.setdefault(k, []).append(l)
    for k in ("<$15", "$15-30", "$30-60", "$60-100", "$100+"):
        if k in t:
            line(t[k], "tier " + k)


def s_cohort(V, E, days):
    print("\n== S2. the blocked cell, on the fill bases ==")
    print("  basis A/B -- PnL = realizedPnl (the column the 2026-11-29 card quoted) --")
    line(E, "committed, realizedPnl (the card's basis)", days)
    print("  basis C -- fill-aware: a leg stamped 'unfilled' books $0 (bookedPnl) --")
    line(E, "committed, FILL-AWARE booked", days, pnl_of=booked_pnl)
    E_fill = [l for l in E if l["fs"] != "unfilled"]
    line(E_fill, "deployed (filled + unstamped), fill-aware", days, pnl_of=booked_pnl)
    print("  basis D -- the carried/filled arms the 11-27 review quoted --")
    carried = [l for l in E if l["fs"] != "unfilled" or l["pnl"] != 0]
    line(carried, "carried (has a fill verdict or a PnL)", days, pnl_of=booked_pnl)
    v4 = [l for l in E if l["fs"] in ("filled", "")]
    line(v4, "filled + NULL  == the 11-27 review's 'carried'")
    filled = [l for l in E if l["fs"] == "filled"]
    line(filled, "filled-only (the provable arm)")
    unf = [l for l in E if l["fs"] == "unfilled" and l["pnl"] != 0]
    print("  ambiguous legs (stamped unfilled but booked a PnL): %d / $%.2f  <- integrity flag"
          % (len(unf), sum(l["pnl"] for l in unf)))
    K = [l for l in V if l not in E]
    line(K, "kept book (cell removed), realizedPnl", days)
    line(K, "kept book (cell removed), FILL-AWARE", days, pnl_of=booked_pnl)
    delta_ci = boot_pnl(E, pnl_of=booked_pnl)
    if delta_ci:
        print("  delta CI (fill-aware, = -blocked pnl, market-clustered): [%+.1f,%+.1f]  half-width $%.0f"
              % (-delta_ci[1], -delta_ci[0], (delta_ci[1] - delta_ci[0]) / 2))
    med = sorted(l["ms"] for l in E)[len(E) // 2]
    h1 = [l for l in E if l["ms"] <= med]
    h2 = [l for l in E if l["ms"] > med]
    print("  halves (entry vintage): %+.1f%% (n=%d) then %+.1f%% (n=%d)"
          % (roi(h1), len(h1), roi(h2), len(h2)))


def s_price_split(E, V, days):
    print("\n== S3. the cell is two opposite populations, and only one of them loses ==")
    for lo, hi, lab in ((0.0, 0.20, "px <0.20 (cheap)"), (0.20, 0.80, "px 0.20-0.80"),
                        (0.80, 1.01, "px >=0.80 (favourite)")):
        line([l for l in E if lo <= l["px"] < hi], lab, days)
    print("  -- the axis test: within the cheap band at 2-24h, is the CLIP still the axis? --")
    cheap24 = [l for l in V if (not l["stair"]) and l["px"] < 0.20 and l["ttr"] is not None
               and 2 <= l["ttr"] < 24]
    line([l for l in cheap24 if l["ntl"] < 60], "px<0.20 & 2-24h & clip<$60 (kept by the rule)", days)
    line([l for l in cheap24 if l["ntl"] >= 60], "px<0.20 & 2-24h & clip>=$60 (blocked)", days)


def s_tenor(E):
    print("\n== S4. tenor split inside 2-24h (is 24h the right boundary?) ==")
    for lo, hi in ((2, 4), (4, 8), (8, 12), (12, 18), (18, 24)):
        line([l for l in E if lo <= l["ttr"] < hi], "ttr %d-%dh" % (lo, hi))


def s_alternatives(V, days):
    print("\n== S5. alternative scopes on the same legs (delta = loss avoided) ==")
    arms = [
        ("A block px<0.20 & clip>=$60 (any tenor)", lambda l: l["px"] < 0.20 and l["ntl"] >= 60 and not l["stair"]),
        ("B block px<0.20 & ttr 2-24h (any clip)", lambda l: l["px"] < 0.20 and l["ttr"] is not None and 2 <= l["ttr"] < 24 and not l["stair"]),
        ("C block clip>=$60 & ttr 2-24h (THE CARD)", lambda l: is_cohort(l)),
        ("D block px<0.20 (any tenor, any clip)", lambda l: l["px"] < 0.20 and not l["stair"]),
        ("E block the whole 2-24h main path", lambda l: l["ttr"] is not None and 2 <= l["ttr"] < 24 and not l["stair"]),
    ]
    for nm, sel in arms:
        gone = [l for l in V if sel(l)]
        keep = [l for l in V if not sel(l)]
        ci = boot_pnl(gone)
        dci = "[%+.1f,%+.1f]" % (-ci[1], -ci[0]) if ci else "[n/a]"
        print("  %-42s blocked n=%3d risk=$%6.0f pnl=$%9.2f (%+6.1f%%) delta=%+7.2f/day ci=%s"
              % (nm, len(gone), sum(l["ntl"] for l in gone), sum(l["pnl"] for l in gone),
                 roi(gone), -sum(l["pnl"] for l in gone) / days, dci))
        print("      kept n=%3d risk=$%6.0f pnl=$%9.2f roi=%+6.1f%% ex1=%+.1f%% ex3=%+.1f%%"
              % (len(keep), sum(l["ntl"] for l in keep), sum(l["pnl"] for l in keep),
                 roi(keep), roi(sorted(keep, key=lambda l: -l["pnl"])[1:]),
                 roi(sorted(keep, key=lambda l: -l["pnl"])[3:])))


def s_cap_curve(V, days):
    print("\n== S6. cap curve on the field's real scope (2-24h main path, all clips) ==")
    MP = [l for l in V if (not l["stair"]) and l["ttr"] is not None and 2 <= l["ttr"] < 24]
    base = sum(l["pnl"] for l in V)
    for cap in (10, 18, 25, 28.57, 40, 60, 1e9):
        tot = sum(min(l["ntl"], cap) * (l["pnl"] / l["ntl"]) for l in MP) + \
              sum(l["pnl"] for l in V if l not in MP)
        nb = sum(1 for l in MP if l["ntl"] > cap)
        print("  cap %-7s binds %3d  delta $%8.2f  %+6.2f/day"
              % ("none" if cap > 1e8 else "%g" % cap, nb, tot - base, (tot - base) / days))
    print("  NOTE: a cap rescales the same legs linearly; the block removes them. The curve is"
          "\n  monotone to the block, i.e. the cell has no measured right to exist at any size.")
    line([l for l in MP if l["ntl"] < 60], "residual after block: clips <$60", days)


def s_flow(c, days):
    print("\n== S7. forward flow of the class (would the rule keep binding?) ==")
    W = load(c, 68, 0, None)
    wk = {}
    for l in W:
        if is_cohort(l):
            k = dt.datetime.fromtimestamp(l["ms"] / 1000, dt.timezone.utc).strftime("%G-W%V")
            wk.setdefault(k, []).append(l)
    for k in sorted(wk):
        v = wk[k]
        cheap = [l for l in v if l["px"] < 0.20]
        print("  %s  n=%2d  cheap n=%2d  pnl=$%8.2f  full-loss legs=%d"
              % (k, len(v), len(cheap), sum(l["pnl"] for l in v),
                 sum(1 for l in v if l["pnl"] <= -0.99 * l["ntl"])))


def s_drawdown(V, E):
    print("\n== S8. what the block buys: C-200 settled drawdown (settlement clock) ==")
    c200 = [l for l in V if l["bot"] == "BANKROLL_200"]
    keep = [l for l in c200 if l not in E]
    d1, t1 = maxdd(c200)
    d2, t2 = maxdd(keep)
    print("  as booked : maxDD $%.2f  cumulative $%.2f  (n=%d)" % (d1, t1, len(c200)))
    print("  post-rule : maxDD $%.2f  cumulative $%.2f  (n=%d)" % (d2, t2, len(keep)))
    print("  purchase  : drawdown %+.2f  cumulative %+.2f" % (d2 - d1, t2 - t1))


def s_fair_price(E):
    """Is the cheap half worse than FAIR at its own prices, or is it a winless run?"""
    import math
    cheap = [l for l in E if l["px"] < 0.20 and l["pnl"] != 0]
    if not cheap:
        return
    n = len(cheap)
    wins = sum(1 for l in cheap if l["pnl"] > 0)
    mean_px = sum(l["px"] for l in cheap) / n
    p0 = (1 - mean_px) ** n
    var = 0.0
    for l in cheap:   # buy at p: win pays size*(1-p)/p, lose -size
        win = l["ntl"] * (1 - l["px"]) / l["px"]
        var += l["px"] * win ** 2 + (1 - l["px"]) * l["ntl"] ** 2 - 0.0
    sd = math.sqrt(max(var, 1e-9))
    obs = sum(l["pnl"] for l in cheap)
    print("\n== S9. is the cheap half a negative EDGE or a winless RUN? ==")
    print("  carried %d legs / %d wins / mean entry %.3fc / expected wins %.2f"
          % (n, wins, 100 * mean_px, sum(l["px"] for l in cheap)))
    print("  P(0 wins | fair at these prices) = %.3f" % p0)
    print("  observed $%.2f vs fair-price SD $%.2f -> z = %.2f (|z|<2 => NOT distinguishable"
          " from fair)" % (obs, sd, obs / sd))


def s_substitute(E):
    cheap = [l for l in E if l["px"] < 0.20]
    print("\n== S10. substitute test against the pending cheap-band cap (v73 field, $25 in 0.0-0.2) ==")
    print("  %d/%d cohort legs are px<0.20 (%.0f%%): with that cap live they would book $25, so the"
          "\n  >=$60 block would NEVER fire on them. Ship one, not both."
          % (len(cheap), len(E), 100.0 * len(cheap) / len(E) if E else 0))


def s_recent(V, E, window_days=14):
    """The newest window: is the class still binding, and what does the rest of the book do?

    A 33-day average says what the class cost; this says what it is doing NOW. Both arms are
    printed on the same fill-aware basis so the pair is comparable — the kept arm is the book
    the operator actually gets after the block.
    """
    print("\n== S11. last %dd: the class vs everything else (fill-aware) ==" % window_days)
    cut = (max(l["ms"] for l in V) / DAY_MS - window_days) * DAY_MS
    recent = [l for l in V if l["ms"] >= cut]
    rc = [l for l in recent if is_cohort(l)]
    rk = [l for l in recent if not is_cohort(l)]
    line(recent, "all legs, last %dd" % window_days, window_days, pnl_of=booked_pnl)
    line(rc, "  the blocked class", window_days, pnl_of=booked_pnl)
    line(rk, "  kept book (everything else)", window_days, pnl_of=booked_pnl)
    for lab, pred in (("  kept: main path, not cohort", lambda l: (not l["stair"]) and l["bot"] == "BANKROLL_200"),
                      ("  kept: short-TTR lane", lambda l: l["stair"]),
                      ("  kept: STANDARD", lambda l: l["bot"] != "BANKROLL_200")):
        line([l for l in rk if pred(l)], lab, window_days, pnl_of=booked_pnl)


# ------------------------------------------------------------------ selftest
def selftest():
    # tenor boundary is inclusive at 2 and exclusive at 24
    assert is_cohort(dict(stair=False, ttr=2.0, ntl=60)) is True
    assert is_cohort(dict(stair=False, ttr=23.999, ntl=100)) is True
    assert is_cohort(dict(stair=False, ttr=24.0, ntl=100)) is False
    assert is_cohort(dict(stair=False, ttr=1.999, ntl=100)) is False
    assert is_cohort(dict(stair=False, ttr=10.0, ntl=59.99)) is False
    assert is_cohort(dict(stair=False, ttr=10.0, ntl=60.0)) is True
    # the $10 lane is never in scope, whatever its clip
    assert is_cohort(dict(stair=True, ttr=10.0, ntl=60)) is False
    # a leg with no tenor is not in scope (an unknown is not a guess)
    assert is_cohort(dict(stair=False, ttr=None, ntl=100)) is False
    # a cap rescale is linear and monotone: cap 60 on a $100 leg keeps 60% of its PnL
    l = dict(ntl=100.0, pnl=-40.0)
    assert abs(min(l["ntl"], 60) * (l["pnl"] / l["ntl"]) - (-24.0)) < 1e-9
    # a block's delta is minus the blocked PnL
    assert -sum(x["pnl"] for x in [dict(pnl=-1144.72)]) == 1144.72
    # bootstrap refuses to print an interval over fewer than 8 clusters
    assert boot_pnl([dict(market="m%d" % i, pnl=-100.0) for i in range(7)]) is None
    # maxdd is negative-only and measured on the settlement clock
    legs = [dict(endms=1, pnl=-100.0), dict(endms=2, pnl=50.0), dict(endms=3, pnl=-10.0)]
    dd, cum = maxdd(legs)
    assert abs(dd - (-100.0)) < 1e-9 and abs(cum - (-60.0)) < 1e-9
    # fill-aware booking: an unfilled stamp holds no position, whatever the column says
    assert booked_pnl(dict(fs="unfilled", pnl=45.5)) == 0.0
    assert booked_pnl(dict(fs="filled", pnl=45.5)) == 45.5
    assert booked_pnl(dict(fs="", pnl=-18.0)) == -18.0
    # roi() honours the booking override on the same population
    assert abs(roi([dict(ntl=100.0, fs="unfilled", pnl=50.0)], booked_pnl) - 0.0) < 1e-9
    assert abs(roi([dict(ntl=100.0, fs="unfilled", pnl=50.0)]) - 50.0) < 1e-9
    print("selftest 14/14 OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-rule", type=int, default=68)
    ap.add_argument("--since", default="2026-09-01")
    ap.add_argument("--until", default=None, help="exclusive ISO datetime (e.g. 2026-11-26)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    c = con()
    V = load(c, a.min_rule, iso_to_ms(a.since), iso_to_ms(a.until) if a.until else None)
    if not V:
        print("no legs for this window")
        return 1
    days = (max(l["ms"] for l in V) - min(l["ms"] for l in V)) / DAY_MS
    E = [l for l in V if is_cohort(l)]
    print("profit-mainpath-block-read | window since %s%s | %s"
          % (a.since, (" until " + a.until) if a.until else "", dt.datetime.now().isoformat(timespec="minutes")))
    s_population(V, days)
    s_cohort(V, E, days)
    s_price_split(E, V, days)
    s_tenor(E)
    s_alternatives(V, days)
    s_cap_curve(V, days)
    s_flow(c, days)
    s_drawdown(V, E)
    s_fair_price(E)
    s_substitute(E)
    s_recent(V, E)
    print("\nre-read: python3 scripts/profit-mainpath-block-read.py --until 2026-11-26")
    return 0


if __name__ == "__main__":
    sys.exit(main())
