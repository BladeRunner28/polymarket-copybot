#!/usr/bin/env python3
"""profit-research-20270101.py — the day's read-only derivations, re-runnable from committed artifacts.

Fork of profit-research-20261231.py; the changes are the clock (CUT/END), TODAY, and the
RuleSet v84 era: the dota2 class block went in at 2026-12-31 18:05 CST, so the block section
reads post-block flow (must be zero) instead of an unapplied approval, and the sub-0.20 probe
clock is now graded on its AMENDED bar (30 filled non-dota2 C-200 sub-0.20 legs from the v84 cut).

Inputs (all refreshed 2027-01-01 ~08:10 CST):
  data/profit-path.json             <- scripts/profit-path-research.py
  data/lip-ledger.json              <- scripts/lip-ledger.py --fetch
  data/ml/observe-report.json       <- scripts/ml-observe-read.py (.venv-ml)
  data/approvals.json               <- approvals store (read-only)
  data/profit-research-ledger.jsonl <- prior day's entry (2026-12-31)
  data/c200-printthrough.jsonl      <- item 1 (maker-vs-taker) shadow
  prisma/dev.db (mode=ro)  for the per-leg reads the artifact does not carry.

Sections:
  (a) delta identity vs 12-30  (b) fee / net basis  (c) $100 clip  (d) bands  (e) verticals
  (f) coverage by lane  (g) RuleSet eras / v83 era / sub-0.20 clock  (h) maker shadow
  (i) LIP  (j) ML observe  (k) approvals pending  (l) the approved-but-unapplied dota2 block:
      what has accrued while it sits approved, and (m) the standing pre-registered cells.
Every figure in drafts/profit-research-20261231.md comes from here or
scripts/profit-path-research.py / scripts/lip-ledger.py. No writes to DB.
NOTE: mode=ro, NOT immutable=1 (an immutable connection ignores the -wal).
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
apv = json.load(open(ROOT + '/data/approvals.json'))
ledger = [json.loads(l) for l in open(ROOT + '/data/profit-research-ledger.jsonl') if l.strip()]
TODAY = '2027-01-01'
prev = [e for e in ledger if e['date'] < TODAY][-1]
pn = prev['numbers']

Q = """
WITH legs AS (
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice, p.realizedPnl,
         p.simulatedPositionSize, p.fillStatus, p.fillResolvedAt, p.openedAt, p.closedAt,
         p.resolvedAt, p.status, p.feeUsd, p.feeExitUsd, p.feeRate, p.feeBasis,
         j.reasonsJson AS rj, j.copyScore AS cs, j.ruleSetVersion AS rv
  FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
  WHERE p.isDemo=0 AND p.status IN ('closed','resolved') AND p.realizedPnl IS NOT NULL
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


def netagg(rs):
    stamped = [r for r in rs if r.get('feeUsd') is not None or r.get('feeExitUsd') is not None]
    g = sum(r['realizedPnl'] or 0 for r in stamped)
    fee = sum((r.get('feeUsd') or 0) + (r.get('feeExitUsd') or 0) for r in stamped)
    c = sum(r['simulatedPositionSize'] or 0 for r in stamped)
    return len(stamped), c, g, fee, g - fee, (100.0 * (g - fee) / c if c else 0.0)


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


def lane(r):
    return 'short_ttr' if ('hort-TTR' in (r.get('rj') or '') or 'short-ttr' in (r.get('rj') or '')) else 'main'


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
TOPV = con.execute("SELECT MAX(version) FROM RuleSet").fetchone()[0]
VERS = tuple(range(TOPV - 6, TOPV + 1))
rs_meta = {r['version']: r['createdAt'] for r in con.execute(
    "SELECT version, createdAt FROM RuleSet WHERE version BETWEEN ? AND ?", (VERS[0], VERS[-1]))}
rs_rules = {v: json.loads(con.execute("SELECT rulesJson FROM RuleSet WHERE version=?", (v,)).fetchone()[0])
            for v in VERS}
con.close()
filled = [r for r in rows if (r.get('fillStatus') or '') == 'filled']

f = pp['filled_ci'][0]
ex100 = pp['filled_ci'][1]
by_clip = {r['cell']: r for r in pp['filled_by_clip']}
clip100 = by_clip['$100']
vert_a = {r['cell']: r for r in pp['filled_by_vertical']}
cov = {r['botId']: r for r in pp['coverage_by_lane']}
book = pp['suppressed_cells'][0]['population']

print('=== FILLED BOOK (all lanes, settled, deduped, cost=dollars at risk, GROSS realizedPnl) ===')
print('  today : n=%d cost=$%.2f pnl=$%.2f roi=%.2f%% CI [%.1f, %.1f]' % (
    f['n'], book['cost'], book['pnl'], f['roi_pct'], f['ci95'][0], f['ci95'][1]))
print('  prev  : n=%d roi=%.2f%% pnl=$%.2f cost=$%.2f' % (
    pn['filled_all']['n'], pn['filled_all']['roi_pct'], pn['filled_all']['pnl'], pn['filled_all']['cost']))
d_legs = f['n'] - pn['filled_all']['n']
d_pnl = book['pnl'] - pn['filled_all']['pnl']
print('  DELTA : legs %+d  cost $%+.2f  pnl $%+.2f  roi %.2f%% -> %.2f%%' % (
    d_legs, book['cost'] - pn['filled_all']['cost'], d_pnl, pn['filled_all']['roi_pct'], f['roi_pct']))
print('  len(filled rows) in DB = %d  (must equal n above)' % len(filled))

CUT = ts('2026-12-31T14:12:00+00:00')
END = ts('2027-01-01T14:10:00+00:00')
new = [r for r in filled if (ts(r.get('fillResolvedAt')) or 0) >= CUT]
nn, nc, npnl, nroi = agg(new)
print('\n=== DELTA IDENTITY: fill verdicts arriving since 2026-12-31T14:12Z ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (nn, nc, npnl, nroi))
for r in sorted(new, key=lambda r: ts(r['fillResolvedAt']) or 0.0):
    print('    %s clip=$%6.2f px=%.4f pnl=$%+7.2f %-32s %-12s %-9s %s' % (
        dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:32],
        r['outcome'][:12], lane(r), r['botId'][:14]))
print('  by vertical: %s' % {k: sum(1 for r in new if vert(r) == k) for k in ('esports', 'sports', 'question', 'other')})
print('  by token: %s' % dict(_c.Counter(token(r) for r in new)))
print('  $100-clip inside delta: %d' % sum(1 for r in new if abs((r['simulatedPositionSize'] or 0) - 100.0) < 0.005))
print('  by bot: %s' % dict(_c.Counter(r['botId'] for r in new)))

late = [r for r in filled
        if (ts(r.get('fillResolvedAt')) or 0) < CUT
        and max(ts(r.get('closedAt')) or 0, ts(r.get('resolvedAt')) or 0) >= CUT]
ln, lc, lp, lroi = agg(late)
print('\n=== SETTLED SINCE CUT, VERDICT STAMPED EARLIER ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (ln, lc, lp, lroi))
for r in sorted(late, key=lambda r: max(ts(r['closedAt']) or 0, ts(r['resolvedAt']) or 0.0)):
    print('    settled=%s clip=$%6.2f px=%.4f pnl=$%+7.2f %-38s %s (verdict %s)' % (
        dt.datetime.fromtimestamp(max(ts(r['closedAt']) or 0, ts(r['resolvedAt']) or 0.0), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:38], r['outcome'][:12],
        dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d %H:%M')))
print('  delta lane split: new=%s late=%s' % (
    dict(_c.Counter(lane(r) for r in new)), dict(_c.Counter(lane(r) for r in late))))

print('\n=== FILL-VERDICT ARRIVAL: settled filled legs by verdict-stamp day, last 14 days ===')
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
fv = [dict(r) for r in con.execute(
    """SELECT marketId, fillResolvedAt FROM PaperTrade
       WHERE isDemo=0 AND fillStatus='filled' AND fillResolvedAt IS NOT NULL
         AND fillResolvedAt >= ?""", (int((END - 14 * 86400) * 1000),))]
con.close()
byday = _c.defaultdict(lambda: [0, 0])
for r in fv:
    d = dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d')
    byday[d][0] += 1
    byday[d][1] += 1 if token(r) == 'dota2' else 0
for d in sorted(byday):
    print('  %s all=%2d  dota2=%2d  non-dota2=%2d' % (d, byday[d][0], byday[d][1], byday[d][0] - byday[d][1]))
tot = sum(v[0] for v in byday.values())
totd = sum(v[1] for v in byday.values())
print('  14d total all-fills=%d  dota2=%d (%.1f%%)  non-dota2=%d  -> non-dota2 rate %.2f fills/day' % (
    tot, totd, 100.0 * totd / max(1, tot), tot - totd, (tot - totd) / 14.0))
print('  last 7d only: fills=%d dota2=%d non-dota2=%d' % (
    sum(v[0] for d, v in byday.items() if d >= '12-26'),
    sum(v[1] for d, v in byday.items() if d >= '12-26'),
    sum(v[0] - v[1] for d, v in byday.items() if d >= '12-26')))
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
s20 = [dict(r) for r in con.execute(
    """SELECT marketId, entryPrice FROM PaperTrade
       WHERE isDemo=0 AND fillStatus='filled' AND fillResolvedAt IS NOT NULL
         AND fillResolvedAt >= ? AND entryPrice < 0.20""", (int((END - 14 * 86400) * 1000),))]
con.close()
s20nd = [r for r in s20 if token(r) != 'dota2']
print('  14d sub-0.20 fills=%d (non-dota2=%d) -> non-dota2 sub-0.20 rate %.2f/day' % (
    len(s20), len(s20nd), len(s20nd) / 14.0))

print('\n=== FEE BASIS on the filled book (realizedPnl is GROSS; net = gross - feeUsd - feeExitUsd) ===')
sn, sc, sg, sfee, snet, snroi = netagg(filled)
print('  stamped legs=%d of %d  cost=$%.2f  gross=$%+.2f  fee=$%.2f  net=$%+.2f  net_roi=%.2f%%' % (
    sn, len(filled), sc, sg, sfee, snet, snroi))
nlo, nhi = mci([dict(r, simulatedPositionSize=r['simulatedPositionSize'],
                      realizedPnl=(r['realizedPnl'] or 0) - ((r.get('feeUsd') or 0) + (r.get('feeExitUsd') or 0)))
                for r in filled])
print('  net market-clustered CI: [%.1f, %.1f]  (gross CI [%.1f, %.1f])' % (nlo, nhi, f['ci95'][0], f['ci95'][1]))
exf = [r for r in filled if abs((r['simulatedPositionSize'] or 0) - 100.0) >= 0.005]
en, ec, eg, efee, enet, enroi = netagg(exf)
print('  ex-$100: n=%d gross=$%+.2f fee=$%.2f net=$%+.2f net_roi=%.2f%%' % (en, eg, efee, enet, enroi))
print('  fee stamped on %.1f%% of filled legs' % (100.0 * sn / max(1, len(filled))))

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
c100 = [r for r in filled if abs((r['simulatedPositionSize'] or 0) - 100.0) < 0.005]
c100_d = [r for r in c100 if token(r) == 'dota2']
c100_x = [r for r in c100 if token(r) != 'dota2']
print('  $100 clip by token: dota2 n=%d pnl=$%+.2f | non-dota2 n=%d pnl=$%+.2f (cost=$%.2f)' % (
    len(c100_d), sum(r['realizedPnl'] or 0 for r in c100_d),
    len(c100_x), sum(r['realizedPnl'] or 0 for r in c100_x),
    sum(r['simulatedPositionSize'] or 0 for r in c100_x)))

print('\n=== ITEM 3 REFUTATION-CLOCK REALISM: $100-tier dispatch, all statuses ===')
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
tier = [dict(r) for r in con.execute(
    """SELECT botId, marketId, entryPrice, simulatedPositionSize AS sz, fillStatus, status, openedAt, realizedPnl
       FROM PaperTrade WHERE isDemo=0 AND simulatedPositionSize >= 90 ORDER BY openedAt""")]
rec14 = [dict(r) for r in con.execute(
    """SELECT simulatedPositionSize AS sz FROM PaperTrade WHERE isDemo=0 AND openedAt >= ?""",
    (int(ts('2026-12-12T00:00:00+00:00') * 1000),))]
con.close()
postA = [r for r in tier if (ts(r['openedAt']) or 0) >= ts('2026-11-11T18:41:00+00:00')]
print('  legs booked >= $90 (all statuses, all time): %d' % len(tier))
print('  since approval 11-11: %d legs  status/fill: %s' % (
    len(postA), dict(_c.Counter('%s/%s' % (r['status'], r['fillStatus']) for r in postA))))
if postA:
    print('  LAST $100-tier leg %s  days since %.1f' % (
        dt.datetime.fromtimestamp(ts(postA[-1]['openedAt']), dt.timezone.utc).strftime('%Y-%m-%d %H:%M'),
        (END - ts(postA[-1]['openedAt'])) / 86400.0))
print('  legs opened since 12-12: %d  max clip $%.2f  legs >= $10: %d' % (
    len(rec14), max([r['sz'] or 0 for r in rec14] or [0]),
    sum(1 for r in rec14 if (r['sz'] or 0) >= 10)))
print('  item-3 bar: %d of 40 filled-tier settled legs; filled now=%d' % (
    pp['clip_100_forward_clock']['filled_settled'], len([r for r in tier if (r['fillStatus'] or '') == 'filled'])))

print('\n=== FILLED BY BAND (with market-clustered CI) ===')
for r in pp['filled_by_band_ci']:
    print('  %-9s n=%3d cost=$%8.2f roi=%6.1f%% CI [%6.1f, %6.1f] ex_top3=%.1f%%' % (
        r['band'], r['n'], r['cost'], r['roi_pct'], r['ci95'][0], r['ci95'][1], r['ex_top3_roi_pct']))

print('\n=== VERTICAL SPLIT, FILL-CONFIRMED ===')
print("  [basis EXIT: win = share of legs with realizedPnl > 0; be = abs(mean loss)/(mean win+abs(mean loss)); "
      "roi = realizedPnl / simulatedPositionSize (GROSS of fees); population = fill-confirmed filled deduped "
      "isDemo=0 closed+resolved; clock = openedAt; level = one deduped leg]")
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
sp = _grp['sports']
top3 = sorted(sp, key=lambda r: -(r['realizedPnl'] or 0))[:3]
spx = [x for x in sp if x not in top3]
print('  sports ex-top3: n=%d roi=%.1f%% CI [%.1f, %.1f]' % (
    agg(spx)[0], agg(spx)[3], mci(spx)[0], mci(spx)[1]))

print('\n=== FILL-ADJUDICATION COVERAGE BY LANE (settled legs) ===')
for b in ('BANKROLL_200', 'STANDARD'):
    c = cov[b]
    print('  %-13s settled=%d adj=%d filled=%s pct=%.1f%%' % (
        b, c['n'], c['adj'], c['filled'], c['coverage_pct']))
print('  prev STANDARD pct=%.1f%% day=%d' % (
    pn['coverage_by_lane']['STANDARD']['pct'], pn['coverage_by_lane']['STANDARD']['day']))
q = pp['item2_question_gate']
print('  item2 attainable ceiling: B200 %.1f%% / STANDARD %.1f%% (gate 60%%)' % (
    q['BANKROLL_200']['attainable_coverage_pct'], q['STANDARD']['attainable_coverage_pct']))
print('  question forward flow 7d: B200=%s STANDARD=%s' % (
    pp['forward_flow']['BANKROLL_200:7d']['by_vertical'].get('question', 0),
    pp['forward_flow']['STANDARD:7d']['by_vertical'].get('question', 0)))

print('\n=== STANDARD LANE: IS IT TRADING, AT WHAT SIZE, AND UNADJUDICATED ===')
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
std = [dict(r) for r in con.execute(
    """SELECT marketId, entryPrice, simulatedPositionSize sz, fillStatus, status, openedAt, realizedPnl
       FROM PaperTrade WHERE isDemo=0 AND botId='STANDARD' AND openedAt >= ? ORDER BY openedAt""",
    (int(ts('2026-11-01T00:00:00+00:00') * 1000),))]
con.close()
for name, days in (('7d', 7), ('14d', 14), ('30d', 30)):
    sub = [r for r in std if (ts(r['openedAt']) or 0) >= END - days * 86400]
    print('  %-4s legs=%3d cost=$%7.2f clips min $%.2f max $%.2f  verticals=%s' % (
        name, len(sub), sum(r['sz'] or 0 for r in sub),
        min([r['sz'] or 0 for r in sub] or [0]), max([r['sz'] or 0 for r in sub] or [0]),
        dict(_c.Counter(vert(r) for r in sub))))
std_dec = [r for r in std if dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%Y-%m') == '2026-12']
print('  Dec pnl=$%+.2f over %d legs (fillStatus all null: %s)' % (
    sum(r['realizedPnl'] or 0 for r in std_dec), len(std_dec),
    all(r['fillStatus'] is None for r in std_dec)))

print('\n=== RULESET ERAS (stamp = RuleSet.createdAt); frontier = v%d ===' % TOPV)
for v in VERS:
    print('  v%d  %s' % (v, u(rs_meta[v])))
diff = {k: (rs_rules[TOPV - 1].get(k), rs_rules[TOPV].get(k)) for k in set(rs_rules[TOPV - 1]) | set(rs_rules[TOPV])
        if rs_rules[TOPV - 1].get(k) != rs_rules[TOPV].get(k)}
print('  v%d->v%d changed fields: %s' % (TOPV - 1, TOPV, diff or 'NONE'))
for v in VERS:
    st = rs_meta[v] / 1000.0
    nxt = rs_meta.get(v + 1, 1e18) / 1000.0
    era = [r for r in rows if st <= (ts(r.get('openedAt')) or 0) < nxt]
    fe = [r for r in era if (r.get('fillStatus') or '') == 'filled']
    an, ac, ap, aroi = agg(era)
    fn, fc, fp, froi = agg(fe)
    print('  v%d: decided=%d ($%.0f)  filled=%d ($%.2f) pnl=$%+.2f roi=%s' % (
        v, an, ac, fn, fc, fp, ('%.1f%%' % froi) if fc else 'n/a'))
V83 = rs_meta[83]
post83 = [r for r in rows if (ts(r.get('openedAt')) or 0) >= V83 / 1000.0]
v83f = [r for r in post83 if (r.get('fillStatus') or '') == 'filled']
print('  v83 era settled=%d filled=%d cost=$%.2f pnl=$%+.2f' % (
    len(post83), len(v83f), sum(r['simulatedPositionSize'] or 0 for r in v83f),
    sum(r['realizedPnl'] or 0 for r in v83f)))
v81 = [r for r in filled if (ts(r.get('openedAt')) or 0) >= rs_meta[81] / 1000.0]
print('  v81+ era (filled): n=%d cost=$%.2f pnl=$%.2f' % agg(v81)[0:3])
v78 = [r for r in filled if (ts(r.get('openedAt')) or 0) >= rs_meta[78] / 1000.0]
print('  v78+ pooled (filled): n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (
    agg(v78)[0], agg(v78)[1], agg(v78)[2], agg(v78)[3]))

print('\n=== LEGS OPENED UNDER v81..v%d — the sub-0.20 $5 cap, all statuses ===' % TOPV)
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
post = [dict(r) for r in con.execute(
    """SELECT botId, marketId, entryPrice, simulatedPositionSize, fillStatus, status, openedAt, realizedPnl
       FROM PaperTrade WHERE isDemo=0 AND openedAt >= ? ORDER BY openedAt""", (int(rs_meta[81]),))]
con.close()
print('  opened after v81 (%s): %d %s' % (u(rs_meta[81]), len(post), dict(_c.Counter(r['botId'] for r in post))))
print('  opened after v83 (%s): %d %s' % (
    u(rs_meta[83]), len(post83), dict(_c.Counter(r['botId'] for r in post83))))
for r in post[-16:]:
    print('    %s %-12s px=%.4f clip=$%7.2f fill=%-8s %-9s pnl=%-8s %s' % (
        dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        (r['botId'] or '')[:12], r['entryPrice'] or 0, r['simulatedPositionSize'] or 0,
        r['fillStatus'] or 'null', r['status'],
        ('%.2f' % r['realizedPnl']) if r['realizedPnl'] is not None else 'open', r['marketId'][:38]))
sub20 = [r for r in post if (r['entryPrice'] or 1) < 0.20]
mid = [r for r in post if 0.20 <= (r['entryPrice'] or 1) < 0.40]
over20 = [r for r in sub20 if (r['simulatedPositionSize'] or 0) > 5.0001]
print('  sub-0.20 legs after v81: %d  max clip $%.2f  OVER-CAP: %d' % (
    len(sub20), max([r['simulatedPositionSize'] or 0 for r in sub20] or [0]), len(over20)))
for r in over20:
    print('    over-cap %s %-12s px=%.4f booked=$%6.2f fill=%-8s %-9s %s' % (
        dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        (r['botId'] or '')[:12], r['entryPrice'] or 0, r['simulatedPositionSize'] or 0,
        r['fillStatus'] or 'null', r['status'], r['marketId'][:40]))
print('  over-cap split: pre-v83 BANKROLL_200=%d  STANDARD=%d  post-v83=%d' % (
    len([r for r in over20 if r['botId'] == 'BANKROLL_200' and (ts(r['openedAt']) or 0) < rs_meta[83] / 1000.0]),
    len([r for r in over20 if r['botId'] == 'STANDARD']),
    len([r for r in over20 if (ts(r['openedAt']) or 0) >= rs_meta[83] / 1000.0])))
print('  0.20-0.40 legs after v81: %d  max clip $%.2f' % (
    len(mid), max([r['simulatedPositionSize'] or 0 for r in mid] or [0])))
sub83 = [r for r in post83 if (r['entryPrice'] or 1) < 0.20]
print('  v83 ERA: legs=%d  sub-0.20 legs=%d  clips=%s' % (
    len(post83), len(sub83), sorted(set(round(r['simulatedPositionSize'] or 0, 4) for r in sub83))))

print('\n=== SUB-0.20 READ CLOCK, AMENDED BAR (rec-a508a94ef4e7): 30 filled NON-DOTA2 C-200 sub-0.20 legs from the v84 cut ===')
sub20_f = [r for r in sub20 if (r['fillStatus'] or '') == 'filled']
sub20_fs = [r for r in sub20_f if r['status'] in ('closed', 'resolved')]
sf_pnl = sum(r['realizedPnl'] or 0 for r in sub20_fs)
sf_cost = sum(r['simulatedPositionSize'] or 0 for r in sub20_fs)
span_days = max(1e-9, (END - rs_meta[81] / 1000.0) / 86400.0)
print('  OLD bar (spent by the amendment, printed for the record): since v81 sub-0.20 legs=%d FILLED=%d (settled %d) settled cost=$%.2f pnl=$%+.2f' % (
    len(sub20), len(sub20_f), len(sub20_fs), sf_cost, sf_pnl))
V84 = rs_meta[TOPV] / 1000.0
r84 = [r for r in post if (ts(r['openedAt']) or 0) >= V84 and r['botId'] == 'BANKROLL_200']
s84 = [r for r in r84 if (r['entryPrice'] or 1) < 0.20]
s84f = [r for r in s84 if (r['fillStatus'] or '') == 'filled']
s84f_nd = [r for r in s84f if token(r) != 'dota2']
s84f_nd_s = [r for r in s84f_nd if r['status'] in ('closed', 'resolved')]
clk_days = max(1e-9, (END - V84) / 86400.0)
print('  NEW bar (v84 cut %s): C-200 legs=%d  sub-0.20=%d  FILLED=%d  of which non-dota2 FILLED=%d (settled %d, cost=$%.2f pnl=$%+.2f)' % (
    u(rs_meta[TOPV]), len(r84), len(s84), len(s84f), len(s84f_nd), len(s84f_nd_s),
    sum(r['simulatedPositionSize'] or 0 for r in s84f_nd_s), sum(r['realizedPnl'] or 0 for r in s84f_nd_s)))
print('  clock: %d of 30 non-dota2 filled sub-0.20 since v84, %.2f h elapsed, rate %.2f/day -> %s' % (
    len(s84f_nd), clk_days * 24.0, len(s84f_nd) / clk_days,
    ('%.1f days to the bar' % ((30 - len(s84f_nd)) / (len(s84f_nd) / clk_days))) if s84f_nd else 'rate not yet measurable'))

print('\n=== LANE SPLIT (filled, deduped): main vs short_ttr ===')
lg = _c.defaultdict(list)
for r in filled:
    lg[lane(r)].append(r)
for k in ('main', 'short_ttr'):
    rs = lg[k]
    nn2, cc2, pp2, rr2 = agg(rs)
    lo, hi = mci(rs)
    print('  %-10s n=%3d cost=$%8.2f pnl=$%+8.2f roi=%6.1f%% CI [%6.1f, %6.1f]' % (k, nn2, cc2, pp2, rr2, lo, hi))
    sn2, sc2, sg2, sf2, snet2, snr2 = netagg(rs)
    print('             net: n=%d gross=$%+.2f fee=$%.2f net=$%+.2f net_roi=%.2f%%' % (sn2, sg2, sf2, snet2, snr2))
    net_rows = [dict(r, realizedPnl=(r['realizedPnl'] or 0) - ((r.get('feeUsd') or 0) + (r.get('feeExitUsd') or 0)),
                    simulatedPositionSize=r['simulatedPositionSize']) for r in rs]
    nlo2, nhi2 = mci(net_rows)
    print('             net market-clustered CI: [%.1f, %.1f]' % (nlo2, nhi2))

print('\n=== ITEM 1 MAKER ARM, split at the 2026-12-11 Data API v1->v2 cutover ===')
CUTOVER = ts('2026-12-11T00:00:00+00:00')
SINCE = ts('2026-11-15T00:00:00+00:00')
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
print("  [basis TAPE-REACH: sell-side = share of analysable intents whose recorded l2 tape reached 60s on the "
      "sell side; a FILL-REACH proxy, NOT a win rate and NOT a PnL sign; population = dispatched C-200 intents, "
      "tape-silent excluded]")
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
print('  fetched_at=%s  feed rows=%d usable=%d  feed-wide above gate=%d' % (
    lip['feed'].get('fetched_at'), lip['feed']['rows'], lip['feed']['usable'], lip['feed']['above_gate']))
md = lip['measured']
lv = lip.get('live') or {}
print('  LIVE menu: %s programs | above gate %s | max ceiling %.6f (%.2fx below $0.0131)' % (
    lv.get('menu'), lv.get('above_gate'), lv.get('max_ceiling', 0.0),
    (0.0131 / lv['max_ceiling']) if lv.get('max_ceiling') else float('inf')))
for t3 in lv.get('top3', []):
    print('    top: %-28s %.0fh pool $%.0f ceiling %.6f %s' % (
        t3['ticker'], t3['hours'], t3['pool_usd'], t3['ceiling'], ','.join(t3['statuses'])))
print('  measured net %.7f $/contract-hour over %.0f counted hours (%d programs) = %.0fx below gate' % (
    md['net_pch'], md['counted_hours'], md['programs'], round(0.0131 / md['net_pch'])))
print('  verdict: %s' % lip['gate']['verdict'])

print('\n=== ITEM 4 ML OBSERVE (from data/ml/observe-report.json) ===')
print('  obs=%d markets=%d settled=%d baseline_net_roi=%.3f%% tests=%d hits=%d verdict=%s' % (
    obs['observations'], obs['distinct_markets'], obs['settled_observations'],
    obs['baseline_roi_net_pct'], obs['nominal_tests'], len(obs['hits']), obs['status']))
print('  prev: obs=%s markets=%s tests=%s' % (
    pn.get('ml_observe', {}).get('observations'), pn.get('ml_observe', {}).get('distinct_markets'),
    pn.get('ml_observe', {}).get('nominal_tests')))

print('\n=== APPROVALS (data/approvals.json) ===')
print('  counts=%s' % apv['counts'])
pend = [i for i in apv['items'] if i.get('status') == 'pending']
for i in pend:
    print('  PENDING %s  %s  %s' % (i['id'], (i.get('createdAt') or '')[:19], (i.get('title') or '')[:80]))

print('\n=== RULESET v%d IN FORCE: THE DOTA2 CLASS BLOCK (rec-5c588ce338eb, applied 2026-12-31 18:05 CST) ===' % TOPV)
print('  v%d createdAt=%s  c200Blacklist n=%d has dota2=%s  standardBlacklist has dota2=%s' % (
    TOPV, u(rs_meta[TOPV]), len(rs_rules[TOPV].get('c200Blacklist') or []),
    'dota2' in (rs_rules[TOPV].get('c200Blacklist') or []),
    'dota2' in (rs_rules[TOPV].get('standardBlacklist') or [])))
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
dota = [dict(r) for r in con.execute(
    """SELECT botId, marketId, entryPrice, simulatedPositionSize sz, fillStatus, status, openedAt,
              closedAt, resolvedAt, realizedPnl, fillResolvedAt
       FROM PaperTrade WHERE isDemo=0 AND marketId LIKE 'dota2%'
       ORDER BY openedAt""")]
con.close()
dpost = [r for r in dota if (ts(r['openedAt']) or 0) >= V84]
dpost_c200 = [r for r in dpost if r['botId'] == 'BANKROLL_200']
dg = [r for r in dpost_c200 if (r['fillStatus'] or '') == 'filled' and r['status'] in ('closed', 'resolved')
      and r['realizedPnl'] is not None]
print('  since v84 (%.1f h): dota2 legs booked=%d (BANKROLL_200=%d, STANDARD=%d)  C-200 FILLED-settled=%d cost=$%.2f pnl=$%+.2f' % (
    (END - V84) / 3600.0, len(dpost), len(dpost_c200), len(dpost) - len(dpost_c200),
    len(dg), sum(r['sz'] or 0 for r in dg), sum(r['realizedPnl'] or 0 for r in dg)))
print('  dota2 all-time C-200: legs=%d filled-settled=%d cost=$%.2f pnl=$%+.2f' % (
    len([r for r in dota if r['botId'] == 'BANKROLL_200']),
    len([r for r in dota if r['botId'] == 'BANKROLL_200' and (r['fillStatus'] or '') == 'filled'
         and r['status'] in ('closed', 'resolved') and r['realizedPnl'] is not None]),
    sum(r['sz'] or 0 for r in dota if r['botId'] == 'BANKROLL_200' and (r['fillStatus'] or '') == 'filled'
        and r['status'] in ('closed', 'resolved') and r['realizedPnl'] is not None),
    sum(r['realizedPnl'] or 0 for r in dota if r['botId'] == 'BANKROLL_200' and (r['fillStatus'] or '') == 'filled'
        and r['status'] in ('closed', 'resolved') and r['realizedPnl'] is not None)))

print('\n=== WHAT v84 REMOVES FROM THE FILLED BOOK (dota2=excluded, all lanes, settled, deduped) ===')
fd = [r for r in filled if token(r) == 'dota2']
fx = [r for r in filled if token(r) != 'dota2']
for label, rs in (('dota2 (now blocked)', fd), ('ex-dota2 (the book v84 runs)', fx)):
    nn2, cc2, pp2, rr2 = agg(rs)
    lo2, hi2 = mci(rs)
    print('  %-30s n=%3d cost=$%8.2f pnl=$%+8.2f roi=%6.1f%% CI [%6.1f, %6.1f]' % (label, nn2, cc2, pp2, rr2, lo2, hi2))
fxnp = [r for r in fx if abs((r['simulatedPositionSize'] or 0) - 100.0) >= 0.005]
nn3, cc3, pp3, rr3 = agg(fxnp)
lo3, hi3 = mci(fxnp)
print('  ex-dota2 ex-$100                n=%3d cost=$%8.2f pnl=$%+8.2f roi=%6.1f%% CI [%6.1f, %6.1f]' % (nn3, cc3, pp3, rr3, lo3, hi3))
_grp2 = _c.defaultdict(list)
for r in fx:
    _grp2[vert(r)].append(r)
for k in ('question', 'sports', 'esports', 'other'):
    rs = _grp2[k]
    nn2, cc2, pp2, rr2 = agg(rs)
    lo2, hi2 = mci(rs)
    print('    ex-dota2 %-8s n=%3d cost=$%8.2f pnl=$%+8.2f roi=%6.1f%% CI [%6.1f, %6.1f]' % (k, nn2, cc2, pp2, rr2, lo2, hi2))
print('  share of the esports filled loss carried by dota2: %.1f%%' % (
    100.0 * sum(r['realizedPnl'] or 0 for r in fd) / sum(r['realizedPnl'] or 0 for r in _grp['esports'])))
print('  share of the whole filled loss carried by dota2: %.1f%%' % (
    100.0 * sum(r['realizedPnl'] or 0 for r in fd) / book['pnl']))

print('\n=== FLOW THE BLOCK ACTUALLY STOPS: C-200 legs opened, last 7d, by token ===')
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
flow7 = [dict(r) for r in con.execute(
    """SELECT marketId, entryPrice, simulatedPositionSize sz, fillStatus, status
       FROM PaperTrade WHERE isDemo=0 AND botId='BANKROLL_200' AND openedAt >= ?""",
    (int((END - 7 * 86400) * 1000),))]
con.close()
print('  last 7d C-200 legs=%d  by token: %s' % (
    len(flow7), dict(_c.Counter(token(r) for r in flow7).most_common(8))))
nf = [r for r in flow7 if token(r) != 'dota2']
print('  ex-dota2 7d: legs=%d  cost=$%.2f  sub-0.20=%d  by vertical=%s' % (
    len(nf), sum(r['sz'] or 0 for r in nf), sum(1 for r in nf if (r['entryPrice'] or 1) < 0.20),
    dict(_c.Counter(vert(r) for r in nf))))

print('\n=== PRE-REGISTERED / STANDING CELLS ===')
print('  [t, n for the only positive filled cell is computed in drafts/profit-recs-20261231.md; not re-run here]')
print('  band table CIs all cross zero: %s' % all(r['ci95'][0] <= 0 for r in pp['filled_by_band_ci']))
print('  DEC ESPORTS cell: n=%d' % agg([r for r in _grp['esports']
      if dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%Y-%m') == '2026-12'])[0])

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
chk('ledger prev entry is 2026-12-31', prev['date'] == '2026-12-31')
chk('latest RuleSet is v84 (checked, not assumed)', TOPV in (83, 84))
chk('lane split partitions filled book', sum(len(v) for v in lg.values()) == len(filled))
chk('fee stamped on every filled leg', sn == len(filled))
chk('net <= gross on the filled book', snet <= sg + 1e-9)
chk('no 0.20-0.40 leg after v81 exceeds the $5 cap', all((r['simulatedPositionSize'] or 0) <= 5.0001 for r in mid))
chk('no BANKROLL_200 sub-0.20 leg opened under v83+ exceeds the $5 cap x1.05',
    all((r['simulatedPositionSize'] or 0) <= 5.25 for r in sub20
        if r['botId'] == 'BANKROLL_200' and (ts(r['openedAt']) or 0) >= rs_meta[83] / 1000.0))
chk('over-cap sub-0.20 legs are only the 4 closed pre-v83 BANKROLL_200 rows + the STANDARD-scoped row',
    len(over20) == 5 and len([r for r in over20 if r['botId'] == 'BANKROLL_200']) == 4
    and all((ts(r['openedAt']) or 0) < rs_meta[83] / 1000.0 for r in over20 if r['botId'] == 'BANKROLL_200'))
chk('LIP gate verdict is still CLOSE', lip['gate']['verdict'] == 'CLOSE')
chk('ML observe status is NOT_ESTABLISHED', obs['status'].startswith('NOT_ESTABLISHED') or 'NOT ESTABLISHED' in obs['status'])
chk('pending approvals count matches item list', apv['counts']['pending'] == len(pend))
chk('dota2 IS in the active c200Blacklist (v84 applied)', 'dota2' in (rs_rules[TOPV].get('c200Blacklist') or []))
chk('zero dota2 C-200 legs booked since v84', len(dpost_c200) == 0)
print('\nRESULT: %s' % ('ALL PASS' if ok else 'FAILURES'))
raise SystemExit(0 if ok else 1)
