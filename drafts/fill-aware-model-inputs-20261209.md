# Fill-aware model inputs — the two ML exporters

**Card:** `fill-aware-model-inputs` (roadmap) · **Approval:** `apr-fill-aware-model-inputs`, Lane A, approved 2026-12-09T15:24Z
**Status: PROPOSAL ONLY — NOTHING APPLIED.** No `apply-vNN` run, no `prisma/dev.db` write, no commit, no merge, no artifact regenerated.
Read-only: `prisma/dev.db` via `file:...?immutable=1`, the two CSVs as they sit on disk, and the ML-1 fit harness run against **copies** of `training_data.csv` in a scratch directory (its output went to the scratch `data/`, never the repo's).
Read clock 2026-12-09T15:2x–15:4xZ. Level = one settled leg unless a line says otherwise.

---

## Verdict

**Apply the filter to both exporters — but as step 1 of two, with the card's own decision rule amended.**

The card's premise holds and is in fact **twice as large as the card states**: the never-filled legs are 14.3% of the file the model actually fits on (not 6.9%, which is their share of the *pre-dedupe* join), they carry **35% of the fit file's net-entry PnL**, and they are the file's **best-looking cohort per leg**. Two things the card does not say, both measured below:

1. **The two exporters are not symmetric.** `training_data.csv` is regenerated **every night** by `scripts/ml-daily.sh` and is contaminated *today*. `data/decision-dataset.csv` is **frozen at 2026-09-13** and contains **zero** never-filled legs — the filter there is a *guard*, not a correction. That difference decides the shape of the apply, and it is why regenerating the frozen artifact must **not** ride along with the filter.
2. **The card's decision rule ("price's own AUC moves ≤ 0.005, so the conclusions do not move") is measured on the wrong axis.** On the pooled file it moves **+0.0035** (passes). On the **era-stratified holdout** — the only population that contains fill verdicts at all — it moves **+0.048**, price's apparent *regime decay* largely disappears, and the one candidate that clears the AUC bar today stops clearing it. The gate's bottom line does not flip — nothing is promotable in either population — but the evidence underneath it does, and the operator should approve that knowing it.

Four decisions at the bottom; the recommended branch is first in each.

---

## 1. What is broken

| File | Line | What it does | What it is missing |
|---|---|---|---|
| `scripts/build-decision-dataset.py` | `load_rows()` L81–96 | `SELECT … FROM PaperTrade JOIN DecisionJournal JOIN ObservedTrade WHERE pt.status IN ('resolved','closed') AND pt.isDemo=0 AND pt.realizedPnl IS NOT NULL AND pt.entryPrice > 0 AND pt.entryPrice < 1` | `fillStatus` is not even **selected**, so the artifact cannot be audited for it |
| `scripts/export-training-data.ts` | L233–257 | identical WHERE clause, identical joins | same |

Both then collapse duplicate-accumulation rows on `(botId, walletAddress, marketId, outcome)` in `openedAt` order (`build-decision-dataset.py` L99–109, `export-training-data.ts` L259–267 via `dedupeFirstPerPosition`).

A leg with `PaperTrade.fillStatus = 'unfilled'` is one the fill resolver **proved** the venue tape never reached: the maker level was never traded. In both files it is nevertheless

* a **row** in the model's population,
* carrying an `entry_price` the model treats as a tradable price, and
* carrying `realizedPnl` — so a fabricated `y_net_entry = 1` label whenever a never-bought leg *would* have won.

That is the same defect class the fill-aware population law (`scripts/lib/population.py`, `src/lib/win-rate.ts`) closed on the reporting surfaces in 2026-12-08/09; both model-input exporters were left out.

---

## 2. The two exporters are not the same instrument

| | `training_data.csv` | `data/decision-dataset.csv` |
|---|---|---|
| Producer | `scripts/export-training-data.ts` | `scripts/build-decision-dataset.py` |
| Runs | **nightly**, `scripts/ml-daily.sh` step `export-training` (last write 2026-12-09T05:36Z) | **not in any chain**; last write **2026-09-13**, i.e. 87 days old |
| Rows on disk | 6,534 | 3,516 |
| `fillStatus` in that file | 5,209 NULL + **935 unfilled** + 390 filled | **3,516 NULL — zero fill verdicts exist for its span** |
| Consumed by | `src/lib/ml1-read.ts` (the ML-1 fit/gate population), `ml1-bar-restatement.ts`, `ml-already-decided-read.py`, `capture-fee-schedules.ts` | `src/lib/ml1-read.ts` (the *bar* reference), `src/lib/ml1-fit-candidate.ts`, `scripts/fit-price-edge.py` → `PRICE_EDGE_SPEC_V1` (**shadow-only, wired into nothing**), `wallet-feature-priors.py`, `horizon-margin-replay.py` |
| Today's defect | **live**: 14.3% of every night's fit population is a leg that was never bought | **latent**: zero bad rows today; it imports 936 the moment anyone regenerates it |

Two consequences the card did not draw:

* **The filter on the Python exporter is free today and expensive to skip tomorrow.** Its own artifact is clean by *luck* (the fill resolver's epoch starts at v58, after the artifact's last day), not by rule.
* **Regenerating it is a different, much larger change than filtering it.** The file is the *bar population* the ML-1 promotion constants were cut from (0.7285 / 0.2115 on 3,516 pre-kelly-era rows) and the frozen baseline its sibling exporter reconciles against. Regenerating moves the population to today's 6,537 rows — a measurement change to the gate, not a bug fix. **This proposal filters the script and does not regenerate the artifact** (FLAG 2).

---

## 3. Evidence

### 3.1 The population, at both levels

Reproduces the card's headline exactly, on the card's own (raw-join) basis — then shows the basis the **file** uses:

```
RAW join, both exporters' own WHERE (13,587 legs):
  all rows                        n=13587  base(y_win)=0.5669  priceAUC=0.7499  Brier=0.2018
  positions only (drop unfilled)  n=12647  base=0.5978         priceAUC=0.7478  Brier=0.2007
  unfilled only                   n=940    base=0.1521         priceAUC=0.6087  Brier=0.2171
AFTER dedupeFirstPerPosition = the emitted file (6,537 legs):
  all rows                        n=6537   base=0.4943         priceAUC=0.7433  Brier=0.2078
  positions only (drop unfilled)  n=5601   base=0.5515         priceAUC=0.7397  Brier=0.2062
  unfilled only                   n=936    base=0.1517         priceAUC=0.6088  Brier=0.2170
```

The card's numbers are the raw join. **The model never sees the raw join.** Dedupe removes 7,050 of 13,587 rows but only 4 of the 940 unfilled legs, so the excluded class is *concentrated* in what survives: **936 of 6,537 emitted rows = 14.31%**, not 6.9%.

### 3.2 The fit file as it was written this morning (artifact level, joined on `paper_trade_id`)

`training_data.csv`, 2026-12-09T05:36Z, 6,534 rows · 5,209 NULL + **935 unfilled** + 390 filled.

| | ALL rows (today) | POSITIONS only (proposed) | UNFILLED only (excluded) |
|---|---|---|---|
| rows | 6,534 | 5,599 | 935 |
| `y_net_entry = 1` | 3,212 (49.2%) | 3,070 (54.8%) | **142 (15.2%)** |
| Σ `pnl_net_entry` | +$5,179.28 | +$3,372.41 | **+$1,806.87 (34.9% of the file)** |
| mean `pnl_net_entry` / leg | $0.793 | $0.602 | **$1.932 — the file's best cohort** |
| Σ `pnl_gross` | +$7,084.50 | +$4,815.00 | +$2,269.50 |
| Σ `size_usd` | $78,404 | $64,027 | **$14,378 (18.3% of the file's stake)** |
| mean / median `entry_price` | 0.539 / 0.521 | 0.564 / 0.545 | **0.392 / 0.350** |
| `y_outcome` base (didOutcomeWin arm) | 51.9% (n=5,018) | 53.7% (n=4,223) | 42.4% (n=795) |
| price-only AUC, `y_outcome` | 0.7548 | 0.7481 | **0.7658** |

Three things fall out of that table:

* **The never-filled class is not a random tail — it is the most attractive cohort in the file.** 15.2% of its legs "win", but the mean is **+$1.93/leg**, a third of all net-entry PnL in the corpus, on 18% of the stake, and it lives in the cheap bands (median entry 0.350; 213 of the 936 emitted unfilled rows sit under 0.20). A fit handed this file is being taught that cheap longshots pay — which is precisely the band the market-only arm measured at **−50.64%**.
* **375 of the 936 carry non-zero PnL** (sum +$2,269.50; 142 of them "wins"); the other 561 book exactly $0. So the class is a mix of the *late-stamped* residue and clean zero rows — either way `fillStatus='unfilled'` is the resolver's verdict, and the law says exclude, never zero.
* **Every one of the 935 is `BANKROLL_200`.** STANDARD carries no fill verdict at all (3,841 rows NULL, by defect of coverage, not by cleanliness) — so this filter changes the C-200 **slice only**, and C-200 is 100% of the era that matters next.

### 3.3 Where they sit — the whole class is inside one era

| band | era | positions | unfilled | unfilled share |
|---|---|---|---|---|
| `<0.20` | exposure-v58plus | 166 | 212 | **56.1%** |
| 0.20–0.40 | exposure-v58plus | 303 | 346 | **53.3%** |
| 0.40–0.60 | exposure-v58plus | 232 | 118 | 33.7% |
| 0.60–0.80 | exposure-v58plus | 243 | 249 | **50.6%** |
| 0.80–1.00 | exposure-v58plus | 35 | 10 | 22.2% |
| *all bands* | pre-kelly-v1-48 / kelly-v49-57 | 3,776 / 844 | **0** / **0** | 0.0% |

`exposure-v58plus` is **1,914 rows of which 935 (48.9%) are legs that were never bought**. That single fact is what makes this a measurement change rather than a tidy-up: every era-stratified read in this repo — the ML-1 gate's `--split era` arm, the "price's ranking power fell 0.7592 → 0.6704" regime story, `ml1-bar-restatement.ts`'s per-era columns — is computed on a population whose newest era is half fiction.

### 3.4 Label disagreement (the measurement-target rule)

The two label arms in the export disagree on **574 of 5,018 determinable rows (11.4%)** today, **359 of 4,223 (8.5%)** after the filter. Removing the class reduces label disagreement by a quarter — a second, independent sign that the rows are mislabelled rather than merely unwanted.

Note the honest complication, because it bounds the claim: **the outcome label of a never-filled leg is not fabricated** — its `y_outcome` AUC is 0.7658, *better* than the positions' 0.7481. What is fabricated is (a) the **PnL** label and (b) the assertion that the leg was carried. So the correct statement is "these rows are invalid for a `pnl_*` fit and invalid for a book population", **not** "these rows teach nothing about outcomes" — see §8.

---

## 4. The dry run — the ML-1 harness on both populations

`scripts/ml1-fit-candidate.ts --split both` (2000 iters, seed 20261011, market-clustered), run from a scratch CWD against a **copy** of `training_data.csv` (control) and a copy with the 935 never-filled rows removed (positions). Both directories also carry a copy of the frozen `data/decision-dataset.csv`, so the bar-population block is identical in both and doubles as the control.

The control reproduces the committed artifact digit for digit (price 0.7248 / 0.2137, train 2,300 / test 3,738, base 0.4074), so the diff below is the filter's effect and nothing else.

### 4.1 Frozen time-ordered holdout (the published read)

| | today (all rows) | after (positions only) | Δ |
|---|---|---|---|
| train / test n | 2,300 / 3,738 | 2,300 / 2,803 | test −935 |
| test base rate | 40.74% | **49.27%** | **+8.5 pp** |
| markets in test | 2,939 | 2,161 | −778 |
| **price-only AUC / Brier** | **0.7248 / 0.2137** | **0.7283 / 0.2126** | **+0.0035 / −0.0011** |
| price AUC, `exposure-v58plus` | 0.6903 (n=1,914) | **0.7384 (n=979)** | **+0.048** |
| price AUC, `pre-kelly-v1-48` | 0.7410 (n=980) | 0.7410 (n=980) | 0 |
| price AUC, forward-era pooled | 0.6934 (n=2,758) | 0.7109 (n=1,823) | +0.0175 |
| C1 price+stored ΔAUC vs price | −0.0119 CI[−0.0166,−0.0073] | −0.0030 CI[−0.0083,+0.0021] | **significance lost** |
| C3 combined ΔAUC | −0.0138 CI[−0.0218,−0.0062] | −0.0133 CI[−0.0228,−0.0037] | unchanged |

### 4.2 Era-stratified holdout (`exposure-v58plus` held out) — where the contamination lives

| | today (all rows) | after (positions only) | Δ |
|---|---|---|---|
| test n | 1,914 | **979** | −935 (−48.9%) |
| test base rate | 29.73% | **43.62%** | **+13.9 pp** |
| **price-only AUC / Brier** | **0.6903 / 0.2103** | **0.7384 / 0.2036** | **+0.0481 / −0.0067** |
| C0 calibration slope | 0.734 | **1.010** | price becomes better calibrated |
| C1 price+stored ΔAUC | −0.0088 CI[−0.0140,−0.0037] | −0.0020 CI[−0.0091,+0.0047] | **significantly worse → indistinguishable** |
| C2 price+exec ΔAUC | **+0.0022 CI[−0.00003,+0.0044]** ← only `clearsAucBar=true` anywhere | −0.0015 CI[−0.0047,+0.0015] | **the only bar-clearing read disappears** |
| C3 combined ΔAUC | −0.0173 CI[−0.0248,−0.0102] | −0.0075 CI[−0.0164,+0.0018] | significance lost |

### 4.3 Pooled file-level arms (the card's stated test)

| | today | after | Δ | market-clustered 95% CI on Δ |
|---|---|---|---|---|
| `y_net_entry` base rate | 49.16% | 54.83% | **−5.67 pp** | — (bootstrap on the delta: [−6.1, −5.2] pp) |
| price-only AUC | 0.7426 | 0.7390 | **+0.0036** | **[−0.0026, +0.0089] — straddles zero** |
| price-only Brier | 0.2083 | 0.2068 | −0.0015 | — |

**The card's pre-registered tolerance is met on the pooled file (+0.0036 ≤ 0.005) and blown on the era holdout (+0.048).** Both are true; they measure different populations.

---

## 5. Why this is not cosmetic

1. **The regime-decay story is largely a fill artifact.** Price's ranking power on the newest era reads 0.6903 while the newest era is 49% never-filled legs; cleaned, it reads **0.7384 against 0.7410** for the pre-kelly era — the decay *disappears*. Everything downstream of "the model is short of information because price's power collapsed" (including the case for buying external feeds) rests on the contaminated number.
2. **The ML-1 era arm's candidate verdicts change shape.** C1/C3 go from "significantly worse than price" to "not distinguishable from price", and C2's single bar-clearing point estimate (+0.0022) becomes **−0.0015**. Nothing becomes promotable either way — the time block clears the AUC bar on **0 of 4** candidates in both populations, and the era block clears it on **1 of 4 today** (C2, and only on the point test: its own CI `[−0.00003, +0.0044]` does not exclude zero) **and 0 of 4 after** — so the gate's bottom line is stable. But "nothing promotes, and here is why" currently quotes evidence built half from legs we never bought.
3. **A fit trainable on this file learns the cheap-longshot illusion.** The excluded class is +$1.93/leg, 34.9% of the file's net-entry PnL, concentrated under 0.40 — the band the market-only arm priced at **−50.64%**. Leaving it in makes any candidate's apparent edge partly a rerun of a measured false positive.

**Honest counter-reading** (the thing that keeps this from being urgent for the *ranking* claim): on the pooled file price's own AUC moves inside noise, so a model fitted on the contaminated file is not demonstrably mis-ranked — the defect is in the **labelling** and in **which population the numbers are stated on**, not (measurably) in the ranking power. That is why this is a Lane A proposal and not a Lane B repair: it changes the population a published gate number is computed on.

---

## 6. The change

### 6.1 `scripts/export-training-data.ts` (live, nightly)

1. Add `pt.fillStatus` to the SELECT (L234–256).
2. After `dedupeFirstPerPosition` (L259–267) map `fillStatus` onto each row, then partition:

```ts
const keptRows = rows.filter((r) => (r.raw.fillStatus ?? null) !== "unfilled");
const excluded = rows.filter((r) => (r.raw.fillStatus ?? null) === "unfilled");
```

3. Print the law's basis line before the export report, and reconcile or fail:

```
  fill-aware population: booked 6534 positions-candidates -> 5599 kept + 935 excluded fillStatus='unfilled'
    carrying +$1806.87 of pnl_net_entry (34.9%) and 142 y_net_entry=1; fillStatus NULL is KEPT (unadjudicated is not unfilled)
```

4. Iterate `keptRows` where it iterates `rows` (L275) and add to the manifest-shaped report: `excluded_unfilled`, `excluded_pnl_net_entry`.

### 6.2 `scripts/build-decision-dataset.py` (frozen artifact, guard)

1. Add `pt.fillStatus` to the SELECT (L82–89).
2. Filter **after** `load_rows`' dedupe block (L99–109), not in the SQL — see §6.3.
3. Route the basis line and the reconciliation through `scripts/lib/population.py` (`basis_line`, `reconcile`) — the same law, one place — and add `excluded_unfilled` / `excluded_pnl` to the manifest (L243–266).

### 6.3 Filter AFTER the dedupe, never in the WHERE

Measured: **2 of the 936 keys** whose first leg is unfilled have a **later duplicate leg that filled**. A WHERE-level filter promotes those two rows (5,603 emitted instead of 5,601, +$13.29 of PnL) and silently swaps which leg represents the position — the exact defect measured on the already-decided exclusion (`drafts/ml-training-exclude-already-decided-20261116.md`, 119 of 239 keys). Post-dedupe keeps the artifact's first-leg convention, which is what the two exporters' digit-for-digit reconciliation is built on. Post-dedupe is the recommendation at essentially zero cost (2 rows).

### 6.4 Do NOT route the exporters through `scoredRows()` / `isUnfilledLeg()`

`src/lib/paper.ts` L64: `isUnfilledLeg()` returns `fillAwareBookingEnabled() && fillStatus === "unfilled"`, and `fillAwareBookingEnabled()` reads `FILL_AWARE_BOOKING` (default on, env opt-out). Reusing it would make the **fit population** depend on a booking opt-out: `FILL_AWARE_BOOKING=0` in any shell that runs `ml-daily.sh` would silently re-contaminate the export. The exporters are measurement instruments, not booking paths — they get an unconditional predicate (`fillStatus === 'unfilled'`), stated as such in the comment.

### 6.5 No column added

Nothing reads `fill_status` out of the CSVs, and adding a column to a tracked artifact touches the export tests and every positional parser for no measurement gain. The exclusion is made auditable by the **printed basis line + manifest fields**, which is what the law asks for.

---

## 7. What the operator will see move

**The nightly chain (`copybot-ml-daily-chain`, 05:35) — its own report lines:**

| line | today | after |
|---|---|---|
| `export rows` (ledger `export_rows`) | 6,534 | **5,599 (−14.3%)** |
| `Exported N rows (raw 13,587, dropped 7,053 duplicate-accumulation rows)` | 6,534 / 7,053 | 5,599 / **7,988** |
| `target distribution: y_net_entry=1 … (49.2%) \| mean $0.793` | 49.2% / $0.793 | **54.8% / $0.602** |
| `sums: pnl_gross $7,084.50 \| net_entry $5,179.28 \| net_full $4,894.85` | — | **$4,815.00 / $3,372.41 / $3,158.06** |
| `label arms: … determinable on 76.8%, disagree on 11.4%` | 76.8% / 11.4% | **75.4% / 8.5%** |
| `exposure-v58plus: n=1914 29.7% $1.345` | | **n=979 43.6% $0.785** |
| `pre-kelly-v1-48` / `kelly-window` era lines | 3,776/59.6%, 844/46.3% | **unchanged** |
| gate/fit JSON headline (price-only) | 0.7248 / 0.2137 | **0.7283 / 0.2126** |

The 14.3% step in `export_rows` is a **basis change, not a pipeline break** — it is the one line most likely to be misread on the day it lands, so it should be read against this document.

**Unchanged, and must stay unchanged:**

* `data/decision-dataset.csv` — 3,516 rows, all NULL, and its manifest reconcile digit for digit.
* The export's frozen-baseline reconciliation: today it reads **rows OK (3,516 vs 3,516), 3 money checks DRIFTED** (gross $1,067.89 → $1,078.03, net_entry $297.60 → $308.87, net_full $168.56 → $180.25 — the 2026-11-11 ledger price-side repair, already known). **0 of the 936 excluded rows lie inside that frozen window**, so the drift is byte-identical after the change. Verified by recomputation, not assumed.
* `PRICE_EDGE_SPEC_V1` (fitted 2026-09-13 on the frozen artifact; **shadow-only, wired into no live path**) — no refit proposed.

---

## 8. Deliberately not included

* **Regenerating `data/decision-dataset.csv`** (FLAG 2). It would move the bar population from 3,516 frozen pre-kelly rows to today's 6,537, rewrite the manifest `generated_at` (making the sibling exporter's reconciliation a check that cannot fail), and invalidate the 0.7285/0.2115 reference constants. That is a separate Lane A decision with its own before/after; bolting it on here would smuggle a gate change into a bug fix.
* **Any rule, sizing, fee, threshold or gate change.** None.
* **Refitting `fit-price-edge.py` / `PRICE_EDGE_SPEC_V1`.** Its input (the frozen artifact) is unchanged.
* **Keeping the excluded rows in a second artifact.** They are legitimate *outcome* observations (their `y_outcome` AUC is 0.7658, better than the positions' 0.7481) and they are the fill-probability evidence. If the ML lane ever wants an outcome-prediction population rather than a PnL population, those rows are usable **as candidates with a measured fill probability** — but they are not usable in a `pnl_net_entry` fit and not usable as "the book". Named here so nobody "recovers" them by accident.
* **The harness flag/label mismatch found on the way**: `C2_fit_price_exec` reports `clearsAucBar=true` while its own CI `[−0.00003, +0.0044]` does not exclude zero — the printed bar says "CI on dAUC excluding 0". Point-test vs CI-test disagree. Separate, small, and it will need its own look; flagging it, not fixing it here.

---

## 9. Refutation

The change is refuted if any of these hold:

1. **The class is a random sample.** Then excluding it would leave base rate and AUC unchanged. Measured: base rate −5.67 pp with a cluster-bootstrap CI that excludes zero, and the class's own AUC 0.6088 vs the file's 0.7426 — not random. (The *AUC delta* on the pooled file, however, is inside noise: [−0.0026, +0.0089]. If you require the pooled AUC to move outside noise before acting, **this proposal fails its own bar** and the correct action is to do nothing.)
2. **The fill verdicts are wrong.** The whole case is the resolver's verdict. Falsifier: adjudicate a random sample of the 935 against the tape and find the maker level **was** traded. Then these are positions and the change must not land.
3. **The era arm's +0.048 is a composition artefact that misleads more than it informs.** Removing 48.9% of the newest era's rows halves the holdout (1,914 → 979) and changes what the era means. If the operator's view is that the era holdout must stay comparable across changes, then the change should be paired with a stated re-baseline of that arm rather than landing silently.

---

## 10. Rollback and verification

**Rollback:** revert the commit. Both exporters regenerate their artifacts deterministically from `prisma/dev.db`; `training_data.csv` returns on the next 05:35 chain run. Nothing in the DB, no RuleSet, no schema.

**Verification after apply (all cheap):**

1. Assert **0 rows** in `training_data.csv` whose `paper_trade_id` (column 3) has `fillStatus='unfilled'` — a 6.5k-row join. This is the assertion; the row count is not.
2. Re-run `npx tsx scripts/ml1-fit-candidate.ts --split both`: price-only must read **0.7283 / 0.2126** on the time split and **0.7384 / 0.2036** on the era split; if it reads anything else the file the harness read is not the file the exporter wrote.
3. The export's reconciliation must still report **rows OK, 3 money checks DRIFTED** — if it reports 4, an unfilled row leaked into the frozen window and the post-dedupe placement is wrong.
4. `data/ml-ledger.jsonl`: `export_rows` steps from ~6,534 to ~5,599 once, then grows again.
5. `npx tsc --noEmit` and `npx vitest run` (tests reference labels and fixtures, not row counts — checked).

---

## 11. Decisions

Reproduce the numbers with the three read-only scripts attached to this task (`fill_census.py`, `artifact_census.py`, `dedupe_order.py`, `frozen_recon.py`, `raw_arms.py`) — none writes to the repo or the DB. Say a letter and I'll execute that branch under the same approval:

- **FLAG 1 — SCOPE.** **(A) Filter both exporters in one commit** *(recommended: the Python side costs nothing today and is the guard that stops 936 rows entering on the next regeneration)* / (B) filter `export-training-data.ts` only.
- **FLAG 2 — THE FROZEN ARTIFACT.** **(A) Filter the script, do not regenerate** *(recommended: keeps the bar population and the reconciliation baseline intact)* / (B) filter **and** regenerate `data/decision-dataset.csv`, accepting the bar re-baseline (this would need the snapshot-and-repoint work in §8 and is genuinely a second card).
- **FLAG 3 — PREDICATE.** **(A) Unconditional `fillStatus !== 'unfilled'` in the exporters** *(recommended: the fit population must not depend on `FILL_AWARE_BOOKING`)* / (B) route through `scoredRows()` for one-law consistency.
- **FLAG 4 — AUDITABILITY.** **(A) Print the basis line + manifest fields** *(recommended)* / (B) also emit a `fill_status` column in both CSVs.

**Override any of these and the numbers above still hold** — they are properties of the population, not of the branch chosen.
