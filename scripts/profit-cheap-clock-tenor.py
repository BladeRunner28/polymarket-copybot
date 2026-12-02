#!/usr/bin/env python3
"""
CHEAP CELL — CLOCK FRAGILITY AND THE TENOR SPLIT.

WHY THIS EXISTS
---------------
drafts/profit-recs-20261201.md (R1) applied a two-part decision rule to the C-200 cheap cell
(entry < $0.20):  (a) the cell's 21d loss exceeds 10% of the $1,900 lane principal, AND
(b) a $10 cap removes >= 50% of the modelled cell loss.

Re-run one day later on the same committed instrument (scripts/profit-cheap-cap-read.py) the
cell's 21d line reads -$47.77 (-2.5%) instead of -$275.22 (-10.4%), while the 34d line is
unchanged (-$851.18 on $4,668). At a $100 uniform clip the 21d notional is 100 x n, so a fixed
n=19 does NOT prove a fixed leg set -- the window rolled one day and swapped legs. Clause (a)
therefore flipped from met to not-met without a single new leg of evidence.

That is a clock problem, and it decides whether R1 is actionable as written. This instrument:

  S0  reproduces the 34d cell exactly (same loader, same lane, same dedupe) as a guard against
      quoting a different population,
  S1  prints the cell's PnL per open-day,
  S2  walks the 21d endpoint back 16 days: how much the SAME clause swings on window edges alone,
  S3  splits the cell on the structural tenors -- ttr < 24h, 24-168h, >= 168h (= staleExitHardHours,
      above which a leg cannot resolve inside the hold) -- because the file that closed
      `profit-residual-cheap-longdated-clip` measured the >= 24h cheap tier POSITIVE (+24.16% on
      9 carried legs), the opposite sign from the cell as a whole,
  S4  prices the cap ladder under a PRICE-ONLY rule (R1 as written) beside TENOR-AWARE rules
      (cap only where ttr < 24h; cap only where ttr >= 24h; skip the short-tenor slice),
  S5  the forward mix: C-200-lane legs opened in the last 14d, by band x tenor,
  S6  the Short-TTR channel's cheap legs, which are a DIFFERENT lane and are excluded from every
      cell above (they are why a botId-only filter reads 150 legs where the cell reads 49).

BASIS (identical to scripts/profit-cheap-cap-read.py)
  cost     = PaperTrade.simulatedPositionSize  (DOLLARS AT RISK; never size*entryPrice)
  pnl      = fill-aware booked (fillStatus='unfilled' books 0.00); 'carried' = realizedPnl as stored
  pop      = isDemo=0, status in (closed,resolved), DecisionJournal.ruleSetVersion >= 68
  lane     = reasonsJson contains 'Short-TTR' -> channel 'short_ttr'; else botId
  dedupe   = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  cell     = lane C-200, entryPrice < 0.20
  ttr      = MarketSnapshot.timeToResolution at dispatch (hours), max staleness 24h
  CI       = market-clustered bootstrap of TOTAL PnL, 2,000 draws
READ-ONLY: file:prisma/dev.db?mode=ro. No RuleSet read or write, no prisma write, nothing applied.

RUN  python3 scripts/profit-cheap-clock-tenor.py [--selftest]
"""
import argparse
import datetime
import os
import random
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "prisma", "dev.db")
LIVE_RULE = 68
CHEAP_HI = 0.20
HARD_AGE_H = 168.0   # RuleSet v74 staleExitHardHours
DAY_MS = 86_400_000


def con():
    c = sqlite3.connect("file:%s?mode=ro" % os.path.normpath(DB), uri=True)
    c.row_factory = sqlite3.Row
    return c


def booked(fs, pnl):
    return 0.0 if fs == "unfilled" else (pnl or 0.0)


