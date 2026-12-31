http://192.168.1.10:3013/drafts/profit-research-20261231

# Kalshi's Jan 1 liquidity payout split is priced and ceiling-neutral — 0 of 5,365 newly covered programs clear the gate; the book, the clock and the three asks are otherwise unchanged

**Date:** 2026-12-31 08:10 CST · **RuleSet in force:** v83 (created 12-26 02:04:43Z — unchanged ~122 h) · **Entry:** 44
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 14:2xZ), `scripts/profit-research-20261231.py` (new today, **21/21 self-checks PASS**), `scripts/lip-jan1-daily-payout.py` (new today, **5/5 PASS**), `scripts/lip-ledger.py --fetch` (14:25Z), `scripts/ml-observe-read.py` (`.venv-ml`)
**Basis (unchanged from the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net = `realizedPnl − feeUsd − feeExitUsd`, stamped 576/576.

---

## 0. The one paragraph

**No RuleSet change.** Filled book **576 legs / $7,138.73 / −$1,103.47 / −15.50% CI [−39.9, +14.3]** (prev 572 / −$1,090.21 / −15.30%) — delta **+4 legs, −$13.26**: 4 new verdicts, 2 winners 2 losers, **all BANKROLL_200, zero esports**, plus nothing late-settled. Net of the stamped fee ($276.17 = 3.87% of cost) **−$1,379.64 / −19.33% CI [−43.9, +10.2]**; ex-$100 −6.10% gross → **−9.47%** net. **The day's one new fact is external and it does not move a single gate:** Kalshi's changelog now says a liquidity program starting on/after **2027-01-01** is scored and paid **per 24 h** from `start_date` with `period_reward` split into equal daily pools — same pool, same clock, so the $/contract-hour **ceiling is invariant** (identity ratio 1.000000) and **5,365 live programs** fall under it with **max ceiling 0.002979 (4.4× below the $0.0131 gate), 0 above gate**. Item 5 stays **CLOSE**. Standing cells unmoved: `$100` clip **23 / −$809.85 / −35.2% = 73.4% of the gross loss**, 6/40, 0 open, last tier leg **29.1 d** ago; question **−50.7% CI [−73.5, −17.9]**; sports +31.7% but **ex-top3 −19.1% CI [−42.3, +8.8]**; esports **−40.4% CI [−59.3, −15.0]** (Dec cell n=151, spent); STANDARD adjudication **0.0%, day 44**. A sibling review at 07:40 CST put three Lane A asks on the approvals page; **the approved dota2 block is now 24.3 h unapplied and zero dota2 legs have opened in that window** — the delay has cost nothing measurable so far.

---

## 1. The measurement

**Filled book: 576 / $7,138.73 / −$1,103.47 / −15.50% CI [−39.9, +14.3]. Δ +4 legs, +$29.77 cost, −$13.26.**

- **Δ identity:** 4 new verdicts (cost $29.77, **−$13.26, −44.5%**), stamped 12-30 16:11Z / 18:14Z / 20:16Z / 22:19Z: `will-bitcoin-reach-50k-december` $4.96 px 0.3054 **−$4.96** (main) · `epl-mun-sun` $4.96 px 0.3704 **−$4.96** · `nhl-buf-fla-spread-home-1pt` $9.92 px 0.6013 **+$6.58** · `nba-hou-gsw` $9.92 px 0.7213 **−$9.92**. **Lane split: new 1 main + 3 short_ttr, late 0.**
- **Net basis:** fee $276.17 → **net −$1,379.64 / −19.33% CI [−43.9, +10.2]**; ex-$100 gross −$293.62 → fee $164.78 → **net −$458.40 / −9.47%**.
- **Ex-$100:** 553 / $4,838.73 / −$293.62 / **−6.10% CI [−23.5, +15.3]**; ex-top1 −11.7% · ex-top3 −18.0% · ex-top5 −22.4% · ex-top10 −28.7%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **73.4% of the gross loss**; 0 open; clock **6/40**; last tier leg 12-02 12:29Z (**29.1 d**); 324 legs opened since 12-12, max clip $20, 40 legs ≥$10.

**Filled by band (0 of 5 clear the bar):** 0.00–0.10 n=24 **−72.1% CI [−99.9, −2.9]** · 0.10–0.20 n=59 −6.1% CI [−68.6, +75.0] · 0.20–0.40 n=265 −6.9% CI [−26.9, +14.0] · 0.40–0.60 n=111 −4.3% · 0.60–0.80 n=117 +1.6% CI [−11.5, +14.5].

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 59 (+1) / $1,566.36 / **−$794.30 / −50.7% CI [−73.5, −17.9]**, win 22.0% vs be 49.3%, ex-top3 −64.1%
- **sports:** 247 (+3) / $2,706.81 / +$857.26 / **+31.7% CI [−25.2, +93.1]**, win 45.3% vs be 35.2%, **ex-top3 −19.1% CI [−42.3, +8.8]**
- **esports:** 224 (0) / $2,406.58 / **−$973.05 / −40.4% CI [−59.3, −15.0]**, win 32.6% vs be 49.5%
- **other:** 46 / $458.98 / −$193.38 / −42.1% CI [−71.5, +4.2]

**Fill-adjudication coverage (settled legs):** B200 **1,668 / 3,715 = 44.9%** (579 filled) · STANDARD **0 / 10,292 = 0.0% — day 44** (still trading: 3 legs/7d $33.20, 15/14d, 84/30d; Dec −$312.96 on 86 legs, every `fillStatus` null) · ceilings 29.8% / 6.4% (both < 60% gate). Question forward flow 7 legs/7d (B200) + 1 (STANDARD).

**RuleSet eras, filled:** v78 54 / −$120.91 · v79 1 / −$20 · v81 2 / +$5.10 · v82 20 / +$6.26 · **v83 41 / $223.29 / −$106.92 / −47.9%** (37 → 41). Pooled v78+ **118 / $684.09 / −$236.47 / −34.57%**.

**Lane split (filled, gross → net):**

- **main** 138 / $3,757.78 / −$1,177.33 / **−31.3% CI [−69.2, +17.6]** → fee $167.39 → **net −$1,344.72 / −35.78% CI [−73.5, +13.2]**
- **short_ttr** 438 / $3,380.95 / **+$73.86 / +2.2% CI [−20.5, +30.5]** → fee $108.78 → **net −$34.92 / −1.03% CI [−23.7, +27.3]**
- **No cell in the filled book is net-positive.**

### 1a. The day's new external fact, priced — Kalshi's Jan 1 LIP payout split

`scripts/lip-jan1-daily-payout.py` (5/5 PASS), read off `data/kalshi-lip-programs.jsonl.gz` fetched 14:25Z:

- **Live menu = 12,260** liquidity programs, up from 7,664 yesterday (the Jan-1 upcoming wave posted).
- **5,365 start on/after 2027-01-01T05:00Z → daily-scoring rule.** Their ceilings: max **0.002979**, p99 0.002083, median 0.000292, **0 above the $0.0131 gate**.
- **6,894 started before Jan 1 → whole-period rule.** max 0.007385, **0 above gate**.
- **Ceiling identity:** top daily-rule program `KXONIONACT-30JAN01-28JAN01` — pool $1,001 over 168 h = 7 day-pools of $143; per-day ceiling **0.00297917** = whole-period ceiling **0.00297917**, ratio **1.000000**.
- **Hypothesis:** a payout-mechanics change reopens item 5.
- **Measurement:** same pool, same clock → identical ceiling; population max 4.4× below gate.
- **Decision rule:** reopen only if any live program's ceiling ≥ $0.0131.
- **Refuted by:** the gate comparison above — **0 of 12,259**. **Consequence: item 5 stays CLOSE; the change is a payout-timing change (daily pools, $0.01/user/day floor, one excluded snapshot now costs a day instead of a program).**

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — 88 days to its own bar, esports-only.** 889 dispatches / 550 tape-silent / 339 analysable / 61 sell-side. Post-12-11 cutover **47/194 = 24.2%** (prev 46/190), **2.28 fills/day → 88 days** to 200. By vertical: **esports 46/145, question 1/5, sports 0/34, other 0/10**.
2. **STANDARD fill adjudication — 0.0%, day 44.** 0 of 10,292; ceiling 6.4% vs 60% gate. Unchanged and still the binding constraint on the sub-0.20 scope gap.
3. **$100 clip cap — implemented, dormant 29.1 d**, 6/40, bar unreachable; no leg ≥$90 since 12-02.
4. **ML objective re-point:** observe **13,570 obs / 3,883 markets** (prev 13,518 / 3,872), 13,510 settled, baseline net ROI **−5.865%**, **0 of 15** nominal tests clear zero → NOT ESTABLISHED.
5. **Kalshi LIP — CLOSE stands.** Live menu **12,259** usable (prev 7,664), **0 above gate**, max live ceiling **0.007385** (the old 0.010729 `KXAAAGASM-26DEC31` expired), measured net **0.0000671 $/contract-hour** over 122,912 counted hours (960 programs) = **195× below gate**. Feed 243,378 rows / 241,177 usable.

**Sub-0.20 read clock (pre-registered 30 filled since v81):** 20 legs, **9 filled / 8 settled, −$52.09**, 0.99 filled/day → **21.3 days**. v83-era sub-0.20 clips **[4.205, 4.962]**, 0 over the $5 cap. The 5 over-cap rows since v81 are the closed legacy set (4 pre-v83 BANKROLL_200 at $17.37: 3 unfilled, 1 filled −$17.37) plus **1 STANDARD open leg at $20, px 0.115** (`will-bitcoin-dip-to-42k`, 12-28) — the $5 cap is C-200-scoped.

**Approvals:** 3 pending, all raised 07:47 CST by the 07:40 review — `apr-rec-af98b2905218` (withdraw the 12-07 pay-the-offer approval), `apr-rec-ec9e76432ced` (pre-register the 0.6–0.8 ex-dota2 cell as the only size candidate), `apr-rec-23cd5e4d1c33` (price the copyScore floor). **Approved-unapplied:** `apr-rec-5c588ce338eb` (dota2 class block), approved 12-30 13:49Z, **24.3 h**, RuleSet still v83, **0 dota2 legs opened since** → the delay's cost so far is $0.

---

## 3. External — change detection only

- **Polymarket changelog (read 12-31):** newest entry still **Dec 15** (positions `metadata`). No new endpoint, fee, deprecation or liquidity-program change.
- **Kalshi changelog (read 12-31): three new entries since 12-30** — **Jan 1 2027**: liquidity programs starting on/after Jan 1 scored and paid per 24 h, `period_reward` split into equal daily pools, $0.01/user/day minimum (**priced above: ceiling-neutral, 5,365 programs, 0 above gate**); **Jan 7 2027**: margin `POST /portfolio/intra_exchange_instance_transfer` + settlement-balance `_fp` semantics change; **Dec 31 2026**: `MarginCorporateAction.status` enum removal, `/margin/corporate_actions` window 7d→30d, `/margin/funding_history` `funding_amount` to 6 dp. *Transfer:* the last two are Margin and this stack touches no `/margin/*` path (zero matches in `scripts/`, `src/`; all Kalshi calls on `api.elections.kalshi.com/trade-api/v2`) → **non-events**. Carried: Jan 14 2027 REST-`GET` move off `external-api.kalshi.com` (shared host exempt).
- **Kalshi incentive_programs (via `lip-ledger.py --fetch`, 14:25Z):** 243,378 rows, 241,177 usable; live menu 12,259; **0 live programs clear $0.0131/contract-hour**; max live ceiling 0.007385.
- **arXiv q-fin.TR (read 12-31):** **no new papers since 12-29.** The newest two — 2612.47039 *TickSSM 4* and 2612.46032 *PropAMMs* — were read 12-30 and recorded no-transfer (no prediction-market population; no AMM router here).
- **GitHub (54 repos created >12-29; three read):** **`Dera219/loblint` (MIT, 12-31)** — an L2/L3 tape verifier with a "passive phantom-fill estimator" that explicitly ingests Polymarket CLOB JSONL; *transfer:* our own `data/l2-events` rows carry **ts + price_change only — no `seq`, `epoch` or `hash`** (verified in `scripts/record-l2.ts`), so a dropped message is indistinguishable from a quiet market, and **the error direction is knowable from construction: a lost print can only remove a touch, never invent one — item 1's 60 s reach rate is an undercount if gaps exist (conservative)**. No code import (we have no sequence numbers to verify against). **`AGilarde12/kalshi-calibration` (no licence, 12-30)** — 4,136 settled Kalshi markets, 1,049 events: **sub-10¢ contracts lost 69% after fees (CI 54–81%)**; 26 paper trades −4.7%. Corroborates (does not evidence) our sub-0.10 filled band at −72.1% (n=24). **`jorgealves96/polymarket-order-book-python` (no licence, 12-31)** — 12 five-minute BTC up/down books; not our population.
- **Reddit:** 403 on r/Polymarket and r/Kalshi `.rss` — **blocked, day 14**. Community change detection unavailable.

---

## 4. Ranking — where money can actually be made (with the bar that would prove it)

1. **Fee avoidance by maker entry (item 1) — still the only measured lever.** `short_ttr` **+2.2% gross** on 438 legs vs fee **$108.78 = 3.2% of cost** → **−1.03% net**; a maker fill at fee 0 recovers up to that 3.2 pp on the same legs. Its shadow is **88 days** from its 200-leg bar and reaches fills only in esports (46/145 vs 0/34 sports) — 1 leg of new reach in 24 h.
2. **STANDARD fill adjudication (item 2)** — 0 of 10,292 (day 44), ceiling 6.4% vs the 60% gate; the single unlock for every STANDARD question and for the sub-0.20 scope gap.
3. **Sub-0.20 read clock** — 9/30 filled, 0.99/day → **21.3 days**; the only pre-registered read still accruing.
4. **Flow in the 0.6–0.8 ex-dota2 cell** (the sibling review's R3, pending) — the only positive cell measured, at 0.72 filled legs/day; priced today at $1–3/day if the copyScore floor read fires. Highest upside, a read not a change.
5. **Everything else: zero.** LIP 195× below gate with 0 of 12,259 live and the Jan-1 mechanics change ceiling-neutral; ML observe 0 of 15; $100 tier dormant 29.1 d; Dec esports spent.

**Verdict: no change is justified today.** Unlock conditions: the sub-0.20 clock at 30 filled (~21 days), any fill verdict on STANDARD (none in 44 days), item 1's shadow reaching 200 sell-side legs (~88 days), the user's decision on the three pending Lane A asks, or any live Kalshi program clearing $0.0131.

---

## 5. Self-checks

**21/21 PASS** (`scripts/profit-research-20261231.py`) — the carried identities hold: delta legs 4 = 4 new + 0 late; delta pnl −$13.26 = −$13.26; DB filled rows = artifact n = 576; fee stamped 576/576; net ≤ gross; no band cell CI low > 0; STANDARD adjudication 0; lane split partitions the filled book; every BANKROLL_200 sub-0.20 leg opened under v83 books ≤ $5.25; over-cap rows are exactly the 4 closed pre-v83 legacy legs + the STANDARD-scoped open leg; pending-approval count matches the item list; dota2 is absent from the active `c200Blacklist` (block unapplied).
**5/5 PASS** (`scripts/lip-jan1-daily-payout.py`): feed fetched today; live menu non-empty; **no live liquidity program clears the gate**; daily-rule population partitions the live menu; daily ceiling = whole-period ceiling (ratio 1.000000).
