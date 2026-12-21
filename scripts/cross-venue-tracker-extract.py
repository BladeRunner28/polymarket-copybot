#!/usr/bin/env python3
"""cross-venue-tracker-extract.py — normalise a raw cobaltferntools cross-venue snapshot.

Usage: python3 scripts/cross-venue-tracker-extract.py <raw data.json> <YYYYMMDD>

Reads the tracker's own JSON (pairs[] with netSpreadCents, kalshiTopOfBookUsd,
polymarketLiquidityUsd, resolutionMatch, consecutiveSnapshots, thresholdMismatch) and writes
data/cross-venue-tracker-<YYYYMMDD>.json in the shape scripts/cross-venue-tracker-read.py expects
(only pairs whose net spread is positive). Read-only on the raw file; prints a summary.
"""
from __future__ import annotations

import json
import sys

ROOT = '/Users/xsnyde2/polymarket-copybot'
raw_path = sys.argv[1]
day = sys.argv[2]
d = json.load(open(raw_path))

pairs = d.get('crossVenuePairs') or d.get('pairs') or []
rows = []
for p in pairs:
    net = p.get('netSpreadCents')
    if net is None or net <= 0:
        continue
    rows.append({
        'id': '%s-%s' % (p['polymarket']['marketId'], p['kalshi']['marketId']),
        'pair_id': p.get('pairId') or p.get('id'),
        'net_c': net,
        'gross_c': p.get('grossSpreadCents'),
        'kalshi_usd': p.get('kalshiTopOfBookUsd'),
        'poly_liq_usd': p.get('polymarketLiquidityUsd'),
        'consec': p.get('consecutiveSnapshots'),
        'res_match': p.get('resolutionMatch'),
        'date_diff_h': p.get('resolutionDateDiffHours'),
        'threshold_mismatch': p.get('thresholdMismatch'),
        'match_confidence': p.get('matchConfidence'),
    })
rows.sort(key=lambda r: -r['net_c'])

out = {
    'source': 'https://cobaltferntools.github.io/prediction-market-spreads/data.json',
    'repo': 'https://github.com/cobaltferntools/prediction-market-spreads (MIT, created 2026-12-19)',
    'fetched_at': d.get('updatedAt'),
    'snapshot_utc': d.get('snapshotUtc'),
    'tracker_executable_flag': d.get('executable'),
    'tracker_scope': 'top 50 markets per venue (%s Polymarket, %s Kalshi), scanned %s Poly / %s Kalshi' % (
        (d.get('countsByVenue') or {}).get('polymarket'), (d.get('countsByVenue') or {}).get('kalshi'),
        (d.get('scanned') or {}).get('polymarket'), (d.get('scanned') or {}).get('kalshi')),
    'n_pairs': len(pairs),
    'n_net_positive': len(rows),
    'n_net_over_2c': sum(1 for r in rows if r['net_c'] > 2.0),
    'rule': 'capacity = netSpreadCents/100 * min(kalshiTopOfBookUsd, polymarketLiquidityUsd)',
    'rows': rows,
}
outpath = '%s/data/cross-venue-tracker-%s.json' % (ROOT, day)
json.dump(out, open(outpath, 'w'), indent=1)
print('wrote %s  pairs=%d net>0=%d net>2c=%d snapshot=%s' % (
    outpath, out['n_pairs'], out['n_net_positive'], out['n_net_over_2c'], out['snapshot_utc']))
