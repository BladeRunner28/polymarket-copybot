# Fill toxicity on the copy-trading book: is it predictable?

**Date:** 2026-12-12
**Reproduce:** `python3 scripts/fill-toxicity-read.py` (read-only, stdlib only, ~10s)
**Data:** `prisma/dev.db` opened as `file:...?mode=ro`, `PRAGMA query_only=1`. No writes, no repo changes, no commit.

---

## Verdict

**No defensible yes. The ML direction is not established, and the current data cannot establish it.**

The pre-registered bar was *OOS AUC beating a price-band-only baseline by > 0.02 on a time-based split*. At the pre-registered 70/30 split the point estimate clears the bar (+0.214), but the result fails three independent guards and the labelled population is below the 500-leg floor:

| Guard | Result | Pass? |
|---|---|---|
| dAUC > +0.02 at primary 70/30 split | **+0.2138**, CI [0.004, 0.416] | yes |
| Bootstrap lower bound > 0 | +0.004 | yes (barely) |
| Permutation null p < 0.05 | **p = 0.148** | **no** |
| dAUC positive at *every* split point | **[-0.055, -0.079, +0.126, +0.078]** | **no** |
| Labelled fill population ≥ 500 | **404** | **no** |

`OVERALL: UNDERPOWERED / NOT ESTABLISHED`

The split-point row is the killer. The same model family swings from −0.079 to +0.126 depending only on where the train/test boundary falls, which means the +0.214 headline is a property of one lucky test slice (2026-11-20 → 12-12), not a stable effect. The baseline itself is noise at n=122: price-band-only scores OOS 0.3914 — *worse than a coin flip* — on that slice, so "beating it by 0.21" partly measures the baseline's bad luck.

Two things this read *does* establish, both worth acting on (below): fills are strongly adversely selected relative to non-fills, and that gap is **not** pure mechanics.

---

## 1. Population

| | n | notional |
|---|---|---|
| fill-labelled legs (`fillStatus` filled/unfilled, `isDemo=0`) | 1,393 | $21,317.86 |
| filled | **418** | **$6,253.22** |
| unfilled | 975 | $15,064.64 |
| fill rate | 0.300, 95% CI [0.277, 0.325] | |
| span | 2026-09-26 → 2026-12-12 (77 days) | |
| bots | `BANKROLL_200` only | |

Fills are instrumented **only for `BANKROLL_200`**. `STANDARD` carries `fillStatus = NULL` on all 10,526 of its non-demo legs. **418 filled legs are 3.0% of the 13,984 total `PaperTrade` rows**, and the filled label is the binding constraint on everything below.

The fill-labelled population now reads **1,393 legs / 418 filled**, not the 769 (209 filled / 560 unfilled) quoted in the phase-2 background. The background figure is a stale snapshot; the DB has roughly doubled since. Note that this makes the population *larger*, not smaller, than assumed — and it is still short of the bar.

**Legs with a usable label: 404** (96.7% of fills). Mark offset: median 0.98h, p10 0.60h, p90 1.43h.

## 2. Label definitions

Every instrumented fill is a `BUY`, so adverse = price down. Labels come from `PnlSnapshot` (`price` is the outcome-token price; verified token-aligned — legs that lost settle at 0.0005, winners at 0.9995, matching the sign of `realizedPnl`).

| Label | Definition | n | Base rate (95% CI) |
|---|---|---|---|
| **L1 (primary)** | first `PnlSnapshot` in [open+0.5h, open+3h], pre-resolution; ROI = mark/entry − 1 ≤ 0 | 404 | **0.634** [0.586, 0.679] |
| L2 | same mark, ROI ≤ −2% (material) | 404 | 0.438 [0.391, 0.487] |
| L3 | `(realizedPnl − feeUsd) < 0` | 414 | 0.594 [0.546, 0.640] |

Mark ROI distribution: median **−1.55%**, mean −2.83%, p10 −47.3%, p90 +15.1%.

**No `pricehistory` table exists.** `MarketSnapshot` is market-level and sparse (~1 row per leg near entry, `rawMarketJson` is `{}`), so it cannot supply a dense post-entry series. `PnlSnapshot` (3.7M rows, per-trade) is the only post-entry price source, and it is what the labels use. `OutcomeReview.priceAfter1h/6h/24h` exists but covers only 194/161/40 filled legs — too thin to label on.

**LABEL CAVEAT.** L1 is "post-fill mark moved against us within 30min–3h". This bundles two different things: genuine *adverse selection* (toxicity in the informed-flow sense) and ordinary *post-decision information drift* (news arrives, market reprices). Nothing in this schema separates them — that would need L2 book/tape data around the fill, which we do not collect per-leg. L3 has the opposite problem: it is a pure outcome label, which is precisely the target phase 2 showed to be saturated.

