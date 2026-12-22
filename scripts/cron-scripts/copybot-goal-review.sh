#!/bin/bash
# Daily GOAL REVIEW — the 31-March and 30-June goals, run under the research mandate.
#
# WHY IT EXISTS (2026-12-22, operator: "review and revise the 31 March and 30 June goals on a daily
# basis, apply the mandate to the daily reviews, inform me of the outcomes and any rule change that
# will need my approval; your goal is to use these daily reviews to improve the certainty of
# achieving these goal dates"):
#   - measures both lanes' run-rate against data/goal-targets.json
#   - estimates CERTAINTY by block bootstrap and REVISES the goal dates (earliest date the 5% bar clears)
#   - applies the mandate: a filled-book lever cell that clears its own pre-registered bar is RAISED on
#     the approvals page (scripts/recommend.py -> approvals-intake.py); refusal-side cells are watched,
#     not raised (the counterfactual cannot see fillability)
#   - writes drafts/goal-review-<YYYYMMDD>.md so the day's review has a link
# READ-ONLY on prisma/dev.db; it never writes a RuleSet and never trades.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
exec python3 scripts/goal-review.py
