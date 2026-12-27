#!/usr/bin/env python3
"""Append 2026-12-27's entry to data/profit-research-ledger.jsonl (idempotent).

Reads data/profit-path.json + data/lip-ledger.json + data/ml/observe-report.json for the
numbers so nothing is hand-copied, then appends one JSON line. If an entry for TODAY already
exists it is replaced (reruns are safe). Prints a summary.

Derived figures the artifacts do not carry (ruleSet eras, the delta identity, the v83 sub-0.20
clip check, the 14-day flow-concentration panel, the $100-tier dispatch census) come from
scripts/profit-research-20261227.py and are quoted from its printed output.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-27'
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
    "entry": 40,
    "headline": (
        "No RuleSet change: filled book -$24.69 on 12 legs (8 new verdicts 12-26 16:29Z-12-27 12:45Z -$19.87, "
        "all esports at $4.96; 4 late-settled -$4.82), 548 legs / $6,979.95 / -$1,026.20 / -14.70% "
        "CI [-39.8,+17.5] (prev 536 / -$1,001.51 / -14.50%); net of stamped fee ($271.13 = 3.88% of cost) "
        "-$1,297.33 / -18.59% CI [-43.7,+13.5], ex-$100 -8.04%; v83 unchanged 26h, v83 era 13 filled / $64.51 / "
        "-$29.65 (-46.0%), 0 over-cap; standing cells unchanged: $100 clip 23 legs -$809.85 -35.2% = 78.9% of the "
        "gross filled loss, 6/40 forward, 0 open, last tier leg 25.1 d ago (278 legs opened since 12-12, max clip $20), "
        "question 57 -50.4% CI [-73.0,-18.0] unchanged 14d, sports 242 +31.9% ex-top3 -19.7%, esports 203 -39.1% "
        "CI [-58.3,-13.1], STANDARD 0/10,291 = 0.0% day 40; sub-0.20 read clock 7/30 FILLED since v81 (6 settled "
        "-$42.17) = 1.37 filled/day -> ~16.8 days; THE DAY'S NEW MEASUREMENT: flow concentration -- B200 7d esports "
        "share 75.3% (73/97) vs 30d 31.2% vs 14d 63.3%, i.e. 4 legs in 5 into the only CI-negative vertical, and NO "
        "cap is proposed because the pre-registered 7d-share gate was priced and REFUTED on 12-21 (blocks 233 started / "
        "50 filled at +$41.36, book -14.3% -> -15.7%): the loss is the Oct+Nov vintage (Nov -64.0% CI [-86.6,-27.5]) "
        "while Dec is -16.4% CI [-47.9,+19.8] ex-top5 -5.4% at n=130 = 20 short of n>=150 (~2.5 d at 8.0 filled/day); "
        "LIP 0 of 7,871 live above gate (measured 0.0000727, 180x below), CLOSE; item 1 post-cutover 42/165=25.5% "
        "esports-only 2.53 fills/day -> 79 d; ML observe 0/15; 2 Lane A proposals pending from today's 07:48 review; "
        "external: no venue fee/incentive change (PM newest Dec 15; Kalshi newest forward Dec 31/Jan 7), Kalshi "
        "lookback 45-60d slice NOT empty -> no trim (carried), arXiv newest 12-24 nothing new, Reddit blocked day 10, "
        "52 new GitHub repos none transfers (no licence on the sampled ones)"
    ),
    "numbers": {
        "basis": ("cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) "
                  "TR-15 OR (GROSS of fee); isDemo=0; dedupe first leg per (botId,wallet,marketId,outcome); "
                  "clock=entry vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; net = "
                  "realizedPnl - feeUsd - feeExitUsd (stamped 548/548); unchanged from 2026-12-26"),
        "ruleset": "v83 (created 2026-12-26 02:04:43Z; unchanged today, 26h)",
        "filled_all": {
            "n": f['n'], "cost": book['cost'], "pnl": book['pnl'], "roi_pct": f['roi_pct'],
            "ci95": f['ci95'],
            "prev_day": {"n": 536, "cost": 6920.40, "pnl": -1001.51, "roi_pct": -14.50},
            "delta_legs": 12, "delta_cost": 59.55, "delta_pnl": -24.69,
            "delta_decomposition": {
                "new_verdicts_n": 8, "new_verdicts_cost": 39.70, "new_verdicts_pnl": -19.87,
                "new_verdicts_note": "all BANKROLL_200 short-TTR esports, every clip $4.9620: dota2-z10-spirit1 x2 -9.92, "
                                     "dota2-legend1-yes x2 -9.92, dota2-xtreme-tt2 game1 -4.96 / game3 +14.85, "
                                     "dota2-p-spirit1-game2 -4.96",
                "late_settled_n": 4, "late_settled_cost": 19.85, "late_settled_pnl": -4.82,
                "late_settled_note": "verdict stamped 12-26 13:33Z, booked 14:28-16:30Z: dota2-yes-4p x2 -9.92, "
                                     "dota2-tr7-tt2 x2 +5.10",
            },
        },
        "fee_basis": {
            "stamped_legs": 548, "of_filled": 548, "fee_usd": 271.13,
            "fee_share_of_cost_pct": 3.88, "gross": -1026.20, "net": -1297.33, "net_roi_pct": -18.59,
            "net_ci95": [-43.7, 13.5], "ex100_gross": -216.35, "ex100_fee": 159.74,
            "ex100_net": -376.09, "ex100_net_roi_pct": -8.04,
        },
        "filled_ex100": {
            "n": ex100['n'], "cost": tail['ex_top0']['cost'], "pnl": tail['ex_top0']['pnl'],
            "roi_pct": ex100['roi_pct'], "ci95": ex100['ci95'],
            "tail": {"ex_top1": tail['ex_top1']['roi_pct'], "ex_top3": tail['ex_top3']['roi_pct'],
                     "ex_top5": tail['ex_top5']['roi_pct'], "ex_top10": tail['ex_top10']['roi_pct']},
        },
        "clip_100": {
            "n": clip100['n'], "cost": clip100['cost'], "pnl": clip100['pnl'], "roi_pct": clip100['roi_pct'],
            "share_of_filled_loss_pct": round(100.0 * clip100['pnl'] / book['pnl'], 1),
            "open_legs": 0, "forward_clock": {"filled_settled": clock['filled_settled'], "gate": 40},
            "last_tier_leg_days_ago": 25.1,
            "legs_opened_since_1212": 278, "max_clip_since_1212": 20.0,
        },
        "by_band_filled": {
            r['band']: {"n": r['n'], "roi_pct": r['roi_pct'], "ci95": r['ci95'],
                        "ex_top3_roi_pct": r['ex_top3_roi_pct']}
            for r in pp['filled_by_band_ci']
        },
        "verticals_filled": {
            k: {kk: vert[k].get(kk) for kk in ('n', 'cost', 'pnl', 'roi_pct', 'win_pct',
                                               'breakeven_win_pct', 'ex_top3_roi_pct')}
            for k in ('question', 'sports', 'esports', 'other')
        },
        "coverage_by_lane": {
            "BANKROLL_200": {"settled": cov['BANKROLL_200']['n'], "adjudicated": cov['BANKROLL_200']['adj'],
                             "filled": cov['BANKROLL_200']['filled'],
                             "pct": cov['BANKROLL_200']['coverage_pct']},
            "STANDARD": {"settled": cov['STANDARD']['n'], "adjudicated": 0, "pct": 0.0, "day": 40},
            "attainable_ceiling_pct": {"BANKROLL_200": 29.5, "STANDARD": 6.4},
        },
        "the_one_paragraph": {
            "flow_14d": {"legs": 251, "esports": 159, "esports_share_pct": 63.3},
            "flow_7d": {"legs": 97, "esports": 73, "esports_share_pct": 75.3},
            "flow_30d": {"legs": 576, "esports": 180, "esports_share_pct": 31.2},
            "esports_by_entry_month": {"2026-09": {"n": 6, "roi_pct": 165.9},
                                       "2026-10": {"n": 30, "roi_pct": -44.0},
                                       "2026-11": {"n": 37, "roi_pct": -64.0, "ci95": [-86.6, -27.5]},
                                       "2026-12": {"n": 130, "roi_pct": -16.4, "ci95": [-47.9, 19.8],
                                                   "ex_top5_roi_pct": -5.4}},
            "dec_esports_bar": {"n": 130, "target": 150, "short": 20, "rate_per_day": 8.0, "eta_days": 2.5},
            "gate_status": ("7d-esports-share gate REFUTED 2026-12-21 (ledger 34): blocks 233 started / 50 filled "
                            "at +$41.36, filled book -14.3% -> -15.7%, CI low improves on 0/20 seeds"),
        },
        "sub020_clock": {"since": "v81 2026-12-22 11:05:27Z", "days": 5.1, "legs": 15, "filled": 7,
                         "settled": 6, "settled_cost": 42.18, "settled_pnl": -42.17,
                         "rate_filled_per_day": 1.37, "target": 30, "eta_days": 16.8,
                         "over_cap_legs": 4, "over_cap_clip": 17.37,
                         "v83_era_sub020": {"legs": 10, "filled": 6, "max_clip": 4.962}},
        "ruleset_eras_filled": {"v78": {"n": 54, "pnl": -120.91}, "v81": {"n": 2, "pnl": 5.10},
                                "v82": {"n": 20, "pnl": 6.26}, "v83": {"n": 13, "pnl": -29.65,
                                                                       "roi_pct": -46.0},
                                "v78plus_pooled": {"n": 90, "pnl": -159.20, "roi_pct": -30.31}},
        "lane_split_filled": {"main": {"n": 135, "pnl": -1176.22, "roi_pct": -31.4, "net_roi_pct": -35.88},
                              "short_ttr": {"n": 413, "pnl": 150.02, "roi_pct": 4.6, "net_roi_pct": 1.41}},
        "item1_maker": {"dispatches": 844, "analysable": 310, "sell_side": 56,
                        "post_cutover": {"sell_side": 42, "analysable": 165, "pct": 25.5,
                                         "fills_per_day": 2.53, "days_to_200": 79},
                        "post_cutover_by_vertical": {"esports": "42/129", "sports": "0/26",
                                                     "other": "0/9", "question": "0/1"}},
        "lip": {"live_menu": lv.get('menu'), "above_gate": lv.get('above_gate'),
                "max_live_ceiling": lv.get('max_ceiling'),
                "measured_net_per_contract_hour": md['net_pch'],
                "counted_hours": md['counted_hours'], "programs": md['programs'],
                "gate": 0.0131,
                "below_gate_multiple": round(0.0131 / md['net_pch']),
                "decision": lip['gate']['verdict']},
        "ml_observe": {"status": obs['status'], "observations": obs['observations'],
                       "distinct_markets": obs['distinct_markets'],
                       "settled_observations": obs['settled_observations'],
                       "baseline_net_roi_pct": round(obs['baseline_roi_net_pct'], 3),
                       "nominal_tests": obs['nominal_tests'], "hits": len(obs['hits'])},
    },
    "what_changed": (
        "Nothing in the rule layer: RuleSet stays v83 (26h). Filled book -$24.69 on 12 esports legs, every one "
        "$4.96. New measurement (not a rule): BANKROLL_200 7d esports share 75.3% vs 30d 31.2% vs 14d 63.3% -- flow "
        "concentration into the only CI-negative vertical, reported as a watch item because the 7d-share gate was "
        "priced and refuted on 12-21. Sub-0.20 read clock moved 4/30 -> 7/30 filled. LIP live menu 9,644 -> 7,871, "
        "still 0 above gate. Item 3's close recommendation from 12-26 is still unanswered (no new data: last tier "
        "leg 25.1 d old). Two Lane A proposals opened by the 07:48 review (sub-0.20 null-rule, one-leg-per-family)."
    ),
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2026-12-27; newest still Dec 15 2026, no fee/incentive/endpoint change)",
        "https://docs.kalshi.com/changelog.md (read 2026-12-27; newest forward Dec 31 2026 funding_amount 6dp and Jan 7 2027 settlement-balance; 12-24 read-host batch unchanged; no fee or incentive change)",
        "https://api.elections.kalshi.com/trade-api/v2/incentive_programs (read 2026-12-27 via scripts/lip-ledger.py --fetch; 7,871 live, 0 above gate, measured 0.0000727)",
        "https://export.arxiv.org/api/query?search_query=cat:q-fin.TR (read 2026-12-27; newest submission 2026-12-24, the two already carried -- nothing new)",
        "https://api.github.com/search/repositories?q=polymarket+OR+kalshi+created:%3E2026-12-26 (read 2026-12-27; 52 repos, sampled 5, none licensed, none transfers)",
        "http://192.168.1.10:3013/drafts/profit-research-20261227",
    ],
    "learning": (
        "A concentration reading and the gate it implies must be quoted with the vintage split, or the gate gets "
        "re-proposed every time the share ticks up: the 12-21 refutation of the trailing-7d esports-share gate is "
        "still the operative decision, and the reason it failed is a vintage split (Nov -64.0% CI [-86.6,-27.5] vs "
        "Dec -16.4% CI [-47.9,+19.8]) that has not flipped -- the share rising 56.5% -> 75.3% changes the size of "
        "the blocked cohort, not the sign of its PnL. So the daily discipline on a repeat trigger is: print the "
        "trigger's input (it did change), print the refutation's own discriminator (it did not, 130 legs / CI spans), "
        "and name the bar that would flip it (n>=150 on Dec esports, ~2.5 days) -- then write nothing. Second, cheap "
        "hygiene: a self-check that compares a bucket sum against a variable the same file rebinds later fails "
        "loudly instead of printing a silent zero -- the collision (rec, reused by the printthrough loop) cost one "
        "rerun, not a wrong number."),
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
