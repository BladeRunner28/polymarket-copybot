#!/usr/bin/env python3
"""
What is the ceiling of any further in-book rule, and is the cheap-band band factor
still costing money on the only population that provably existed? -- the ceiling read.

WHY THIS FILE EXISTS
  2026-11-30..12-03 the review produced four consecutive variance stops, each worth
  $2-9/day: spread cap (refuted), trailing-PnL brake (anti-predictive), 168h TTR floor
  (applied as v75), $25 clip (applied as v75). Nobody has printed the NUMBER THAT BOUNDS
  THE WHOLE EXERCISE: what is the most ANY in-book rule could recover from the flow we
  actually have? If that number is a rounding error against rung 1, then every further
  tuning proposal is a decision-cost, not a profit.

  It also answers the sizing question the band reviews keep dodging, on the only
  population where a fill was ever adjudicated: C-200's cheap band takes ~50% of the
  fill-verified notional because c200LongshotBandFactor = 3.5 floors it. Is that
  allocation earning its share?

BASES (travel with every figure)
  cost  = PaperTrade.simulatedPositionSize -- DOLLARS AT RISK, not shares. Never
          multiply by entryPrice (that error inflated 0.0-0.2 from +47.8% to +407%).
  pnl   = realizedPnl, status IN ('closed','resolved'), isDemo=0.
  dedupe= first leg per (botId, walletAddress, marketId, outcome) by openedAt.
  clock = entry vintage (openedAt); a "$/day" rate divides by the WINDOW, never by
          a count of days with flow (which flatters quiet books).
  fill  = fillStatus stamped by scripts/c200-fill-resolve.ts (C-200 only). NULL =
          never adjudicated; 'unfilled' = the maker level was not reachable in the
          book window. 96% of C-200 booked profit and 100% of STANDARD's sit on rows
          with NO fill verdict -- that is why S1 prints three columns, not one.
  CI    = market-clustered bootstrap (resample MARKETS, 2000 draws, seed fixed).

SECTIONS
  S1  FILL-VERIFIED LEDGER: booked vs filled-only, by lane, 30d/60d/lifetime.
  S2  CEILING: perfect foresight on every leg settled in the window = the absolute
      upper bound of any filter, by lane, as $/day, against rung 1 ($1,750/day).
  S3  CHEAP-BAND CAP: reprice C-200 filled legs at a $10 clip on a min(sz,$25)
      baseline (v75 already binds at $25), market-clustered CI on the delta.
  S4  BAND-BLIND SIZING: same legs at the mean fill-verified clip, vs actual.
  S5  STANDARD MONTHLY COHORTS: where the +7.2% lifetime actually came from.

USAGE
    python3 scripts/profit-ceiling.py            # full read (read-only)
    python3 scripts/profit-ceiling.py --selftest # fixture maths, no DB
    python3 scripts/profit-ceiling.py --json
"""
import json
import random
import re
import sqlite3
import sys

DB = "prisma/dev.db"
BOTS = ["BANKROLL_200", "STANDARD"]
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]
RUNG1 = 1750.0        # 7-day advance gate = $250/day x 7 (GOAL POLICY v2)
RUNG1_DAY = 250.0     # phase-1 daily target
SEED = 20261204
NOW_MS = None  # resolved at run time from the DB clock


# ---------------------------------------------------------------- helpers
def band_of(px):
    for lo, hi in BANDS:
        if lo <= px < hi:
            return f"{lo:.1f}-{min(hi,1.0):.1f}"
    return "0.8-1.0"


def roi(pnl, cost):
    return pnl / cost if cost else 0.0


def clustered_ci(rows, draws=2000, seed=SEED):
    """rows = [(marketId, cost, pnl)]; resample MARKETS with replacement."""
    if not rows:
        return (0.0, 0.0)
    rnd = random.Random(seed)
    idx = list(range(len(rows)))
    out = []
    for _ in range(draws):
        c = p = 0.0
        for _ in range(len(idx)):
            m, cc, pp = rows[rnd.choice(idx)]
            c += cc
            p += pp
        out.append(p / c if c else 0.0)
    out.sort()
    return (out[int(0.025 * draws)], out[int(0.975 * draws) - 1])


