# No change — the +$92 retrace is one dota2 leg; the structure and every approved item are where they were

http://192.168.1.10:3013/drafts/profit-research-20261216

**Date:** 2026-12-16 08:10 CST · **RuleSet in force:** v77 · **Entry:** 29
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran today), `scripts/profit-research-20261216.py` (new today, 7/7 self-checks PASS), `scripts/profit-delta-daily.py --hours 30`, `scripts/lip-ledger.py --fetch`
**Basis (unchanged from 12-15):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); pnl = `realizedPnl`, status IN (closed, resolved) (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome); label = `realizedPnl > 0` (PnL label, not market outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). No definition changed since yesterday.

---

## 1. The measurement

**Filled book retraced +$92.03 on 10 legs, and 90.7% of that is one leg — nothing in the structure moved.**

- **Filled all:** 449 legs / $6,410.37 / **−$857.83** / **−13.4%**, CI [−41.3, +18.5]. Prev day 439 / −$949.86 / −15.0%. Delta **+10 legs, +$92.03**.
- **Decomposition of the delta** (`profit-delta-daily.py --hours 30`): nine new verdicts +$96.99 on $55.58 — one $20 `dota2-cok-z10` leg at px 0.193 paid **+$83.46** (86% of the new subtotal) — less one core leg re-based −$4.96. All ten are esports dota2/cs2 plus one tennis under, clips $2.25–20.
- **Ex-$100 clip:** 426 / $4,110.37 / −$47.98 / **−1.2%**, CI [−23.5, +24.3]; tail ex-top1 −7.7%, ex-top3 −15.2%, **ex-top5 −20.3% CI [−34.2, −5.8]**, ex-top10 −27.8%. (Prev day ex-$100 −$140.01/−3.5%.)
- **$100 clip:** 23 legs / $2,300 / **−$809.85 / −35.2%** = **94.4% of the filled loss** (94.4% share only because ex-$100 improved: 85.3% → 94.4%). Last fill 2026-11-27; **0 open $100 legs**; forward clock 6 filled settled of 40 (all six losses, −$600). A 4-leg $40–99 clip cell is suppressed (n<8, −$161.05).
- **Filled by band (no cell has CI low > 0):** 0.60–0.80 n=108 +$35.67 **+4.2%** CI [−10.3, +17.5] ex-top3 +1.9% · 0.40–0.60 n=86 +$12.11 **+9.6%** CI [−14.9, +32.9] ex-top3 +2.9% · 0.20–0.40 n=185 −$120.02 −5.7% CI [−29.0, +18.4] · 0.10–0.20 n=47 −$12.38 −0.6% · 0.00–0.10 n=23 (7 of them $100 clips) −$773.21 **−71.6%** CI [−99.9, +4.0]; ex-$100 the penny cell is −$74.15 on 16 legs.

**Question vs sports vertical split (fill-confirmed, win% vs break-even beside it):**

- **question:** 57 legs / $1,556.43 / **−$784.39 / −50.4%**, CI [−73.0, −18.0], win 22.8% vs be 50.2%, ex-top3 −63.9%
- **sports:** 232 / $2,612.67 / +$859.33 / **+32.9%**, CI [−26.1, +98.8], win 45.7% vs be 35.3%, **ex-top3 −18.1%** (the headline is tail-carried)
- **esports:** 119 / $1,807.20 / −$730.18 / **−40.4%**, CI [−64.9, −8.4], win 37.8% vs be 55.2%, ex-top3 −49.8%
- **other:** 41 / $434.07 / −$202.59 / −46.7%, win 51.2% vs be 76.4%

**Fill-adjudication coverage by lane (settled legs):**

- BANKROLL_200 **1,439 / 3,486 = 41.3%** (prev 41.1%), 452 filled
- STANDARD **0 / 10,243 = 0.0% — day 29**
- Attainable coverage ceiling (post-L2 legs on a mapped market): B200 **29.5%**, STANDARD **6.4%** — both under the 60% item-2 gate.
- Forward question-class flow: **1 leg in 7d** → 40.4 years to 300 legs.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow:** no movement. Refuted 12-06 on fill rate (9.4% sell-side reach at our booked level within 1h, 0.57 fills/day vs 6.7/day needed); no new shadow artifact today.
2. **STANDARD fill adjudication:** still **0.0% (day 29)**, 0 of 10,243. Attainable ceiling 6.4% (B200 29.5%) vs the 60% gate → the gate cannot fire on either lane; question flow 1 leg/7d. Unchanged.
3. **$100 clip cap:** no new entry since 12-02, **0 open $100 legs**, forward clock stalled at 6/40 filled. The tier is dormant because the v73/v77 caps bind at $25/$18 — nothing left to cap.
4. **ML objective re-point:** observe report rebuilt 08:16 UTC today — `NOT_ESTABLISHED`, 11,924 settled observations, **0 hits of 15 nominal tests** (0.75 expected by chance); no ML code or artifact landed since 12-10. Card `ml-u1` still In Progress.
5. **LIP:** live menu **7,681 → 9,230** programs; **0 above the $0.0131 gate**; max live ceiling **0.010729** (KXAAAGASM-26DEC31-3.40, 24h, $515 pool) unchanged. Measured ledger **0.0000874 $/contract-hour** over 61,867 counted hours (604 programs) = **150× below the gate**; best measured program ceiling 0.001120 = 11.7× below; quote-universe overlap 693 programs, max 0.001120. **DECISION: CLOSE.**

