#!/usr/bin/env python3
"""Append 2026-12-31's entry to data/profit-research-ledger.jsonl (idempotent).

Artifact-derived fields (filled_all, verticals_filled, coverage_by_lane, clip_100, lip,
ml_observe) come from data/profit-path.json / data/lip-ledger.json / data/ml/observe-report.json.
Fields the artifacts do not carry (delta identity, fee/net block, per-lane net CI, sub-0.20 clock,
item 1 shadow, the Jan-1 LIP daily-payout read) are quoted from
scripts/profit-research-20261231.py (21/21 PASS) and scripts/lip-jan1-daily-payout.py (5/5 PASS).
Nothing here is hand-computed.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-31'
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
    "entry": 44,
    "headline": (
        "No RuleSet change (v83, 122h): filled book -$13.26 on 4 legs (4 new verdicts, 0 esports: "
        "will-bitcoin-reach-50k-december -4.96 px0.3054 main, epl-mun-sun -4.96, nhl-buf-fla-spread "
        "+6.58 px0.6013, nba-hou-gsw -9.92 px0.7213), 576 legs / $7,138.73 / -$1,103.47 / -15.50% "
        "CI [-39.9,+14.3] (prev 572 / -$1,090.21 / -15.30%); net of stamped fee ($276.17 = 3.87% of "
        "cost) -$1,379.64 / -19.33% CI [-43.9,+10.2], ex-$100 -9.47%; ex-$100 gross 553 / -$293.62 / "
        "-6.10% CI [-23.5,+15.3] ex-top5 -22.4%; $100 clip 23 / -$809.85 / -35.2% = 73.4% of the gross "
        "loss, 0 open, 6/40, last tier leg 29.1 d ago; question 59 -50.7% CI [-73.5,-17.9], sports 247 "
        "+31.7% ex-top3 -19.1% CI [-42.3,+8.8], esports 224 -40.4% CI [-59.3,-15.0], other 46 -42.1%; "
        "STANDARD adjudication 0/10,292 = 0.0% DAY 44 (still trading, 3 legs/7d $33.20, Dec -$312.96 on "
        "86 legs all fillStatus null); v83 era 41 filled / $223.29 / -$106.92 (-47.9%), v78+ pooled 118 / "
        "-34.57%; lanes main -31.3% gross / -35.78% NET, short_ttr +2.2% gross / -1.03% NET (fee $108.78 "
        "= 3.2% of cost) -- still no net-positive cell; sub-0.20 clock 9/30 filled since v81 (8 settled "
        "-$52.09), 0.99/day -> 21.3 d; item 1 post-cutover 47/194 = 24.2%, 2.28/day -> 88 d (esports "
        "46/145, question 1/5, sports 0/34); item 4 observe 13,570 / 3,883 / 0 of 15 NOT ESTABLISHED; "
        "item 5 LIP still CLOSE -- live menu DOUBLED to 12,259 with 0 above gate and the ceiling DROPPED "
        "to 0.007385 (1.77x below), measured net 0.0000671 (195x below); THE DAY'S ONE NEW EXTERNAL FACT: "
        "Kalshi changelog Jan 1 2027 splits liquidity payouts into equal 24h pools for programs starting "
        "on/after Jan 1 -- priced, ceiling-neutral (ratio 1.000000), 5,365 such live programs all with max "
        "ceiling 0.002979 (4.4x below gate), 0 above gate -> NON-EVENT for the gate, a payout-TIMING "
        "change only; Polymarket changelog unchanged (newest Dec 15); arXiv no new q-fin.TR since 12-29; "
        "GitHub Dera219/loblint (MIT) raises a tape-integrity question our recorder cannot answer (no "
        "seq/epoch in data/l2-events) -- bias direction is conservative; Reddit 403 day 14; 3 Lane A "
        "proposals pending (raised 07:47 CST by the 07:40 review), dota2 block approved 24.3h unapplied "
        "with 0 dota2 legs opened in that window"
    ),
    "numbers": {
        "basis": "cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) "
                 "TR-15 OR (GROSS of fee); isDemo=0; dedupe first leg per (botId,walletAddress,marketId,"
                 "outcome); clock=entry vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; "
                 "net = realizedPnl - feeUsd - feeExitUsd (stamped 576/576); unchanged from 2026-12-30",
        "ruleset": "v83 (created 2026-12-26 02:04:43Z; unchanged ~122h); c200Blacklist 12 entries, NO dota2",
        "filled_all": {
            "n": f['n'], "cost": book['cost'], "pnl": book['pnl'], "roi_pct": f['roi_pct'],
            "ci95": f['ci95'],
            "prev_day": {"n": 572, "cost": 7108.96, "pnl": -1090.21, "roi_pct": -15.3},
            "delta_legs": 4, "delta_cost": 29.77, "delta_pnl": -13.26,
            "delta_decomposition": {
                "new_verdicts_n": 4, "new_verdicts_cost": 29.77, "new_verdicts_pnl": -13.26,
                "new_verdicts_roi_pct": -44.54,
                "new_verdicts_note": "BANKROLL_200 only, 0 esports: 16:11Z will-bitcoin-reach-50k-december "
                                     "$4.96 px 0.3054 -$4.96 (main, question); 18:14Z epl-mun-sun $4.96 "
                                     "px 0.3704 -$4.96; 20:16Z nhl-buf-fla-spread-home-1pt $9.92 px 0.6013 "
                                     "+$6.58; 22:19Z nba-hou-gsw $9.92 px 0.7213 -$9.92 (all short_ttr except the first)",
                "late_settled_n": 0, "late_settled_cost": 0.0, "late_settled_pnl": 0.0,
                "delta_lane_split": {"new": {"main": 1, "short_ttr": 3}, "late": {}},
                "winners": 2, "losers": 2,
            },
        },
        "fee_basis": {
            "stamped_legs": 576, "of_filled": 576, "fee_usd": 276.17,
            "fee_share_of_cost_pct": 3.87, "gross": -1103.47,
            "net": -1379.64, "net_roi_pct": -19.33, "net_ci95": [-43.9, 10.2],
            "ex100_gross": -293.62, "ex100_fee": 164.78, "ex100_net": -458.40,
            "ex100_net_roi_pct": -9.47,
        },
        "filled_ex100": {
            "n": ex100['n'], "cost": tail['ex_top0']['cost'], "pnl": tail['ex_top0']['pnl'],
            "roi_pct": ex100['roi_pct'], "ci95": ex100['ci95'],
            "tail": {"ex_top1": tail['ex_top1']['roi_pct'], "ex_top3": tail['ex_top3']['roi_pct'],
                     "ex_top5": tail['ex_top5']['roi_pct'], "ex_top10": tail['ex_top10']['roi_pct']},
        },
        "clip_100": {
            "n": clip100['n'], "cost": clip100['cost'], "pnl": clip100['pnl'],
            "roi_pct": clip100['roi_pct'],
            "share_of_filled_loss_pct": round(100.0 * clip100['pnl'] / book['pnl'], 1),
            "open_legs": 0,
            "forward_clock": {"filled_settled": clock['filled_settled'], "gate": 40},
            "last_tier_leg_days_ago": 29.1, "legs_opened_since_1212": 324, "max_clip_since_1212": 20.0,
            "legs_ge_10_since_1212": 40,
        },
        "by_band_filled": [
            {"band": r['band'], "n": r['n'], "roi_pct": r['roi_pct'], "ci95": r['ci95'],
             "ex_top3_roi_pct": r.get('ex_top3_roi_pct')} for r in pp['filled_by_band_ci']],
        "verticals_filled": {k: {"n": vert[k]['n'], "cost": vert[k]['cost'], "pnl": vert[k]['pnl'],
                                 "roi_pct": vert[k]['roi_pct'], "win_pct": vert[k]['win_pct'],
                                 "breakeven_win_pct": vert[k]['breakeven_win_pct'],
                                 "ex_top3_roi_pct": vert[k].get('ex_top3_roi_pct')}
                             for k in ('question', 'sports', 'esports', 'other')},
        "coverage_by_lane": {
            "BANKROLL_200": {"settled": cov['BANKROLL_200']['n'], "adjudicated": cov['BANKROLL_200']['adj'],
                             "filled": 579, "pct": cov['BANKROLL_200']['coverage_pct']},
            "STANDARD": {"settled": cov['STANDARD']['n'], "adjudicated": cov['STANDARD']['adj'],
                         "pct": cov['STANDARD']['coverage_pct'], "day": 44},
        },
        "ruleset_eras_filled": {
            "v78": {"n": 54, "pnl": -120.91}, "v79": {"n": 1, "pnl": -20.0},
            "v81": {"n": 2, "pnl": 5.1}, "v82": {"n": 20, "pnl": 6.26},
            "v83": {"n": 41, "cost": 223.29, "pnl": -106.92, "roi_pct": -47.9},
            "v78plus_pooled": {"n": 118, "cost": 684.09, "pnl": -236.47, "roi_pct": -34.57},
        },
        "lane_split_filled": {
            "main": {"n": 138, "cost": 3757.78, "pnl": -1177.33, "roi_pct": -31.3,
                     "ci95": [-69.2, 17.6], "fee_usd": 167.39, "net_pnl": -1344.72,
                     "net_roi_pct": -35.78, "net_ci95": [-73.5, 13.2]},
            "short_ttr": {"n": 438, "cost": 3380.95, "pnl": 73.86, "roi_pct": 2.2,
                          "ci95": [-20.5, 30.5], "fee_usd": 108.78, "fee_share_of_cost_pct": 3.2,
                          "net_pnl": -34.92, "net_roi_pct": -1.03, "net_ci95": [-23.7, 27.3]},
            "note": "no cell in the filled book is net-positive",
        },
        "sub020_clock": {
            "since": "v81 2026-12-22 11:05:27Z", "days": 9.1, "legs": 20, "filled": 9, "settled": 8,
            "settled_cost": 52.10, "settled_pnl": -52.09, "rate_filled_per_day": 0.99,
            "target": 30, "eta_days": 21.3, "over_cap_post_v81": 5,
            "over_cap_detail": "4 closed pre-v83 BANKROLL_200 rows at $17.37 (3 unfilled, 1 filled -$17.37) "
                               "+ 1 STANDARD open leg at $20 px 0.115 (c200BandClipCaps is C-200-scoped); "
                               "0 post-v83",
            "v83_era_sub020_clips": [4.205, 4.962],
        },
        "standard_lane": {
            "status": "TRADING, 0% FILL-ADJUDICATED", "day": 44,
            "flow_7d": {"legs": 3, "cost": 33.20}, "flow_14d": {"legs": 15, "cost": 166.21},
            "flow_30d": {"legs": 84, "cost": 954.90, "max_clip": 20.0},
            "dec_pnl": {"legs": 86, "pnl": -312.96, "fill_all_null": True},
            "cap_scope": "v81/v83 c200BandClipCaps is C-200-scoped",
        },
        "item1_maker": {
            "dispatches": 889, "tape_silent": 550, "analysable": 339, "sell_side": 61,
            "post_cutover": {"sell_side": 47, "analysable": 194, "pct": 24.2,
                             "fills_per_day": 2.28, "days_to_200": 88},
            "post_cutover_by_vertical": {"esports": "46/145", "sports": "0/34", "other": "0/10",
                                         "question": "1/5"},
            "tape_integrity_note": "data/l2-events rows carry ts + price_change only (no seq/epoch/hash), "
                                   "so a dropped message is indistinguishable from a quiet market; a lost "
                                   "print can only REMOVE a touch the probe would count -> the reach rate "
                                   "is an undercount if gaps exist (bias is conservative)",
        },
        "lip": {
            "fetched_at": lip['feed'].get('fetched_at'),
            "live_menu": lv.get('menu'), "above_gate": lv.get('above_gate'),
            "max_live_ceiling": lv.get('max_ceiling'),
            "measured_net_per_contract_hour": md['net_pch'], "counted_hours": md['counted_hours'],
            "programs": md['programs'], "gate": 0.0131,
            "below_gate_multiple": round(0.0131 / md['net_pch']), "decision": "CLOSE",
            "feed_rows": lip['feed']['rows'], "feed_usable": lip['feed']['usable'],
            "jan1_daily_rule": {"live_programs_starting_ge_2027_01_01": 5365,
                                "their_max_ceiling": 0.002979, "their_p99_ceiling": 0.002083,
                                "above_gate": 0,
                                "ceiling_identity_ratio": 1.0,
                                "verdict": "ceiling-neutral (same pool, same clock) -> non-event for the gate"},
        },
        "ml_observe": {
            "status": obs['status'], "observations": obs['observations'],
            "distinct_markets": obs['distinct_markets'], "settled_observations": obs['settled_observations'],
            "baseline_net_roi_pct": obs['baseline_roi_net_pct'], "nominal_tests": obs['nominal_tests'],
            "hits": len(obs['hits']),
        },
        "open_proposals": {
            "pending": 3,
            "ids": ["apr-rec-af98b2905218 (WITHDRAW the 12-07 pay-the-offer approval, Lane A, raised 07:47 CST)",
                    "apr-rec-ec9e76432ced (PRE-REGISTER the 0.6-0.8 ex-dota2 cell as the only size candidate, Lane A, 07:47 CST)",
                    "apr-rec-23cd5e4d1c33 (PRICE the copyScore floor minCopyScore 80, Lane R, 07:47 CST)"],
            "approved_unapplied": "apr-rec-5c588ce338eb dota2 class block approved 2026-12-30 13:49Z, unapplied "
                                  "24.3 h, 0 dota2 legs opened in that window (no measurable cost of the delay yet)",
        },
        "external": {
            "polymarket": "read 12-31: newest entry still Dec 15 2026 (positions metadata); no new entry, "
                          "no fee/endpoint/liquidity-program change",
            "kalshi": "read 12-31: THREE new entries since 12-30 -- (1) Jan 1 2027: liquidity programs "
                      "starting on/after Jan 1 are scored and paid per 24h, period_reward split into equal "
                      "daily pools, $0.01/user/day minimum (priced: ceiling-neutral, 5,365 live programs, "
                      "max ceiling 0.002979); (2) Jan 7 2027: margin intra_exchange_instance_transfer + "
                      "settlement-balance _fp semantics; (3) Dec 31: MarginCorporateAction enum removal, "
                      "margin corporate_actions window 7d->30d, margin funding_amount 6dp. All three are "
                      "Margin/mechanics; zero /margin paths in scripts/ or src/ -> non-events. Jan 14 REST-GET "
                      "move carried (shared host exempt).",
            "arxiv_new": [],
            "arxiv_note": "no new q-fin.TR since 12-29; newest two (2612.47039 TickSSM 4, 2612.46032 "
                          "PropAMMs) were read 12-30 and recorded no-transfer",
            "github_read_only": [
                "Dera219/loblint (MIT, 12-31): L2/L3 tape verifier + 'passive phantom-fill estimator', "
                "explicitly handles Polymarket CLOB JSONL; raises the question our recorder cannot answer "
                "(no seq/epoch stored) -> no transfer as code, one conservative note on item 1",
                "AGilarde12/kalshi-calibration (no licence, 12-30): 4,136 settled Kalshi markets from 1,049 "
                "events; sub-10c contracts lost 69% after fees (CI 54-81%); 26 paper trades -4.7% -> "
                "corroborates (does not evidence) our sub-0.10 filled band at -72.1%, n=24",
                "jorgealves96/polymarket-order-book-python (no licence, 12-31): replays 12 five-minute BTC "
                "up/down markets, measures 1s snapshot gaps -> 5m crypto markets are not our population",
            ],
            "reddit": "403 on r/Polymarket and r/Kalshi .rss day 14 - blocked, community change detection none",
            "github_new_repos_created_gt_1229": 54,
        },
    },
    "what_changed": [
        "filled book +4 legs / +$29.77 cost / -$13.26 pnl, all BANKROLL_200, 0 esports, 2 winners 2 losers",
        "net basis refreshed: fee $276.17 (3.87% of cost), net -$1,379.64 (-19.33%) CI [-43.9,+10.2]; "
        "ex-$100 net -9.47%",
        "STANDARD adjudication still 0/10,292 = day 44, still trading (3 legs/7d, Dec -$312.96 on 86 legs)",
        "sub-0.20 clock 8/30 -> 9/30 filled since v81 (8 settled -$52.09), 21.3 d to the bar",
        "v83 era 37 -> 41 filled legs, -$106.92 (-47.9%); v78+ pooled 118 / -34.57%",
        "LIP live menu 7,664 -> 12,259 (the Jan-1 upcoming programs posted), 0 above gate, max ceiling "
        "0.010729 -> 0.007385, measured net 0.0000671 = 195x below gate, CLOSE stands",
        "Kalshi changelog Jan 1 2027 LIP daily-payout split: priced and ceiling-neutral, 5,365 live programs "
        "affected, max ceiling 0.002979 (4.4x below gate)",
        "item 1 post-cutover 46/190 -> 47/194 (24.2%), 2.28 fills/day -> 88 d",
        "item 4 observe 13,518 -> 13,570 obs / 3,883 markets, 0 of 15",
        "3 Lane A proposals pending (07:47 CST); dota2 block approved 24.3 h unapplied, 0 dota2 legs since",
    ],
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2026-12-31; newest still Dec 15 2026)",
        "https://docs.kalshi.com/changelog.md (read 2026-12-31; NEW Jan 1 2027 liquidity daily-scoring rule, "
        "Jan 7 2027 margin transfer/balance entries, Dec 31 2026 margin entries)",
        "https://api.elections.kalshi.com/trade-api/v2/incentive_programs (read 2026-12-31T14:25:12Z via "
        "scripts/lip-ledger.py --fetch: 243,378 rows / 241,177 usable, live menu 12,259, 0 above gate)",
        "https://api.github.com/search/repositories?q=polymarket+OR+kalshi+created:%3E2026-12-29 (54 repos, 2026-12-31)",
        "https://github.com/Dera219/loblint",
        "https://github.com/AGilarde12/kalshi-calibration",
        "https://export.arxiv.org/api/query?search_query=cat:q-fin.TR (read 2026-12-31; newest 2026-12-29, no new)",
        "https://www.reddit.com/r/Polymarket/new/.rss (403) - blocked day 14",
        "http://192.168.1.10:3013/drafts/profit-research-20261231",
    ],
    "learning": (
        "A venue changelog entry can be a real change and still be a non-event, and each one has to be "
        "priced rather than dismissed: Kalshi's Jan 1 rule changes WHEN a liquidity program pays (daily "
        "24h pools, $0.01/day/user floor) without changing the total pool, so the ceiling is invariant by "
        "arithmetic (same pool / same clock, ratio 1.000000) and 0 of the 5,365 newly covered programs "
        "clear the gate anyway (max 0.002979, 4.4x below). The lesson is the shape of the check: a mechanic "
        "change that does not move the quantity the decision depends on does not reopen a CLOSED item, and "
        "the cheapest way to show that is an identity check plus the population's own ceiling, not prose. "
        "Second: our own instrument's failure modes matter as much as the market's -- the tape the item-1 "
        "shadow reads carries no sequence numbers, so 'no print in 60s' cannot be distinguished from 'the "
        "feed dropped it' by looking at the data, but the direction of the error is knowable from the "
        "construction (a lost print only removes a touch, never invents one), and that is the difference "
        "between a conservative underestimate and a fabricated edge. Third: the sibling 07:40 review put "
        "three Lane A asks on the approvals page and the measurement first pass agrees with its framing -- "
        "the binding constraint is flow in the only positive cell, not sizing, gates, or capital."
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
