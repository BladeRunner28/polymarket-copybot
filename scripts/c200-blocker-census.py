#!/usr/bin/env python3
"""C-200 sole-blocker census over the last N days of DecisionJournal rows (read-only).

Usage: python3 scripts/c200-blocker-census.py [days]

2026-12-02 self-audit (Lane B) — the table below did not count what it said it counted.
The key was `item.split(":")[0]`, documented as "strip the free-text tail after a colon", but
most risk strings carry NO colon: the variable part sits mid-sentence ("resolves in 0.0h < min
2h", "price drifted 0.005 against us...", "confidence 0.51 < min 0.7"). So every distinct value
became its own blocker name and the SOLE table fragmented. Measured on live data (last 7d,
isDemo=0, ruleSetVersion>=49): the top printed row read 260 for "resolves in 0.0h < min 2h"
while the min-TTR class totalled 602 across ~30 rows — the dominant gate was understated 2.3x
and its siblings crowded out the real runner-up. ANY-presence understated worse: 1,225 printed
vs 2,751 aggregated for the TTR class, 1,423 vs 2,617 for the drift class. Keys now collapse
numeric literals (`\\d+\\.\\d+` -> <n>, `$\\d+` -> $<n>), which keeps gate IDENTIFIERS like
BANKROLL_200 intact. The denominator is printed too: rows fetched / with risksJson / DROPPED
because unparseable — the old output printed `rows with risksJson` first, so a parse failure
could only ever shrink a number, never show as a loss.
"""
import json
import re
import sqlite3
import sys
from collections import Counter

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 7
db = sqlite3.connect("file:prisma/dev.db?mode=ro", uri=True)
db.row_factory = sqlite3.Row

SQL = (
    "SELECT id, createdAt, risksJson, decision, ruleSetVersion FROM DecisionJournal "
    "WHERE isDemo = 0 AND ruleSetVersion >= 49 "
    "AND createdAt > (strftime('%%s','now','-%d days') * 1000)" % DAYS
)
rows = db.execute(SQL).fetchall()
n_fetched = len(rows)

DECIMAL = re.compile(r"\d+\.\d+")
MONEY = re.compile(r"\$\d+")
PERCENT = re.compile(r"\d+(?:\.\d+)?%")


def blocker_key(item):
    """Gate NAME with the measured value collapsed: 'confidence 0.51 < min 0.7' -> 'confidence <n> < min <n>'.

    Numeric literals ARE the free-text tail here; the colon split alone only caught the minority
    of risk strings that happened to use one (measured 2026-12-02, see module docstring).
    Integer identifiers such as BANKROLL_200 carry no decimal and are left alone. Signs are kept
    ('confidence -<n>' stays distinct from 'confidence <n>') so an anomalous negative is visible.
    """
    head = item.split(":")[0].strip()
    if not head:
        return None
    return DECIMAL.sub("<n>", MONEY.sub("$<n>", PERCENT.sub("<n>%", head)))


sole = Counter()
anyb = Counter()
n_rows = 0
n_blocked = 0
n_dropped = 0

for r in rows:
    raw = r["risksJson"]
    if not raw:
        continue
    n_rows += 1
    try:
        arr = json.loads(raw)
    except Exception:
        n_dropped += 1
        continue
    if not isinstance(arr, list):
        n_dropped += 1
        continue
    keys = [k for k in (blocker_key(i) for i in arr if isinstance(i, str)) if k]
    if not keys:
        continue
    n_blocked += 1
    uniq = sorted(set(keys))
    for k in uniq:
        anyb[k] += 1
    if len(uniq) == 1:
        sole[uniq[0]] += 1

print("rows fetched=%d | with risksJson=%d | DROPPED unparseable/not-list=%d | with >=1 blocker=%d  (last %dd)"
      % (n_fetched, n_rows, n_dropped, n_blocked, DAYS))
print("\nSOLE blockers (only gate that fired):")
for k, v in sole.most_common(20):
    print("  %5d  %s" % (v, k))
print("\nANY blocker (presence):")
for k, v in anyb.most_common(20):
    print("  %5d  %s" % (v, k))
