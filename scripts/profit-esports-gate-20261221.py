#!/usr/bin/env python3
"""profit-esports-gate-20261221.py — price the pre-registered esports INFLOW GATE (Lane A, read-only).

The 2026-12-16 daily research pre-registered the unlock:
  "esports holding >=40% of 7d B200 flow while the filled esports cell stays CI-negative at
   n>=150 with ex-top5 < 0 -> a priced Lane A inflow gate."
Today filled esports n=159 / CI [-61.1,-10.4] / ex-top5 -20.5% and B200 7d esports share 56.5%.

RULE PRICED (rule as written, no tuning): for each UTC day d (entry vintage = openedAt),
  share(d) = esports legs opened in [d-7d, d) / all BANKROLL_200 legs opened in [d-7d, d)
  if share(d) >= T: skip every esports leg opened on day d (all five esports tokens).
Read-only; prisma/dev.db mode=ro. Prints before/after, the delta, and the cost (legs/day lost).

Basis: cost = simulatedPositionSize (dollars at risk); realized PnL on status IN (closed,resolved),
isDemo=0; dedupe first leg per (botId, walletAddress, marketId, outcome) by openedAt;
CI = market-clustered bootstrap (2,000 draws, seed 7).
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import random
import re
import sqlite3
import sys

ROOT = '/Users/xsnyde2/polymarket-copybot'
DB = ROOT + '/prisma/dev.db'
LANE = 'BANKROLL_200'
DAY = 86400.0

QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
          "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
          "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
          "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
          "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
          "bel", "sui", "aut", "pol", "tur", "gre"}


def vert(market_id):
    m = re.match(r"^([a-z0-9]+)", (market_id or '').lower())
    c = m.group(1) if m else '?'
    if c in QUESTION:
        return 'question'
    if c in ESPORTS:
        return 'esports'
    if c in SPORTS:
        return 'sports'
    return 'other'


def ts(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) / 1000.0 if v > 1e11 else float(v)
    try:
        return dt.datetime.fromisoformat(str(v).replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def agg(rs):
    c = sum(r['simulatedPositionSize'] or 0 for r in rs)
    p = sum(r['realizedPnl'] or 0 for r in rs)
    return len(rs), c, p, (100.0 * p / c if c else 0.0)


def mci(rs, iters=2000, seed=7):
    bym = {}
    for r in rs:
        k = r['marketId']
        c, p = bym.get(k, (0.0, 0.0))
        bym[k] = (c + (r['simulatedPositionSize'] or 0), p + (r['realizedPnl'] or 0))
    ks = list(bym)
    if not ks:
        return None
    rnd = random.Random(seed)
    out = []
    for _ in range(iters):
        c = p = 0.0
        for _ in range(len(ks)):
            k = ks[rnd.randrange(len(ks))]
            c += bym[k][0]
            p += bym[k][1]
        out.append(100.0 * p / c if c else 0.0)
    out.sort()
    return out[int(0.025 * iters)], out[int(0.975 * iters)]


con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute("""
    SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
           simulatedPositionSize, fillStatus, fillResolvedAt, openedAt, closedAt, resolvedAt, status
    FROM PaperTrade
    WHERE isDemo=0 AND botId=? AND openedAt IS NOT NULL
