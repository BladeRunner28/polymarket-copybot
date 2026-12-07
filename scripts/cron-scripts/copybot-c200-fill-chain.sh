#!/bin/bash
# c200 fill-aware booking chain — refresh the print-through evidence, then stamp verdicts.
#
# WHY THIS EXISTS: the resolver (scripts/c200-fill-resolve.ts) can only stamp a leg when the
# print-through artifact holds evidence for its intent. The artifact had no scheduled writer
# (mtime 2026-10-26, two days stale), so on its own the flip would decay to a no-op within days:
# every new leg would stay fillStatus NULL and keep booking at p(fill)=1, which is exactly the
# fiction the flip exists to remove. An artifact with no writer is a card that lies.
#
# Run by cron with no_agent=true: stdout is the notification. Silent on a healthy no-op tick
# (watchdog pattern); speaks when it stamped something, when a stage failed, when the resolver
# ran but printed no result line, or when it stamped 0 of a non-empty pending set (see below).
#
# FILL_CHAIN_REPORT_ONLY=<resolver stdout> runs ONLY the report step against that text and exits.
# It is a test hook (scripts/test-c200-fill-chain-report.sh) so the shipped parsing runs against
# real resolver output; unset in cron, so production always executes the stages below.

set -uo pipefail
cd "$HOME/polymarket-copybot" 2>/dev/null || { echo "c200 fill chain: repo directory missing"; exit 1; }
export DATABASE_URL="${DATABASE_URL:-file:./dev.db}"
STATE="logs/c200-fill-chain-state.json"

