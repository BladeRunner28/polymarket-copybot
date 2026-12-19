#!/bin/bash
# CopyBot EOD chain WITHOUT the auto-tuner — the catch-up / held-rule variant of
# copybot-eod.sh.
#
# WHY THIS EXISTS (2026-10-14): the 10-13 22:00 EOD crashed mid-chain (load-time
# ReferenceError in src/lib/fill-intent.ts, card outage-20261013-fill-intent-tdz),
# so the leaderboard refresh, outcome review, training export, daily report,
# calibration pass, insider scoring and the three measurement lines never ran.
# Re-running copybot-eod.sh to recover them would ALSO run `update:rules`, which
# applies evidence-based RuleSet changes automatically (`runRuleUpdate`, changedBy
# "hermes") — and its 48h governance lockout (v44, after the last user-approved
# v62 change at 2026-10-12 11:20) had just expired at 2026-10-14 11:20, so it was
# free to fire on a day the user had marked VOID (16h of frozen booking). Auto
# rule application is a live-lane change and needs its own approval: this script
# runs everything EXCEPT that step, and says so in the log.
#
# Use it for: catching up a missed EOD, or any night the auto-tuner must be held.
# Use copybot-eod.sh for normal nights (it includes update:rules).
#
# Idempotent enough to re-run: scan/leaderboard is an upsert, review:outcomes
# re-judges settled rows, report:daily upserts by DATE (so tonight's 22:00 run
# overwrites whatever this writes), and every measurement stage here is read-only.
set -uo pipefail
LOG=/Users/xsnyde2/polymarket-copybot/logs/cron/copybot-eod-catchup.log
mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
echo "=== EOD CATCH-UP run $(date "+%Y-%m-%dT%H:%M:%S") — chain minus update:rules ==="
cd /Users/xsnyde2/polymarket-copybot
unset DATABASE_URL
set -a; source .env; set +a

step() { echo; echo "--- $1 ---"; }

# NON-POSITIONAL CAPTURE (2026-12-19 self-audit, Lane B — same repair the scheduled chain got
# on 2026-11-22 in copybot-eod.sh, never mirrored into this recovery variant). Measured against
# the live scripts today (DATA_MODE=live, 06:5x CST):
#   report:daily        prints 35 lines -> `tail -30` dropped lines 1-5: the title line, the
#                       calendar-day (closedAt ?? resolvedAt) clock/basis line, the
#                       "**🤖 STANDARD Bot (Infinite Pool):**" heading, and that lane's PnL and
#                       Win Rate lines. A catch-up log therefore began mid-book with an
#                       unlabelled STANDARD Win Rate.
#   analyze-calibration prints 45 lines -> `tail -30` dropped the header
#                       ("Calibration analysis (BANKROLL_200, ...)"), the basis/reconciliation
#                       lines and the WHOLE price-band block; the first surviving row was a bare
#                       hour line.
# Print the body whole; only a runaway (>RUN_SHOW_MAX lines) is cut, HEAD + TAIL with the real
# line count printed so the truncation is visible in the log instead of inferred.
RUN_SHOW_MAX=400
show_run() {   # show_run <label> <file>
  local label=$1 f=$2 n
  n=$(wc -l < "$f" 2>/dev/null | tr -d ' '); n=${n:-0}
  if [ "$n" -le "$RUN_SHOW_MAX" ]; then
    cat "$f"
  else
    head -20 "$f"
    echo "[EOD] $label: body is $n lines, over the $RUN_SHOW_MAX-line log cap — HEAD 20 + TAIL $((RUN_SHOW_MAX - 20)) shown here; the run's full output was NOT written to this log."
    tail -n $((RUN_SHOW_MAX - 20)) "$f"
  fi
  return 0
}

step "scan:leaderboard"
npm run --silent scan:leaderboard 2>&1 | tail -1

step "review:outcomes (judge settled outcomes)"
npm run --silent review:outcomes 2>&1 | tail -5

step "export:training (ML-1 capture)"
npm run --silent export:training 2>&1 | grep -E "Exported [0-9]+ rows|: n=[0-9]+ y_net_entry=|^(  (label arms|market features|columns|target distribution|sums):)|pnl_(gross|net_entry|net_full):|reconciliation:|reproduce:" || true

step "update:rules — HELD"
echo "SKIPPED (not failed): auto rule application is a live-lane change and this chain ran on a"
echo "day marked VOID (16h booking outage). Run copybot-eod.sh tonight, or ask for it explicitly."
echo "No read-only preview exists: runRuleUpdate() calls collectSamples()/applyRuleChanges() together"
echo "and neither is exposed for a proposal-only probe, so the alternative is running it or not."

step "report:daily"
RPT_TMP=$(mktemp "${TMPDIR:-/tmp}/copybot-eod-catchup-report.XXXXXX")
npm run --silent report:daily >"$RPT_TMP" 2>&1
show_run "report:daily" "$RPT_TMP"
rm -f "$RPT_TMP"

step "analyze-calibration.py (band z / excess return)"
CAL_TMP=$(mktemp "${TMPDIR:-/tmp}/copybot-eod-catchup-calibration.XXXXXX")
python3 scripts/analyze-calibration.py >"$CAL_TMP" 2>&1
show_run "analyze-calibration" "$CAL_TMP"
rm -f "$CAL_TMP"

step "score-insiders.ts"
npx tsx scripts/score-insiders.ts 2>&1 | tail -15

step "wallet-status-split.ts (measurement only)"
npx tsx scripts/wallet-status-split.ts 2>&1 | tail -2 || echo "WARN: wallet-status-split failed (measurement only, EOD unaffected)"

step "edge-copy-cost.ts (measurement only)"
npx tsx scripts/edge-copy-cost.ts 2>&1 | tail -10 || echo "WARN: edge-copy-cost failed (measurement only, EOD unaffected)"

step "event-family-concentration.ts (measurement only)"
npx tsx scripts/event-family-concentration.ts 2>&1 | tail -8 || echo "WARN: event-family-concentration failed (measurement only, EOD unaffected)"

echo
echo "=== EOD CATCH-UP complete $(date "+%Y-%m-%dT%H:%M:%S") ==="
