# No change — filled book moved −$0.83 on 7 legs (9 new verdicts, all esports/NBA); LIP menu grew to 10,661 and is still 0 above gate; the only venue change today is Kalshi's 35-day lookback, already pre-registered

http://192.168.1.10:3013/drafts/profit-research-20261217

**Date:** 2026-12-17 08:10 CST · **RuleSet in force:** v78 (applied 07:05 CST today, operator-approved Lane A bundle `apr-rec-f22cc0090772` option (a) — see §2) · **Entry:** 30 (ledger now 29 rows before today)
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran today), `scripts/profit-research-20261217.py` (new today, 7/7 self-checks PASS), `scripts/profit-delta-daily.py --hours 30`, `scripts/lip-ledger.py --fetch`
**Basis (unchanged from 12-16):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); pnl = `realizedPnl`, status IN (closed, resolved) (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome); label = `realizedPnl > 0` (PnL label, not market outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). No definition changed since yesterday.

---

## 1. The measurement

**Filled book: 456 legs / $6,444.69 / −$858.66 / −13.3%, CI [−40.6, +17.5]. Prev day 449 / −$857.83 / −13.4%. Delta +7 legs, −$0.83.**

- **Δ decomposition** (`profit-delta-daily.py --hours 30`): **9 new filled verdicts +$2.29 on $44.25** (7 dota2, 2 NBA; clips $2.25–9.92; +$8.08 best, −$4.96 worst), less **2 esports legs that left the deduped filled set (−$3.12)** — untraced, immaterial (<$5). Net −$0.83.
- **Ex-$100 clip:** 433 / $4,144.69 / −$48.81 / **−1.2%**, CI [−22.6, +21.9]; tail ex-top1 −7.7%, ex-top3 −15.1%, **ex-top5 −20.2%**, ex-top10 −27.6%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **94.3% of the filled loss**; **0 open $100 legs**; forward clock still **6 filled settled of 40** (all six losses, −$600). Last fill 2026-11-27.
- **Filled by band (no cell has CI low > 0):** 0.60–0.80 n=109 +4.8% CI [−9.3, +17.8] ex-top3 +2.6% · **0.40–0.60 n=90 +10.8% CI [−12.8, +33.6] ex-top3 +3.1%** · 0.20–0.40 n=187 −6.1% CI [−28.3, +19.2] · 0.10–0.20 n=47 −0.6% CI [−65.2, +87.2] · 0.00–0.10 n=23 −71.6% CI [−99.9, +4.0] ex-top3 −94.6% (7 of the 23 are $100 clips; ex-$100 the penny cell is −$74.15 on 16 legs).

