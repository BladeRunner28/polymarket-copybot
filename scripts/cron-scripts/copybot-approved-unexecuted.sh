#!/bin/bash
# Morning check for approvals that landed but whose change is not recorded as executed.
# Silent unless something approved within 7 days has no entry in data/rec-executed.json.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
exec python3 scripts/approved-unexecuted.py
