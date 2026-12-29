# No RuleSet change: the filled book lost $38.05 on 9 short-TTR legs, and the last net-positive cell in the book is now net-negative — every cell is negative after fees

http://192.168.1.10:3013/drafts/profit-research-20261229

**Date:** 2026-12-29 08:10 CST · **RuleSet in force:** v83 (created 12-26 02:04:43Z — unchanged 78 h, no new version) · **Entry:** 42
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 14:15Z), `scripts/profit-research-20261229.py` (new today, **22/22 self-checks PASS**, adds the per-lane NET market-clustered CI and the delta's lane split), `scripts/lip-ledger.py --fetch`, `scripts/ml-observe-read.py`
**Basis (unchanged from the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net = `realizedPnl − feeUsd − feeExitUsd`, stamped 566/566.

---

## 0. The one paragraph

**No RuleSet change today.** Filled book **566 legs / $7,079.19 / −$1,108.89 / −15.70% CI [−39.8, +13.9]** (prev 557 / −$1,070.84 / −15.20%) — delta **+9 legs, −$38.05**, all nine `short_ttr` / BANKROLL_200: **7 new fill verdicts** (16:57Z ×2, 19:00Z ×4, 21:03Z ×1, 6 losers / 1 winner, −$28.14) plus **2 late-settled** (−$9.91). Net of stamped fee ($274.36 = 3.88% of cost) **−$1,383.25 / −19.54% CI [−43.7, +10.1]**; ex-$100 −6.30% gross → **−9.67%** net. **The day's one new fact is the last positive cell closing:** `short_ttr` — yesterday's only net-positive cell at **+$4.65** — is today **−$35.08 / −1.05% CI [−24.8, +25.9]** on net, while still **+$72.29 / +2.2%** on gross. Its fee bill is **$107.37 = 3.22% of cost**, i.e. the whole gross edge sits inside the fee. **There is now no net-positive cell in the filled book** (main net −35.97%, CI [−73.6, +14.9]). That is a fee-basis statement, not a strategy statement — and it is the sharpest number item 1 (maker entry, fee 0) has had. Standing cells unmoved: `$100` clip **23 / −$809.85 / −35.2% = 73.0% of the gross loss**, 6/40, 0 open, last tier leg **27.1 days** ago; question **−50.6% CI [−73.2, −17.4]**; STANDARD adjudication **0.0%, day 42**; LIP **0 of 8,082** live, CLOSE. Externally: Polymarket added two entries to the changelog since yesterday — **Dec 18** (crypto taker delay 150→100 ms; order-book `hash` becomes `""`, replaced by `epoch`/`seq`) and **Dec 29** (only maximum pUSD approvals accepted, maintenance 15:00–16:00 UTC today) — both **transfer-checked to non-events** (`scripts/record-l2.ts` tracks books by `asset_id` and reads no `hash`/`sequence`; this stack places no live orders). Kalshi added two Dec 31 Margin-exchange entries (non-breaking). arXiv **2612.43433** (12-27) on fill-model realism and placebo tests is the day's only paper worth reading; transfer review in §3.

---

## 1. The measurement

**Filled book: 566 / $7,079.19 / −$1,108.89 / −15.70% CI [−39.8, +13.9]. Δ +9 legs, +$54.59 cost, −$38.05.** 1 of the 9 was a winner.

- **Δ identity:** 7 new verdicts (cost $44.66, −$28.14, −63.0%): NBA `nba-nop-tor` **+$6.58** at px 0.6013 ($9.92 clip) and `dota2-modus-legend1` **−$9.92** at $9.92 — both stamped 16:57Z; then 4 dota2 at $4.9620 (19:00Z): `navi-legion1` ×2, `yes-z10`, `yes-z10-game1`; then `yes-z10-game2` (21:03Z). Plus 2 late-settled at −99.9% (`dota2-modus-mnsp`, `elon-musk-of-tweets`, verdicts 12-28 13:05Z). Lane split of the delta: **new 7 short_ttr, late 2 short_ttr** — nothing landed in `main`.
- **Net basis:** fee $274.36 (3.88% of cost) → **net −$1,383.25 / −19.54% CI [−43.7, +10.1]**; ex-$100 gross −$299.04 → fee $162.97 → **net −$462.01 / −9.67%**.
- **Ex-$100:** 543 / $4,779.19 / −$299.04 / **−6.30% CI [−25.6, +16.1]**; ex-top1 −11.9% · ex-top3 −18.4% · ex-top5 −22.8% · ex-top10 −29.2%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **73.0% of the gross loss**; 0 open; clock **6/40**; 103 legs ≥$90 all-time, **last leg 12-02 12:29Z (27.1 d)**; 303 legs opened since 12-12, max clip $20.

**Filled by band (0 of 5 clear the bar):** 0.00–0.10 n=24 **−72.1% CI [−99.9, −2.9]** · 0.10–0.20 n=58 −5.9% CI [−69.6, +70.1] · 0.20–0.40 n=258 −7.5% · 0.40–0.60 n=111 −4.3% · 0.60–0.80 n=115 +2.0% CI [−11.8, +14.5].

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 58 (+1) / $1,561.39 / **−$789.34 / −50.6% CI [−73.2, −17.4]**, win 22.4% vs be 49.7%, ex-top3 −64.0%
- **sports:** 243 (+1) / $2,677.04 / +$856.75 / **+32.0% CI [−25.1, +93.7]**, win 45.3% vs be 35.1%, **ex-top3 −17.8% (ex-top3 −19.4% CI [−41.6, +10.0])**
- **esports:** 219 (+7) / $2,381.77 / **−$982.92 / −41.3% CI [−60.4, −16.0]**, win 32.4% vs be 49.8%
- **other:** 46 / $458.98 / −$193.38 / −42.1% CI [−71.5, +4.2]

**Fill-adjudication coverage (settled legs):** B200 **1,646 / 3,693 = 44.6%** (569 filled) · STANDARD **0 / 10,292 = 0.0% — day 42** · attainable ceilings 29.7% / 6.4% (both < 60% gate). Question forward flow 2 legs/7d (B200) + 1 (STANDARD).

**RuleSet eras, filled:** v78 54 / −$120.91 · v79 1 / −$20 · v81 2 / +$5.10 · v82 20 / +$6.26 · **v83 31 / $163.75 / −$112.34 / −68.6%** (22 → 31). Pooled v78+ **108 / $624.54 / −$241.89 / −38.73%**.

**Lane split (filled) — today's new read:**

| lane | n | gross | gross CI | fee | net | net CI |
|---|---|---|---|---|---|---|
| main | 136 | −$1,181.18 (−31.5%) | [−69.1, +19.4] | $166.99 | −$1,348.17 (−35.97%) | [−73.6, +14.9] |
| short_ttr | 430 | **+$72.29 (+2.2%)** | [−21.6, +29.1] | **$107.37** | **−$35.08 (−1.05%)** | [−24.8, +25.9] |

**The only clock moving:** Dec esports **n=146** / $989.39 / −$232.59 / −23.5% CI [−51.5, +9.6], ex-top5 −14.4% — **4 short of n≥150**, inflow 7.0 filled/day → **0.6 days** (tomorrow). Oct −44.0% (30) / Nov −64.0% CI [−86.6, −27.5] (37) unchanged.

### 1a. The day's new read — the fee is the whole gap between the only green cell and a red one

`short_ttr` gross **+$72.29 / +2.2%** on 430 legs; fee **$107.37 / 3.22%** of its $3,331.33 cost; net **−$35.08 / −1.05%**. Same 430 legs, same vintage, one line of accounting apart.

- **Hypothesis:** on this book the maker lane's edge is not a forecasting edge to be found, it is the **fee** (and the spread) already paid — maker fee on Polymarket is 0.
- **Measurement:** the $107.37 is stamped (`feeUsd` + `feeExitUsd`, 430/430 legs); item 1's shadow is the trade-side reading of the same cost and is at 44 sell-side fills post-cutover.
- **Decision rule:** unchanged from the approved item 1 — shadow-rested cohort beats crossed by ≥5pp ROI on ≥200 legs, CI excluding zero → ship maker as default dispatch.
- **Refuted by:** unchanged — the shadow failing to reach 200 legs in 30 days (currently **85 days** at 2.37/day), or a placebo control showing the reach proxy is not signal (§3).
- **Not proposed:** any rule change. A fee-rate lever does not exist on our side: the $107.37 is what the *taker* pays, and the book's dispatch is taker today.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — 85 days to its own bar, esports-only.** 868 dispatches / 542 tape-silent / 326 analysable / 58 sell-side. Post-12-11 cutover **44/181 = 24.3%** (prev 43/173 = 24.9%), **2.37 fills/day → 85 days** to 200. By vertical: **esports 44/141, sports 0/28, other 0/9, question 0/3** — the arm reaches liquidity only where the book already loses.
2. **STANDARD fill adjudication — 0.0%, day 42.** 0 of 10,292; ceiling 6.4% vs 60% gate. Still the binding constraint on the sub-0.20 read (STANDARD's own $20-at-0.115 question leg from 12-28 is still open, `fillStatus` null).
3. **$100 clip cap — implemented, dormant (27.1 d), refutation bar unreachable** (6/40; no leg ≥$90 since 12-02).
4. **ML objective re-point:** observe **13,448 obs / 3,854 markets** (prev 13,364 / 3,833), 13,376 settled, baseline net ROI **−5.929%**, **0 of 15** nominal tests clear zero → NOT ESTABLISHED.
5. **Kalshi LIP — CLOSE stands.** Live menu **8,082** programs (prev 7,767), **0 above gate**, max live ceiling **0.010729** (1.22× below $0.0131; `KXAAAGASM-26DEC31-3.40`, 24 h, $515 pool). Measured LEDGER net **0.0000699 $/contract-hour** over 114,922 counted hours (960 programs) = **187× below gate**. Feed 238,976 rows / 236,781 usable.

**Sub-0.20 read clock (pre-registered 30 filled since v81):** 16 legs, **7 filled / 7 settled, −$47.13**, 0.98 filled/day → **23.4 days**.

---

## 3. External — change detection only

- **Polymarket changelog (read 12-29): two entries since yesterday's read.** (a) **Dec 18**: crypto markets' taker delay lowered **150 → 100 ms**; the order-book `hash` becomes `""` and is replaced by `epoch`/`seq` on `book` and `price_changes`. *Transfer:* `scripts/record-l2.ts` keys books on `asset_id`, parses `bids`/`asks`/`price_changes`, and **reads no `hash` or `sequence`** — zero exposure; our traded verticals are not crypto and their delay is unchanged. Non-event, no code change. (b) **Dec 29 (today)**: only **maximum pUSD allowances** are accepted; partial-allowance wallets get orders rejected for insufficient allowance, maintenance 15:00–16:00 UTC. *Transfer:* this stack is paper — no order placement, no allowance to check. Non-event. No fee, endpoint-deprecation or liquidity-program change.
- **Kalshi changelog (read 12-29):** two new **Dec 31** entries, both Margin-exchange housekeeping — removed an unused `MarginCorporateAction.status` enum; `GET /margin/corporate_actions` window 7 → 30 days. Non-breaking, not on our surface. The carried **Jan 14 2027 breaking** change (REST `GET` off `external-api.kalshi.com`) is unchanged and already verified as a non-event (we call `api.elections.kalshi.com`, which the entry exempts).
- **Kalshi incentive_programs (via `lip-ledger.py --fetch`, 12-29):** 238,976 rows, 236,781 usable; live menu 8,082; **0 live programs clear $0.0131/contract-hour**; max live ceiling 0.010729.
- **arXiv q-fin.TR (read 12-29), new since 12-24:** **2612.43433** — *How Much Does the Fill Model Matter? Fill Realism, Volume Matching and Placebo Tests in Market-Making Simulations on Binance Perpetuals* (Sisodiya, 12-27). A depth-imbalance quote-skew looks **+341 USDT** under a naive fill model and **−191 USDT** once quotes are tick-aware with queue position; a volume-matched control shows most of the gain came from trading less; a **time-shifted placebo signal reproduces ~80%** of the residual improvement. *Transfer review:* different venue (Binance perps), different population (5-level snapshots + trades), different universe — **a hypothesis, not an import**, and it says nothing about our book's numbers. What it does give is an **instrument-design warning aimed exactly at item 1**: our shadow's sell-side test is a *tape-reach proxy* under a recorder with 542/868 tape-silent dispatches, i.e. weaker than the naive fill model this paper dismantles. The cheap pre-registered control it suggests (a time-shifted placebo: replay the same reach test on a mismatched window of the same asset) is **not built today** — it would need a read of the L2 corpus by asset-time, and item 1 is 85 days from its bar anyway. Recorded as a hypothesis; **no change**.
- **GitHub (58 repos created >12-27, sampled):** `RosenFFF/awesome-prediction-markets-osint` (MIT, created today) — a 212-item Chinese-language index of prediction-market/OSINT tooling (official SDKs, PMXT, Polywhaler whale-alert SaaS). It is an index, not a dataset: **no Kalshi wallet attribution** anywhere in it, so no reopening of the Kalshi copy lane; read-only, no transfer. The 8-repo audit already committed this morning (04:14) covers the named candidates (`dissonance-mcp`, `alpharadar-bot`, `tduic/prediction-market`, …) — all DROP.
- **Reddit (r/Polymarket, r/Kalshi, r/algotrading Atom):** 404 / login interstitial — **blocked, day 12**. Community change detection still unavailable.

---

## 4. Ranking — where money can actually be made (with the bar that would prove it)

1. **Fee avoidance by maker entry (item 1) — the prize is now quantified to the cent.** `short_ttr` gross **+2.2%** vs fee **3.22% of cost**; the lane is green before the fee and red after it. Maker fee 0 recovers up to that 3.2pp on the same legs. Its measurement is 85 days from its own bar and reaches fills only in esports — **so the ranking is: this is the only measured lever, and its instrument is not yet producing verdicts.**
2. **STANDARD fill adjudication (item 2)** — 0 of 10,292 (day 42), ceiling 6.4% vs the 60% gate. Unchanged; the single unlock for every STANDARD question and for the sub-0.20 scope gap.
3. **Dec esports vintage** — n=146, **4 short of 150, ~0.6 days**; the only pre-registered cell that resolves this week.
4. **Everything else: zero.** LIP 187× below gate with 0 of 8,082 live; ML observe 0 of 15; $100 tier dormant 27.1 days; cross-venue arb at $154.76 of measured capacity (12-20). **The book has no net-positive cell on a fee-inclusive basis today** — main −35.97%, short_ttr −1.05%.

**Verdict: no change is justified today.** Unlock conditions: Dec esports at n≥150 (~0.6 days), the sub-0.20 clock at 30 filled (~23 days), any fill verdict on STANDARD (none in 42 days), or item 1's shadow reaching 200 sell-side legs (~85 days).

---

## 5. Self-checks

**22/22 PASS** — the 21 carried checks unchanged, plus a new `net market-clustered CI` print per lane (short_ttr net **−1.05% CI [−24.8, +25.9]**, main −35.97% CI [−73.6, +14.9]) and a new **delta lane split** check that prints `new={'short_ttr': 7} late={'short_ttr': 2}` so the "all nine legs in one lane" claim is derived, not asserted. Identity checks hold: delta legs 9 = 7 + 2; delta pnl −$38.05 = −$28.14 + −$9.91; DB filled rows = artifact n = 566; no filled band cell has CI low > 0.
