#!/bin/bash
# C-200 lever scan — every filled cell the DB can measure, ranked by outcome excess with a
# market-clustered bootstrap CI (90%, 400 draws over marketId). READ-ONLY.
#
# WHY IT EXISTS (2026-12-22): the operator asked why the win rate was falling and why research
# only ever answered the question already on the agenda. Until this job the only cells tested
# were the ones a review had chosen to look at, so "no lever on any axis" described the agenda,
# not the book. This runs daily and writes data/c200-lever-scan.json + data/c200-lever-ledger.jsonl.
#
# It raises nothing: a candidate cell is a hypothesis (n>=30, |excess|>=5pp, CI90 excluding 0).
# Turning one into a lever needs a pre-registered forward read, which is a separate decision.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
exec python3 scripts/c200-lever-scan.py
