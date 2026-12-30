# The last pre-registered clock runs out: Dec esports hits n=151 and is REFUTED by its own clause (CI [−50.1, +10.4]) — no gate, no new pre-registration, RuleSet stays v83

http://192.168.1.10:3013/drafts/profit-research-20261230

**Date:** 2026-12-30 08:10 CST · **RuleSet in force:** v83 (created 12-26 02:04:43Z — unchanged 102 h) · **Entry:** 43
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 14:11Z), `scripts/profit-research-20261230.py` (new today, **25/25 self-checks PASS**, adds the pre-registration verdict block), `scripts/lip-ledger.py --fetch`, `scripts/ml-observe-read.py` (`.venv-ml`)
**Basis (unchanged from the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net = `realizedPnl − feeUsd − feeExitUsd`, stamped 572/572.

---

## 0. The one paragraph

**No RuleSet change.** Filled book **572 legs / $7,108.96 / −$1,090.21 / −15.30% CI [−39.1, +14.7]** (prev 566 / −$1,108.89 / −15.20%) — delta **+6 legs, +$18.68**, the first positive day in a week: **5 new verdicts** (3 winners / 2 losers, +$23.64: `dota2-yes-z10-game1` **+$11.02**, `dota2-yes-z10-game4` **+$13.73**, `cfb-okst-clmsn` **+$8.81**, two dota2 at −$4.96) plus **1 late-settled** −$4.96. Net of stamped fee ($275.43 = 3.88% of cost) **−$1,365.64 / −19.21% CI [−43.1, +10.9]**; ex-$100 −5.80% gross → **−9.24%** net. **The day's one event is a clock resolving to NO:** the December esports vintage reached its pre-registered **n≥150** bar today — **n=151, −22.0% CI [−50.1, +10.4], ex-top5 −12.9%** — and the clause it was written against reads *"refuted by that cell staying CI-non-negative at n≥150"*. The CI spans zero, so the cell is treated as noise: **no vintage-conditioned gate, no new pre-registration, the esports re-open is spent.** Standing cells unmoved: `$100` clip **23 / −$809.85 / −35.2% = 74.3% of the gross loss**, 6/40, 0 open, last tier leg **28.1 days** ago; question **−50.6% CI [−73.2, −17.4]**; sports +32.3% but **ex-top3 −19.0% CI [−41.1, +11.0]**; STANDARD adjudication **0.0%, day 43**; LIP **0 of 7,664**, CLOSE. Two Lane A proposals are pending on the user's desk (dota2 class block; re-base of the sub-0.20 probe bar). Externally: Polymarket's changelog is unchanged (newest **Dec 15**); Kalshi added **one** Dec 31 Margin-exchange entry (`halts_trading` on corporate actions) — zero margin paths in this stack → non-event; two new arXiv q-fin.TR papers (LOB forecasting; AMM sandwich), neither transfers.

---

## 1. The measurement

**Filled book: 572 / $7,108.96 / −$1,090.21 / −15.30% CI [−39.1, +14.7]. Δ +6 legs, +$29.77 cost, +$18.68.**

- **Δ identity:** 5 new verdicts (cost $24.81, **+$23.64, +95.3%**), all BANKROLL_200, all $4.96 clips, stamped 12-29 17:37Z ×2 / 19:40Z ×2 / 21:43Z ×1: `dota2-yes-z10` −$4.96, `dota2-yes-z10-game1` **+$11.02** (px 0.3104), `dota2-yes-z10-game3` −$4.96, `cfb-okst-clmsn` **+$8.81** (px 0.3604, main lane), `dota2-yes-z10-game4` **+$13.73** (px 0.2654). Plus 1 late-settled −$4.96 (`dota2-z10-legend1`, verdict 12-29 07:20Z, settled 16:41Z). **Lane split: new 4 short_ttr + 1 main, late 1 short_ttr.**
- **Net basis:** fee $275.43 → **net −$1,365.64 / −19.21% CI [−43.1, +10.9]**; ex-$100 gross −$280.36 → fee $164.04 → **net −$444.40 / −9.24%**.
- **Ex-$100:** 549 / $4,808.96 / −$280.36 / **−5.80% CI [−24.2, +14.6]**; ex-top1 −11.5% · ex-top3 −17.9% · ex-top5 −22.3% · ex-top10 −28.6%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **74.3% of the gross loss**; 0 open; clock **6/40**; last tier leg 12-02 12:29Z (**28.1 d**); 317 legs opened since 12-12, max clip $20, 40 legs ≥$10.

**Filled by band (0 of 5 clear the bar):** 0.00–0.10 n=24 **−72.1% CI [−99.9, −2.9]** · 0.10–0.20 n=59 −6.1% CI [−68.6, +75.0] · 0.20–0.40 n=263 −6.5% CI [−26.1, +13.3] · 0.40–0.60 n=111 −4.3% · 0.60–0.80 n=115 +2.0% CI [−11.8, +14.5].

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 58 / $1,561.39 / **−$789.34 / −50.6% CI [−73.2, −17.4]**, win 22.4% vs be 49.7%, ex-top3 −64.0%
- **sports:** 244 (+1) / $2,682.00 / +$865.56 / **+32.3% CI [−24.4, +92.2]**, win 45.5% vs be 35.2%, **ex-top3 −19.0% CI [−41.1, +11.0]**
- **esports:** 224 (+5) / $2,406.58 / **−$973.05 / −40.4% CI [−59.3, −15.0]**, win 32.6% vs be 49.5%
- **other:** 46 / $458.98 / −$193.38 / −42.1% CI [−71.5, +4.2]

**Fill-adjudication coverage (settled legs):** B200 **1,657 / 3,704 = 44.7%** (575 filled) · STANDARD **0 / 10,292 = 0.0% — day 43** · ceilings 29.7% / 6.4% (both < 60% gate). Question forward flow 3 legs/7d (B200) + 1 (STANDARD).

**RuleSet eras, filled:** v78 54 / −$120.91 · v79 1 / −$20 · v81 2 / +$5.10 · v82 20 / +$6.26 · **v83 37 / $193.52 / −$93.66 / −48.4%** (31 → 37). Pooled v78+ **114 / $654.32 / −$223.21 / −34.11%**.

**Lane split (filled, gross → net):**

- **main** 137 / $3,752.82 / −$1,172.37 / **−31.2% CI [−69.1, +17.5]** → fee $167.15 → **net −$1,339.52 / −35.69% CI [−73.6, +13.2]**
- **short_ttr** 435 / $3,356.14 / **+$82.16 / +2.4% CI [−20.6, +29.4]** → fee $108.28 → **net −$26.12 / −0.78% CI [−23.7, +26.0]**
- The gross/net sign flip is unchanged from yesterday (fee = 3.2% of the lane's cost); **no cell in the filled book is net-positive.**

### 1a. The one clock that resolved — Dec esports at n≥150

| reading | value |
|---|---|
| n | **151** (bar 150) |
| ROI | **−22.0%** |
| CI95 | **[−50.1, +10.4]** (half-width 30.2 pp) |
| ex-top5 | −12.9% |
| clause | *"…CI-negative at n≥150 with ex-top5<0 → a new vintage-conditioned pre-registration; refuted by that cell staying CI-non-negative at n≥150"* |
| verdict | **REFUTED** — CI spans zero, esports cell treated as noise |

- **Hypothesis:** the December esports vintage is a distinct, losing population worth a priced Lane A inflow gate.
- **Measurement:** n=151 / $1,014.20 / −$222.72 / −22.0% CI [−50.1, +10.4], ex-top5 −12.9%; Nov vintage was −64.0% CI [−86.6, −27.5] on 37 legs, Oct −44.0% on 30.
- **Decision rule (pre-registered):** write the gate only if the cell is CI-negative at the bar.
- **Refuted by:** the clause's own condition — met today. **Consequence: the esports-vintage re-open is spent; a future esports gate needs a NEW condition, not a re-run of this one.**

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — 81 days to its own bar, esports-only.** 882 dispatches / 547 tape-silent / 335 analysable / 60 sell-side. Post-12-11 cutover **46/190 = 24.2%** (prev 44/181 = 24.3%), **2.47 fills/day → 81 days** to 200. By vertical: **esports 46/145, sports 0/32, other 0/10, question 0/3**.
2. **STANDARD fill adjudication — 0.0%, day 43.** 0 of 10,292; ceiling 6.4% vs 60% gate. Still trading (3 legs / 7d, $33.20; 87 / 30d); its 12-28 $20 leg at px 0.115 is still open with `fillStatus` null. Still the binding constraint on the sub-0.20 scope gap.
3. **$100 clip cap — implemented, dormant 28.1 d, refutation bar unreachable** (6/40; no leg ≥$90 since 12-02).
4. **ML objective re-point:** observe **13,518 obs / 3,872 markets** (prev 13,448 / 3,854), 13,444 settled, baseline net ROI **−5.886%**, **0 of 15** nominal tests clear zero → NOT ESTABLISHED.
5. **Kalshi LIP — CLOSE stands.** Live menu **7,664** programs (prev 8,082), **0 above gate**, max live ceiling **0.010729**, measured net **0.0000687 $/contract-hour** over 118,832 counted hours (960 programs) = **191× below the $0.0131 gate**. Feed 238,640 rows / 236,445 usable.

**Sub-0.20 read clock (pre-registered 30 filled since v81):** 18 legs, **8 filled / 8 settled, −$52.09**, 0.98 filled/day → **22.4 days**. (Pending proposal `apr-rec-a508a94ef4e7` would re-base this bar to non-dota2 legs.)

**Approvals pending (2, Lane A, both opened 12-29 — user's call, not executed here):** `apr-rec-5c588ce338eb` (apply the dota2 class block) and `apr-rec-a508a94ef4e7` (re-base the sub-0.20 bar if that block lands).

---

## 3. External — change detection only

- **Polymarket changelog (read 12-30):** newest entry still **Dec 15** (positions `metadata`). No new entry since yesterday; the Dec 18 (taker delay 150→100 ms, book `hash` → `epoch`/`seq`) and Dec 29 (max-only pUSD approvals) items were read and transfer-checked non-events on 12-29. No fee, endpoint or liquidity-program change.
- **Kalshi changelog (read 12-30): ONE new entry** — **Dec 31**: `GET /margin/corporate_actions` adds `halts_trading` to the `cash` and `split` terms (+ `halt_time` / `reopen_time` / `cash.adjust_mark_price`). *Transfer:* Margin exchange, and this stack touches **no** `/margin/*` path — `grep` finds zero margin endpoints in `scripts/` and `src/`; every Kalshi call goes to `api.elections.kalshi.com/trade-api/v2` (Predictions). **Non-event, no code change.** Carried: Jan 14 2027 breaking REST-`GET` move off `external-api.kalshi.com` (shared host exempt — we use the shared host).
- **Kalshi incentive_programs (via `lip-ledger.py --fetch`, 12-30):** 238,640 rows, 236,445 usable; live menu 7,664; **0 live programs clear $0.0131/contract-hour**; max live ceiling 0.010729 (`KXAAAGASM-26DEC31-3.40`, 24 h, $515 pool).
- **arXiv q-fin.TR (read 12-30): two new since 12-27.** **2612.47039** *TickSSM 4: Bounded-Drive Oscillatory State Space Models for Full Limit Order Book Microstructure Forecasting* (12-29) — 10-level L2 + book-delta encoder, foreign-asset stability, equities/futures universe, no prediction-market population, no fill model on our venue → **no transfer** (we have no 10-level L2 corpus for these markets and no forecasting arm in the book). **2612.46032** *PropAMMs: Liquidity Innovation and the Reincarnation of the Sandwich Attack* (12-29) — split-route slippage on onchain AMMs against stale quotes; **an AMM mechanism, not a CLOB**, and no order router here → **no transfer**. Both recorded as hypotheses only.
- **GitHub (51 repos created >12-28, 6 sampled):** `dmitrikras/poly-view` (MIT) Polymarket wallet/leaderboard analytics; `rivusglobal/agent-trading` (no standard licence) multi-venue bot framework with a Polymarket adapter; `Akbar-Anvarkhujaev/kalshi-polymarket-arbitrage-calculator` (no licence) cross-venue gap-after-fees calculator. **None transfers:** the arb line was measured to $154.76 of capacity on 12-20 and cross-venue gaps are sub-cost (corroborated 12-24); the frameworks are read-only ideas at best, and no repo carries Kalshi wallet attribution.
- **Reddit (r/Polymarket, r/Kalshi, r/algotrading Atom):** 404 / 429 — **blocked, day 13**. Community change detection still unavailable.

---

## 4. Ranking — where money can actually be made (with the bar that would prove it)

1. **Fee avoidance by maker entry (item 1) — still the only measured lever.** `short_ttr` **+2.4% gross** on 435 legs vs fee **$108.28 = 3.2% of cost** → **−0.78% net**; maker fee 0 recovers up to that 3.2pp on the same legs. Its shadow is **81 days** from its 200-leg bar and reaches fills only in esports (46/145 vs 0/32 sports) — the instrument is not yet producing verdicts.
2. **STANDARD fill adjudication (item 2)** — 0 of 10,292 (day 43), ceiling 6.4% vs the 60% gate; the single unlock for every STANDARD question and for the sub-0.20 scope gap.
3. **Sub-0.20 read clock** — 8/30 filled, 0.98/day → **22.4 days**; the only pre-registered read still accruing (and the one two pending proposals touch).
4. **Everything else: zero.** Dec esports **refuted today** (n=151, CI spans zero) — the esports re-open is spent; LIP 191× below gate with 0 of 7,664 live; ML observe 0 of 15; $100 tier dormant 28.1 d. **No cell in the filled book is net-positive** (main −35.69%, short_ttr −0.78%).

**Verdict: no change is justified today.** Unlock conditions: the sub-0.20 clock at 30 filled (~22 days), any fill verdict on STANDARD (none in 43 days), item 1's shadow reaching 200 sell-side legs (~81 days), or the user's decision on the two pending Lane A proposals.

---

## 5. Self-checks

**25/25 PASS** — the 23 carried checks plus three new ones for today's verdict block: *Dec esports cell has reached its n≥150 bar* (151), *Dec esports CI spans zero (the refutation clause)* ([−50.1, +10.4]), and the recompute bound against the artifact's esports n. Identity checks hold: delta legs 6 = 5 new + 1 late; delta pnl +$18.68 = +$23.64 + −$4.96; DB filled rows = artifact n = 572; fee stamped 572/572; no band cell has CI low > 0.
