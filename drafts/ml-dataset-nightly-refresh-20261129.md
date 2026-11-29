# ML labels artifact — 41 days stale, now in the nightly chain

**Verdict: FIXED.** `build-ml-dataset.py` is now step 7 of `scripts/ml-daily.sh`, the labels the
`/ml` band table is derived from are fresh (evidence age **992.4 h → 0.1 h**), the refresh is
**not** cosmetic (candidates 120,888 → 129,884; labelled universe 36,951 → 40,487 markets), and the
66.6 MB/night it would otherwise have added to the 22:30 git backup is off the index.

Card: `ml-dataset-nightly-refresh` (roadmap). Lane B instrument repair, approved via the approvals
inbox on the card's own proposal. Nothing here touches a rule, a size, a gate or a live lane; the
`/ml` page's numbers move only because the labels behind them are current.

---

## 1. What was wrong

`scripts/ml-daily.sh` ran
`backfill-labels → sentiment-features → export-training → ml1-fit → ml1-gate → ml1-bar-restatement
→ market-candidates → dashboard-artifacts`, and reported **OK** every morning.

`build-ml-dataset.py` — the producer of `data/ml/markets.csv` (the `y_yes` label universe) and
`data/ml/decisions.*` (the entry book) — was **not in the chain**. `ml-market-candidates.py:85`
reads `markets.csv` for **both** its labelled universe **and** its labels, so every night the chain
rebuilt the candidate parquet from a 2026-10-19 label file and the `/ml` page priced bands off
41-day-old labels.

The page was already printing the age — `dashboard.json.sources.marketCandidates.evidenceAgeHours
= 992.4` — under a **green** freshness badge, because `ageHours` (0.0) measures the file's mtime and
the rebuild was fresh. The evidence clock was added in 2026-11-12 exactly to stop this, and it worked:
it named the age. Nothing acted on it.

Before, on disk:

| artifact | mtime | bytes |
|---|---|---|
| `markets.csv` | 2026-10-19T03:49Z | 5,655,332 |
| `decisions.csv` | 2026-10-19T03:49Z | 32,894,252 |
| `decisions.parquet` | 2026-10-19T03:49Z | 9,872,015 |
| `market-candidates.parquet` | rebuilt nightly | 9,129,245 |

## 2. The card's own refutation clause, checked first

> REFUTED IF … `market-candidates.parquet` does not actually change when the labels are refreshed
> (in that case the staleness is cosmetic and nothing is owed).

It changes. And the pre-refresh parquet was **byte-identical** to the blob committed on 2026-11-10
(`git hash-object` = `git ls-tree HEAD`), which is the other half of the same finding: the nightly
rebuild had been reproducing the same file for 19 days because the label universe never moved.

## 3. What changed

1. **`scripts/ml-daily.sh`** — two steps inserted before `market-candidates`:
   `build-ml-dataset` (`python3`, stdlib only, 89 s measured) and `ml-prepare`
   (`.venv-ml/bin/python`, 29 s) which turns the refreshed `decisions.csv` into
   `decisions.parquet`. Both land in `data/ml-ledger.jsonl` and in the chain's exit code like every
   other step, so a failure alarms instead of reading OK.
2. **`.gitignore` + untrack** — the four big artifacts are now disk-only, with the rationale and the
   rebuild command written into `.gitignore`. They stay on disk; every consumer opens the path
   (`ml-market-candidates.py:85`, `ml-dashboard-artifacts.py:64/81`, `ml-train.py:64`), nothing reads
   them from git.
3. **Cron prompt repair** — `copybot-ml-daily-chain`'s prompt told the reporter to count
   "the 5 steps" and named five. With ten steps that would have under-reported a failure in any of
   the other five. It now names all ten (`jobs.json` backup:
   `jobs.json.bak-ml-dataset-nightly-refresh-20261129T133441`; only job `bb0bd49c0156` changed).

## 4. The coupling — why the artifacts could not just be committed

A nightly refresh is a **whole-file rewrite**, and each rewrite is a full new blob:

