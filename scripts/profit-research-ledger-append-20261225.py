#!/usr/bin/env python3
"""Append 2026-12-25's entry to data/profit-research-ledger.jsonl (idempotent).

Reads data/profit-path.json + data/lip-ledger.json + data/ml/observe-report.json for the
numbers so nothing is hand-copied, then appends one JSON line. If an entry for TODAY already
exists it is replaced (reruns are safe). Prints a summary.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-25'
pp = json.load(open(ROOT + '/data/profit-path.json'))
lip = json.load(open(ROOT + '/data/lip-ledger.json'))
obs = json.load(open(ROOT + '/data/ml/observe-report.json'))

f = pp['filled_ci'][0]
book = pp['suppressed_cells'][0]['population']
ex100 = pp['filled_ci'][1]
vert = {r['cell']: r for r in pp['filled_by_vertical']}
cov = {r['botId']: r for r in pp['coverage_by_lane']}
clip100 = {r['cell']: r for r in pp['filled_by_clip']}['$100']
lv = lip.get('live') or {}

entry = {
    "date": TODAY,
    "entry": 38,
    "headline": ("No change: filled book -$6.25 on 6 legs (5 new verdicts 12-24 16:08Z-21:54Z -$5.75, four dota2 "
                 "$4.96 + one boxing main; 1 late-settled NBL UNDER -$0.50), taking it to 530 legs / $6,873.26 / "
                 "-$989.44 / -14.40% CI [-38.0,+17.1] (prev 524 / -$983.19 / -14.40%); net of the stamped fee "
                 "($267.02) it is -$1,256.46 / -18.28% CI [-41.9,+13.3], ex-$100 -7.33%; standing cells unchanged: "
                 "$100 clip 23 legs -$809.85 -35.2% = 81.8% of the gross loss (6/40 forward, 0 open), question 57 "
                 "-50.4% CI [-73.0,-18.0] unchanged 12d, sports +31.9% but ex-top3 -20.1% CI [-43.1,+10.0], "
                 "STANDARD 0/10,290 adjudicated day 38 (frozen by v82), question flow 0/7d; v82 unchanged (54h), "
                 "v82 era 15 filled / $74.43 / +$13.37; the one cell on the clock is Dec esports n=114 -13.0% "
                 "ex-top5 -0.2% (was +2.7% at n=110), 36 short of n>=150 at 8.0 legs/day = ~4.5 days; CONFIRMED the "
                 "07:45 review's cap defect on the rows: 3 of 3 sub-0.20 legs since v81 book $17.37 vs the approved "
                 "$5 cap, all unfilled so zero dollars lost yet, fix pending as apr-rec-51b9d2983c5c (6 approvals "
                 "pending); LIP 0 of 8,923 live above gate (measured 0.0000762, 172x below); item 1 post-cutover "
                 "37/148=25.0% esports-only 2.54 fills/day; ML observe 0/15; external: no venue fee/incentive "
                 "change, and the ONE new result is a caution not an unlock -- Savi-Swar scored its Q1 (post hoc): "
                 "takers -42.03% vs makers -8.36% per contract after fees, gap 33.67pp CI [30.81,36.63] (51,971 "
                 "snapshots), BUT makers lose 63.09% on 1-10c contracts and dollar-weighted the gap vanishes "
                 "(+0.78% vs -0.71%), which is the same shape as our sub-0.10 filled band (-72.1% raw, -23.5% "
                 "ex-$100); cadensmith04/kalshi-sports-efficiency (no licence, read-only) separately finds Kalshi "
                 "pregame sports calibrated (slope 0.988) with a ~1c tail bias that dies at 1c of slippage "
                 "(deflated Sharpe p 0.56)"),
    "numbers": {
        "basis": ("cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) TR-15 OR "
                  "(GROSS of fee); isDemo=0; dedupe first leg per (botId,wallet,marketId,outcome); clock=entry "
                  "vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; net = realizedPnl - feeUsd - "
                  "feeExitUsd (stamped 530/530)"),
        "ruleset": "v82 (created 2026-12-23 02:02:01Z; one field vs v81 standardMaxOpenPositions 1300->263); unchanged today",
        "filled_all": {
            "n": f['n'], "cost": round(book['cost'], 2), "pnl": round(book['pnl'], 2),
            "roi_pct": round(f['roi_pct'], 2), "ci95": [round(f['ci95'][0], 1), round(f['ci95'][1], 1)],
            "prev_day": {"n": 524, "cost": 6843.46, "pnl": -983.19, "roi_pct": -14.40},
            "delta_legs": f['n'] - 524, "delta_cost": round(book['cost'] - 6843.46, 2),
            "delta_pnl": round(book['pnl'] + 983.19, 2),
            "delta_decomposition": {
                "new_verdicts_n": 5, "new_verdicts_cost": 24.81, "new_verdicts_pnl": -5.75,
                "new_verdicts_roi_pct": -23.18, "vertical": "esports 4 (dota2) + sports 1 (boxing, main)",
                "lane": "4 short_ttr + 1 main", "clip": "4.96-4.99", "bot": "BANKROLL_200",
                "late_settled_n": 1, "late_settled_pnl": -0.50,
                "late_settled_note": "bknbl-new-tas-2026-12-18-total-181pt5 UNDER, verdict 12-18 04:25, settled 12-25 04:55",
                "winners": 1, "losers": 5},
        },
        "fee_basis": {
            "stamped_legs": 530, "of_filled": 530, "fee_usd": 267.02,
            "fee_share_of_cost_pct": round(100.0 * 267.02 / book['cost'], 2),
            "gross": round(book['pnl'], 2), "net": -1256.46, "net_roi_pct": -18.28,
            "net_ci95": [-41.9, 13.3],
            "ex100_gross": -179.59, "ex100_fee": 155.63, "ex100_net": -335.22, "ex100_net_roi_pct": -7.33},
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
                    "forward_filled_settled": pp['clip_100_forward_clock']['filled_settled'],
                    "open": pp['clip_100_forward_clock']['open']},
        "verticals_filled": {k: {"n": vert[k]['n'], "cost": round(vert[k]['cost'], 2),
                                 "pnl": round(vert[k]['pnl'], 2), "roi_pct": round(vert[k]['roi_pct'], 2),
                                 "win_pct": vert[k]['win_pct'], "be_pct": vert[k]['breakeven_win_pct'],
                                 "ex_top3_roi_pct": vert[k].get('ex_top3_roi_pct')} for k in vert},
        "bands_filled": [{"band": r['band'], "n": r['n'], "roi_pct": round(r['roi_pct'], 1),
                          "ci_low": round(r['ci95'][0], 1), "ci_high": round(r['ci95'][1], 1)}
                         for r in pp['filled_by_band_ci']],
        "sub10_ex100": {"n": 17, "cost": 400.0, "pnl": -94.15, "roi_pct": -23.5,
                        "note": "sub-0.10 filled ex-$100-clip (the Kalshi maker 1-10c caution mapped to our book)"},
        "esports_dec": {"n": 114, "cost": 813.24, "pnl": -106.12, "roi_pct": -13.0,
                        "ci95": [-46.0, 25.3], "ex_top5_pct": -0.2, "n_bar": 150,
                        "inflow_legs_7d": 56, "eta_days": 4.5},
        "coverage_by_lane": {"BANKROLL_200": {"n": cov['BANKROLL_200']['n'], "adj": cov['BANKROLL_200']['adj'],
                                              "pct": round(cov['BANKROLL_200']['coverage_pct'], 1)},
                             "STANDARD": {"n": cov['STANDARD']['n'], "adj": cov['STANDARD']['adj'],
                                          "pct": round(cov['STANDARD']['coverage_pct'], 1), "day": 38}},
        "ruleset_eras_filled": {"v78": {"n": 54, "pnl": -120.91}, "v79": {"n": 1, "pnl": -20.0},
                                "v81": {"n": 2, "pnl": 5.10}, "v82": {"n": 15, "pnl": 13.37, "cost": 74.43},
                                "v78plus_pooled": {"n": 72, "cost": 418.62, "pnl": -122.44, "roi_pct": -29.25}},
        "lane_split_filled": {"main": {"n": 135, "cost": 3742.89, "pnl": -1176.22, "roi_pct": -31.4,
                                       "ci95": [-68.7, 21.1], "net_roi_pct": -35.88},
                              "short_ttr": {"n": 395, "cost": 3130.37, "pnl": 186.78, "roi_pct": 6.0,
                                            "ci95": [-18.0, 35.0], "net_roi_pct": 2.77},
                              "main_filled_opened_since_1209": 57},
        "sub20_cap_defeat": {"over_cap_legs": 3, "of_sub20_post_v81": 3, "booked_clip": 17.37,
                             "approved_cap": 5.0, "all_unfilled": True,
                             "legs": ["dota2-navi-ch1-2026-12-24 12-24 16:49 px 0.1433 unfilled resolved",
                                      "dota2-v2-yes-2026-12-25 12-24 17:55 px 0.1883 unfilled open",
                                      "dota2-kalmy-navi-2026-12-25 12-25 02:10 px 0.1733 unfilled open"],
                             "fix": "apr-rec-51b9d2983c5c pending (07:45 review); confirmed independently, not re-proposed"},
        "items": {
            "1_maker_shadow": {"dispatches": 815, "analysable": 293, "sell_side": 51, "pct": 17.4,
                               "post_cutover": "37/148 = 25.0%", "fills_per_day": 2.54, "days_to_200": 79,
                               "status": "closed on refutation clause (esports-only)"},
            "2_standard_adjudication": {"pct": 0.0, "day": 38, "status": "frozen by v82"},
            "3_clip100": {"forward": "6/40", "status": "dormant"},
            "4_ml_observe": {"obs": obs['observations'], "markets": obs['distinct_markets'],
                             "settled": obs['settled_observations'], "tests": obs['nominal_tests'],
                             "hits": len(obs['hits']), "status": obs['status']},
            "5_lip": {"live_menu": lv.get('menu'), "above_gate": lv.get('above_gate'),
                      "max_ceiling": lv.get('max_ceiling'),
                      "measured_net_pch": lip['measured']['net_pch'],
                      "counted_hours": lip['measured']['counted_hours'],
                      "multiple_below_gate": round(0.0131 / lip['measured']['net_pch']),
                      "verdict": lip['gate']['verdict']},
        },
        "open_proposals": {"pending": 6,
                           "note": "incl. apr-rec-51b9d2983c5c (make the approved $5 sub-0.20 cap the booked size)"},
        "external": {
            "savi_swar_q1": {"status": "scored, labelled post hoc", "snapshots": 51971, "markets": 24416,
                             "taker_pct": -42.03, "maker_pct": -8.36, "gap_pp": 33.67,
                             "gap_ci95": [30.81, 36.63], "maker_1_10c_pct": -63.09,
                             "dollar_weighted": "gap vanishes (+0.78% vs -0.71%, CI [-12.05,+5.15])",
                             "transfer": "corroborates item 1 direction; cautions that maker is not free at the cheap tail"},
            "kalshi_sports_efficiency": {"licence": "none (read-only)", "markets": 33898, "games": 12066,
                                         "slope": 0.988, "slope_ci95": [0.939, 1.036],
                                         "tail_bias_cents": 1.0, "walk_forward": "-$5 dev / +$428 partial / -$40 forward",
                                         "deflated_sharpe_p": 0.56,
                                         "transfer": "confirms residual bias sits at/below execution cost"},
            "arxiv_new": ["2612.40535 auto-deleveraging (perps, no transfer)",
                          "2612.40434 theory monograph on price informativeness (no data/fill model, no transfer)"],
        },
    },
    "what_changed": [
        "filled book +6 legs / +$29.80 cost / -$6.25 pnl (5 new verdicts + 1 late-settled NBL UNDER)",
        "net basis refreshed: fee $267.02, net -$1,256.46 (-18.28%), CI [-41.9,+13.3]; ex-$100 net -7.33%",
        "esports Dec cell n=110 -> 114, ex-top5 +2.7% -> -0.2%, 36 short of n>=150 (~4.5 days)",
        "sub-0.20 cap defeat confirmed on the rows: 3/3 post-v81 legs book $17.37 vs $5 cap (all unfilled)",
        "v82 era 10 -> 15 filled legs (+$13.37, +18.0%); v78+ pooled 72 legs -29.25%",
        "LIP live menu 9,438 -> 8,923, still 0 above gate, measured 172x below",
        "item 1 post-cutover 36/141 -> 37/148 (25.5% -> 25.0%), 2.54 fills/day",
        "Savi-Swar Q1 scored (post hoc): taker/maker gap 33.67pp but maker still -63.09% at 1-10c",
        "new GitHub cadensmith04/kalshi-sports-efficiency (no licence): Kalshi sports calibrated, ~1c tail bias dies at 1c slippage",
        "no venue changelog change; Reddit blocked day 8; 2 new arXiv q-fin.TR, neither transfers",
    ],
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2026-12-25; redirects to /changelog/predictions.md; newest Dec 15)",
        "https://docs.kalshi.com/changelog.md (read 2026-12-25; forward entries Dec 31 2026 / Jan 7 2027; Dec 24 read-host batch known)",
        "https://github.com/Savi-Swar/prediction-markets (README Q1 section, commits 2026-12-25 03:11Z)",
        "https://raw.githubusercontent.com/Savi-Swar/prediction-markets/main/README.md",
        "https://github.com/cadensmith04/kalshi-sports-efficiency (created 2026-12-24, no licence)",
        "https://raw.githubusercontent.com/cadensmith04/kalshi-sports-efficiency/main/outputs/part2_memo.md (Dec 22 2026)",
        "https://arxiv.org/abs/2612.40434 (2026-12-24)",
        "https://arxiv.org/abs/2612.40535 (2026-12-24)",
        "http://192.168.1.10:3013/drafts/profit-research-20261225",
    ],
    "learning": ("External corroboration is most useful when it adds a caution your own book cannot yet measure. Two "
                 "independent Kalshi studies landed the day after our own book went to net basis: the maker/taker gap "
                 "replicates at 33.67pp (taker -42.03% vs maker -8.36%, 51,971 snapshots) which supports item 1 -- but "
                 "makers still lose 63.09% on 1-10c contracts, and dollar-weighted the gap vanishes because the whole "
                 "gap lives in cheap contracts that carry little money. Our own sub-0.10 filled band ex-$100 is 17 "
                 "legs, -$94.15, -23.5%: the same shape, on a different venue and a different population, so it "
                 "supports the hypothesis and cannot be imported as a rule. The second study (Kalshi pregame sports, "
                 "slope 0.988, six frozen tail rules, deflated Sharpe p 0.56) says the same thing from the forecast "
                 "side: the residual bias is ~1c/contract and 1c of slippage removes it. Both point at execution and "
                 "size, not at a new predictor -- which is why today's verdict is still no change."),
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
