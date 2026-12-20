#!/usr/bin/env python3
"""profit-research-20261220.py — the day's read-only derivations, re-runnable from committed artifacts.

Inputs:
  data/profit-path.json             <- scripts/profit-path-research.py   (ran 2026-12-20 08:11 CST)
  data/profit-research-ledger.jsonl <- prior day's entry (2026-12-19)
  prisma/dev.db (mode=ro)  for the two per-leg reads the artifact does not carry:
      (a) legs whose fill verdict arrived since yesterday's run cutoff (the day-over-day delta identity)
      (b) fill-confirmed legs with entry vintage at/after the v78 ruleset stamp (13:05 UTC 2026-12-17)
  data/c200-printthrough.jsonl  (optional --maker) for the item-1 pre/post 12-11 cutover split

Every figure quoted in drafts/profit-research-20261219.md is printed here, or by
scripts/profit-path-research.py. No writes. Self-checks at the bottom must all PASS.

NOTE: mode=ro, NOT immutable=1. An immutable connection ignores the -wal and reads the last
checkpoint: measured 2026-12-19 it missed 3 settlements. This read does not.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import sys

ROOT = '/Users/xsnyde2/polymarket-copybot'
DB = ROOT + '/prisma/dev.db'
pp = json.load(open(ROOT + '/data/profit-path.json'))
ledger = [json.loads(l) for l in open(ROOT + '/data/profit-research-ledger.jsonl') if l.strip()]
TODAY = '2026-12-20'
prev = [e for e in ledger if e['date'] < TODAY][-1]
pn = prev['numbers']

Q = """
WITH legs AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, fillResolvedAt, openedAt, closedAt, resolvedAt, status
  FROM PaperTrade
  WHERE isDemo=0 AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1
