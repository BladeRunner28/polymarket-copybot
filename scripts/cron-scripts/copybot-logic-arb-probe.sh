#!/bin/bash
# Daily FORWARD PROBE of the three Polymarket logic-arbitrage inequalities, priced NET of the
# venue's own taker law (rate*p*(1-p); src/lib/fee.ts). Lane R instrument, 2026-12-23.
#   BINARY_COMPLEMENT / NEGRISK_COMPLETE_SET / MONOTONE_LADDER
# PRE-REGISTERED BAR (frozen in scripts/pm-logic-arb-probe.py and in the output JSON):
#   ADOPT  a class only with >= 20 distinct market-instants at >= 2.0% NET edge inside a
#          >= 7-day forward window AND a market-clustered bootstrap 90% CI with low > 0.
#   REFUTE the family (close it, retire the probe) if ZERO instants in all three classes reach
#          >= 1.0% net edge over a >= 7-day window.
# --quiet: print nothing unless a candidate clears 1% (the run is appended to
# data/pm-logic-arb-probe.json every day either way). Never writes a RuleSet.
#
# --verdict (2026-12-26 self-audit): the pre-registered ADOPT/REFUTE bar was frozen in the script
# and the JSON but NOTHING ever evaluated it — the probe could only accumulate forever. The probe
# now evaluates the bar over runs[] and, under --quiet, prints only a DECISION (ADOPT/REFUTE), so
# the day the bar is met lands in this job's origin delivery. An empty window is NOT a REFUTE: a
# run that fetched nothing now exits 2 (VOID) instead of recording a silent "0 instants >= 1%".
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
exec env -u PYTHONPATH python3 scripts/pm-logic-arb-probe.py --quiet --verdict
