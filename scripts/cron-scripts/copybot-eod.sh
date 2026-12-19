#!/bin/bash
# CopyBot end-of-day: refresh leaderboard, judge outcomes, evolve rules, report.
set -euo pipefail
LOG=/Users/xsnyde2/polymarket-copybot/logs/cron/copybot-eod.log
mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
echo "=== run $(date "+%Y-%m-%dT%H:%M:%S") ==="
cd /Users/xsnyde2/polymarket-copybot
unset DATABASE_URL
set -a; source .env; set +a
# 2026-11-14 self-audit: EVERY pre-report step is BOUNDED.
#
# On 2026-11-13 this chain was killed by the harness at its 3600 s ceiling inside one
# step, so `report:daily` — six lines down — never ran: DailyReport has NO row for
# 2026-11-13 (every prior day has one) and no Discord report went out. The offending
# step could not be identified after the fact because each step's output is piped
# through `tail -N`, which flushes only at EOF, and a killed step never reaches EOF.
# Bounding each step (scripts/run-bounded.py kills the whole process group, so no orphan
# holds the SQLite DB) makes a slow step cost its OWN output and nothing else.
BOUNDED="python3 $PWD/scripts/run-bounded.py"

# NON-POSITIONAL CAPTURE (2026-11-22 self-audit, Lane B — instrument repair).
#
# A fixed `tail -N` on a step whose body GREW is a silent truncation of the review record, and it
# truncates the TOP, which is where the population, the clock and the lane label live. Measured
# against the live scripts on 2026-11-22 (not read off the code):
#   report:daily          prints 33 lines -> `tail -30` dropped lines 1-3, i.e. the title
#                         "CopyBot Comparative EOD Report — <date>", its
#                         "calendar day (closedAt ?? resolvedAt)" clock/basis line, and the
#                         "🤖 STANDARD Bot (Infinite Pool)" heading. The 2026-11-21 EOD log
#                         contains 0 occurrences of either string, so the first PnL line in the
#                         record belonged to no named lane and carried no clock.
#   analyze-calibration   prints 43 lines -> `tail -30` kept lines 14-43 (log's first row is
#                         "04:00 ET"): lost the header "Calibration analysis (BANKROLL_200,
#                         all-time, N=2862)", the WHOLE price-band block (ALL + 5 bands, incl.
#                         the longshot band +$5,128.30) and the "Returns by hour" label — the
#                         hour rows survived with no header saying what they were.
# The two `tail -20`->`tail -30` repairs documented below hit the same wall twice already; the N
# was never the fix, the positional cut was. Print the body whole. Only a runaway (>RUN_SHOW_MAX
# lines) is cut, and then it prints HEAD + TAIL with the real line count so the truncation is
# visible in the log instead of inferred from a missing header.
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

$BOUNDED --timeout 300 --label "scan:leaderboard" -- npm run --silent scan:leaderboard 2>&1 | tail -1 \
  || echo "[EOD] scan:leaderboard BOUNDED OUT or failed — continuing so the report still runs"
# v41 (tuning review #12, approved): ML-1 review/export output must be visible
# in the EOD log — tail -5 keeps the counts (previously tail -1 hid them).
$BOUNDED --timeout 900 --label "review:outcomes" -- npm run --silent review:outcomes 2>&1 | tail -5 \
  || echo "[EOD] review:outcomes BOUNDED OUT or failed — labels deferred to the next run"
# tuning review #54 rec 2 (approved 2026-10-13): the export block grew past `tail -5`, so the
# EXPORT ROW COUNT and the PER-ERA lines were being cut from the capture (last seen 10-10).
# Select those lines by PATTERN rather than by position, so growth cannot push them out again.
# Log-only: no report, PnL figure, rule or gate reads this block; `|| true` keeps `set -o pipefail`
# from failing the whole EOD when a pattern is absent (grep exits 1 on no match).
$BOUNDED --timeout 300 --label "export:training" -- npm run --silent export:training 2>&1 \
  | grep -E "Exported [0-9]+ rows|: n=[0-9]+ y_net_entry=|^(  (label arms|market features|columns|target distribution|sums):)|pnl_(gross|net_entry|net_full):|reconciliation:|reproduce:" || true