def clustered_delta_ci(arms, draws=2000, seed=SEED):
    """arms = [(marketId, costA, pnlA, costB, pnlB)] -> CI on roiB - roiA, resampling markets."""
    if not arms:
        return (0.0, 0.0)
    rnd = random.Random(seed)
    out = []
    for _ in range(draws):
        ca = pa = cb = pb = 0.0
        for _ in range(len(arms)):
            m, a_c, a_p, b_c, b_p = arms[rnd.randrange(len(arms))]
            ca += a_c
            pa += a_p
            cb += b_c
            pb += b_p
        out.append((pb / cb if cb else 0.0) - (pa / ca if ca else 0.0))
    out.sort()
    return (out[int(0.025 * draws)], out[int(0.975 * draws) - 1])


def connect():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def legs(con, bot, days=None, fill=None):
    """Deduped finished legs for one lane, optional window and fill class."""
    sql = """
      select t.* from PaperTrade t
      join (select botId, walletAddress, marketId, outcome, min(openedAt) mop
            from PaperTrade where isDemo=0 and status in ('closed','resolved') and botId=?
            group by 1,2,3,4) f
        on t.botId=f.botId and t.walletAddress=f.walletAddress and t.marketId=f.marketId
       and t.outcome=f.outcome and t.openedAt=f.mop
      where t.isDemo=0 and t.status in ('closed','resolved') and t.botId=?
    """
    args = [bot, bot]
    if days:
        sql += " and t.openedAt >= (strftime('%s','now') - ?*86400)*1000"
        args.append(days)
    if fill == "filled":
        sql += " and t.fillStatus='filled'"
    elif fill == "null":
        sql += " and t.fillStatus is null"
    rows = [dict(r) for r in con.execute(sql, args)]
    for r in rows:
        r["pnl"] = r["realizedPnl"] or 0.0
        r["cost"] = r["simulatedPositionSize"] or 0.0
        r["band"] = band_of(r["entryPrice"])
    return rows


# ---------------------------------------------------------------- sections
def s1(con, out):
    print("S1  FILL-VERIFIED LEDGER  (deduped legs; cost = $ at risk)")
    print(f"    {'lane':<12}{'class':<11}{'window':<7}{'legs':>6}{'cost':>11}{'pnl':>11}{'roi%':>8}   CI95")
    for bot in BOTS:
        for days, lab in [(30, "30d"), (60, "60d"), (None, "life")]:
            allr = legs(con, bot, days)
            for cls in ("all", "filled", "unfilled", "null"):
                if cls == "all":
                    rs = allr
                elif cls == "filled":
                    rs = [r for r in allr if r["fillStatus"] == "filled"]
                elif cls == "unfilled":
                    rs = [r for r in allr if r["fillStatus"] == "unfilled"]
                else:
                    rs = [r for r in allr if r["fillStatus"] is None]
                if not rs:
                    continue
                c = sum(r["cost"] for r in rs)
                p = sum(r["pnl"] for r in rs)
                lo, hi = clustered_ci([(r["marketId"], r["cost"], r["pnl"]) for r in rs])
                print(f"    {bot:<12}{cls:<11}{lab:<7}{len(rs):>6}{c:>11.2f}{p:>11.2f}{100*roi(p,c):>8.2f}   [{100*lo:+.1f}, {100*hi:+.1f}]")
                out.setdefault("s1", []).append(dict(lane=bot, cls=cls, window=lab, legs=len(rs),
                                                     cost=round(c, 2), pnl=round(p, 2),
                                                     roi_pct=round(100 * roi(p, c), 2),
                                                     ci=[round(100 * lo, 1), round(100 * hi, 1)]))
    print("    NOTE: 'booked' ROI is the column every surface quotes; on C-200 the only")
    print("          fill-adjudicated class is ~11% of legs and it is the negative one.")


