#!/usr/bin/env python3
"""factsheet-status-audit.py — read the typed input-health sidecar and answer its gate.

The card's gate (2026-11-09): "14-run clock starts on implementation; each run emits one typed row
per block and an audit count per state. After 14 runs read the JSONL — if >=1 block was
`gated_off` or `void`-with-rows in those runs and the same run's fact sheet carried no line about
it, promote the typed states into the fact-sheet header; else drop."

This script is that read, and it answers the gate as TWO clauses because the card wrote two:
  clause 1 — did any run in the counted window carry a `gated_off` block, or a `void`/
             `rate_limited` block WITH rows (the shape where a number was published under an input
             that failed)?  A `no_results` state never fires it — that is the honest quiet source
             the whole file exists to distinguish from a dead one.
  clause 2 — did that same run's fact sheet carry NO line about it?  This is EVALUATED against the
             retained sheet (data/cache/research-recon/factsheet-latest.md), never asserted: only
             the latest sheet is kept, so the honest answer is "determinable on 1 of N runs".

REPAIRED 2026-11-28 (Lane B, same card). Two printed bases that lied:
  (a) the line headed `window:` printed the FILE's first run beside a verdict computed over the last
      N runs, so it named a 2026-11-09 start for a window that began 2026-11-17. The counted window
      is now printed as itself, with the file span on its own line.
  (b) a manual re-run counted as a collection day, so "14 runs" could mean 12 days. Both are printed.
  (c) clause 2 was not evaluated at all — the verdict simply asserted "they are ALREADY named under
      '## Input health' on every run". It is now read off the sheet, block by block, and an unnamed
      block FAILS clause 2 with the block id named.

Usage: python3 scripts/factsheet-status-audit.py [--runs 14] [--path FILE] [--sheet FILE]
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import factsheet_status  # noqa: E402

GATE_RUNS = 14

_RUN_LINE = re.compile(r"^- run (\S+): (\d+) blocks")
_NOTOK_LINE = re.compile(r"^- not ok: (.*)$")


def sheet_path(status: Path) -> Path:
    """The retained fact sheet that sits beside the sidecar."""
    return status.parent / "factsheet-latest.md"


def counted_runs(order: list, n: int) -> list:
    """The LAST n runs, in file order — the set every verdict below is computed over."""
    return order[-n:] if len(order) > n else list(order)


def span_line(label: str, run_ids: list) -> str:
    if not run_ids:
        return "  %s: (none)" % label
    return "  %s: %s .. %s" % (label, run_ids[0], run_ids[-1])


def parse_sheet(text: str) -> dict | None:
    """Read the Input health section of a fact sheet.

    Returns {run, blocks, named} or None when the sheet carries no audit line at all. The LAST
    audit line wins: if a sheet ever accumulates sections, the newest run is the one it describes.
    """
    run, blocks, named = None, None, None
    for line in text.splitlines():
        m = _RUN_LINE.match(line.strip())
        if m:
            run, blocks, named = m.group(1), int(m.group(2)), None
            continue
        m2 = _NOTOK_LINE.match(line.strip())
        if m2 and run is not None and named is None:
            named = m2.group(1)
    if run is None:
        return None
    return {"run": run, "blocks": blocks, "named": named or ""}


def hot_rows(rows: list) -> list:
    """Rows that fired the gate's FIRST clause: gated_off anywhere, or void/rate_limited WITH rows."""
    return [r for r in rows if r.get("state") == "gated_off"
            or (r.get("state") in ("void", "rate_limited") and (r.get("n") or 0) > 0)]


