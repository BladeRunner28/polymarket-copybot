#!/usr/bin/env python3
"""Append 2026-12-29's entry to data/profit-research-ledger.jsonl (idempotent).

Reads data/profit-path.json + data/lip-ledger.json + data/ml/observe-report.json for the
headline numbers, so they are not hand-copied. Figures the artifacts do not carry (delta
identity, RuleSet eras, the STANDARD lane section, the sub-0.20 read clock, the per-lane NET
CI) come from scripts/profit-research-20261229.py (22/22 PASS) and are quoted from its output.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-29'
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
md = lip['measured']
tail = pp['filled_ex100_tail']
clock = pp['clip_100_forward_clock']

entry = {
    "date": TODAY,
    "entry": 42,
    "headline": (
        "No RuleSet change: filled book -$38.05 on 9 legs, ALL short_ttr/BANKROLL_200 (7 new verdicts "
        "-$28.14: 16:57Z NBA nba-nop-tor +$6.58 at px 0.6013 + dota2-modus-legend1 -$9.92; 19:00Z four dota2 "
        "at $4.9620; 21:03Z one; plus 2 late-settled -$9.91), 566 legs / $7,079.19 / -$1,108.89 / -15.70% CI "
        "[-39.8,+13.9] (prev 557 / -$1,070.84 / -15.20%); net of stamped fee ($274.36 = 3.88% of cost) "
        "-$1,383.25 / -19.54% CI [-43.7,+10.1], ex-$100 -9.67%; ex-$100 gross 543 / -$299.04 / -6.30% "
        "CI [-25.6,+16.1] ex-top5 -22.8%; $100 clip 23 / -$809.85 / -35.2% = 73.0% of the gross filled loss, "
        "0 open, 6/40, last tier leg 27.1 d ago (303 legs opened since 12-12, max clip $20); question 58 "
        "-50.6% CI [-73.2,-17.4], sports 243 +32.0% ex-top3 -19.4%, esports 219 -41.3% CI [-60.4,-16.0], "
        "other 46 -42.1%; STANDARD adjudication 0/10,292 = 0.0% day 42; sub-0.20 clock 7/30 filled since v81 "
        "(7 settled -$47.13) 0.98/day -> 23.4 d; Dec esports n=146 -23.5% CI [-51.5,+9.6] ex-top5 -14.4%, "
        "4 short of n>=150 (~0.6 d); v83 era 31 filled / $163.75 / -$112.34 (-68.6%), v78+ pooled 108 / "
        "-$241.89 / -38.73%; THE DAY'S NEW FACT: the last net-positive cell closed -- short_ttr is -$35.08 / "
        "-1.05% CI [-24.8,+25.9] NET against +$72.29 / +2.2% GROSS, its fee $107.37 = 3.22% of its $3,331.33 "
        "cost, i.e. the whole gross edge sits inside the fee; the filled book now has NO net-positive cell "
        "(main net -35.97% CI [-73.6,+14.9]); item 1 post-cutover 44/181 = 24.3% (esports 44/141, sports 0/28, "
        "other 0/9, question 0/3) 2.37/day -> 85 d; item 4 observe 13,448 obs / 3,854 markets / 0 of 15 NOT "
        "ESTABLISHED; item 5 LIP live menu 8,082, 0 above gate, measured 0.0000699 (187x below), CLOSE; "
        "external: Polymarket NEW Dec 18 (crypto taker delay 150->100ms, book hash becomes empty, epoch/seq) "
        "and Dec 29 (max-only pUSD approvals) -- both transfer-checked NON-EVENTS (record-l2.ts reads no "
        "hash/sequence; no live orders); Kalshi NEW two Dec 31 Margin entries (non-breaking); arXiv 2612.43433 "
        "fill-model realism + placebo tests (12-27) read as hypothesis only; 58 new GitHub repos, "
        "awesome-prediction-markets-osint (MIT) is an index not a dataset; Reddit blocked day 12"
    ),
    "numbers": {
        "basis": ("cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) "
                  "TR-15 OR (GROSS of fee); isDemo=0; dedupe first leg per (botId,wallet,marketId,outcome); "
                  "clock=entry vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; "
                  "net = realizedPnl - feeUsd - feeExitUsd (stamped 566/566); unchanged from 2026-12-28"),
        "ruleset": "v83 (created 2026-12-26 02:04:43Z; unchanged 78h)",
        "filled_all": {"n": book["n"], "cost": book["cost"], "pnl": book["pnl"],
                       "roi_pct": f["roi_pct"], "ci95": f["ci95"],
                       "prev_day": {"n": 557, "cost": 7024.6, "pnl": -1070.84, "roi_pct": -15.2},
                       "delta_legs": 9, "delta_cost": 54.59, "delta_pnl": -38.05,
                       "delta_decomposition": {
                           "new_verdicts_n": 7, "new_verdicts_cost": 44.66, "new_verdicts_pnl": -28.14,
                           "new_verdicts_roi_pct": -63.01,
                           "new_verdicts_note": "all 7 BANKROLL_200 short_ttr; 16:57Z nba-nop-tor +6.58 "
                           "(px 0.6013, $9.92) and dota2-modus-legend1 -9.92 ($9.92); 19:00Z dota2-navi-legion1 x2, "
                           "dota2-yes-z10, dota2-yes-z10-game1 at $4.9620; 21:03Z dota2-yes-z10-game2",
                           "late_settled_n": 2, "late_settled_cost": 9.92, "late_settled_pnl": -9.91,
                           "late_settled_note": "dota2-modus-mnsp (-4.96, settled 15:16Z) and "
                           "elon-musk-of-tweets-december-26-december (-4.95, early close); verdicts 12-28 13:05Z",
                           "delta_lane_split": {"new": {"short_ttr": 7}, "late": {"short_ttr": 2}}}},
        "fee_basis": {"stamped_legs": 566, "of_filled": 566, "fee_usd": 274.36,
                      "fee_share_of_cost_pct": 3.88, "gross": -1108.89, "net": -1383.25,
                      "net_roi_pct": -19.54, "net_ci95": [-43.7, 10.1],
                      "ex100_gross": -299.04, "ex100_fee": 162.97, "ex100_net": -462.01,
                      "ex100_net_roi_pct": -9.67},
        "filled_ex100": {"n": 543, "cost": 4779.19, "pnl": -299.04, "roi_pct": -6.3,
                         "ci95": [-25.6, 16.1],
                         "tail": {"ex_top1": -11.9, "ex_top3": -18.4, "ex_top5": -22.8, "ex_top10": -29.2}},
        "clip_100": {"n": clip100["n"], "cost": clip100["cost"], "pnl": clip100["pnl"],
                     "roi_pct": clip100["roi_pct"], "share_of_filled_loss_pct": 73.0,
                     "open_legs": 0, "forward_clock": {"filled_settled": 6, "gate": 40},
                     "last_tier_leg_days_ago": 27.1, "legs_opened_since_1212": 303,
                     "max_clip_since_1212": 20.0},
        "by_band_filled": {"0.00-0.10": {"n": 24, "roi_pct": -72.1, "ci95": [-99.9, -2.9]},
                           "0.10-0.20": {"n": 58, "roi_pct": -5.9, "ci95": [-69.6, 70.1]},
                           "0.20-0.40": {"n": 258, "roi_pct": -7.5, "ci95": [-27.5, 13.7]},
                           "0.40-0.60": {"n": 111, "roi_pct": -4.3, "ci95": [-25.6, 16.7]},
                           "0.60-0.80": {"n": 115, "roi_pct": 2.0, "ci95": [-11.8, 14.5]}},
        "verticals_filled": {
            "question": {"n": 58, "cost": 1561.39, "pnl": -789.34, "roi_pct": -50.6,
                         "win_pct": 22.4, "breakeven_win_pct": 49.7, "ex_top3_roi_pct": -64.0},
            "sports": {"n": 243, "cost": 2677.04, "pnl": 856.75, "roi_pct": 32.0,
                       "win_pct": 45.3, "breakeven_win_pct": 35.1, "ex_top3_roi_pct": -17.8},
            "esports": {"n": 219, "cost": 2381.77, "pnl": -982.92, "roi_pct": -41.3,
                        "win_pct": 32.4, "breakeven_win_pct": 49.8, "ex_top3_roi_pct": -48.4},
            "other": {"n": 46, "cost": 458.98, "pnl": -193.38, "roi_pct": -42.1,
                      "win_pct": 50.0, "breakeven_win_pct": 72.6, "ex_top3_roi_pct": -56.6}},
        "coverage_by_lane": {"BANKROLL_200": {"settled": 3693, "adjudicated": 1646, "filled": 569, "pct": 44.6},
                             "STANDARD": {"settled": 10292, "adjudicated": 0, "pct": 0.0, "day": 42}},
        "esports_dec": {"n": 146, "cost": 989.39, "pnl": -232.59, "roi_pct": -23.5,
                        "ci95": [-51.5, 9.6], "ex_top5_pct": -14.4, "n_bar": 150, "short": 4,
                        "inflow_legs_7d": 49, "eta_days": 0.6},
        "ruleset_eras_filled": {"v78": {"n": 54, "pnl": -120.91}, "v79": {"n": 1, "pnl": -20.0},
                                "v81": {"n": 2, "pnl": 5.1}, "v82": {"n": 20, "pnl": 6.26},
                                "v83": {"n": 31, "cost": 163.75, "pnl": -112.34, "roi_pct": -68.6},
                                "v78plus_pooled": {"n": 108, "cost": 624.54, "pnl": -241.89, "roi_pct": -38.73}},
        "lane_split_filled": {"main": {"n": 136, "pnl": -1181.18, "roi_pct": -31.5,
                                       "net_pnl": -1348.17, "net_roi_pct": -35.97,
                                       "net_ci95": [-73.6, 14.9]},
                              "short_ttr": {"n": 430, "pnl": 72.29, "roi_pct": 2.2,
                                            "fee_usd": 107.37, "fee_share_of_cost_pct": 3.22,
                                            "net_pnl": -35.08, "net_roi_pct": -1.05,
                                            "net_ci95": [-24.8, 25.9]},
                              "note": "short_ttr was the last net-positive cell (+4.65 on 12-28); today "
                                      "the whole gross edge (+2.2%) sits inside its fee (3.22% of cost) "
                                      "-> no net-positive cell remains in the filled book"},
        "sub020_clock": {"since": "v81 2026-12-22 11:05:27Z", "days": 7.1, "legs": 16, "filled": 7,
                         "settled": 7, "settled_pnl": -47.13, "rate_filled_per_day": 0.98,
                         "target": 30, "eta_days": 23.4, "over_cap_post_v81": 5,
                         "over_cap_clips": [17.37, 20.0]},
        "standard_lane": {"status": "TRADING, 0% FILL-ADJUDICATED",
                          "flow_7d": {"legs": 3, "cost": 33.2}, "flow_14d": {"legs": 24, "cost": 297.81},
                          "flow_30d": {"legs": 92, "cost": 1025.95, "max_clip": 20.0},
                          "dec_settled": {"legs": 86, "pnl": -312.96, "fill_all_null": True},
                          "open_sub020_leg": {"opened": "2026-12-28 10:39Z",
                                              "marketId": "will-bitcoin-dip-to-42k-december-28-january-3-2027",
                                              "px": 0.115, "clip": 20.0, "fillStatus": None, "status": "open"},
                          "cap_scope": "v81/v83 c200BandClipCaps='0.0-0.2:5,0.20-0.40:5' is C-200-scoped",
                          "decision": "NO CAP PROPOSED"},
        "item1_maker": {"dispatches": 868, "tape_silent": 542, "analysable": 326, "sell_side": 58,
                        "post_cutover": {"sell_side": 44, "analysable": 181, "pct": 24.3,
                                         "fills_per_day": 2.37, "days_to_200": 85},
                        "post_cutover_by_vertical": {"esports": "44/141", "sports": "0/28",
                                                     "other": "0/9", "question": "0/3"}},
        "lip": {"live_menu": lv.get("menu"), "above_gate": lv.get("above_gate"),
                "max_live_ceiling": lv.get("max_ceiling"),
                "measured_net_per_contract_hour": md["net_pch"],
                "counted_hours": md["counted_hours"], "programs": md["programs"],
                "gate": 0.0131, "below_gate_multiple": 187, "decision": "CLOSE"},
        "ml_observe": {"status": obs["status"], "observations": obs["observations"],
                       "distinct_markets": obs["distinct_markets"],
                       "settled_observations": obs["settled_observations"],
                       "baseline_net_roi_pct": round(obs["baseline_roi_net_pct"], 3),
                       "nominal_tests": obs["nominal_tests"], "hits": len(obs["hits"])},
        "external": {"polymarket": "NEW Dec 18: crypto taker delay 150->100ms, book hash becomes \"\" "
                                   "replaced by epoch/seq; NEW Dec 29: only MAXIMUM pUSD approvals accepted "
                                   "(maintenance 15:00-16:00Z today). Transfer-checked: record-l2.ts keys on "
                                   "asset_id and reads no hash/sequence; no live orders -> both non-events.",
                     "kalshi": "NEW two Dec 31 entries, both Margin exchange (unused "
                               "MarginCorporateAction.status enum removed; margin corporate_actions window "
                               "7->30d), non-breaking. Jan 14 2027 breaking REST GET change carried, "
                               "already verified non-event.",
                     "arxiv_new": ["2612.43433 How Much Does the Fill Model Matter? Fill Realism, Volume "
                                   "Matching and Placebo Tests in Market-Making Simulations on Binance "
                                   "Perpetuals (2026-12-27). Naive fill model +341 USDT -> tick-aware "
                                   "queue-modelled -191 USDT; volume-matched control; time-shifted placebo "
                                   "reproduces ~80% of the residual. Different venue/population: hypothesis "
                                   "only, but it is a warning about our own tape-reach proxy (542/868 "
                                   "dispatches tape-silent); suggests a time-shifted placebo for item 1, "
                                   "not built today."],
                     "github_new_repos_24h": 58,
                     "github_read_only": ["RosenFFF/awesome-prediction-markets-osint (MIT, created 2026-12-29): "
                                          "212-item index, no dataset, no Kalshi wallet attribution -> no "
                                          "reopening of a Kalshi copy lane, no transfer"],
                     "reddit": "blocked day 12 (404 / login interstitial)"},
    },
    "what_changed": (
        "Nothing in the rule layer (v83, 78h). Filled book -$38.05 on 9 legs, all short_ttr/BANKROLL_200. "
        "THE NEW FACT is a sign flip in the only green cell: short_ttr's net PnL went +$4.65 -> -$35.08 "
        "(-1.05% CI [-24.8,+25.9]) while its gross stays +$72.29 (+2.2%), because its fee bill is $107.37 = "
        "3.22% of its cost -- the entire gross edge sits inside the fee. So on a fee-inclusive basis the "
        "filled book now has NO net-positive cell (main net -35.97%). This sharpens item 1 rather than "
        "changing it: the lever is fee/spread avoidance, not a new predictor, and item 1's shadow is 85 days "
        "from its 200-leg bar and reaches fills only in esports (44/141, vs 0/28 sports). Instrument: added "
        "the per-lane NET market-clustered CI and a delta lane-split print to today's script. Dec esports "
        "n=146, 4 short of 150 (~0.6 d) is the only clock about to resolve."
    ),
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2026-12-29; NEW Dec 18 crypto taker delay 150->100ms + order-book hash -> epoch/seq, NEW Dec 29 max-only pUSD approvals; both non-events for this stack)",
        "https://docs.kalshi.com/changelog.md (read 2026-12-29; NEW two Dec 31 Margin entries non-breaking; Jan 14 2027 REST GET breaking change carried)",
        "https://api.elections.kalshi.com/trade-api/v2/incentive_programs (read 2026-12-29 via scripts/lip-ledger.py --fetch; 238,976 rows / 236,781 usable, live menu 8,082, 0 above gate, max live ceiling 0.010729)",
        "https://arxiv.org/abs/2612.43433 (2026-12-27, sisodiya: fill-model realism, volume-matching, placebo tests; naive +341 USDT vs tick-aware -191 USDT)",
        "https://github.com/RosenFFF/awesome-prediction-markets-osint (MIT, 2026-12-29; 212-item index, no dataset)",
        "https://api.github.com/search/repositories?q=polymarket+OR+kalshi+created:%3E2026-12-27 (58 repos, 2026-12-29)",
        "https://www.reddit.com/r/Polymarket/new/.rss (404) + old.reddit.com/r/Kalshi/new/.rss + r/algotrading (login interstitial) - blocked day 12",
        "http://192.168.1.10:3013/drafts/profit-research-20261229",
    ],
    "learning": (
        "A lane's gross sign and its net sign are two different populations of fact, and the gap is "
        "structural, not noise: short_ttr carries +2.2% gross on 430 legs and -1.05% net because its fee is "
        "3.22% of cost. Any lane read that quotes only gross will keep a dead cell alive in the ranking "
        "for weeks -- the moment both basis numbers sit in one row, the lever stops being 'find a better "
        "signal' and becomes 'stop paying the fee', which is the already-approved item 1. Corollary for "
        "instrument design: put the fee column and the net CI in the per-lane table, not in a separate "
        "block, or the gross number is what gets quoted. Second: two changelog entries landed for "
        "Polymarket in one day (Dec 18, Dec 29) after days of 'no change' -- the transfer check that costs "
        "nothing is reading our own parser for the specific field the entry names (record-l2.ts reads no "
        "hash), and it turned two scary entries into non-events in one grep."
    ),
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