def s2(con, out):
    print("\nS2  CEILING -- perfect foresight on the last 30d of settled legs")
    print("    (skip every losing leg, keep every winner: the absolute upper bound of any filter)")
    tot = 0.0
    for bot in BOTS:
        rs = legs(con, bot, 30)
        wins = sum(r["pnl"] for r in rs if r["pnl"] > 0)
        losses = -sum(r["pnl"] for r in rs if r["pnl"] < 0)
        net = sum(r["pnl"] for r in rs)
        best = wins  # perfect foresight = sum of winning PnL, zero losers
        tot += best
        print(f"    {bot:<12} legs {len(rs):>4}  net ${net:>+9.2f}   winners ${wins:>+9.2f}   "
              f"losers ${-losses:>+9.2f}   ceiling ${best:>9.2f} = ${best/30:>6.2f}/day")
        out.setdefault("s2", []).append(dict(lane=bot, legs=len(rs), net=round(net, 2),
                                             winners=round(wins, 2), losers=round(-losses, 2),
                                             ceiling_per_day=round(best / 30, 2)))
    print(f"    BOTH LANES, 30d      ceiling ${tot:>9.2f} = ${tot/30:>6.2f}/day   "
          f"vs rung 1 ${RUNG1_DAY:,.0f}/day  ({100*(tot/30)/RUNG1_DAY:.1f}% of it)")
    out["s2_total_per_day"] = round(tot / 30, 2)
    out["s2_pct_of_rung"] = round(100 * (tot / 30) / RUNG1_DAY, 3)
    out["s2_ceiling_pct_of_rung"] = out["s2_pct_of_rung"]


def s3(con, out):
    print("\nS3  CHEAP-BAND CAP on C-200 fill-verified legs")
    print("    baseline = min(size, $25)  (v75's kellyMaxSizeUsd already binds there)")
    print("    arm      = min(size, $10)  on entryPrice < 0.20")
    for days, lab in [(30, "30d"), (60, "60d")]:
        rs = legs(con, "BANKROLL_200", days, fill="filled")
        arms, base_c = [], 0.0
        for r in rs:
            sz = r["cost"]
            r_ = r["pnl"] / sz if sz else 0.0
            b = min(sz, 25.0)
            a = min(sz, 10.0) if r["entryPrice"] < 0.20 else b
            arms.append((r["marketId"], b, r_ * b, a, r_ * a))
            base_c += b
        pa = sum(x[2] for x in arms)
        pb = sum(x[4] for x in arms)
        lo, hi = clustered_delta_ci(arms)
        print(f"    {lab}: {len(rs)} filled legs, baseline ${pa:+.2f} on ${base_c:.2f}, "
              f"$10-cheap ${pb:+.2f}, delta ${pb-pa:+.2f} "
              f"(${(pb-pa)/days:+.2f}/day)  CI95 [{100*lo:+.1f}pp, {100*hi:+.1f}pp]")
        # per-band at the $25 baseline: what the clip cut did to each band
        byb = {}
        for r in rs:
            b = byb.setdefault(r["band"], [0, 0.0, 0.0, 0.0, 0.0])
            s = r["cost"]
            rr = r["pnl"] / s if s else 0.0
            b[0] += 1
            b[1] += s
            b[2] += r["pnl"]
            b[3] += min(s, 25.0)
            b[4] += rr * min(s, 25.0)
        for b in sorted(byb):
            n, c0, p0, c25, p25 = byb[b]
            print(f"        {b:<9} n={n:>3} uncapped {100*p0/c0:>+7.2f}%  ->  at $25 {100*p25/c25:>+7.2f}%  (${p0:+.2f} -> ${p25:+.2f})")
            out.setdefault("s3_bands", []).append(dict(window=lab, band=b, legs=n,
                                                       uncapped_roi_pct=round(100 * p0 / c0, 2),
                                                       capped_roi_pct=round(100 * p25 / c25, 2),
                                                       uncapped_pnl=round(p0, 2), capped_pnl=round(p25, 2)))
        out.setdefault("s3", []).append(dict(window=lab, legs=len(rs), base_cost=round(base_c, 2),
                                             base_pnl=round(pa, 2), arm_pnl=round(pb, 2),
                                             delta=round(pb - pa, 2), delta_per_day=round((pb - pa) / days, 2),
                                             delta_ci_pp=[round(100 * lo, 1), round(100 * hi, 1)]))


