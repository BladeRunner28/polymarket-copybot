http://192.168.1.10:3013/drafts/profit-research-20270101

# v84 removes 86% of the filled loss and 81% of the fill verdicts — the ex-dota2 filled book is −3.2% (n=354), and no rule change is justified today

**Date:** 2027-01-01 08:10 CST · **RuleSet in force:** v84 (active since 2027-01-01 00:05 UTC / 12-31 18:05 CST; `c200Blacklist` 13 entries, dota2 added) · **Instruments (committed with this file):** `scripts/profit-path-research.py`, `scripts/profit-research-20270101.py` (**21/21 self-checks PASS**), `scripts/lip-ledger.py --fetch`, `scripts/lip-jan1-daily-payout.py` (5/5 PASS), `scripts/ml-observe-read.py`

**Basis (every figure carries it).** cost = `simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl`, `status IN ('closed','resolved')` (TR-15 **OR**), `isDemo=0`, **GROSS of fee** unless marked NET (= realizedPnl − feeUsd − feeExitUsd, stamped 576/576); dedupe = first leg per (botId, wallet, marketId, outcome); clock = **entry vintage `openedAt`**, not settlement date; CI = market-clustered bootstrap, 2,000 draws, seed 7; verdict-arrival clock = `fillResolvedAt` (stated where used). Basis unchanged from 2026-12-31 — no definition moved today.

---

## 0. The one paragraph

**Nothing in the rule layer moved and nothing should.** RuleSet v84 is 14.1 h old, zero C-200 dota2 legs have been booked since, and the filled book is **byte-identical to yesterday: 576 legs / $7,138.73 / −$1,103.47 / −15.50% CI [−39.9, +14.3]** — **zero new filled-settled verdicts in 24 h**, the first zero-delta day in the 20-day ledger window (two new fills landed, both still open: elon @0.0534 $4.96 and elc-wat @0.6813 $9.92, both C-200). The day's measurement is what v84 just removed: **dota2 carried 222 of the filled legs for −$950.72 = 86.2% of the whole filled loss and 97.7% of the esports loss** (n=222, −39.9% CI [−58.6, −15.0]). What is left as the running book is **354 legs / $4,754.48 / −$152.75 / −3.2% CI [−37.0, +38.3]**, and **+$57.10 / +1.9% CI [−23.8, +31.6] ex-$100** — a positive point estimate whose CI spans zero, which is a reason to measure, not to act. The only filled cell whose CI still sits below zero is **question: 59 legs, −50.7% CI [−73.5, −17.9]** — and the lane holding most of it (STANDARD) is **0% fill-adjudicated on 10,352 settled legs (day 45)**. The consequence nobody has priced yet: dota2 supplied **81.1% of all fill verdicts in the last 14 days** (90 of 111), so the post-block verdict rate is **1.50 non-dota2 fills/day, not 7.9** — every forward clock that counts filled legs just got ~5× slower, and the re-based sub-0.20 probe (30 non-dota2 sub-0.20 fills) is at **1/30 at 0.21/day ≈ 140 days**, not the ~17 the 14-hour extrapolation suggests. **Ranking of actions today: none on the rule layer.** The unlock is named in §5.

---

## 1. The filled book, measured (all lanes, settled, deduped)

| | n | cost | gross | ROI | CI95 |
|---|---|---|---|---|---|
| **filled book today** | 576 | $7,138.73 | −$1,103.47 | −15.50% | [−39.9, +14.3] |
| prev day (12-31) | 576 | $7,138.73 | −$1,103.47 | −15.50% | [−39.9, +14.3] |
| — delta | **+0** | $0.00 | $0.00 | — | — |
| net of stamped fee ($276.17 = 3.87%) | 576 | $7,138.73 | −$1,379.64 | −19.33% | [−43.9, +10.2] |
| ex-$100 (gross) | 553 | $4,838.73 | −$293.62 | −6.10% | [−23.5, +15.3] |
| ex-$100 (net) | 553 | $4,838.73 | −$458.40 | −9.47% | — |

Delta decomposition: **0 new settled verdicts, 0 late-settled** since 2026-12-31 14:12Z. Two **open** fills arrived (elon-musk YES, $4.96 @0.05344, v84 era, sub-0.20; elc-wat NO, $9.92 @0.6813) — they enter the settled book only on close/resolve, so today's delta is a true zero, not a missing stamp.

