#!/usr/bin/env python3
"""restate-open-positions.py — DailyReport.openPositions counted open LEGS, not positions.

WHY (2026-12-30 self-audit, Lane B — stored figure restatement, no rule/size/strategy touched)
------------------------------------------------------------------------------------------------
generateDailyReport wrote `openPositions: openTrades.length` — every status='open', isDemo=0 leg —
while the same report text splits "N position(s) + M unfilled, proven never filled" and the
Overview card counts POSITIONS only. The divergence begins 2026-10-28 (the day fill-aware booking
went live) and every report row since stores legs; 2026-12-29 stored 272 against 264 positions.
The writer is fixed (storedOpenPositions in src/lib/report.ts); this script restates the stored
rows.

METHOD (validated, not assumed)
  A leg was open at a report's createdAt T iff openedAt <= T and its finish time
  (min(closedAt, resolvedAt) when both exist, else the one that does) is NULL or > T.
  A leg open at T is a POSITION iff fillStatus != 'unfilled'.
  The reconstruction is first checked against the STORED value on LEGS: for 2026-10-28..2026-12-29
  reconstructed legs == stored openPositions on every row, so the same reconstruction's POSITIONS
  count is the certified value. Rows where legs != stored (the 2026-07-14..10-27 era, where the
  reconstruction under-counts by a constant ~18) are NOT touched.
  Rows where legs == stored AND positions == stored are left alone. Rows with no unfilled leg in
  the open book at T are unaffected by construction.

Run:
  python3 scripts/restate-open-positions.py            # dry run: print the before/after table
  python3 scripts/restate-open-positions.py --apply    # write, and save revert JSON
Revert: the --apply run writes data/open-positions-restatement-20261230.json ({id, date, before});
  `--revert <that file>` puts the old numbers back. git revert also restores the writer.
"""
import argparse
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
REVERT = os.path.join(ROOT, "data", "open-positions-restatement-20261230.json")


def load(con):
    reports = con.execute(
        "SELECT id, date, openPositions, createdAt FROM DailyReport ORDER BY date"
    ).fetchall()
    rows = con.execute(
        "SELECT openedAt, closedAt, resolvedAt, fillStatus FROM PaperTrade WHERE isDemo=0"
    ).fetchall()
    return reports, rows


def at_time(rows, t):
    legs = pos = 0
    for opened, closed, resolved, fstat in rows:
        if opened is None or opened > t:
            continue
        fins = [x for x in (closed, resolved) if x is not None]
        if fins and min(fins) <= t:
            continue
        legs += 1
        if fstat != "unfilled":
            pos += 1
    return legs, pos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--revert", default=None)
    args = ap.parse_args()

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True) if not args.apply else sqlite3.connect(DB)
    cur = con.cursor()

    if args.revert:
        data = json.load(open(args.revert))
        cur.execute("BEGIN")
        for r in data:
            cur.execute(
                "UPDATE DailyReport SET openPositions=? WHERE id=? AND date=?",
                (r["before"], r["id"], r["date"]),
            )
        con.commit()
        print(f"reverted {len(data)} row(s) from {args.revert}")
        return 0

    reports, rows = load(con)
    changes, skipped = [], []
    validated = 0
    already = 0
    for rid, date, stored, created in reports:
        legs, pos = at_time(rows, created)
        if legs != stored:
            if stored == pos and legs > pos:
                already += 1
            elif pos != stored:
                skipped.append((date, stored, legs, pos, "reconstruction legs != stored"))
            continue
        validated += 1
        if pos != stored:
            changes.append({"id": rid, "date": date, "before": stored, "after": pos,
                            "legs": legs, "unfilled_open": legs - pos})

    print(f"DailyReport rows {len(reports)}; reconstruction validated on {validated} row(s) "
          f"(legs == stored); {already} row(s) already positions-only; "
          f"{len(changes)} row(s) need restating; {len(skipped)} skipped")
    for c in changes:
        print(f"  {c['date']}  {c['before']} -> {c['after']}  "
              f"({c['legs']} open legs = {c['after']} positions + {c['unfilled_open']} never-filled)")
    if skipped:
        print("  skipped (leg reconstruction disagreed with the stored row):")
        for s in skipped[:5]:
            print(f"    {s[0]} stored {s[1]} legs {s[2]} pos {s[3]} — {s[4]}")

    if not args.apply or not changes:
        return 0
    cur.execute("BEGIN")
    for c in changes:
        cur.execute(
            "UPDATE DailyReport SET openPositions=? WHERE id=? AND date=? AND openPositions=?",
            (c["after"], c["id"], c["date"], c["before"]),
        )
        if cur.rowcount != 1:
            con.rollback()
            print(f"ABORT: {c['date']} did not update exactly 1 row")
            return 1
    con.commit()
    json.dump(changes, open(REVERT, "w"), indent=1)
    print(f"applied {len(changes)} row(s); revert data -> {REVERT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