| artifact | MB/night |
|---|---|
| `markets.csv` | 6.7 |
| `decisions.csv` | 38.8 |
| `decisions.parquet` | 11.3 |
| `market-candidates.parquet` | 9.9 (byte-stable only while the labels were frozen) |
| **total** | **66.6** |

Against a **40 MB/day** budget already running at a **59.1 MB/day** median
(`git-backup-data-rotation`, gate c) — committing this would roughly double the churn the rotation
card exists to stop. The untracked set is not captured data: every file is derived read-only from
`prisma/dev.db`, and the DB is not in git either, so a committed copy was never an off-host backup of
it. What stays tracked is the small stuff that **dates** the data — `report.json` (`built_at`, label
mix, coverage), `prep-baseline.json`, `dashboard.json` — plus the frozen study outputs.

**Untracking does not shrink `.git`.** These blobs stay in history; the prevention is forward-looking
and the 7-day median will not show it for 7 nights. It also cannot turn the growth alarm green: the
other alarm arm is the 2048 MiB ceiling, which `.git` already exceeds.

## 5. Results (measured 2026-11-29, this host)

### Dataset

| | before | after | Δ |
|---|---|---|---|
| `report.json` built_at | 2026-10-19T08:49:36Z | 2026-11-29T19:2xZ | +41 d |
| markets | 45,957 | 55,530 | +20.8% |
| decisions (entry book) | 80,209 | 91,302 | +13.8% |
| labelled markets (`y_yes` + `resolved_at`) | 36,951 | 40,487 | +9.6% |
| markets labelled yes / no / abstain | 7,204 / 29,747 / 9,006 | 7,862 / 32,625 / 15,043 | — |
| build runtime | 55.6 s | 88.6 s | +33 s |

### `/ml` band economics (the published numbers that move)

| band | before net | after net | before CI | after CI |
|---|---|---|---|---|
| 0.0-0.2 | −50.65% | −52.78% | [−59.04, −40.53] | [−60.56, −42.86] |
| 0.2-0.4 | −13.95% | −14.43% | [−17.80, −10.32] | [−17.93, −10.82] |
| 0.4-0.6 | −4.79% | −4.82% | [−5.13, −4.44] | [−5.16, −4.49] |
| 0.6-0.8 | −1.52% | −1.51% | [−3.07, +0.07] | [−3.06, +0.06] |
| 0.8-1.0 | +0.77% | +0.91% | [+0.49, +1.05] | [+0.66, +1.20] |

Near-certainty sub-bands: 0.90-0.95 **+1.28% → +1.86%** [1.26, 2.48] (still clears zero);
0.95-1.00 **+0.62% → +0.64%** [0.41, 0.99] (still clears zero); 0.80-0.85 and 0.85-0.90 still span
zero. Candidates 120,888 → **129,884** (gated 99,565 → **106,558**).
**No band changes sign and no CI changes its zero-crossing verdict** — the page's CLOSED verdict and
its `contrast` / `veto` / `walletArm` blocks are unaffected (those read the frozen
`predictions_test.parquet`, which is a *study* output, deliberately not in the daily chain).

### Price-only comparator (`prep-baseline.json`, re-derived on the refreshed entries)

| label | before AUC | after AUC | before Brier | after Brier | test n |
|---|---|---|---|---|---|
| `y_side_win` | 0.8771 [0.8713, 0.8829] | 0.8722 [0.8668, 0.8775] | 0.1142 | 0.1155 | 46,195 → 50,401 |
| `y_yes` | 0.9464 [0.9431, 0.9501] | 0.9513 [0.9478, 0.9541] | 0.0666 | 0.0638 | 46,195 → 50,401 |

This is the entry-book comparator on its own population, **not** the ML-1 gate bar (0.729/0.212 on
`decision-dataset.csv`) — do not read one as the other.

## 6. Verification