**Question vs sports vertical split (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 legs / $1,556.43 / **−$784.39 / −50.4%**, CI [−73.0, −18.0], win 22.8% vs be 50.2%, ex-top3 −63.9%
- **sports:** 234 / $2,627.58 / +$860.39 / **+32.7%**, CI [−25.2, +100.4], win 45.7% vs be 35.4%, **ex-top3 −18.0%** (tail-carried)
- **esports:** 124 / $1,826.61 / −$732.07 / **−40.1%**, CI [−63.4, −7.7], win 38.7% vs be 56.0%, ex-top3 −49.4%
- **other:** 41 / $434.07 / −$202.59 / −46.7%, win 51.2% vs be 76.4%

**Fill-adjudication coverage by lane (settled legs):**

- BANKROLL_200 **1,459 / 3,506 = 41.6%** (prev 41.3%), 459 filled
- STANDARD **0 / 10,249 = 0.0% — day 30**
- Attainable coverage ceiling (post-L2 legs on a mapped market): B200 **29.5%**, STANDARD **6.4%** — both under the 60% item-2 gate.
- Forward question-class flow: **2 legs in 7d** (B200 1, STANDARD 1) → 20.2 years to 300 legs.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow:** no movement. Refuted 12-06 on fill rate (9.4% sell-side reach at our booked level within 1h, 0.57 fills/day vs 6.7/day needed); no new shadow artifact today.
2. **STANDARD fill adjudication:** still **0.0% (day 30)**, 0 of 10,249. Ceiling 6.4% vs the 60% gate → the gate cannot fire; question flow 2 legs/7d. Unchanged.
3. **$100 clip cap:** **0 open $100 legs**, forward clock stalled at 6/40, no entry since 11-27. Dormant — v73/v77 caps bind at $25/$18.
4. **ML objective re-point:** observe report rebuilt 08:16 UTC today — `NOT_ESTABLISHED`, 12,056 settled observations (3,487 markets), **0 hits of 15 nominal tests** (0.75 expected by chance). Card `ml-u1` unchanged.
5. **LIP:** live menu **9,230 → 10,661** programs; **0 above the $0.0131 gate**; max live ceiling **0.010729** unchanged. Measured ledger **0.0000803 $/contract-hour** net of adverse drift (prev 0.0000874) over 65,892 counted hours (604 programs) = **163× below the gate**; best measured program ceiling 0.001120 = 11.7× below. **DECISION: CLOSE** stands.

**Rule environment delta (not one of the five, but it moved this morning):** RuleSet **v77 → v78** applied 07:05 CST by the 07:00 tuning review under the operator's 12-16 19:37Z approval — `shortTtrPremiumBandFactor` 2→4 (C-200 short-TTR 0.60–0.80 clip $9.92→$19.84), positions-only ladder credit arm, `mainPathShortTtrSkipClipUsd` re-keyed to the booked clip, `calibrate-premium.py` fill-aware refit (0.20–0.40 λ̂ 0.1599 → −0.0928), page budget. That is four rules-facing changes touching sizing and the advance gate in one morning; 07:40's read priced the short-TTR doubling at **+$0.34/leg, +$0.35/day** (a ±$2.7/day variance bet). My basis does not cover v78 yet — **0 v78 legs have filled**, so the filled book above is still the v77-era population.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (read 2026-12-17, newest **Dec 15** — no new entry since yesterday): `/v2/positions` `metadata` object. No fee, deprecation or liquidity-program change. Ahead: **Dec 18** crypto taker delay 150→100 ms (10:00–11:00 ET); **Dec 29** `book.hash` → `""` and max-only pUSD approvals.
- **Kalshi changelog** (read 2026-12-17, newest **Dec 24** forward entry): Dec 17 batch — **settled markets, candlesticks, trades, fills and settled positions lookback shortens 60 → 35 days** (`GET /historical/cutoff`), IOC ExecutionReport `Text 58`, subaccount on margin cancels/amends, order-group multipliers, limit clamping (RFQ/quote/multivariate), error-model declaration. Dec 24: REST/FIX amendments must send both count and price. **No fee change (maker fee still 0), no incentive-program change.** The 35-day lookback is already pre-registered by an earlier session today (`drafts/research-kalshi-lookback-prereg-20261217.md`, commit `f9e5d576`) — not re-filed here.
- **Kalshi LIP** (`lip-ledger.py --fetch`, re-read): **0 of 10,661** live/upcoming programs above gate; measured 163× below. Nothing reopens.
- **Reddit:** blocked from this host — `old.reddit.com/r/{Polymarket,Kalshi,algotrading}/new/.rss` all return the 200 "Welcome to Reddit" interstitial (zero entries); `www.reddit.com/r/Polymarket/new.rss` 404, `reddit.com/r/Polymarket/.rss` 429. Community change detection unavailable today.
- **arXiv q-fin.TR** (read 2026-12-17): one new submission since yesterday — `2612.25661` (2026-12-16) *Oligopolistic Kyle Models: Discrete-Time Limits and Continuous-Time Admissibility* — market-microstructure theory with no prediction-market population and no transferable fill model. Hypothesis only, no import.
- **GitHub** (created since 2026-12-15): one relevant repo — `684nhanguy-debug/prediction-market-intelligence` (MIT, created 2026-12-17): Kalshi paper-trade with a walk-forward backtest over 10,476 resolved markets (6,934 weather). Its market-anchored blend scores **Brier 0.1318 = the market's 0.1318 exactly and takes 0 trades** (price already contains it — our closed ML result, reproduced independently); stats-only model −99.9%; its one positive is a rules-based **"longshot fade": 1,179 trades, 94% win, +2.2% ROI after fees and spread, max DD −8.2%**. **Transfer review: fails on population and fill model** — Kalshi, weather-dominated, self-reported backtest, no fill assumption beyond "pays the bid/ask", no mean-win/mean-loss/break-even printed, no wallet attribution. Hypothesis only. Our own filled book is already on the losing side of that trade (sub-0.20 filled −71.6% on 23 legs, ex-$100 −$74 on 16) and our copy lane cannot sell a longshot it does not hold — fading it means buying NO, a different leg the engine does not take. No rule. Other new repos are empty/unlicensed shells (`connersullivan10-spec/Kalshi`, `Maxwell553/KalshiBot`, `Indigo-Lee/kalshi-pulse`) — read-only at best.

---

## 4. Ranking

1. **No RuleSet change today.** No filled cell clears the standing bar (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds): **0 of 5 bands** has CI low > 0, and ex-top5 is negative everywhere ex-$100. The only CI-positive cells are the two mid bands and both span zero (0.40–0.60 +10.8% [−12.8, +33.6]; 0.60–0.80 +4.8% [−9.3, +17.8]). **Unlock:** any filled band clearing that bar at its own n (07:40 priced 0.40–0.60 at n≈345 ≈ 249 d at current fill flow); refuted by no filled cell ever clearing it.
2. **Watch item, worsened: forward flow is concentrating in the worst filled vertical.** BANKROLL_200 7d flow is **55.2% esports** (64 of 116 legs) vs **13.1% over 30d** (85 of 651), against a filled esports cell at **−40.1% CI [−63.4, −7.7]**, ex-top3 −49.4%. The esports cut itself is a CLOSED decision (`standard-esports-bleed`: no cut, trigger retired) and is not re-proposed. **Unlock:** esports holding ≥40% of 7d B200 flow while the filled esports cell stays CI-negative at **n≥150** (now 124, was 119) with ex-top5 < 0 → a priced Lane A inflow gate. **Refuted by:** the filled esports cell turning CI-non-negative, or esports' 7d share falling back under 20%.
3. **Carry-forward, no action: the Kalshi 35-day lookback shrinks the research tape on 2026-12-17** — any Kalshi study (maker-shadow, LIP ledger, tape-based backtests) loses horizon beyond 35 days as the cutoff walks forward. Already pre-registered today; no fresh ask.
4. **Item 2's 60% gate stays structurally unreachable** (attainable 29.5% B200 / 6.4% STANDARD; question flow 2 legs/7d). The inbox's two pending Lane A asks on that measurement (`rec-fdbfbedff681` re-base the 0.40–0.60 gate; `rec-afc0db64dd60` VOID the union reversal) remain open — do not stack a third.

---

## Reproduction

```
python3 scripts/profit-path-research.py                     # refreshes data/profit-path.json
python3 scripts/profit-research-20261217.py                 # today's derivations, 7/7 self-checks
python3 scripts/profit-delta-daily.py --hours 30            # the 9 new verdicts
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
```
