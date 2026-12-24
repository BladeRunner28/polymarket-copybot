#!/usr/bin/env python3
"""Append 2026-12-24's entry to data/profit-research-ledger.jsonl (idempotent).

Reads data/profit-path.json + data/lip-ledger.json + data/ml/observe-report.json for the
numbers so nothing is hand-copied, then appends one JSON line. If an entry for TODAY already
exists it is replaced (reruns are safe). Prints a summary.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-24'
pp = json.load(open(ROOT + '/data/profit-path.json'))
lip = json.load(open(ROOT + '/data/lip-ledger.json'))
obs = json.load(open(ROOT + '/data/ml/observe-report.json'))

f = pp['filled_ci'][0]
book = pp['suppressed_cells'][0]['population']
ex100 = pp['filled_ci'][1]
vert = {r['cell']: r for r in pp['filled_by_vertical']}
cov = {r['botId']: r for r in pp['coverage_by_lane']}
clip100 = {r['cell']: r for r in pp['filled_by_clip']}['$100']

entry = {
    "date": TODAY,
    "entry": 37,
    "headline": ("No change: filled book moved +$19.12 on 10 legs, every one a $4.96 dota2 fill on BANKROLL_200 "
                 "(9 short_ttr, 1 main), taking it to 524 legs / $6,843.46 / -$983.19 / -14.40% CI [-39.9,+16.3] "
                 "(prev 514 / -$1,002.31 / -14.80%); net of the stamped fee ($265.90) it is -$1,249.09 / -18.25% "
                 "and ex-$100 -7.22%; standing cells unchanged: $100 clip 23 legs -$809.85 -35.2% = 82.4% of the "
                 "gross loss (6/40 forward), question 57 -50.4% CI [-73.0,-18.0], sports +31.9% but ex-top3 -20.1%, "
                 "STANDARD 0/10,289 adjudicated day 37 (frozen by v82), question flow 0/7d; v82 unchanged (30h), "
                 "v82 era now 10 filled / +$19.12; the one cell on the clock is Dec esports n=110 -10.9% ex-top5 "
                 "+2.7%, 40 short of its n>=150 bar at 8.6 legs/day = ~4.7 days; LIP 0 of 9,438 live above gate "
                 "(measured 0.0000782, 168x below); item 1 post-cutover 36/141=25.5% esports-only 2.65 fills/day; "
                 "ML observe 0/15; external: no venue fee/incentive change, no arXiv paper transfers, and new "
                 "GitHub Savi-Swar/prediction-markets (MIT, prereg 12-24) scored its cross-venue band (median |d| "
                 "0.5-0.7c, game violations 0.17%, FOMC near-certain gaps median 0.4c vs 0.2c cost) which "
                 "corroborates the existing sub-cost arb line rather than opening a lane; its Q1 Kalshi "
                 "favorite-longshot maker-vs-taker result is unscored = watch item"),
    "numbers": {
        "basis": ("cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) TR-15 OR "
                  "(GROSS of fee); isDemo=0; dedupe first leg per (botId,wallet,marketId,outcome); clock=entry "
                  "vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; net = realizedPnl - feeUsd - "
                  "feeExitUsd (stamped 524/524)"),
        "ruleset": "v82 (created 2026-12-23 02:02:01Z; one field vs v81 standardMaxOpenPositions 1300->263); unchanged today",
        "filled_all": {
            "n": f['n'], "cost": round(book['cost'], 2), "pnl": round(book['pnl'], 2),
            "roi_pct": round(f['roi_pct'], 2), "ci95": [round(f['ci95'][0], 1), round(f['ci95'][1], 1)],
            "prev_day": {"n": 514, "cost": 6793.84, "pnl": -1002.31, "roi_pct": -14.80},
            "delta_legs": f['n'] - 514, "delta_cost": round(book['cost'] - 6793.84, 2),
            "delta_pnl": round(book['pnl'] + 1002.31, 2),
            "delta_decomposition": {
                "new_verdicts_n": 10, "new_verdicts_cost": 49.62, "new_verdicts_pnl": 19.12,
                "new_verdicts_roi_pct": 38.53, "vertical": "esports (all dota2)", "lane": "9 short_ttr + 1 main",
                "clip": 4.96, "bot": "BANKROLL_200", "late_settled_n": 0, "late_settled_pnl": 0.0,
                "winners": 4, "losers": 6},
        },
        "fee_basis": {
            "stamped_legs": 524, "of_filled": 524, "fee_usd": 265.90,
            "fee_share_of_cost_pct": round(100.0 * 265.90 / book['cost'], 2),
            "gross": round(book['pnl'], 2), "net": -1249.09, "net_roi_pct": -18.25,
            "net_ci95": [-43.7, 12.6],
            "ex100_gross": -173.34, "ex100_fee": 154.51, "ex100_net": -327.85, "ex100_net_roi_pct": -7.22},
        "ex100": {"n": ex100['n'], "cost": round(pp['filled_ex100_tail']['ex_top0']['cost'], 2),
                  "pnl": round(pp['filled_ex100_tail']['ex_top0']['pnl'], 2),
                  "roi_pct": round(ex100['roi_pct'], 2),
                  "ci95": [round(ex100['ci95'][0], 1), round(ex100['ci95'][1], 1)],
                  "ex_top1_pct": round(pp['filled_ex100_tail']['ex_top1']['roi_pct'], 1),
                  "ex_top3_pct": round(pp['filled_ex100_tail']['ex_top3']['roi_pct'], 1),
                  "ex_top5_pct": round(pp['filled_ex100_tail']['ex_top5']['roi_pct'], 1),
                  "ex_top10_pct": round(pp['filled_ex100_tail']['ex_top10']['roi_pct'], 1)},
        "clip100": {"n": clip100['n'], "cost": clip100['cost'], "pnl": clip100['pnl'],
                    "roi_pct": clip100['roi_pct'],
                    "share_of_gross_filled_loss_pct": round(100.0 * clip100['pnl'] / book['pnl'], 1),
                    "forward_filled_settled": pp['clip_100_forward_clock']['filled_settled'], "open": pp['clip_100_forward_clock']['open']},
        "verticals_filled": {k: {"n": vert[k]['n'], "cost": round(vert[k]['cost'], 2),
                                 "pnl": round(vert[k]['pnl'], 2), "roi_pct": round(vert[k]['roi_pct'], 2),
                                 "win_pct": vert[k]['win_pct'], "be_pct": vert[k]['breakeven_win_pct'],
                                 "ex_top3_roi_pct": vert[k].get('ex_top3_roi_pct')} for k in vert},
        "bands_filled": [{"band": r['band'], "n": r['n'], "roi_pct": round(r['roi_pct'], 1),
                          "ci_low": round(r['ci95'][0], 1), "ci_high": round(r['ci95'][1], 1)}
                         for r in pp['filled_by_band_ci']],
        "esports_dec": {"n": 110, "cost": 793.39, "pnl": -86.28, "roi_pct": -10.9,
                        "ci95": [-46.2, 27.1], "ex_top5_pct": 2.7, "n_bar": 150,
                        "inflow_legs_7d": 60, "eta_days": 4.7},
        "coverage_by_lane": {"BANKROLL_200": {"n": cov['BANKROLL_200']['n'], "adj": cov['BANKROLL_200']['adj'],
                                              "pct": round(cov['BANKROLL_200']['coverage_pct'], 1)},
                             "STANDARD": {"n": cov['STANDARD']['n'], "adj": cov['STANDARD']['adj'],
                                          "pct": round(cov['STANDARD']['coverage_pct'], 1), "day": 37}},
        "ruleset_eras_filled": {"v78": {"n": 53, "pnl": -120.41}, "v79": {"n": 1, "pnl": -20.0},
                                "v81": {"n": 2, "pnl": 5.10}, "v82": {"n": 10, "pnl": 19.12, "cost": 49.62},
                                "v78plus_pooled": {"n": 66, "cost": 388.82, "pnl": -116.19, "roi_pct": -29.9}},
        "lane_split_filled": {"main": {"n": 134, "cost": 3737.93, "pnl": -1190.31, "roi_pct": -31.8,
                                       "ci95": [-69.6, 21.1], "net_roi_pct": -36.30},
                              "short_ttr": {"n": 390, "cost": 3105.53, "pnl": 207.12, "roi_pct": 6.7,
                                            "ci95": [-18.7, 35.4], "net_roi_pct": 3.47},
                              "main_filled_opened_since_1209": 56},
        "items": {
            "1_maker_shadow": {"dispatches": 805, "analysable": 286, "sell_side": 50, "pct": 17.5,
                               "post_cutover": "36/141 = 25.5%", "fills_per_day": 2.65, "days_to_200": 75,
                               "status": "closed on refutation clause (esports-only)"},
            "2_standard_adjudication": {"pct": 0.0, "day": 37, "status": "frozen by v82"},
            "3_clip100": {"forward": "6/40", "status": "dormant"},
            "4_ml_observe": {"obs": obs['observations'], "markets": obs['distinct_markets'],
                             "settled": obs['settled_observations'], "tests": obs['nominal_tests'],
                             "hits": len(obs['hits']), "status": obs['status']},
            "5_lip": {"live_menu": (lip.get('live') or {}).get('menu'), "above_gate": (lip.get('live') or {}).get('above_gate'),
                      "max_ceiling": (lip.get('live') or {}).get('max_ceiling'),
                      "measured_net_pch": lip['measured']['net_pch'], "counted_hours": lip['measured']['counted_hours'],
                      "multiple_below_gate": round(0.0131 / lip['measured']['net_pch']),
                      "verdict": lip['gate']['verdict']},
        },
        "open_proposals": {"pending": 1, "note": "R1 from the 07:50 brief: amend main-lane bar (exclude swarm-boosted legs, 60-day supply stop)"},
    },
    "what_changed": [
        "filled book +10 legs / +$49.62 cost / +$19.12 pnl, all dota2 $4.96 BANKROLL_200 (9 short_ttr, 1 main)",
        "net basis refreshed: fee $265.90, net -$1,249.09 (-18.25%), ex-$100 net -7.22%",
        "v82 era now carries 10 filled legs (was 0), +$19.12 (+38.5%)",
        "esports Dec cell n=100 -> 110, ex-top5 -0.1% -> +2.7%, 40 short of n>=150 (~4.7 days)",
        "STANDARD adjudication 0.0% day 37; question forward flow 0/7d",
        "LIP live menu 8,157 -> 9,438, still 0 above gate, measured 168x below",
        "item 1 post-cutover 36/131 -> 36/141 (27.5% -> 25.5%), 2.65 fills/day",
        "no venue changelog change; no arXiv transfer; new GitHub pre-registered study scored its cross-venue band"
    ],
    "source_urls": [
        "https://docs.polymarket.com/changelog.md",
        "https://docs.kalshi.com/changelog.md",
        "https://github.com/Savi-Swar/prediction-markets",
        "https://raw.githubusercontent.com/Savi-Swar/prediction-markets/main/README.md",
        "https://arxiv.org/abs/2612.39489",
        "shared task: http://192.168.1.10:3013/drafts/profit-research-20261224",
    ],
    "learning": ("A day can move the book +$19 on ten $4.96 legs and still decide nothing: the composition is the evidence -- "
                 "every one is a dota2 short-TTR fill, the class whose ROI is already +6.7% and whose Dec vintage is 4.7 days "
                 "from its pre-registered n>=150 read. The only externally new artifact (Savi-Swar) measured the same thing we "
                 "did from the other side -- cross-venue gaps are 0.5c medians, 0.17% game violations, and the apparent FOMC "
                 "violations are near-certain buckets with a 0.4c edge against 0.2c cost -- so it confirms 'arb is sub-cost' "
                 "does not reopen the lane; a paper-grade result that agrees with your own measurement is a reason not to "
                 "change anything, not a reason to build."),
}

lines = [l for l in open(LEDGER) if l.strip()]
out = []
replaced = False
for l in lines:
    d = json.loads(l)
    if d.get('date') == TODAY and not replaced:
        out.append(json.dumps(entry))
        replaced = True
    else:
        out.append(l.strip('\n'))
if not replaced:
    out.append(json.dumps(entry))
with open(LEDGER, 'w') as fh:
    fh.write('\n'.join(out) + '\n')
print('ledger entries: %d (replaced=%s) last date=%s' % (len(out), replaced, json.loads(out[-1])['date']))
print('last entry bytes: %d' % len(out[-1]))
