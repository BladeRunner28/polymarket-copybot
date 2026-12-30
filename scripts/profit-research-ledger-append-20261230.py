#!/usr/bin/env python3
"""Append 2026-12-30's entry to data/profit-research-ledger.jsonl (idempotent).

Artifact-derived fields (filled_all, verticals_filled, coverage_by_lane, clip_100, esports_dec,
lip, ml_observe) come from data/profit-path.json / data/lip-ledger.json / data/ml/observe-report.json.
Fields the artifacts do not carry (delta identity, fee/net block, per-lane net CI, sub-0.20 clock,
item 1 shadow, the pre-registered verdict) are quoted from scripts/profit-research-20261230.py
(25/25 PASS) output. Nothing here is hand-computed.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-30'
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
    "entry": 43,
    "headline": (
        "No RuleSet change: filled book +$18.68 on 6 legs (5 new verdicts +$23.64, 3 winners: "
        "dota2-yes-z10-game1 +$11.02, dota2-yes-z10-game4 +$13.73, cfb-okst-clmsn +$8.81, two dota2 -$4.96; "
        "plus 1 late-settled -$4.96), 572 legs / $7,108.96 / -$1,090.21 / -15.30% CI [-39.1,+14.7] "
        "(prev 566 / -$1,108.89 / -15.20%); net of stamped fee ($275.43 = 3.88% of cost) -$1,365.64 / "
        "-19.21% CI [-43.1,+10.9], ex-$100 -9.24%; ex-$100 gross 549 / -$280.36 / -5.80% CI [-24.2,+14.6] "
        "ex-top5 -22.3%; $100 clip 23 / -$809.85 / -35.2% = 74.3% of the gross filled loss, 0 open, 6/40, "
        "last tier leg 28.1 d ago (317 legs opened since 12-12, max clip $20); question 58 -50.6% "
        "CI [-73.2,-17.4], sports 244 +32.3% ex-top3 -19.0% CI [-41.1,+11.0], esports 224 -40.4% "
        "CI [-59.3,-15.0], other 46 -42.1%; STANDARD adjudication 0/10,292 = 0.0% day 43; sub-0.20 clock "
        "8/30 filled since v81 (8 settled -$52.09) 0.98/day -> 22.4 d; v83 era 37 filled / $193.52 / "
        "-$93.66 (-48.4%), v78+ pooled 114 / -$223.21 / -34.11%; lanes: main 137 -31.2% gross / -35.69% "
        "NET CI [-73.6,+13.2], short_ttr 435 +2.4% gross / -0.78% NET CI [-23.7,+26.0] (fee $108.28 = "
        "3.2% of its cost) -- no net-positive cell; THE DAY'S EVENT, a clock resolving to NO: Dec esports "
        "hit its pre-registered n>=150 bar at n=151, -22.0% CI [-50.1,+10.4] ex-top5 -12.9%, and the "
        "clause reads 'refuted by that cell staying CI-non-negative at n>=150' -> CI spans zero, cell "
        "treated as noise, NO vintage-conditioned gate and NO new pre-registration; the esports re-open "
        "is spent. Item 1 post-cutover 46/190 = 24.2% (esports 46/145, sports 0/32, other 0/10, question "
        "0/3) 2.47/day -> 81 d; item 4 observe 13,518 obs / 3,872 markets / 0 of 15 NOT ESTABLISHED; "
        "item 5 LIP live menu 7,664, 0 above gate, measured 0.0000687 (191x below), CLOSE; external: "
        "Polymarket newest still Dec 15 (no change), Kalshi ONE new Dec 31 Margin entry (corporate_actions "
        "halts_trading; zero /margin paths in scripts/ and src/ -> non-event), arXiv 2612.47039 TickSSM 4 "
        "(LOB forecasting, 10-level L2, equities/futures) + 2612.46032 PropAMMs (AMM split-route sandwich) "
        "neither transfers, 51 new GitHub repos (arb calculator, no licence) no transfer, Reddit blocked day 13"
    ),
    "numbers": {
        "basis": "cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) "
                 "TR-15 OR (GROSS of fee); isDemo=0; dedupe first leg per (botId,walletAddress,marketId,"
                 "outcome); clock=entry vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; "
                 "net = realizedPnl - feeUsd - feeExitUsd (stamped 572/572); unchanged from 2026-12-29",
        "ruleset": "v83 (created 2026-12-26 02:04:43Z; unchanged 102h)",
        "filled_all": {
            "n": f['n'], "cost": book['cost'], "pnl": book['pnl'], "roi_pct": f['roi_pct'],
            "ci95": f['ci95'],
            "prev_day": {"n": 566, "cost": 7079.19, "pnl": -1108.89, "roi_pct": -15.7},
            "delta_legs": 6, "delta_cost": 29.77, "delta_pnl": 18.68,
            "delta_decomposition": {
                "new_verdicts_n": 5, "new_verdicts_cost": 24.81, "new_verdicts_pnl": 23.64,
                "new_verdicts_roi_pct": 95.28,
                "new_verdicts_note": "all BANKROLL_200 at $4.9620: 17:37Z dota2-yes-z10 -4.96 (px 0.1333) "
                                     "+ dota2-yes-z10-game1 +11.02 (px 0.3104); 19:40Z dota2-yes-z10-game3 "
                                     "-4.96 (px 0.2704) + cfb-okst-clmsn +8.81 (px 0.3604, main); "
                                     "21:43Z dota2-yes-z10-game4 +13.73 (px 0.2654)",
                "late_settled_n": 1, "late_settled_cost": 4.96, "late_settled_pnl": -4.96,
                "late_settled_note": "dota2-z10-legend1 (verdict 12-29 07:20Z, settled 16:41Z)",
                "delta_lane_split": {"new": {"short_ttr": 4, "main": 1}, "late": {"short_ttr": 1}},
                "winners": 3, "losers": 2,
            },
        },
        "fee_basis": {
            "stamped_legs": 572, "of_filled": 572, "fee_usd": 275.43,
            "fee_share_of_cost_pct": 3.88, "gross": -1090.21,
            "net": -1365.64, "net_roi_pct": -19.21, "net_ci95": [-43.1, 10.9],
            "ex100_gross": -280.36, "ex100_fee": 164.04, "ex100_net": -444.40,
            "ex100_net_roi_pct": -9.24,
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
            "last_tier_leg_days_ago": 28.1, "legs_opened_since_1212": 317, "max_clip_since_1212": 20.0,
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
                             "filled": 575, "pct": cov['BANKROLL_200']['coverage_pct']},
            "STANDARD": {"settled": cov['STANDARD']['n'], "adjudicated": cov['STANDARD']['adj'],
                         "pct": cov['STANDARD']['coverage_pct'], "day": 43},
        },
        "esports_dec": {
            "n": 151, "cost": 1014.20, "pnl": -222.72, "roi_pct": -22.0, "ci95": [-50.1, 10.4],
            "ex_top5_pct": -12.9, "n_bar": 150, "bar_met": True,
            "prereg_verdict": "REFUTED by its own clause (CI spans zero at n>=150): no vintage-conditioned "
                              "gate, no new pre-registration; the esports re-open is spent",
            "vintages": {"2026-10": {"n": 30, "roi_pct": -44.0},
                         "2026-11": {"n": 37, "roi_pct": -64.0, "ci95": [-86.6, -27.5]}},
        },
        "ruleset_eras_filled": {
            "v78": {"n": 54, "pnl": -120.91}, "v79": {"n": 1, "pnl": -20.0},
            "v81": {"n": 2, "pnl": 5.1}, "v82": {"n": 20, "pnl": 6.26},
            "v83": {"n": 37, "cost": 193.52, "pnl": -93.66, "roi_pct": -48.4},
            "v78plus_pooled": {"n": 114, "cost": 654.32, "pnl": -223.21, "roi_pct": -34.11},
        },
        "lane_split_filled": {
            "main": {"n": 137, "cost": 3752.82, "pnl": -1172.37, "roi_pct": -31.2,
                     "ci95": [-69.1, 17.5], "fee_usd": 167.15, "net_pnl": -1339.52,
                     "net_roi_pct": -35.69, "net_ci95": [-73.6, 13.2]},
            "short_ttr": {"n": 435, "cost": 3356.14, "pnl": 82.16, "roi_pct": 2.4,
                          "ci95": [-20.6, 29.4], "fee_usd": 108.28, "fee_share_of_cost_pct": 3.2,
                          "net_pnl": -26.12, "net_roi_pct": -0.78, "net_ci95": [-23.7, 26.0]},
            "note": "no cell in the filled book is net-positive",
        },
        "sub020_clock": {
            "since": "v81 2026-12-22 11:05:27Z", "days": 8.1, "legs": 18, "filled": 8, "settled": 8,
            "settled_cost": 52.10, "settled_pnl": -52.09, "rate_filled_per_day": 0.98,
            "target": 30, "eta_days": 22.4, "over_cap_post_v81": 5, "over_cap_clips": [17.37, 20.0],
            "pending_proposal": "apr-rec-a508a94ef4e7 would re-base this bar to non-dota2 legs",
        },
        "standard_lane": {
            "status": "TRADING, 0% FILL-ADJUDICATED", "day": 43,
            "flow_7d": {"legs": 3, "cost": 33.20}, "flow_30d": {"legs": 87, "cost": 981.90,
                                                                "max_clip": 20.0},
            "dec_settled": {"legs": 86, "pnl": -312.96, "fill_all_null": True},
            "open_sub020_leg": {"opened": "2026-12-28 10:39Z",
                                "marketId": "will-bitcoin-dip-to-42k-december-28-january-3-2027",
                                "px": 0.115, "clip": 20.0, "fillStatus": None, "status": "open"},
            "cap_scope": "v81/v83 c200BandClipCaps is C-200-scoped",
            "decision": "NO CAP PROPOSED",
        },
        "item1_maker": {
            "dispatches": 882, "tape_silent": 547, "analysable": 335, "sell_side": 60,
            "post_cutover": {"sell_side": 46, "analysable": 190, "pct": 24.2,
                             "fills_per_day": 2.47, "days_to_200": 81},
            "post_cutover_by_vertical": {"esports": "46/145", "sports": "0/32", "other": "0/10",
                                         "question": "0/3"},
        },
        "lip": {
            "live_menu": lv.get('menu'), "above_gate": lv.get('above_gate'),
            "max_live_ceiling": lv.get('max_ceiling'),
            "measured_net_per_contract_hour": md['net_pch'], "counted_hours": md['counted_hours'],
            "programs": md['programs'], "gate": 0.0131,
            "below_gate_multiple": round(0.0131 / md['net_pch']), "decision": "CLOSE",
            "feed_rows": lip['feed']['rows'], "feed_usable": lip['feed']['usable'],
        },
        "ml_observe": {
            "status": obs['status'], "observations": obs['observations'],
            "distinct_markets": obs['distinct_markets'], "settled_observations": obs['settled_observations'],
            "baseline_net_roi_pct": obs['baseline_roi_net_pct'], "nominal_tests": obs['nominal_tests'],
            "hits": len(obs['hits']),
        },
        "open_proposals": {
            "pending": 2,
            "ids": ["apr-rec-5c588ce338eb (apply the dota2 class block, Lane A)",
                    "apr-rec-a508a94ef4e7 (re-base the sub-0.20 30-leg bar to non-dota2, Lane A)"],
        },
        "external": {
            "polymarket": "read 12-30: newest still Dec 15 (positions metadata); no new entry, no fee/"
                          "endpoint/liquidity-program change",
            "kalshi": "read 12-30: ONE new Dec 31 Margin entry (GET /margin/corporate_actions adds "
                      "halts_trading + halt_time/reopen_time + cash.adjust_mark_price to cash/split terms); "
                      "zero /margin paths in scripts/ and src/, all Kalshi calls on api.elections.kalshi.com "
                      "-> non-event. Jan 14 2027 REST-GET breaking move carried, shared host exempt.",
            "arxiv_new": [
                "2612.47039 TickSSM 4 (2026-12-29): 10-level L2 + book-delta SSM for LOB microstructure, "
                "equities/CME-style assets; no prediction-market population, no fill model on our venue -> no transfer",
                "2612.46032 PropAMMs (2026-12-29): split-route slippage/sandwich against stale AMM quotes; "
                "onchain AMM mechanism, not a CLOB, no router here -> no transfer",
            ],
            "github_new_repos_48h": 51,
            "github_read_only": [
                "dmitrikras/poly-view (MIT, 12-30): Polymarket wallet analytics/leaderboard UI, no strategy claim",
                "rivusglobal/agent-trading (NOASSERTION, 12-29): multi-venue bot framework w/ Polymarket adapter, read-only idea",
                "Akbar-Anvarkhujaev/kalshi-polymarket-arbitrage-calculator (no licence, 12-30): cross-venue gap-after-fees calculator; arb line measured to $154.76 capacity 12-20 and gaps are sub-cost -> no transfer",
            ],
            "reddit": "blocked day 13 (404 r/Polymarket, 429 r/Kalshi + r/algotrading)",
        },
    },
    "what_changed": [
        "filled book +6 legs / +$29.77 cost / +$18.68 pnl (first positive day in a week; 5 new verdicts "
        "with 3 winners, +1 late-settled)",
        "net basis refreshed: fee $275.43, net -$1,365.64 (-19.21%) CI [-43.1,+10.9]; ex-$100 net -9.24%",
        "THE EVENT: Dec esports reached n=151 >= 150 and its pre-registered clause REFUTED it -- CI "
        "[-50.1,+10.4] spans zero, ex-top5 -12.9%; no vintage-conditioned gate, no new pre-registration",
        "short_ttr gross +2.4% / net -0.78%; main net -35.69% -- still no net-positive cell",
        "sub-0.20 clock 7/30 -> 8/30 filled since v81 (8 settled -$52.09), 22.4 days to the bar",
        "v83 era 31 -> 37 filled legs, -$93.66 (-48.4%); v78+ pooled 114 / -34.11%",
        "LIP live menu 8,082 -> 7,664, still 0 above gate, measured 191x below",
        "item 1 post-cutover 44/181 -> 46/190 (24.2%), 2.47 fills/day -> 81 d",
        "Kalshi changelog: one new Dec 31 Margin entry, non-event; Polymarket unchanged (newest Dec 15)",
        "two arXiv q-fin.TR papers and 51 GitHub repos, none transfers; Reddit blocked day 13",
    ],
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2026-12-30; newest still Dec 15 2026)",
        "https://docs.kalshi.com/changelog.md (read 2026-12-30; ONE new Dec 31 Margin entry: corporate_actions halts_trading)",
        "https://api.elections.kalshi.com/trade-api/v2/incentive_programs (read 2026-12-30 via scripts/lip-ledger.py --fetch; 238,640 rows / 236,445 usable, live menu 7,664, 0 above gate)",
        "https://arxiv.org/abs/2612.47039 (2026-12-29 TickSSM 4)",
        "https://arxiv.org/abs/2612.46032 (2026-12-29 PropAMMs)",
        "https://api.github.com/search/repositories?q=polymarket+OR+kalshi+created:%3E2026-12-28 (51 repos, 2026-12-30)",
        "https://www.reddit.com/r/Polymarket/new/.rss (404) + r/Kalshi / r/algotrading (429) - blocked day 13",
        "http://192.168.1.10:3013/drafts/profit-research-20261230",
    ],
    "learning": (
        "A pre-registered bar can fire and still end the question -- and the discipline is to write the "
        "refutation down rather than the gate. The Dec esports cell reached n=151 with a point estimate of "
        "-22.0%, and a reader looking only at the point estimate would have proposed an esports inflow gate; "
        "the interval it was registered against is 60pp wide ([−50.1,+10.4]), so the clause it carried says "
        "noise and the cell is spent. A 150-leg bar was set when the reader believed 150 legs would resolve "
        "a cell whose per-leg ROI has a ~30pp standard error -- the lesson is about bar sizing: a filled-leg "
        "count bar must be set from the cell's own dispersion, or a 'resolved' cell still cannot be called. "
        "Second: the whole day's price action was +$18.68 on six $4.96 legs, three of them winners -- a "
        "positive day that changes nothing, and the composition (all dota2/BANKROLL_200 tail fills) is again "
        "the only evidence in it."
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
