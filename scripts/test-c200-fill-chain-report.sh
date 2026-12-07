#!/bin/bash
# Tests for the report() step of copybot-c200-fill-chain.sh.
#
# WHY: this shim's only emitted line carried the visible-slice denominator ("0 of 1 pending leg"),
# which on 2026-12-07 stood in for a 2,047-leg unstamped book. These cases pin the three behaviours
# that make the number honest and the silence meaningful:
#   1. 0 stamped + a non-empty BOOK backlog  -> speak, quoting the BOOK backlog (not the slice)
#   2. no BASIS line                          -> FAIL LOUD (the book number is unknown)
#   3. book backlog 0                         -> silent (a genuine no-op)
#   4. stamped > 0                            -> speak, still quoting the BOOK backlog
#
# The live state file is backed up and restored: the hook under test writes it.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
WORK=$(mktemp -d "${TMPDIR:-/tmp}/c200filltest.XXXXXX") || exit 1
STATE=logs/c200-fill-chain-state.json
SAVED=""
[ -f "$STATE" ] && SAVED=$(cat "$STATE")
restore() {
  if [ -n "$SAVED" ]; then printf '%s\n' "$SAVED" > "$STATE"; else rm -f "$STATE"; fi
  rm -rf "$WORK"
}
trap restore EXIT

FAILS=0
check() { # name expected_substring actual
  if printf '%s' "$3" | grep -qF -- "$2"; then
    echo "  PASS  $1"
  else
    echo "  FAIL  $1 — expected to contain: $2"
    echo "        got: $3"
    FAILS=$((FAILS + 1))
  fi
}
check_rc() { # name expected actual
  if [ "$2" = "$3" ]; then echo "  PASS  $1 (rc=$3)"; else echo "  FAIL  $1 — expected rc=$2, got $3"; FAILS=$((FAILS + 1)); fi
}

run() { # fixture_file -> stdout
  FILL_CHAIN_REPORT_ONLY="$(cat "$1")" bash scripts/cron-scripts/copybot-c200-fill-chain.sh 2>&1
}

# The hook writes the live state file and suppresses a repeat line when the BOOK backlog has not
# changed, so every case must start from a known baseline or it tests the previous case's state.
setstate() { # pending
  printf '{"at": %s, "pending": %s, "visible": 1, "stamped": 0}\n' "$(date +%s)" "$1" > "$STATE"
}

# Real resolver output on 2026-12-07, with the dry-run tail replaced by the apply-mode DONE line.
cat > "$WORK/apply.txt" <<'EOF'
VERDICTS (legs with no stamp yet, INSIDE this run's population only):
  filled      0
  unfilled    0
  unresolved  1  (left NULL — books unchanged)
  already stamped 1,305 · leg row missing 0
  BASIS: C-200 non-demo legs — 1,305 stamped, 2,047 with NO stamp. This run could see 1 of those 2,047 (intent present in the artifact); 2,046 are INVISIBLE here and keep booking at p(fill)=1.
  => resolution coverage 0.0% of 1 (floor 80% was WAIVED)

DONE. 0 legs stamped.
EOF

cat > "$WORK/nobasis.txt" <<'EOF'
VERDICTS (legs with no stamp yet, INSIDE this run's population only):
  filled      0
  unfilled    0
  unresolved  1  (left NULL — books unchanged)
  already stamped 1,305 · leg row missing 0
  => resolution coverage 0.0% of 1 (floor 80% was WAIVED)

DONE. 0 legs stamped.
EOF

cat > "$WORK/clean.txt" <<'EOF'
VERDICTS (legs with no stamp yet, INSIDE this run's population only):
  filled      0
  unfilled    0
  unresolved  0  (left NULL — books unchanged)
  already stamped 3,352 · leg row missing 0
  BASIS: C-200 non-demo legs — 3,352 stamped, 0 with NO stamp. This run could see 0 of those 0 (intent present in the artifact); 0 are INVISIBLE here and keep booking at p(fill)=1.
  => resolution coverage n/a — 0 pending legs (every leg already carries a stamp)

DONE. 0 legs stamped.
EOF

cat > "$WORK/stamped.txt" <<'EOF'
VERDICTS (legs with no stamp yet, INSIDE this run's population only):
  filled      3
  unfilled    2
  unresolved  1  (left NULL — books unchanged)
  already stamped 1,305 · leg row missing 0
  BASIS: C-200 non-demo legs — 1,310 stamped, 2,042 with NO stamp. This run could see 6 of those 2,042 (intent present in the artifact); 2,036 are INVISIBLE here and keep booking at p(fill)=1.
  => resolution coverage 83.3% of 6 (floor 80% was WAIVED)

DONE. 5 legs stamped.
EOF

echo "case 1 — 0 stamped, book backlog 2,047 (state said 2,040, so this is a change)"
setstate 2040
out=$(run "$WORK/apply.txt"); rc=$?
check_rc "case 1 rc" 0 "$rc"
check "case 1 quotes the BOOK backlog" "BOOK backlog: 2047" "$out"
check "case 1 names the invisible count" "2046 are INVISIBLE" "$out"
if printf '%s' "$out" | grep -qF "of 1 pending leg(s)"; then
  echo "  FAIL  case 1 still reports the visible slice as the pending population"
  FAILS=$((FAILS + 1))
fi

echo "case 2 — BASIS line missing"
out=$(run "$WORK/nobasis.txt"); rc=$?
check_rc "case 2 rc (must not be a clean 0)" 1 "$rc"
check "case 2 is loud" "no parseable BASIS line" "$out"

echo "case 3 — book backlog 0"
out=$(run "$WORK/clean.txt"); rc=$?
check_rc "case 3 rc" 0 "$rc"
if [ -z "$out" ]; then echo "  PASS  case 3 silent"; else echo "  FAIL  case 3 spoke on a clean book: $out"; FAILS=$((FAILS + 1)); fi

echo "case 4 — stamped > 0"
out=$(run "$WORK/stamped.txt"); rc=$?
check_rc "case 4 rc" 0 "$rc"
check "case 4 reports what it stamped" "stamped 5 new legs" "$out"
check "case 4 still quotes the BOOK backlog" "BOOK backlog: 2042" "$out"

echo "case 5 — same book backlog as last tick, 0 stamped"
setstate 2047
out=$(run "$WORK/apply.txt"); rc=$?
check_rc "case 5 rc" 0 "$rc"
if [ -z "$out" ]; then echo "  PASS  case 5 silent (no change, no weekly reminder due)"; else echo "  FAIL  case 5 spoke with nothing new: $out"; FAILS=$((FAILS + 1)); fi

echo
if [ "$FAILS" -eq 0 ]; then echo "ALL PASS"; exit 0; fi
echo "$FAILS FAILURE(S)"; exit 1
