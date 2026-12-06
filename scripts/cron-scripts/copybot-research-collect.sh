#!/usr/bin/env bash
# copybot-research-collect.sh — fact sheet for the CopyBot research agent (daily + weekly jobs).
# Wrapper exists for two reasons: the collector needs the repo as cwd (relative sqlite path),
# and the repo's .env is sourced the same way every other copybot wrapper does it.
#
# Exit codes are the collector's own (0 = wrote the fact sheet, 1 = hard failure) so the cron
# wrapper can never mask a dead source behind a keep-previous success.
set -uo pipefail
REPO="/Users/xsnyde2/polymarket-copybot"
cd "$REPO" || exit 1
if [ -f .env ]; then set -a; . ./.env; set +a; fi
unset DATABASE_URL 2>/dev/null || true
python3 scripts/research-collect.py "$@"
rc=$?

# 2026-12-06 self-audit — the source-liveness alarm had no scheduler at all.
# `research:source-liveness` (scripts/research-source-liveness-check.ts) is the ONLY surface that
# says "a sentiment source stopped supplying". Nothing ran it: data/source-liveness-alarm.json was
# armed 2026-11-21 with lastPagedAt=null on three paging sources, data/research-source-liveness.json
# was 15 days stale, and on live data quiver_congress_trade had been silent 90.6d and
# reddit_trumpstrades 48.7d while every daily brief read fine. Measured 2026-12-06: 2/4 SILENT +
# 1 INERT, self-test 11/11. Run it here, daily, so the alarm is paged (24h dedupe in the state file)
# and also lands on stdout for the brief.
# Exit code: the collector's failure always wins; a failed PAGE is the only liveness failure surfaced.
command -v npx >/dev/null 2>&1 || PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
npx tsx scripts/research-source-liveness-check.ts --json --page
lrc=$?
if [ "$lrc" -ne 0 ]; then
  echo "WARNING: research:source-liveness exited $lrc (page undelivered or check failed) — an alarm may be unseen"
  [ "$rc" -eq 0 ] && rc=$lrc
fi
exit "$rc"