# Turn the resolver's stdout into either silence or one line. $1 = resolver stdout.
report() {
  local out="$1" done_line n pending cov now last lastn
  local basis_line book_pending invisible
  # The resolver's result line is the ONLY thing that tells this shim what happened. If it is absent
  # the interface drifted, and the old code's `N=${N:-0}` turned that into a silent healthy no-op
  # forever. Say so instead.
  done_line=$(printf '%s' "$out" | grep -oE 'DONE\. [0-9,]+ legs stamped' | head -1)
  if [ -z "$done_line" ]; then
    echo "c200 fill chain: resolver exited 0 but printed NO 'DONE. N legs stamped' line — this shim cannot tell what it did this tick (interface drift, not a clean no-op). Output tail:"
    printf '%s\n' "$out" | tail -6
    return 1
  fi
  n=$(printf '%s' "$done_line" | grep -oE '[0-9,]+' | head -1 | tr -d ',')
  n=${n:-0}

  # Pending = legs with no stamp yet, WITHIN THIS TICK'S POPULATION (the legs whose intent the
  # print-through artifact carries). It is NOT the book's unstamped backlog — see the BASIS read
  # immediately below, which exists because this number alone published a 2,047-leg blind spot as
  # "1 pending leg" (measured 2026-12-07).
  pending=$(printf '%s' "$out" | awk '/^ *unresolved /{gsub(",","",$2); print $2; exit}')
  pending=${pending:-0}
  cov=$(printf '%s' "$out" | grep -oE 'resolution coverage (n/a|[0-9.]+% of [0-9,]+)' | head -1)
  cov=${cov:-resolution coverage not printed}

  # BOOK backlog, from the resolver's own BASIS line: every C-200 non-demo leg with no stamp, and how
  # many of those this chain cannot see at all. THE DEFECT THIS FIXES (2026-12-07): the only line this
  # job ever emitted was built from `unresolved` alone, and printed, verbatim —
  #   "stamped 0 of 1 pending leg(s) — ALL unresolved ... resolution coverage 0.0% of 1"
  # while the database held 2,047 C-200 legs with fillStatus NULL and the resolver's BASIS line (which
  # the shim captured and threw away) said "could see 1 of those 2,047; 2,046 are INVISIBLE here".
  # A 1-in-2,047 denominator made a book-wide blind spot read as one stubborn leg. Worse, the
  # `pending -le 0` no-op guard below used the same visible count, so a tick whose artifact carried no
  # intents at all would exit SILENTLY while the whole book went unstamped.
  basis_line=$(printf '%s' "$out" | grep -E '^ *BASIS: C-200 non-demo legs' | head -1)
  book_pending=$(printf '%s' "$basis_line" | grep -oE '[0-9,]+ with NO stamp' | head -1 | tr -dc '0-9')
  invisible=$(printf '%s' "$basis_line" | grep -oE '[0-9,]+ are INVISIBLE' | head -1 | tr -dc '0-9')
  if [ -z "$book_pending" ] || [ -z "$invisible" ]; then
    echo "c200 fill chain: resolver printed no parseable BASIS line — the BOOK's unstamped population is unknown this tick, and the visible-slice count cannot stand in for it (interface drift, not a clean no-op). Output tail:"
    printf '%s\n' "$out" | tail -6
    return 1
  fi

  if [ "$n" -gt 0 ]; then
    echo "c200 fill-aware: stamped $n new legs — $cov. BOOK backlog: $book_pending C-200 legs still carry NO stamp, $invisible of them invisible to this chain (they book at p(fill)=1)."
    return 0
  fi
  if [ "$book_pending" -le 0 ]; then
    return 0                      # genuine no-op: every C-200 leg carries a stamp
  fi

  # 0 stamped WITH a non-empty BOOK backlog is not a no-op: either every leg this tick could see
  # resolved to 'unresolved', or the artifact carried no intent at all — both are the coverage decay
  # this chain exists to catch. Speaking every tick would be a nag, so: speak on any CHANGE in the
  # BOOK backlog (the number that actually matters), else at most weekly.
  now=$(date +%s)
  last=$(sed -n 's/.*"at": *\([0-9][0-9]*\).*/\1/p' "$STATE" 2>/dev/null | head -1)
  last=${last:-0}
  lastn=$(sed -n 's/.*"pending": *\([0-9][0-9]*\).*/\1/p' "$STATE" 2>/dev/null | head -1)
  lastn=${lastn:--1}
  mkdir -p logs
  if [ "$book_pending" -ne "$lastn" ] || [ $((now - last)) -ge 604800 ]; then
    printf '{"at": %s, "pending": %s, "visible": %s, "stamped": %s}\n' "$now" "$book_pending" "$pending" "$n" > "$STATE"
    echo "c200 fill-aware: stamped 0 — BOOK backlog: $book_pending C-200 leg(s) carry NO fill stamp; this tick could see $pending of them, $invisible are INVISIBLE to this chain and keep booking at p(fill)=1. $cov. Re-reported when the book backlog changes, or weekly."
  else
    printf '{"at": %s, "pending": %s, "visible": %s, "stamped": %s}\n' "$last" "$book_pending" "$pending" "$n" > "$STATE"
  fi
  return 0
}

if [ -n "${FILL_CHAIN_REPORT_ONLY:-}" ]; then
  report "$FILL_CHAIN_REPORT_ONLY"
  exit $?
fi

# Stage 1 — evidence. Network-dependent (data-api prints + our L2 corpus).
PT_OUT=$(/usr/bin/env python3 scripts/c200-printthrough.py 2>&1)
PT_RC=$?
if [ $PT_RC -ne 0 ]; then
  echo "c200 fill chain: print-through FAILED (rc=$PT_RC) — resolver NOT run, so no leg was stamped this tick"
  printf '%s\n' "$PT_OUT" | tail -8
  exit 1
fi

# Stage 2 — verdicts. --apply stamps only fillStatus IS NULL rows (idempotent).
OUT=$(/usr/bin/env npx tsx scripts/c200-fill-resolve.ts --apply 2>&1)
RC=$?
if [ $RC -ne 0 ]; then
  echo "c200 fill chain: resolver FAILED (rc=$RC) — booking unchanged"
  printf '%s\n' "$OUT" | tail -10
  exit 1
fi

report "$OUT"
exit $?