**$100 clip:** 23 legs / $2,300 / −$809.85 / −35.2% = **73.4%** of the gross filled loss; 0 open; 6/40 forward; last tier leg **30.1 days ago** (326 legs opened since 12-12, max clip $20). New split today: **6 of the 23 are dota2 (−$600, 74% of the clip's loss)**; non-dota2 $100 legs are **17 / $1,700 / −$209.85 / −12.3%**.

**Bands (filled, CI):** 0.00–0.10 n=24 −72.1% [−99.9,−2.9] · 0.10–0.20 n=59 −6.1% [−68.6,+75.0] · 0.20–0.40 n=265 −6.9% [−26.9,+14.0] · 0.40–0.60 n=111 −4.3% [−25.6,+16.7] · 0.60–0.80 n=117 +1.6% [−11.5,+14.5]. Only the 0.00–0.10 cell is CI-negative, and n=24.

**Verticals (filled, CI):** question 59 / −$794.30 / **−50.7% [−73.5, −17.9]** · sports 247 / +$857.26 / +31.7% [−25.2,+93.1] (**ex-top3 −19.1% [−42.3,+8.8]**) · esports 224 / −$973.05 / −40.4% [−59.3,−15.0] · other 46 / −$193.38 / −42.1% [−71.5,+4.2]. Win/breakeven beside them: question win 22.0% vs be 49.3%; sports 45.3% vs 35.2%; esports 32.6% vs 49.5%.

**Lanes (filled, gross → net):** main 138 / −31.3% gross → **−35.78% net** CI [−73.5,+13.2]; short_ttr 438 / +2.2% gross → **−1.03% net** CI [−23.7,+27.3] (fee $108.78 = 3.2% of cost). Still no net-positive cell in the filled book.

---

## 2. What v84 changed: the decomposition it just performed

| population (filled, settled, deduped) | n | cost | pnl | ROI | CI95 |
|---|---|---|---|---|---|
| **dota2 (now blocked)** | 222 | $2,384.25 | −$950.72 | −39.9% | [−58.6, −15.0] |
| **ex-dota2 (the book v84 runs)** | 354 | $4,754.48 | −$152.75 | −3.2% | [−37.0, +38.3] |
| ex-dota2, ex-$100 | 337 | $3,054.48 | +$57.10 | +1.9% | [−23.8, +31.6] |
| ex-dota2 question | 59 | $1,566.36 | −$794.30 | −50.7% | [−73.5, −17.9] |
| ex-dota2 sports | 247 | $2,706.81 | +$857.26 | +31.7% | [−25.2, +93.1] |
| ex-dota2 esports | 2 | $22.33 | −$22.33 | −100% | — (n=2) |
| ex-dota2 other | 46 | $458.98 | −$193.38 | −42.1% | [−71.5, +4.2] |

- dota2 = **86.2%** of the whole filled loss, **97.7%** of the esports filled loss, **74%** of the $100-clip loss.
- Esports is now **2 filled legs** (both −100%); the vertical is effectively gone from the provable book, which retires the esports question without a new rule.
- Flow the block actually stops: last-7d C-200 legs **76 → 44 were dota2 (58%)**; ex-dota2 7d flow is **32 legs / $221.56** (question 8, sports 19, esports 1, other 4; 6 sub-0.20). C-200 throughput halved.

## 3. The clocks that just got slower, and the ones that did not move

**Fill-verdict arrivals (fillResolvedAt, filled, 14d).** 111 fills, **90 dota2 (81.1%)**, 21 non-dota2 → **1.50 non-dota2 fills/day** (last 7d: 43 / 34 dota2 / 9 non-dota2 = 1.29/day). Sub-0.20 among them: 15, non-dota2 3 → **0.21/day**.

- **Sub-0.20 probe, AMENDED bar (rec-a508a94ef4e7, effective on v84):** 30 filled **non-dota2** C-200 sub-0.20 legs from the v84 cut. Today **1/30** (the elon 0.0534 fill), 14.1 h elapsed. At the 14-day non-dota2 sub-0.20 rate (0.21/day) that is **~140 days**, not the 17 d a 14-hour extrapolation gives. The old bar (since v81) stopped at 10 filled, 8 settled, −$52.09 and is spent.
- **STANDARD (item 2):** 0 adjudicated of **10,352** settled legs = **0.0%, day 45**, still trading (3 legs/7d, $33.20, max clip $20; Dec −$312.96 on 86 legs, fillStatus all null). Forward question flow 9 legs/7d across both lanes → the class read is years out. Attainable ceiling unchanged: B200 30.0%, STANDARD 6.6% vs a 60% gate.
- **$100 clip (item 3):** dormant at 30.1 d, 6/40; the 12-26 recommendation to close it as implemented stands, and the dota2 block removed 6 of its 23 legs. Not re-raised.
- **Item 1 (maker shadow):** post-cutover **47/195 = 24.1%** sell-side reach, 2.18 fills/day → **92 d** to the 200-leg bar; post-cutover reach by vertical esports 46/145, sports 0/34, other 0/10, question 1/6. Closed on its refutation clause; the only vertical that filled was the one v84 just blocked, so the bar recedes further.
- **Item 4 (ML observe):** 13,578 observations / 3,886 markets / 13,520 settled, baseline net −5.864%, **0 of 15** tests hit → NOT_ESTABLISHED (prev 13,570 / 3,883).
- **Item 5 (LIP):** re-read 14:24Z: 238,496 feed rows / 236,273 usable; **live menu 6,822 (was 12,259), 0 above the $0.0131 gate, max live ceiling 0.002979 (4.4× below)**, measured net **0.0000642 $/contract-hour over 126,953 h (1,127 programs) = 204× below gate** → **CLOSE** stands.
- **v84 enforcement:** 2 C-200 legs booked since the cut (both non-dota2, one filled/open at 0.0534), **0 dota2**; v83→v84 diff is exactly `c200Blacklist` 12 → 13 slugs. v83 era static: 41 filled / $223.29 / −$106.92 (−47.9%); v78+ pooled 118 / $684.09 / −$236.47 (−34.57%).

## 4. External: one venue entry, priced and non-event

- **Polymarket changelog** (https://docs.polymarket.com/changelog.md, read 2027-01-01): newest entry still **Dec 15 2026** (positions `metadata`). No new endpoint, fee, deprecation or liquidity-program change.
- **Kalshi changelog + RSS** (https://docs.kalshi.com/changelog.md and /changelog/rss.xml, read 2027-01-01): **ONE new entry since 12-31** — "JSON WebSocket timestamps preserve microseconds" (pubDate 2026-12-31 15:17Z, effective **Jan 7 2027**): `orderbook_delta.ts`, `ticker.time`, `user_order.created_time/last_update_time/expiration_time` carry up to six fractional digits. *Transfer:* the repo holds **no Kalshi WebSocket reader** (grep of `scripts/`, `src/`, `rust-sidecar/src/`), the adapter is REST snapshot only → **non-event**. Carried: Jan 14 REST-`GET` cutover off `external-api.kalshi.com` (shared host exempt); the pending Lane-B ask `apr-rec-01ae981e6000` (raised 07:16 CST) already covers the one rust-sidecar constant.
- **Kalshi incentive_programs** (`scripts/lip-ledger.py --fetch`, 14:24Z): see §3. The live menu is now **entirely** the post-Jan-1 cohort (6,822 programs, every one under the daily-payout rule, max ceiling 0.002979 = exactly the ceiling yesterday's pricing computed for it), and the 12,259-program / 0.0074-ceiling pre-Jan-1 wave rolled off. Yesterday's call — the daily split is **ceiling-neutral** — is what today's menu confirms.
- **arXiv q-fin.TR** (export.arxiv.org, read 2027-01-01): five submissions since 12-29; all read, none transfers. **2612.49486** "The Cost of Waiting When Mean Reversion Fails to Pay…" (12-30): 100+ ETF/crypto pairs, 2008–2026 — prices covered 87% of the gap, a one-day-delayed position captured 11%, costs killed the rest. *Population is ETFs/crypto pairs, not prediction markets, and the fill model is not ours* → no import; it does **corroborate item 1's premise** (a historical gap is not a capturable edge). **2612.50826** execution games with power-law transient impact (theory, no venue) · **2612.50312** priority fees in CEX/DEX arb (no DEX here) · **2612.50316** solver-auction backup quality · **2612.49985** quadratic-Hawkes crash barriers — none touches a prediction-market CLOB.
- **GitHub** (api.github.com search, read 2027-01-01): **45 new repos** since 12-30. Read for ideas only: **thirdbrew/kalshi-favourite-bid-test** (MIT) — a forward paper test of resting bids on **non-sports, non-political** Kalshi favourites, rules pinned in code; **no readout yet** (scan paused 12-07) and the population is not ours → no transfer. **aseth23/prediction-market-pricing** (no licence → read-only) — NFL favourites vs sportsbook closing odds over 5,535 games: favourites won 66.3% vs 66.8% implied, −$0.22 per $5 after 1¢ + fee; live 12-23..31, 128 prices, only 4 cheaper than fair, **0 by ≥2¢**. *Corroborates* our sports cell (gross +31.7% but ex-top3 −19.1%): the edge is not in being right about favourites — **does not evidence** any rule.
- **Reddit** r/Polymarket, r/Kalshi `.rss` → 403 day 15; no community change detection.

## 5. Ranking and the unlock

1. **No RuleSet change today** (v84 is 14 h old; the block's own measurement says it removed 86% of the filled loss; the residual book is −3.2% with a CI spanning zero, and its only CI-negative cell needs adjudication that no rule can supply).
2. **No new gate, cap or size change** — the pre-registered cells that were open are all now either refuted, spent or dormant (Dec esports n=151 spent; the 7d-share gate refuted 12-21; item 3 dormant 30.1 d; item 1 closed on refutation).
3. **What would unlock one:** the ex-dota2, ex-$100 filled cell (**n=337, +1.9% CI [−23.8, +31.6]**) or the ex-dota2 question cell (**n=59, −50.7% CI [−73.5, −17.9]**) turning CI-excluding-zero on a **fresh post-v84 vintage** at n≥150 (the same bar that resolved the Dec esports cell — and note the bar-size lesson recorded 12-30). At **1.50 non-dota2 fills/day** that is ≥100 days; the unlock is measurement, not a proposal. Second unlock, cheaper: **item 2 adjudication coverage on STANDARD** (0% / 10,352), because that is the only way the +$1,535 book-level question claim becomes testable.
4. **Instrument repairs shipped today (Lane B), not proposals:** `scripts/lip-jan1-daily-payout.py` carried a self-check hard-coded to `2026-12-31` and would FAIL every day from today with `[FAIL] feed was fetched today (2026-12-31)` — a probe that cannot pass, reading as a broken instrument. Fixed to compare against the current UTC date; re-run: **5/5 PASS**. Revert: `git revert <this commit>` (one line in the check).

## 6. Self-checks

`scripts/profit-research-20270101.py` — **21/21 ALL PASS**, including: vertical partition = n; ex100 + $100 cost = book cost; vertical pnl sums to book pnl; STANDARD adjudication 0; delta legs = new verdicts + late-settled (0+0); delta pnl identity; DB filled rows = artifact n (576); no filled band CI-low > 0; ledger prev entry is 2026-12-31; frontier RuleSet v84; fee stamped on every filled leg; net ≤ gross; no 0.20–0.40 leg post-v81 above the $5 cap; over-cap sub-0.20 rows = the 4 pre-v83 C-200 + 1 STANDARD-scoped only; LIP verdict CLOSE; ML NOT_ESTABLISHED; pending approvals count = list (10); **dota2 IS in the active c200Blacklist**; **zero dota2 C-200 legs since v84**.
`scripts/lip-jan1-daily-payout.py` — 5/5 PASS. `scripts/profit-path-research.py` — re-run 14:10Z, artifact `data/profit-path.json` written.

**Approvals pending (10):** apr-rec-af98b2905218 (withdraw the 12-07 pay-the-offer approval) · apr-rec-ec9e76432ced (pre-register 0.6–0.8 ex-dota2 cell) · apr-rec-23cd5e4d1c33 (price copyScore floor) · apr-rec-7b65ca6e54c3 (wallet-vetting gates) · apr-rec-fa357f02949c + apr-calibration-dedupe-decision (calibration sample basis) · **apr-rec-01ae981e6000 (repoint rust-sidecar KALSHI_BASE before Jan 14, Lane B)** · apr-rec-d97ee65bc912 (MAX_TRACKED=25 copy-set cap) · apr-rec-cd32daaf4a83 (withdraw rec-23cd5e4d1c33) · apr-rec-bf221b8bb94f (v45 blacklist NULL-category bypass).
