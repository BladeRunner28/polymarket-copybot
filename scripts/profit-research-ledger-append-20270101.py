#!/usr/bin/env python3
"""Append 2027-01-01's entry to data/profit-research-ledger.jsonl (idempotent).

Artifact-derived fields (filled_all, verticals_filled, coverage_by_lane, clip_100, lip, ml_observe)
come from data/profit-path.json / data/lip-ledger.json / data/ml/observe-report.json.
Fields the artifacts do not carry (delta identity, fee/net block, per-lane net CI, the v84
dota2 decomposition, the fill-verdict arrival rate, the re-based sub-0.20 clock, item 1 shadow,
the LIP re-read) are quoted from scripts/profit-research-20270101.py (21/21 PASS) and
scripts/lip-jan1-daily-payout.py (5/5 PASS). The v84 decomposition is RE-COMPUTED here from
prisma/dev.db (mode=ro) and asserted against the quoted literals before the append.
Nothing here is hand-computed.
"""
import json
import os
import re
import sqlite3

ROOT = '/Users/xsnyde2/polymarket-copybot'
DB = ROOT + '/prisma/dev.db'
LEDGER = ROOT + '/data/profit-research-ledger.jsonl'
TODAY = '2027-01-01'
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

# --- re-derive the v84 (dota2) decomposition from the DB and assert the quoted literals ---
Q = """
WITH legs AS (
  SELECT p.botId, p.walletAddress, p.marketId, p.outcome, p.realizedPnl,
         p.simulatedPositionSize, p.openedAt, p.fillStatus
  FROM PaperTrade p
  WHERE p.isDemo=0 AND p.status IN ('closed','resolved') AND p.realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1 AND fillStatus='filled'
"""
con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(DB), uri=True)
con.row_factory = sqlite3.Row
fx = [dict(r) for r in con.execute(Q)]
con.close()


def tok(r):
    m = re.match(r'^([a-z0-9]+)', (r['marketId'] or '').lower())
    return m.group(1) if m else '?'


fd = [r for r in fx if tok(r) == 'dota2']
fxr = [r for r in fx if tok(r) != 'dota2']
assert len(fx) == f['n'], (len(fx), f['n'])
assert abs(sum(r['realizedPnl'] or 0 for r in fx) - book['pnl']) < 0.02
assert len(fd) == 222 and abs(sum(r['realizedPnl'] or 0 for r in fd) + 950.72) < 0.02, \
    (len(fd), sum(r['realizedPnl'] or 0 for r in fd))
assert len(fxr) == 354 and abs(sum(r['realizedPnl'] or 0 for r in fxr) + 152.75) < 0.02
assert 100.0 * sum(r['realizedPnl'] or 0 for r in fd) / book['pnl'] > 86.0

dota_cost = round(sum(r['simulatedPositionSize'] or 0 for r in fd), 2)
exd_cost = round(sum(r['simulatedPositionSize'] or 0 for r in fxr), 2)
exd_ex100 = [r for r in fxr if abs((r['simulatedPositionSize'] or 0) - 100.0) >= 0.005]
assert abs(exd_cost - 4754.48) < 0.02 and len(exd_ex100) == 337
assert abs(sum(r['realizedPnl'] or 0 for r in exd_ex100) - 57.10) < 0.02

