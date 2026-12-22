# Skip lever scan — the refused population at big N (2026-12-22)

*Instrument:* `scripts/skip-lever-scan.py` → `data/skip-lever-scan.json` (read-only DB, no RuleSet written, no approval raised).
*Question:* would any class of **refused** candidate have made money, and which refusal rule is costing flow?
*Population:* `DecisionJournal.decision IN ('skip','watchlist')`, `isDemo=0` — **387,777 rows** (351,299 skip + 36,484 watchlist + 6 demo, minus the demo).

---

## 1. What counterfactual outcome data actually exists, and at what coverage

Outcome truth is the venue's own winner flag in `data/.clob-truth-raw/<conditionId>.json`, joined
through `ObservedTrade.conditionId`. **Outcomes are missing for most skips.** The funnel is exact:

| step | rows | share |
|---|---:|---:|
| refusal rows in DB (skip+watchlist, isDemo=0) | 387,777 | 100.0% |
| **no truth file for the market at all** | **253,334** | **65.3%** |
| truth file present but not decisive (no winner flag, or no loser flag) | 14,026 | 3.6% |
| no usable entry price (NULL / outside 0–1) | 1,556 | 0.4% |
| `alreadyDecidedAtEntry=1` | 50 | 0.0% |
| **kept rows with a decisive settlement outcome** | **118,811** | **30.6%** |

De-duplicated to one row per distinct **candidate** = (wallet, marketId, outcome), earliest
refusal kept: **15,250 candidates across 9,489 distinct markets and 324 wallets.**

So: **118,811 of 387,777 refusal rows (30.6%) can be priced, and they collapse to 15,250 distinct
bets.** Every number below is quoted on the 15,250-candidate population (the row-weighted pass is
published in the same JSON as `cells_rows`, and I do not quote it as an edge — see §5a).

Three coverage facts that bound everything else:

- **Price basis.** `priceAtDecision` exists for only 21,021 refusal rows (5.4%); the scan falls back to `ObservedTrade.detectedPrice` for the other 366,762. On the 21,021 rows that carry both, mean |difference| is **0.0003**, so the fallback is a measurement, not a guess. 15.6% of kept rows use the recorded decision price.
- **Coverage is not missing at random by price.** The uncovered rows are 38.4% in the `0.90-1.01` band vs 14.6% of the covered rows; covered rows are over-weighted in `0.40-0.60` (40.9% vs 23.8%). Near-certainty skips are systematically *less* observable, so the kept sample is mid-price-skewed. The sub-0.40 bands are only mildly tilted (covered 23.9% vs uncovered 19.8% cumulative). Full table in `coverage_by_price_band`.
- **Era coverage is uneven:** truth coverage by month is 40.6% (2026-07), 19.9% (08), 27.9% (09), 60.9% (10), 47.3% (11), 96.9% (12). The kept sample is a mixture of rule-set eras whose weights are set by snapshot availability, not by us.

The **filled** book by comparison has 511 legs. This scan's usable refused population is **29.8×
the size of the filled book** — that is the one thing big-N buys here.

*Sanity check that the label join works:* `NO` vs venue `No` matches (win), `JAIME FARIA` vs
`Casper Ruud` is correctly a loss, `YES` vs `No` is a loss. Case-insensitive comparison is
mandatory — a raw `==` scores every settled refusal as a loss (the trap `refusal-counterfactual.py`
documents in its own header).

---

## 2. Cells — n, win rate, mean entry price, price-normalised excess, 90% market-clustered CI, counterfactual PnL and ROI

Basis (identical to `refusal-counterfactual.py`, so the two artefacts can be read together): back the
refused candidate at its recorded entry price, hold to settlement, pay 1 on a win else 0. Per-share
PnL = `1-p` win / `-p` loss. **excess_pp = (hit% − mean entry price%)**; mean price *is* the
break-even hit rate. CI = 90% cluster bootstrap over `marketId`, 400 draws (the method from
`scripts/c200-lever-scan.py`). `pnl` is per-ONE-SHARE counterfactual PnL summed over the cell; ROI
is on the sum of prices paid. **No fill, fee, spread or exit modelling** — a positive cell is an
upper bound on what the refusal costs, a negative cell is evidence the refusal was right.

### Whole refusal population (distinct candidates)

| n | markets | wallets | win% | mean px | excess | CI90 | pnl/share | ROI |
|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 15,250 | 9,489 | 324 | 56.41 | 0.5821 | **−1.81pp** | **[−2.65, −0.97]** | −275.29 | −3.1% |