## 3. The economics are real: fills are adversely selected

This is the strongest result in the read, and it holds up better than the prediction question.

Same mark rule applied to legs we did **not** fill:

| | n | L1 adverse rate | median mark ROI |
|---|---|---|---|
| filled | 404 | **0.634** [0.586, 0.679] | −1.55% |
| unfilled | 970 | **0.134** [0.114, 0.157] | +1.52% |

`AUC(filled vs unfilled | mark ROI) = 0.288` — filled legs did dramatically worse.

**And it is not an artefact of longshot extremes or of price composition.** Median-based, band-matched deltas are negative in *every* price band, and the L1 gap appears in every band:

| entry band | n fill / unfill | median ROI fill / unfill | median delta | L1 fill / unfill |
|---|---|---|---|---|
| <0.20 | 65 / 227 | −11.2% / +1.3% | **−12.5%** | 0.723 / 0.093 |
| 0.20–0.35 | 112 / 257 | −2.1% / +1.9% | −4.0% | 0.705 / 0.109 |
| 0.35–0.50 | 103 / 175 | +1.1% / +3.7% | −2.7% | 0.495 / 0.063 |
| 0.50–0.65 | 59 / 129 | 0.0% / +0.7% | −0.7% | 0.525 / 0.194 |
| ≥0.65 | 65 / 182 | −1.0% / +0.5% | −1.5% | 0.738 / 0.247 |

**Not pure touch mechanics.** A resting `BUY` fills only when price touches our level, which nearly forces mark<entry at the next observation — a real confound. Testing it: at the 6–24h mark (well past the touch), **57.4%** of filled legs are still adverse [0.516, 0.629] versus **31.8%** of unfilled [0.287, 0.350]. Of legs adverse at the 0.5–3h mark, only 31.0% recover by 6–24h. The filled/unfilled gap survives to 6–24h, so the label carries genuine selection signal, not just the fill mechanism.

## 4. Univariate predictability (n=404, label L1, 1000-rep bootstrap CIs)

| feature | AUC | 95% CI | timing |
|---|---|---|---|
| fill slippage (entry − intent) | **0.685** | [0.630, 0.741] | **fill-time** |
| notional ($) | 0.634 | [0.580, 0.689] | decision-time |
| \|price − 0.5\| | 0.632 | [0.572, 0.686] | decision-time |
| walletQualityScore | 0.588 | [0.527, 0.647] | decision-time |
| roiScore | 0.561 | [0.500, 0.617] | decision-time |
| consistencyScore | 0.560 | [0.497, 0.621] | decision-time |
| spread (abs) | 0.548 | [0.504, 0.592] | decision-time |
| walletProfile.globalScore | 0.545 | [0.489, 0.600] | decision-time |
| confidence | 0.531 | [0.492, 0.574] | decision-time |
| source drift (detected − walletEntry) | 0.512 | [0.458, 0.568] | decision-time |
| copyScore / adjustedCopyScore | 0.506 | [0.450, 0.559] | decision-time |
| alreadyDecidedAtEntry | 0.500 | — | decision-time |
| hour of day (UTC) | 0.486 | [0.428, 0.548] | decision-time |
| log TTR (time-to-resolution) | 0.477 | [0.424, 0.533] | decision-time |
| entry price | 0.444 | [0.385, 0.500] | decision-time |
| log liquidity | 0.444 | [0.380, 0.507] | decision-time |
| spreadScore | 0.440 | [0.398, 0.484] | decision-time |
| log source size | 0.440 | [0.376, 0.498] | decision-time |
| log volume | 0.438 | [0.374, 0.498] | **0.4 (361)** |
| thesisScore (inverse) | 0.371 | [0.316, 0.431] | decision-time |

**`copyScore` is dead as a toxicity feature (0.506, CI straddles 0.5).** So is `confidence` (0.531), `entryTimingScore` (0.528) and the whole "wallet quality" family at the 0.55–0.59 level — real but thin.

**The strongest single feature is not usable to gate a quote.** `fill slippage = entryPrice − intentPrice` is only known *after* the fill. Direction: toxic fills got *less* price improvement (−0.0052 mean) than benign ones (−0.0124). This is a legitimate **post-fill** signal (a useful exit/monitor trigger) but it cannot answer "should I place this quote".

Two operational cuts worth noting, both decision-time:

