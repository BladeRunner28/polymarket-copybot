# The v77 relax is tracking its own expectation — but its exit test would revert it anyway, and the revert command would also drop the 0.20 floor

http://192.168.1.10:3013/drafts/profit-recs-20261217

**Date:** 2026-12-17 07:40 CST · **RuleSet in force:** v78 (applied 2026-12-17 13:05 UTC / 07:05 CST: `shortTtrPremiumBandFactor` 2 → 4; `c200SkipBandRange` still `""`)
**Instrument (committed with this file):** `scripts/profit-20261217.py` — read-only, **12/12 self-checks PASS**
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk (never × entryPrice). Level = one deduped bet (first leg per bot|wallet|market|outcome by `openedAt`). CIs = market-clustered bootstrap (2,000 draws, seed 7; seeds 1–20 for robustness). `hit%` = EXIT sign (`realizedPnl > 0`); the outcome basis (hit = `OutcomeReview.finalOutcome` matches the leg, break-even hit rate = entry price) is labelled wherever used. Clock = entry vintage (`openedAt`), except where the v77 pre-registration names `ruleSetVersion >= 77` (identical set here: all 32 cohort legs carry rv=77).

---

## 0. The one number

**The v77 0.40–0.60 relax has run for 3.88 days. Its own cohort is tracking its own expected volume, its ROI is inside its own catastrophe stop, and its pre-registered throughput arm cannot tell whether to keep or revert it.**

