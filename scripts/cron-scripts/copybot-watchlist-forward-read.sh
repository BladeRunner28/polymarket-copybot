#!/bin/bash
# Daily WATCHLIST / refusal-class FORWARD READ (Lane R ask rec-5e149d6abed2, approved 2026-12-22).
# Two pre-registered arms over distinct candidate cohorts decided from 2026-12-22:
#   watchlist-35plus  n>=40  by 2027-02-28 (restated from 300: 4.7/wk arrival makes 300 a 1.2-year wait)
#   skip-70-80        n>=300 by 2027-02-28 (~93/wk; baseline 30d excess +3.35pp CI90 [-0.09,+7.18])
# A bar needs n>=min_n, excess CI90 excluding zero, excess >= +3pp, ROI >= +3% ON THE FORWARD COHORT.
# Clearing raises a Lane A ask on the approvals page; the script never writes a RuleSet.
# --quiet: print nothing unless an arm clears (the ledger + data/watchlist-forward-read.json are
# written every day either way).
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
exec python3 scripts/watchlist-forward-read.py --quiet