- `bash -n scripts/ml-daily.sh` clean; step order printed from the file:
  backfill-labels … ml1-bar-restatement → **build-ml-dataset → ml-prepare** → market-candidates →
  dashboard-artifacts.
- Each new command hand-run from the repo root in the chain's own interpreter (88.6 s / 28.7 s, both
  rc=0) before wiring.
- Whole chain hand-run after wiring (see §7) — the ledger row carries `steps_failed` for all ten.
- `git ls-files data/ml` no longer lists the four artifacts; `git check-ignore -v` resolves all four
  to the new `.gitignore` lines; the files are still on disk at their fresh sizes.
- Served page: `/ml` reads `dashboard.json` at request time and now shows
  `evidenceAgeHours ≈ 0.1` (was 992.4).

## 7. Chain run after wiring

`./scripts/ml-daily.sh` hand-run to completion at 19:34Z on the wired script — **exit 0, ten of ten
steps OK**, ledger row `{"at": "2026-11-29T19:34:15Z", "steps_failed": 0, ...}`:

```
  backfill-labels    OK (1s)      ml1-bar-restatement OK (0s)
  sentiment-features OK (1s)      build-ml-dataset    OK (78s)
  export-training    OK (2s)      ml-prepare          OK (29s)
  ml1-fit            OK (308s)    market-candidates   OK (828s)
  ml1-gate           OK (36s)     dashboard-artifacts OK (13s)
  export rows 6258 (terminal_at 100%)   sentiment features 205 rows (3.3%)
```

The re-run reproduces §5 from scratch: 129,888 candidates / 106,562 gated (+4 rows on the manual
build — one more market resolved in the meantime), same band numbers to 2 dp, `evidenceAgeHours 0.3`.

**Runtime went from ~350 s to ~1,010 s**, almost all of it `market-candidates` (828 s here vs 246 s
on the manual run 25 min earlier — the same query over the same 15.9 M-row snapshot table, so that
spread is page-cache/IO order, not the new steps). The two new steps are 107 s combined. A daily
05:35 job has the room; it is recorded here so a future slow-night read is not mistaken for a hang.

Served page: `curl :3013/ml` now renders `129,888` — the page is `force-dynamic` and reads
`dashboard.json` per request, so no rebuild was needed.

## 8. Flags (overridable)

- **FLAG 1 — untracked instead of committing.** The four artifacts are disk-only (`git revert` of the
  wiring commit restores them tracked at their 2026-10-19 content). Reverses 66.6 MB/night of new
  blobs. If you would rather keep an off-host copy of the label file, say so and I will commit
  `markets.csv` alone (6.7 MB/night, still over budget) or a weekly gzip snapshot.
- **FLAG 2 — `ml-prepare` added (29 s/night).** Without it `decisions.csv` and `decisions.parquet`
  would be 41 days apart — the parquet is what `ml-train.py` / `ml-ev.py` / `ml-online.py` read.
  Drop the step to skip it; both encodings then stay at their old dates.
- **FLAG 3 — cron prompt now names ten steps** (backup kept). Revert by restoring the `.bak`.
- **Not changed on purpose:** `predictions_test*.parquet` / `train-report*.json` / `model-market.pkl`
  are frozen study outputs of the wallet-conditioned model, which `ml-train.py` owns and the daily
  chain does not re-fit. Their 2026-10-19 age is provenance, not staleness.

## 9. Rebuild / reproduce

```bash
cd ~/polymarket-copybot
./scripts/ml-daily.sh                       # the whole chain, now including the two new steps
# or just the labels + their consumers:
python3 scripts/build-ml-dataset.py && .venv-ml/bin/python scripts/ml-prepare.py \
  && .venv-ml/bin/python scripts/ml-market-candidates.py \
  && .venv-ml/bin/python scripts/ml-dashboard-artifacts.py
```

Before/after copies of every artifact from this run are parked in `/tmp/mltask/`
(`markets-before.csv`, `mc-before.parquet`, `dashboard-before.json`, `report-before.json`) — `/tmp`
is pruned, so the durable record is this document plus the commit.