Skip candidates: n=13,782, win 56.03%, excess **−2.26pp** CI [−3.13, −1.47], ROI −3.9%.
Watchlist candidates: n=1,468, win 59.95%, excess **+2.51pp** CI **[+0.21, +5.10]**, ROI +4.4%.

### Entry-price band (distinct candidates)

| band | n | markets | win% | mean px | excess pp | CI90 | pnl/share | ROI |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| 0.00–0.05 | 316 | 274 | 6.96 | 0.0187 | **+5.09** | [2.69, 7.63] | 16.09 | 272.4% |
| 0.05–0.20 | 932 | 723 | 18.99 | 0.1253 | **+6.46** | [2.80, 10.15] | 60.24 | 51.6% |
| 0.20–0.40 | 2,113 | 1,687 | 34.22 | 0.3141 | **+2.80** | [0.88, 4.85] | 59.24 | 8.9% |
| 0.40–0.60 | 5,205 | 4,078 | 49.95 | 0.4997 | −0.02 | [−1.30, 1.13] | −0.94 | −0.0% |
| 0.60–0.80 | 2,915 | 2,183 | 62.81 | 0.6893 | **−6.12** | [−8.00, −4.30] | −178.33 | −8.9% |
| 0.80–0.90 | 1,306 | 956 | 75.96 | 0.8499 | **−9.03** | [−11.84, −6.31] | −117.99 | −10.6% |
| 0.90–1.01 | 2,463 | 1,364 | 91.64 | 0.9625 | **−4.61** | [−6.29, −3.19] | −113.61 | −4.8% |

### Band × copyScore bucket (the cells that clear n≥100 and ≥25 markets)

| cell | n | markets | win% | mean px | excess pp | CI90 |
|---|---:|---:|---:|---:|---:|---|
| 0.05–0.20 \| 60–70 | 158 | 118 | 27.22 | 0.1340 | **+13.82** | [6.32, 21.61] |
| 0.20–0.40 \| 60–70 | 577 | 506 | 38.47 | 0.3172 | **+6.75** | [3.42, 10.48] |
| 0.05–0.20 \| 35–60 | 435 | 367 | 18.85 | 0.1212 | **+6.74** | [2.16, 11.01] |
| 0.00–0.05 \| 35–60 | 162 | 150 | 9.88 | 0.0197 | **+7.90** | [4.10, 12.31] |
| 0.40–0.60 \| <35 | 253 | 240 | 41.11 | 0.4940 | **−8.30** | [−13.67, −2.74] |
| 0.60–0.80 \| 60–70 | 771 | 665 | 57.98 | 0.6837 | **−10.39** | [−13.67, −6.96] |
| 0.80–0.90 \| 35–60 | 721 | 614 | 74.76 | 0.8500 | **−10.24** | [−13.50, −7.07] |
| 0.80–0.90 \| 70–80 | 117 | 103 | 71.79 | 0.8480 | **−13.01** | [−20.21, −5.27] |
| 0.90–1.01 \| 35–60 | 1,122 | 835 | 90.29 | 0.9551 | **−5.22** | [−7.33, −3.42] |

All 33 band×score cells are in the JSON. The pattern is monotone in score: **the higher the
copyScore, the better the refusal was** above 0.60, and the only positive cells sit below 0.40.

### Band × category (n≥100 & ≥25 markets)

| cell | n | markets | win% | mean px | excess pp | CI90 |
|---|---:|---:|---:|---:|---:|---|
| 0.05–0.20 \| politics | 157 | 71 | 31.85 | 0.1322 | **+18.63** | [4.54, 33.61] |
| 0.05–0.20 \| sports | 222 | 215 | 19.37 | 0.1205 | **+7.32** | [3.15, 12.06] |
| 0.20–0.40 \| esports | 543 | 423 | 37.57 | 0.3089 | **+6.68** | [3.48, 10.48] |
| 0.60–0.80 \| esports | 549 | 408 | 47.36 | 0.6868 | **−21.32** | [−24.95, −17.10] |
| 0.80–0.90 \| esports | 99 | 87 | 49.49 | 0.8394 | **−34.44** | [−43.25, −25.68] |
| 0.90–1.01 \| esports | 97 | 67 | 67.01 | 0.9745 | **−30.44** | [−39.28, −22.13] |
| 0.90–1.01 \| tech | 203 | 56 | 86.21 | 0.9712 | **−10.91** | [−21.14, −1.76] |
| 0.60–0.80 \| sports | 543 | 504 | 51.45 | 0.6637* | **−10.72** | [−13.98, −7.40] |
| 0.00–0.05 \| esports | 55 | 46 | 23.64 | 0.0078 | **+22.86** | [14.40, 31.34] |

