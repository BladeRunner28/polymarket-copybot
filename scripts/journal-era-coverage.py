#!/usr/bin/env python3
"""
Journal era coverage — every decision row must be attributable to a rule-set era.

READ-ONLY. Opens prisma/dev.db with mode=ro and prints. Writes nothing, changes no
rule, gate or threshold.

WHY THIS EXISTS (Lane B, 2026-12-03 20:00 run)
    scripts/score-trades.ts writes DecisionJournal from three arms. The scoring arm
    stamped `ruleSetVersion`; the two EARLY exits (v52 sweep-dedupe "coalesced into
    open copy", v61 observe-only "wallet outside the current top-N") did not. The
    rows are still skips with the right reason — so nothing decided moved — but
    every "which gate refuses most, by rule set" read was silently short, and any
    era split over DecisionJournal (e.g. src/lib/shadow-read.ts clause (d)) prints
    UNVERIFIABLE over a population that is merely unversioned.
    The writer now routes both arms through src/lib/pre-scoring-skip.ts, which
    stamps the era. This script is the alarm that says whether that is still true.

THE FALSIFIER
    `--since <ISO8601>` exits 1 if ANY skip row created at or after that instant
    carries no ruleSetVersion. Point it at the deploy time of the fix and it can
    only pass while the writer stamps what it writes. Historical rows (22,098,
    written before the fix) are reported, never counted against the assertion and
    never backfilled — the era they were scored under is not stored anywhere else,
    and deriving it from createdAt would be an invented basis.

BASIS PRINTED WITH EVERY NUMBER: population = DecisionJournal rows with
decision='skip'; level = one row; clock = the row's own createdAt (UTC);
db = prisma/dev.db, opened read-only.

WINDOW CLOCK (fixed 2026-12-04, Lane B)
    The 24h/7d/30d windows were anchored on `max(createdAt)` — the last row the
    journal happens to hold — so "last 24h" meant "the final 24h of observed
    rows", and a dead writer slid every window backwards with it. Two hollow
    passes followed: the windows still printed a full, healthy day about a
    population that ended days ago, and `--since` past the last row printed
    "ASSERT PASS — 0 skip row(s) written at/after X" over ZERO examined rows.
    The windows now anchor on the wall clock and print the lag; a population
    older than --max-age-h (default 6h) exits 1 as STALE, and a --since with
    nothing after it exits 1 as VACUOUS. Both are in --selftest.

USAGE
    python3 scripts/journal-era-coverage.py
    python3 scripts/journal-era-coverage.py --since 2026-12-04T02:00:00Z
    python3 scripts/journal-era-coverage.py --selftest
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prisma", "dev.db")
WINDOWS = (("24h", 86_400_000), ("7d", 7 * 86_400_000), ("30d", 30 * 86_400_000))


def parse_iso(s: str) -> int:
    """ISO-8601 -> epoch ms. 'Z' accepted; a naive stamp is read as UTC (stated, not guessed)."""
    t = s.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(t)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def fmt_ms(ms):
    if ms is None:
        return "—"
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rows_from_db(path: str):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT createdAt, decision, ruleSetVersion, risksJson FROM DecisionJournal WHERE decision='skip'"
        ).fetchall()
    finally:
        con.close()
    return [dict(r) for r in rows]


def class_of(risks_json: str) -> str:
    """The histogram class is risksJson[0]; anything else is named as unparseable rather than dropped."""
    import json

    try:
        arr = json.loads(risks_json or "[]")
    except Exception:
        return "<unparseable risksJson>"
    if not isinstance(arr, list) or not arr:
        return "<no risk named>"
    first = arr[0]
    return first if isinstance(first, str) and first.strip() else "<no risk named>"


def has_era(r) -> bool:
    """An era is a POSITIVE integer. NULL and a non-positive stamp are both 'no era' (0 never occurs
    in the live table — measured 2026-12-04T02:0xZ — but a reader must not be able to call it an era)."""
    v = r.get("ruleSetVersion")
    return isinstance(v, int) and v > 0


def coverage(rows, now_ms=None):
    """Counts over the whole population. Returns a dict; no printing, so --selftest can assert on it.

    WINDOW CLOCK = WALL CLOCK, not the newest row. Anchoring "last 24h" on max(createdAt) made the
    window the last 24h of *observed* rows: if the writer stopped, every window slid backwards with it
    and printed a full, healthy-looking day of skips (or "0 skips | 0 unattributed (—)") about a
    population that ended days ago. A reader asking "is the stamp still landing" would be answered by
    a number that cannot move. `last` stays available so the lag can be printed and asserted.
    """
    total = len(rows)
    unattr = [r for r in rows if not has_era(r)]
    last = max([r["createdAt"] for r in rows], default=None)
    if now_ms is None:
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    per_window = {}
    for name, span in WINDOWS:
        if last is None:
            per_window[name] = (0, 0)
            continue
        cut = now_ms - span
        win = [r for r in rows if r["createdAt"] >= cut]
        per_window[name] = (len(win), sum(1 for r in win if not has_era(r)))
    classes = {}
    for r in unattr:
        k = class_of(r.get("risksJson") or "")
        c = classes.setdefault(k, {"n": 0, "first": r["createdAt"], "last": r["createdAt"]})
        c["n"] += 1
        c["first"] = min(c["first"], r["createdAt"])
        c["last"] = max(c["last"], r["createdAt"])
    return {
        "total": total,
        "unattributed": len(unattr),
        "first": min([r["createdAt"] for r in rows], default=None),
        "last": last,
        "now": now_ms,
        "lag_h": (None if last is None else (now_ms - last) / 3_600_000.0),
        "windows": per_window,
        "classes": classes,
    }


def assert_clean(rows, since_ms: int):
    """The falsifier: rows created at/after `since_ms` must all carry an era."""
    bad = [r for r in rows if r["createdAt"] >= since_ms and not has_era(r)]
    return bad


def pct(n, d):
    return "—" if not d else f"{100.0 * n / d:.2f}%"


def report(rows, since_ms=None, now_ms=None, max_age_h=6.0):
    cv = coverage(rows, now_ms)
    print("JOURNAL ERA COVERAGE — DecisionJournal, decision='skip'")
    print("basis: population = skip rows · level = one row · clock = row createdAt (UTC) · db read-only")
    print("       'without a rule-set era' = ruleSetVersion NULL or non-positive (an era is a positive integer)")
    print(
        f"window clock = wall clock {fmt_ms(cv['now'])} · newest skip row {fmt_ms(cv['last'])}"
        + (f" (lag {cv['lag_h']:.2f}h)" if cv["lag_h"] is not None else " (no rows)")
    )
    print(
        f"lifetime: {cv['total']:,} skips | {cv['unattributed']:,} without a rule-set era "
        f"({pct(cv['unattributed'], cv['total'])}) | span {fmt_ms(cv['first'])} .. {fmt_ms(cv['last'])}"
    )
    for name, _ in WINDOWS:
        tot, un = cv["windows"][name]
        print(f"  last {name:<3}: {tot:,} skips | {un:,} unattributed ({pct(un, tot)})")
    rc = 0
    # Freshness is a precondition for every window above: a stale population makes "last 24h" a
    # statement about a day that ended before the last row, not about today.
    if cv["lag_h"] is None:
        print(f"STALE — no skip row at all in the journal; every window above is UNKNOWN, not clean.")
        rc = 1
    elif cv["lag_h"] > max_age_h:
        print(
            f"STALE — newest skip row is {cv['lag_h']:.1f}h old (> {max_age_h:g}h): the windows above "
            f"describe the population that ENDED at {fmt_ms(cv['last'])}, not the last 24h/7d/30d. "
            f"The writer has stopped; this is NOT a clean coverage read."
        )
        rc = 1
    if cv["classes"]:
        print("unattributed classes (lifetime, ~class = risksJson[0]):")
        for k, v in sorted(cv["classes"].items(), key=lambda kv: -kv[1]["n"]):
            print(f"  {v['n']:>7,}  {fmt_ms(v['first'])} .. {fmt_ms(v['last'])}  {k[:110]}")
    else:
        print("unattributed classes: none")
    if since_ms is not None:
        bad = assert_clean(rows, since_ms)
        n_after = sum(1 for r in rows if r["createdAt"] >= since_ms)
        if bad:
            print(
                f"ASSERT FAIL — {len(bad)} skip row(s) created at/after {fmt_ms(since_ms)} carry no rule-set era "
                f"(newest {fmt_ms(max(r['createdAt'] for r in bad))}); a writer arm has lost its stamp."
            )
            for r in bad[:5]:
                print(f"  {fmt_ms(r['createdAt'])}  {class_of(r.get('risksJson') or '')[:100]}")
            rc = 1
        elif n_after == 0:
            # THE HOLLOW PASS. With no row at/after the cutoff, "0 without an era" is true and
            # meaningless: nothing was examined, so the writer may have been dead the whole time.
            # Measured failure mode 2026-12-04: point --since at a stalled writer and the old code
            # printed "ASSERT PASS — 0 skip row(s)" and exited 0.
            print(
                f"ASSERT VACUOUS — 0 skip row(s) written at/after {fmt_ms(since_ms)}: nothing was checked, "
                f"so this is NOT a pass (the writer may be silent; see the freshness line above)."
            )
            rc = 1
        else:
            print(
                f"ASSERT PASS — {n_after:,} skip row(s) written at/after {fmt_ms(since_ms)}, "
                f"0 without a rule-set era."
            )
    return rc


def selftest():
    arms = []

    def arm(name, fn):
        try:
            fn()
            arms.append((name, True, ""))
        except AssertionError as e:
            arms.append((name, False, str(e)))

    day = 86_400_000
    t0 = parse_iso("2026-12-04T02:00:00Z")

    def row(ms, v, cls="coalesced into open copy — x"):
        import json
        return {"createdAt": ms, "decision": "skip", "ruleSetVersion": v, "risksJson": json.dumps([cls])}

    def a1():  # clean window passes
        rows = [row(t0 - 10 * day, None), row(t0 + 1000, 74), row(t0 + 2000, 74)]
        assert assert_clean(rows, t0) == [], "a post-cutoff stamped row must pass"
        assert coverage(rows)["unattributed"] == 1, "the pre-cutoff row must still be counted"

    def a2():  # one unattributed row after the cutoff must fail
        rows = [row(t0 + 5000, None)]
        assert len(assert_clean(rows, t0)) == 1, "an unattributed post-cutoff row must FAIL"

    def a3():  # a non-positive stamp is not an era, and must FAIL the assertion
        rows = [row(t0 + 5000, 0)]
        assert len(assert_clean(rows, t0)) == 1, "a stamped 0 must count as missing"
        assert coverage(rows)["unattributed"] == 1

    def a4():  # classes are counted, not dropped
        a = row(t0 - day, None, "coalesced into open copy — x")
        b = row(t0 - day, None, "observation-only: wallet outside the current top-25 copy set")
        c = {"createdAt": t0 - day, "decision": "skip", "ruleSetVersion": None, "risksJson": "not json"}
        cv = coverage([a, b, c])
        assert len(cv["classes"]) == 3, f"expected 3 classes, got {sorted(cv['classes'])}"
        assert any("<unparseable" in k for k in cv["classes"]), "an unparseable row must be named, not dropped"

    def a5():  # empty population is explicit, not a pass by accident
        cv = coverage([])
        assert cv["total"] == 0 and cv["windows"]["24h"] == (0, 0)
        assert pct(0, 0) == "—", "0/0 must not print as 0.00%"

    def a6():  # the window is wall-clock, not "the newest N hours of observed rows"
        # writer stopped 3 days before `now`: the last 24h must read ZERO rows, not the final day of data
        stopped = [row(t0 - 3 * day, 74), row(t0 - 3 * day + 1000, 74), row(t0 - 3 * day + 2000, 74)]
        cv = coverage(stopped, t0)
        assert cv["windows"]["24h"] == (0, 0), f"last 24h must be empty, got {cv['windows']['24h']}"
        assert cv["windows"]["7d"][0] == 3, f"7d must hold the 3 old rows, got {cv['windows']['7d']}"
        assert round(cv["lag_h"], 1) == 72.0, f"lag must be stated, got {cv['lag_h']}"

    def a7():  # a stale population is NOT a clean read
        import contextlib, io
        stopped = [row(t0 - 3 * day, 74)]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = report(stopped, None, t0, 6.0)
        out = buf.getvalue()
        assert rc == 1, f"a 72h-old population must exit 1, got {rc}"
        assert "STALE" in out, "the stale read must say STALE"

    def a8():  # --since with nothing after the cutoff is VACUOUS, not a pass
        import contextlib, io
        rows = [row(t0 - 10 * day, 74)]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = report(rows, t0, t0, 6.0)
        out = buf.getvalue()
        assert rc == 1, f"0 rows after the cutoff must exit 1, got {rc}"
        assert "VACUOUS" in out and "ASSERT PASS" not in out, "must not print a pass over 0 rows"

    def a9():  # ...and a non-vacuous clean window still passes
        import contextlib, io
        rows = [row(t0 - 10 * day, None), row(t0 + 1000, 75), row(t0 + 2000, 75)]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = report(rows, t0, t0, 6.0)
        out = buf.getvalue()
        assert rc == 0, f"a clean window must exit 0, got {rc}"
        assert "ASSERT PASS — 2 " in out, out[-300:]

    for name, fn in (
        ("clean window passes, historical rows still counted", a1),
        ("unattributed row after the cutoff FAILS", a2),
        ("a stamped 0 is not an era (fails the assertion)", a3),
        ("unparseable risksJson is named as a class", a4),
        ("empty population is explicit", a5),
        ("windows anchor on wall clock, not the newest row", a6),
        ("stale population exits 1 and says STALE", a7),
        ("--since over 0 rows is VACUOUS, not a pass", a8),
        ("non-vacuous clean window still passes", a9),
    ):
        arm(name, fn)

    ok = sum(1 for _, good, _ in arms if good)
    for name, good, msg in arms:
        print(("  PASS " if good else "  FAIL ") + name + ("" if good else f"  — {msg}"))
    print(f"selftest: {ok}/{len(arms)}")
    return 0 if ok == len(arms) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="DecisionJournal rule-set-era coverage (read-only)")
    ap.add_argument("--since", help="ISO-8601 instant; exit 1 if any skip row at/after it has no era")
    ap.add_argument("--db", default=DB, help="sqlite path (default prisma/dev.db)")
    ap.add_argument("--max-age-h", type=float, default=6.0,
                    help="exit 1 when the newest skip row is older than this (default 6h)")
    ap.add_argument("--now", help="ISO-8601 instant to use as 'now' (testing the window clock)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if not os.path.exists(args.db):
        print(f"DB UNAVAILABLE — {args.db} does not exist. NOT DETERMINABLE, not 'clean'.", file=sys.stderr)
        return 2
    try:
        rows = rows_from_db(args.db)
    except sqlite3.Error as e:
        print(f"DB UNAVAILABLE — {e}. NOT DETERMINABLE, not 'clean'.", file=sys.stderr)
        return 2

    since = parse_iso(args.since) if args.since else None
    now_ms = parse_iso(args.now) if args.now else None
    return report(rows, since, now_ms, args.max_age_h)


if __name__ == "__main__":
    sys.exit(main())