def clause2(sheet: dict | None, grouped: dict, counted: list) -> dict:
    """Did the sheet for THIS run name every non-ok block? Never a guess, never a default YES."""
    if sheet is None:
        return {"state": "no_sheet"}
    if sheet["run"] not in grouped:
        return {"state": "unknown_run", "run": sheet["run"]}
    rows = grouped[sheet["run"]]
    non_ok = [r for r in rows if r.get("state") != "ok"]
    named = sheet["named"]
    unnamed = [r.get("block") for r in non_ok if r.get("block") not in named]
    return {"state": "named" if not unnamed else "unnamed",
            "run": sheet["run"],
            "in_window": sheet["run"] in counted,
            "blocks_claimed": sheet["blocks"],
            "blocks_in_sidecar": len(rows),
            "non_ok": len(non_ok),
            "unnamed": unnamed}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=GATE_RUNS,
                    help="how many runs the gate counts (default %d)" % GATE_RUNS)
    ap.add_argument("--path", default=None, help="override the JSONL path (default: the live one)")
    ap.add_argument("--sheet", default=None, help="override the fact-sheet path (default: beside the JSONL)")
    a = ap.parse_args()

    path = Path(a.path) if a.path else factsheet_status.status_path()
    rows, bad = factsheet_status.load_rows(path)
    if not rows:
        print("input-health sidecar: %s" % path)
        print("  NO ROWS — the collector has not written since the writer was added"
              + ("" if not path.exists() else " (%d unparseable line(s) in the file)" % bad))
        print("  GATE: cannot fire — it needs >= %d runs with a typed row per block" % a.runs)
        return 1

    # Schema drift is reported, never swallowed: a row that no longer validates means the closed
    # key set moved without this reader.
    invalid = 0
    for r in rows:
        try:
            factsheet_status.validate_row(r)
        except Exception:  # noqa: BLE001 - any schema failure counts as drift, never a crash
            invalid += 1

    grouped = factsheet_status.runs(rows)
    order = list(grouped)
    print("input-health sidecar: %s" % path)
    print("  %d rows, %d run(s), %d unparseable line(s), %d row(s) failing the closed schema"
          % (len(rows), len(order), bad, invalid))
    if bad:
        print("  ! unparseable lines are a LOWER BOUND on the history — a torn write is missing, "
              "not absent")
    print()

    trigger_runs = []
    for run_id in order:
        rs = grouped[run_id]
        c = Counter(r.get("state") for r in rs)
        states = ", ".join("%s=%d" % (s, c.get(s, 0)) for s in factsheet_status.STATES)
        print("  %s  %d blocks — %s" % (run_id, len(rs), states))
        hot = hot_rows(rs)
        if hot:
            trigger_runs.append((run_id, hot))
            for r in hot:
                print("      ! %s=%s n=%s (%s)" % (r.get("block"), r.get("state"),
                                                  r.get("n"), r.get("note") or "no note"))

    print()
    counted = counted_runs(order, a.runs)
    days = sorted({rid[:10] for rid in counted})
    # The verdict is computed over the last `a.runs` runs. Both spans are printed so neither can be
    # read as the other — this exact confusion is what the 2026-11-28 repair fixed.
    print(span_line("counted window", counted)
          + "  (%d run(s) over %d UTC day(s) — a manual re-run is a run, not a day)"
          % (len(counted), len(days)))
    print(span_line("file span     ", order)
          + "  (%d run(s) on file; the verdict does NOT cover these)" % len(order))

    fired = [x for x in trigger_runs if x[0] in counted]
    sheet_file = Path(a.sheet) if a.sheet else sheet_path(path)
    sheet = None
    if sheet_file.exists():
        try:
            sheet = parse_sheet(sheet_file.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            sheet = None
    c2 = clause2(sheet, grouped, counted)
    print()
    print("  CLAUSE 1 (a dead/gated feed was typed, not zeroed): %d of %d counted run(s) fired"
          % (len(fired), len(counted)))
    if c2["state"] == "no_sheet":
        print("  CLAUSE 2 (that run's fact sheet named it): NOT DETERMINABLE — no retained sheet at %s"
              % sheet_file)
    elif c2["state"] == "unknown_run":
        print("  CLAUSE 2 (that run's fact sheet named it): sheet describes run %s, which is not in "
              "the sidecar — cannot be checked" % c2["run"])
    else:
        print("  CLAUSE 2 (that run's fact sheet named it): sheet run %s, %d blocks claimed vs %d in "
              "the sidecar, %d block(s) not ok, %d UNNAMED%s"
              % (c2["run"], c2["blocks_claimed"], c2["blocks_in_sidecar"], c2["non_ok"],
                 len(c2["unnamed"]),
                 ("" if not c2["unnamed"] else " (" + ", ".join(c2["unnamed"]) + ")"))
              + ("" if c2["in_window"] else "  ! this run is OUTSIDE the counted window"))
        if c2["blocks_claimed"] != c2["blocks_in_sidecar"]:
            print("      ! the sheet claims %d blocks but the sidecar wrote %d for that run"
                  % (c2["blocks_claimed"], c2["blocks_in_sidecar"]))
        if c2["non_ok"]:
            # Only the retained sheet can answer this, so the coverage is stated rather than implied.
            print("      (only the latest sheet is retained: clause 2 is determinable on 1 of %d "
                  "counted run(s), so read it as a demonstration, not a 14-run series)"
                  % len(counted))

    print()
    if len(counted) < a.runs:
        print("GATE: NOT YET — %d/%d runs. Earliest fire: run %d."
              % (len(counted), a.runs, a.runs))
    elif fired:
        print("GATE: FIRED — %d of %d counted run(s) carried a gated_off block or a "
              "void/rate_limited block with rows:" % (len(fired), len(counted)))
        for run_id, hot in fired:
            print("  %s: %s" % (run_id, ", ".join(
                "%s=%s(n=%s)" % (r.get("block"), r.get("state"), r.get("n")) for r in hot)))
        if c2["state"] == "unnamed":
            print("  Next step (card): PROMOTE — the sheet did not name %s, so the reader-facing "
                  "line is missing." % ", ".join(c2["unnamed"]))
        elif c2["state"] == "named":
            print("  Next step (card): ALREADY PROMOTED — the retained sheet names every non-ok "
                  "block of its own run under '## Input health'; the card's remaining work is to be "
                  "CLOSED, not built.")
        else:
            print("  Next step (card): promote the typed states into the fact-sheet header — clause 2 "
                  "is UNMEASURED here (see above), so nothing may be claimed about it.")
    else:
        print("GATE: DID NOT FIRE — no run in the counted window had a gated_off block or a "
              "void/rate_limited block carrying rows. Per the card: drop.")
    if invalid or bad:
        print("NOTE: the verdict above is over the parseable, schema-valid rows only.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