\*the sports row is the candidate-level cell; its fill-only figure is in the JSON.

**esports is the one category where the sign flips with price**: refusing expensive esports is
strongly right (−21pp at 0.60–0.80, −34pp at 0.80–0.90, −30pp at 0.90–1.01), refusing cheap esports
is mildly wrong (+6.68pp at 0.20–0.40, +22.86pp at 0.00–0.05 but n=55 and no verdict).

*(Row-weighted variants are 1.5–4× larger with 3–10× fewer markets — e.g. `0.90-1.01 | esports`
is n=729 / 93 markets / −42.33pp when weighted by refusal count. They live in `cells_rows` and are
not quoted as verdicts.)*

### By refusal rule (distinct candidates, n≥100)

| rule | n | markets | win% | mean px | excess pp | CI90 | pnl/share | ROI | RuleSet field that would have to move |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| blacklist category | 288 | 245 | 48.26 | 0.4325 | **+5.02** | [0.78, 9.65] | 14.44 | +11.6% | `c200Blacklist` / `standardBlacklist` |
| wallet daily copy cap | 663 | 517 | 55.05 | 0.5368 | +1.37 | [−1.68, 4.40] | 9.07 | +2.6% | `maxCopiesPerWalletPerDay` (40) |
| time-to-resolution floor | 591 | 563 | 46.36 | 0.4549 | +0.88 | [−2.35, 4.10] | 5.18 | +1.9% | `minTimeToResolutionHours` (2) |
| liquidity floor | 215 | 180 | 53.02 | 0.5341 | −0.39 | [−5.73, 4.36] | −0.83 | −0.7% | `minLiquidity` (750) |
| near certainty price | 792 | 430 | 86.87 | 0.8865 | −1.78 | [−3.29, −0.28] | −14.10 | −2.0% | `maxEntryPrice` (0.95) / `c200MaxEntryPrice` (0.8) |
| drift gate | 1,463 | 835 | 57.89 | 0.5965 | −1.76 | [−4.92, 0.88] | −25.75 | −3.0% | `maxPriceDrift` (0.004) / `longshotDriftCap` |
| coalesce / dedupe | 899 | 860 | 40.49 | 0.4357 | **−3.08** | [−5.64, −0.77] | −27.67 | −7.1% | `maxMarketLegsPerMarketId` (2) |
| confidence floor | 136 | 107 | 50.74 | 0.5829 | **−7.55** | [−15.37, −0.14] | −10.27 | −13.0% | `minConfidence` (0.7) / `longshotMinConfidence` (0.55) |
| multi-gate (≥2 rules fired) | 9,965 | 7,118 | 56.25 | 0.5866 | **−2.41** | [−3.34, −1.46] | −240.09 | −4.1% | — (no single field) |

Full `reason` and `band_x_reason` and `reason_x_cat` tables in the JSON; 12 rule classes and 42
reason×category cells clear n≥30.

### Rule-set version

Nothing monotone. The positive `band_x_version` cells are scattered across 20+ versions with n=31–456
and CI lower bounds near zero (v21 +27.67pp at n=31, v48 +22.01pp at n=36, v62 +16.30pp at n=63,
v60 +10.54pp at n=242, v35 +11.27pp at n=121). No version story survives; these are the cells most
likely to be noise, and I would not use version as an axis for a lever.

---

## 3. Ranked verdicts

Criteria: **n ≥ 100 distinct candidates, ≥ 25 distinct markets, |excess| ≥ 2pp, and the 90%
market-clustered CI excludes zero.** 25 cells pass as WRONG-looking, 63 as RIGHT-looking.

### Refusal looks WRONG (positive excess, CI excludes zero)