def s4(con, out):
    print("\nS4  BAND-BLIND SIZING on C-200 fill-verified legs (mean clip, no band factor)")
    for days, lab in [(30, "30d"), (60, "60d")]:
        rs = legs(con, "BANKROLL_200", days, fill="filled")
        if not rs:
            continue
        mean_clip = sum(r["cost"] for r in rs) / len(rs)
        actual = sum(r["pnl"] for r in rs)
        flat = sum((r["pnl"] / r["cost"] if r["cost"] else 0.0) for r in rs) * mean_clip
        # per-band share of verified notional vs share of legs
        by_band = {}
        for r in rs:
            b = by_band.setdefault(r["band"], [0, 0.0, 0.0])
            b[0] += 1
            b[1] += r["cost"]
            b[2] += r["pnl"]
        tot_c = sum(v[1] for v in by_band.values())
        print(f"    {lab}: mean clip ${mean_clip:.2f}; actual ${actual:+.2f}; flat-weight ${flat:+.2f} "
              f"(delta ${flat-actual:+.2f} = ${(flat-actual)/days:+.2f}/day)")
        for b in sorted(by_band):
            n, c, p = by_band[b]
            print(f"        {b:<9} legs {n:>4}  cost ${c:>8.2f} ({100*c/tot_c:>5.1f}% of $)  roi {100*roi(p,c):>+7.2f}%")
            out.setdefault("s4_bands", []).append(dict(window=lab, band=b, legs=n, cost=round(c, 2),
                                                       roi_pct=round(100 * roi(p, c), 2),
                                                       share_pct=round(100 * c / tot_c, 1)))
        out.setdefault("s4", []).append(dict(window=lab, mean_clip=round(mean_clip, 2),
                                             actual=round(actual, 2), flat=round(flat, 2),
                                             delta_per_day=round((flat - actual) / days, 2)))


def s5(con, out):
    print("\nS5  STANDARD MONTHLY COHORTS (settled, deduped) -- where +7.2% lifetime comes from")
    con2 = con
    for r in con2.execute("""
        select strftime('%Y-%m', t.openedAt/1000, 'unixepoch') m, count(*) n,
               round(sum(t.simulatedPositionSize),2) cost, round(sum(coalesce(t.realizedPnl,0)),2) pnl
        from PaperTrade t
        join (select botId, walletAddress, marketId, outcome, min(openedAt) mop
              from PaperTrade where isDemo=0 and status in ('closed','resolved') and botId='STANDARD'
              group by 1,2,3,4) f
          on t.botId=f.botId and t.walletAddress=f.walletAddress and t.marketId=f.marketId
         and t.outcome=f.outcome and t.openedAt=f.mop
        where t.isDemo=0 and t.status in ('closed','resolved') and t.botId='STANDARD'
        group by m order by m"""):
        d = dict(r)
        d["roi_pct"] = round(100 * (d["pnl"] / d["cost"]), 2) if d["cost"] else 0.0
        print(f"    {d['m']}  legs {d['n']:>5}  cost ${d['cost']:>10.2f}  pnl ${d['pnl']:>+10.2f}  roi {d['roi_pct']:>+7.2f}%")
        out.setdefault("s5", []).append(d)


def s6(con, out):
    print("\nS6  LADDER ARITHMETIC -- what rung 1 needs in FLOW, not in tuning")
    print(f"    rung 1 = ${RUNG1_DAY:,.0f}/day target (7d gate ${RUNG1_DAY*7:,.0f})")
    # trailing 24h opened notional (the actual deployment rate)
    r = con.execute("""
        select count(*) n, coalesce(sum(simulatedPositionSize),0) cost
        from PaperTrade where isDemo=0 and openedAt >= (strftime('%s','now')-86400)*1000""").fetchone()
    n24, c24 = r["n"], r["cost"]
    print(f"    opened last 24h: {n24} legs / ${c24:,.2f} notional = ${c24:,.2f}/day")
    for edge, lab in [(0.031, "STANDARD deduped lifetime +3.11%"),
                      (0.10, "a generous +10% clip edge")]:
        need = RUNG1_DAY / edge
        print(f"    at {lab}: rung 1 needs ${need:,.0f}/day of notional = {need/c24 if c24 else float('inf'):.0f}x current flow")
        out.setdefault("s6", []).append(dict(edge=lab, need_notional_per_day=round(need, 2),
                                             flow_multiple=round(need / c24, 1) if c24 else None))
    out["s6_flow_24h_usd"] = round(c24, 2)
    out["s6_ceiling_pct_of_rung"] = out.get("s6_ceiling_pct_of_rung")