def ttr_for(c, market_id, at_ms, max_stale_ms=24 * 3_600_000):
    row = c.execute(
        "select timeToResolution, collectedAt from MarketSnapshot "
        "where marketId=? and collectedAt<=? and timeToResolution is not null "
        "order by collectedAt desc limit 1",
        (market_id, at_ms + 15 * 60_000),
    ).fetchone()
    if row is None:
        return None
    if row["collectedAt"] is not None and (at_ms - row["collectedAt"]) > max_stale_ms:
        return None
    return float(row["timeToResolution"]) if row["timeToResolution"] is not None else None


def load():
    c = con()
    q = ("select p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice, "
         "p.simulatedPositionSize sz, p.realizedPnl pnl, p.openedAt, p.fillStatus fs, "
         "p.status st, p.closedAt cat, p.resolvedAt rat, "
         "j.ruleSetVersion rv, j.reasonsJson reasons "
         "from PaperTrade p join DecisionJournal j on j.id = p.decisionJournalId "
         "where p.isDemo = 0 and p.status in ('closed','resolved') and j.ruleSetVersion >= ? "
         "order by p.openedAt")
    out = []
    for r in c.execute(q, (LIVE_RULE,)).fetchall():
        if not r["entryPrice"] or r["entryPrice"] <= 0 or not r["sz"] or r["sz"] <= 0:
            continue
        stair = "Short-TTR" in (r["reasons"] or "")
        out.append(dict(bot=r["botId"], wallet=r["walletAddress"], market=r["marketId"],
                        outcome=r["outcome"], px=float(r["entryPrice"]), ntl=float(r["sz"]),
                        carried=float(r["pnl"] or 0.0), b=booked(r["fs"], r["pnl"]),
                        op=int(r["openedAt"]), fs=r["fs"],
                        st=r["st"], cat=r["cat"], rat=r["rat"],
                        lane="short_ttr" if stair else ("STANDARD" if r["botId"] == "STANDARD" else "C-200")))
    seen, ded = set(), []
    for l in sorted(out, key=lambda x: x["op"]):
        k = (l["bot"], l["wallet"], l["market"], l["outcome"])
        if k in seen:
            continue
        seen.add(k)
        ded.append(l)
    c.close()
    return ded


def with_ttr(legs):
    c = con()
    for l in legs:
        l["ttr"] = ttr_for(c, l["market"], l["op"])
    c.close()
    return legs


def boot_ci(rows, key="b", n=2000, seed=11):
    bym = {}
    for r in rows:
        bym.setdefault(r["market"], []).append(r[key])
    ks = list(bym)
    if len(ks) < 8:
        return None
    tot = sum(sum(v) for v in bym.values())
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        s = 0.0
        for _ in ks:
            s += sum(bym[ks[rnd.randrange(len(ks))]])
        out.append(s - tot)
    out.sort()
    return out[int(.025 * n)], out[int(.975 * n)]


def stats(cell, key="b"):
    risk = sum(x["ntl"] for x in cell)
    pnl = sum(x[key] for x in cell)
    top = sorted(cell, key=lambda x: -x[key])
    return dict(n=len(cell), risk=risk, pnl=pnl, roi=(pnl / risk if risk else 0.0),
                ex3=(pnl - sum(x[key] for x in top[:3])) if top else 0.0,
                filled=sum(1 for x in cell if x["fs"] == "filled"),
                ci=boot_ci(cell, key=key))


def cap_shadow(cell, cap, pred=None, key="b"):
    v, bind = 0.0, 0
    for l in cell:
        if l["ntl"] > cap and (pred is None or pred(l)):
            v += l[key] * cap / l["ntl"]
            bind += 1
        else:
            v += l[key]
    return v, bind


def day(ms, tz_off_h=-6):
    return (ms + tz_off_h * 3_600_000) // DAY_MS


def iso(ms):
    return datetime.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m-%d")


