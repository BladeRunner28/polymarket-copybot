#!/usr/bin/env python3
"""Append 2026-12-26's entry to data/profit-research-ledger.jsonl (idempotent).

Reads data/profit-path.json + data/lip-ledger.json + data/ml/observe-report.json for the
numbers so nothing is hand-copied, then appends one JSON line. If an entry for TODAY already
exists it is replaced (reruns are safe). Prints a summary.

Derived figures not carried by the artifacts (ruleSet eras, the delta identity, the v83
sub-0.20 clip check, the $100-tier dispatch census) come from scripts/profit-research-20261226.py
and are quoted here from its printed output.
"""
import json

ROOT = '/Users/xsnyde2/polymarket-copybot'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2026-12-26'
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
    "entry": 39,
    "headline": (
        "No RuleSet change: filled book -$12.07 on 6 legs (4 new verdicts 12-25 20:27Z-12-26 10:43Z -$17.46, "
        "all esports incl. the last pre-v83 $17.37 sub-0.20 clip cs2-lvg-mornin that FILLED and lost its full "
        "clip; 2 late-settled NBA legs +$5.39), 536 legs / $6,920.40 / -$1,001.51 / -14.50% CI [-39.3,+15.8] "
        "(prev 530 / -$989.44 / -14.40%); net of stamped fee ($268.82) -$1,270.33 / -18.36% "
        "CI [-43.2,+11.9], ex-$100 -7.56%; v83 LANDED 2026-12-26 02:04:43Z (one field c200LongshotBandFactor "
        "3.5->1.0) and BINDS: 3 of 3 sub-0.20 legs opened since book $4.9620, zero over-cap; the pre-v83 "
        "over-cap population is 4 legs at $17.37 post-v81 (3 unfilled, 1 filled -$17.37); sub-0.20 read clock "
        "4/30 FILLED since v81 (2 settled -$22.33) = 0.97 filled/day -> ~26.8 days; THE DAY'S ONE ACTIONABLE "
        "FINDING: item 3's refutation bar (40 filled $100-tier legs, now 6/40) can no longer accrue -- all 23 "
        "filled $100-tier legs are sub-0.20 and the tier has dispatched NOTHING since 12-02 12:29 (24.1 d; "
        "261 legs opened since 12-12, max clip $20), so the item is implemented-and-dormant: recommend closing "
        "item 3 on the static evidence 23 / -$809.85 / -35.2% = 80.9% of the gross filled loss; standing cells: "
        "question 57 -50.4% CI [-73.0,-18.0] unchanged 13d, sports 242 +31.9% CI [-23.7,+94.9] ex-top3 -19.7% "
        "CI [-41.5,+9.6], esports 191 -39.1% CI [-59.4,-13.4], 0.00-0.10 band 24 -72.1% CI [-99.9,-2.9]; "
        "STANDARD 0/10,290 = 0.0% day 39 (frozen by v82), question flow 0/7d; Dec esports n=118 (was 114) "
        "-14.6% ex-top5 -2.5%, 32 short of n>=150 at 7.6 legs/day = ~4.2 days; LIP 0 of 9,644 live above gate "
        "(measured 0.0000748, 175x below), CLOSE stands; item 1 post-cutover 38/154=24.7% esports-only 2.44 "
        "fills/day (82 d); ML observe 0/15; external: no venue fee/incentive change (Polymarket newest Dec 15, "
        "Kalshi newest forward Dec 31/Jan 7), Reddit blocked day 9, arXiv 2612.36065 queue-position estimation "
        "(no transfer: L3 supervision we do not have, US equities/ES) and 2612.39489 LVR-AMM (irrelevant), "
        "GitHub 104 new repos in 48h with two read-only tools (flyingkaktus/polymarket-backtest-starter MIT, "
        "vendor funnel claiming naive mid backtests overstate 5m crypto PnL by 18-35%; zaxiaa/"
        "kalshi-orderbook-replay MIT, seq-gap book clearing)"),
    "numbers": {
        "basis": ("cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) TR-15 OR "
                  "(GROSS of fee); isDemo=0; dedupe first leg per (botId,wallet,marketId,outcome); clock=entry "
                  "vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; net = realizedPnl - feeUsd - "
                  "feeExitUsd (stamped 536/536); unchanged from 2026-12-25 apart from the growing sample"),
        "ruleset": ("v83 (created 2026-12-26 02:04:43Z; one field vs v82: c200LongshotBandFactor 3.5 -> 1.0); "
                    "v82's standardMaxOpenPositions 263 unchanged"),
        "filled_all": {
            "n": f['n'], "cost": round(book['cost'], 2), "pnl": round(book['pnl'], 2),
            "roi_pct": round(f['roi_pct'], 2), "ci95": [round(f['ci95'][0], 1), round(f['ci95'][1], 1)],
            "prev_day": {"n": 530, "cost": 6873.26, "pnl": -989.44, "roi_pct": -14.40},
            "delta_legs": f['n'] - 530, "delta_cost": round(book['cost'] - 6873.26, 2),
            "delta_pnl": round(book['pnl'] + 989.44, 2),
            "delta_decomposition": {
                "new_verdicts_n": 4, "new_verdicts_cost": 32.25, "new_verdicts_pnl": -17.46,
                "new_verdicts_roi_pct": -54.13, "vertical": "esports 4 (3 dota2 + 1 cs2)",
                "lane": "4 short_ttr", "bot": "BANKROLL_200",
                "legs": ["dota2-frogli-ch1-2026-12-25 $4.96 +9.83",
                         "dota2-yes-4p-2026-12-24 $4.96 -4.96",
                         "cs2-lvg-mornin-2026-12-25 $17.37 -17.37 (pre-v83 over-cap, booked 02:00Z)",
                         "dota2-legend1-mnsp-2026-12-26 $4.96 -4.96"],
                "late_settled_n": 2, "late_settled_cost": 14.89, "late_settled_pnl": 5.39,
                "late_settled_note": "nba-okc-min THUNDER +8.43, nba-den-gsw NUGGETS -3.04 (settled 12-26 04:18Z)",
                "winners": 2, "losers": 4},
        },
        "fee_basis": {
            "stamped_legs": 536, "of_filled": 536, "fee_usd": 268.82,
            "fee_share_of_cost_pct": round(100.0 * 268.82 / book['cost'], 2),
            "gross": round(book['pnl'], 2), "net": -1270.33, "net_roi_pct": -18.36,
            "net_ci95": [-43.2, 11.9],
            "ex100_gross": -191.66, "ex100_fee": 157.43, "ex100_net": -349.09, "ex100_net_roi_pct": -7.56},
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
        "esports_dec": {"n": 118, "cost": 845.49, "pnl": -123.58, "roi_pct": -14.6,
                        "ci95": [-47.2, 23.3], "ex_top5_pct": -2.5, "n_bar": 150,
                        "inflow_legs_7d": 53, "eta_days": 4.2},
        "coverage_by_lane": {"BANKROLL_200": {"n": cov['BANKROLL_200']['n'], "adj": cov['BANKROLL_200']['adj'],
                                              "pct": round(cov['BANKROLL_200']['coverage_pct'], 1)},
                             "STANDARD": {"n": cov['STANDARD']['n'], "adj": cov['STANDARD']['adj'],
                                          "pct": round(cov['STANDARD']['coverage_pct'], 1), "day": 39}},
        "ruleset_eras_filled": {"v78": {"n": 54, "pnl": -120.91}, "v79": {"n": 1, "pnl": -20.0},
                                "v81": {"n": 2, "pnl": 5.10, "cost": 9.92},
                                "v82": {"n": 20, "pnl": 6.26, "cost": 116.61},
                                "v83": {"n": 1, "pnl": -4.96, "cost": 4.96},
                                "v78plus_pooled": {"n": 78, "cost": 465.76, "pnl": -134.51, "roi_pct": -28.88}},
        "lane_split_filled": {"main": {"n": 135, "cost": 3742.89, "pnl": -1176.22, "roi_pct": -31.4,
                                       "ci95": [-68.7, 21.1], "net_roi_pct": -35.88},
                              "short_ttr": {"n": 401, "cost": 3177.51, "pnl": 174.71, "roi_pct": 5.5,
                                            "ci95": [-18.0, 35.4], "net_roi_pct": 2.29},
                              "main_filled_opened_since_1209": 57},
        "v83_sub20_cap": {"v83_created": "2026-12-26T02:04:43Z", "changed_field": "c200LongshotBandFactor 3.5 -> 1.0",
                          "v83_era_legs": 8, "v83_era_sub20_legs": 3, "v83_era_sub20_clip": 4.962,
                          "v83_era_sub20_all_filled": True,
                          "over_cap_post_v81": {"legs": 4, "of_sub20": 8, "clip": 17.37, "filled": 1,
                                                "filled_pnl": -17.37, "unfilled": 3,
                                                "note": "cs2-lvg-mornin-2026-12-25 booked 12-26 02:00Z, 4 min before v83"},
                          "sub20_read_clock": {"since_v81_legs": 8, "filled": 4, "filled_settled": 2,
                                               "filled_settled_cost": 22.33, "filled_settled_pnl": -22.33,
                                               "filled_per_day": 0.97, "days_to_30": 26.8}},
        "item3_clock": {"bar": "40 filled $100-tier settled legs", "have": 6, "tier_legs_all_time_ge90": 103,
                        "tier_legs_since_approval": 20, "last_tier_leg": "2026-12-02 12:29Z",
                        "days_since_last_tier_leg": 24.1,
                        "legs_opened_since_12_12": 261, "max_clip_since_12_12": 20.0,
                        "legs_ge10_since_12_12": 39,
                        "filled_tier_legs": 23, "filled_tier_pnl": -809.85, "filled_tier_roi_pct": -35.2,
                        "filled_tier_band": "23 of 23 are sub-0.20 (the band v81/v83 capped at $5)",
                        "verdict": "refutation unreachable; recommend CLOSING item 3 as implemented (no rule change)",
                        "unlock": "one leg booked >= $90 re-opens the clock"},
        "items": {
            "1_maker_shadow": {"dispatches": 828, "tape_silent": 529, "analysable": 299, "sell_side": 52,
                               "pct": 17.4, "pre_cutover": "14/145 = 9.7%", "post_cutover": "38/154 = 24.7%",
                               "fills_per_day": 2.44, "days_to_200": 82,
                               "post_cutover_by_vertical": "esports 38/118, sports 0/26, other 0/9, question 0/1",
                               "status": "closed on refutation clause (esports-only)"},
            "2_standard_adjudication": {"pct": 0.0, "day": 39, "status": "frozen by v82"},
            "3_clip100": {"forward": "6/40", "status": "dormant 24.1 d; refutation bar unreachable"},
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
        "open_proposals": {"pending_live": 1, "pending_live_id": "apr-rec-2b422f2634b5",
                           "note": "Lane A category-blacklist item (created 12-26 07:03 CST); apr-rec-51b9d2983c5c executed as v83"},
        "external": {
            "venue": "no fee/incentive change: Polymarket newest Dec 15; Kalshi newest forward Dec 31 2026 / Jan 7 2027",
            "lip_feed": {"rows": lip['feed']['rows'], "usable": lip['feed']['usable'],
                         "above_gate": lip['feed']['above_gate']},
            "arxiv_new": ["2612.36065 Online Queue-Position Estimation from L2 Books Using L3 Supervision (12-22, "
                          "no transfer: L3 labels we do not hold, US equities/ES, 1-100ms coalescing degrades it)",
                          "2612.39489 LVR for proprietary AMMs (12-23, irrelevant)"],
            "github_new_repos_48h": 104,
            "github_read_only": ["flyingkaktus/polymarket-backtest-starter (MIT, 12-26): vendor funnel for "
                                 "umbre.trading data; claims naive mid backtests overstate 5m-crypto PnL by 18-35%",
                                 "zaxiaa/kalshi-orderbook-replay (MIT, 12-26): seq-continuity book clearing"],
            "reddit": "blocked (404 / 429) day 9",
        },
    },
    "what_changed": [
        "RuleSet v83 applied 2026-12-26 02:04:43Z: one field c200LongshotBandFactor 3.5 -> 1.0; the approved $5 sub-0.20 clip is now the booked size (3/3 post-v83 legs at $4.9620)",
        "the last pre-v83 over-cap leg (cs2-lvg-mornin, booked 12-26 02:00Z, 4 min before v83) FILLED and lost -$17.37 -- the exposure flagged on 12-25",
        "filled book +6 legs / +$47.14 cost / -$12.07 pnl (4 new verdicts -$17.46 + 2 late-settled NBA +$5.39)",
        "net basis refreshed: fee $268.82, net -$1,270.33 (-18.36%), CI [-43.2,+11.9]; ex-$100 net -7.56%",
        "NEW AND ACTIONABLE: item 3's refutation bar is unreachable -- all 23 filled $100-tier legs are sub-0.20, the tier has booked nothing since 12-02 12:29 (24.1 d), max clip since 12-12 is $20; recommend closing item 3 as implemented",
        "sub-0.20 read clock 4/30 filled since v81 (2 settled -$22.33), 0.97 filled/day -> ~26.8 days",
        "Dec esports n=114 -> 118, ex-top5 -0.2% -> -2.5%, 32 short of n>=150 (~4.2 days)",
        "v82 era 15 -> 20 filled legs (+$6.26); v83 era 1 filled (-$4.96); v78+ pooled 78 legs -28.88%",
        "LIP live menu 8,923 -> 9,644, still 0 above gate, measured 0.0000748 (175x below, 793 programs, 102,797 h)",
        "item 1 post-cutover 38/154 = 24.7% (was 37/148 = 25.0%), 2.44 fills/day, esports-only",
        "no venue changelog change; Reddit blocked; 2 new arXiv papers, neither transfers; 104 new GitHub repos in 48h, two read-only tools",
    ],
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2026-12-26; newest Dec 15 2026)",
        "https://docs.kalshi.com/changelog (read 2026-12-26; newest forward entries Dec 31 2026 / Jan 7 2027)",
        "https://arxiv.org/abs/2612.36065 (2026-12-22)",
        "https://arxiv.org/abs/2612.39489 (2026-12-23)",
        "https://api.github.com/search/repositories?q=(polymarket+OR+kalshi)+created:%3E2026-12-24 (104 results, 2026-12-26)",
        "https://github.com/flyingkaktus/polymarket-backtest-starter (MIT, created 2026-12-26)",
        "https://github.com/zaxiaa/kalshi-orderbook-replay (MIT, created 2026-12-26)",
        "http://192.168.1.10:3013/drafts/profit-research-20261226",
    ],
    "learning": (
        "An approved item's refutation condition can silently become UNREACHABLE, and the check is one query on "
        "the tier's own dispatch: item 3's bar was 40 forward filled $100-tier legs; the tier has booked nothing "
        "since 12-02 12:29 and all 23 of its filled legs are sub-0.20, the band the v81/v83 $5 cap removed. So the "
        "clock read '6 of 40' for 24 days while the population that could fill it no longer exists -- a stalled "
        "counter that looks like patience is a probe that cannot fire. Read a forward refutation bar beside the "
        "tier's own recent dispatch rate before quoting it as 'dormant'; when that rate is zero and the rule that "
        "removed the tier is what you approved, the honest close is on the static evidence, with the unlock named "
        "(one leg booked >= $90)."),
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
