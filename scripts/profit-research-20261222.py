#!/usr/bin/env python3
"""profit-research-20261222.py — the day's read-only derivations, re-runnable from committed artifacts.

Inputs:
  data/profit-path.json            <- scripts/profit-path-research.py   (ran 2026-12-22 08:14 CST)
  data/lip-ledger.json             <- scripts/lip-ledger.py --fetch    (ran 2026-12-22)
  data/ml/observe-report.json      <- scripts/ml-observe-read.py       (ran 2026-12-22)
  data/profit-research-ledger.jsonl <- prior day's entry (2026-12-21)
  prisma/dev.db (mode=ro)  for the per-leg reads the artifact does not carry:
      (a) legs whose fill verdict arrived since yesterday's run cutoff
      (b) legs that settled after a verdict stamped before the cutoff
      (c) RuleSet eras in force since v78 (v79 / v80 / v81) and the legs opened under them
      (d) the esports December-vintage cell (the closed watch item's re-open condition)
      (e) v81 c200BandClipCaps enforcement on legs opened after its stamp

Every figure in drafts/profit-research-20261222.md comes from here or
scripts/profit-path-research.py / scripts/profit-maker-arm-read.py. No writes.

NOTE: mode=ro, NOT immutable=1. An immutable connection ignores the -wal and reads the last
checkpoint; measured it misses recent settlements.
"""
from __future__ import annotations

import collections as _c
import datetime as dt
import json
import os
import re as _re
import sqlite3

ROOT = '/Users/xsnyde2/polymarket-copybot'
DB = ROOT + '/prisma/dev.db'
pp = json.load(open(ROOT + '/data/profit-path.json'))
lip = json.load(open(ROOT + '/data/lip-ledger.json'))
obs = json.load(open(ROOT + '/data/ml/observe-report.json'))
ledger = [json.loads(l) for l in open(ROOT + '/data/profit-research-ledger.jsonl') if l.strip()]
TODAY = '2026-12-22'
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


QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
          "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
          "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
          "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
          "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
          "bel", "sui", "aut", "pol", "tur", "gre"}


def token(r):
    m = _re.match(r"^([a-z0-9]+)", (r['marketId'] or '').lower())
    return m.group(1) if m else '?'


def vert(r):
    c = token(r)
    if c in QUESTION:
        return 'question'
    if c in ESPORTS:
        return 'esports'
    if c in SPORTS:
        return 'sports'
    return 'other'


def mci(rs, iters=2000, seed=7):
    import random as _r
    bym = {}
    for r in rs:
        k = r['marketId']
        c, p = bym.get(k, (0.0, 0.0))
        bym[k] = (c + (r['simulatedPositionSize'] or 0), p + (r['realizedPnl'] or 0))
    ks = list(bym)
    if not ks:
        return (None, None)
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


def u(ms):
    return dt.datetime.fromtimestamp(ms / 1000.0, dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')


con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(Q)]
rs_meta = {r['version']: r['createdAt'] for r in con.execute(
    "SELECT version, createdAt FROM RuleSet WHERE version IN (78,79,80,81)")}
v81_rules = json.loads(con.execute("SELECT rulesJson FROM RuleSet WHERE version=81").fetchone()[0])
con.close()
filled = [r for r in rows if (r.get('fillStatus') or '') == 'filled']

f = pp['filled_ci'][0]
ex100 = pp['filled_ci'][1]
by_clip = {r['cell']: r for r in pp['filled_by_clip']}
clip100 = by_clip['$100']
vert_a = {r['cell']: r for r in pp['filled_by_vertical']}
cov = {r['botId']: r for r in pp['coverage_by_lane']}
book = pp['suppressed_cells'][0]['population']

print('=== FILLED BOOK (all lanes, settled, deduped, cost=dollars at risk) ===')
print('  today : n=%d cost=$%.2f pnl=$%.2f roi=%.2f%% CI [%.1f, %.1f]' % (
    f['n'], book['cost'], book['pnl'], f['roi_pct'], f['ci95'][0], f['ci95'][1]))
print('  prev  : n=%d roi=%.2f%% pnl=$%.2f' % (pn['filled_all']['n'], pn['filled_all']['roi_pct'], pn['filled_all']['pnl']))
d_legs = f['n'] - pn['filled_all']['n']
d_pnl = book['pnl'] - pn['filled_all']['pnl']
print('  DELTA : legs %+d  cost $%+.2f  pnl $%+.2f  roi %.2f%% -> %.2f%%' % (
    d_legs, book['cost'] - pn['filled_all']['cost'], d_pnl, pn['filled_all']['roi_pct'], f['roi_pct']))
