#!/usr/bin/env bash
# L2 recorder watchdog — the in-Hermes equivalent of the LaunchAgent's KeepAlive.
#
# WHY THIS EXISTS: the recorder got started by hand once and nothing supervised it, so it died at ~03:19 on
# 2026-09-26 and L2 coverage stopped with no alarm. A KeepAlive LaunchAgent is written
# (~/Library/LaunchAgents/com.xsnyde2.copybot-l2-recorder.plist) but bootstrap/submit is BLOCKED inside a
# supervised Hermes gateway, so this script is what actually restarts the recorder in the meantime. If the
# agent ever gets bootstrapped by hand, this becomes a redundant second net (it no-ops while one is alive).
#
# SPILL COVERAGE (2026-12-05): since the 2026-11-24 cold archive replaced 43,458 tapes with symlinks onto
# /Volumes, the recorder cannot append to any archived asset that re-enters the universe — it writes those
# snapshots to data/l2-spill/ instead ("recording continues"). 16,356 such appends happened with no alarm
# before 2026-12-04, and after the spill fix the ONLY surface was a heartbeat counter (`spill=N/Massets`)
# and one log line per asset that nothing watched: the process is alive, so this watchdog used to say
# nothing. A spill means a market's book window is off the primary tape, so a fill verdict on it may be
# unprovable — that is an alert, not a healthy quiet. Deduped per ASSET ID (not per count), so a counter
# reset on restart cannot re-page and one asset cannot page every 5 minutes.
#
# Silent while the recorder is healthy — empty stdout means the cron delivers nothing. It speaks only when
# it restarted the recorder, when the recorder is alive but wedged, or when a NEW asset starts spilling.
set -uo pipefail
cd /Users/xsnyde2/polymarket-copybot

PATTERN='scripts/record-l2.ts'
STALE_LIMIT=600          # heartbeat is every 15s; 40 missed beats = the process is wedged, not busy
LOCK=/tmp/copybot-l2-recorder-watchdog.lock
SPILL_STATE=${SPILL_STATE:-data/l2-spill-alert-state.txt}
SPILL_LOG=${SPILL_LOG:-logs/record-l2.log}

count() { pgrep -f "$PATTERN" 2>/dev/null | wc -l | tr -d ' '; }
heartbeat_age() { echo $(( $(date +%s) - $(stat -f %m logs/record-l2.log 2>/dev/null || echo 0) )); }

# One alert per asset that has never spilled before. The recorder logs `[l2] SPILL <assetId>:` exactly
# once per asset per process; the state file keeps the ids seen across restarts and log rotations.
spill_check() {
  local logf="$1" ids newtotal line assetids nnew
  [ -f "$logf" ] || return 0
  ids=$(grep -o '\[l2\] SPILL [A-Za-z0-9_-]*' "$logf" 2>/dev/null | awk '{print $3}' | sort -u)
  [ -n "$ids" ] || return 0
  touch "$SPILL_STATE" 2>/dev/null || return 0
  newtotal=$(comm -23 <(printf '%s\n' "$ids") <(sort -u "$SPILL_STATE"))
  [ -n "$newtotal" ] || return 0
  printf '%s\n' "$newtotal" >> "$SPILL_STATE"
  nnew=$(printf '%s\n' "$newtotal" | wc -l | tr -d ' ')
  line=$(tail -n 200 "$logf" | grep -o 'spill=[0-9]*/[0-9]*assets' | tail -1)
  assetids=$(printf '%s' "$newtotal" | head -4 | tr '\n' ' ')
  echo "🚨 **L2 spill: ${nnew} new asset(s) cannot be appended to the primary tape** — cold-archive symlink unwritable, so the recorder is writing these books to data/l2-spill/. Recording continues, but a fill on their markets may be unprovable from the primary tape. Heartbeat: ${line:-spill=unknown}. Affected: ${assetids}$([ "$nnew" -gt 4 ] && echo "(+$((nnew-4)) more)"). \`python3 scripts/l2-spill-report.py\` names the markets and the dollar exposure. (One alert per asset; repeats are silent.)"
}

