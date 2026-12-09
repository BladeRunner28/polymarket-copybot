#!/usr/bin/env python3
"""population — the ONE place that decides which settled legs are POSITIONS."""
from __future__ import annotations

UNFILLED = "unfilled"
NULL_LABEL = "NULL"


def is_position(fill_status) -> bool:
    return (fill_status or NULL_LABEL) != UNFILLED


def fill_aware_sql(col: str = "fillStatus") -> str:
    return f"({col} IS NULL OR {col} <> '{UNFILLED}')"

THE_LAW = """THE LAW (matches src/lib/win-rate.ts and the reconciliation in scripts/analyze-calibration.py):

  EXCLUDE fillStatus='unfilled' -- the resolver proved the market never came to our price, so
  the leg was never a position. Never ZERO it: a zero row still depresses a rate denominator
  and passes for a real zero-dollar outcome.
  KEEP fillStatus IS NULL -- unadjudicated is not unfilled; dropping it silently is the
  mirror-image defect.
  PRINT the excluded count and the money it carried, and RECONCILE booked = kept + excluded
  or report FAILURE rather than a number.

Callers that feed a SIZING input must treat a changed read as Lane A (see
scripts/calibrate-premium.py and scripts/build-decision-dataset.py, propose-only).
Stdlib only. Self-test: python3 scripts/lib/population.py
"""


def basis_line(*, population: str, clock: str, level: str, booked: int, kept: int,
               excluded: int, excluded_pnl=None, extra: str = "") -> str:
    money = "" if excluded_pnl is None else " carrying " + usd(excluded_pnl) + " of booked PnL"
    tail = ("; " + extra) if extra else ""
    return ("[basis FILL-AWARE: population = " + population + "; level = " + level +
            "; clock = " + clock + "; booked " + fmt(booked) + " settled legs -> " +
            fmt(kept) + " positions + " + fmt(excluded) + " excluded fillStatus='unfilled'" +
            money + ". fillStatus NULL is KEPT (unadjudicated is not unfilled)." + tail + "]")


def fmt(n) -> str:
    return format(int(n), ",d")


def usd(v) -> str:
    sign = "+" if v >= 0 else "-"
    return sign + chr(36) + format(abs(float(v)), ",.2f")


def reconcile(booked: int, kept: int, excluded: int):
    ok = booked == kept + excluded
    if ok:
        return True, "reconciles: " + fmt(kept) + " + " + fmt(excluded) + " = " + fmt(booked)
    return False, ("DOES NOT RECONCILE: " + fmt(kept) + " + " + fmt(excluded) + " = " +
                   fmt(kept + excluded) + " vs booked " + fmt(booked) + " (short " +
                   fmt(booked - kept - excluded) + ")")


def split(rows, status_of=lambda r: r):
    kept, gone = [], []
    for r in rows:
        (kept if is_position(status_of(r)) else gone).append(r)
    return kept, gone


def self_test() -> int:
    fails = 0
    arms = 0

    def arm(name, cond, detail=""):
        nonlocal fails, arms
        arms += 1
        if not cond:
            fails += 1
        print("  " + ("PASS" if cond else "FAIL") + "  " + name + ((" — " + detail) if detail and not cond else ""))

    arm("a filled leg is a position", is_position("filled"))
    arm("a NULL fillStatus is a position (unadjudicated, not proven unfilled)", is_position(None))
    arm("an unfilled leg is NOT a position", not is_position(UNFILLED))
    arm("the SQL predicate keeps NULL and drops only unfilled",
        fill_aware_sql() == "(fillStatus IS NULL OR fillStatus <> 'unfilled')", fill_aware_sql())

    kept, gone = split(["filled", None, UNFILLED, UNFILLED], status_of=lambda s: s)
    arm("split() routes every class: 2 kept / 2 excluded", (len(kept), len(gone)) == (2, 2),
        str(len(kept)) + "/" + str(len(gone)))

    ok, msg = reconcile(10, 7, 3)
    arm("reconciliation passes when the buckets sum", ok, msg)
    ok, msg = reconcile(10, 9, 0)
    arm("reconciliation FAILS when a row sits in no bucket (the 2026-12-05 l2-retention shape)",
        (not ok) and "DOES NOT RECONCILE" in msg, msg)

    line = basis_line(population="p", clock="c", level="leg", booked=1234, kept=1200,
                      excluded=34, excluded_pnl=12.5)
    arm("the basis line names population, clock, level and all three counts",
        all(x in line for x in ("population = p", "clock = c", "level = leg",
                                "1,234", "1,200", "34")), line)
    arm("the basis line carries the excluded money", "+" + chr(36) + "12.50" in line, line)
    arm("the basis line says NULL is kept", "NULL is KEPT" in line, line)

    print("selftest: " + str(arms - fails) + "/" + str(arms) + " arms")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(self_test())