print('  len(filled rows) in DB = %d  (must equal n above)' % len(filled))

# (a) delta identity: verdicts arrived since yesterday's run cutoff
CUT = ts('2026-12-21T14:11:17+00:00')
new = [r for r in filled if (ts(r.get('fillResolvedAt')) or 0) >= CUT]
nn, nc, npnl, nroi = agg(new)
print('\n=== DELTA IDENTITY: fill verdicts arriving since 2026-12-21T14:11Z ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (nn, nc, npnl, nroi))
for r in sorted(new, key=lambda r: ts(r['fillResolvedAt']) or 0.0):
    print('    %s clip=$%6.2f px=%.4f pnl=$%+7.2f %-30s %s' % (
        dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:30], r['outcome'][:14]))
print('  by vertical: %s' % {k: sum(1 for r in new if vert(r) == k) for k in ('esports', 'sports', 'question', 'other')})
print('  $100-clip inside delta: %d' % sum(1 for r in new if abs((r['simulatedPositionSize'] or 0) - 100.0) < 0.005))
print('  by bot: %s' % dict(_c.Counter(r['botId'] for r in new)))

# (a2) legs whose verdict predates the cut but which only SETTLED after it
late = [r for r in filled
        if (ts(r.get('fillResolvedAt')) or 0) < CUT
        and max(ts(r.get('closedAt')) or 0, ts(r.get('resolvedAt')) or 0) >= CUT]