| # | cell | n | mkts | win% | px | excess pp | CI90 | pnl/share | RuleSet field to admit |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| 1 | 0.05–0.20 \| drift gate | 118 | 65 | 33.05 | 0.1346 | **+19.59** | [8.53, 32.32] | 23.11 | `maxPriceDrift` — **see caveat below, do not act** |
| 2 | 0.05–0.20 \| politics | 157 | 71 | 31.85 | 0.1322 | +18.63 | [4.54, 33.61] | 29.25 | `longshotMinCopyScore` / `longshotMinConfidence` |
| 3 | 0.05–0.20 \| score 60–70 | 158 | 118 | 27.22 | 0.1340 | +13.82 | [6.32, 21.61] | 21.83 | `minCopyScore` (80) is the bar these miss; `longshotMinCopyScore` (70) |
| 4 | 0.20–0.40 \| 60–70 \| esports | 143 | 120 | 44.06 | 0.3129 | +12.77 | [6.76, 18.77] | 18.26 | `c200Blacklist` is too broad at this price |
| 5 | 0.05–0.20 \| 35–60 \| sports | 106 | 105 | 23.58 | 0.1175 | +11.83 | [4.73, 18.04] | 12.55 | `longshotMinCopyScore` |
| 6 | 0.60–0.80 \| v35 | 121 | 74 | 80.17 | 0.6889 | +11.27 | [3.07, 18.90] | 13.64 | historical only — v35 is not the live version |
| 7 | 0.20–0.40 \| v60 | 242 | 191 | 41.74 | 0.3119 | +10.54 | [4.25, 15.63] | 25.52 | historical only |
| 8 | 0.20–0.40 \| watchlist | 207 | 164 | 41.06 | 0.3167 | +9.39 | [3.02, 16.33] | 19.45 | `watchlistScore` (35) → `minCopyScore` (80) |
| 9 | 0.00–0.05 \| score 35–60 | 162 | 150 | 9.88 | 0.0197 | +7.90 | [4.10, 12.31] | 12.80 | `longshotMinCopyScore` / `c200LongshotBandFloor` |
| 10 | 0.05–0.20 \| sports | 222 | 215 | 19.37 | 0.1205 | +7.32 | [3.15, 12.06] | 16.26 | `longshotMinCopyScore` |
| 11 | 0.20–0.40 \| score 60–70 | 577 | 506 | 38.47 | 0.3172 | +6.75 | [3.42, 10.48] | 38.95 | `minCopyScore` |
| 12 | 0.05–0.20 \| score 35–60 | 435 | 367 | 18.85 | 0.1212 | +6.74 | [2.16, 11.01] | 29.30 | `longshotMinCopyScore` |
| 13 | 0.20–0.40 \| esports | 543 | 423 | 37.57 | 0.3089 | +6.68 | [3.48, 10.48] | 36.28 | `c200Blacklist` |
| 14 | band 0.05–0.20 | 932 | 723 | 18.99 | 0.1253 | +6.46 | [2.80, 10.15] | 60.24 | `c200MainPathMinEntryPrice` (0.2) |
| 15 | band 0.00–0.05 | 316 | 274 | 6.96 | 0.0187 | +5.09 | [2.69, 7.63] | 16.09 | `c200LongshotBandFloor` (0.05) |
| 16 | blacklist category (all prices) | 288 | 245 | 48.26 | 0.4325 | +5.02 | [0.78, 9.65] | 14.44 | `c200Blacklist` |
| 17 | band 0.20–0.40 | 2,113 | 1,687 | 34.22 | 0.3141 | +2.80 | [0.88, 4.85] | 59.24 | `c200MainPathMinEntryPrice` (0.2) |

**Caveat that kills #1 (and caps #2–#3):** the drift gate refuses *because the price moved*, and it
writes the move into `risksJson`. The recorded `detectedPrice` is the **pre-drift** price, so a
counterfactual taken at it is not a price anyone could have paid. Re-pricing those candidates at the
price the gate itself measured (`drift_price_basis_check` in the JSON):

| band | n | against-us | in-favour | excess as recorded | excess drift-corrected | excess, **against-us rows only** |
|---|---:|---:|---:|---:|---:|---:|
| 0.00–0.05 | 177 | 36 | 141 | +9.96 | +10.40 | **−1.86** |
| 0.05–0.20 | 467 | 110 | 357 | +8.21 | +11.06 | **−2.99** |
| 0.20–0.40 | 1,273 | 409 | 864 | +3.88 | +9.43 | **−6.31** |
| 0.40–0.60 | 3,310 | 1,569 | 1,741 | 0.00 | +1.88 | **−3.45** |
| 0.60–0.80 | 2,159 | 565 | 1,594 | −8.89 | −1.61 | **−13.19** |

Read this plainly: on the subset where the price moved *against* us after detection (the case where
the drift gate is protecting a real entry price we can no longer get) the excess is **negative in
every band** — refusing those was right. The positive drift-gate excess lives entirely in rows where
the price moved *in our favour* after detection, i.e. the refusal is only expensive because we
would have had to wait for a better price that we did not have a rule to wait for. That is a
different lever (delayed entry), not "raise `maxPriceDrift`".