$BOUNDED --timeout 300 --label "update:rules" -- npm run --silent update:rules 2>&1 | tail -2 \
  || echo "[EOD] update:rules BOUNDED OUT or failed — the rules pass is deferred, the report is NOT"
# 2026-12-11 self-audit (Lane B, executing approved card rec-3b23582bf28f).
# update:rules is the only SCHEDULED writer of RuleSet rows, and BotBankroll's min/max columns
# are DISPLAY-ONLY with no writer at all — so every kellyMaxSizeUsd move left the row advertising
# the OLD ceiling and nothing said so. Measured: v75 cut it 100->25 on 12-03, the row still said
# 100 on 12-10, and profit-velocity published it as `clip $0.10-$100.00` against a book whose
# largest C-200 clip since the cut was $25.00 (136 legs). The monthly verifier could not speak
# until 2027-01-01. Mirror the enforced ceilings onto the display rows immediately after the
# rules pass, then verify: the rail is now consistent every night and drift cannot outlive a day.
# Non-fatal by design (the columns move nothing), but it is LOUD in this log and in the failure.
$BOUNDED --timeout 120 --label "mirror:bankroll-limits" -- npm run --silent mirror:bankroll-limits -- --apply 2>&1 | tail -5 \
  || echo "[EOD] mirror:bankroll-limits BOUNDED OUT or failed — the display rail may be stale (verify line below is the check)"
$BOUNDED --timeout 120 --label "verify:bankroll-limits" -- npm run --silent verify:bankroll-limits 2>&1 \
  | grep -E "^PASS:|DRIFT|^FAIL" || echo "[EOD] verify:bankroll-limits printed no PASS/DRIFT line — treat the display rail as UNVERIFIED"
# 2026-12-12 self-audit (Lane B, executing approved card rec-d010939f601d).
# The approved-vs-applied audit is the ONLY read that separates "the page says APPROVED" from
# "a commit, card or probe actually touched it" — and it had no caller at all, so it froze at the
# 2026-12-02 artifact (basis v74) while the 12-09 / 12-10 / 12-11 approval batches landed on top of
# it. Measured by hand 2026-12-12T12:5xZ: 157 approved = 38 gate-covered + 19 card-outside + 100
# no-card (6 commit-evidence, 94 UNTRACED) -> RECONCILES, rc 0. Log-only (success output is a
# 180-line table; nobody reads it daily): the reconcile line and the UNTRACED count are what move.
# Non-fatal — a red audit must not cost the day's report — but rc is echoed and named, and the
# full run is kept at logs/cron/approval-apply-audit.log so the default-only capture cannot hide it.
AUD_TMP=$(mktemp "${TMPDIR:-/tmp}/copybot-eod-apply-audit.XXXXXX")
if $BOUNDED --timeout 180 --label "approval-apply-audit" -- python3 scripts/approval-apply-audit.py --json data/approval-apply-state.json >"$AUD_TMP" 2>&1; then AUD_RC=0; else AUD_RC=$?; fi
cat "$AUD_TMP" >> logs/cron/approval-apply-audit.log
grep -E "reconciliation:|UNTRACED \(nothing names it" "$AUD_TMP" \
  || echo "[EOD] approval-apply-audit printed no reconciliation/UNTRACED line — treat the approved-vs-applied read as UNVERIFIED"