| v77 relax exit test (pre-registered 12-13, read once 12-27) | value |
|---|---|
| cohort (C-200, px 0.40–0.60, opened ≥ 2026-12-13 13:06 UTC) | 32 opened (8.24/d) |
| fill classes | **13 filled**, 17 unfilled, 2 null |
| settled-filled | n=13, $42.93, **−$3.56, −8.3%**, CI [−60.7, +45.4] |
| filled legs/day (change's own expectation: 3.9/d → n≈40–55 by 12-27) | **3.35/d** → 12-27 n≈**47** |
| keep bar | ≥6 filled/d **and** ROI ≥ −10% at n≥25 |
| revert trigger | ROI < −10% at n≥25 **or** throughput < 5 filled/d |
| **cohort reading of the throughput arm** | **3.35 < 5 → REVERT** |
| **lane-total reading** (stated purpose: 3.93 → ~7.8 filled/d) | **9.02/d post-v77** (35/3.88) vs 5.71/d pre-7d, 6.50/d pre-v77 high-fill 4d, 4.71/d pre-14d → **KEEP** |

The arm's wording names no population. The pre-registration's *measurement* paragraph describes the 0.40–0.60 cohort (and sets its expected n at 40–55, i.e. 3.9/d), while its *hypothesis* and its "3.93/day baseline" are lane-level — and the two readings give opposite verdicts. Worse, the revert trigger (5/d) sits **above the change's own expected rate (3.9/d)**: a cohort that delivers exactly what the pre-registration priced it to deliver lands in the revert arm. This is the same failure mode as the 0.40–0.60 filled sizing gate I flagged yesterday — a bar that cannot pass at its own expectation.

**And the revert command is not the revert the pre-registration describes.** `drafts/band-relax-prereg-20261213.md` says "revert `c200SkipBandRange` to `0.4-0.6` — (one field back)". `scripts/apply-v77-mainpath-floor-band-relax.ts --revert` writes **two** fields:

- `c200MainPathMinEntryPrice` 0.2 → **0** (the pre-registration calls the 0.20 floor "the load-bearing half"; the 25-leg cohort's loss was 100% in px<0.20, −$653.04)
- `c200SkipBandRange` `""` → `"0.4-0.6"` (the relax)

So a 12-27 revert executed with the documented command would also re-open C-200 main-path entries below 0.20. That is a trap, not a design choice: the same draft says "one field back".

---

## 1. What actually changed since yesterday (v78 ×2 — and what it is worth)

v78 went live at 13:05 UTC today: `shortTtrPremiumBandFactor` 2 → 4, so the C-200 short-TTR 0.60–0.80 clip moves $9.92 → **$19.84**. Priced on the realised filled cell:

- filled cell: n=103, $837.13, +$28.27, **+3.4%**, CI [−9.7, +16.6], ex-top-5 −0.4%, 0/20 seeds
- post-v77 fill rate for this cell: 4 filled / 3.88 d = **1.03/d**
- expected at $19.84: **+$0.67/leg**, CI [−$1.92, +$3.29] → **+$0.70/day**, CI [−$1.98, +$3.39]
- the doubling's delta vs $9.92: **+$0.34/leg, +$0.35/day** at the point estimate

Verdict on v78: it is a **±$2.7/day variance bet around a +$0.7/day mean**, 0.28% of the $250/day rung. Its pre-registered revert bar is 100 filled legs. Nothing to do about it either way — but do not mistake it for a lever. The same arithmetic on the whole filled lane: post-v77 costs **$47.6/day** deployed ($184.60 / 3.88 d, +$80.09 of which +$83.46 is ONE $20 dota2 leg). At that flow the $250 rung needs a +525% daily return; no band factor, clip or gate change touches that gap.

---

## 2. Edge attribution — the watch cells and the fresh vertical split

### 2.1 Watch cells (short-TTR C-200, filled, cost = $ at risk)

| cell | 12-16 read | today (12-17) | legs since 12-16 13:40Z |
|---|---|---|---|
| 0.40–0.60 | n=80 / +12.0% / CI [−12.4,+37.4] / ex5 +1.4% | **n=82 / +9.7% / CI [−12.7,+34.9] / ex5 −1.4%** | dota2-z10-synaps +$3.45; nba-cle-orl −$4.99 |
| 0.60–0.80 | n=102 / +2.7% / CI [−10.9,+16.3] / ex5 −1.2% | **n=103 / +3.4% / CI [−9.7,+16.6] / ex5 −0.4%** | nba-gsw-ind +$6.05 |

The 0.40–0.60 cell has now fallen **four consecutive reads**: +22.8% (12-14) → +17.2% → +12.0% → **+9.7%**, and **ex-top-5 is negative for the first time (−1.4%)**. 0/20 seeds clear zero; CI low −12.7%. Both cells fail the standing survivor scan: **SURVIVORS (money): NONE**.

### 2.2 Filled book by vertical (all lanes, fresh)

| vertical | n | cost | pnl | ROI | CI95 | ex-top-5 |
|---|---|---|---|---|---|---|
| question | 57 | $1,556.43 | −$784.39 | −50.4% | [−73.0, −18.0] | −68.5% |
| sports | 234 | $2,627.58 | +$860.39 | +32.7% | [−25.2, +100.4] | −29.4% |
| esports | 123 | $1,821.65 | −$727.11 | −39.9% | [−63.6, −10.0] | −53.7% |
| other | 41 | $434.07 | −$202.59 | −46.7% | [−75.2, +1.5] | −62.2% |

**The esports flow migration continued: 7d BANKROLL_200 flow is 54.1% esports (59/109) vs 12.4% over 30d** (up from 50% yesterday). But the esports loss is a legacy-clip story, not a live-clip one:

- esports **sub-0.20 (legacy $100/$20 tier)**: n=14, $775.32, **−$671.86 = 92.4% of the esports loss**
- esports **≥0.20 (live clips)**: n=109, $1,046.33, −$55.25, −5.3%, CI [−38.5, +27.8], ex-top-5 −25.0%
- esports **last 14d entry vintage**: n=50, $429.27, **+$23.22, +5.4%**

So the 12-16 research unlock bar is **not met**: share 54.1% (≥40 OK), CI-negative (OK), ex-top-5<0 (OK), but **n=123 < 150**. No gate is raised. Unlock: n≥150 with the cell still CI-negative and ex-top-5<0 (~a week at the current ~4 filled esports legs/day).

---

## 3. Sizing vs edge — after v78 the clip map is still inverted, and 0.20–0.40 is the sink

| band (short-TTR C-200, filled) | n | hit% | px | excess | CI95 | f* | live $/leg | ROI | PnL/capital-day |
|---|---|---|---|---|---|---|---|---|---|
| 0.00–0.10 | 13 | 7.7 | 0.065 | +1.24pp | [−6.96, +16.78] | 1.3% | $20.00 | +20.0% | +$0.275 |
| 0.10–0.20 | 26 | 19.2 | 0.145 | +4.78pp | [−10.05, +20.57] | 5.6% | $18.90 | +40.7% | +$0.696 |
| 0.20–0.40 | 122 | 31.4 | 0.313 | **+0.12pp** | [−8.60, +8.97] | **0.2%** | $8.95 | +2.1% | +$0.037 (609 cap-days) |
| 0.40–0.60 | 82 | 53.7 | 0.491 | +4.52pp | [−5.59, +15.37] | 8.9% | $4.99 | +9.7% | +$0.119 |
| 0.60–0.80 | 103 | 72.8 | 0.681 | +4.76pp | [−3.61, +13.11] | **14.9%** | $9.75 → **$19.84** (v78) | +3.4% | +$0.048 |

- 0.20–0.40 is the biggest dollar sink in the active lane: **122 legs / $1,092 = 39% of the short-TTR filled cost**, at an outcome-basis excess of +0.12pp (f* 0.2%) and **+$0.037 per capital-day** — the worst of every band, on the most capital-days (609).
- 0.10–0.20 is still the highest earn-per-capital-day cell (+$0.696/cd on 288 cap-days, n=26) and the most tail-carried (ex-top-5 −77.8%).
- Lane outcome basis: all-intent n=1,981, hit 48.0%, px 0.456, **+2.36pp CI [+0.25, +4.47]** (headroom +2.4c); filled n=345, +2.94pp CI [−1.68, +7.79] (headroom +2.9c). Break-even entry slippage ≈ +2.4–2.9c lane-wide — fills are not the binding problem.
- No action: every filled band's excess CI includes zero; the clip map is inverted relative to f*, but re-ranking clips on point estimates whose CIs include zero would be re-ranking on noise (unchanged from 12-16).

---

## 4. Velocity and the ladder (unchanged in character)

- short-TTR filled: 346 legs, +$314.27, +11.2% CI [−17.0, +43.6], ex-top-5 −16.2%, median hold 0.50 d, **+$0.178/capital-day**
- main filled: 109 legs, −$1,167.97, −32.1%, median hold 0.18 d, **−$0.707/capital-day**
- filled ex-$100: 432 legs, $4,139.73, −$43.85, −1.1% CI [−21.6, +23.7]; the $100 tier (23 legs, −$809.85) is **94.9% of the filled loss** (dormant; last fill 11-27)
- open: C-200 8 legs / $54.78 / MTM −$3.26 / cash $7,046.48; STANDARD 291 / $3,136.88 / MTM +$716.26 / cash $7,122.25
- trailing 7 settled days (UTC): **−$78.69 all / +$7.13 filled** vs the $1,750 rung. 12-16 −$43.26 all (+$5.74 filled); 12-17 provisional −$46.55.

---

## 5. Contradictions and corrections (stated, not buried)

1. **Correction to my own 12-16 number.** Yesterday's brief said the 0.40–0.60 relax "is settling only 1.06 filled legs/day". That was the **short-TTR-only, rv≥77** count (5 legs). The pre-registration's population is the whole C-200 0.40–0.60 cohort: **13 filled legs / 3.88 d = 3.35/d** (8 main-path + 5 short-TTR). The earlier number understated the cohort's throughput by 3×.
2. **The v77 exit test's throughput arm is ambiguous** (cohort 3.35/d → revert vs lane-total 9.02/d → keep) and its trigger (5/d) is above its own expected rate (3.9/d). Reported in §0; raised to the inbox.
3. **The v77 revert command reverts two fields, not one.** §0. Raised to the inbox.
4. **The fill-adjudication level shift confounds any lane-level before/after.** The share of settled C-200 legs stamped `filled` jumped from ~12% (12-03…12-08) to 43–78% (12-09 onward) — **before** v77. The pre-v77 "high-fill 4-day" lane rate is 6.50/d, not the 3.93/d baseline the pre-registration quotes, and the post-v77 61.4% fill share is not comparable to pre-12-09. I did not attribute the shift; it means the lane-total throughput number is soft, and the cohort number is the cleaner one (all 32 legs are rv=77).
5. **STANDARD union artifacts still disagree on the same 511-leg union** (`standard-fill-stamp.jsonl` merge block, first snapshot: +0.30c, fired=true; `standard-fill-stamp-union-refutation.json` widest: −1.30c, fired=false). Unchanged, pending the operator's confirm/void (`rec-82935fa2ee43`); not re-raised.

---

## 6. Axes checked and empty (not re-derived tomorrow)

- **Gates:** exhausted by prior reads (liquidity blocker, wallet copy cap NO-CHANGE; fill-rate lever retired; drift gate measurement-only). Not re-proposed.
- **Esports inflow:** unlock bar n≥150 not met (§2.2). Not raised.
- **0.40–0.60 filled sizing gate (`rec-fdbfbedff681`):** still moot-to-badly-set (n≥150 reads CI low −7.9% at today's +9.7% mean); it is inside the pending `rec-82935fa2ee43` confirm/void and is moot if the relax reverts. Not re-raised.
- **Vertical/band/clip levers:** SURVIVORS (money): NONE; the outcome-basis survivor (0.60–0.80 30d all-intent +8.22pp CI [+2.51, +13.84], n=208) is already the v78 change.
- **Capital velocity:** idle cash not binding (C-200 $7,046); STANDARD open book exit replay already recorded NULL.
- **Fillability:** break-even slippage unchanged (+2.4c all-intent, +2.9c filled).

---

## 7. Recommendations (ranked by expected value)

### R1 — LANE R (pre-registration edit; read-only) — drop the v77 relax exit test's throughput arm before the 12-27 read

- **Hypothesis.** The throughput arm of `apr-rec-6897b1c880fc` cannot render a valid verdict on the relax: its revert trigger (<5 filled legs/day) sits **above the change's own expected rate (3.9/day, n≈40–55 by 12-27)**, and the arm names no population (cohort 3.35/d → REVERT vs lane-total 9.02/d → KEEP). Dropping it (or re-basing it to its own expectation) leaves the pre-registered ROI catastrophe stop (cohort ROI < −10% at n≥25 → revert) as the live arm, which is the only one the change was actually meant to be judged on.
- **Measurement.** `scripts/profit-20261217.py` §C (prisma/dev.db mode=ro; PaperTrade, isDemo=0, botId=BANKROLL_200, entryPrice ∈ [0.40,0.60), openedAt ≥ v77 created 2026-12-13 13:06 UTC, rv=77 on all 32 legs; dedupe first leg per wallet|market|outcome). Cohort: 32 opened (8.24/d) → 13 filled settled, $42.93, −$3.56, −8.3% CI [−60.7, +45.4], 3.35 filled/d, projected n≈47 at 12-27; lane-level filled rate 9.02/d post-v77 vs 6.50/d pre-v77 high-fill 4d, 4.71/d pre-14d (fill-share level shift noted, §5.4).
- **Decision rule.** Act now: edit the pre-registration to strike the throughput arm (keeping the ROI stop at n≥25 and the 12-27 read date). If the throughput arm is kept as written, the 12-27 read fires **REVERT** on a cohort that is tracking its own expected n (47 vs 40–55) at −8.3% (inside the −10% stop) — i.e. the relax would be killed for doing what it was priced to do.
- **Refutation.** Proved WRONG if the cohort's throughput is genuinely the pre-registered quantity and the operator intended the <5/d trigger as a deliberate "deliver 5+/day or kill it" bar (then revert as written, no edit); or if by 12-27 the cohort's settled ROI is < −10% at n≥25 (then the ROI stop fires and the relax should revert regardless).
- **Expected effect on profit.** Keeps a band whose dollar footprint is ±$1/day (cohort $11.06/day deployed at −8.3% point, −$0.92/day; CI ±$5/day) and protects the one stated purpose it met (faster accumulation to n≥300 filled lane legs). Zero direct PnL; avoids a self-contradictory rule change. **Cost: 0.2 h.**
- **Inbox:** `rec-6d8f14a29276` (Lane R).

### R2 — LANE A (proposal only) — make the v77 revert band-only before any revert is executed

- **Hypothesis.** The documented revert (`npx tsx scripts/apply-v77-mainpath-floor-band-relax.ts --revert --yes`) writes **two** RuleSet fields — setting `c200MainPathMinEntryPrice` 0.2 → 0 as well as `c200SkipBandRange` → `"0.4-0.6"` — so any operator or job executing the pre-registered 12-27 revert would silently turn off the C-200 main-path 0.20 floor that the same pre-registration calls "the load-bearing half".
- **Measurement.** `scripts/profit-20261217.py` §C reads the script source and asserts both writes (`const nextFloor = revert ? 0 : 0.2;` and `const nextBand = revert ? "0.4-0.6" : "";`); `drafts/band-relax-prereg-20261213.md:43,50` names only `c200SkipBandRange` and says "(one field back)". The floor's evidence is in the same draft: the 25-leg Kelly cohort's loss sits 100% in px<0.20 (8 legs, 0 wins, −$653.04 = 86.1% of the loss on 69% of the risk).
- **Decision rule.** Act if the operator chooses to keep the 0.20 floor independent of the band relax (recommended — the two halves have separate evidence): ship a band-only revert path (either make `--revert` set only `c200SkipBandRange`, or add `--band-only`) and verify with the script's own dry run before any revert is run. No change if the operator intends the two fields to live and die as one bundle.
- **Refutation.** Proved WRONG if the v77 floor and relax were deliberately approved as an atomic two-field bundle whose revert must restore the pre-v77 state (then the two-field write is on-spec and only the pre-registration's "(one field back)" wording is wrong).
- **Expected effect on profit.** Not a PnL lever; it guards a −$100-clip-per-leg loss mode (8-for-8 losers in px<0.20 on the main path, −$653 on 69% of that cohort's risk). **Cost: 0.3 h.**
- **Inbox:** `rec-66af948ffd79` (Lane A).

**Not raised:** the esports inflow gate (unlock bar n=123 < 150), any band/clip change (SURVIVORS: NONE; every excess CI includes zero), the v78 ×2 (already live; ±$2.7/day around +$0.7/day; 100-filled-leg revert bar running).

---

## 8. IF YOU WERE NOT HERE

I would change nothing in the RuleSet today: I would strike the mis-specified throughput arm from the v77 exit test before 12-27 (keeping its −10% ROI stop), and I would not let any revert run through `apply-v77-mainpath-floor-band-relax.ts --revert` until it writes only `c200SkipBandRange` — never the 0.20 main-path floor.

---

## Reproduction

```
python3 scripts/profit-20261217.py
```

Read-only (`file:prisma/dev.db?mode=ro&immutable=1`); no RuleSet or rule-row write. **12/12 self-checks PASS** (lane/band/vertical partitions, vertical PnL reconciliation, esports sub-0.20/≥0.20 reconciliation, ex-$100 + $100-tier reconciliation, v77 < v78 created, v78 doubles the premium factor, the v77 cohort non-empty, the revert-script two-field assertion, STANDARD fill adjudication = 0, outcome-label coverage on filled short-TTR 345/346 = 99.7% — the one unlabeled leg settled 12:54 UTC today).

**Measurements raised to the inbox:** 2 —
`rec-6d8f14a29276` (Lane R: drop the v77 relax exit test's throughput arm — §0/§7) and
`rec-66af948ffd79` (Lane A: make the v77 revert band-only — §0/§7).