- **Small size is much less toxic.** Notional Q1 (median $1.25) L1 = **0.385** [0.284, 0.496] vs Q2–Q4 ≈ 0.65–0.73. The smallest legs are the cleanest fills. Caveat: notional is endogenous — it is our own Kelly/sizing output, not an independent market fact.
- **Copy lag < 5min** L1 0.672 [0.611, 0.728] vs 0.573 [0.495, 0.648] for ≥5min — counter-intuitive (faster copies are *worse*), consistent with prompt fills being the ones where the source wallet is right and we are the exit liquidity.

Category is flat and cannot support a gate at this n: esports 0.634 [0.526, 0.730], sports 0.634 [0.550, 0.711], other 0.609 [0.524, 0.688], politics 0.700 [0.481, 0.855], weather 0.722 [0.491, 0.875], crypto 0.538 [0.291, 0.768]. (culture and econ have n=2 each — ignore.)

## 5. Multivariate, time-based split

Train = first 70% by `openedAt` (n=282, 2026-09-26 → 2026-11-20, base rate 0.571). Test = last 30% (n=122, 2026-11-20 → 2026-12-12, base rate **0.779**). Ridge L2 logistic, IRLS, median-impute + standardise on **train stats only**.

| model | params | OOS AUC | 95% CI |
|---|---|---|---|
| **M0 price-band-only baseline** | 6 | **0.3914** | [0.253, 0.544] |
| M1 parsimonious (decision-time) | 10 | **0.6016** | [0.476, 0.727] |
| M2 broad (decision-time) | 24 | 0.5177 | [0.395, 0.658] |
| M2b broad + category (decision-time) | 32 | 0.5618 | [0.437, 0.689] |
| M3 + fill-time slippage *(not a decision-time model)* | 25 | **0.6168** | [0.480, 0.746] |

Baseline = entry price + \|price−0.5\| + 4 of 5 price-band dummies (band edges 0.183 / 0.310 / 0.406 / 0.631).

Best decision-time model is **M1 at 0.6016**, dAUC **+0.2138** vs baseline, CI [0.004, 0.416]. Wider models do *worse* out-of-sample (M2 0.5177) — the classic signature of fitting noise at n=282 train legs, ~161 positives, events-per-variable ≈ 7.

Two independent failure signals on top of the split instability:

1. **Permutation null**: shuffling train labels 60×, mean null OOS AUC 0.500, p95 0.631, and **p = 0.148** — the observed 0.6168 is well inside the null's upper tail. *(Additive slippage barely raises the ceiling: 0.6168 with it vs 0.5177–0.6016 without.)*
2. **Label-definition sensitivity** (same split, same features):

| label | base rate | M2 OOS | M0 OOS | delta |
|---|---|---|---|---|
| L2 material ROI ≤ −2% | 0.438 | 0.6320 | 0.6434 | **−0.0114** |
| L3 realised net < 0 | 0.587 | 0.7170 | 0.7575 | **−0.0406** |

Neither alternative label clears the bar; both are *negative*. On L3 the feature model is outright **worse than price alone** (0.7170 vs 0.7575).

**Phase-2 cross-check.** On L3 the price-band baseline gets OOS AUC **0.7575**, which independently reproduces phase 2's finding that price alone predicts realised outcomes at ~0.73 and that extra features add no headroom. Two different populations, two different labels, same conclusion: **outcome/realised-PnL prediction is saturated, and toxicity prediction shows no stable residual on top of price.**

## 6. Why the answer is "underpowered", precisely

- n = 404 labelled fills (256 adverse / 148 benign) — below the 500 floor.
- Hanley–McNeil SE of an AUC at this n and imbalance: **≈0.103**. The pre-registered 0.02 effect is **0.19 SE**. It cannot be resolved at this sample size.

| target SE | n required | extra fills | time at current rate (5.4 fills/day) |
|---|---|---|---|
| 0.05 | ~1,715 | +1,311 | ~8 months |
| 0.03 | ~4,764 | +4,360 | ~2.2 years |
| **0.02** (needed to adjudicate the bar) | **~10,719** | **+10,315** | **~5.2 years** |
| 0.01 | ~42,878 | +42,474 | ~21 years |

At the current instrumented fill rate, **the pre-registered 0.02 bar is not adjudicable on this book in any reasonable timeframe** without expanding the labelled population. This is the central finding for planning: the constraint is label volume, not modelling.

---

## 7. What data is missing to do this properly

Ranked by how much each unlocks.

