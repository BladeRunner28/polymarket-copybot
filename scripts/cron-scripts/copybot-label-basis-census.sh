#!/bin/bash
# LABEL-BASIS STDOUT CENSUS — scheduled caller (approved card rec-d58c555ea75b, 2026-12-09).
#
# WHY THIS EXISTS
# scripts/label-basis-stdout-census.py is a FAILABLE gate: it exits 1 when any arm that prints a
# win-rate/AUC/Brier/hit-rate figure does not name its BASIS (OUTCOME / EXIT / MARK), or when a
# file's declared basis disagrees with the label it computes. On 2026-12-09 the card said what was
# still wrong with it: "it passes today but nothing ever runs it". A gate with no caller is the same
# defect class as the fields it guards — the 2026-10-26 label defect (same legs: win rate 0.484 vs
# 0.626) can only be caught on the next script someone writes, and only if something is watching.
#
# CONTRACT (matches copybot-verify-bankroll-limits)
#   PASS -> one line to the log, EMPTY stdout (the job is deliver: local, so a clean day is silent)
#   FAIL -> the census's own UNNAMED/MISMATCH/BLIND lines to stdout, exit 1; the job's
#           failure_deliver: origin turns that into a page.
#
# PASS REQUIRES A DENOMINATOR (2026-12-11 self-audit). "RESULT: PASS" alone is not evidence: if
# discovery() ever returned no files (a rename, a bad cwd, a regex change) the census would print
# RESULT: PASS over 0 arms and this wrapper would log a clean day. So accept PASS only with
# ARM LINES >= 1 AND POPULATION >= 1 files; anything else is a broken gate, not a green one.
set -uo pipefail

REPO=/Users/xsnyde2/polymarket-copybot
LOG="$REPO/logs/cron/copybot-label-basis-census.log"
mkdir -p "$(dirname "$LOG")"

cd "$REPO" || exit 1
stamp=$(date "+%Y-%m-%dT%H:%M:%S%z")

LOCKDIR=/tmp/copybot-label-basis-census.lock
if ! mkdir "$LOCKDIR" 2>/dev/null; then
  if [ -n "$(find "$LOCKDIR" -maxdepth 0 -mmin +30 2>/dev/null)" ]; then
    echo "breaking stale lock (>30 min) and continuing" >>"$LOG"
    rmdir "$LOCKDIR" 2>/dev/null
    mkdir "$LOCKDIR" 2>/dev/null || exit 0
  else
    echo "previous run still active — skipping ($stamp)" >>"$LOG"
    exit 0
  fi
fi
trap 'rmdir "$LOCKDIR" 2>/dev/null || true' EXIT

echo "=== run $stamp ===" >>"$LOG"
OUT=$(python3 scripts/label-basis-stdout-census.py 2>&1)
RC=$?
echo "$OUT" >>"$LOG"

arml=$(printf '%s\n' "$OUT" | sed -n 's/^ARM LINES \([0-9][0-9]*\).*/\1/p' | head -1)
popl=$(printf '%s\n' "$OUT" | sed -n 's/^POPULATION \([0-9][0-9]*\) files.*/\1/p' | head -1)
arml=${arml:-0}
popl=${popl:-0}

if [ "$RC" -eq 0 ]; then
  if ! printf '%s\n' "$OUT" | grep -q '^RESULT: PASS'; then
    echo "🔴 label-basis census exited 0 but printed no 'RESULT: PASS' line — treat as UNVERIFIED, not clean."
    printf '%s\n' "$OUT" | tail -6
    exit 1
  fi
  if [ "$arml" -lt 1 ] || [ "$popl" -lt 1 ]; then
    echo "🔴 label-basis census says PASS over an EMPTY population (ARM LINES=${arml}, files=${popl}) — the gate checked nothing."
    printf '%s\n' "$OUT" | tail -6
    exit 1
  fi
  echo "label-basis census ok: $arml arm line(s) named across $popl files" >>"$LOG"
  exit 0
fi

# FAIL — the census's own verdict lines, one per line, go to stdout so the page says what broke.
echo "🔴 label-basis census FAILED at $stamp — an arm prints a metric without naming its basis (or names one basis and computes another):"
printf '%s\n' "$OUT" | grep -E 'UNNAMED|MISMATCH|BLIND|RESULT:|^ARM LINES' | head -20
echo "   Fix: add the basis to the printed line (or a declaration banner) in the file named above."
echo "   Full output: logs/cron/copybot-label-basis-census.log   Read: python3 scripts/label-basis-stdout-census.py"
exit "$RC"
