# ML data sufficiency — is the lane short of LABELS or short of FEATURES? (2026-12-22)

*Instrument:* `scripts/ml-learning-curve.py` → `data/ml-learning-curve-20261222.json` (read-only; no RuleSet, no promotion, no `scripts/recommend.py`).
*Builds on:* `scripts/ml-probe-20261222.py` → `data/ml-probe-20261222.json` (full 25-feature LGBM AUC 0.6534, price-only LGBM 0.6605, raw `entry_price` 0.6913 on the same split).
*Population:* `training_data.csv`, 6,818 rows, 5,188 markets, 257 wallets, 2026-07-15 → 2026-12-21.
*Split (identical to the probe):* time split on `decision_at`, first 70% train (4,772) / last 30% test (2,046). The tail is **never resampled** — every learning-curve point is scored on the same 2,046 rows.
*Label:* `y_net_entry`. Train base rate 0.5696, tail base rate 0.2713.

**Verdict: BETTER FEATURES.** The learning curve is flat at the top (the last doubling of data *loses* 0.0012 AUC); a 1-feature price model trained on 10% of the rows (477 rows) already ties the 22-feature model on 100% (4,772 rows) — 0.6422 vs 0.6441 — and both sit 0.047 AUC below raw `entry_price` (0.6913). More labels cost ~3.1 years at the current accrual rate and would buy ≈0.004 AUC per doubling, which is less than the noise between seeds.

---

## 1. Leak audit (done here, not inherited)

`ml-probe-20261222.py` shipped a `LEAKY` set; the probe's list is not copied. A column is an outcome if it is only knowable after the position resolves.

- **Dropped, outcome-derived:** `pnl_net_entry` / `pnl_gross` / `pnl_net_full` (the label is a sign of `pnl_net_entry` — the money columns *are* the answer), `y_net_entry`, `y_outcome` (labels), `exit_price`, `terminal_at`, `legacy_was_good` (a prior verdict on the same trade), `fee_entry_usd`, `fee_exit_usd`, plus the row identifiers.
- **Not outcomes, but dropped in the `clean` variant** because they identify *when* a row happened rather than anything about it: `rule_set_version` (73 levels, median 43 rows, and its y-rate runs 0.800 at v2 → 0.152 at v73 — a regime base rate wearing an id), `era`, `status` (terminal state: `closed` y 0.528 vs `resolved` y 0.420), `fee_rate` (set by the rule version; 0.05 on 79% of rows — the same proxy renamed).
- **Kept (22):** `entry_price`, `detected_price`, `wallet_entry_price`, `size_usd`, `observed_size_usd`, `raw_spread`, `raw_liquidity`, `raw_volume`, `wallet_quality_score`, `category_fit_score`, `entry_timing_score`, `spread_score`, `liquidity_score`, `thesis_score`, `copy_score`, `horizon_to_resolution_hours`, `sentiment_n`, `sentiment_delta_signed`, `sentiment_delta_50`, `venue`, `decision`, `bot_id`. `sentiment_*` is **96.8% null** — carried, not trusted; it cannot be anything but noise.

The `full` variant (25 features) is kept so the delta from the time-identity columns is visible: it ranks slightly **better** on the tail than `clean` (+0.0045 AUC at 100% of the data, +0.0077 at 10%) and is **0.013 worse on Brier** (0.2356 vs 0.2230 at 100%, 0.2677 vs 0.2506 at 10%) — the era/rule-version columns carry the old base rate, so they help order the tail slightly while making the probabilities confidently wrong. Neither variant beats the price on AUC, and the learning-curve shape is the same in both (see §3).

## 2. Learning curve — AUC and Brier on the held-out tail by train-set size

LightGBM binary, `n_estimators=400, lr=0.03, num_leaves=31, min_child_samples=30, subsample=0.9, colsample_bytree=0.8`. **Only the train-set size varies.** 5 seeds (0–4), rows drawn without replacement per seed; mean and [min, max] across seeds. `bss` = Brier skill vs the constant base-rate forecast (0 = no skill).

### `clean` — 22 leak-stripped features