### Refusal looks RIGHT (negative excess, CI excludes zero)

| # | cell | n | mkts | win% | px | excess pp | CI90 | pnl/share | RuleSet field |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| 1 | 0.60–0.80 \| 35–60 \| esports | 143 | 130 | 34.97 | 0.6939 | **−34.43** | [−41.65, −27.05] | −49.23 | `c200Blacklist` (+ `minCopyScore`) |
| 2 | 0.60–0.80 \| v60 | 319 | 255 | 43.89 | 0.6826 | −24.37 | [−29.50, −19.61] | −77.75 | historical |
| 3 | 0.60–0.80 \| esports | 549 | 408 | 47.36 | 0.6868 | −21.32 | [−24.95, −17.10] | −117.04 | `c200Blacklist` |
| 4 | 0.60–0.80 \| 80+ \| esports | 141 | 126 | 48.94 | 0.6802 | −19.09 | [−26.05, −11.55] | −26.92 | `c200Blacklist` |
| 5 | 0.60–0.80 \| 60–70 \| esports | 204 | 175 | 51.96 | 0.6868 | −16.72 | [−22.81, −11.37] | −34.10 | `c200Blacklist` |
| 6 | 0.60–0.80 \| 60–70 \| sports | 173 | 162 | 51.45 | 0.6637 | −14.92 | [−21.11, −8.75] | −25.81 | `c200MaxEntryPrice` (0.8) |
| 7 | 0.80–0.90 \| 70–80 | 117 | 103 | 71.79 | 0.8480 | −13.01 | [−20.21, −5.27] | −15.22 | `c200MaxEntryPrice` (0.8) |
| 8 | 0.20–0.40 \| v75 | 134 | 130 | 18.66 | 0.3159 | −12.93 | [−18.32, −7.52] | −17.33 | historical |
| 9 | 0.80–0.90 \| 35–60 \| politics | 106 | 71 | 72.64 | 0.8547 | −12.83 | [−24.54, −3.09] | −13.60 | `c200MaxEntryPrice` |
| 10 | score 35–60 \| esports | 536 | 462 | 38.25 | 0.5103 | −12.79 | [−16.68, −8.81] | −68.54 | `c200Blacklist` |
| 11 | band 0.80–0.90 | 1,306 | 956 | 75.96 | 0.8499 | −9.03 | [−11.84, −6.31] | −117.99 | `c200MaxEntryPrice` |
| 12 | band 0.60–0.80 | 2,915 | 2,183 | 62.81 | 0.6893 | −6.12 | [−8.00, −4.30] | −178.33 | `c200MaxEntryPrice` |

The clearest, most defensible verdicts in the whole scan are all the same shape: **refusing
expensive esports (0.60–1.01) is strongly right, by 21–34pp.** That is the `c200Blacklist` doing
real work at prices where the blacklist overlaps the entry-price cap. On candidate counts it rests
on 408 markets at 0.60–0.80, 87 at 0.80–0.90 and 67 at 0.90–1.01 — the 0.60–0.80 cell alone is the
strongest single result in the scan.

---

## 4. Bottom line

**There is no admission lever visible at n=15,250 that is not already contradicted by the filled
book.** Three findings support that, in order of weight:

1. **The whole refusal population was refused correctly, by a small margin.** Excess −1.81pp
   (CI [−2.65, −0.97]) over 15,250 candidates, −$275.29 per-share counterfactual PnL, ROI −3.1%.
   Skip alone is −2.26pp (CI [−3.13, −1.47]). A lever would have to beat that, not just clear zero.