1. **`fillStatus` on the `STANDARD` bot (10,526 non-demo legs, 75% of the book).** This is the single biggest gap. Only `BANKROLL_200` is instrumented, so the entire `STANDARD` history — including 11,000+ legs with realised PnL — carries no fill label. Backfilling it would multiply the labelled population several-fold and is the difference between an underpowered read and a real answer.
2. **A dense per-leg post-entry price series.** `PnlSnapshot` is sparse (median 3 marks within the [0.5h, 3h] window; only 88 legs have a mark inside 15min). This forces a wide 0.5–3h window and a median mark offset near 1.0h, so "toxicity" is measured coarsely. `MarketSnapshot` cannot substitute — ~1 row per leg near entry and `rawMarketJson` is `{}`. Needed: marks at fixed +5m/+15m/+1h with guaranteed density.
3. **L2 book data around the fill** (best bid/ask/size at fill, and the same for the unfilled counterfactual). Without it, "mark moved against us" cannot be separated from "we were the exit liquidity for informed flow" — the two have completely different remedies (widen/tighten quotes vs avoid certain legs). `MarketSnapshot.spread/liquidity` is a single pre-open snapshot, not a fill-time book.
4. **Token-level price for non-YES/NO outcomes.** `MarketSnapshot.yesPrice/noPrice` cannot be mapped to a named outcome (e.g. "SPIRIT ACADEMY", "DO KONCA"). 224/418 filled legs are non-binary-labelled, so any market-level feature has to be treated as symmetric-only, and market-level marks cannot be used as labels.
5. **A proper post-fill exit mark / realised-slippage field.** `OutcomeReview` exists but covers only 194/161/40 filled legs at 1h/6h/24h — too thin. `FillIntent` is fully populated (1,412 rows) and is the right hook for recording quote-time vs fill-time book state.
6. **Higher fill rate, or a deliberate maker-mode cohort.** At 30% fill rate and ~5.4 fills/day, label accumulation is the bottleneck. Either raise fills per day or design a dedicated experiment where toxicity is measured on a controlled quote set.

## 8. Recommendation

**Do not build a fill-toxicity ML model on the current data.** The direction fails its own pre-registered bar and is underpowered by a factor of ~26 on the SE that would be needed to adjudicate it. Spending model effort here buys an unverifiable number.

What is worth doing, in order:

1. **Fix the label supply first** (items 1 + 2 above): instrument `STANDARD` fills and record a dense per-leg mark series. Re-run `scripts/fill-toxicity-read.py` unchanged — it is written to re-read the same tables, so the read improves automatically as labels accumulate.
2. **Treat the two decision-time levers that survived as cheap operational rules, not a model**: (a) smallest-size legs are markedly cleaner (L1 0.385 vs ~0.71 — but note notional is endogenous, so validate it as a rule, not as a fitted feature); (b) cheap legs (<0.20) carry the worst adverse selection (−12.5% median band delta) and are already the most concentrated risk.
3. **Use the fill-time slippage signal as a post-fill monitor**, not a gate: it is the strongest single predictor (AUC 0.685) but is unavailable at quote time. As a live "filled with poor improvement → consider exit" trigger it is actionable today.
4. **Stop investing in outcome/realised-PnL features.** L3 confirms phase 2 on a fresh population: price alone gets 0.7575 and 24 extra features make it worse (0.7170). That lane is closed.

---

## Appendix: method notes and honesty flags

- **Read-only.** `mode=ro` + `PRAGMA query_only=1`. No `git commit`; DB untouched.
- **No sklearn/pandas on this box.** The repo's `python3` has a broken numpy (3.9 interpreter + a 3.14-only `_multiarray_umath`), so the script is **stdlib-only**: hand-rolled Mann–Whitney AUC with average ranks for ties, Newton/IRLS ridge logistic with step-halving, Gaussian elimination with partial pivoting. Solver validated against a known-answer synthetic problem (in-sample AUC 0.8588 vs true-score AUC 0.8581).
- **No feature selection on test data.** Feature sets were fixed a priori; the three-tier ladder (M1/M2/M2b) is reported in full rather than picking a winner.
- **Time-based splits only**, never random. Splits tested at 0.5/0.6/0.7/0.8.
- **Imputation and standardisation fit on train only**, so no leakage.
- **`fillStatus` NULL rows are excluded** from all outcome judgement — every number here is a filled-leg population (or explicitly labelled unfilled, in §3).
- **Assumption not verified:** that `PnlSnapshot.price` is the held outcome token's price for *unfilled* legs exactly as it is for filled legs. Verified directly for filled legs (settlement values 0.0005/0.9995 agree with the sign of `realizedPnl`); the unfilled control in §3 assumes the same collector behaviour.
- **Split-specific instability is reported rather than smoothed.** The 70/30 point estimate is favourable; the honest summary is the distribution across splits, which is why the verdict is NOT ESTABLISHED rather than PASS.