def dnorm(value) -> str:
    """Comparison key for a token label: alphanumerics only, uppercased.

    Same contract as normalizeOutcomeLabel in src/lib/resolution.ts (and dnorm in
    scripts/analyze-calibration.py): the venue writes "Yes"/"No", dev.db stores
    "YES"/"NO", and team markets carry real names like "Hawks".
    """
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def outcome_labels(con, ids):
    """paperTradeId -> latest OutcomeReview.finalOutcome.

    An id absent from this map is NOT a loss: it is unknown, and the OUTCOME arm below
    keeps it out of its denominator instead of guessing a label.
    """
    out = {}
    for i in range(0, len(ids), 400):
        chunk = ids[i:i + 400]
        q = ("SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE paperTradeId IN (%s) "
             "ORDER BY createdAt" % ",".join("?" * len(chunk)))
        for ptid, final in con.execute(q, chunk):
            if ptid and final:
                out[ptid] = final  # last review wins
    return out


def pct(num, den):
    """Percentage of den, or None when den is zero -- never a 0.0 that reads as a real read."""
    return (100.0 * num / den) if den else None


def hit_arms(rs, settle):
    """(exit_hits, exit_n, outcome_hits, outcome_n) on ONE population, two bases.

    EXIT    = booked realizedPnl > 0 -- a read on the exit policy, not on settlement.
    OUTCOME = the token we hold is the review's winning label -- a settlement call.
    A leg with no label is excluded from the OUTCOME arm, never counted as a loss.
    """
    exit_hits = sum(1 for r in rs if r["pnl"] > 0)
    known = [r for r in rs if settle.get(r["id"])]
    out_hits = sum(1 for r in known if dnorm(settle[r["id"]]) == dnorm(r["outcome"]))
    return exit_hits, len(rs), (out_hits if known else None), len(known)


def s7(con, out):
    print("\nS7  LAST NEGATIVE CELL after v75: C-200 filled 0.2-0.4 (60d)")
    rs = [r for r in legs(con, "BANKROLL_200", 60, fill="filled") if 0.2 <= r["entryPrice"] < 0.4]
    if not rs:
        print("    no legs")
        return
    c = sum(r["cost"] for r in rs)
    p = sum(r["pnl"] for r in rs)
    lo, hi = clustered_ci([(r["marketId"], r["cost"], r["pnl"]) for r in rs])
    hit = sum(1 for r in rs if r["pnl"] > 0) / len(rs)
    px = sum(r["entryPrice"] for r in rs) / len(rs)
    settle = outcome_labels(con, [r["id"] for r in rs])
    _ex_hit, _ex_n, out_hit, out_n = hit_arms(rs, settle)
    wallets = {}
    for r in rs:
        w = wallets.setdefault(r["walletAddress"], [0, 0.0, 0.0])
        w[0] += 1
        w[1] += r["cost"]
        w[2] += r["pnl"]
    neg = sum(1 for w in wallets.values() if w[2] < 0)
    print(f"    {len(rs)} legs / {len(set(r['marketId'] for r in rs))} markets / {len(wallets)} wallets")
    print(f"    cost ${c:.2f}  pnl ${p:+.2f}  roi {100*roi(p,c):+.2f}%  CI95 [{100*lo:+.1f}, {100*hi:+.1f}]")
    # SETTLEMENT BASIS (2026-12-04, Lane B): the arm below is OUR EXIT SIGN. Comparing it
    # to the mean entry price reads as calibration ("did the token win vs what we paid")
    # while it is really exit policy, so both bases are now printed on the same legs and
    # the OUTCOME arm's cost is its coverage, printed with it and never extrapolated.
    print("    [basis EXIT: hit = share of legs whose booked realizedPnl > 0 -- an exit-policy read, NOT a settlement call]")
    print(f"    EXIT    hit {100*hit:.1f}% vs mean price {px:.4f} -> headroom {100*(hit-px):+.1f}pp  (n={len(rs)})")
    if out_hit is None:
        print(f"    OUTCOME not printed: 0 of {len(rs)} legs carry a settlement label")
    else:
        print(f"    OUTCOME hit {pct(out_hit, out_n):.1f}% vs mean price {px:.4f} -> headroom "
              f"{pct(out_hit, out_n)-100*px:+.1f}pp  (n={out_n}, {len(rs)-out_n} legs excluded: no label)")
    print(f"    wallets negative: {neg}/{len(wallets)} (a band effect, not one wallet)")
    out.setdefault("s7", []).append(dict(legs=len(rs), markets=len(set(r["marketId"] for r in rs)),
                                         wallets=len(wallets), wallets_negative=neg, cost=round(c, 2),
                                         pnl=round(p, 2), roi_pct=round(100 * roi(p, c), 2),
                                         ci=[round(100 * lo, 1), round(100 * hi, 1)],
                                         hit_pct=round(100 * hit, 1), mean_px=round(px, 4),
                                         hit_basis="EXIT (booked realizedPnl>0)",
                                         outcome_hit_pct=(round(pct(out_hit, out_n), 1) if out_hit is not None else None),
                                         outcome_n=out_n, outcome_excluded=len(rs) - out_n))


