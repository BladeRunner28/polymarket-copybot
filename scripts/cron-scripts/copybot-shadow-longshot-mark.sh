#!/bin/bash
# CopyBot: resolve pending long-shot shadow-ladder candidates + publish the
# shadow-book summary (2026-09-11 C-200 daily report Change 1, approved;
# freeze-allowed instrumentation — never touches live rules/positions).
set -euo pipefail
LOG=/Users/xsnyde2/polymarket-copybot/logs/cron/copybot-shadow-longshot.log
mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
echo "=== run $(date "+%Y-%m-%dT%H:%M:%S") ==="
LOCKDIR=/tmp/copybot-shadow-longshot.lock
if ! mkdir "$LOCKDIR" 2>/dev/null; then
  if [ -n "$(find "$LOCKDIR" -maxdepth 0 -mmin +45 2>/dev/null)" ]; then
    echo "breaking stale lock (>45 min) and continuing"; rmdir "$LOCKDIR" 2>/dev/null; mkdir "$LOCKDIR" 2>/dev/null || { echo "lock re-acquired by another run — skipping"; exit 0; }
  else
    echo "previous run still active — skipping (lockfile-skip)"; exit 0
  fi
fi
trap "rmdir \"$LOCKDIR\"" EXIT
cd /Users/xsnyde2/polymarket-copybot
unset DATABASE_URL
set -a; source .env; set +a
# 2026-12-16 self-audit (Lane B): the wallet-cap arm check (data/counterfactual-reconcile.json) is
# the ONLY thing that tells an empty wallet-cap feed apart from a broken writer, and NO scheduled
# job runs `npm run shadow:reconcile`. It aged past ARM_CHECK_STALE_MS (7d) twice — observed STALE
# at 2026-11-22 and again 2026-12-05..12-16 — so the hourly summary printed "arm check is STALE …
# Last read: DORMANT" quoting a dead book snapshot (12-16: $910.02 ceiling / nearest wallet
# 0xdd1536 $200 22.0% vs live $899.64 / 0xeaac36 $39.46 4.4%, a 7.1x vs 34.4x headroom claim).
# Refresh the gate when it is ≥6d old, BEFORE shadow:mark rewrites the summary from it. A failed
# refresh is logged and never fatal: candidate resolution still runs.
if [ ! -f data/counterfactual-reconcile.json ] || [ -n "$(find data/counterfactual-reconcile.json -mtime +5 2>/dev/null)" ]; then
  echo "reconcile arm check: refresh due (missing or >=6d old)"
  npm run --silent shadow:reconcile -- --quiet 2>&1 | tail -6 || echo "reconcile refresh FAILED — arm check stays stale"
fi
npm run --silent shadow:mark 2>&1 | tail -8