""", (LANE,))]
con.close()
for r in rows:
    r['o'] = ts(r['openedAt'])
    r['v'] = vert(r['marketId'])

# deduped settled book (the filled/ROI basis) — same rule as the daily instrument
Q_SETTLED = set()
by_key = {}
for r in sorted(rows, key=lambda x: x['o']):
    k = (r['botId'], r['walletAddress'], r['marketId'], r['outcome'])
    if k not in by_key:
        by_key[k] = r
settled = [r for r in by_key.values()
           if r['status'] in ('closed', 'resolved') and r['realizedPnl'] is not None]
filled = [r for r in settled if (r.get('fillStatus') or '') == 'filled']

t0 = min(r['o'] for r in rows)
day0 = int(t0 // 86400) * 86400
ndays = int((max(r['o'] for r in rows) - day0) // 86400) + 1

# decided-leg flow per day (all statuses, NOT deduped — a decision counter, matching forward_flow)
flow = collections.Counter()
flow_esp = collections.Counter()
for r in rows:
    d = int(r['o'] // 86400) * 86400
    flow[d] += 1
    if r['v'] == 'esports':
        flow_esp[d] += 1

print('=== BASIS ===')
print('  lane=%s legs(all statuses, all time)=%d  window %s -> %s (%d days)' % (
    LANE, len(rows), dt.datetime.utcfromtimestamp(t0).strftime('%Y-%m-%d'),
    dt.datetime.utcfromtimestamp(max(r['o'] for r in rows)).strftime('%Y-%m-%d'), ndays))
print('  settled deduped=%d  filled=%d' % (len(settled), len(filled)))


def run_gate(T, skip_vals=True):
    """Return (blocked_since, blocked_settled, blocked_filled, bound_days, total_eval_days)."""
    blocked = set()
    bound_days = []
    eval_days = 0
    for d in range(day0, day0 + ndays * 86400, 86400):
        if d not in flow:
            continue
        eval_days += 1
        w = range(int(d - 7 * 86400), int(d), 86400)
        n7 = sum(flow[x] for x in w)
        e7 = sum(flow_esp[x] for x in w)
        if n7 == 0:
            continue
        share = e7 / float(n7)
        if share >= T:
            bound_days.append((d, share, n7, e7))
            for r in rows:
                if r['o'] >= d and r['o'] < d + DAY and r['v'] == 'esports':
                    blocked.add(r['id'])
    bs = [r for r in settled if r['id'] in blocked]
    bf = [r for r in filled if r['id'] in blocked]
    return blocked, bs, bf, bound_days, eval_days


print('\n=== SHARE-TRIGGERED GATE: skip esports legs on days when trailing-7d esports share >= T ===')
for T in (0.30, 0.40, 0.50):
    blocked, bs, bf, bound, evald = run_gate(T)
    bn, bc, bp, broi = agg(bs)
    fn, fc, fp, froi = agg(bf)
    an, ac, ap, aroi = agg(filled)
    lo, hi = mci(filled) or (0, 0)
    a_lo, a_hi = mci([r for r in filled if r['id'] not in blocked]) or (0, 0)
    print('\n  T=%.0f%%  bound on %d of %d flow days' % (T * 100, len(bound), evald))
    print('    blocked legs started: %d (settled-deduped %d / $%.2f / pnl $%.2f / %.1f%%)' % (
        len(blocked), bn, bc, bp, broi))
    print('    blocked FILLED legs: %d / $%.2f / pnl $%.2f / %.1f%%' % (fn, fc, fp, froi))
    print('    filled book BEFORE: n=%d $%.2f pnl $%.2f roi %.1f%% CI [%.1f, %.1f]' % (an, ac, ap, aroi, lo, hi))
    aft = [r for r in filled if r['id'] not in blocked]
    an2, ac2, ap2, aroi2 = agg(aft)
    print('    filled book AFTER : n=%d $%.2f pnl $%.2f roi %.1f%% CI [%.1f, %.1f]' % (an2, ac2, ap2, aroi2, a_lo, a_hi))
    print('    delta: n %+d  $%+.2f  pnl $%+.2f  roi %+.1fpp' % (an2 - an, ac2 - ac, ap2 - ap, aroi2 - aroi))

print('\n=== TODAY (as of last flow day) ===')
last = int(max(r['o'] for r in rows) // 86400) * 86400
w = range(int(last - 7 * 86400), int(last), 86400)
n7 = sum(flow[x] for x in w)
e7 = sum(flow_esp[x] for x in w)
print('  last flow day %s: trailing 7d legs=%d esports=%d share=%.1f%%  gate(40%%)=%s' % (
    dt.datetime.utcfromtimestamp(last).strftime('%Y-%m-%d'), n7, e7,
    100.0 * e7 / n7 if n7 else 0.0, 'BINDING' if n7 and e7 / n7 >= 0.40 else 'open'))

print('\n=== B200 FILLED ESPORTS CELL (the cell the gate protects) ===')
esp_f = [r for r in filled if r['v'] == 'esports']
en, ec, ep, eroi = agg(esp_f)
elo, ehi = mci(esp_f)
losses = sorted(esp_f, key=lambda r: r['realizedPnl'] or 0)[:5]
p5 = sum(r['realizedPnl'] or 0 for r in losses)
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.1f%% CI [%.1f, %.1f] ex-top5=%.1f%%' % (
    en, ec, ep, eroi, elo, ehi,
    100.0 * (ep - p5) / (ec - sum(r['simulatedPositionSize'] or 0 for r in losses))))
print('  tokens:', dict(collections.Counter(
    re.match(r"^([a-z0-9]+)", (r['marketId'] or '').lower()).group(1) for r in esp_f)))
print('  distinct markets: %d' % len(set(r['marketId'] for r in esp_f)))

print('\n=== FLOW COST OF THE GATE (legs/day lost) ===')
blocked40, bs40, bf40, bound40, evald40 = run_gate(0.40)
print('  bound days (T=40%%): %d' % len(bound40))
for d, s, n7, e7 in bound40:
    print('    %s share=%.1f%% (esports %d of %d)' % (
        dt.datetime.utcfromtimestamp(d).strftime('%Y-%m-%d'), 100 * s, e7, n7))
print('  esports legs opened in last 7d: %d of %d (%.1f%%) = %.1f/day' % (
    e7, n7, 100.0 * e7 / n7 if n7 else 0, e7 / 7.0))

print('\n=== WHERE THE BLOCKED DOLLARS SIT (blocked filled legs, T=40%) ===')
_bym = collections.defaultdict(list)
for r in bf40:
    _bym[dt.datetime.utcfromtimestamp(r['o']).strftime('%Y-%m')].append(r)
for m in sorted(_bym):
    n, c, p, roi = agg(_bym[m])
    print('  %s n=%3d cost=$%8.2f pnl=$%8.2f roi=%6.1f%%' % (m, n, c, p, roi))

print('\n=== THE ESPORTS FILLED CELL BY ENTRY MONTH (all 159 legs) ===')
_bym2 = collections.defaultdict(list)
for r in esp_f:
    _bym2[dt.datetime.utcfromtimestamp(r['o']).strftime('%Y-%m')].append(r)
for m in sorted(_bym2):
    n, c, p, roi = agg(_bym2[m])
    _lo, _hi = mci(_bym2[m]) or (0, 0)
    print('  %s n=%3d cost=$%8.2f pnl=$%8.2f roi=%6.1f%% CI [%.1f, %.1f]' % (m, n, c, p, roi, _lo, _hi))
_octnov = [r for r in esp_f if dt.datetime.utcfromtimestamp(r['o']).strftime('%Y-%m') in ('2026-10', '2026-11')]
_n, _c, _p, _r = agg(_octnov)
_lo, _hi = mci(_octnov) or (0, 0)
print('  Oct+Nov pooled n=%d cost=$%.2f pnl=$%.2f roi=%.1f%% CI [%.1f, %.1f]' % (_n, _c, _p, _r, _lo, _hi))

print('\n=== SEED ROBUSTNESS OF THE T=40% AFTER-BOOK ===')
after = [r for r in filled if r['id'] not in blocked40]
his = [mci(after, seed=sd)[1] for sd in range(1, 21)]
print('  after-book CI high (20 seeds):', ' '.join('%.1f' % h for h in his))
print('  after CI low > before CI low on %d/20 seeds' % sum(
    1 for sd in range(1, 21) if mci(after, seed=sd)[0] > mci(filled, seed=sd)[0]))

print('\n=== SELF-CHECKS ===')
ok = True


def chk(name, cond):
    global ok
    print('  [%s] %s' % ('PASS' if cond else 'FAIL', name))
    ok = ok and cond


# recompute one bound day's share by hand
if bound40:
    d, s, n7c, e7c = bound40[0]
    w = range(int(d - 7 * DAY), int(d), int(DAY))
    chk('first bound-day share recomputes', abs(sum(flow_esp[x] for x in w) / float(sum(flow[x] for x in w)) - s) < 1e-9)
chk('blocked legs are all esports', all(r['v'] == 'esports' for r in rows if r['id'] in blocked40))
chk('blocked+after = filled', len(blocked40 & set(r['id'] for r in filled)) + len([r for r in filled if r['id'] not in blocked40]) == len(filled))
chk('blocked filled legs are all in settled', all(r['id'] in set(x['id'] for x in settled) for r in bf40))
chk('gate is closed on quiet flow (T=0.99 blocks nothing)', len(run_gate(0.99)[0]) == 0)
chk('T ascending => blocked legs non-increasing', len(run_gate(0.30)[0]) >= len(run_gate(0.40)[0]) >= len(run_gate(0.50)[0]))
print('\nRESULT: %s' % ('ALL PASS' if ok else 'FAILURES'))
raise SystemExit(0 if ok else 1)
