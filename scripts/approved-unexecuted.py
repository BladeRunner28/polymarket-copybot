#!/usr/bin/env python3
"""approved-unexecuted — makes the "approved but not executed" gap VISIBLE every morning.

WHY (2026-12-22): four asks were approved at 10:15Z and sat unexecuted for hours while each turn went
to whatever was asked next. An approval store that records "approved" but never checks whether the
change landed cannot hold me to it. So: every approval decided in the last WINDOW_DAYS that is not
listed in data/rec-executed.json (which carries the evidence: RuleSet version, file, commit, cron id)
is printed. Silence means nothing recent is outstanding.

data/rec-executed.json is the ONLY place an execution is recorded — write the evidence there when a
rec is executed (RuleSet version / file / commit / cron id). Read-only otherwise.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPROVALS = ROOT / "data" / "approvals.json"
EXECUTED = ROOT / "data" / "rec-executed.json"
WINDOW_DAYS = 7
# approvals of these shapes are informational, not work items
SKIP_STATUS = {"pending", "declined", "withdrawn"}


def parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None


def main() -> int:
    store = json.loads(APPROVALS.read_text())
    items = store.get("items", store if isinstance(store, list) else [])
    done = json.loads(EXECUTED.read_text()) if EXECUTED.exists() else {}
    cutoff = datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)

    open_items = []
    for it in items:
        iid = it.get("id") or ""
        rec = iid.replace("apr-", "")
        if (it.get("status") or "").lower() in SKIP_STATUS:
            continue
        d = parse(it.get("decidedAt") or it.get("createdAt"))
        if d is not None and d < cutoff:
            continue
        if rec in done or iid in done:
            continue
        open_items.append((rec, it.get("lane") or "?", (it.get("title") or "")[:110]))

    if not open_items:
        return 0
    print(f"APPROVED BUT NOT EXECUTED ({len(open_items)} in the last {WINDOW_DAYS}d, "
          f"not in data/rec-executed.json):")
    for rec, lane, title in sorted(open_items):
        print(f"  [{lane}] {rec}  {title}")
    print("  record the evidence in data/rec-executed.json (RuleSet version / file / commit / cron id) when it lands")
    return 0


if __name__ == "__main__":
    sys.exit(main())
