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


def coverage(rows):
    """Counts over the whole population. Returns a dict; no printing, so --selftest can assert on it."""
    total = len(rows)
    unattr = [r for r in rows if not has_era(r)]
    now = max([r["createdAt"] for r in rows], default=None)
    per_window = {}
    for name, span in WINDOWS:
        if now is None:
            per_window[name] = (0, 0)
            continue
        cut = now - span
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
        "last": now,
        "windows": per_window,
        "classes": classes,
    }


def assert_clean(rows, since_ms: int):
    """The falsifier: rows created at/after `since_ms` must all carry an era."""
    bad = [r for r in rows if r["createdAt"] >= since_ms and not has_era(r)]
    return bad


def pct(n, d):
    return "—" if not d else f"{100.0 * n / d:.2f}%"


def report(rows, since_ms=None):
    cv = coverage(rows)
    print("JOURNAL ERA COVERAGE — DecisionJournal, decision='skip'")
    print("basis: population = skip rows · level = one row · clock = row createdAt (UTC) · db read-only")
    print("       'without a rule-set era' = ruleSetVersion NULL or non-positive (an era is a positive integer)")
    print(
        f"lifetime: {cv['total']:,} skips | {cv['unattributed']:,} without a rule-set era "
        f"({pct(cv['unattributed'], cv['total'])}) | span {fmt_ms(cv['first'])} .. {fmt_ms(cv['last'])}"
    )
    for name, _ in WINDOWS:
        tot, un = cv["windows"][name]
        print(f"  last {name:<3}: {tot:,} skips | {un:,} unattributed ({pct(un, tot)})")
    if cv["classes"]:
        print("unattributed classes (lifetime, ~class = risksJson[0]):")
        for k, v in sorted(cv["classes"].items(), key=lambda kv: -kv[1]["n"]):
            print(f"  {v['n']:>7,}  {fmt_ms(v['first'])} .. {fmt_ms(v['last'])}  {k[:110]}")
    else:
        print("unattributed classes: none")
    rc = 0
    if since_ms is not None:
        bad = assert_clean(rows, since_ms)
        if bad:
            print(
                f"ASSERT FAIL — {len(bad)} skip row(s) created at/after {fmt_ms(since_ms)} carry no rule-set era "
                f"(newest {fmt_ms(max(r['createdAt'] for r in bad))}); a writer arm has lost its stamp."
            )
            for r in bad[:5]:
                print(f"  {fmt_ms(r['createdAt'])}  {class_of(r.get('risksJson') or '')[:100]}")
            rc = 1
        else:
            n_after = sum(1 for r in rows if r["createdAt"] >= since_ms)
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

    for name, fn in (
        ("clean window passes, historical rows still counted", a1),
        ("unattributed row after the cutoff FAILS", a2),
        ("a stamped 0 is not an era (fails the assertion)", a3),
        ("unparseable risksJson is named as a class", a4),
        ("empty population is explicit", a5),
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
    return report(rows, since)


if __name__ == "__main__":
    sys.exit(main())