| train rows | % of train | AUC mean | AUC [min, max] | Brier | BSS | top-20% mean net PnL |
|---:|---:|---:|---|---:|---:|---:|
| 477 | 10% | 0.6302 | [0.6147, 0.6499] | 0.2506 | −0.268 | +0.184 |
| 1,193 | 25% | 0.6335 | [0.6071, 0.6514] | 0.2535 | −0.282 | −0.008 |
| 2,386 | 50% | 0.6347 | [0.6240, 0.6455] | 0.2342 | −0.185 | +0.045 |
| 3,579 | 75% | **0.6453** | [0.6412, 0.6480] | 0.2236 | −0.131 | −0.156 |
| 4,772 | 100% | 0.6441 | [0.6372, 0.6498] | 0.2230 | −0.128 | +0.167 |

### `price_only` — 1 feature (`entry_price`), the thing the gate compares against

| train rows | 10% | 25% | 50% | 75% | 100% |
|---|---:|---:|---:|---:|---:|
| AUC mean | **0.6422** | 0.6380 | 0.6419 | 0.6532 | **0.6577** |
| Brier | 0.2231 | 0.2305 | 0.2261 | 0.2227 | 0.2212 |

### `full` — 25 features including the time-identity columns

| train rows | 10% | 25% | 50% | 75% | 100% |
|---|---:|---:|---:|---:|---:|
| AUC mean | 0.6379 | 0.6456 | 0.6352 | 0.6538 | 0.6486 |
| Brier | 0.2677 | 0.2702 | 0.2617 | 0.2423 | 0.2356 |

**Reference points on the same 2,046-row tail:** raw `entry_price` as a score — AUC **0.6913**, Brier 0.2056.

Four readings that decide the question:

1. **The 22-feature model at 100% of the data (0.6441) does not beat the 1-feature price model at 100% (0.6577)** — adding 21 non-price features to the price costs **0.0136 AUC** out of time. This reproduces the probe's finding that the full model loses to price-only, and shows it is not a small-sample artefact: it holds at every size in the curve.
2. **The 1-feature price model on 10% of the rows (0.6422) ties the 22-feature model on 100% (0.6441)** — a 0.0019 gap, inside one seed's own range ([0.6372, 0.6498]). Spending labels on these features does not buy what the price already carries.
3. **The last doubling is negative**: 3,579 → 4,772 rows moves AUC 0.6453 → 0.6441 (−0.0012). Total climb across the whole 10× range (477 → 4,772) is **+0.0139**. The seed ranges at the top overlap heavily, so the curve is *flat, not rising*.
4. **Brier never beats the constant forecast.** BSS is negative at every size and *best* at 100% (−0.128) — the model is still improving slightly on calibration while ranking flat. The honest Brier baseline on the tail is the constant base rate (0.1977), which beats raw `entry_price` (0.2056) too: the price dominates on *ranking* and loses on *calibration*, because the tail base rate fell to 0.271 while the price is not recalibrated to the new regime.

## 3. Extrapolation — what would +0.01 AUC cost?

**Fit 1 (log-linear):** `AUC(n) = a + b·ln n` → a = 0.5884, b = 0.006517 (0.00452 per doubling), **RMSE 0.0027** (on the 5 mean points).
**Fit 2 (power law):** `AUC(n) = A_inf − b·n^−c` → A_inf = 0.9613, b = 0.3764, **c = 0.02** (grid lower bound — degenerate, i.e. the data prefer the log form), **RMSE 0.0027**.

Both are fits to 5 points with seed noise of ±0.006, so treat the *level* of the extrapolation as an upper bound on optimism, not a forecast.

| n_train | log fit | power fit | vs price-only at 100% (0.6577) | vs raw price (0.6913) |
|---:|---:|---:|---|---|
| 4,772 (today) | 0.6436 (actual 0.6441) | 0.6436 | −0.0136 | −0.047 |
| 9,544 (2×) | 0.6482 | 0.6480 | −0.0095 | −0.043 |
| 23,860 (5×) | 0.6541 | 0.6537 | −0.0036 | −0.037 |
| 47,720 (10×) | 0.6586 | 0.6579 | **+0.0009** | **−0.033** |

