#!/bin/bash
# Daily astro shadow logger (Phase Astro-1). Appends today's D-tier astro row to
# data/astro-shadow.jsonl (idempotent per day). Silent when nothing new.
#
# 2026-12-01 self-audit: same PYTHONPATH poison as copybot-research-bot.sh — the host
# exports PYTHONPATH at its python3.14 site-packages, so `venv/bin/python` (python3.9)
# imported skyfield's cp314 build, the try/except in astro_shadow.py set SKYFIELD=False,
# and the module then died at `Loader(...)` with "NameError: name 'Loader' is not
# defined". Measured with the inherited PYTHONPATH: exit 0, traceback on stdout, no row.
# With PYTHONPATH cleared: exit 0, one row appended. The wrapper swallowed it because it
# only echoed the captured output, so a dead daily feed looked like a green job.
set -uo pipefail
cd /Users/xsnyde2/political-research-bot || exit 1
OUT=$(env -u PYTHONPATH venv/bin/python src/astro_shadow.py 2>&1)
rc=$?
if echo "$OUT" | grep -q "already exists"; then
  exit 0
fi
echo "$OUT" | grep -vE "\.bsp"
if [ "$rc" -ne 0 ] || echo "$OUT" | grep -q "Traceback (most recent call last)"; then
  echo "**ASTRO SHADOW FAILED (exit $rc) — no row written for today; the feed is dark, not quiet.**"
  exit 1
fi
exit 0