[ "$AUD_RC" -eq 0 ] || echo "[EOD] approval-apply-audit rc=$AUD_RC (1=bad rows, 2=decomposition shortfall) — full run appended to logs/cron/approval-apply-audit.log"
rm -f "$AUD_TMP"
# 2026-12-17 self-audit (Lane B, executing approved rec-339eeccb04f3 — "SCHEDULE the
# deflated-Sharpe read daily"). No cron entry anywhere ran scripts/deflated-sharpe-read.py,
# so data/deflated-sharpe-read.json froze at 2026-12-05T13:05Z and the EOD's own
# multiple-testing line (src/lib/selection-caveat.ts, stale past 48h) printed
# "STALE (11.6d old) ... re-run scripts/deflated-sharpe-read.py" on 2026-12-16 — a caveat
# certifying the book with a read taken before the settlements it is read against, and a
# rule-variant count N=75 against a book already at v77. The read is 0.33s, stdlib-only,
# read-only (writes the one artifact) and idempotent; this EOD chain is the report that
# quotes it, so it runs immediately before report:daily. Non-fatal — a failed read leaves
# the previous artifact and the 48h STALE flag in the report, loud here and in failure_deliver.
DSR_TMP=$(mktemp "${TMPDIR:-/tmp}/copybot-eod-deflated-sharpe.XXXXXX")
if $BOUNDED --timeout 120 --label "deflated-sharpe-read" -- python3 scripts/deflated-sharpe-read.py >"$DSR_TMP" 2>&1; then DSR_RC=0; else DSR_RC=$?; fi
grep -E "^= deflated-sharpe-read |^legs " "$DSR_TMP" | head -2 || echo "[EOD] deflated-sharpe-read printed no header line — multiple-testing caveat stays on its previous artifact"
[ "$DSR_RC" -eq 0 ] || echo "[EOD] deflated-sharpe-read failed (rc=$DSR_RC) — the EOD's multiple-testing line stays on its previous artifact and will read STALE past 48h"
rm -f "$DSR_TMP"
# polycopy-edge-cost-pair (2026-09-23): the report body grew 23 → 28 lines when
# the edge/copy-cost block landed, so `tail -20` would have dropped the report
# HEADER and the whole STANDARD block from the log (the report itself is
# unaffected — Discord and DailyReport.summary carry all of it). tail -30 keeps
# the block visible to the reviewer.
# 2026-11-22: the body is now 33 lines and `tail -30` was cutting the title, the
# calendar-day/clock line and the STANDARD lane heading. Captured whole via show_run()
# (see the NON-POSITIONAL CAPTURE note above); the exit code still fails the EOD, but only
# after the body is in the log.
RPT_TMP=$(mktemp "${TMPDIR:-/tmp}/copybot-eod-report.XXXXXX")
if $BOUNDED --timeout 900 --label "report:daily" -- npm run --silent report:daily >"$RPT_TMP" 2>&1; then RPT_RC=0; else RPT_RC=$?; fi
show_run "report:daily" "$RPT_TMP"
rm -f "$RPT_TMP"
[ "$RPT_RC" -eq 0 ] || { echo "[EOD] report:daily FAILED (rc=$RPT_RC) — body above, EOD marked failed"; exit "$RPT_RC"; }
# Calibration significance (excess return + z per price band / hour) — feeds
# the dashboard Performance page + the 18:00 Discord report next day.
# 2026-11-22: 43 lines vs `tail -30` — whole price-band block was being cut (see above).
CAL_TMP=$(mktemp "${TMPDIR:-/tmp}/copybot-eod-calibration.XXXXXX")
if $BOUNDED --timeout 300 --label "analyze-calibration" -- python3 scripts/analyze-calibration.py >"$CAL_TMP" 2>&1; then CAL_RC=0; else CAL_RC=$?; fi
show_run "analyze-calibration" "$CAL_TMP"
rm -f "$CAL_TMP"
[ "$CAL_RC" -eq 0 ] || { echo "[EOD] analyze-calibration FAILED (rc=$CAL_RC) — body above"; exit "$CAL_RC"; }
# Insider/anomaly wallet scoring (v40, Homerun audit) — stores scores, alerts
# Discord when a tracked wallet trips the flagged/watch thresholds.
# 2026-12-19 self-audit (Lane B): this line and six other steps (approval-apply-audit,
# report:daily, analyze-calibration, wallet-status-split, edge-copy-cost,
# event-family-concentration) were the pre-report steps NOT wrapped in $BOUNDED, so the header's
# "EVERY pre-report step is BOUNDED" claim was false for 7 of the chain's 14 external commands:
# a step hanging on the SQLite lock here would again consume the harness ceiling and take
# report:daily with it, the exact 2026-11-13 mode. Measured 2026-12-19 06:5x CST: all four tail
# steps finish in 0.3-1.0 s (score-insiders 0.72 s, wallet-status-split 0.28 s, edge-copy-cost
# 0.40 s, event-family-concentration 0.25 s), so the deadlines are hang guards, not runtime
# limits. score-insiders is FATAL on error (it raises alerts of its own — a silent WARN would be
# an alert path that delivers nowhere), so its rc is recorded here and re-raised AFTER
# report:daily below: a dead scorer costs the alert, not the day.
if $BOUNDED --timeout 300 --label "score-insiders" -- npx tsx scripts/score-insiders.ts 2>&1 | tail -15; then
  INSIDER_RC=0