def fmt_ci(ci, total=0.0):
    return ("[%+.0f,%+.0f]" % (total + ci[0], total + ci[1])) if ci else "n/a"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        assert booked("unfilled", -55.0) == 0.0
        assert booked("filled", -55.0) == -55.0
        assert booked(None, 12.5) == 12.5
        cell = [dict(ntl=100.0, b=-100.0, ttr=5.0), dict(ntl=80.0, b=40.0, ttr=300.0)]
        v, bind = cap_shadow(cell, 10, pred=lambda l: (l["ttr"] or 0) < 24)
        assert bind == 1 and abs(v - (-10.0 + 40.0)) < 1e-9, v     # short leg capped to 10% of -100
        v, bind = cap_shadow(cell, 10, pred=lambda l: (l["ttr"] or 0) > 24)
        assert bind == 1 and abs(v - (-100.0 + 5.0)) < 1e-9, v     # long leg capped, short untouched
        v, bind = cap_shadow(cell, 10)
        assert bind == 2 and abs(v - (-10.0 + 5.0)) < 1e-9, v
        v, bind = cap_shadow(cell, 10, pred=lambda l: l["ttr"] is None)
        assert bind == 0 and abs(v - (-60.0)) < 1e-9, v            # unknown ttr is never capped
        print("selftest OK")
        return

    L = load()
    newest = max(x["op"] for x in L)
    span = (newest - min(x["op"] for x in L)) / float(DAY_MS)
    allcheap = [l for l in L if l["lane"] == "C-200" and l["px"] < CHEAP_HI]
    cell = with_ttr(list(allcheap))

    print("BASIS cost=simulatedPositionSize($ at risk) pnl=fill-aware booked CI=market-clustered 2,000")
    print("live era: %d deduped settled legs, %.1f days, $%.0f risk, $%.2f booked"
          % (len(L), span, sum(x["ntl"] for x in L), sum(x["b"] for x in L)))

    # ---------------- S0
    s = stats(cell)
    print("\nS0  REPRODUCTION of drafts/profit-recs-20261201.md S2, 34d cell")
    print("    cell (lane C-200, px<0.20): %d legs  $%.2f  $%.2f  (%.1f%%)  clip/leg $%.1f"
          % (s["n"], s["risk"], s["pnl"], 100 * s["roi"], s["risk"] / s["n"] if s["n"] else 0))
    print("    target from 2026-12-01: 49 legs  $4668  $-851.18  -18.2%%   -> %s"
          % ("MATCH" if (s["n"] == 49 and abs(s["pnl"] + 851.18) < 0.5) else "DOES NOT MATCH"))
    for label, d in (("21d", 21), ("7d", 7)):
        sub = [l for l in cell if l["op"] >= newest - d * DAY_MS]
        st = stats(sub)
        print("    %-5s %2d legs $%.0f  $%+.2f  (%+.1f%%)   [2026-12-01 read: 21d -275.22 -10.4%% / 7d -100.00 -12.5%%]"
              % (label, st["n"], st["risk"], st["pnl"], 100 * st["roi"]) if d == 21 else
              "    %-5s %2d legs $%.0f  $%+.2f  (%+.1f%%)"
              % (label, st["n"], st["risk"], st["pnl"], 100 * st["roi"]))

    # ---------------- S1
    print("\nS1  cell PnL by OPEN day (local CST), so no window edge can hide a day")
    byday = {}
    for l in cell:
        byday.setdefault(day(l["op"]), []).append(l)
    for d in sorted(byday):
        rr = byday[d]
        print("    %s  n=%2d  $%7.2f  pnl $%+8.2f" % (iso(d * DAY_MS), len(rr),
              sum(x["ntl"] for x in rr), sum(x["b"] for x in rr)))

    # ---------------- S2
    print("\nS2  rolling 21d window, endpoint walking back from today "
          "(clause (a) = loss > 10% of the $1,900 principal = -$190)")
    for k in range(0, 16):
        end = newest - k * DAY_MS
        win = [l for l in cell if end - 21 * DAY_MS <= l["op"] < end]
        if not win:
            continue
        pnl = sum(x["b"] for x in win)
        risk = sum(x["ntl"] for x in win)
        print("    end %s  n=%2d  $%6.0f  pnl $%+8.2f  (%+6.1f%%)  clause(a) %s"
              % (iso(end), len(win), risk, pnl, 100 * pnl / risk if risk else 0,
                 "MET" if pnl < -190 else "not met"))

    # ---------------- S3
    print("\nS3  the cell split at the structural tenors (ttr at dispatch, hours)")
    unknown = [l for l in cell if l["ttr"] is None]
    if unknown:
        print("    ttr unknown: %d legs / $%.2f / $%.2f" % (len(unknown),
              sum(x["ntl"] for x in unknown), sum(x["b"] for x in unknown)))
    for name, f in (("<24h", lambda t: t < 24),
                    ("24-168h", lambda t: 24 <= t < HARD_AGE_H),
                    (">=168h (cannot resolve in hold)", lambda t: t >= HARD_AGE_H)):
        sub = [l for l in cell if l["ttr"] is not None and f(l["ttr"])]
        if not sub:
            print("    %-32s n=0" % name)
            continue
        st, car = stats(sub), stats(sub, key="carried")
        print("    %-32s n=%2d $%6.0f pnl $%+8.2f (%+6.1f%%) filled %2d/%2d carried $%+8.2f CI %s"
              % (name, st["n"], st["risk"], st["pnl"], 100 * st["roi"], st["filled"], st["n"],
                 car["pnl"], fmt_ci(st["ci"], st["pnl"])))
        print("    %-32s   mean entry px %.3f (break-even hit = that)  ex-top-3 $%+.2f"
              % ("", sum(x["px"] for x in sub) / len(sub), st["ex3"]))

    # ---------------- S4
    print("\nS4  cap ladder on the SAME cell (linear rescale; no re-selection, no fill-rate change)")
    base = s["pnl"]
    print("    base $%.2f   (34d = %.1f days, so $/day = delta / %.1f)" % (base, span, span))
    for cap in (10, 25, 40):
        v, nb = cap_shadow(cell, cap)
        print("      PRICE-ONLY (R1 as written)     $%2d: $%+8.2f  delta $%+8.2f (%+.2f $/day)  binds %d"
              % (cap, v, v - base, (v - base) / span, nb))
    for cap in (10, 25, 40):
        v, nb = cap_shadow(cell, cap, pred=lambda l: l["ttr"] is not None and l["ttr"] < 24)
        print("      only where ttr<24h             $%2d: $%+8.2f  delta $%+8.2f (%+.2f $/day)  binds %d"
              % (cap, v, v - base, (v - base) / span, nb))
    for cap in (10, 25, 40):
        v, nb = cap_shadow(cell, cap, pred=lambda l: l["ttr"] is not None and l["ttr"] >= 24)
        print("      only where ttr>=24h            $%2d: $%+8.2f  delta $%+8.2f (%+.2f $/day)  binds %d"
              % (cap, v, v - base, (v - base) / span, nb))
    v = sum(l["b"] for l in cell if not (l["ttr"] is not None and l["ttr"] < 24))
    nskip = sum(1 for l in cell if l["ttr"] is not None and l["ttr"] < 24)
    print("      SKIP the ttr<24h slice               $%+8.2f  delta $%+8.2f (%+.2f $/day)  removes %d legs"
          % (v, v - base, (v - base) / span, nskip))

    # ---------------- S5
    print("\nS5  FORWARD mix: lane C-200 legs OPENED in the last 14d (settled + open), by band x tenor")
    c = con()
    rows = c.execute(
        "select p.entryPrice px, p.openedAt op, p.marketId m, p.status st, p.simulatedPositionSize sz, "
        "p.botId b, p.walletAddress w, p.outcome o, j.reasonsJson reasons "
        "from PaperTrade p join DecisionJournal j on j.id=p.decisionJournalId "
        "where p.isDemo=0 and p.botId='BANKROLL_200' and p.openedAt >= ?", (newest - 14 * DAY_MS,)
    ).fetchall()
    c.close()
    seen, fwd = set(), []
    for r in sorted(rows, key=lambda x: x["op"]):
        k = (r["b"], r["w"], r["m"], r["o"])
        if k in seen or not r["px"] or "Short-TTR" in (r["reasons"] or ""):
            continue
        seen.add(k)
        fwd.append(dict(px=float(r["px"]), op=int(r["op"]), ntl=float(r["sz"] or 0),
                        market=r["m"], st=r["st"]))
    with_ttr(fwd)
    for bname, bf in (("<0.20", lambda p: p < 0.20), ("0.20-0.40", lambda p: 0.20 <= p < 0.40),
                      ("0.40+", lambda p: p >= 0.40)):
        for tname, tf in (("ttr<24h", lambda t: t is not None and t < 24),
                          ("24-168h", lambda t: t is not None and 24 <= t < HARD_AGE_H),
                          (">=168h", lambda t: t is not None and t >= HARD_AGE_H),
                          ("ttr?", lambda t: t is None)):
            sub = [l for l in fwd if bf(l["px"]) and tf(l["ttr"])]
            if not sub:
                continue
            print("    %-9s %-9s n=%2d  $%7.2f  clip/leg $%5.1f  (%d open / %d settled)"
                  % (bname, tname, len(sub), sum(x["ntl"] for x in sub),
                     sum(x["ntl"] for x in sub) / len(sub),
                     sum(1 for x in sub if x["st"] == "open"),
                     sum(1 for x in sub if x["st"] != "open")))

    # ---------------- S6
    print("\nS6  CONTEXT, a different lane: short_ttr cheap legs (excluded from every cell above)")
    st6 = [l for l in with_ttr([x for x in L if x["lane"] == "short_ttr" and x["px"] < CHEAP_HI])]
    if st6:
        r = stats(st6)
        print("    px<0.20 short_ttr: n=%d $%.0f pnl $%+.2f (%+.1f%%) clip/leg $%.1f CI %s"
              % (r["n"], r["risk"], r["pnl"], 100 * r["roi"], r["risk"] / r["n"], fmt_ci(r["ci"])))

    # ---------------- S7
    print("\nS7  DECOMPOSITION of the cell: clip tier x tenor (same 49 legs)")
    print("    %-22s %3s %7s %10s %8s" % ("clip x tenor", "n", "$risk", "pnl", "ROI"))
    for cname, cf in (("clip >= $60", lambda l: l["ntl"] >= 60), ("clip <  $60", lambda l: l["ntl"] < 60)):
        for tname, tf in (("ttr<24h", lambda t: t is not None and t < 24),
                          ("24-168h", lambda t: t is not None and 24 <= t < HARD_AGE_H),
                          (">=168h", lambda t: t is not None and t >= HARD_AGE_H),
                          ("ttr?", lambda t: t is None)):
            sub = [l for l in cell if cf(l) and tf(l["ttr"])]
            if not sub:
                continue
            r = stats(sub)
            print("    %-22s %3d %7.0f %+10.2f %+7.1f%%"
                  % (cname + " " + tname, r["n"], r["risk"], r["pnl"], 100 * r["roi"]))

    # ---------------- S8
    V74 = 1796134665000
    try:
        c = con()
        row = c.execute("select createdAt from RuleSet where version=74").fetchone()
        c.close()
        if row and row["createdAt"]:
            V74 = int(row["createdAt"])
    except Exception:
        pass
    post = [l for l in cell if l["op"] >= V74]
    print("\nS8  FORWARD after v74 (openedAt >= %s): cheap-cell openings" % iso(V74))
    if not post:
        print("    n=0 -- the cell has opened nothing since the block went live.")
    r = stats(post)
    print("    n=%d  $%.0f  pnl $%+.2f  clip/leg $%.1f  ttr<24h %d / >=24h %d"
          % (r["n"], r["risk"], r["pnl"], r["risk"] / r["n"] if r["n"] else 0,
             sum(1 for l in post if l["ttr"] is not None and l["ttr"] < 24),
             sum(1 for l in post if l["ttr"] is not None and l["ttr"] >= 24)))
    for l in post:
        print("      %s px %.4f $%.0f ttr %s fs=%s pnl %+.2f"
              % (iso(l["op"]), l["px"], l["ntl"],
                 ("%.1fh" % l["ttr"]) if l["ttr"] is not None else "?", l["fs"], l["b"]))

    # ---------------- S9
    print("\nS9  is <24h bad at EVERY price in the C-200 lane, or only cheap?")
    lane_c200 = [l for l in with_ttr([x for x in L if x["lane"] == "C-200"])]
    for pname, pf in (("<0.20", lambda p: p < 0.20), ("0.20-0.40", lambda p: 0.20 <= p < 0.40),
                      ("0.40-0.60", lambda p: 0.40 <= p < 0.60), ("0.60+", lambda p: p >= 0.60)):
        for tname, tf in (("ttr<24h", lambda t: t is not None and t < 24),
                          ("ttr>=24h", lambda t: t is not None and t >= 24)):
            sub = [l for l in lane_c200 if pf(l["px"]) and tf(l["ttr"])]
            if not sub:
                continue
            r = stats(sub)
            print("    %-10s %-8s n=%3d $%7.0f pnl $%+9.2f (%+6.1f%%) ex3 $%+8.2f CI %s"
                  % (pname, tname, r["n"], r["risk"], r["pnl"], 100 * r["roi"], r["ex3"],
                     fmt_ci(r["ci"], r["pnl"])))

    # ---------------- S10
    print("\nS10 tenor detail inside the losing cell (clip >= $60, ttr < 24h), and what v74 covers")
    for tname, tf in (("ttr < 2h", lambda t: t < 2), ("2-24h", lambda t: 2 <= t < 24)):
        sub = [l for l in cell if l["ntl"] >= 60 and l["ttr"] is not None and tf(l["ttr"])]
        if not sub:
            print("    %-10s n=0" % tname)
            continue
        r = stats(sub)
        print("    %-10s n=%2d $%5.0f pnl $%+9.2f (%+6.1f%%)  v74 covers this? %s  last open %s"
              % (tname, r["n"], r["risk"], r["pnl"], 100 * r["roi"],
                 "YES (>= $60 and 2-24h)" if tname == "2-24h" else "NO (below the 2h floor's reach)",
                 iso(max(x["op"] for x in sub))))

    # ---------------- S11
    print("\nS11 the residual lever after v74: tenor-scoped $10 cap applied to "
          "clip>=$60 & ttr<2h, and to every cheap leg with ttr<24h")
    v74caps = [l for l in cell if not (l["ntl"] >= 60 and l["ttr"] is not None and 2 <= l["ttr"] < 24)]
    base_v74 = sum(l["b"] for l in v74caps)
    print("    cell after removing v74's cohort: n=%d  pnl $%+.2f (from $%+.2f)"
          % (len(v74caps), base_v74, base))
    for label, pred in (("cap $10 where ttr<24h", lambda l: l["ttr"] is not None and l["ttr"] < 24),
                        ("cap $10 everywhere", lambda l: True)):
        v, nb = cap_shadow(v74caps, 10, pred=pred)
        print("    %-26s -> $%+8.2f  delta $%+8.2f (%+.2f $/day)  binds %d"
              % (label, v, v - base_v74, (v - base_v74) / span, nb))
    # robustness: the same two readings on the CARRIED basis (realizedPnl as stored, no zeroing)
    base_c = sum(l["carried"] for l in v74caps)
    print("    ROBUSTNESS, carried basis (no zeroing of stamped-unfilled legs):")
    print("    %-26s     $%+8.2f" % ("cell after v74's cohort", base_c))
    for label, pred in (("cap $10 where ttr<24h", lambda l: l["ttr"] is not None and l["ttr"] < 24),
                        ("cap $10 everywhere", lambda l: True)):
        v, nb = cap_shadow(v74caps, 10, pred=pred, key="carried")
        print("    %-26s -> $%+8.2f  delta $%+8.2f (%+.2f $/day)  binds %d"
              % (label, v, v - base_c, (v - base_c) / span, nb))

    # ---------------- S12
    print("\nS12 how the >= 168h cheap legs END: resolution or the 168h hard-age mark?")
    long_cell = [l for l in cell if l["ttr"] is not None and l["ttr"] >= HARD_AGE_H]
    res = [l for l in long_cell if l["st"] == "resolved"]
    clo = [l for l in long_cell if l["st"] == "closed"]
    print("    n=%d  resolved %d / early-exited %d" % (len(long_cell), len(res), len(clo)))
    for label, sub in (("resolved", res), ("early exit", clo)):
        if not sub:
            continue
        holds = []
        for l in sub:
            end = l["rat"] if l["st"] == "resolved" and l["rat"] else l["cat"]
            if end:
                holds.append((int(end) - l["op"]) / 3_600_000.0)
        r = stats(sub)
        holds.sort()
        print("    %-11s n=%2d $%5.0f pnl $%+8.2f (%+6.1f%%)  median hold %s  mean px %.3f"
              % (label, r["n"], r["risk"], r["pnl"], 100 * r["roi"],
                 ("%.0fh" % holds[len(holds) // 2]) if holds else "?", sum(x["px"] for x in sub) / len(sub)))

    # ---------------- S13
    print("\nS13 ALL LANES: (price x ttr<24h), with v74's cohort excluded, and the shadow of a "
          "price-conditioned short-tenor skip")
    allk = with_ttr(list(L))
    post74 = []
    for l in allk:
        blocked = (l["bot"] == "BANKROLL_200" and l["ntl"] >= 60
                   and l["ttr"] is not None and 2 <= l["ttr"] < 24)
        if not blocked:
            post74.append(l)
    print("    book after v74's cohort removed: n=%d  $%.0f  pnl $%+.2f"
          % (len(post74), sum(x["ntl"] for x in post74), sum(x["b"] for x in post74)))
    print("    %-24s %4s %8s %10s %8s" % ("slice", "n", "$risk", "pnl", "ROI"))
    for pname, pf in (("px<0.60", lambda p: p < 0.60), ("px>=0.60", lambda p: p >= 0.60)):
        for tname, tf in (("ttr<24h", lambda t: t is not None and t < 24),
                          ("ttr>=24h", lambda t: t is not None and t >= 24),
                          ("ttr?", lambda t: t is None)):
            sub = [l for l in post74 if pf(l["px"]) and tf(l["ttr"])]
            if not sub:
                continue
            r = stats(sub)
            print("    %-24s %4d %8.0f %+10.2f %+7.1f%%  ex3 %+8.2f CI %s"
                  % (pname + " " + tname, r["n"], r["risk"], r["pnl"], 100 * r["roi"],
                     r["ex3"], fmt_ci(r["ci"], r["pnl"])))
    b0 = sum(x["b"] for x in post74)
    for label, pred in (("skip ttr<24h & px<0.60", lambda l: l["ttr"] is not None and l["ttr"] < 24 and l["px"] < 0.60),
                        ("skip ttr<24h (any price)", lambda l: l["ttr"] is not None and l["ttr"] < 24)):
        kept = [l for l in post74 if not pred(l)]
        v = sum(x["b"] for x in kept)
        print("    SHADOW %-30s -> $%+8.2f  delta $%+8.2f (%+.2f $/day)  removes %d legs / $%.0f risk"
              % (label, v, v - b0, (v - b0) / span, len(post74) - len(kept),
                 sum(x["ntl"] for x in post74) - sum(x["ntl"] for x in kept)))

    print("\nREAD-ONLY. Nothing applied, no RuleSet read or write, no prisma write.")


if __name__ == "__main__":
    main()