One lane-B note, unchanged: the STANDARD union merge block still reports the off-spec first-snapshot statistic (`unionRefutation` fired=true, +0.28c) beside the reader's pre-registered widest bucket (−1.26c, NOT REFUTED). `scripts/standard-fill-stamp-merge.py` is untouched. `rec-1e132e9616a2` is approved-unapplied and the VOID ask `rec-afc0db64dd60` is pending in the inbox — do not implement the 12-15 ask.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (read 2026-12-16, newest **Dec 15**): `/v2/positions` rows now carry a `metadata` object (module `v1_ctf`/`binary`/`neg_risk`/`combo`/`directional`, `module_id` 0–4, `instrument` kind/index on directional). **No fee, deprecation or liquidity-program change.** Still ahead: Dec 18 crypto taker delay 150→100ms; Dec 29 `book.hash` → `""` and max-only pUSD approvals.
- **Kalshi changelog** (read 2026-12-16, newest **Dec 17**): IOC ExecutionReport `Text 58`, per-leg slippage caps on margin exit triggers, `subaccount` on margin order cancel/amend, `strike_period` omitted on non-strike events, error-model declaration, limit clamping on RFQs/quotes/multivariate, order-group multipliers. **No fee change (maker fee still 0) and no incentive-program change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, re-read): **0 of 9,230** live/upcoming programs above gate; measured 150× below. Nothing reopens.
- **Reddit:** blocked from this host — `old.reddit.com/r/Polymarket/new/.rss` returns a 200 interstitial ("Welcome to Reddit"), zero feed entries. Community change detection unavailable today.
- **arXiv q-fin.TR** (read 2026-12-16): newest submission is still `2612.21695` (2026-12-14, equity-LOB mid-price forecasting — not a prediction-market population, already logged 12-15). No new transferable paper.
- **GitHub** (created since 2026-12-13): `idk-life-man/polykelly` (2026-12-14, MIT) — correlated Kelly sizing over prediction-market portfolios with mutually exclusive negative-risk events; **transfer review:** it imports a wallet's open positions, sets correlations by hand, assumes the stakes are choosable, and has **no fill model** — its population is discretionary multi-market books (elections, BTC ladders), not a copy book. Our own open-book concentration is already measured (14 markets ≥10 legs = 63% of open notional) and the leg-cap counterfactual LOSES, and with filled excess ≈ 0±3pp there is nothing for a correlated-Kelly audit to size today. Read-for-ideas only, no rule. Also `warfield2016/prediction-market-calibration` (12-15, MIT, Brier calibration of Polymarket prices — price-already-contains-it is our closed ML result); unlicensed repos (`DecayDecay/prediction-markets-arbitrage`, `noboyorg/quorum`, `aledminc/Terminal`) are read-only.

---

## 4. Ranking

1. **No RuleSet change today.** No filled cell clears the standing bar (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds): 0 of 5 bands has CI low > 0, and the 07:40 read's only near-cell (0.40–0.60 short-TTR) is +12.0% CI [−12.4, +37.4], 0/20 seeds. **Unlock:** any filled band clearing that bar at its own n (07:40 priced 0.40–0.60 at n≈345 ≈ 249 d); refuted by no filled cell ever clearing it.
2. **Item 2's 60% gate is structurally unreachable — Lane A question, not a proposal today.** Attainable coverage is 29.5% (B200) / 6.4% (STANDARD) and question flow is 1 leg/7d. The inbox already carries the two Lane A asks that address the measurement (re-base the 0.40–0.60 gate `rec-fdbfbedff681`; VOID the union reversal `rec-afc0db64dd60`), both pending — do not stack a third.
3. **Watch item, no action: forward flow is migrating to the worst filled vertical.** BANKROLL_200 7d flow is **50% esports** (55 of 110 legs) vs **12.9% over 30d** (84 of 653), against a filled esports cell at −40.4% CI [−64.9, −8.4], ex-top3 −49.8%. The esports cut itself is a CLOSED decision (`standard-esports-bleed`: no cut, trigger retired) and is not re-proposed. **Unlock:** esports holding ≥40% of 7d B200 flow while the filled esports cell stays CI-negative at n≥150 with ex-top5 < 0 → a priced Lane A inflow gate. **Refuted by:** the filled esports cell turning CI-non-negative, or esports' 7d share falling back under 20%.

---

## Reproduction

```
python3 scripts/profit-path-research.py                     # refreshes data/profit-path.json
python3 scripts/profit-research-20261216.py                 # today's derivations, 7/7 self-checks
python3 scripts/profit-delta-daily.py --hours 30            # the 9 new verdicts
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
```
