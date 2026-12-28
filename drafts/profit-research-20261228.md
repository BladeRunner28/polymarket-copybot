# No RuleSet change: the filled book lost $44.64 in 24 h on 9 esports verdicts (8 of them one 13:05Z batch, 8 of 8 losers), and STANDARD — 0% fill-adjudicated — booked $20 at 0.115 in the exact band C-200 caps at $5

http://192.168.1.10:3013/drafts/profit-research-20261228

**Date:** 2026-12-28 08:10 CST · **RuleSet in force:** v83 (created 12-26 02:04:43Z — unchanged 54 h, no new version) · **Entry:** 41
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 14:20Z), `scripts/profit-research-20261228.py` (new today, **21/21 self-checks PASS**), `scripts/lip-ledger.py --fetch`, `scripts/ml-observe-read.py`
**Basis (unchanged from the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net = `realizedPnl − feeUsd − feeExitUsd`, stamped 557/557.

---

## 0. The one paragraph

**No RuleSet change today.** Filled book **557 legs / $7,024.60 / −$1,070.84 / −15.20% CI [−38.8, +15.7]** (prev 548 / −$1,026.20 / −14.70%) — delta **+9 legs, −$44.64**, every leg a $4.96 dota2 clip: **8 fill verdicts all stamped in one 13:05Z batch, 8 of 8 losers (−$39.68)**, plus 1 late-settled (−$4.96). Net of stamped fee ($272.68) **−$1,343.52 / −19.13% CI [−42.4, +11.9]**; ex-$100 −5.50% CI [−24.7, +16.7]. Standing cells unchanged: `$100` clip **23 / −$809.85 / −35.2% = 75.6% of the gross filled loss**, 6/40 forward, 0 open, last tier leg **26.1 days** ago; question **−50.4% CI [−73.0, −18.0]**; STANDARD adjudication **0.0%, day 41**. **The day's one new fact is a lane-coverage gap, not a new predictor:** STANDARD booked **$20 at px 0.115** on `will-bitcoin-dip-to-42k-december-28-january-3-2027` at 10:39Z — the first STANDARD sub-0.20 leg above $5 since v81, because the approved **$5 sub-0.20 cap is `c200BandClipCaps`, C-200-scoped**. I am **not** proposing to extend it: on the only number STANDARD has (paper, unadjudicated) its sub-0.20 cohort is **+85.4% over 640 legs / $7,375.63** (clip ≥$10: +78.8% on 325 legs), the mirror image of C-200's fill-confirmed **−72.1% CI [−99.9, −2.9]** on the same band. The tie-break is fill adjudication — item 2 — which is at **0 of 10,292**. Capping STANDARD on C-200's fill-confirmed loss would be the original error in reverse: acting on a population we cannot prove we held. Externally: Kalshi's changelog added a **Jan 14 2027 breaking change** (REST `GET` off `external-api.kalshi.com`; demo today) — checked, we never call that host; no Polymarket change; LIP 0 of 7,767 live; no new arXiv; Reddit blocked day 11.

---

## 1. The measurement

**Filled book: 557 / $7,024.60 / −$1,070.84 / −15.20% CI [−38.8, +15.7]. Δ +9 legs, +$44.65 cost, −$44.64.**

- **Δ identity:** 8 new verdicts, all stamped **12-28 13:05Z**, all BANKROLL_200, all dota2, **all $4.9620**, **0 winners** (−$39.68 on $39.70): `dota2-z10-modus` · `dota2-legend1-ggs` · `dota2-legend1-v2` · `dota2-legion1-yes` ×2 · `dota2-mnsp-4p` ×2 · `dota2-modus-mnsp`. Plus 1 late-settled (`dota2-p-synaps`, verdict 12-27 12:45Z, settled 15:53Z, −$4.96).
- **Net basis:** fee $272.68 (3.88% of cost) → **net −$1,343.52 / −19.13% CI [−42.4, +11.9]**; ex-$100 gross −$260.99 → fee $161.29 → **net −$422.28 / −8.94%**.
- **Ex-$100:** 534 / $4,724.60 / −$260.99 / **−5.50% CI [−24.7, +16.7]**; ex-top1 −11.2% · ex-top3 −17.8% · ex-top5 −22.3% · ex-top10 −28.7%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **75.6% of the gross loss** (denominator grew, the tier did not move); 0 open; clock **6/40**; tier dispatch 103 legs ≥$90 all-time, 20 since 11-11, **last leg 12-02 12:29Z (26.1 d)**, 289 legs opened since 12-12 with max clip $20.

**Filled by band (0 of 5 clear the bar):** 0.00–0.10 n=24 **−72.1% CI [−99.9, −2.9]** · 0.10–0.20 n=58 −5.9% · 0.20–0.40 n=251 −6.2% · 0.40–0.60 n=111 −4.3% · 0.60–0.80 n=113 +2.5%.

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — unchanged 15 days, no verdict since 12-13
- **sports:** 242 / $2,667.12 / +$850.17 / **+31.9% CI [−23.7, +94.9]**, win 45.0% vs be 34.9%, **ex-top3 −19.7% CI [−41.5, +9.6]**
- **esports:** 212 (+9) / $2,342.07 / **−$943.24 / −40.3% CI [−59.6, −14.2]**, win 33.5% vs be 50.5%
- **other:** 46 / $458.98 / −$193.38 / −42.1% CI [−71.5, +4.2]

**Fill-adjudication coverage (settled legs):** B200 **1,633 / 3,680 = 44.4%** · STANDARD **0 / 10,292 = 0.0% — day 41** · attainable ceilings 29.5% / 6.4% (both < 60% gate).

**RuleSet eras, filled:** v78 54 / −$120.91 · v79 1 / −$20.00 · v81 2 / +$5.10 · v82 20 / +$6.26 · **v83 22 / $109.16 / −$74.29 / −68.1%** (13 → 22 on today's batch). Pooled v78+ **99 / $569.96 / −$203.84 / −35.76%**.

**Lane split (filled):** main 136 / −$1,181.18 / **−31.5% CI [−69.1, +19.4]** (net −35.97%) · short_ttr 421 / **+$110.34 / +3.4% CI [−19.5, +31.4]** (net **+$4.65 / +0.14%** — the only net-positive cell in the book, and it is zero).

**The only clock moving:** Dec esports **n=139** (was 130) / $949.69 / −$192.91 / −20.3% CI [−49.0, +13.7], ex-top5 −10.4% — **11 short of n≥150**, inflow 7.6 filled/day → **~1.5 days**. Oct −44.0% (30) / Nov −64.0% CI [−86.6, −27.5] (37) unchanged.

### 1a. The day's new read — the $5 cap binds C-200 only, and STANDARD just used the hole

**STANDARD, 12-28 10:39Z: `will-bitcoin-dip-to-42k-december-28-january-3-2027` YES, px 0.1150, clip $20.00, status open, `fillStatus` NULL.** It is the **5th** sub-0.20 leg over $5 since v81 (4 C-200 at $17.37 pre-v83; 1 filled, −$17.37) and the **first STANDARD** one. v81's rule is `c200BandClipCaps = "0.0-0.2:5,0.20-0.40:5"` — the prefix is the scope; verified on the v81/v83 rows.

- **STANDARD is not dormant:** 7d 3 legs / $33.20 · 14d 24 / $297.81 · 30d 96 / $1,070.95, clips $4.00–$20.00; Dec settled **−$312.96 over 86 legs** (all `fillStatus` null).
- **Its sub-0.20 book is the opposite sign to C-200's:** STANDARD sub-0.20 settled **640 legs / $7,375.63 / +85.4%**; clip ≥$10 sub-0.20 **325 / $4,706.18 / +78.8%**. C-200's fill-confirmed 0.00–0.10 band is **−72.1% CI [−99.9, −2.9]** (n=24).
- **Both are the same decision seen from two sides of the adjudication wall.** One side has a fill verdict and loses; the other has no fill verdict and wins. Neither number can settle the question of whether STANDARD's $20 tail legs fill.
- **What would unlock a rule (named, not proposed):** item 2 fill adjudication on STANDARD, **or** a forward count of STANDARD sub-0.20 legs ≥$10 at **n≥30 with a fill verdict**. **Refuted by:** an adjudicated STANDARD sub-0.20 cohort at ROI ≥ 0 → no cap, STANDARD's tail stays at $20; an adjudicated cohort at ROI < 0 with CI excluding zero → a Lane A pre-registration to extend `c200BandClipCaps` to STANDARD, before/after on the booked clip.
- **Also fixed (Lane B, my own instrument):** the v83 self-check applied the C-200 cap to every lane and today failed on the STANDARD leg, reading a rule gap as a cap breach. Now scoped to `botId='BANKROLL_200'`, with the STANDARD over-$5 rows printed separately and labelled. Revert: one-line edit — restore the all-lane predicate in the `chk('every … sub-0.20 …')` line of this new script (nothing else in the deployed lane changed; `git revert` of this day's `profit research 2026-12-28` commit undoes all of it).

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — closed on its refutation clause (esports-only).** 854 dispatches / 318 analysable / 57 sell-side. Post-12-11 cutover **43/173 = 24.9%** (prev 42/165 = 25.5%), **2.44 fills/day → 82 days** to 200. Post-cutover by vertical: **esports 43/136, sports 0/26, other 0/9, question 0/2**.
2. **STANDARD fill adjudication — 0.0%, day 41.** Unchanged by design; now the binding constraint on section 1a. Question-class flow 2 legs/7d.
3. **$100 clip cap — implemented, dormant, close ask still unanswered.** No new data (last tier leg 26.1 d, 0 open, 6/40). Static: 23 / −$809.85 / −35.2% = 75.6% of the gross filled loss. **Unlock:** one leg booked ≥$90.
4. **ML objective re-point:** observe **13,364 obs / 3,833 markets** (prev 13,250 / 3,806), 13,290 settled, baseline net ROI **−5.856%**, **0 of 15** nominal tests clear zero → NOT ESTABLISHED.
5. **Kalshi LIP — CLOSE stands.** Live menu **7,767** programs (prev 7,871), **0 above gate**, max live ceiling **0.010729** (1.22× below $0.0131; `KXAAAGASM-26DEC31-3.40`, 24 h, $515 pool). Measured LEDGER net **0.0000711 $/contract-hour** over 110,839 counted hours (793 programs) = **184× below gate**.

**Sub-0.20 read clock (pre-registered 30 filled since v81):** 16 legs, **7 filled / 7 settled, −$47.13**, 1.14 filled/day → **20.2 days**.

---

## 3. External — change detection only

- **Kalshi changelog (read 12-28):** NEW entry — **January 14, 2027, breaking**: `external-api.kalshi.com` stops accepting REST `GET` (predictions + margin); move reads to `external-api-read.kalshi.com`. Demo host changes **today, Dec 28**. **Transfer check: zero hits for `external-api.kalshi.com` in `scripts/` and `src/`**; `lip-ledger.py` pages `api.elections.kalshi.com`, which the entry explicitly exempts ("no code change is needed"). Non-event.
- **Polymarket changelog (read 12-28):** newest still **Dec 15** (positions `metadata`). No fee, endpoint, or liquidity-program change.
- **Kalshi incentive_programs (via `lip-ledger.py --fetch`):** 238,558 rows, 236,367 usable; live menu 7,767; **0 live programs clear $0.0131/contract-hour**.
- **arXiv q-fin.TR (read 12-28):** newest submission still **12-24** (2612.40535 auto-deleveraging, 2612.40434 efficiency monograph) — already carried, nothing new.
- **GitHub (61 repos created >12-27, sampled 6):** `henry-NIE-FAN/longshot-lens` (MIT, 12-28) — Polymarket **crypto 15m** longshot EV model, Arbitrum-Sepolia anchoring, README says calibration "still collecting, target 400 clusters", no accuracy claim yet → different population, no fill model, **read-only, no transfer**. `florin-capris-trendinary/polymarket-research` (no licence — `NOASSERTION`), `kropplw/prediction-market-research` (empty repo), 3 BTC-15m bot shells. Nothing to read that changes a number.
- **Reddit (r/Polymarket, r/Kalshi, r/algotrading Atom):** 404 / 429 / login interstitial — **blocked, day 11**. Community change detection unavailable.

---

## 4. Ranking — where money can actually be made (with the bar that would prove it)

1. **Maker entry on the short-TTR lane** — the only net-positive cell in the book: short_ttr net **+$4.65 / +0.14%** (421 legs) vs main net **−$1,348 / −35.97%** (136). Item 1's shadow (43/173 = 24.9% post-cutover, esports-only, 82 days to 200) is the measurement; **refuted** as currently specified because it reaches fills only in the vertical that loses.
2. **STANDARD fill adjudication (item 2)** — now the single unlock for section 1a: 0 of 10,292 adjudicated, 96 % off the 60 % gate, attainable ceiling 6.4 % vs 60 %. Nothing about STANDARD can rank above its own untested entries.
3. **The Dec-esports vintage** — n=139, 11 short of 150, **~1.5 days**; the only cell that can flip a pre-registered rule today.
4. **Everything else: zero.** Cross-venue arb measured at $154.76 of on-the-table capacity (12-20); LIP 184× below gate with 0 of 7,767 live; ML observe 0 of 15; $100 tier dormant 26.1 days.

**Verdict: no change is justified today.** The measurement that would unlock one: Dec esports at n≥150 (1.5 days), the sub-0.20 clock at 30 filled (20 days), or any fill verdict on STANDARD (none in 41 days).

---

## 5. Self-checks

21/21 PASS — including `delta legs = new verdicts + late-settled` (9 = 8 + 1), `DB filled row count = artifact n` (557), `no filled band cell has CI low > 0`, `B200 sub-0.20 clips ≤ $5 × 1.05`. One check was **rewritten** today: the v83 cap check now applies to BANKROLL_200 only (v81's `c200BandClipCaps` is lane-scoped) and the STANDARD over-$5 rows print separately. A first run this morning failed 5 checks because `profit-path.json` was written at 14:11Z and the book settled another leg at ~14:20Z; re-running the artifact immediately before the read closed all five — the artifact and the DB must be read back-to-back on a live book.
