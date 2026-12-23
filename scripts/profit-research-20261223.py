#!/usr/bin/env python3
"""profit-research-20261223.py — the day's read-only derivations, re-runnable from committed artifacts.

Inputs:
  data/profit-path.json            <- scripts/profit-path-research.py   (ran 2026-12-23 08:10 CST)
  data/lip-ledger.json             <- scripts/lip-ledger.py --fetch    (ran 2026-12-23)
  data/ml/observe-report.json      <- scripts/ml-observe-read.py       (ran 2026-12-23)
  data/profit-research-ledger.jsonl <- prior day's entry (2026-12-22)
  prisma/dev.db (mode=ro)  for the per-leg reads the artifact does not carry.

Today's additions over 20261222:
  (f) the FEE basis: realizedPnl is GROSS; net = realizedPnl - (feeUsd+feeExitUsd), stamped legs only.
  (g) the lane split main vs short_ttr (DecisionJournal.reasonsJson) and the v82-verified one-field diff.
  (h) legs opened under v82 (STANDARD paused) and under v81 (clip clamps).

Every figure in drafts/profit-research-20261223.md comes from here or
scripts/profit-path-research.py / scripts/profit-maker-arm-read.py. No writes.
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
ledger = [json.loads(l) for l in open(ROOT + '/data/profit-research-ledger.jsonl') if l.strip()]
TODAY = '2026-12-23'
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
    """GROSS realizedPnl minus stamped fees; legs with no stamped fee are counted separately."""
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
VERS = (78, 79, 80, 81, 82)
rs_meta = {r['version']: r['createdAt'] for r in con.execute(
    "SELECT version, createdAt FROM RuleSet WHERE version BETWEEN 78 AND 82")}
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

# (a) delta identity
CUT = ts('2026-12-22T14:11:17+00:00')
new = [r for r in filled if (ts(r.get('fillResolvedAt')) or 0) >= CUT]
nn, nc, npnl, nroi = agg(new)
print('\n=== DELTA IDENTITY: fill verdicts arriving since 2026-12-22T14:11Z ===')
print('  n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (nn, nc, npnl, nroi))
for r in sorted(new, key=lambda r: ts(r['fillResolvedAt']) or 0.0):
    print('    %s clip=$%6.2f px=%.4f pnl=$%+7.2f %-34s %-14s %s' % (
        dt.datetime.fromtimestamp(ts(r['fillResolvedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        r['simulatedPositionSize'], r['entryPrice'], r['realizedPnl'], r['marketId'][:34],
        r['outcome'][:14], lane(r)))
print('  by vertical: %s' % {k: sum(1 for r in new if vert(r) == k) for k in ('esports', 'sports', 'question', 'other')})
print('  $100-clip inside delta: %d' % sum(1 for r in new if abs((r['simulatedPositionSize'] or 0) - 100.0) < 0.005))
print('  by bot: %s' % dict(_c.Counter(r['botId'] for r in new)))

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

# (b) FEE basis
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
stamped_pct = 100.0 * sn / max(1, len(filled))
print('  fee stamped on %.1f%% of filled legs (feeBasis null on the rest)' % stamped_pct)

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

print('\n=== ESPORTS FILLED BY ENTRY MONTH ===')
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
print('  all esports: n=%d roi=%.1f%% CI [%.1f, %.1f]' % (agg(esp)[0], agg(esp)[3], mci(esp)[0], mci(esp)[1]))

print('\n=== POLICY TRANSFER CHECK: US bill banning death/war event contracts (change detection) ===')
WAR = _re.compile(r'ceasefire|nuclear|assassinat|invade|military|war-|kill-|strike-on|troops|airstrike')
qall = [r for r in rows]
war = [r for r in qall if WAR.search((r['marketId'] or '').lower())]
wn, wc, wp, wroi = agg(war)
wf = [r for r in war if (r.get('fillStatus') or '') == 'filled']
wnf, wcf, wpf, wroif = agg(wf)
qn, qc, qp, qroi = agg(qall)
print('  all settled deduped legs: %d ($%.0f, %+.0f)' % (qn, qc, qp))
print('  of which war/death-keyword markets (any vertical): %d legs ($%.0f, %+.0f) = %.1f%% of legs, %.1f%% of cost'
      % (wn, wc, wp, 100.0 * wn / max(1, qn), 100.0 * wc / max(1, qc)))
print('  filled inside that set: n=%d cost=$%.2f pnl=$%+.2f' % (wnf, wcf, wpf))
for r in war:
    print('    %-58s n/a px=%.3f clip=$%.2f pnl=$%+.2f fill=%s' % (
        (r['marketId'] or '')[:58], r['entryPrice'] or 0, r['simulatedPositionSize'] or 0,
        r['realizedPnl'] or 0, r['fillStatus']))
print('  question forward flow 7d (B200+STANDARD): %d legs' % (
    pp['forward_flow']['BANKROLL_200:7d']['by_vertical'].get('question', 0)
    + pp['forward_flow']['STANDARD:7d']['by_vertical'].get('question', 0)))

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
for k in ('BANKROLL_200:7d', 'BANKROLL_200:30d', 'STANDARD:7d', 'STANDARD:30d'):
    r = pp['forward_flow'][k]
    byv = r['by_vertical']
    share = 100.0 * byv.get('esports', 0) / r['legs'] if r['legs'] else 0.0
    print('  %-18s legs=%3d $%.0f esports=%d (%.1f%%) by_vertical=%s' % (
        k, r['legs'], r.get('cost', 0), byv.get('esports', 0), share, byv))

print('\n=== RULESET ERAS (stamp = RuleSet.createdAt) ===')
for v in VERS:
    print('  v%d  %s' % (v, u(rs_meta[v])))
diff = {k: (rs_rules[81].get(k), rs_rules[82].get(k)) for k in set(rs_rules[81]) | set(rs_rules[82])
        if rs_rules[81].get(k) != rs_rules[82].get(k)}
print('  v81->v82 changed fields: %s' % (diff or 'NONE'))
for v in VERS:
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
print('  v78+ pooled (filled): n=%d cost=$%.2f pnl=$%.2f roi=%.2f%%' % (vn, vc, vp, vroi))
v81 = [r for r in filled if (ts(r.get('openedAt')) or 0) >= rs_meta[81] / 1000.0]
print('  v81+ era (filled): n=%d cost=$%.2f pnl=$%.2f' % agg(v81)[0:3])

print('\n=== LEGS OPENED UNDER v81 (clamp) AND v82 (STANDARD paused) — all statuses ===')
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
post = [dict(r) for r in con.execute(
    """SELECT botId, marketId, entryPrice, simulatedPositionSize, fillStatus, status, openedAt
       FROM PaperTrade WHERE isDemo=0 AND openedAt >= ? ORDER BY openedAt""", (int(rs_meta[81]),))]
post82 = [dict(r) for r in con.execute(
    """SELECT botId, marketId, entryPrice, simulatedPositionSize, fillStatus, status, openedAt
       FROM PaperTrade WHERE isDemo=0 AND openedAt >= ? ORDER BY openedAt""", (int(rs_meta[82]),))]
con.close()
print('  opened after v81 (12-22 11:05Z): %d %s' % (len(post), dict(_c.Counter(r['botId'] for r in post))))
for r in post:
    print('    %s %-12s px=%.4f clip=$%7.2f fill=%-8s %-9s %s' % (
        dt.datetime.fromtimestamp(ts(r['openedAt']), dt.timezone.utc).strftime('%m-%d %H:%M'),
        (r['botId'] or '')[:12], r['entryPrice'] or 0, r['simulatedPositionSize'] or 0,
        r['fillStatus'] or 'null', r['status'], r['marketId'][:38]))
print('  opened after v82 (12-23 02:02Z): %d %s' % (len(post82), dict(_c.Counter(r['botId'] for r in post82))))
sub20 = [r for r in post if (r['entryPrice'] or 1) < 0.20]
mid = [r for r in post if 0.20 <= (r['entryPrice'] or 1) < 0.40]
print('  sub-0.20 legs after v81: %d  max clip $%.2f  (cap %r)' % (
    len(sub20), max([r['simulatedPositionSize'] or 0 for r in sub20] or [0]), rs_rules[81].get('c200BandClipCaps')))
print('  0.20-0.40 legs after v81: %d  max clip $%.2f' % (
    len(mid), max([r['simulatedPositionSize'] or 0 for r in mid] or [0])))
print('  standardMaxOpenPositions v81=%s -> v82=%s' % (
    rs_rules[81].get('standardMaxOpenPositions'), rs_rules[82].get('standardMaxOpenPositions')))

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
    print('             net basis: n=%d gross=$%+.2f fee=$%.2f net=$%+.2f net_roi=%.2f%%' % (sn2, sg2, sf2, snet2, snr2))

# main-lane filled count in the last 14d (the 07:40 pre-registered bar: next 100 filled main legs)
m14 = [r for r in filled if lane(r) == 'main' and (ts(r.get('openedAt')) or 0) >= ts('2026-12-09T00:00:00+00:00')]
print('  main-lane filled legs opened since 12-09: %d' % len(m14))

print('\n=== ITEM 1 MAKER ARM, split at the 2026-12-11 Data API v1->v2 cutover ===')
CUTOVER = ts('2026-12-11T00:00:00+00:00')
SINCE = ts('2026-11-15T00:00:00+00:00')
END = ts('2026-12-23T14:00:00+00:00')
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
print("  [basis TAPE-REACH: sell-side = share of analysable intents whose recorded l2 tape reached 60s on the sell side "
      "(data/c200-printthrough.jsonl reached60 / sellSideReached60) -- a FILL-REACH proxy, NOT a win rate and NOT a "
      "PnL sign; population = dispatched C-200 intents, tape-silent excluded; clock = dispatchedAt; level = one intent]")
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
print('  feed rows=%d usable=%d  feed-wide above gate=%d' % (
    lip['feed']['rows'], lip['feed']['usable'], lip['feed']['above_gate']))
print('  LIVE menu: %s programs | above gate %s | max ceiling %.6f (%.2fx below $0.0131)' % (
    lv.get('menu'), lv.get('above_gate'),
    lv.get('max_ceiling', 0.0),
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
chk('ledger prev entry is 2026-12-22', prev['date'] == '2026-12-22')
chk('recomputed esports n equals artifact', agg(esp)[0] == vert_a['esports']['n'])
chk('v82 is a ONE-field change from v81', len(diff) == 1 and 'standardMaxOpenPositions' in diff)
chk('v82 pauses STANDARD (< 300 open positions)', diff['standardMaxOpenPositions'][1] < 300)
chk('lane split partitions filled book', sum(len(v) for v in lg.values()) == len(filled))
chk('fee stamped on every filled leg', sn == len(filled))
chk('net <= gross on the filled book', snet <= sg + 1e-9)
chk('no sub-0.20 leg after v81 exceeds the $5 cap',
    all((r['simulatedPositionSize'] or 0) <= 5.0001 for r in sub20))
chk('no 0.20-0.40 leg after v81 exceeds the $5 cap',
    all((r['simulatedPositionSize'] or 0) <= 5.0001 for r in mid))
print('\nRESULT: %s' % ('ALL PASS' if ok else 'FAILURES'))
raise SystemExit(0 if ok else 1)
