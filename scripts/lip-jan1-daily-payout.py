#!/usr/bin/env python3
"""lip-jan1-daily-payout.py — does Kalshi's Jan 1 2027 LIP payout restructure move the gate?

Change under test (docs.kalshi.com/changelog.md, read 2026-12-31):
  "A `liquidity` program that starts at or after January 1, 2027, 12:00 AM ET is scored and
   paid for each 24 hours from its `start_date`, not once for the whole period. `period_reward`
   on GET /incentive_programs is still the total pool for the period, split into equal daily
   pools. ... The minimum payment is $0.01 per user for each day."

Two questions, both answered from data/kalshi-lip-programs.jsonl.gz (fetched 2026-12-31T14:25Z):
  1. How many live (active|upcoming) liquidity programs START at/after 2027-01-01T05:00Z, i.e.
     are scored under the daily rule? What is their ceiling distribution?
  2. Does splitting the SAME period_reward into equal daily pools change the per-contract-hour
     ceiling?  (Arithmetic: equal daily pools over N days -> pool_day/(2*t*24) = pool/(2*t*h).
     It does not, so the gate is invariant; what changes is payout TIMING and the $0.01/day
     floor, and "what a day pays out depends on scores and on excluded snapshots" makes a single
     excluded snapshot cost one day, not the whole program.)

Read-only. Prints the table and self-checks. No writes.
"""
from __future__ import annotations

import collections
import datetime as dt
import gzip
import json
import os

ROOT = '/Users/xsnyde2/polymarket-copybot'
PATH = ROOT + '/data/kalshi-lip-programs.jsonl.gz'
GATE = 0.0131
JAN1 = dt.datetime(2027, 1, 1, 5, 0, tzinfo=dt.timezone.utc).timestamp()
UNIT = 10000.0  # centi-cents -> dollars


def p_iso(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()


rows = []
meta = None
with gzip.open(PATH, 'rt') as fh:
    for i, line in enumerate(fh):
        o = json.loads(line)
        if i == 0 and 'stats' in o:
            meta = o
            continue
        rows.append(o)

print('fetched_at=%s  rows=%d' % (meta.get('fetched_at'), len(rows)))

live = [r for r in rows if set(r.get('_statuses') or []) & {'active', 'upcoming'}]
liq = [r for r in live if (r.get('incentive_type') or '') == 'liquidity']
print('live rows=%d  of which liquidity=%d' % (len(live), len(liq)))


def ceil(p):
    try:
        t = float(p.get('target_size_fp') or 0)
        h = (p_iso(p['end_date']) - p_iso(p['start_date'])) / 3600.0
    except Exception:
        return None
    if t <= 0 or h <= 0:
        return None
    return (p['period_reward'] / UNIT) / (2.0 * t * h), h, p['period_reward'] / UNIT


daily = []
old = []
bad = 0
for p in liq:
    c = ceil(p)
    if c is None:
        bad += 1
        continue
    ch, h, pool = c
    rec = {'ticker': p.get('market_ticker'), 'start': p['start_date'], 'hours': h,
           'pool': pool, 'ceiling': ch}
    (daily if p_iso(p['start_date']) >= JAN1 else old).append(rec)

print('usable=%d bad_target_or_window=%d' % (len(daily) + len(old), bad))
for name, s in (('starts >= 2027-01-01T05:00Z (DAILY rule)', daily),
                ('started before Jan 1 (WHOLE-PERIOD rule)', old)):
    if not s:
        print('  %-40s n=0' % name)
        continue
    cs = sorted((x['ceiling'] for x in s), reverse=True)
    above = [x for x in s if x['ceiling'] >= GATE]
    print('  %-40s n=%5d  max=%.6f  p99=%.6f  median=%.6f  above_gate=%d' % (
        name, len(s), cs[0], cs[int(0.01 * len(cs))], cs[len(cs) // 2], len(above)))
    for x in sorted(s, key=lambda y: -y['ceiling'])[:3]:
        print('      top %-30s %5.1fh pool $%7.0f ceiling %.6f (%.1fx below gate)' % (
            x['ticker'][:30], x['hours'], x['pool'], x['ceiling'], GATE / x['ceiling']))

# does the daily split change the ceiling? identity check on the top daily-rule program
print('\nIDENTITY CHECK on the top daily-rule program:')
if daily:
    top = max(daily, key=lambda x: x['ceiling'])
    n_days = max(1.0, top['hours'] / 24.0)
    per_day_pool = top['pool'] / n_days
    per_day_ceiling = per_day_pool / (2.0 * float(next(
        p['target_size_fp'] for p in liq if p.get('market_ticker') == top['ticker'])) * 24.0)
    print('  %s  pool $%.0f over %.1fh = %.2f day-pools of $%.2f' % (
        top['ticker'], top['pool'], top['hours'], n_days, per_day_pool))
    print('  whole-period ceiling   %.8f $/contract-hour' % top['ceiling'])
    print('  per-day ceiling        %.8f $/contract-hour  (identical: same pool, same clock)' % per_day_ceiling)
    print('  ratio %.6f' % (per_day_ceiling / top['ceiling'] if top['ceiling'] else 0))

print('\nSELF-CHECKS')
ok = True


def chk(name, cond):
    global ok
    print('  [%s] %s' % ('PASS' if cond else 'FAIL', name))
    ok = ok and cond


_today_utc = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d')
chk('feed was fetched today (%s)' % _today_utc, str(meta.get('fetched_at', '')).startswith(_today_utc))
chk('live menu is non-empty', len(liq) > 0)
chk('no live liquidity program clears the $0.0131 gate',
    all(x['ceiling'] < GATE for x in daily + old))
chk('daily-rule population is a partition of the live menu',
    len(daily) + len(old) == len(liq) - bad)
if daily:
    chk('daily-rule ceiling equals the whole-period ceiling (pool split is ceiling-neutral)',
        abs(per_day_ceiling - top['ceiling']) / top['ceiling'] < 1e-9)
print('\nRESULT: %s' % ('ALL PASS' if ok else 'FAILURES'))
raise SystemExit(0 if ok else 1)