"""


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


con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(Q)]
con.close()
filled = [r for r in rows if (r.get('fillStatus') or '') == 'filled']

f = pp['filled_ci'][0]
ex100 = pp['filled_ci'][1]
by_clip = {r['cell']: r for r in pp['filled_by_clip']}
clip100 = by_clip['$100']
vert = {r['cell']: r for r in pp['filled_by_vertical']}
cov = {r['botId']: r for r in pp['coverage_by_lane']}
book = pp['suppressed_cells'][0]['population']

print('=== FILLED BOOK (all lanes, settled, deduped, cost=dollars at risk) ===')
print('  today : n=%d cost=$%.2f pnl=$%.2f roi=%.2f%% CI [%.1f, %.1f]' % (
    f['n'], book['cost'], book['pnl'], f['roi_pct'], f['ci95'][0], f['ci95'][1]))
print('  prev  : n=%d roi=%.2f%% pnl=$%.2f' % (pn['filled_all']['n'], pn['filled_all']['roi_pct'], pn['filled_all']['pnl']))
d_legs = f['n'] - pn['filled_all']['n']
d_pnl = book['pnl'] - pn['filled_all']['pnl']
print('  DELTA : legs %+d  pnl $%+.2f  roi %.2f%% -> %.2f%%' % (
    d_legs, d_pnl, pn['filled_all']['roi_pct'], f['roi_pct']))
print('  len(filled rows) in DB = %d  (must equal n above)' % len(filled))

# (a) delta identity: verdicts arrived since yesterday's run cutoff 2026-12-19T14:11:17Z
CUT = ts('2026-12-19T14:11:17+00:00')
new = [r for r in filled if (ts(r.get('fillResolvedAt')) or 0) >= CUT]
nn, nc, npnl, nroi = agg(new)
print('\n=== DELTA IDENTITY: fill verdicts arriving since 2026-12-19T14:11Z ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (nn, nc, npnl, nroi))
for r in sorted(new, key=lambda r: ts(r['fillResolvedAt']) or 0.0):
    print('    %s clip=$%6.2f px=%.4f pnl=$%+7.2f %-28s %s' % (
        dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:28], r['outcome'][:14]))
print('  all dota2/esports? dota2=%d other=%d' % (
    sum(1 for r in new if r['marketId'].startswith('dota2')),
    sum(1 for r in new if not r['marketId'].startswith('dota2'))))
print('  $100-clip inside delta: %d' % sum(1 for r in new if abs((r['simulatedPositionSize'] or 0) - 100.0) < 0.005))

# (a2) legs whose fill verdict predates the cut but which only SETTLED after it
late = [r for r in filled
        if (ts(r.get('fillResolvedAt')) or 0) < CUT
        and max(ts(r.get('closedAt')) or 0, ts(r.get('resolvedAt')) or 0) >= CUT]
ln, lc, lp, lroi = agg(late)
print('\n=== SETTLED SINCE CUT, VERDICT STAMPED EARLIER ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (ln, lc, lp, lroi))
for r in sorted(late, key=lambda r: ts(r['resolvedAt']) or ts(r['closedAt']) or 0.0):
    print('    settled=%s clip=$%6.2f px=%.4f pnl=$%+7.2f %-40s %s (verdict %s)' % (
        dt.datetime.fromtimestamp(max(ts(r['closedAt']) or 0, ts(r['resolvedAt']) or 0.0), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:40], r['outcome'][:12],
        dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d %H:%M')))

# (b) v78 era: entry vintage at/after the ruleset stamp 2026-12-17 13:05:28Z
V78 = ts('2026-12-17T13:05:28+00:00')
v78 = [r for r in filled if (ts(r.get('openedAt')) or 0) >= V78]
vn, vc, vp, vroi = agg(v78)
print('\n=== v78 ERA (entry vintage >= 2026-12-17T13:05:28Z): fill-confirmed legs only ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%  (prev %s)' % (
    vn, vc, vp, vroi, json.dumps(pn.get('v78_era'))[:220]))
for r in sorted(v78, key=lambda r: ts(r['openedAt']) or 0.0):
    print('    opened=%s clip=$%6.2f px=%.4f pnl=$%+7.2f %s' % (
        dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:46]))

print('  v78 split: clip>=10 n=%d pnl=$%.2f | clip<10 n=%d pnl=$%.2f' % (
    len([r for r in v78 if (r['simulatedPositionSize'] or 0) >= 10]),
    sum(r['realizedPnl'] or 0 for r in v78 if (r['simulatedPositionSize'] or 0) >= 10),
    len([r for r in v78 if (r['simulatedPositionSize'] or 0) < 10]),
    sum(r['realizedPnl'] or 0 for r in v78 if (r['simulatedPositionSize'] or 0) < 10)))

print('\n=== $100 CLIP ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%% share_of_filled_loss=%.1f%%' % (
    clip100['n'], clip100['cost'], clip100['pnl'], clip100['roi_pct'], 100.0 * clip100['pnl'] / book['pnl']))
print('  ex-$100 : n=%d cost=$%.2f pnl=$%.2f roi=%.2f%% CI [%.1f, %.1f]' % (
    ex100['n'], pp['filled_ex100_tail']['ex_top0']['cost'], pp['filled_ex100_tail']['ex_top0']['pnl'],
    ex100['roi_pct'], ex100['ci95'][0], ex100['ci95'][1]))
t = pp['filled_ex100_tail']
print('  ex-$100 tail: ex-top1 %.1f%%  ex-top3 %.1f%%  ex-top5 %.1f%%  ex-top10 %.1f%%' % (
    t['ex_top1']['roi_pct'], t['ex_top3']['roi_pct'], t['ex_top5']['roi_pct'], t['ex_top10']['roi_pct']))
print('  forward clock: filled_settled=%d of 40, open=$100 legs=%s' % (
    pp['clip_100_forward_clock']['filled_settled'], pp['clip_100_forward_clock']['open']))

print('\n=== FILLED BY BAND (with market-clustered CI) ===')
for r in pp['filled_by_band_ci']:
    print('  %-9s n=%3d cost=$%8.2f roi=%6.1f%% CI [%6.1f, %6.1f] ex_top3=%.1f%%' % (
        r['band'], r['n'], r['cost'], r['roi_pct'], r['ci95'][0], r['ci95'][1], r['ex_top3_roi_pct']))

print('\n=== VERTICAL SPLIT, FILL-CONFIRMED ===')
print('  [basis EXIT: win = realizedPnl > 0; be = abs(mean loss)/(mean win+abs(mean loss)); '
      'population = fill-confirmed filled deduped isDemo=0 closed+resolved; clock = openedAt]')
for k in ('question', 'sports', 'esports', 'other'):
    r = vert[k]
    print('  %-8s n=%3d cost=$%8.2f pnl=$%8.2f roi=%6.1f%% win=%4.1f%% be=%4.1f%% ex_top3=%s' % (
        k, r['n'], r['cost'], r['pnl'], r['roi_pct'], r['win_pct'], r['breakeven_win_pct'],
        ('%.1f%%' % r['ex_top3_roi_pct']) if r.get('ex_top3_roi_pct') is not None else 'n/a'))
print('  prev : question n=%d pnl=$%.2f | sports n=%d pnl=$%.2f | esports n=%d pnl=$%.2f | other n=%d pnl=$%.2f' % (
    pn['verticals_filled']['question']['n'], pn['verticals_filled']['question']['pnl'],
    pn['verticals_filled']['sports']['n'], pn['verticals_filled']['sports']['pnl'],
    pn['verticals_filled']['esports']['n'], pn['verticals_filled']['esports']['pnl'],
    pn['verticals_filled'].get('other', {}).get('n', 0), pn['verticals_filled'].get('other', {}).get('pnl', 0)))

print('\n=== MARKET-CLUSTERED CI BY VERTICAL (filled, deduped; 2,000 draws, seed 7) ===')


def _mci(rs, iters=2000, seed=7):
    import random as _r
    bym = {}
    for r in rs:
        k = r['marketId']
        c, p = bym.get(k, (0.0, 0.0))
        bym[k] = (c + (r['simulatedPositionSize'] or 0), p + (r['realizedPnl'] or 0))
    ks = list(bym)
    if not ks:
        return None
    rnd = _r.Random(seed)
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


VERT = lambda r: ('question' if r['marketId'].startswith(('will-', 'will ', 'highest', 'lowest', 'elon')) else None)

import re as _re
_QUESTION = {"will", "highest", "lowest", "elon"}
_ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
_SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
           "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
           "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
           "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
           "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
           "bel", "sui", "aut", "pol", "tur", "gre"}


def _vert(r):
    """Same token sets as scripts/profit-path-research.py (canonical)."""
    m = _re.match(r"^([a-z0-9]+)", (r['marketId'] or '').lower())
    c = m.group(1) if m else '?'
    if c in _QUESTION:
        return 'question'
    if c in _ESPORTS:
        return 'esports'
    if c in _SPORTS:
        return 'sports'
    return 'other'


import collections as _c
_grp = _c.defaultdict(list)
for r in filled:
    _grp[_vert(r)].append(r)
for k in ('question', 'sports', 'esports', 'other'):
    rs = _grp[k]
    nn2, cc2, pp2, rr2 = agg(rs)
    lo, hi = _mci(rs)
    print('  %-8s n=%3d cost=$%8.2f pnl=$%8.2f roi=%6.1f%% CI [%6.1f, %6.1f]' % (k, nn2, cc2, pp2, rr2, lo, hi))

print('\n=== 0.00-0.10 FILLED BAND COMPOSITION (the only band whose CI excludes zero) ===')
band = [r for r in filled if (r['entryPrice'] or 0) < 0.10]
b100 = [r for r in band if abs((r['simulatedPositionSize'] or 0) - 100.0) < 0.005]
brest = [r for r in band if abs((r['simulatedPositionSize'] or 0) - 100.0) >= 0.005]
for nm, rs in (('all', band), ('$100-clip', b100), ('ex-$100', brest)):
    nn2, cc2, pp2, rr2 = agg(rs)
    lo, hi = _mci(rs)
    print('  %-10s n=%2d cost=$%8.2f pnl=$%8.2f roi=%7.1f%% CI [%7.1f, %7.1f]' % (nm, nn2, cc2, pp2, rr2, lo, hi))
lo_seeds = []
for sd in range(1, 21):
    lo_seeds.append(_mci(band, seed=sd)[1])
print('  seeds 1-20: CI high < 0 on %d/20' % sum(1 for h in lo_seeds if h < 0))
print('  CI highs:', ' '.join('%.1f' % h for h in lo_seeds))

print('\n=== FILL-ADJUDICATION COVERAGE BY LANE (settled legs) ===')
for b in ('BANKROLL_200', 'STANDARD'):
    c = cov[b]
    print('  %-13s settled=%d adj=%d filled=%s pct=%.1f%%' % (
        b, c['n'], c['adj'], c['filled'], c['coverage_pct']))
print('  prev STANDARD pct=%.1f%% day=%d -> today day=%d' % (
    pn['coverage_by_lane']['STANDARD']['pct'], pn['coverage_by_lane']['STANDARD']['day'],
    pn['coverage_by_lane']['STANDARD']['day'] + 1))
print('  prev B200 settled=%d adj=%d pct=%.1f%%' % (
    pn['coverage_by_lane']['BANKROLL_200']['settled'], pn['coverage_by_lane']['BANKROLL_200']['adjudicated'],
    pn['coverage_by_lane']['BANKROLL_200']['pct']))
q = pp['item2_question_gate']
print('  item2 attainable ceiling: B200 %.1f%% / STANDARD %.1f%% (gate 60%%)' % (
    q['BANKROLL_200']['attainable_coverage_pct'], q['STANDARD']['attainable_coverage_pct']))
print('  question forward flow 7d: B200=%s STANDARD=%s' % (
    pp['forward_flow']['BANKROLL_200:7d']['by_vertical'].get('question', 0),
    pp['forward_flow']['STANDARD:7d']['by_vertical'].get('question', 0)))

print('\n=== FORWARD FLOW (7d / 30d, entry vintage) ===')
for k in ('BANKROLL_200:7d', 'BANKROLL_200:30d', 'STANDARD:7d'):
    r = pp['forward_flow'][k]
    byv = r['by_vertical']
    share = 100.0 * byv.get('esports', 0) / r['legs'] if r['legs'] else 0.0
    print('  %-18s legs=%3d $%.0f esports=%d (%.1f%%) by_vertical=%s' % (
        k, r['legs'], r.get('cost', 0), byv.get('esports', 0), share, byv))

# (c) optional: item-1 maker arm pre/post 12-11 cutover split
if '--maker' in sys.argv:
    CUTOVER = ts('2026-12-11T00:00:00+00:00')
    since = ts('2026-11-15T00:00:00+00:00')
    best = {}
    with open(ROOT + '/data/c200-printthrough.jsonl') as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            for leg in rec.get('legs', []):
                iid = leg.get('intentId')
                d = ts(leg.get('dispatchedAt'))
                if not iid or d is None or d < since:
                    continue
                score = (2 if leg.get('reached60') is not None else 0) + \
                        (1 if (leg.get('book') or {}).get('minAsk') is not None else 0)
                cur = best.get(iid)
                if cur is None or score > cur[0]:
                    best[iid] = (score, leg)
    legs = [v[1] for v in best.values()]
    ann = [l for l in legs if l.get('tapeSilent') is not True and l.get('reached60') is not None]
    print('\n=== ITEM 1 MAKER ARM, split at the 2026-12-11 Data API v1->v2 cutover ===')
    for name, lo, hi in (('pre-cutover', 0, CUTOVER), ('post-cutover', CUTOVER, 9e12)):
        s = [l for l in ann if lo <= ts(l['dispatchedAt']) < hi]
        hit = [l for l in s if l.get('sellSideReached60')]
        end = min(hi, ts('2026-12-19T14:00:00+00:00'))
        days = max(1.0, (end - (lo if lo else since)) / 86400.0)
        rate = len(hit) / days
        print('  %-12s analysable=%3d sell-side=%2d (%.1f%%)  %.2f fills/day -> 200 legs in %s days (%.0f d window)' % (
            name, len(s), len(hit), 100.0 * len(hit) / max(1, len(s)), rate,
            ('%d' % round(200 / rate)) if rate else 'inf', days))
    print('  dispatches=%d tape-silent=%d analysable=%d sell-side=%d' % (
        len(legs), sum(1 for l in legs if l.get('tapeSilent') is True), len(ann),
        sum(1 for l in ann if l.get('sellSideReached60'))))

print('\n=== SELF-CHECKS ===')
ok = True


def chk(name, cond):
    global ok
    print('  [%s] %s' % ('PASS' if cond else 'FAIL', name))
    ok = ok and cond


chk('filled partitions by vertical sum to n', sum(vert[k]['n'] for k in vert) == f['n'])
chk('ex100 + $100 cost = book cost',
    abs(pp['filled_ex100_tail']['ex_top0']['cost'] + clip100['cost'] - book['cost']) < 0.02)
chk('vertical pnl sums to book pnl', abs(sum(vert[k]['pnl'] for k in vert) - book['pnl']) < 0.02)
chk('STANDARD adjudication is zero', cov['STANDARD']['adj'] == 0)
chk('delta legs equal new verdicts + late-settled', d_legs == nn + ln)
chk('delta pnl equals new verdicts + late-settled pnl', abs(d_pnl - (npnl + lp)) < 0.02)
chk('DB filled row count equals artifact n', len(filled) == f['n'])
chk('no filled band cell has CI low > 0', all(r['ci95'][0] <= 0 for r in pp['filled_by_band_ci']))
chk('ledger prev entry is 2026-12-19', prev['date'] == '2026-12-19')
print('\nRESULT: %s' % ('ALL PASS' if ok else 'FAILURES'))
raise SystemExit(0 if ok else 1)
