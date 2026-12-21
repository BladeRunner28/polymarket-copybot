#!/usr/bin/env python3
"""cross-venue-tracker-read.py — what third-party cross-venue spread snapshots say about arb capacity.

Reads a snapshot of cobaltferntools/prediction-market-spreads data.json saved to
data/cross-venue-tracker-<YYYYMMDD>.json (the repo's own JSON, top-50 markets per venue,
MIT, created 2026-12-19; the tracker's own top-level flag is "executable": false).

capacity per pair (upper bound, one snapshot) = net_spread_cents/100 * min(kalshi_top_of_book_usd,
polymarket_liquidity_usd).  It is an UPPER BOUND: the tracker subtracts estimated taker fees
but not slippage, rounding, gamma/latency, or resolution mismatch (its own resolutionMatch is
"same_criteria_likely", rulesKeywordOverlap ~0.2, date difference 9-14h on the big pairs).

Read-only. Self-checks at the bottom must PASS.
"""
import json
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else '/Users/xsnyde2/polymarket-copybot/data/cross-venue-tracker-20261220.json'
d = json.load(open(PATH))
rows = d['rows']

def cap(r):
    return (r['net_c'] / 100.0) * min(r['kalshi_usd'], r['poly_liq_usd'])

total = sum(cap(r) for r in rows)
over2 = [r for r in rows if r['net_c'] > 2.0]
same = [r for r in rows if r['res_match'] == 'same_criteria_likely']
two = [r for r in rows if r['consec'] >= 2]

print('snapshot %s  pairs=%d  net>0=%d  net>2c=%d  same_criteria_likely=%d  seen>=2 runs=%d' % (
    d['snapshot_utc'], d['n_pairs'], len(rows), len(over2), len(same), len(two)))
print('aggregate on-the-table (net * min(kalshi top-of-book, poly liq)), one snapshot: $%.2f' % total)
print('  of which the 3 pairs >2c: $%.2f' % sum(cap(r) for r in over2))
print('  of which pairs <2c:       $%.2f' % (total - sum(cap(r) for r in over2)))
print('\ntop 8 by capacity:')
for r in sorted(rows, key=lambda x: -cap(x))[:8]:
    print('  %-32s net=%5.2fc kalshi=$%8.2f  cap=$%6.2f  %s consec=%d' % (
        r['id'], r['net_c'], r['kalshi_usd'], cap(r), r['res_match'][:14], r['consec']))
print('\ntop 5 by net spread (the headline numbers a promoter would quote):')
for r in sorted(rows, key=lambda x: -x['net_c'])[:5]:
    print('  %-32s net=%5.2fc kalshi_book=$%8.2f -> cap=$%6.2f' % (
        r['id'], r['net_c'], r['kalshi_usd'], cap(r)))

print('\ncapacity by resolution-match class (the tracker\'s own labels):')
for cls in ('same_criteria_likely', 'similar_check_rules', 'different_dates'):
    sub = [r for r in rows if r['res_match'] == cls]
    print('  %-22s pairs=%3d  cap=$%8.2f  max_net=%5.2fc' % (
        cls, len(sub), sum(cap(r) for r in sub), max([r['net_c'] for r in sub] or [0])))
tm = [r for r in rows if r.get('threshold_mismatch')]
print('  threshold_mismatch pairs=%d  cap=$%.2f' % (len(tm), sum(cap(r) for r in tm)))
clean = [r for r in rows if r['res_match'] == 'same_criteria_likely' and not r.get('threshold_mismatch')]
print('  same_criteria_likely AND not threshold_mismatch: pairs=%d cap=$%.2f max_net=%.2fc' % (
    len(clean), sum(cap(r) for r in clean), max([r['net_c'] for r in clean] or [0])))

ok = True
def chk(name, cond):
    global ok
    print('  [%s] %s' % ('PASS' if cond else 'FAIL', name))
    ok = ok and cond

print('\nSELF-CHECKS')
chk('row count equals declared n_net_positive', len(rows) == d['n_net_positive'])
chk('net>2c count equals declared', len(over2) == d['n_net_over_2c'])
chk('every quoted net is positive', all(r['net_c'] > 0 for r in rows))
chk('tracker itself flags executable=false', d['tracker_executable_flag'] is False)
chk('aggregate capacity is under $1,000 (not a lane at one snapshot)', total < 1000)
print('\nRESULT: %s' % ('ALL PASS' if ok else 'FAILURES'))
raise SystemExit(0 if ok else 1)
