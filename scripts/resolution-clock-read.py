#!/usr/bin/env python3
"""RESOLUTION-CLOCK READ -- can the JEV resolution-lag lane be measured, and does its target
population exist, on the record we actually hold?

Card `jev-resolution-lag-alert` (Option D, approved 2026-10-06, ALERT-ONLY): alert when a
market's written resolution criteria are ALREADY SATISFIED by a published fact while the price
has not moved. The card states its own kill-shot: the public scanner that inspired it reported
that the apparent edge was mostly the gap between a CATEGORY BASE RATE and the market's price, so
alert PRECISION must be measured against actual resolutions (gate 2: >=50 flagged markets) and
the lane carries no execution path.

WHAT THIS READ IS, AND IS NOT. We hold a MARKET clock (MarketSnapshot.timeToResolution crosses
zero at the market's scheduled end; PaperTrade.resolvedAt is when OUR poll observed settlement)
and a price path. We do NOT hold a FACT clock: nothing in this record says WHEN a resolving fact
became public. So this read cannot measure the card's gate 2 (precision). It measures the two
things that decide whether gate 2 is ever reachable:
  (1) ATTRIBUTION -- of the markets that sat far from their outcome at the scheduled close, how
      many are in classes whose resolving fact CANNOT EXIST YET at that instant (the day's max
      temperature, an election result, a final whistle)? Those gaps are base rates, not edges,
      which is exactly the failure the card pre-registered.
  (2) POPULATION -- how many markets are left once the fact-after-close classes are removed, and
      therefore how long the book needs to reach the card's >=50-flagged minimum.

BASIS. population = non-demo PaperTrade markets with status='resolved', marketId non-empty, and
an archived venue label (data/book-token-truth.json) naming exactly two tokens Yes/No; level =
one market; clock = the market's own scheduled end (last MarketSnapshot with timeToResolution>0 =
the last tradeable print; first snapshot with timeToResolution<=0 = the close); price = that
last pre-close mid (yesPrice, the YES token's mid; the leg's own side is derived from the venue
label, never from a leg's exit sign). PaperTrade.resolvedAt is deliberately NOT used as a clock:
it is our hourly poll stamp, not the venue's.

PRE-REGISTERED RULE -- declared here BEFORE the first run. Honesty note: the rule was written
after a six-market look at raw price paths, which makes this read NOT blind. The direction of
that bias is against spending (it can only make the lane harder to build), never for it.

  CONTROL (must pass before any verdict is read): information accumulates with time, so the gap
  measured 24h before the close may not be systematically SMALLER than the gap at the close. If
  share(gap(T-24h) >= gap(close)) < 0.60 the join is suspect (wrong side, wrong truth, wrong
  snapshot) -> verdict INSTRUMENT-SUSPECT and no population number may be quoted.

  Then, over the markets with gap(close) >= 0.10 ("big-gap"):
    FACT-AFTER-CLOSE classes = weather (daily max), in-play sport, election-results.
    share_in_fact_after = big-gap markets in those classes / all big-gap markets.
  VERDICT:
    CLASS-DETECTOR-ONLY  share_in_fact_after >= 0.70 -- the cheap proxy measures the FACT CLOCK,
                         not an edge: it lights up markets whose resolving fact does not exist at
                         the scheduled close. It may not be shipped as the lane. The residue is
                         printed with its accrual rate so gate 2's calendar is stated, never
                         assumed: a build must ship a published-FACT clock first.
    CANDIDATE-POPULATION share_in_fact_after < 0.70 AND residue >= 50 -- a residual population
                         large enough to measure exists; the retrieval build is justified.
    MARGINAL             neither branch: report the number, do not build, do not retire.

Read-only: no writes, no network. `--selftest` proves the verdict function can reach all three
arms and that the control can fail.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sqlite3
import re
import statistics
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
TRUTH = os.path.join(ROOT, "data", "book-token-truth.json")

BIG_GAP = 0.10          # a market is "big-gap" when its last pre-close print is >=10c from truth
CONVERGED = 0.02        # "converged" = within 2c of the outcome
CONTROL_MIN = 0.60      # CONTROL floor: share(gap(T-24h) >= gap(close))
FACT_AFTER_MIN = 0.70   # attribution floor for POPULATION-TOO-THIN
MIN_FLAGGED = 50        # the card's own gate-2 minimum

SPORT = {"nba", "nfl", "mlb", "nhl", "wnba", "cfb", "cbb", "ucl", "epl", "elc", "es2", "fif",
         "fifwc", "uel", "unl", "ere", "fl1", "fr2", "scop", "sea", "itsb", "por", "bra", "arg",
         "mex", "den", "bel1", "swe", "atp", "wta", "itf", "ufc", "col", "mls", "lal", "efl",
         "bun", "us", "lol", "cs2", "dota2", "val", "lec", "crichundred", "cs"}
WEATHER = {"highest", "lowest", "temperature"}
ELECTION = ("election", "parliament", "seats", "mayor", "nominee", "president", "poll", "gov",
            "senate", "congress", "governor", "primary", "runoff", "ballot")

FACT_AFTER = (
    "weather/daily-max",
    "event/final-whistle",
    "election/count-after-polls",
)

# A match market is identified STRUCTURALLY, not by a league allow-list: the venue slugs them
# <competition>-<away>-<home>-<ISO date>-<side>. The first cut used a hand list of 45 league
# prefixes and the residue it produced was almost entirely leagues missing from that list
# (spl, rus, lib, acle, u20wwc, uslc, tur2, efa, tur, argpn, fpd, wsl, bl2, conl, est1, gre1...),
# i.e. the residue was a CLASSIFIER bug, not a population. The date token is the real invariant.
DATE_TOKEN = re.compile(r"-(?:19|20)\d\d-\d\d-\d\d(?:-|$)")


def classify(market_id: str) -> str:
    """Class of the market's RESOLVING FACT, from the slug's STRUCTURE (never from the outcome).

    The classes say WHEN the resolving fact can exist relative to the scheduled close:
    before/at it (price-threshold), or only after it (a day's max temperature, a final whistle,
    a count after polls close). A slug the structure cannot place falls into `other/unclassified`
    and is printed, never silently called a candidate.
    """
    low = (market_id or "").lower()
    head = low.split("-")[0]
    if head in WEATHER or "temperature-in" in low:
        return "weather/daily-max"
    if DATE_TOKEN.search(low) or head in SPORT:
        return "event/final-whistle"
    if head in ("will-bitcoin", "will-ethereum", "bitcoin", "ethereum") or "dip-to" in low \
            or "reach-" in low:
        return "price-threshold/fact-at-close"
    if any(w in low for w in ELECTION):
        return "election/count-after-polls"
    return "other/unclassified"


def verdict(rows, resolved_per_day, min_flagged=MIN_FLAGGED):
    """Apply the pre-registered rule to per-market rows. Pure: no DB, no I/O.

    rows: list of dicts with keys marketId, cls, gap_close, gap_24h, conv_min (may be None).
    Returns dict with every number the verdict rests on, so the print is reproducible.
    """
    n = len(rows)
    if n == 0:
        return {"verdict": "NO-POPULATION", "n": 0, "control": None, "big": 0,
                "fact_after": 0, "residue": 0, "share_fact_after": None,
                "residue_per_day": None, "days_to_50": None}
    control = sum(1 for r in rows if r["gap_24h"] >= r["gap_close"]) / n
    big = [r for r in rows if r["gap_close"] >= BIG_GAP]
    fact_after = [r for r in big if r["cls"] in FACT_AFTER]
    residue = [r for r in big if r["cls"] not in FACT_AFTER]
    share = (len(fact_after) / len(big)) if big else None
    residue_share = (len(residue) / n) if n else 0.0
    residue_per_day = residue_share * resolved_per_day if resolved_per_day else None
    days = None
    if residue_per_day and residue_per_day > 0:
        days = max(0.0, (min_flagged - len(residue)) / residue_per_day)
    if control < CONTROL_MIN:
        v = "INSTRUMENT-SUSPECT"
    elif share is not None and share >= FACT_AFTER_MIN:
        v = "CLASS-DETECTOR-ONLY"
    elif len(residue) >= min_flagged:
        v = "CANDIDATE-POPULATION"
    else:
        v = "MARGINAL"
    return {"verdict": v, "n": n, "control": round(control, 4), "big": len(big),
            "fact_after": len(fact_after), "residue": len(residue),
            "share_fact_after": None if share is None else round(share, 4),
            "residue_share": round(residue_share, 4),
            "residue_per_day": None if residue_per_day is None else round(residue_per_day, 3),
            "days_to_50": None if days is None else round(days, 1)}


def class_table(rows):
    out = collections.OrderedDict()
    for r in rows:
        out.setdefault(r["cls"], []).append(r)
    table = []
    for cls, rs in sorted(out.items()):
        gaps = sorted(x["gap_close"] for x in rs)
        conv = sorted(x["conv_min"] for x in rs
                      if x["gap_close"] >= BIG_GAP and x["conv_min"] is not None)
        table.append({
            "cls": cls, "n": len(rs),
            "gap_med": round(statistics.median(gaps), 4),
            "share_big": round(sum(1 for g in gaps if g >= BIG_GAP) / len(gaps), 4),
            "conv_med_min": round(statistics.median(conv), 1) if conv else None,
            "conv_n": len(conv),
        })
    return table


def load_truth():
    with open(TRUTH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_db(limit_markets=None, quiet=False):
    truth = load_truth()
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    mkts = con.execute(
        "SELECT marketId, MIN(resolvedAt) ra FROM PaperTrade "
        "WHERE isDemo=0 AND status='resolved' AND marketId<>'' AND resolvedAt IS NOT NULL "
        "GROUP BY marketId ORDER BY ra"
    ).fetchall()
    if limit_markets:
        mkts = mkts[-limit_markets:]
    rows, skipped = [], collections.Counter()
    for m in mkts:
        mid = m["marketId"]
        cond = con.execute(
            "SELECT MAX(conditionId) FROM MarketSnapshot WHERE marketId=?", (mid,)
        ).fetchone()[0]
        t = truth.get(cond) if cond else None
        if not t:
            skipped["no-venue-label"] += 1
            continue
        if not (len(t) == 2 and set(x[0].lower() for x in t) == {"yes", "no"}):
            skipped["not-binary-yes/no"] += 1
            continue
        yes_won = 1.0 if [x for x in t if x[0].lower() == "yes"][0][1] else 0.0
        snaps = con.execute(
            "SELECT yesPrice, timeToResolution, collectedAt FROM MarketSnapshot "
            "WHERE marketId=? AND isDemo=0 AND yesPrice IS NOT NULL "
            "AND timeToResolution IS NOT NULL ORDER BY collectedAt", (mid,)
        ).fetchall()
        pre = [s for s in snaps if s["timeToResolution"] > 0.05]
        post = [s for s in snaps if s["timeToResolution"] <= 0.05]
        if not pre or not post:
            skipped["no-clock-crossing"] += 1
            continue
        p_close = pre[-1]["yesPrice"]
        t_close = post[0]["collectedAt"]
        ref24 = [s for s in pre if s["timeToResolution"] >= 24.0]
        p24 = min(ref24, key=lambda s: s["timeToResolution"])["yesPrice"] if ref24 else p_close
        conv = None
        for s in post:
            if abs(s["yesPrice"] - yes_won) <= CONVERGED:
                conv = (s["collectedAt"] - t_close) / 60000.0
                break
        rows.append({"marketId": mid, "cls": classify(mid),
                     "gap_close": abs(p_close - yes_won),
                     "gap_24h": abs(p24 - yes_won), "conv_min": conv})
    span_days = max(1e-9, (mkts[-1]["ra"] - mkts[0]["ra"]) / 86400000.0) if len(mkts) > 1 else 1.0
    resolved_per_day = len(mkts) / span_days
    return rows, skipped, len(mkts), span_days, resolved_per_day


def report(rows, skipped, n_mkts, span_days, per_day):
    print("RESOLUTION-CLOCK READ  (card jev-resolution-lag-alert, read-only)")
    print("basis: level=one market | clock=market's own scheduled end (timeToResolution 0-crossing)"
          " | price=last pre-close YES mid | label=archived venue tokens[].winner")
    print(f"population: {n_mkts} resolved non-demo markets over {span_days:.0f} days "
          f"= {per_day:.2f} resolved markets/day; {len(rows)} carry a binary Yes/No label and a"
          f" clock crossing; skipped {dict(skipped) if skipped else 0}")
    print()
    print(f"{'class':34s} {'n':>5s} {'gapMed':>7s} {'>=10c':>6s} {'convMedMin':>10s} {'convN':>6s}")
    for r in class_table(rows):
        conv = "n/a" if r["conv_med_min"] is None else f"{r['conv_med_min']:.0f}"
        print(f"{r['cls']:34s} {r['n']:5d} {r['gap_med']:7.3f} {r['share_big']:6.3f}"
              f" {conv:>10s} {r['conv_n']:6d}")
    print()
    v = verdict(rows, per_day)
    print(f"CONTROL  share(gap@T-24h >= gap@close) = {v['control']}  "
          f"(floor {CONTROL_MIN}) -> {'PASS' if (v['control'] or 0) >= CONTROL_MIN else 'FAIL'}")
    # CONTROL 2 (independent of the pre-registered one): the ONE class whose resolving fact is
    # decided by the close must show a converged price. If it did not, the whole split would be
    # an artifact of the classifier rather than a fact about when information exists.
    dec = [r["gap_close"] for r in rows if r["cls"] == "other/unclassified"]
    if dec:
        dec.sort()
        print(f"CONTROL2 fact-decided-by-close class (n={len(dec)}): gapMed="
              f"{statistics.median(dec):.4f} share>=10c="
              f"{sum(1 for g in dec if g >= BIG_GAP) / len(dec):.4f}"
              f" -> {'CONVERGED' if statistics.median(dec) < CONVERGED else 'SUSPECT'}")
    print(f"BIG-GAP  gap(close) >= {BIG_GAP:.2f}: {v['big']} markets of {v['n']}")
    print(f"ATTRIBUTION  in fact-after-close classes: {v['fact_after']} = {v['share_fact_after']}"
          f" of big-gap (floor {FACT_AFTER_MIN})")
    print(f"RESIDUE  fact-decided-by-close big-gap markets: {v['residue']}"
          f" = {v['residue_share']} of the measured population"
          f" = {v['residue_per_day']}/day at the book's resolution rate")
    if v["days_to_50"] is not None:
        print(f"GATE-2 CALENDAR  the card needs {MIN_FLAGGED} flagged markets: "
              f"{v['days_to_50']:.0f} more days at the residue's measured rate"
              f" (already-observed residue {v['residue']} counted in)")
    print()
    print(f"RESULT: {v['verdict']}")
    if v["verdict"] == "INSTRUMENT-SUSPECT":
        print("  the time-monotonicity control failed -- no population number from this run may be"
              " quoted; fix the join (side / label / snapshot) before reading it again.")
    elif v["verdict"] == "CLASS-DETECTOR-ONLY":
        print("  the cheap proxy is a CLASS detector, not an edge detector: the overwhelming share of"
              " big-gap markets are ones whose resolving fact does not exist at the scheduled"
              " close, so a lane built on it would be flagging base rates -- the card's own"
              " pre-registered failure mode. It may not be shipped as the lane. The gate-2 accrual"
              " printed above is an UPPER BOUND: a real lane also flags markets outside the"
              " residue, and its precision is unmeasured until a published-FACT clock exists. So"
              " the build order is retrieval first, alert second, and no alert count from this"
              " proxy may be quoted as a result.")
    elif v["verdict"] == "CANDIDATE-POPULATION":
        print("  a residue large enough to measure exists: the retrieval build is justified and"
              " gate 2 (>=50 flagged, precision against actual resolutions) becomes reachable.")
    else:
        print("  neither branch fired: report the number, do not build, do not retire.")
    return v


def _row(cls, gap_close, gap_24h=None, conv=10.0):
    return {"marketId": "x", "cls": cls, "gap_close": gap_close,
            "gap_24h": gap_close + 0.05 if gap_24h is None else gap_24h, "conv_min": conv}


def selftest():
    """Every arm asserts the CODE can reach it. A verdict function that cannot fail is not a gate."""
    fails = []

    def check(name, got, want):
        if got != want:
            fails.append(f"arm {name}: got {got!r} want {want!r}")

    # classify(): the class comes from the slug, never from the outcome.
    check("cls-weather", classify("highest-temperature-in-nyc-on-september-16-2026-80-81f"),
          "weather/daily-max")
    check("cls-event", classify("ucl-liv-atm-2026-09-09-liv"), "event/final-whistle")
    # the arm that would have caught the first cut's allow-list bug: an unheard-of league
    check("cls-event-unseen-league", classify("spl-hil-neo-2026-09-07-hil"), "event/final-whistle")
    check("cls-election", classify("will-spd-win-the-most-seats-in-the-2026-x-parliament"),
          "election/count-after-polls")
    check("cls-price", classify("will-bitcoin-dip-to-59k-on-november-20-2026"),
          "price-threshold/fact-at-close")
    check("cls-other", classify("will-apple-be-the-largest-company-by-market-cap"),
          "other/unclassified")

    # arm 1: base rates dominate and the residue is small -> do not build.
    rows = [_row("weather/daily-max", 0.30) for _ in range(40)]
    rows += [_row("event/final-whistle", 0.40) for _ in range(40)]
    rows += [_row("other/unclassified", 0.15) for _ in range(6)]
    rows += [_row("other/unclassified", 0.01) for _ in range(20)]
    v = verdict(rows, 15.0)
    check("class-detector-verdict", v["verdict"], "CLASS-DETECTOR-ONLY")
    check("class-detector-share", v["share_fact_after"], round(80 / 86, 4))
    if v["days_to_50"] is None or v["days_to_50"] < 30:
        fails.append("arm class-detector-calendar: expected a multi-week accrual to 50 flagged")

    # arm 2: enough residue -> the build is justified.
    rows2 = [_row("weather/daily-max", 0.30) for _ in range(20)]
    rows2 += [_row("other/unclassified", 0.20) for _ in range(55)]
    # 20/75 = 0.267 far below the attribution floor, 55 residue markets >= the gate-2 minimum
    check("candidate-verdict", verdict(rows2, 15.0)["verdict"], "CANDIDATE-POPULATION")

    # arm 3: the control MUST be able to fail -- information cannot flow backwards.
    rows3 = [_row("other/unclassified", 0.30, gap_24h=0.05) for _ in range(80)]
    check("control-verdict", verdict(rows3, 15.0)["verdict"], "INSTRUMENT-SUSPECT")

    # arm 4: an empty cohort is not a result.
    check("empty-verdict", verdict([], 15.0)["verdict"], "NO-POPULATION")

    # arm 5: the attribution floor is inclusive, and one market below it flips the verdict.
    rows5 = [_row("weather/daily-max", 0.30) for _ in range(35)]
    rows5 += [_row("other/unclassified", 0.30) for _ in range(15)]
    check("floor-inclusive", verdict(rows5, 15.0)["verdict"], "CLASS-DETECTOR-ONLY")  # 0.70 exactly
    rows6 = rows5[:34] + [_row("other/unclassified", 0.30) for _ in range(16)]
    check("floor-flip", verdict(rows6, 15.0)["verdict"], "MARGINAL")  # 0.68 < floor

    # arm 7: class_table() must not crash on a cohort with no big-gap convergence.
    t = class_table([_row("weather/daily-max", 0.01, conv=None)])
    check("table-noconv", t[0]["conv_med_min"], None)

    print(f"SELFTEST: {7 - len(fails) if not fails else max(0, 7 - len(fails))}/7 arms passed")
    for f in fails:
        print("  FAIL " + f)
    return not fails


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true", help="machine-readable block after the table")
    ap.add_argument("--limit", type=int, default=None, help="last N markets only (smoke test)")
    ap.add_argument("--show-residue", action="store_true",
                    help="list the big-gap markets that are NOT fact-after-close (the seed set)")
    args = ap.parse_args(argv)
    if args.selftest:
        return 0 if selftest() else 1
    rows, skipped, n_mkts, span_days, per_day = read_db(limit_markets=args.limit)
    v = report(rows, skipped, n_mkts, span_days, per_day)
    if args.show_residue:
        print()
        print("RESIDUE SEED (gap at close >= %.2f, class not fact-after-close) -- every row is a"
              " candidate instance a published-FACT clock would have to explain:" % BIG_GAP)
        seeds = sorted((r for r in rows if r["gap_close"] >= BIG_GAP and r["cls"] not in FACT_AFTER),
                       key=lambda r: -r["gap_close"])
        for r in seeds:
            conv = "never" if r["conv_min"] is None else f"{r['conv_min']:.0f}m"
            print(f"  {r['gap_close']:.3f}  conv@{conv:>6s}  {r['cls']:24s}  {r['marketId'][:78]}")
        print(f"  ({len(seeds)} rows)")
    if args.json:
        print(json.dumps({"verdict": v, "classes": class_table(rows),
                          "population": n_mkts, "span_days": round(span_days, 2),
                          "resolved_per_day": round(per_day, 3)}, indent=1))
    return 0 if v["verdict"] in ("CLASS-DETECTOR-ONLY", "CANDIDATE-POPULATION", "MARGINAL") else 2


if __name__ == "__main__":
    sys.exit(main())