ln, lc, lp, lroi = agg(late)
print('\n=== SETTLED SINCE CUT, VERDICT STAMPED EARLIER ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (ln, lc, lp, lroi))
for r in sorted(late, key=lambda r: max(ts(r['closedAt']) or 0, ts(r['resolvedAt']) or 0.0)):
    print('    settled=%s clip=$%6.2f px=%.4f pnl=$%+7.2f %-40s %s (verdict %s)' % (
        dt.datetime.fromtimestamp(max(ts(r['closedAt']) or 0, ts(r['resolvedAt']) or 0.0), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:40], r['outcome'][:12],
        dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d %H:%M')))

# (c) RuleSet eras since v78
print('\n=== RULESET ERAS (stamp = RuleSet.createdAt) ===')
for v in (78, 79, 80, 81):
    print('  v%d  %s' % (v, u(rs_meta[v])))
for v in (78, 79, 80, 81):
    st = rs_meta[v] / 1000.0
    nxt = rs_meta.get(v + 1, 1e18) / 1000.0
    era = [r for r in rows if st <= (ts(r.get('openedAt')) or 0) < nxt]
    fe = [r for r in era if (r.get('fillStatus') or '') == 'filled']
    an, ac, ap, aroi = agg(era)
    fn, fc, fp, froi = agg(fe)
    print('  v%d: decided=%d ($%.0f)  filled=%d ($%.2f) pnl=$%+.2f roi=%s' % (
        v, an, ac, fn, fc, fp, ('%.1f%%' % froi) if fc else 'n/a'))
v78 = [r for r in filled if (ts(r.get('openedAt')) or 0) >= rs_meta[78] / 1000.0]
vn, vc, vp, vroi = agg(v78)
print('  v78+ pooled (filled): n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%  (prev %s)' % (
    vn, vc, vp, vroi, json.dumps(pn.get('v78_era'))[:200]))
v81 = [r for r in filled if (ts(r.get('openedAt')) or 0) >= rs_meta[81] / 1000.0]
vn, vc, vp, vroi = agg(v81)
print('  v81 era (filled, joined today): n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (vn, vc, vp, vroi))
for r in sorted(v81, key=lambda r: ts(r['openedAt']) or 0.0):
    print('    opened=%s clip=$%6.2f px=%.4f pnl=$%+7.2f %s' % (
        dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:46]))

# (e) v81 c200BandClipCaps enforcement: legs OPENED after the v81 stamp, all statuses
print('\n=== v81 ENFORCEMENT: legs OPENED after the v81 stamp (all statuses, B200) ===')
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
post = [dict(r) for r in con.execute(
    """SELECT botId, marketId, outcome, entryPrice, simulatedPositionSize, fillStatus, status, openedAt
       FROM PaperTrade WHERE isDemo=0 AND openedAt >= ? ORDER BY openedAt""",
    (int(rs_meta[81]),))]
con.close()
print('  total legs opened after v81: %d (%s)' % (len(post), dict(_c.Counter(r['botId'] for r in post))))
for r in post:
    print('    %s %-12s px=%.4f clip=$%7.2f fill=%-8s %s' % (
        dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        (r['botId'] or '')[:12], r['entryPrice'] or 0, r['simulatedPositionSize'] or 0,
        r['fillStatus'] or 'null', r['marketId'][:40]))
sub20 = [r for r in post if (r['entryPrice'] or 1) < 0.20]
mid = [r for r in post if 0.20 <= (r['entryPrice'] or 1) < 0.40]
print('  sub-0.20 legs after v81: %d  max clip $%.2f  (cap spec %r)' % (
    len(sub20), max([r['simulatedPositionSize'] or 0 for r in sub20] or [0]), v81_rules.get('c200BandClipCaps')))
print('  0.20-0.40 legs after v81: %d  max clip $%.2f' % (
    len(mid), max([r['simulatedPositionSize'] or 0 for r in mid] or [0])))

print('\n=== v81 COUNTERFACTUAL: sub-0.20 filled book with min($5, clip) (rescale linear in size) ===')
sub = [r for r in filled if (r['entryPrice'] or 0) < 0.20]
sn, sc, sp, sroi = agg(sub)
slo, shi = mci(sub)
print('  sub-0.20 filled: n=%d cost=$%.2f pnl=$%.2f roi=%.1f%% CI [%.1f, %.1f]' % (
    sn, sc, sp, sroi, slo, shi))
cap = []
for r in sub:
    s = r['simulatedPositionSize'] or 0
    fct = min(5.0, s) / s if s else 0.0
    cap.append({'marketId': r['marketId'], 'simulatedPositionSize': min(5.0, s),
                'realizedPnl': (r['realizedPnl'] or 0) * fct})
cn, cc, cp, croi = agg(cap)
clo, chi = mci(cap)
print('  clamped @$5   : n=%d cost=$%.2f pnl=$%.2f roi=%.1f%% CI [%.1f, %.1f]  (legs clamped %d)' % (
    cn, cc, cp, croi, clo, chi, sum(1 for r in sub if (r['simulatedPositionSize'] or 0) > 5)))
print('  delta on the filled book: cost $%+.2f  pnl $%+.2f' % (cc - sc, cp - sp))
after = []
for r in filled:
    s = r['simulatedPositionSize'] or 0
    if (r['entryPrice'] or 0) < 0.20:
        fct = min(5.0, s) / s if s else 0.0
        after.append({'marketId': r['marketId'], 'simulatedPositionSize': min(5.0, s),
                      'realizedPnl': (r['realizedPnl'] or 0) * fct})
    else:
        after.append(r)
an, ac, ap, aroi = agg(after)
alo, ahi = mci(after)
print('  whole filled book AFTER: n=%d cost=$%.2f pnl=$%.2f roi=%.2f%% CI [%.1f, %.1f]  (before -14.9%% / -$1012.37)' % (
    an, ac, ap, aroi, alo, ahi))
print('  reading: a bleed-stop on a band with no demonstrated edge (per-dollar rate improves -25.9%% -> %.1f%%,'
      ' still below the ex-$100 book). First binding test = a sub-0.20 leg booked <=$5 that would have been >$5.' % croi)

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
    r = vert_a[k]
    print('  %-8s n=%3d cost=$%8.2f pnl=$%8.2f roi=%6.1f%% win=%4.1f%% be=%4.1f%% ex_top3=%s' % (
        k, r['n'], r['cost'], r['pnl'], r['roi_pct'], r['win_pct'], r['breakeven_win_pct'],
        ('%.1f%%' % r['ex_top3_roi_pct']) if r.get('ex_top3_roi_pct') is not None else 'n/a'))
print('  prev : question n=%d pnl=$%.2f | sports n=%d pnl=$%.2f | esports n=%d pnl=$%.2f | other n=%d pnl=$%.2f' % (
    pn['verticals_filled']['question']['n'], pn['verticals_filled']['question']['pnl'],
    pn['verticals_filled']['sports']['n'], pn['verticals_filled']['sports']['pnl'],
    pn['verticals_filled']['esports']['n'], pn['verticals_filled']['esports']['pnl'],
    pn['verticals_filled'].get('other', {}).get('n', 0), pn['verticals_filled'].get('other', {}).get('pnl', 0)))

print('\n=== MARKET-CLUSTERED CI BY VERTICAL (filled, deduped; 2,000 draws, seed 7) ===')
_grp = _c.defaultdict(list)
for r in filled:
    _grp[vert(r)].append(r)
for k in ('question', 'sports', 'esports', 'other'):
    rs = _grp[k]
    nn2, cc2, pp2, rr2 = agg(rs)
    lo, hi = mci(rs)
    print('  %-8s n=%3d cost=$%8.2f pnl=$%8.2f roi=%6.1f%% CI [%6.1f, %6.1f]' % (k, nn2, cc2, pp2, rr2, lo, hi))

# (d) closed watch item's re-open condition: esports filled by entry month
print('\n=== ESPORTS FILLED BY ENTRY MONTH (watch item CLOSED 12-21; re-open condition) ===')
print('  re-open: the December-vintage esports filled cell itself CI-negative at n>=150, ex-top5 < 0')
esp = _grp['esports']
bym = _c.defaultdict(list)
for r in esp:
    bym[dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%Y-%m')].append(r)
for m in sorted(bym):
    rs = bym[m]
    nn2, cc2, pp2, rr2 = agg(rs)
    lo, hi = mci(rs)
    print('  %s n=%3d cost=$%8.2f pnl=$%8.2f roi=%6.1f%% CI [%6.1f, %6.1f]' % (m, nn2, cc2, pp2, rr2, lo, hi))
dec = bym.get('2026-12', [])
if dec:
    losses5 = sorted(dec, key=lambda r: r['realizedPnl'] or 0)[:5]
    p5 = sum(r['realizedPnl'] or 0 for r in losses5)
    c5 = sum(r['simulatedPositionSize'] or 0 for r in losses5)
    en, ec, ep, eroi = agg(dec)
    fr = [x for x in pp['fill_freshness'] if x['vertical'] == 'esports'][0]
    rate = fr['legs_7d'] / 7.0
    short = max(0, 150 - en)
    print('  Dec ex-top5: %.1f%%   (n=%d; needs n>=150: %d short)' % (
        100.0 * (ep - p5) / max(1e-9, ec - c5), en, short))
    print('  unlock ETA: esports filled inflow %d legs/7d = %.1f/day -> %d legs in %.1f days' % (
        fr['legs_7d'], rate, short, (short / rate) if rate else float('inf')))
el, eh = mci(esp)
print('  all esports: n=%d roi=%.1f%% CI [%.1f, %.1f]' % (agg(esp)[0], agg(esp)[3], el, eh))

print('\n=== FILL-ADJUDICATION COVERAGE BY LANE (settled legs) ===')
for b in ('BANKROLL_200', 'STANDARD'):
    c = cov[b]
    print('  %-13s settled=%d adj=%d filled=%s pct=%.1f%%' % (
        b, c['n'], c['adj'], c['filled'], c['coverage_pct']))
print('  prev STANDARD pct=%.1f%% day=%d -> today day=%d' % (
    pn['coverage_by_lane']['STANDARD']['pct'], pn['coverage_by_lane']['STANDARD']['day'],
    pn['coverage_by_lane']['STANDARD']['day'] + 1))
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

print('\n=== ITEM 1 MAKER ARM, split at the 2026-12-11 Data API v1->v2 cutover ===')
CUTOVER = ts('2026-12-11T00:00:00+00:00')
SINCE = ts('2026-11-15T00:00:00+00:00')
END = ts('2026-12-22T14:00:00+00:00')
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
            if not iid or d is None or d < SINCE:
                continue
            score = (2 if leg.get('reached60') is not None else 0) + \
                    (1 if (leg.get('book') or {}).get('minAsk') is not None else 0)
            cur = best.get(iid)
            if cur is None or score > cur[0]:
                best[iid] = (score, leg)
mlegs = [v[1] for v in best.values()]
ann = [l for l in mlegs if l.get('tapeSilent') is not True and l.get('reached60') is not None]
for name, lo, hi in (('pre-cutover', 0, CUTOVER), ('post-cutover', CUTOVER, 9e12)):
    s = [l for l in ann if lo <= ts(l['dispatchedAt']) < hi]
    hit = [l for l in s if l.get('sellSideReached60')]
    end = min(hi, END)
    days = max(1.0, (end - (lo if lo else SINCE)) / 86400.0)
    rate = len(hit) / days
    print('  %-12s analysable=%3d sell-side=%2d (%.1f%%)  %.2f fills/day -> 200 legs in %s days (%.0f d window)' % (
        name, len(s), len(hit), 100.0 * len(hit) / max(1, len(s)), rate,
        ('%d' % round(200 / rate)) if rate else 'inf', days))
print('  dispatches=%d tape-silent=%d analysable=%d sell-side=%d' % (
    len(mlegs), sum(1 for l in mlegs if l.get('tapeSilent') is True), len(ann),
    sum(1 for l in ann if l.get('sellSideReached60'))))
byv = {}
for l in ann:
    if ts(l['dispatchedAt']) < CUTOVER:
        continue
    k = vert({'marketId': l.get('marketId', '')})
    d = byv.setdefault(k, [0, 0])
    d[0] += 1
    d[1] += 1 if l.get('sellSideReached60') else 0
print('  post-cutover sell-side by vertical:', {k: '%d/%d' % (v[1], v[0]) for k, v in byv.items()})

print('\n=== ITEM 5 LIP (from data/lip-ledger.json) ===')
md = lip['measured']
lv = lip.get('live') or {}
print('  feed rows=%d usable=%d  feed-wide above gate=%d (includes paid-out history)' % (
    lip['feed']['rows'], lip['feed']['usable'], lip['feed']['above_gate']))
print('  LIVE menu: %s programs | above gate %s | max ceiling %.6f (%.2fx below $0.0131)' % (
    lv.get('menu'), lv.get('above_gate'),
    lv.get('max_ceiling', 0.0),
    (0.0131 / lv['max_ceiling']) if lv.get('max_ceiling') else float('inf')))
for t3 in lv.get('top3', []):
    print('    top: %-28s %.0fh pool $%.0f ceiling %.6f %s' % (
        t3['ticker'], t3['hours'], t3['pool_usd'], t3['ceiling'], ','.join(t3['statuses'])))
print('  measured net %s $/contract-hour over %.0f counted hours (%d programs) = %.0fx below gate' % (
    '%.7f' % md['net_pch'], md['counted_hours'], md['programs'],
    round(0.0131 / md['net_pch'])))
print('  verdict: %s' % lip['gate']['verdict'])

print('\n=== ITEM 4 ML OBSERVE (from data/ml/observe-report.json) ===')
print('  obs=%d markets=%d settled=%d baseline_net_roi=%.3f%% tests=%d hits=%d verdict=%s' % (
    obs['observations'], obs['distinct_markets'], obs['settled_observations'],
    obs['baseline_roi_net_pct'], obs['nominal_tests'], len(obs['hits']), obs['status']))

print('\n=== SELF-CHECKS ===')
ok = True


def chk(name, cond):
    global ok
    print('  [%s] %s' % ('PASS' if cond else 'FAIL', name))
    ok = ok and cond


chk('filled partitions by vertical sum to n', sum(vert_a[k]['n'] for k in vert_a) == f['n'])
chk('ex100 + $100 cost = book cost',
    abs(pp['filled_ex100_tail']['ex_top0']['cost'] + clip100['cost'] - book['cost']) < 0.02)
chk('vertical pnl sums to book pnl', abs(sum(vert_a[k]['pnl'] for k in vert_a) - book['pnl']) < 0.02)
chk('STANDARD adjudication is zero', cov['STANDARD']['adj'] == 0)
chk('delta legs equal new verdicts + late-settled', d_legs == nn + ln)
chk('delta pnl equals new verdicts + late-settled pnl', abs(d_pnl - (npnl + lp)) < 0.02)
chk('DB filled row count equals artifact n', len(filled) == f['n'])
chk('no filled band cell has CI low > 0', all(r['ci95'][0] <= 0 for r in pp['filled_by_band_ci']))
chk('ledger prev entry is 2026-12-21', prev['date'] == '2026-12-21')
chk('recomputed esports n equals artifact', agg(esp)[0] == vert_a['esports']['n'])
chk('v81 active ruleset caps both bands', v81_rules.get('c200BandClipCaps') == '0.0-0.2:5,0.20-0.40:5')
chk('no sub-0.20 leg after v81 exceeds the $5 cap',
    all((r['simulatedPositionSize'] or 0) <= 5.0001 for r in sub20))
chk('no 0.20-0.40 leg after v81 exceeds the $5 cap',
    all((r['simulatedPositionSize'] or 0) <= 5.0001 for r in mid))
chk('clamped sub-0.20 cost is at most $5 per leg', cc <= 5.0001 * cn and cn == sn)
chk('clamped book cost = before - (sub cost - capped cost)',
    abs(ac - (book['cost'] - (sc - cc))) < 0.02)
print('\nRESULT: %s' % ('ALL PASS' if ok else 'FAILURES'))
raise SystemExit(0 if ok else 1)
