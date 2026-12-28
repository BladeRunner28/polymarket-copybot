#!/usr/bin/env python3
"""Append 2026-12-28's entry to data/profit-research-ledger.jsonl (idempotent).

Reads data/profit-path.json + data/lip-ledger.json + data/ml/observe-report.json for the
headline numbers, so they are not hand-copied. Figures the artifacts do not carry (delta
identity, RuleSet eras, the STANDARD lane section, the sub-0.20 read clock, the $100-tier
dispatch census) come from scripts/profit-research-20261228.py (21/21 PASS) and are quoted
from its printed output.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-28'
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
    "entry": 41,
    "headline": (
        "No RuleSet change: filled book -$44.64 on 9 legs (8 new verdicts ALL stamped 12-28 13:05Z, 8 of 8 "
        "losers -$39.68, all dota2 at $4.9620; 1 late-settled -$4.96), 557 legs / $7,024.60 / -$1,070.84 / "
        "-15.20% CI [-38.8,+15.7] (prev 548 / -$1,026.20 / -14.70%); net of stamped fee ($272.68 = 3.88% of "
        "cost) -$1,343.52 / -19.13% CI [-42.4,+11.9], ex-$100 -8.94%; ex-$100 gross 534 / -$260.99 / -5.50% "
        "CI [-24.7,+16.7] ex-top5 -22.3%; $100 clip 23 / -$809.85 / -35.2% = 75.6% of the gross filled loss, "
        "0 open, 6/40, last tier leg 26.1 d ago (289 legs opened since 12-12, max clip $20); question 57 "
        "-50.4% CI [-73.0,-18.0] unchanged 15d, sports 242 +31.9% ex-top3 -19.7%, esports 212 -40.3% "
        "CI [-59.6,-14.2], other 46 -42.1%; STANDARD adjudication 0/10,292 = 0.0% day 41; sub-0.20 clock 7/30 "
        "filled since v81 (7 settled -$47.13) 1.14/day -> 20.2 d; Dec esports n=139 -20.3% CI [-49.0,+13.7] "
        "ex-top5 -10.4%, 11 short of n>=150 (~1.5 d at 7.6 filled/day); v83 era 22 filled / $109.16 / -$74.29 "
        "(-68.1%), v78+ pooled 99 / -$203.84 / -35.76%; lanes: main 136 -31.5% (net -35.97%), short_ttr 421 "
        "+3.4% (net +$4.65 / +0.14%, the only net-positive cell and it is zero); THE DAY'S NEW FACT: the "
        "approved $5 sub-0.20 cap is c200BandClipCaps, C-200-SCOPED -- STANDARD booked $20.00 at px 0.1150 on "
        "will-bitcoin-dip-to-42k-december-28-january-3-2027 at 12-28 10:39Z, open, fillStatus NULL, the 5th "
        "sub-0.20 leg over $5 since v81 and the first STANDARD one; NOT proposing to extend the cap because on "
        "the only number STANDARD has (paper, unadjudicated) its sub-0.20 cohort is 640 legs / $7,375.63 / "
        "+85.4% (clip>=$10: 325 / $4,706.18 / +78.8%) against C-200's fill-confirmed -72.1% CI [-99.9,-2.9] "
        "on the same band -- the tie-break is item 2 fill adjudication, 0 of 10,292; item 1 post-cutover "
        "43/173 = 24.9% esports-only 2.44 fills/day -> 82 d; item 4 observe 13,364 obs / 3,833 markets / 0 of "
        "15 NOT ESTABLISHED; item 5 LIP live menu 7,767, 0 above gate, measured 0.0000711 (184x below), "
        "CLOSE; external: Kalshi changelog NEW Jan 14 2027 breaking change -- REST GET off "
        "external-api.kalshi.com (demo Dec 28 today), checked zero hits in scripts/ and src/, lip-ledger reads "
        "api.elections.kalshi.com which the entry exempts -> non-event; Polymarket newest Dec 15; arXiv newest "
        "12-24 nothing new; Reddit blocked day 11; 61 new GitHub repos, longshot-lens (MIT, crypto 15m, no "
        "claims yet) read-only no transfer"
    ),
    "numbers": {
        "basis": ("cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) "
                  "TR-15 OR (GROSS of fee); isDemo=0; dedupe first leg per (botId,wallet,marketId,outcome); "
                  "clock=entry vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; "
                  "net = realizedPnl - feeUsd - feeExitUsd (stamped 557/557); unchanged from 2026-12-27"),
        "ruleset": "v83 (created 2026-12-26 02:04:43Z; unchanged 54h)",
        "filled_all": {"n": book["n"], "cost": book["cost"], "pnl": book["pnl"],
                       "roi_pct": f["roi_pct"], "ci95": f["ci95"],
                       "prev_day": {"n": 548, "cost": 6979.95, "pnl": -1026.2, "roi_pct": -14.7},
                       "delta_legs": 9, "delta_cost": 44.65, "delta_pnl": -44.64,
                       "delta_decomposition": {
                           "new_verdicts_n": 8, "new_verdicts_cost": 39.7, "new_verdicts_pnl": -39.68,
                           "new_verdicts_roi_pct": -99.96,
                           "new_verdicts_note": "all 8 stamped 12-28 13:05Z in one batch, all BANKROLL_200, "
                           "all dota2, all $4.9620, 0 winners: dota2-z10-modus, dota2-legend1-ggs, "
                           "dota2-legend1-v2, dota2-legion1-yes x2, dota2-mnsp-4p x2, dota2-modus-mnsp",
                           "late_settled_n": 1, "late_settled_cost": 4.96, "late_settled_pnl": -4.96,
                           "late_settled_note": "dota2-p-synaps verdict 12-27 12:45Z, settled 15:53Z"}},
        "fee_basis": {"stamped_legs": 557, "of_filled": 557, "fee_usd": 272.68,
                      "fee_share_of_cost_pct": 3.88, "gross": -1070.84, "net": -1343.52,
                      "net_roi_pct": -19.13, "net_ci95": [-42.4, 11.9],
                      "ex100_gross": -260.99, "ex100_fee": 161.29, "ex100_net": -422.28,
                      "ex100_net_roi_pct": -8.94},
        "filled_ex100": {"n": 534, "cost": 4724.6, "pnl": -260.99, "roi_pct": -5.5,
                         "ci95": [-24.7, 16.7],
                         "tail": {"ex_top1": -11.2, "ex_top3": -17.8, "ex_top5": -22.3, "ex_top10": -28.7}},
        "clip_100": {"n": clip100["n"], "cost": clip100["cost"], "pnl": clip100["pnl"],
                     "roi_pct": clip100["roi_pct"], "share_of_filled_loss_pct": 75.6,
                     "open_legs": 0, "forward_clock": {"filled_settled": 6, "gate": 40},
                     "last_tier_leg_days_ago": 26.1, "legs_opened_since_1212": 289,
                     "max_clip_since_1212": 20.0},
        "by_band_filled": {"0.00-0.10": {"n": 24, "roi_pct": -72.1, "ci95": [-99.9, -2.9]},
                           "0.10-0.20": {"n": 58, "roi_pct": -5.9, "ci95": [-69.6, 70.1]},
                           "0.20-0.40": {"n": 251, "roi_pct": -6.2, "ci95": [-26.8, 15.0]},
                           "0.40-0.60": {"n": 111, "roi_pct": -4.3, "ci95": [-25.6, 16.7]},
                           "0.60-0.80": {"n": 113, "roi_pct": 2.5, "ci95": [-11.2, 15.4]}},
        "verticals_filled": {
            "question": {"n": 57, "cost": 1556.43, "pnl": -784.39, "roi_pct": -50.4,
                         "win_pct": 22.8, "breakeven_win_pct": 50.2, "ex_top3_roi_pct": -63.9},
            "sports": {"n": 242, "cost": 2667.12, "pnl": 850.17, "roi_pct": 31.9,
                       "win_pct": 45.0, "breakeven_win_pct": 34.9, "ex_top3_roi_pct": -18.1},
            "esports": {"n": 212, "cost": 2342.07, "pnl": -943.24, "roi_pct": -40.3,
                        "win_pct": 33.5, "breakeven_win_pct": 50.5, "ex_top3_roi_pct": -47.5},
            "other": {"n": 46, "cost": 458.98, "pnl": -193.38, "roi_pct": -42.1,
                      "win_pct": 50.0, "breakeven_win_pct": 72.6, "ex_top3_roi_pct": -56.6}},
        "coverage_by_lane": {"BANKROLL_200": {"settled": 3680, "adjudicated": 1633, "filled": 560, "pct": 44.4},
                             "STANDARD": {"settled": 10292, "adjudicated": 0, "pct": 0.0, "day": 41}},
        "esports_dec": {"n": 139, "cost": 949.69, "pnl": -192.91, "roi_pct": -20.3,
                        "ci95": [-49.0, 13.7], "ex_top5_pct": -10.4, "n_bar": 150, "short": 11,
                        "inflow_legs_7d": 53, "eta_days": 1.5},
        "ruleset_eras_filled": {"v78": {"n": 54, "pnl": -120.91}, "v79": {"n": 1, "pnl": -20.0},
                                "v81": {"n": 2, "pnl": 5.1}, "v82": {"n": 20, "pnl": 6.26},
                                "v83": {"n": 22, "cost": 109.16, "pnl": -74.29, "roi_pct": -68.1},
                                "v78plus_pooled": {"n": 99, "cost": 569.96, "pnl": -203.84, "roi_pct": -35.76}},
        "lane_split_filled": {"main": {"n": 136, "pnl": -1181.18, "roi_pct": -31.5, "net_roi_pct": -35.97},
                              "short_ttr": {"n": 421, "pnl": 110.34, "roi_pct": 3.4, "net_pnl": 4.65,
                                            "net_roi_pct": 0.14}},
        "sub020_clock": {"since": "v81 2026-12-22 11:05:27Z", "days": 6.1, "legs": 16, "filled": 7,
                         "settled": 7, "settled_pnl": -47.13, "rate_filled_per_day": 1.14,
                         "target": 30, "eta_days": 20.2, "over_cap_post_v81": 5,
                         "over_cap_clips": [17.37, 20.0]},
        "standard_lane": {"status": "TRADING, 0% FILL-ADJUDICATED",
                          "flow_7d": {"legs": 3, "cost": 33.2}, "flow_14d": {"legs": 24, "cost": 297.81},
                          "flow_30d": {"legs": 96, "cost": 1070.95, "max_clip": 20.0},
                          "dec_settled": {"legs": 86, "pnl": -312.96, "fill_all_null": True},
                          "new_leg": {"opened": "2026-12-28 10:39Z", "marketId": "will-bitcoin-dip-to-42k-december-28-january-3-2027",
                                      "px": 0.115, "clip": 20.0, "fillStatus": None, "status": "open"},
                          "cap_scope": "v81/v83 c200BandClipCaps='0.0-0.2:5,0.20-0.40:5' is C-200-scoped",
                          "paper_sub020": {"n": 640, "cost": 7375.63, "pnl": 6295.35, "roi_pct": 85.4,
                                           "clip_ge10": {"n": 325, "cost": 4706.18, "pnl": 3706.84, "roi_pct": 78.8}},
                          "unlock": "item 2 fill adjudication, or n>=30 STANDARD sub-0.20 legs >=$10 with a fill verdict",
                          "decision": "NO CAP PROPOSED"},
        "item1_maker": {"dispatches": 854, "analysable": 318, "sell_side": 57,
                        "post_cutover": {"sell_side": 43, "analysable": 173, "pct": 24.9,
                                         "fills_per_day": 2.44, "days_to_200": 82},
                        "post_cutover_by_vertical": {"esports": "43/136", "sports": "0/26",
                                                     "other": "0/9", "question": "0/2"}},
        "lip": {"live_menu": lv.get("menu"), "above_gate": lv.get("above_gate"),
                "max_live_ceiling": lv.get("max_ceiling"),
                "measured_net_per_contract_hour": md["net_pch"],
                "counted_hours": md["counted_hours"], "programs": md["programs"],
                "gate": 0.0131, "below_gate_multiple": 184, "decision": "CLOSE"},
        "ml_observe": {"status": obs["status"], "observations": obs["observations"],
                       "distinct_markets": obs["distinct_markets"],
                       "settled_observations": obs["settled_observations"],
                       "baseline_net_roi_pct": round(obs["baseline_roi_net_pct"], 3),
                       "nominal_tests": obs["nominal_tests"], "hits": len(obs["hits"])},
        "external": {"venue": "Kalshi changelog NEW Jan 14 2027 breaking: external-api.kalshi.com stops "
                              "accepting REST GET (demo Dec 28 today); zero hits for that host in scripts/ "
                              "and src/, lip-ledger uses api.elections.kalshi.com which the entry exempts "
                              "-> non-event. Polymarket newest Dec 15.",
                     "arxiv_new": [], "github_new_repos_24h": 61,
                     "github_read_only": ["henry-NIE-FAN/longshot-lens (MIT, 2026-12-28): Polymarket crypto "
                                          "15m longshot EV model, Arbitrum Sepolia anchoring, calibration "
                                          "still collecting (target 400 clusters) -> different population, "
                                          "no fill model, no transfer",
                                          "florin-capris-trendinary/polymarket-research (no licence)"],
                     "reddit": "blocked day 11 (404 / 429 / interstitial)"},
    },
    "what_changed": (
        "Nothing in the rule layer (v83, 54h). Filled book -$44.64 on 9 esports legs, 8 of them one 13:05Z "
        "verdict batch and 8 of 8 losers. THE NEW FACT: the approved $5 sub-0.20 cap is C-200-scoped "
        "(c200BandClipCaps) and STANDARD -- 0% fill-adjudicated, day 41, still trading 3 legs/7d -- booked "
        "$20 at 0.115 on a question market today. Not proposed: STANDARD's own (necessarily unadjudicated) "
        "sub-0.20 book is +85.4% over 640 legs / $7,375.63, so capping it on C-200's fill-confirmed -72.1% "
        "would be acting on a population we cannot prove we held, in reverse. Lane B fix: my v83 cap "
        "self-check applied a C-200 rule to every lane; scoped to BANKROLL_200, STANDARD over-$5 rows printed "
        "separately. Dec esports n=139, 11 short of 150 (~1.5 d) is the only thing on the clock."
    ),
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2026-12-28; newest still Dec 15 2026, no fee/endpoint/liquidity-program change)",
        "https://docs.kalshi.com/changelog.md (read 2026-12-28; NEW Jan 14 2027 breaking: REST GET off external-api.kalshi.com, demo Dec 28; Dec 31 funding_amount 6dp and Jan 7 settlement-balance carried)",
        "https://api.elections.kalshi.com/trade-api/v2/incentive_programs (read 2026-12-28 via scripts/lip-ledger.py --fetch; 238,558 rows / 236,367 usable, live menu 7,767, 0 above gate)",
        "https://export.arxiv.org/api/query?search_query=cat:q-fin.TR (read 2026-12-28; newest submission 2026-12-24, already carried)",
        "https://github.com/henry-NIE-FAN/longshot-lens (MIT, created 2026-12-28; crypto 15m longshot EV model, calibration not claimed yet)",
        "https://api.github.com/search/repositories?q=polymarket+OR+kalshi+created:%3E2026-12-27 (61 repos, 2026-12-28)",
        "https://www.reddit.com/r/Kalshi/new/.rss (404) + old.reddit.com/r/Polymarket/new/.rss (login interstitial) + r/algotrading (429) - blocked day 11",
        "http://192.168.1.10:3013/drafts/profit-research-20261228",
    ],
    "learning": (
        "An approved scope prefix is a silent boundary: v81's cap key is c200BandClipCaps, so the $5 "
        "sub-0.20 cap never touched STANDARD, and the first sign of it was a $20 leg at 0.115 appearing in a "
        "self-check that (correctly) failed. Before extending a cap across lanes, read the OTHER lane's own "
        "number: STANDARD's sub-0.20 book is +85.4% over 640 legs, the mirror of C-200's fill-confirmed -72.1%, "
        "because one lane's figure is paper and the other's is fill-adjudicated. Same population, same band, "
        "opposite sign, and the only difference is the adjudication wall -- so the rule is not 'cap it', the "
        "rule is item 2. Second: on a live book the artifact and the DB drift within minutes; a run that reads "
        "profit-path.json written 10 minutes earlier failed 5 identity checks that a back-to-back re-run closed."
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