entry = {
    "date": TODAY,
    "entry": 45,
    "headline": (
        "No RuleSet change (v84, 14.1h; 0 dota2 legs since): the filled book is UNCHANGED -- "
        "0 new filled-settled verdicts in 24h (first zero-delta day in the 20-day ledger window; "
        "2 new fills landed both still OPEN: elon 0.05344 $4.96 + elc-wat 0.6813 $9.92, C-200), "
        "576 legs / $7,138.73 / -$1,103.47 / -15.50% CI [-39.9,+14.3]; net of stamped fee ($276.17 "
        "= 3.87% of cost) -$1,379.64 / -19.33% CI [-43.9,+10.2], ex-$100 -9.47%; THE DAY'S MEASUREMENT "
        "IS WHAT v84 JUST REMOVED: dota2 carried 222 filled legs / $2,384.25 / -$950.72 (-39.9% CI "
        "[-58.6,-15.0]) = 86.2% of the whole filled loss, 97.7% of the esports filled loss and 74% "
        "of the $100-clip loss (6 of its 23 legs); the book v84 RUNS is 354 legs / $4,754.48 / -$152.75 "
        "/ -3.2% CI [-37.0,+38.3], ex-$100 337 / +$57.10 / +1.9% CI [-23.8,+31.6]; ex-dota2 verticals: "
        "question 59 -50.7% CI [-73.5,-17.9] (the ONLY filled cell with CI below zero), sports 247 "
        "+31.7% CI [-25.2,+93.1] ex-top3 -19.1%, esports 2 legs -100%, other 46 -42.1%; $100 clip "
        "unchanged 23 / -$809.85 / -35.2% = 73.4%, 0 open, 6/40, last tier leg 30.1 d ago (non-dota2 "
        "$100 legs: 17 / -$209.85 / -12.3%); 7d C-200 flow 76 legs of which 44 dota2 (58%) -> ex-dota2 "
        "7d = 32 legs / $221.56; THE CONSEQUENCE: dota2 supplied 81.1% of fill verdicts in the last 14 "
        "days (90 of 111) so the post-block verdict rate is 1.50 non-dota2 fills/day (was 7.9), "
        "non-dota2 sub-0.20 fills 0.21/day -> the re-based sub-0.20 probe (30 filled non-dota2 C-200 "
        "sub-0.20 from the v84 cut) is 1/30 (elon) = ~140 days, not 17; STANDARD adjudication 0/10,352 "
        "= 0.0% DAY 45 (still trading 3 legs/7d $33.20, Dec -$312.96 on 86 legs all fillStatus null); "
        "item 1 post-cutover 47/195 = 24.1%, 2.18 fills/day -> 92 d (esports 46/145 = the vertical v84 "
        "just blocked); item 4 observe 13,578 / 3,886 / 0 of 15 NOT ESTABLISHED; item 5 LIP re-read "
        "14:24Z: live menu 6,822 (was 12,259, the pre-Jan-1 wave rolled off), 0 above gate, max ceiling "
        "0.002979 (4.4x below), measured 0.0000642 = 204x below (1,127 programs, 126,953 h), CLOSE; "
        "external: Kalshi ONE new entry (Dec 31 15:17Z, effective Jan 7: JSON WebSocket timestamps to 6 "
        "fractional digits) -- NO Kalshi WS reader in the repo -> non-event; Polymarket newest still "
        "Dec 15; arXiv 5 new q-fin.TR, 2612.49486 (ETF/crypto pairs: 87% of gap covered, 11% captured "
        "by a 1-day-delayed position) corroborates item 1's premise but no transfer; GitHub 45 repos, "
        "thirdbrew/kalshi-favourite-bid-test (MIT, no readout, non-sports favourites) and "
        "aseth23/prediction-market-pricing (no licence, NFL favourites 66.3% won vs 66.8% implied, "
        "-$0.22 per $5, 0/128 prices >=2c cheap) neither transfers; Reddit 403 day 15; 10 approvals "
        "pending; Lane B: lip-jan1-daily-payout.py had a self-check hard-coded to 2026-12-31 (a probe "
        "that cannot pass from today) -> fixed to the current UTC date, 5/5 PASS"
    ),
    "numbers": {
        "basis": "cost=simulatedPositionSize dollars at risk; pnl=realizedPnl status IN (closed,resolved) "
                 "TR-15 OR (GROSS of fee); isDemo=0; dedupe first leg per (botId,walletAddress,marketId,"
                 "outcome); clock=entry vintage openedAt; CI=market-clustered bootstrap 2000 draws seed 7; "
                 "net = realizedPnl - feeUsd - feeExitUsd (stamped 576/576); unchanged from 2026-12-31",
        "ruleset": "v84 (created 2027-01-01 00:05:38 UTC = 2026-12-31 18:05 CST; ONE field vs v83: "
                   "c200Blacklist 12 -> 13 slugs, dota2 added); standardBlacklist already had dota2",
        "filled_all": {
            "n": f['n'], "cost": book['cost'], "pnl": book['pnl'], "roi_pct": f['roi_pct'],
            "ci95": f['ci95'],
            "prev_day": {"n": 576, "cost": 7138.73, "pnl": -1103.47, "roi_pct": -15.5},
            "delta_legs": 0, "delta_cost": 0.0, "delta_pnl": 0.0,
            "delta_decomposition": {
                "new_verdicts_n": 0, "new_verdicts_cost": 0.0, "new_verdicts_pnl": 0.0,
                "new_verdicts_note": "ZERO settled fill verdicts in the 24h window (first zero-delta day "
                                     "in the 20-day ledger window; min before was 1 on 12-23)",
                "late_settled_n": 0, "late_settled_cost": 0.0, "late_settled_pnl": 0.0,
                "open_fills_not_yet_in_book": [
                    "elon-musk-of-tweets YES px 0.05344 $4.96 verdict 2027-01-01 07:02Z, status open (v84 era)",
                    "elc-wat-qpr NO px 0.6813 $9.92 verdict 2027-01-01 13:08Z, status open"],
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
            "last_tier_leg_days_ago": 30.1, "legs_opened_since_1212": 326, "max_clip_since_1212": 20.0,
            "legs_ge_10_since_1212": 40,
            "by_token": {"dota2": {"n": 6, "pnl": -600.0},
                         "non_dota2": {"n": 17, "pnl": -209.85, "cost": 1700.0, "roi_pct": -12.3}},
        },
        "v84_dota2_decomposition": {
            "dota2_filled": {"n": len(fd), "cost": dota_cost, "pnl": -950.72, "roi_pct": -39.9,
                             "ci95": [-58.6, -15.0]},
            "ex_dota2_filled": {"n": len(fxr), "cost": exd_cost, "pnl": -152.75, "roi_pct": -3.2,
                                "ci95": [-37.0, 38.3]},
            "ex_dota2_ex100": {"n": len(exd_ex100), "cost": 3054.48, "pnl": 57.10, "roi_pct": 1.9,
                               "ci95": [-23.8, 31.6]},
            "ex_dota2_by_vertical": {
                "question": {"n": 59, "pnl": -794.30, "roi_pct": -50.7, "ci95": [-73.5, -17.9]},
                "sports": {"n": 247, "pnl": 857.26, "roi_pct": 31.7, "ci95": [-25.2, 93.1]},
                "esports": {"n": 2, "pnl": -22.33, "roi_pct": -100.0},
                "other": {"n": 46, "pnl": -193.38, "roi_pct": -42.1, "ci95": [-71.5, 4.2]}},
            "dota2_share_of_esports_filled_loss_pct": 97.7,
            "dota2_share_of_whole_filled_loss_pct": 86.2,
            "flow_stopped_7d": {"c200_legs_7d": 76, "dota2": 44, "dota2_share_pct": 57.9,
                                "ex_dota2_legs": 32, "ex_dota2_cost": 221.56,
                                "ex_dota2_sub020": 6,
                                "ex_dota2_by_vertical": {"question": 8, "sports": 19, "esports": 1,
                                                         "other": 4}},
            "flow_by_token_7d": {"dota2": 44, "epl": 7, "elon": 6, "nhl": 5, "nba": 5, "will": 2,
                                 "elc": 1, "cs2": 1},
            "post_v84": {"hours": 14.1, "c200_legs": 2, "dota2_legs": 0},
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
                         "pct": cov['STANDARD']['coverage_pct'], "day": 45},
        },
        "fill_verdict_arrival_14d": {
            "all_fills": 111, "dota2": 90, "dota2_share_pct": 81.1, "non_dota2": 21,
            "non_dota2_rate_per_day": 1.50, "last7d": {"all": 43, "dota2": 34, "non_dota2": 9},
            "sub020": {"all": 15, "non_dota2": 3, "non_dota2_rate_per_day": 0.21},
        },
        "ruleset_eras_filled": {
            "v78": {"n": 54, "pnl": -120.91}, "v79": {"n": 1, "pnl": -20.0},
            "v81": {"n": 2, "pnl": 5.1}, "v82": {"n": 20, "pnl": 6.26},
            "v83": {"n": 41, "cost": 223.29, "pnl": -106.92, "roi_pct": -47.9},
            "v84": {"n": 0, "pnl": 0.0},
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
            "bar": "AMENDED (rec-a508a94ef4e7, effective on v84): 30 filled NON-DOTA2 C-200 sub-0.20 legs "
                   "from the v84 cut; revert branch c200LongshotBandFactor 3.5 fires only on a "
                   "market-clustered ex_net CI-low > 0 read",
            "since": "v84 2027-01-01 00:05:38 UTC", "hours": 14.1, "have": 1, "target": 30,
            "have_leg": "elon-musk-of-tweets YES px 0.05344 $4.96 (filled, open)",
            "rate_14d_non_dota2_sub020_per_day": 0.21, "naive_eta_days_at_14d_rate": 140,
            "old_bar_spent": {"since": "v81 2026-12-22 11:05:27Z", "filled": 10, "settled": 8,
                              "settled_cost": 52.10, "settled_pnl": -52.09,
                              "note": "7 of the last 10 were dota2; the bar was re-based rather than read"},
            "over_cap_post_v81": 5,
            "over_cap_detail": "4 closed pre-v83 BANKROLL_200 rows at $17.37 (3 unfilled, 1 filled "
                               "-$17.37) + 1 STANDARD open leg at $20 px 0.115 (c200BandClipCaps is "
                               "C-200-scoped); 0 post-v83",
        },
        "standard_lane": {
            "status": "TRADING, 0% FILL-ADJUDICATED", "day": 45,
            "flow_7d": {"legs": 3, "cost": 33.20}, "flow_14d": {"legs": 13, "cost": 149.21},
            "flow_30d": {"legs": 73, "cost": 833.65, "max_clip": 20.0},
            "dec_pnl": {"legs": 86, "pnl": -312.96, "fill_all_null": True},
            "cap_scope": "v81/v83 c200BandClipCaps is C-200-scoped",
        },
        "item1_maker": {
            "dispatches": 891, "tape_silent": 551, "analysable": 340, "sell_side": 61,
            "post_cutover": {"sell_side": 47, "analysable": 195, "pct": 24.1,
                             "fills_per_day": 2.18, "days_to_200": 92},
            "post_cutover_by_vertical": {"esports": "46/145", "sports": "0/34", "other": "0/10",
                                         "question": "1/6"},
            "note": "the only vertical that reached was esports, the class v84 just blocked",
        },
        "lip": {
            "fetched_at": lip['feed'].get('fetched_at'),
            "live_menu": lv.get('menu'), "above_gate": lv.get('above_gate'),
            "max_live_ceiling": lv.get('max_ceiling'),
            "measured_net_per_contract_hour": md['net_pch'], "counted_hours": md['counted_hours'],
            "programs": md['programs'], "gate": 0.0131,
            "below_gate_multiple": round(0.0131 / md['net_pch']), "decision": "CLOSE",
            "feed_rows": lip['feed']['rows'], "feed_usable": lip['feed']['usable'],
            "note": "live menu 12,259 -> 6,822: the pre-Jan-1 wave rolled off, the entire menu is now the "
                    "post-Jan-1 daily-payout cohort with max ceiling 0.002979 (what 12-31's pricing "
                    "computed for it) -> the daily split is confirmed ceiling-neutral",
        },
        "ml_observe": {
            "status": obs['status'], "observations": obs['observations'],
            "distinct_markets": obs['distinct_markets'], "settled_observations": obs['settled_observations'],
            "baseline_net_roi_pct": obs['baseline_roi_net_pct'], "nominal_tests": obs['nominal_tests'],
            "hits": len(obs['hits']),
        },
        "open_proposals": {
            "pending": 10,
            "ids": ["apr-rec-af98b2905218 (WITHDRAW the 12-07 pay-the-offer approval, Lane A)",
                    "apr-rec-ec9e76432ced (PRE-REGISTER the 0.6-0.8 ex-dota2 cell, Lane A)",
                    "apr-rec-23cd5e4d1c33 (PRICE the copyScore floor minCopyScore 80)",
                    "apr-rec-7b65ca6e54c3 (MEASURE wallet-level vetting gates, flow lever)",
                    "apr-rec-fa357f02949c + apr-calibration-dedupe-decision (calibration sample basis)",
                    "apr-rec-01ae981e6000 (repoint rust-sidecar KALSHI_BASE to external-api-read before "
                    "the Jan 14 2027 GET cutoff, Lane B, raised 07:16 CST)",
                    "apr-rec-d97ee65bc912 (PRICE the MAX_TRACKED=25 copy-set cap)",
                    "apr-rec-cd32daaf4a83 (WITHDRAW rec-23cd5e4d1c33)",
                    "apr-rec-bf221b8bb94f (CLOSE the v45 class-blacklist NULL-category bypass)"],
            "applied_since_yesterday": "rec-5c588ce338eb -> RuleSet v84 at 2026-12-31 18:05 CST "
                                       "(c200Blacklist +dota2), 0 dota2 C-200 legs in the 14.1 h since; "
                                       "rec-a508a94ef4e7 amendment effective on v84 (sub-0.20 clock "
                                       "re-based to non-dota2)",
        },
        "external": {
            "polymarket": "read 2027-01-01: newest entry still Dec 15 2026 (positions metadata); no new "
                          "entry, no fee/endpoint/liquidity-program change",
            "kalshi": "read 2027-01-01 (changelog.md + /changelog/rss.xml): ONE new entry since 12-31 -- "
                      "pubDate 2026-12-31 15:17Z, effective Jan 7 2027: JSON WebSocket timestamps keep "
                      "microseconds (orderbook_delta.ts, ticker.time, user_order.created_time/"
                      "last_update_time/expiration_time to 6 fractional digits). Transfer: zero Kalshi "
                      "WebSocket readers in scripts/, src/, rust-sidecar/src/ (REST snapshot only) -> "
                      "NON-EVENT. Carried: Jan 14 REST-GET cutover off external-api.kalshi.com (shared "
                      "host exempt), covered by pending apr-rec-01ae981e6000.",
            "arxiv_new": [
                "2612.49486 The Cost of Waiting When Mean Reversion Fails to Pay... (12-30): 100+ ETF/crypto "
                "pairs 2008-2026, prices covered 87% of the gap, a 1-day-delayed position captured 11%, "
                "costs killed the rest; not a prediction-market population, fill model not ours -> no "
                "transfer; corroborates item 1's premise",
                "2612.50826 Optimal Execution Games with Power-Law Transient Impact (12-31): theory",
                "2612.50312 Priority Fees and Hedge Design in Cross-Venue Arb CEX/DEX (12-31): no DEX here",
                "2612.50316 Certifying Backup Quality in Solver Auctions (12-31): no",
                "2612.49985 Asymmetric Zumbach Feedback in Quadratic Hawkes (12-31): no"],
            "github_new_repos_since_1230": 45,
            "github_read_only": [
                "thirdbrew/kalshi-favourite-bid-test (MIT, 12-31): forward paper test of resting bids on "
                "NON-sports non-political Kalshi favourites, rules pinned in config; NO readout yet "
                "(scan paused 12-07) and the population is not ours -> no transfer",
                "aseth23/prediction-market-pricing (no licence, 12-31): NFL favourites vs sportsbook "
                "closing odds, 5,535 games, won 66.3% vs 66.8% implied, -$0.22 per $5 after 1c + fee; "
                "128 live prices 12-23..31, 4 cheaper than fair, 0 by >=2c -> corroborates our sports "
                "cell (gross +31.7% but ex-top3 -19.1%); no rule",
                "Gmills21/kalshi-parlays (no licence, 12-31): Kalshi cross-game parlays, sub-0.1c pays "
                "1.7-6.9x legs' product -> parlays are not our population, no transfer"],
            "reddit": "403 on r/Polymarket and r/Kalshi .rss day 15 - blocked, no community change detection",
            "lip_feed": {"rows": lip['feed']['rows'], "usable": lip['feed']['usable'],
                         "above_gate_feed_wide": lip['feed']['above_gate']},
        },
        "lane_b_repairs": [
            "scripts/lip-jan1-daily-payout.py: self-check 'feed was fetched today (2026-12-31)' was a "
            "hard-coded date, so the instrument FAILED from 2027-01-01 on with a red X that is not a "
            "finding; now compares fetched_at to the current UTC date -> 5/5 PASS. Revert: git revert "
            "of this commit (one line in the check)."],
    },
    "what_changed": [
        "ZERO delta on the filled book: 0 new settled fill verdicts in 24h (first zero-delta day in the "
        "20-day ledger window); 2 new fills both still OPEN (elon 0.05344 $4.96, elc-wat 0.6813 $9.92)",
        "RuleSet v84 applied 2026-12-31 18:05 CST (c200Blacklist +dota2); 0 dota2 C-200 legs in 14.1 h",
        "THE DAY'S MEASUREMENT: dota2 = 222 filled legs / -$950.72 = 86.2% of the whole filled loss, "
        "97.7% of the esports loss, 74% of the $100-clip loss; the book v84 runs = 354 / -$152.75 / "
        "-3.2% CI [-37.0,+38.3], ex-$100 337 / +$57.10 / +1.9% CI [-23.8,+31.6]",
        "ex-dota2 verticals: question 59 -50.7% CI [-73.5,-17.9] is the ONLY filled cell with CI below "
        "zero; esports is now 2 filled legs",
        "7d C-200 flow 76 -> 44 dota2 (58%); ex-dota2 7d flow 32 legs / $221.56",
        "fill-verdict arrival: 90 of 111 (81.1%) were dota2 -> post-block rate 1.50 non-dota2 fills/day "
        "(was 7.9); non-dota2 sub-0.20 fills 0.21/day",
        "sub-0.20 probe re-based clock starts at 1/30 (elon); ~140 days at the 14d rate",
        "STANDARD adjudication 0/10,352 = 0.0% DAY 45 (settled +60 legs, still 0 adjudicated)",
        "$100 clip unchanged 23 / -$809.85 / -35.2%, last tier leg 30.1 d ago; 6 of the 23 are dota2",
        "item 1 post-cutover 47/195 = 24.1%, 2.18 fills/day -> 92 d",
        "LIP re-fetched 14:24Z: live menu 6,822 (was 12,259), 0 above gate, max ceiling 0.002979, "
        "measured 0.0000642 = 204x below; CLOSE",
        "Kalshi changelog: ONE new entry (JSON WS timestamps, Jan 7) -> no WS reader in repo, non-event; "
        "Polymarket unchanged (newest Dec 15)",
        "arXiv 5 new q-fin.TR, none transfers; GitHub 45 repos, two read-only ideas, no transfer; "
        "Reddit 403 day 15",
        "Lane B: lip-jan1-daily-payout.py hard-coded-date self-check fixed (was failing from today), 5/5 PASS",
    ],
    "source_urls": [
        "https://docs.polymarket.com/changelog.md (read 2027-01-01; newest still Dec 15 2026)",
        "https://docs.kalshi.com/changelog.md + https://docs.kalshi.com/changelog/rss.xml (read 2027-01-01; "
        "ONE new entry, pubDate 2026-12-31 15:17:25Z: JSON WebSocket timestamps preserve microseconds, Jan 7 2027)",
        "https://api.elections.kalshi.com/trade-api/v2/incentive_programs (read 2027-01-01T14:24:11Z via "
        "scripts/lip-ledger.py --fetch: 238,496 rows / 236,273 usable, live menu 6,822, 0 above gate)",
        "https://arxiv.org/abs/2612.49486 (2026-12-30, The Cost of Waiting)",
        "https://arxiv.org/abs/2612.50826 (2026-12-31)",
        "https://arxiv.org/abs/2612.50312 (2026-12-31)",
        "https://arxiv.org/abs/2612.50316 (2026-12-31)",
        "https://arxiv.org/abs/2612.49985 (2026-12-31)",
        "https://api.github.com/search/repositories?q=(polymarket+OR+kalshi)+created:%3E2026-12-30 (45 repos, 2027-01-01)",
        "https://github.com/thirdbrew/kalshi-favourite-bid-test",
        "https://github.com/aseth23/prediction-market-pricing",
        "https://github.com/Gmills21/kalshi-parlays",
        "https://www.reddit.com/r/Polymarket/new/.rss (403) - blocked day 15",
        "http://192.168.1.10:3013/drafts/profit-research-20270101",
    ],
    "learning": (
        "A class block that lands has a SECOND, unadvertised effect: it slows every clock that counts "
        "filled legs. dota2 was 81.1% of the last 14 days' fill verdicts (90 of 111), so the day after "
        "v84 the verdict rate fell from 7.9/day to 1.50/day and the re-based sub-0.20 probe - one day "
        "old - now reads ~140 days at its own 14-day rate instead of the 17 days a 14-hour extrapolation "
        "suggests. Read any newly started forward bar against the FLOW THE BLOCK LEAVES, not the flow "
        "the rule was written on: the rule removed the population the bar was going to count. Second: "
        "the same block turns a headline loss into an interpretable one - ex-dota2 the filled book is "
        "-3.2% (n=354, CI spans zero) and +1.9% ex-$100, so the honest post-block statement is 'no cell "
        "is proven to lose except question, which is adjudication-blocked', not 'the block made the "
        "book profitable'. A point estimate that improves without its CI moving is a smaller sample, "
        "not a better strategy. Third: a zero-delta day still has content - two fills arrived OPEN, so "
        "the delta identity (verdicts + late-settled) only holds once the status filter is checked "
        "against fillStatus; a day that reads 'nothing happened' can be a day that booked two positions "
        "which will settle tomorrow."
    ),
}

with open(LEDGER) as fh:
    have = [json.loads(l) for l in fh if l.strip()]
if any(e.get('date') == TODAY for e in have):
    print('entry for %s already present - not appending' % TODAY)
else:
    with open(LEDGER, 'a') as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + '\n')
    print('appended entry %d for %s (ledger now %d entries)' % (entry['entry'], TODAY, len(have) + 1))