- **n for +0.01 AUC over today's 0.6441** (target 0.6541): log fit **22,136 train rows** (≈4.6× today); power fit **25,626**; the local-doubling estimator is **undefined** because the last doubling was negative. So even taking the fits at face value, +0.01 AUC costs ~4.6–5.4× the data.
- **The curve is not climbing.** `still_climbing = false`: marginal AUC of the next doubling is −0.0012, against a seed range of ±0.006.
- **10× the data still would not reach the bar.** Under either fit, 47,720 train rows land at 0.658 — a statistical tie with the price-only model at today's 4,772 rows, and 0.033 short of raw `entry_price`. Note that the price-only baseline itself needs ~20,600–22,300 train rows for +0.01 (its own marginal gain per doubling is +0.0045), so being "near its ceiling" is not special to the 22-feature model — the *difference* is that the 22-feature model starts 0.047 below the score it must beat.
- **The `full` variant is no different in shape:** total climb across the 10× range +0.0107, marginal AUC of the last doubling **−0.0052**, n for +0.01 = 39,899 (log) / 44,421 (power) train rows. Keeping the time-identity columns makes the extrapolation *worse*, not better.

## 4. Label supply — how many labels exist, and how fast do they arrive

### The fit universe (`training_data.csv` / `export_rows` in `data/ml-ledger.jsonl`)

| quantity | value |
|---|---|
| fit rows today | **6,818** (4,772 train / 2,046 tail) |
| distinct markets / wallets | 5,188 / 257 |
| date range | 2026-07-15 → 2026-12-21 |
| ledger entries | 66 (daily chain), 2026-10-19 → 2026-12-21 |
| rows then → now | 4,994 → **6,802** |
| accrual, all-time | **28.6 rows/day** |
| accrual, last 14 days | **22.2 rows/day** |
| time to **2×** (13,636 rows) | 238 days (all-time rate) / 307 days (recent rate) — **8–10 months** |
| time to **10×** (68,180 rows) | 2,138 / 2,763 days — **5.9–7.6 years** |
| time to the extrapolated +0.01 target (22,136 train rows → 31,623 total) | 24,821 more rows → **867 days all-time / 1,120 days recent — 2.4–3.1 years** |

Label latency is the other half of the supply: in the wider universe only **16.5%** of decisions from the last 30 days are labelled against **78.8%** of those older than 60 days — a label arrives roughly two months after the decision. `terminal_pct` is 100 in the ledger (the fit population is fully terminal by construction); the lag shows up in the 94k universe, not in the fit rows.

### The wider label universe (`data/ml/decisions.csv`, refreshed 2026-12-21 11:42)

| quantity | value |
|---|---|
| decisions | **94,156** (2026-07-14 → 2026-12-21) |
| labelled (`y_side_win` not null) | **67,917** (72.1%) — 10× the fit set |
| unlabelled | 26,239 (`abstain_open` 22,391, `no_market` 3,838) |
| label mix (`label_status`) | no 54,927 / abstain_open 22,391 / yes 13,000 / no_market 3,838 |
| base rate of `y_side_win` | **0.783** |
| `acted_any` | 6,116 (6.5% of decisions) |
| labelled **and** acted | **3,689** — *smaller than the fit set* |
| decisions/day over the range | 589.8 (December alone: ~124/day) |
| overlap with the fit set | 4,843 `decision_id` / 5,178 `market_id` |
| `markets.csv` | 58,132 markets, mtime 2026-12-21 |

**The 67,917 labelled decisions are not 10× the labels available to this model.** They answer a different question — `y_side_win` (did the side win, base rate 0.783) vs the fit label `y_net_entry` (was the entry net-positive, 0.570 train / 0.271 tail). And the fit label only exists on *acted* rows: labelled **and** acted is 3,689, which is *less* than the 6,818 rows already in `training_data.csv`. `data/ml/prep-baseline.json` also shows that on the `y_side_win` population the price-only AUC is **0.8671** (train 16,461 / test 50,921) — switching to that label moves the bar up from 0.69 to 0.87, not down.

So: **2× the fit labels is ~8–10 months of waiting; 10× is ~6–7 years; the +0.01-AUC target is ~3 years.** Nothing in the wider universe short-cuts that without changing the question.

## 5. Regime split — is the degradation a data problem or a calibration problem?

