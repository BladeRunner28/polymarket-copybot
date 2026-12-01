#!/bin/bash
# CopyBot: political/regulatory sentiment collector (Quiver + Congress.gov + GovInfo FR).
# Delegates to the research bot runner; full output logs to logs/cron/copybot-research-bot.log
#
# 2026-12-01 self-audit — two defects, both silent:
#
# (1) PYTHONPATH poison. The Hermes host exports PYTHONPATH pointing at its own
#     python3.14 site-packages. The runner's venv is python3.9 and PYTHONPATH lands
#     AHEAD of it on sys.path, so `import requests` resolved to the cp314 urllib3 and
#     died with "TypeError: unsupported operand type(s) for |: 'type' and 'type'".
#     congress_api.py, govinfo_api.py and gdelt_shadow.py each failed at import on
#     2026-11-30T16:57, 22:58 and 2026-12-01T04:59 — three runs with no research
#     signals posted and no A/B sentiment rows (data/sentiment-ab.jsonl stops at
#     2026-11-30T10:56) — while the cron job reported ok every time.
#
# (2) The runner's exit status is its LAST command (gdelt_bulk then rsync), so a source
#     lane that dies at import cannot fail the job. The runner deliberately lets one
#     source outage continue the others, so the fix is here: any NEW traceback in this
#     run's log segment exits 1 and routes to failure_deliver=discord.
set -uo pipefail
LOG=/Users/xsnyde2/polymarket-copybot/logs/cron/copybot-research-bot.log
BEFORE=$(wc -l < "$LOG" 2>/dev/null || echo 0)

env -u PYTHONPATH /Users/xsnyde2/political-research-bot/run_research_bot.sh
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "research bot runner exited $rc"
  exit "$rc"
fi

NEW_TRACE=$(tail -n +"$((BEFORE + 1))" "$LOG" 2>/dev/null | grep -c "Traceback (most recent call last)")
if [ "${NEW_TRACE:-0}" -gt 0 ]; then
  echo "**RESEARCH BOT: $NEW_TRACE source lane(s) raised this run — the runner still exited 0, so signals/A-B rows may be missing. See the traceback(s) above.**"
  exit 1
fi
exit 0
