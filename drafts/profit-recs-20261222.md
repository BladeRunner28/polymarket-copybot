# The +25 "swarm" boost is one wallet's repeat fills — and it is the whole live-era loss

http://192.168.1.10:3013/drafts/profit-recs-20261222

**Date:** 2026-12-22 07:40 CST · **RuleSet in force:** v81 (v79 band-only revert of the 0.40–0.60 relax; v80 `shortTtrPremiumBandFactor` 4→2; v81 `c200BandClipCaps` "0.0-0.2:5,0.20-0.40:5")
**Instrument (committed with this file):** `scripts/profit-20261222.py` — read-only, DB `mode=ro`, **17/17 self-checks PASS**; `label-basis-stdout-census.py` → **RESULT: PASS**
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk (never × entryPrice). Level = one deduped leg (first per bot|wallet|market|outcome by `openedAt`). CIs = market-clustered bootstrap, 2,000 draws, seed 7 (95%). `hit%` = EXIT sign (`realizedPnl > 0`) unless the line says **OUTCOME** (hit = `OutcomeReview.finalOutcome` matches the leg's token; break-even hit rate = entry price). Clock = entry vintage (`openedAt`). Read at 2026-12-22 13:59 UTC.

---

## 0. The one paragraph

**The three overnight corrections are executed (v79/v80/v81; nothing else in the RuleSet moved). With those settled, today's measurement points at a mechanism that has nothing to do with bands: the scorer's flat +25 "Swarm Detected" boost is not a crowd signal at all — it is ONE wallet's repeat fills.** In the live era (C-200 filled, post-v68, clip<$90) the 51 swarm-tagged legs are **−$266.58 (−40.5% ROI)** on $658.17 — 19.1% of the cost and **135.6% of the loss** — while the other 271 legs read **+$70.01 (+2.5%)**. On the basis-independent outcome measure the swarm cell is **−13.97pp, CI [−24.81,−1.36] (n=40)** against **+0.46pp CI [−5.15,+6.11]** for the rest. And the trigger is not what its reason string says: reconstructing the exact live query at every decision's clock, all 51 legs had **exactly one distinct wallet** in the preceding hour (3–35 fills of the same market/outcome/side), and across all **1,077** live-era C-200 paper decisions **zero** had ≥3 distinct wallets (distribution 0:6, 1:1,059, 2:12). The +25 also moves size: with `walletQualityInSize=0`, sizeScore = (copyScore − wallet×0.3)/0.7, so +25 copyScore is +35.7 sizeScore points — 27 of the 51 booked the $17.99 top tier. **Rec 1: re-key the boost to ≥3 DISTINCT wallets (today a no-op that deletes this population) or zero it.** Second, the STANDARD lane's December is CI-negative on the outcome basis — **−15.43pp CI [−23.34,−7.16] on n=75**, −$296.16 (−35.9% ROI) over 21.6 d = −$13.72/day — and its 30d reads −7.58pp CI [−14.68,−0.08] on n=120; **Rec 2: pause STANDARD new entries.**

---

## 1. What changed in 24 h

| RuleSet | created (UTC) | change |
|---|---|---|
| v79 | 10:06:34 | `c200SkipBandRange` `""` → `"0.4-0.6"` — band-only revert; `c200MainPathMinEntryPrice` stays 0.2 |
| v80 | 11:05:09 | `shortTtrPremiumBandFactor` 4 → 2 |
| v81 | 11:05:27 | `c200BandClipCaps` `"0.20-0.40:5"` → `"0.0-0.2:5,0.20-0.40:5"` |

Script §A verifies these are the ONLY field diffs since v78. One settled leg has been opened under v81 (11:50:07 UTC, filled, −$4.96); everything else that settled today opened under v78/v79 — **so there is no post-v81 read yet, and no band is changed by this review.**

| live-era C-200 filled (post-v68, clip<$90) | 12-21 | today (13:59 UTC) | delta |
|---|---|---|---|
| all legs | n=308, $3,371.80, −$146.50 (−4.3%) | **n=322, $3,444.38, −$196.57 (−5.7%)** | 14 legs, −$50.07 |
| outcome (labelled) | n=288, −0.70pp CI [−5.94,+4.38] | **n=299, −1.47pp CI [−6.55,+3.31]** | unchanged direction |

---

## 2. The mechanism: a counter that counts rows, not wallets

- **Code.** `src/lib/scoring/trade.ts:211-214`: `if (input.swarmCount && input.swarmCount >= 3) { copyScore += 25; reasons.push("Swarm Detected: N top wallets taking this side in the last hour") }`.
- **Input.** `scripts/score-trades.ts:513`: `prisma.observedTrade.count({ where: { marketId, outcome, side, timestamp >= now-1h, observationOnly: false } })`. It counts **rows** — any copy-eligible wallet, any number of repeats. No `distinct walletAddress`, no top-wallet filter.
- **Reconstruction (§C, the same predicate over the 60 minutes ending at each decision's `createdAt`)**:
  - 51/51 live-era swarm-tagged filled legs: **distinct wallets = 1**; row counts 3–35 (12 legs at 3 rows, 6 at 4, 7 at 5, 6 at 6, 5 at 7, … one at 35).
  - ALL 1,077 live-era C-200 paper decisions: distinct-wallet distribution in the window = {0: 6, 1: 1,059, 2: 12} → **decisions with ≥3 distinct wallets = 0**.
- **So the boost has never fired on a multi-wallet cluster in the live era.** Every firing is one wallet re-offering the same market/outcome/side inside an hour — the same re-offer shape the tuning review counts as coalesced `[DEDUPE]` lines. The reason string ("N top wallets") is false for every leg it has ever fired on.
- **Prior.** The 2026-09-13 scoring-features-evidence review rated the swarm term **C — "UNSUPPORTED & OVER-WEIGHTED"** ("a flat +25 … larger than any single component's maximum contribution except walletQuality … A/B it against our own tape before trusting it"). This is that A/B.

---

## 3. The cell: 19.1% of live-era cost, 135.6% of its loss

**Live era = C-200 filled, deduped, `openedAt >= v68` (2026-10-27 15:06 UTC), clip < $90**

| cell | n | cost | P&L | ROI | OUT n | hit% | mean px | excess | CI (pp) |
|---|---|---|---|---|---|---|---|---|---|
| swarm tagged | 51 | $658.17 | −$266.58 | −40.5% | 40 | 20.0% | 0.340 | **−13.97** | [−24.81, −1.36] |
| non-swarm | 271 | $2,786.21 | +$70.01 | +2.5% | 259 | 44.4% | 0.439 | +0.46 | [−5.15, +6.11] |
| **live total** | 322 | $3,444.38 | −$196.57 | −5.7% | 299 | 41.1% | 0.426 | −1.47 | [−6.55, +3.31] |

**Shadow: ex-swarm the live-era filled book is +$70.01 (+2.5%) vs −$196.57 (−5.7%).** Swarm = 19.1% of cost, 135.6% of the loss.

Wider populations (§B):
- **All fill-adjudicated C-200 filled (all eras, deduped):** n=513, $6,788.88, −$1,012.37 (−14.9%), OUT n=466 +1.23pp CI [−2.68,+5.47]. Swarm 88 legs −$1,103.11 (−44.0%), OUT n=59 −10.12pp CI [−20.25,+1.22]; non-swarm 425 legs +$90.74 (+2.1%), OUT n=407 +2.88pp CI [−1.42,+7.09].
- **Last 30d (opened ≥ now−30d):** all n=207, $2,082.57, −$303.29 (−14.6%), OUT n=195 −1.37pp CI [−7.46,+4.62]; swarm n=33, $433.28, −$293.26 (−67.7%), OUT n=27 −13.81pp CI [−27.21,+1.91]; non-swarm n=174, −$10.03 (−0.6%), OUT n=168 +0.63pp CI [−6.06,+7.43].

**By lane (live era):**
- `main`: 92 legs, $1,094.07, −$283.94 (−26.0%), OUT n=72 −1.50pp CI [−11.26,+8.52]. **Swarm 48 legs −$254.27 (−40.1%), OUT n=37 −13.94pp CI [−25.31,−1.41]**; non-swarm 44 legs −$29.67 (−6.4%), **OUT n=35 hit 57.1% vs px 0.455 = +11.64pp CI [−2.63,+25.96]**.
- `short_ttr`: 230 legs +$87.37 (+3.7%); swarm 3 legs (tiny). The boost is a main-path phenomenon.

**By band (live era, swarm vs non-swarm):**
- `0.20-0.40`: swarm 40 legs, $546.38, −$194.53 (−35.6%), OUT n=32 **−11.97pp CI [−24.34,+1.00]**; non-swarm 116 legs +0.5%, OUT n=108 +0.19pp CI [−8.75,+9.43].
- `0.40-0.60`: swarm 6 legs −$7.88, OUT n=6 −29.54pp; non 27 legs −$19.72, OUT −2.05pp.
- `0.60-0.80`: swarm 2 legs +$6.86; non 91 legs +$1.93, OUT +0.77pp.
- `0.00-0.10` 1 leg −$50.00; `0.10-0.20` 2 legs −$21.03. Swarm legs sit in the band the book already loses (40 of 51 in 0.20–0.40).

**Sizing and score (§C):** the +25 is not just an admission gate, it is a size term. With `walletQualityInSize=0`, `sizeScore = (copyScore − walletQualityScore×0.3)/0.7` (trade.ts:353-357): +25 copyScore = **+35.7 sizeScore points**. Result: swarm mean clip **$12.91**, median **$17.99**, max $50, **27 of 51 at $17.99** (the `highScoreCapUsd` 18 tier); non-swarm mean $10.28, median $9.92. Journal copyScore (post-boost) median: swarm **92.9** vs non-swarm **61.5**.

**Admission counterfactual (§C):** base score = `adjustedCopyScore − 25` against the floor in force (70 if entry <0.20 else 80).
- would have been skipped: **41 legs, $504.09, −$238.53 (−47.3%)**, OUT n=33 −13.01pp CI [−24.96,+0.02]
- would still pass: 10 legs, $154.08, −$28.05 (−18.2%), OUT n=7 −18.49pp CI [−39.01,+11.74]
So 80% of these legs exist because of the +25; the 10 that survive the cut are just as negative (and would size lower without the boost).

**Where this is weak — stated before anyone asks:**
- **ex-largest swarm wallet** (0x52b7fc8a, 28 of 51 legs): n=23, −$85.78 (−22.0%), OUT n=14 **−6.66pp CI [−26.19,+15.63]** — point estimate survives, CI spans zero.
- **By month:** Nov 20 legs −$79.58, OUT n=19 −9.33pp CI [−25.39,+10.87]; Dec 26 legs −$179.17, OUT n=21 **−18.16pp CI [−32.19,−2.66]**; ex-Nov (= Dec) the same.
- **pre-v68 swarm** (earlier era): 27 legs, +$0.77 (+0.1%), OUT n=16 +0.49pp CI [−22.51,+25.57] — the swarm cell was NOT negative before v68; this is an era-specific failure, not a historical constant.
- **Label coverage:** swarm 40/51 (78%) vs non 259/271 (96%); the 11 unlabelled swarm legs are also negative — n=11, $189.39, −$34.92 (−18.4%) — so the OUTCOME read is not selecting a good tail.

---

## 4. STANDARD: the other CI-negative cell today

All STANDARD legs carry `fillStatus = NULL` (no fill adjudication), so the OUTCOME basis is its clean read (§D):

| window (opened) | n | cost | P&L | ROI | hit% | px | excess | CI (pp) |
|---|---|---|---|---|---|---|---|---|
| lifetime | 3,898 | $47,060.43 | +$1,205.76 | +2.6% | 54.1% | 0.534 | +0.61 | [−1.12, +2.37] |
| 90d (≥ 09-22) | 416 | $5,716.02 | +$0.30 | 0.0% | 42.3% | 0.430 | −0.73 | [−5.19, +3.69] |
| 30d (≥ 11-22) | 120 | $1,255.72 | −$161.55 | −12.9% | 28.3% | 0.359 | **−7.58** | [−14.68, −0.08] |
| Dec (≥ 12-01) | 75 | $825.21 | −$296.16 | −35.9% | 20.0% | 0.354 | **−15.43** | [−23.34, −7.16] |

- Dec realized −$296.16 over 21.6 d = **−$13.72/day**, 3.48 legs/day.
- **Not one wallet, not one band:** Dec ex-top-wallet −17.17pp CI [−25.83,−8.56] (n=61); Dec ex-top-2-wallets −12.93pp CI [−23.57,−2.44] (n=48); 16 distinct wallets; 0.10–0.20 −16.11pp (n=18), 0.20–0.40 −19.92pp CI [−30.05,−7.15] (n=31), 0.60–0.80 −16.89pp (n=19, CI spans zero).
- Swarm split: 30d swarm n=50, −$165.64 (−32.0%), OUT −10.89pp CI [−20.96,+0.71]; 30d non-swarm n=70, +$4.09 (+0.6%), OUT −5.22pp CI [−15.41,+5.39]; Dec non-swarm −10.90pp CI [−22.01,+1.53] (n=47). **Rec 1 explains only part of STANDARD's problem.**
- It holds **263 open legs / $2,836.68 / MTM −$427.10** and ~$11.1k principal in the Q1 plan; neither goal (C-200 $250/wk, ML $200/wk) targets it.

---

## 5. Recommendations (ranked by expected value)

### Rec 1 — LANE A — re-key the +25 swarm boost to ≥3 DISTINCT wallets (or zero it)

- **Hypothesis.** The +25 "Swarm Detected" boost is a single-wallet repeat-fill trigger, not a crowd signal, and the population it admits and top-sizes carries negative edge; re-keying the trigger to ≥3 distinct wallets (or zeroing the +25) raises expected P&L.
- **Measurement.** `scripts/profit-20261222.py` §B–C (prisma/dev.db mode=ro; C-200 filled deduped, live era post-v68 clip<$90; window reconstruction = the exact live `observedTrade.count` predicate). Swarm 51 legs: $658.17, −$266.58 (−40.5%), OUT n=40 excess −13.97pp CI [−24.81,−1.36]; non-swarm 271 legs: +$70.01 (+2.5%), OUT n=259 +0.46pp CI [−5.15,+6.11]; live total −$196.57 (−5.7%). Window: 51/51 swarm legs had 1 distinct wallet (3–35 rows); 0 of 1,077 live-era decisions had ≥3 distinct wallets. 41 of 51 (−$238.53) would not clear the admission floor without the +25; 27 of 51 booked $17.99.
- **Decision rule.** Re-key/remove iff (i) ≥99% of live-era swarm-tagged filled legs had <3 distinct wallets in the 1h window at decision time (today 51/51 = 100%; 0/1,077 ≥3), and (ii) the swarm cell's OUTCOME excess has CI95 upper < 0 at n ≥ 30 labelled (today −13.97pp CI [−24.81,−1.36], upper −1.36 < 0).
- **Refutation.** The hypothesis is wrong if the effect is one wallet or one month: today ex-0x52b7fc8a reads −6.66pp CI [−26.19,+15.63] (n=14) and ex-November reads Dec's −18.16pp CI [−32.19,−2.66] (n=21), so the point estimate survives both cuts but the wallet cut's CI spans zero; a forward read of ≥50 swarm-tagged filled legs with excess ≥ 0, or a rerun of the exact window query showing ≥3 distinct wallets on these legs, would overturn it and the ask should be withdrawn.
- **Expected effect on profit.** The live-era filled book ex-swarm is +$70.01 (+2.5%) vs −$196.57 (−5.7%): removes 19.1% of live-era filled cost and 15.8% of its legs (51/322). At the live-era rate = +$4.8/day; at December's swarm rate (−$179.17 over 21.6 d) = +$8.3/day; plus it removes top-tier sizing on the 10 legs that still clear the floor.
- **Cost.** ~1 h. Mechanics: change `scripts/score-trades.ts:513` from `count` to count of DISTINCT `walletAddress` (or add a `swarmMinDistinctWallets` rule field defaulting 3) and rename the reason to "N distinct wallets"; tests; new RuleSet version. **Proposal only — not applied.**

### Rec 2 — LANE A — pause STANDARD new entries (freeze at the current 263-leg book) until its outcome read clears

- **Hypothesis.** STANDARD's current intake is a negative-edge flow on the basis-independent measure and targets no goal; pausing it stops ~$13.7/day of realized bleed (December's rate) and stops adding legs to a 263-leg / $2,836.68 stranded book.
- **Measurement.** `scripts/profit-20261222.py` §D (STANDARD deduped, fillStatus NULL, outcome basis): 30d n=120, hit 28.3% vs px 0.359 = −7.58pp CI [−14.68,−0.08], realized −$161.55 (−12.9% ROI); Dec n=75, hit 20.0% vs px 0.354 = −15.43pp CI [−23.34,−7.16], −$296.16 (−35.9%) in 21.6 d = −$13.72/day, 3.48 legs/day. Breadth: ex-top-wallet −17.17pp CI [−25.83,−8.56] (n=61); ex-top-2 −12.93pp CI [−23.57,−2.44] (n=48); 16 wallets; three populated bands all negative.
- **Decision rule.** Pause iff trailing-30d OUTCOME excess ≤ −5pp with CI95 upper < 0 at n ≥ 100 (today −7.58pp, upper −0.08, n=120) AND the latest calendar month is CI-negative at n ≥ 50 (Dec −15.43pp CI [−23.34,−7.16], n=75).
- **Refutation.** Wrong if the December loss is one wallet or one league, or if the lane's longer record defends the recent intake: today ex-top-wallet and ex-top-2 stay CI-negative and all three populated bands are negative; the longer record (90d −0.73pp CI [−5.19,+3.69]; lifetime +0.61pp CI [−1.12,+2.37]) neither defends nor condemns the lane. A forward read of the next 100 settled STANDARD legs with excess ≥ 0, or an operator decision to keep the lane as a research/control lane, overturns this.
- **Expected effect on profit.** +$13.7/day at December's rate (+$5.4/day at the 30d rate); ~3.5 legs/day and ~$37/day of new risk removed; no legs added to the 263-leg / $2,836.68 (MTM −$427.10) book.
- **Cost.** 0.2 h (apply script setting `standardMaxOpenPositions` to 263 or a lane off-switch field). **Proposal only — not applied.**

**Ranking:** Rec 1 first — it is a mechanism fix that removes a measured CI-negative population from BOTH lanes, and its trigger is a literal code defect (rows counted, not wallets). Rec 2 second — larger recent dollars (−$13.7/day) but a coarser action on 75 December legs and a lane with a longer ~flat record; the operator may also prefer to keep STANDARD as a reference lane.

**Raised in the approvals inbox:** Rec 1 = `rec-7b517287d149` (Lane A), Rec 2 = `rec-734daf35013a` (Lane A).

---

## 6. IF YOU WEREN'T HERE

Re-key the +25 swarm boost to ≥3 distinct wallets (accepting that today it fires on 0 of 1,077 live-era decisions) and put the STANDARD new-entry pause to the operator in the same pass. Do not touch bands: the three overnight fixes already executed the pre-registered calls (0.4–0.60 reverted band-only, `shortTtrPremiumBandFactor` back to 2, sub-0.20 clip $5), and nothing else in the book clears a bar today.

---

## 7. Not proposed (measured dead ends — not re-litigated)

- **0.4–0.60 band skip:** restored by v79 (band-only, floor 0.2 kept). The post-hoc main/short-TTR lane split stays refused.
- **sub-0.20 block:** the pre-registered |t| ≥ 1.5 bar still holds; the approved v81 $5 clip is the live answer.
- **0.20–0.40 skip:** its non-swarm live-era outcome excess is +0.19pp CI [−8.75,+9.43] (n=108) and it is ~40% of flow — no cut.
- **Wallet demotion / selection:** the multiple-testing nulls stand (no wallet-side selector on the acted book; the swarm fix removes the single-wallet repeats through the TRIGGER, not through the wallet).
- **STANDARD stranded capital:** extending the stale exit to STANDARD is worth +$11 (already measured / closed).
- **TTR 24h floor:** withdrawn/inert (shadow verdict FLIP is inert on 0 of 1,182 band legs).
- **$100-tier:** legacy, no new legs.

---

## 8. Reproduction

```
cd ~/polymarket-copybot
python3 scripts/profit-20261222.py        # 17/17 self-checks PASS (read 2026-12-22 13:59 UTC)
python3 scripts/label-basis-stdout-census.py   # RESULT: PASS
```
DB: `prisma/dev.db` opened `mode=ro`. The DB is live: a rerun prints its own read time, and the counts move as legs settle.