Base rate by era: `pre-kelly-v1-48` 3,784 rows @ **0.5965** → `kelly-window-v49-57` 846 @ **0.4634** → `exposure-v58plus` 2,188 @ **0.2852**. By month: Jul 0.692 → Aug 0.546 → Sep 0.465 → Oct 0.417 → Nov 0.210 → Dec 0.159. The tail (2,046 rows) is **100% `exposure-v58plus`** — the regime split and the time split are the same cut, which is why the probe's "test" number looks like a collapse: it is the old model scored on a new regime.

| experiment | train n | test n | clean model AUC | price-only LGBM | raw `entry_price` |
|---|---:|---:|---:|---:|---:|
| all-era train → tail (the probe's split) | 4,772 | 2,046 | 0.6462 | 0.6577 | **0.6913** |
| **old eras only → current era** (out-of-regime) | 4,630 | 2,188 | **0.6496** | 0.6569 | **0.6898** |
| **current era only, time-split inside it** (retrained) | 1,531 | 657 | **0.6546** | 0.6735 | **0.7133** |
| all-era model on those same 657 newest rows | 4,772 | 657 | 0.6888 | — | — |

- **Does the old-regime model degrade on the new one?** Barely, in ranking: 0.6496 out-of-regime against 0.6462 for the all-era model on the tail. There is no AUC cliff. It loses to the price either way (0.6569 price-only, 0.6898 raw).
- **Does retraining on the recent era alone help?** Not on AUC — 0.6546 vs 0.6888 for the all-era model on the same 657 rows (**−0.0342**), and still 0.06 below raw price on those rows. It *does* help calibration: Brier **0.2068 → 0.1566** (+0.0502), because the era's base rate is 0.164 and the all-era model is anchored at 0.570. That is a recalibration fix, not a ranking fix — and it costs no labels (a 1-line prior/intercept shift), whereas the label cost of a proper retrain is what §4 prices.
- **Brier on the tail:** constant base rate 0.1977, raw `entry_price` 0.2056, `clean` model 0.2230. On this tail the honest calibration baseline is the constant, and no model beats it.

The regime shift therefore argues *against* "MORE DATA": it is a base-rate move that a recalibration handles, and the label volume required to fit the new regime from scratch (1,531 rows exist in it today at 22–29 rows/day) is ~8–10 months away.

## 6. Verdict

**BETTER FEATURES** — not more labels, and not "neither" (the lane is not broken; it just has no feature that beats the price).

The three-line case:

1. **The curve is flat where it matters.** 10× the data buys +0.0139 AUC in total, the last doubling *loses* 0.0012, and BSS is negative at every size. 2× is 8–10 months of accrual.
2. **The features add nothing the price does not have.** The 1-feature price model at 10% of the rows (0.6422) ties the 22-feature model at 100% (0.6441); adding 21 non-price features to the price *costs* 0.0136 AUC out of time; the model must beat raw `entry_price` = 0.6913 and sits 0.047 below it at any size.
3. **The regime split is calibration, not data.** Out-of-regime AUC holds (0.6496 vs 0.6462); retraining on the recent era alone fixes Brier (+0.050) and hurts AUC (−0.034). Recalibrating the intercept is free; the labels are 3 years away.

**What would change this answer.** A feature that carries entry-to-exit information the price does not — the candidates the export does not have: the *exit rule* that fired and its price path, order-book depth at entry beyond `raw_spread`/`raw_liquidity`, wallet-level realised performance restricted to trades *before* the decision, or a label that is not a near-deterministic function of `entry_price` and the fee (the `y_net_entry` label is a sign of `entry_price` plus a 5% fee, which is why the price is nearly a sufficient statistic — `pnl_net_entry` mean is −8.93 when y=0 and +11.16 when y=1). If a future probe finds such a feature and the curve is still flat, then the answer flips to MORE DATA — this script is the instrument to re-run at that point, and it is also the honest reason not to schedule a from-scratch retrain until then.

**Caveats.** 5 seeds; LightGBM hyperparameters fixed (`n_estimators=400, lr=0.03, num_leaves=31`), so a tuned model could shift the *level* by a few thousandths — the *shape* (last doubling negative, 1-feature model tying the 22-feature model) is insensitive to that. The four-point-in-regime experiment (n_test 657) has one seed and no CI; it is quoted for direction, not as a level. The power-law fit hit the lower bound of its grid for `c` (0.02), i.e. the data prefer the log form; both fits are reported because they agree on the n-for-+0.01 answer (22,136 vs 25,626).
