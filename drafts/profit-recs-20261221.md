# The v77 relax has failed its own stop — revert it band-only; nothing else in the book clears a bar

http://192.168.1.10:3013/drafts/profit-recs-20261221

**Date:** 2026-12-21 07:40 CST · **RuleSet in force:** v78 (`shortTtrPremiumBandFactor` 4 since 12-17; the 0.40–0.60 relax and the 0.20 main-path floor are v77; `c200BandClipCaps` "0.20-0.40:5"; `c200MaxTimeToResolutionHours` 168; `kellyEnabled` 0; `maxMarketLegsPerMarketId` 2)
**Instrument (committed with this file):** `scripts/profit-20261221.py` — read-only, DB `mode=ro`, **18/18 self-checks PASS**; `label-basis-stdout-census.py` → **PASS**
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk (never × entryPrice). Level = one deduped bet (first leg per bot|wallet|market|outcome by `openedAt`), except where a line says RAW. CIs = market-clustered bootstrap (2,000 draws, seed 7). `hit%` = EXIT sign (`realizedPnl > 0`) unless the line says **OUTCOME** (hit = `OutcomeReview.finalOutcome` matches the leg's token; **break-even hit rate = entry price**). Clock = entry vintage (`openedAt`).

---

## 0. The one paragraph

**The v77 0.40–0.60 relax reached its pre-registered minimum sample at 19:11 UTC yesterday and failed its stop: the cohort reads −14.7% ROI on $96.56 at n=27 (it was −19.5% at n=25). The pre-registered action is a one-field revert of `c200SkipBandRange` to "0.4-0.6" — band-only, leaving the 0.20 main-path floor at 0.2. That is the whole of today's recommendation.** It is small in dollars (+$1.80/day at the realized point estimate) and it is the only honest reading of an agreed rule, so it is stated together with its price: the cohort was 34.2% of post-v77 settled-filled legs (3.40/d of 9.96/d) and 20.9% of its settled dollars, so the revert shrinks the lane's own throughput — the relax's stated purpose — and slows every n-gated read by ~1.5×. The second live test lost its keep basis today: the 30-day all-intent outcome excess that funded v78's 4× clip reads **+6.24pp CI [−0.32, +12.51]** (yesterday +6.60pp CI [+0.66, +12.5]). Not a trigger, reported for the 2027-01-16 read. Nothing else clears a bar: the live-era filled book is **−0.70pp** outcome excess on 288 labelled legs (CI [−5.9, +4.4]), and every band CI spans zero.

---

## 1. What changed in 24 h (16 new filled deduped legs: live-era 292 → 308, post-v77 63 → 79; 4 new deduped settled legs 6,800 → 6,804)

| item | 12-20 read | today (12-21) | delta |
|---|---|---|---|
| v77 relax cohort (settled-filled) | n=23, −$7.38, −9.3%, 3.34/d | **n=27, −$14.24, −14.7%, CI [−51.8,+26.0], 3.40/d** | 4 legs, −$6.86; **stop fired at n=25** |
| post-v77 C-200 filled book | n=63, $354.11, +$24.57 (+6.9%) | **n=79, $461.18, −$28.51 (−6.2%)** | 16 legs, −$53.08 |
| v78 keep basis: 30d all-intent excess | n=195, +6.60pp, CI [+0.66,+12.5] | **n=176, +6.24pp, CI [−0.32,+12.51]** | CI crossed zero |
| v78 post-v78 filled legs | 1 / 100 deduped | **3 RAW rows (−$16.43) · 1 deduped (−$19.85)** | 0 new deduped |
| live-era filled book (post-v68, clip<$90) | n=292, $3,264.74, −2.9% | **n=308, $3,371.80, −4.3%** | 16 legs, −$53.08 |
| live-era OUTCOME excess (labelled) | n=272, −0.59pp, CI [−5.6,+4.66] | **n=288, −0.70pp, CI [−5.94,+4.38]** | unchanged direction |
| trailing 7 settled days (filled) | +$29.59 | **−$16.59** (all-lane −$145.30) | −0.9% of the $1,750 rung |

---

## 2. The v77 stop: the pre-registered read has landed (§B)

Pre-registration `drafts/band-relax-prereg-20261213.md`: *"if settled ROI < −10 % at n ≥ 25 → revert `c200SkipBandRange` to '0.4-0.6'"*; keep arm requires ROI ≥ −10% **and** ≥ 6 filled legs/day.

Cohort = C-200, `entryPrice ∈ [0.40, 0.60)`, `openedAt ≥ 2026-12-13 13:06 UTC`, deduped: **77 intents (9.71/d) → 29 filled, 48 unfilled**. Window 7.93 d.

- **ROI arm (unambiguous): n=27, cost $96.56, P&L −$14.24, ROI −14.7%, CI [−51.8, +26.0], $3.58/leg (clip $2.25–$4.99).**
- **The stop fired at the first eligible print**: cumulative by settlement order — n=20 (12-19 13:42 UTC) −2.3% → n=23 (12-20 03:56) −9.3% → **n=25 (12-20 19:11 UTC) −19.5%** → n=26 −12.5% → n=27 −14.7%. This crossed 12 h after yesterday's review and nobody has read it yet.
- **Throughput arm is ambiguous and stays ambiguous** (already raised as `rec-6d8f14a29276`): cohort filled = 3.66/d (below the 5/d revert bar), lane-total filled since v77 = 10.2/d (includes open legs; above the 6/d keep bar, vs 3.93/d pre-v77 baseline). Either way the ROI arm is the arm that decides, and it says REVERT.
- **The lane split is tempting and is not proposed**: main n=13, +$6.05 (+20.7%, CI [−34.8,+70.4]); short-TTR n=14, −$20.29 (−30.1%, CI [−73.9,+18.5]). Splitting a pre-registered population 13-vs-14 on lane is post-hoc subgroup surgery; the rule names the cohort.
- **Cohort OUTCOME basis: n=27, hit 48.1% vs mean entry price 0.513 = −3.12pp** (CI [−21.7,+15.6]). A coin flip at fair odds — the pre-reg's own pricing said the band was −1.56% on n=553, so this failure is the expected outcome, not bad luck.
- **Shadow: the post-v77 book without the cohort reads n=52, $364.62, −$14.27 (−3.9%) vs −6.2% with it** — the revert leaves a better book, not a worse one.
- **The price of the revert, stated:** the cohort removed is 27 legs / $96.56 / −$14.24 = **20.9% of post-v77 settled-filled dollars, 34.2% of its legs**; it removes ~$12.17/day of filled risk and ~3.40 filled legs/day. The band was also 3 of the 3 open cohort legs; they settle as booked.
- **Mechanics:** the documented `apply-v77...ts --revert` writes **two** fields (`c200MainPathMinEntryPrice` 0.2→0 as well). The pre-reg names one. Band-only revert is the pending ask `rec-66af948ffd79`; the 0.20 floor is the load-bearing half of v77 (the 25-leg Kelly cohort's loss was 100% in px<0.20) and must not move.

---

## 3. v78: the keep basis lost its CI today — reported, not pre-empted (§C)

`shortTtrPremiumBandFactor` 4→2's pre-registered revert bar is 100 filled legs in the post-v78 short-TTR 0.60–0.80 cell (1 deduped / 3 RAW rows so far). Nothing has reached it and nothing should be pre-empted off one deduped leg. What did move:

- **The basis that funded the doubling is now CI-including-zero.** All-intent 30d outcome excess, short-TTR C-200 0.60–0.80: **+6.24pp, CI [−0.32, +12.51] (n=176)** — 12-14: +8.72pp; 12-18: +7.35pp [+1.34,+13.19]; 12-20: +6.60pp [+0.66,+12.5]. Three consecutive days of decay.
- **The owned (filled) cell it sizes never bore it out**: all-history cell n=104, $856.97, **+$8.42 (+1.0%, CI [−12.6,+14.5], ex-top-5 −2.7%)**; outcome basis n=104, hit 72.1% vs px 0.680 = +4.08pp (CI [−4.47,+12.09]). Live-era slice (post-v68, clip<90): n=93, +1.0%, outcome +0.99pp (n=92).
- **The 30-day reach clause is on track to fire on flow alone**: the cell filled at 5 legs / 7.93 d = **0.63/d → 30 days ≈ 18.9 filled legs** against the pre-reg's floor of 30. At the post-v78 rate (0.25/d) it is ~7.6. So v78 will likely REVERT on **2027-01-16** for non-arrival regardless of P&L, exactly as `rec-e577522420cb` anticipated (its attached evidence quotes the stale +7.35pp; the number to use is today's +6.24pp CI [−0.32,+12.51]).

---

## 4. Where the money is, and where the volume is (§D, §E)

Live-era filled book (post-v68 C-200, clip<$90, deduped): n=308, $3,371.80, **−$146.50 (−4.3%, CI [−26.9,+23.0])**; outcome excess **−0.70pp** (n=288). There is no band whose edge is established. The map:

| band | n | share of live $ | EXIT ROI | outcome excess | px | CI (pp) |
|---|---|---|---|---|---|---|
| 0.00–0.10 | 12 | 8.1% | +10.6% | +2.56 | 0.065 | [−6.9,+20.8] |
| 0.10–0.20 | 27 | 16.1% | +0.4% | +1.40 | 0.153 | [−11.7,+17.5] |
| 0.20–0.40 | 149 | **47.7%** | −10.7% | **−2.01** | 0.311 | [−10.0,+5.6] |
| 0.40–0.60 | 27 | 2.9% | −14.7% | −3.12 | 0.513 | [−21.8,+15.4] |
| 0.60–0.80 | 93 | 25.3% | +1.0% | +0.99 | 0.686 | [−8.6,+10.0] |

Two things the table says with confidence: (a) **the volume/misery ratio is unchanged** — 47.7% of live cost in 0.20–0.40 at −2.01pp, but since v76 that band books **$4.96/leg** (a $5 cap) and the concentration is legacy $100 clips, not current sizing; (b) **post-v77 the band is sized $5 while the 0.60–0.80 short-TTR cell is sized $20 (v78)** and the sub-0.20 tail $20 — the two cells with the biggest clips are the two whose CIs are widest. That is the standing state, not a new finding.

**The largest single family by cost is now `dota2`**: n=117, $1,140.76 (33.8% of live cost), **−$189.33 (−16.6%, CI [−44.6,+16.6])**, but its OUTCOME basis is **+2.11pp (CI [−5.76,+10.29], n=115)** — the loss is the early-exit selection, not the price paid. No CI excludes zero; no block, no demotion. Sub-0.20 short-TTR (the recurring $20 full-loss shape: 4 legs / −$80 settled 12-19 → 12-21, all dota2, one wallet 0x52b7fc8a) reads 0.00–0.10 +2.56pp (n=11) / 0.10–0.20 +1.40pp (n=24) live-era — a positive point estimate on small n, so capping it would be capping the side we think is right. The tuning review's own |t|≥1.5 bar already blocks it.

**Capital velocity (§E):** short-TTR lane +$0.117 per capital-day (n=374); main path −$0.709 (n=125, legacy $100 clips). The lane's own open book is 3 legs / $12.22. The stranded capital is all STANDARD: **265 open legs, $2,863.68, MTM −$359.98, 359,870 capital-days held, weighted age 125.7 days**. That is a mark-quality/capital-days defect already measured and closed (`profit-exit-schedule-and-scope`: extending the stale exit to STANDARD is worth +$11 total), and STANDARD does not feed the C-200 ladder. Named, not re-litigated.

---

## 5. Recommendation (ranked by expected value — one)

### Rec 1 — LANE A — execute the v77 revert **band-only**: `c200SkipBandRange` "" → "0.4-0.6"

- **Hypothesis.** The C-200 0.40–0.60 relax has failed its pre-registered stop (settled ROI < −10% at n ≥ 25) and its continuation bleeds at the measured −14.7% per dollar; removing the admission stops that bleed without touching the 0.20 floor that v77's own pricing called load-bearing.
- **Measurement.** `scripts/profit-20261221.py` §B (prisma/dev.db `mode=ro`; cohort = isDemo=0, botId=BANKROLL_200, `entryPrice ∈ [0.40,0.60)`, `openedAt ≥ 2026-12-13 13:06 UTC`, rv≥77, dedup first leg per wallet|market|outcome): n=27 settled-filled, $96.56, −$14.24, **−14.7% CI [−51.8,+26.0]**; n=25 checkpoint −19.5% (12-20 19:11 UTC); throughput 3.66 filled/d cohort / 10.2/d lane. Pre-reg: `drafts/band-relax-prereg-20261213.md`. Mechanics: band-only revert path pending as `rec-66af948ffd79` (`apply-v77...ts --revert` also writes `c200MainPathMinEntryPrice` → 0, which the pre-reg does not name).
- **Decision rule.** Apply a new RuleSet version that changes **only** `c200SkipBandRange` to `"0.4-0.6"` (or approve `rec-66af948ffd79`'s `--band-only` flag and run it). Leave `c200MainPathMinEntryPrice` at 0.2. Nothing else in the same version.
- **Refutation.** The revert is wrong if the pre-registered population was not the cohort — i.e. if the operator's intent in `band-relax-prereg-20261213.md` was lane-total throughput (10.2/d ≥ 6 = keep) and the ROI arm was never meant to fire before the 12-27 window close. That would be a reading of the pre-reg text; the text says "if settled ROI < −10 % at n ≥ 25 → revert", and at n=25 the cohort was −19.5%. If the operator rules the 12-27 window end is the only read point, this ask is withdrawn and the same reading resumes 12-27 22:00 CST with ~6 more legs of the same sign.
- **Expected effect on profit:** **+$1.80/day** at the realized point estimate (removes $96.56 of risk booked at −14.7% over 7.93 d); the post-v77 book goes −6.2% → −3.9%. It also removes ~3.40 filled legs/day and ~$12.17/day of risk from a lane whose binding constraint is flow — the real cost, stated. *Cost: ~0.2 h (a v79 with one field diff, or the approved `--band-only` path + run).*

**Rec 2 and Rec 3: none.** Every other live item is either before its bar (v78's 100 filled legs / 2027-01-16 — pending `rec-e577522420cb`, `rec-d54d3a999383`), already pending (`rec-66af948ffd79`, `rec-6d8f14a29276` which becomes moot if the revert runs, `rec-124f41454207`), blocked by a pre-registered bar (sub-0.20 short-TTR clip: |t| = 0.86 < 1.5), or a measured dead end (gate tuning exhausted; STANDARD exit scope measured at +$11). The lane split of the cohort (main +20.7% vs short-TTR −30.1% on 13/14 legs) is not a recommendation. **Rec 1 raised as `rec-c9b6bdf38d7b` (Lane A, pending in the approvals store).**

**What unlocks the next change:**
1. **The revert itself** — after it, the post-v77 book is 52 legs / $364.62 / −3.9%; at the remaining 6.6 filled legs/day it needs ~15 d (≈100 legs) before any band claim is more than noise.
2. **v78, 2027-01-16** — the 30-day reach clause (0.63 filled/d → 18.9 legs vs 30) is likely to revert `shortTtrPremiumBandFactor` 4→2 for non-arrival; its keep basis is down to +6.24pp CI [−0.32, +12.51]. If the CI loses positivity outright, the basis is gone before the read.
3. **Cheap-tail forward read (pending)** — n=100 short-TTR <0.20 filled legs, hit ≥ BE+3pp; live-era is +2.56/+1.40pp on 35 labelled legs.
4. **0.20–0.40** — still 47.7% of legacy live cost at −2.01pp outcome excess; it is capped at $5 and its post-v77 short-TTR slice is +7.43pp on 19 legs. Needs n, not a rule.

---

## 6. IF YOU WEREN'T HERE

I would apply the band-only revert today (one field: `c200SkipBandRange` → `"0.4-0.6"`, floor untouched) and touch nothing else: the stop is the only pre-registered rule of this book that has reached its bar and failed it, and a stop not executed is a promise not kept. v78 stays to its 2027-01-16 read with the basis decay recorded; no band is blocked, no wallet demoted, no clip moved on 13-vs-14-leg splits.

---

## Instrument notes (Lane B, committed with this file)

- `scripts/profit-20261221.py` — new, read-only (`mode=ro`), **18/18 self-checks PASS**. Sections: A book/lanes, B the v77 stop (cumulative checkpoints at n=20/23/25/26/27, both arms, lane split refused, shadow book, flow cost), C v78 owned cell + keep basis + reach clock, D live-era allocation map by band and family, E capital velocity + open-book stranded capital-days, F self-checks.
- Self-checks include the two date-stamped assertions that make today's claim falsifiable from the file: *"the ROI arm's stop condition is met today"* and *"the stop had already fired at n=25"*.
- No instrument defect found in the 12-20/12-19 scripts today: both still run (17/17 and 21/21) against the current DB.

## Reproduction

```
python3 scripts/profit-20261221.py              # 18/18 self-checks PASS, read-only, mode=ro
python3 scripts/label-basis-stdout-census.py    # PASS
```

Read: `prisma/dev.db` (mode=ro), RuleSet v68/77/78, `OutcomeReview`, `PaperTrade`. Wrote: this file, `scripts/profit-20261221.py`. One ask raised in the approvals inbox and synced to the store (`rec-c9b6bdf38d7b`, Lane A, pending). No RuleSet row written, no prisma write.