else
  INSIDER_RC=$?
fi

# tuning review #33 rec 2 (user-approved 2026-09-22): READ-ONLY C-200 realized-PnL
# split across the wallet's CURRENT status. One greppable line per EOD run so the
# "tracked wallets lose / demoted wallets win" claim can be re-checked against a
# same-day SQL re-run instead of being re-derived from a fresh ad-hoc query each
# cycle. Measurement only — it gates nothing, so a failure here is a warning, not
# an EOD failure.
$BOUNDED --timeout 120 --label "wallet-status-split" -- npx tsx scripts/wallet-status-split.ts 2>&1 | tail -2 || echo "WARN: wallet-status-split failed or was bounded out (measurement only, EOD unaffected)"

# polycopy-edge-cost-pair (2026-09-23): the daily report now carries the EDGE /
# COPY-COST pair (src/lib/copy-cost.ts → src/lib/report.ts). This READ-ONLY
# script re-prints the same pair plus the ALL-LEGS variant that reconciles with
# the card's 2026-09-23 baseline (C-200 -3.03% on 1,982 legs, STANDARD +0.84% on
# 9,863) — the reviewer's re-runnable form. Measurement only; a failure is a
# warning, not an EOD failure. The script prints 8 lines (one-liner, window,
# report block, ALL-LEGS reconciliation, reproduce) — tail -10 keeps all of them,
# including the greppable first line.
$BOUNDED --timeout 120 --label "edge-copy-cost" -- npx tsx scripts/edge-copy-cost.ts 2>&1 | tail -10 || echo "WARN: edge-copy-cost failed or was bounded out (measurement only, EOD unaffected)"

# tuning review #38 rec 2 (user-approved 2026-09-28; carried from #36 R1 for a 3rd
# cycle): READ-ONLY concentration of the C-200 OPEN book by EVENT FAMILY. Why: the
# book is four single-leg $100 positions, one per family, and v55 (per-market) and
# v59 (per-wallet) both read 0 — the exposure is correlated ACROSS markets, which is
# the shape that produced the -$300 realisation #37 documented. The line prints the
# top-3 families with their share of open cost, the pre-registered family rule and
# the reproduce command, the top family's wallet split and the open-book wallet
# concentration (tuning #48 rec 1, approved 2026-10-07: a family can be eight city bets or
# ONE wallet's weather book); tail -8 keeps all six lines. Measurement only (no rule,
# size or cap reads it), so a failure is a warning, not an EOD failure.
$BOUNDED --timeout 120 --label "event-family-concentration" -- npx tsx scripts/event-family-concentration.ts 2>&1 | tail -8 || echo "WARN: event-family-concentration failed or was bounded out (measurement only, EOD unaffected)"

# 2026-12-19 self-audit: re-raise a score-insiders failure only now, after report:daily has run
# and written its DailyReport row (it is the only pre-report step whose rc is carried here).
[ "${INSIDER_RC:-0}" -eq 0 ] || { echo "[EOD] score-insiders FAILED (rc=$INSIDER_RC) — insider scores/alerts did NOT run this cycle; the report above still went out"; exit "$INSIDER_RC"; }