# --selftest: prove the three arms on synthetic logs, never on the live recorder.
if [ "${1:-}" = "--selftest" ]; then
  t=$(mktemp -d)
  SPILL_STATE="$t/state.txt"
  pass=0
  fail=0
  : > "$t/none.log"
  out=$(spill_check "$t/none.log")
  if [ -z "$out" ]; then pass=$((pass+1)); echo "  PASS silent on a log with no SPILL line"; else fail=$((fail+1)); echo "  FAIL silent on a log with no SPILL line -> $out"; fi
  printf '%s\n' '[l2] heartbeat conns=1 open=1 spill=0/0assets' '[l2] SPILL aaa111: primary not writable (EPERM) -> data/l2-spill/' > "$t/spill.log"
  out=$(spill_check "$t/spill.log")
  case "$out" in *"L2 spill"*) pass=$((pass+1)); echo "  PASS alerts on a new spilling asset";; *) fail=$((fail+1)); echo "  FAIL alerts on a new spilling asset -> $out";; esac
  out=$(spill_check "$t/spill.log")
  if [ -z "$out" ]; then pass=$((pass+1)); echo "  PASS silent on the same asset next tick"; else fail=$((fail+1)); echo "  FAIL silent on the same asset next tick -> $out"; fi
  printf '%s\n' '[l2] SPILL bbb222: primary not writable (EPERM) -> data/l2-spill/' >> "$t/spill.log"
  out=$(spill_check "$t/spill.log")
  case "$out" in *"bbb222"*) pass=$((pass+1)); echo "  PASS alerts on a second asset and names it";; *) fail=$((fail+1)); echo "  FAIL alerts on a second asset and names it -> $out";; esac
  echo "SELFTEST $([ "$fail" -eq 0 ] && echo PASS || echo FAIL) — $pass/$((pass+fail))"
  rm -rf "$t"
  [ "$fail" -eq 0 ]
  exit $?
fi

if ! mkdir "$LOCK" 2>/dev/null; then
  if [ -n "$(find "$LOCK" -maxdepth 0 -mmin +10 2>/dev/null)" ]; then
    rmdir "$LOCK" 2>/dev/null; mkdir "$LOCK" 2>/dev/null || exit 0
  else
    exit 0               # a previous run is still working — never start a second recorder
  fi
fi
trap 'rmdir "$LOCK"' EXIT

n=$(count)
if [ "$n" -ge 1 ]; then
  age=$(heartbeat_age)
  if [ "$age" -gt "$STALE_LIMIT" ]; then
    echo "🚨 **L2 recorder is wedged** — the process is alive but its heartbeat log has not been written for ${age}s (limit ${STALE_LIMIT}s; it beats every 15s). Killing and restarting it: sockets stopped delivering, so every pinned-market window in that gap is unmeasurable."
    pkill -f "$PATTERN" || true
    sleep 5
    python3 scripts/start-l2-recorder.py
    sleep 20
    if [ "$(count)" -ge 1 ]; then
      echo "  restart OK — $(tail -1 logs/record-l2.log)"
    else
      echo "  ⚠️ restart FAILED — last lines: $(tail -3 logs/record-l2.log | tr '\n' ' | ')"
    fi
  fi
  spill_check "$SPILL_LOG"
  exit 0                 # healthy: say nothing (unless a new asset started spilling, above)
fi

echo "🚨 **L2 recorder was DOWN** — restarting it ($(date '+%H:%M:%S')). Book snapshots and the pinned-market quote tape had stopped, so any C-200 dispatch in the gap is unmeasurable."
python3 scripts/start-l2-recorder.py
sleep 20
if [ "$(count)" -ge 1 ]; then
  echo "  restart OK — $(tail -1 logs/record-l2.log)"
else
  echo "  ⚠️ restart FAILED — last lines: $(tail -3 logs/record-l2.log | tr '\n' ' | ')"
fi