2. **Every positive cell is the same bet: cheap longshots (entry < 0.40).** The 0.05–0.20 band is
   +6.46pp (n=932, 723 markets) and 0.20–0.40 is +2.80pp (n=2,113, 1,687 markets). But the **filled**
   C-200 book — the only place where we actually bought at those prices — has the *opposite* sign in
   exactly those bands:

   | band | filled n | filled win% | filled mean px | **filled excess** | filled PnL | refused candidates excess |
   |---|---:|---:|---:|---:|---:|---:|
   | 0.05–0.20 | 74 | 10.8 | 0.1287 | **−2.06pp** | **−$848.91** | +6.46pp |
   | 0.20–0.40 | 215 | 28.4 | 0.3100 | **−2.63pp** | −$156.26 | +2.80pp |
   | 0.40–0.60 | 109 | 52.3 | 0.4947 | +2.83pp | −$3.90 | −0.02pp |
   | 0.60–0.80 | 112 | 71.4 | 0.6827 | +3.16pp | +$25.29 | −6.12pp |
   | all filled | 511 | 40.3 | 0.4043 | −0.12pp | −$1,003.78 | −1.81pp |

   Same price level (0.128 vs 0.125), opposite conclusion. The refusal is priced at a **mid/snapshot
   with no fill model**, and these are the bands where a fill model is least optional. The honest
   read: the counterfactual's +6.46pp is an upper bound that the one real experiment we ran
   (buying 74 of them) failed to reproduce. **Do not treat the longshot cells as a lever.**

   Note the structural version of this: the filled book's excess is positive only at 0.40–0.80, i.e.
   the gates currently refuse the two bands where we make nothing and admit the one where we lose.
   But that is a **size** statement (`c200LongshotBandFactor` 3.5 put 3.5× size on the exact band
   with −2pp excess), and the sub-0.20 loss of −$868.91 is 87% of the lane's loss; the refusal
   counterfactual cannot adjudicate size.

3. **One class does survive**: **watchlist candidates**, +2.51pp, CI **[+0.21, +5.10]**, n=1,468 over
   1,019 markets, ROI +4.4%. It is the only refusal class that is positive, CI-excludes-zero, and
   **has no filled legs to contradict it** (watchlist rows were never copied). Its positives are
   again longshot-concentrated (0.20–0.40 | watchlist +9.39pp on 207 candidates / 164 markets,
   CI [3.02, 16.33]), so the same fill caveat applies with less force. The field that would have to
   move is `watchlistScore` (35) vs `minCopyScore` (80) — i.e. admitting part of the watchlist band
   into `paper_copy`. At +2.5pp on ~1,500 candidates this is a small, plausibly real edge, and it is
   the only admission hypothesis I would forward-read.

**Is the counterfactual data too thin?** Not too thin — 15,250 distinct bets over 9,489 markets with
a decisive venue outcome is enough to say the refusals were right in aggregate and to kill several
candidate levers. It is **biased in a known direction** (65.3% of rows have no outcome at all; the
0.90–1.01 band is 38.4% of the uncovered rows vs 14.6% of the covered ones) and it is **structurally
blind to the thing that would decide the longshot question** — fillability at the recorded price.
So: thin on much of the book, thick enough on the refusals of favourites and on esports to be
actionable there, and structurally unable to settle the one lever it appears to point at.

What would change my mind on the longshot cells: a forward read that fills at the recorded price on
a small size with no longshot size factor. What would change it on the watchlist class: the same,
since there is no contradicting book.

---

## 5. Failures I found and fixed before trusting any number

**(a) Row repetition manufactures an edge.** The refusal population re-refuses a candidate every
cycle the gate declines it: the 118,811 rows collapse to 15,250 candidates, and the worst offender
(`0.40-0.60 | v3`, 10,502 rows) is only **83 distinct markets, 126 rows per market**. The first pass
(row-weighted, `cells_rows` in the JSON) reported cells like `0.40-0.60 | v21` with 922 rows and 29
markets at +41.86pp — a handful of markets refused dozens of times. All verdicts are therefore drawn
on distinct candidates, and a verdict additionally requires ≥25 distinct markets. Row-weighted cells
are published but must never be quoted as an edge: they measure how *often* a gate fired, not what
the class would have paid. (`rows_per_market` is in every cell.)

**(b) The recorded price is stale exactly where the refusal is about price.** See the drift
correction in §3 — the top WRONG cell is an artefact of pricing a pre-drift entry.

**(c) Label comparison is case-sensitive unless normalised.** `NO` vs `No`; caught by the
`refusal-counterfactual.py` header and avoided here.

**(d) The counterfactual has no fills, fees, spread or exits.** The filled-book table in §4 is the
only place those exist, and it is the reason the bottom line is a "no".

---

## Reproduction

```
.venv-ml/bin/python scripts/skip-lever-scan.py     # ~13s, numpy optional, read-only DB
```
Writes `data/skip-lever-scan.json`: funnel, coverage by price band, method, the drift price-basis
check, `verdict_wrong` / `verdict_right`, and 382 candidate-level cells across 10 axes
(`band`, `band_x_score`, `band_x_cat`, `band_x_version`, `band_x_reason`, `band_x_decision`,
`band_x_score_x_cat`, `reason`, `reason_x_cat`, `score_x_cat`) plus the 765 row-weighted cells for
comparison.