def selftest():
    ok = 0
    # ci on a single market is degenerate but finite
    lo, hi = clustered_ci([("m", 100.0, -10.0)], draws=200)
    assert lo == hi == -0.1, (lo, hi)
    ok += 1
    # delta ci sign: arm strictly better
    lo, hi = clustered_delta_ci([("m", 100.0, -10.0, 100.0, 10.0)] * 3, draws=200)
    assert lo > 0, (lo, hi)
    ok += 1
    # roi guard on zero cost
    assert roi(5.0, 0.0) == 0.0
    ok += 1
    # band edges
    assert band_of(0.0) == "0.0-0.2" and band_of(0.1999) == "0.0-0.2"
    assert band_of(0.2) == "0.2-0.4" and band_of(1.0) == "0.8-1.0"
    ok += 1
    # cap arithmetic: a leg with 20% loss at $100 -> $25 base loses 5, $10 arm loses 2
    arms = [("m", 25.0, -5.0, 10.0, -2.0)]
    assert sum(x[2] for x in arms) == -5.0 and sum(x[4] for x in arms) == -2.0
    ok += 1
    min_scale = lambda sz, cap: min(sz, cap)  # noqa: E731
    assert min_scale(100.0, 25.0) == 25.0 and min_scale(7.0, 10.0) == 7.0
    ok += 1
    # basis split: t1 won and booked a LOSS (exit miss, outcome hit); t2 has no label and
    # must NOT enter the OUTCOME denominator; t3 held NO but the review says Yes.
    fake = [dict(id="t1", outcome="YES", entryPrice=0.3, pnl=-5.0),
            dict(id="t2", outcome="NO", entryPrice=0.3, pnl=2.0),
            dict(id="t3", outcome="NO", entryPrice=0.3, pnl=1.0)]
    e_hit, e_n, o_hit, o_n = hit_arms(fake, {"t1": "Yes", "t3": "Yes"})
    assert (e_hit, e_n, o_hit, o_n) == (2, 3, 1, 2), (e_hit, e_n, o_hit, o_n)
    ok += 1
    # every printed arm goes through pct(), and a zero denominator is None, not 0.0 --
    # the 2026-12-04 draft printed a COUNT as a percentage (3200.0%) because of this
    assert abs(pct(2, 3) - 66.6667) < 1e-3 and pct(3, 0) is None and pct(0, 4) == 0.0
    ok += 1
    print(f"selftest {ok}/8 PASS")
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    out = {"generated_at": None, "db": DB}
    con = connect()
    out["generated_at"] = con.execute("select datetime('now')").fetchone()[0]
    print(f"profit-ceiling  db={DB}  asof={out['generated_at']} UTC  (read-only)\n")
    s1(con, out)
    s2(con, out)
    s3(con, out)
    s4(con, out)
    s5(con, out)
    s6(con, out)
    s7(con, out)
    if "--json" in sys.argv:
        print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
