# Asset audit — `silviuburz/polymarket-copy-trading-audit` (2026-12-14)

**Verdict: ⚪ WATCH — an external frozen benchmark for entry-price realism; take no code and no dependency.**

Finance Research Letters replication package (Burz, Chiru, Rebedea). On a frozen 1,470-trade
copy-trading panel, the apparent profit of "copy the public leaderboard" evaluations is an
entry-price artifact: the archived-price rule (mid + $0.01) gives **+20.53%**, the leader-price
floor `max(mid + $0.01, leader_price)` gives **−0.58%**, while the leader's own return on the same
trades is **+6.89%**. **92.4%** of the archived mids sit below the leader's fill price. That is the
same question our `profit-fill-never-reachable` and `standard-book-at-ask` cards already measure on
our own book; this is an independent, frozen benchmark for it, not a component to adopt.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polymarket-copy-trading-audit-20261214

---

## What it is

Repository for the FRL article *Realistic Entry Prices Turn Apparent Polymarket Copy-Trading Profits
into Losses*. It ships the code, the reference outputs behind every table/figure (`RESULTS_INDEX.md`
maps each number to a file and field), two ~1.04 GB frozen data archives attached to GitHub releases,
and an offline runner (`reproduce_all.py`) that checks every input against a SHA-256 manifest,
re-runs the analysis, and stops at the first value that differs from the stored reference output.

Study design (from `DATA_DICTIONARY.md` / `contract.json`, read-only): top-10 daily leaderboard
wallets selected on a 90-day lookback with ≥10 resolved positions; a 3,600 s target copy delay,
$100 stake, $0.01 additive premium; prospective Days 1–60 window; 1,470 accepted copied trades.
Part 1 is the core backtest + 1,030-case sensitivity grid. Part 2 rebuilds the order book at the
price-observation time from archived order-book rows, dates the UMA oracle proposal, checks the
midpoint-vs-midrange definition, and compares Data API v1 vs v2.

## Anatomy that drove the verdict

| Fact | Value |
|---|---|
| Licence | **MIT** code (`LICENSE-code`, ordinary text, no carve-outs) + **CC BY 4.0** derived data/docs (`LICENSE-data`, third-party source records keep source terms) |
| Stars / forks / issues | ★0 · 0 · 0 |
| Activity | created 2026-11-30, pushed 2026-12-14, **2 commits** (2026-12-06 release, 2026-12-14 landing page/citation) — a one-shot release package, not active development |
| Size | 305 files: `.py` 1,992 KB / 155 files, `.json` 30.4 MB / 99, `.jsonl` 2.0 MB / 2, `.gz` 4.2 MB / 9, `.png` 2.0 MB / 11 |
| Releases | `frl-v1` (2026-11-30) asset `polymarket-copy-trading-data.zip` **1,039,964,039 B**, 11 downloads; `frl-r1` (2026-12-04) asset `polymarket-copy-trading-r1-data.zip` **1,037,561,640 B**, 6 downloads; SHA-256 of both published in README |
| Tests / CI | **63 `test_*.py` files** (clients, collectors, Part 2 studies); **no CI test workflow** — the only GitHub Actions workflow is `pages-build-deployment` |
| Manifests / lock | `requirements.txt` + `requirements-lock.txt`; archive `input_manifest.json` with per-file SHA-256, size, role |
| Keys / telemetry | none required, none described; offline reproduction needs no API key |
| Clean-room record | `docs/research/paper_copy_trading/release/REPRODUCTION_STATUS.json` reports `"complete_reproduction": true` (2026-12-06, 3.12.3, numpy/scipy/ijson), 128 accounting + 520 primary numeric reference checks; scope is explicitly "offline numerical reanalysis of declared frozen normalized inputs", not API recapture |

## Verified machinery (read from source / reference outputs — not executed)

Cron mode forbids cloning or executing candidate code, so nothing below was run. Everything is
read from the repository's source and its stored reference JSON; the clean-room record above is the
donor's own report, not a run I verified.

**The floor rule is exactly what the README says, in source.** `analysis/studies/d1_rebuild/frl_r1_book_check.py`
L155–156: `stub = follow["mid"] + PREMIUM` and `floor = max(stub, follow["leader_price"])`, with
`PREMIUM = 0.01`, `STAKE = 100.0`. The reference output
`analysis/metrics_v2/leader_price_floor_primary_20261119.json`, `arms.prospective_days_1_60`:

| Rule / arm | n | Mean return | 95% CI |
|---|---:|---:|---|
| Archived-price (`mid + $0.01`) | 1,470 | **+20.53%** | [10.55%, 30.50%] |
| Leader-price floor `max(mid+0.01, leader_price)` | 1,470 | **−0.58%** | [−2.68%, +1.52%] |
| Leader's own return, same events | 1,470 | **+6.89%** | — |
| Floor, equal-leader weighting | 15 leaders | +3.53% | — |

Supporting reference numbers: `frl_r1_ledger_numbers.json` — n=1,470; **92.38%** of mids below the
leader's price, **86.39%** below even after the +$0.01 premium; median leader-buy → price-time
elapsed **84.5 min** (p25 70.7, p75 100.9); median target-entry → price-time 24.5 min.
`frl_r1_v1_v2_rerun.json` — re-selecting leaders on the v2 Data API gives n=1,410, archived +21.27%,
floor **−0.68%** (CI [−2.95%, +1.60%]), daily top-10 Jaccard 0.815. `frl_r1_midrange_summary.json`
— the Brier-midrange ranking arm: n=1,637, archived −1.35%, floor **−2.33%**.

**Part 2 order-book checks have real completeness/freshness gates in source**
(`frl_r1_book_check.py` L40, L105–168). Rules `R1=(later price_change updates applied, max snapshot
age 1800 s)`, `R2=(no updates, 60 s)`, `R3=(no updates, 300 s)`, `R4=(updates, 300 s)`; a $100 buy
must be fully filled from the ask side or the trade is `thin`; statuses are ordered
`missing_hour → not_captured → identity_conflict → stale → empty_ask_side → thin → usable`.
Reference summary, rule `R1@t_p` (all 1,470): **usable 132** (9.0%), stale 603, empty ask side 354,
not captured 368, thin 13. On the 132 usable books: archived-price +7.09%, floor **−6.62%**
(full-book return −7.18%). The README states plainly that these price-rule comparisons "do not
test executable quotes" — the 132 row is the only executable-quote slice, and its CI is wide.

**Reproduction shape.** `reproduce_all.py --quick` (~2 min, no data download) installs pinned
packages, runs unit tests, checks Part 2 index numbers against stored outputs, and recomputes the
Part 1 headline returns from stored ledgers. Full run: ~1.5 h, ~2 GB download, ≥20 GiB free disk,
checks archive SHA-256 and every per-file manifest hash, then re-runs both parts and compares
outputs (integers exact, floats within 1e-8 / 1e-6).

## Fit table against our stack

| Component | Fit | Roadmap card it maps to |
|---|---|---|
| Leader-price floor rule `max(mid + $0.01, leader_price)` | ⚪ **concept only** — a benchmark definition for our entry-price realism read; Python sim on their frozen panel, no live-lane interface | `profit-fill-never-reachable` (Scheduled, Lane A awaiting approval), `standard-book-at-ask` (Backlog, Lane A awaiting approval) |
| Order-book rebuild + staleness / $100-depth gates (`frl_r1_book_check.py`) | ⚪ **concept only** — the gate list is a useful checklist for any future book replay, but our instruments read our own snapshots + venue tape (`scripts/profit-fill-tape.py`, `standard-fill-stamp-merge.py`), not PMXT hour archives | `profit-fill-never-reachable`; no card asks for a PMXT archive reader |
| Frozen data archives (2 × ~1.04 GB; 67 files + 3,833 files) | ❌ **not adoptable** — study-era calibration substrate for their May–Aug 2026 window; raw Part 2 collections (PMXT hours, Data API wallet files, snapshots) are not redistributed | none |
| API clients (`analysis/clients/`: data_api, data_api_v2, gamma, price_history_v2, polygon_resolution) | ❌ **not needed** — our TS pipeline / Rust sidecar own these; Data API v1 closed in Nov 2026 per their own note | none |
| Test suite / reproduction harness | ❌ **no live fit** — a verification asset for their paper, not a library | none |

## Integration proposal

**None.** Take no code, add no dependency, spend no engineering time. The finding is a reference
number to cite beside our own entry-price cards, not a change to the book. If someone ever wants
the benchmark re-computed, the honest cost is ~1.5 h CPU + ~2 GB download + 20 GiB free disk in an
isolated venv on a spare machine (never on the live host), and no output from it would touch the
lane. Nothing in the queue is blocked on this repo.

## NOT-portable list

- The simulation harness, archive readers, and API clients: written against frozen 2026 study
  inputs and a public-leaderboard top-10 cohort; our lane is a maker-copy book on tracked wallets
  with its own schema.
- The two data archives: study-window only; third-party records keep source terms; ~2 GB for a
  question our own book already measures on live cohorts.
- Any claim that its magnitudes transfer: their 3,600 s delayed taker with $100 clips and 1 h
  detection cadence is not our execution model (Rust sidecar maker fill at intent −$0.02 for
  C-200; a separate STANDARD path). The **direction** (fill-at-archived-mid overstates copy
  profit) is what corroborates our cards; the **size** is theirs.

## Honest caveats

- **I did not run their suite or the reproduction.** Cron mode forbids cloning/installing/executing
  candidate code, so the 63 test files and the `complete_reproduction: true` record are the donor's
  reported state, not my execution. Grade any adoption decision on that basis.
- **No test CI.** The only Actions workflow is GitHub Pages; there is no CI run proving the test
  suite is green on current HEAD. This is a research replication package, not a maintained library.
- **Activity is a two-commit release dump** (2026-12-06 release, 2026-12-14 pages commit), ★0,
  created 2026-11-30. Release assets have 11 and 6 downloads — no independent replication is
  evidenced yet.
- **Scope limits stated by the repo itself:** offline reanalysis of frozen normalized inputs; not
  API recapture or independent validation of normalization; the price-rule comparison is not an
  executable-quote test; Part 2's usable order-book subset is only 132/1,470 with wide intervals;
  the order-book rows were extracted by market, so a token appearing under another market cannot
  be seen (identity_conflict/not_captured statuses).
- **Licence split matters:** MIT covers the code; the derived datasets/docs are CC BY 4.0 and
  third-party source records keep their source terms. Attribution is required; nothing here is a
  licence risk for reading or citing, and nothing is being copied.
- **Recommended next step:** keep as a cited reference under `profit-fill-never-reachable`. No ask
  raised; no approval needed from this audit.

---

Registry/card block applied to `data/roadmap.json` → `profit-fill-never-reachable` (see that
card's `note`):

```
AUDIT INPUT (2026-12-14, watch; drafts/asset-audit-polymarket-copy-trading-audit-20261214.md):
external FRL replication benchmark (MIT code / CC-BY-4.0 derived data; two ~1.04 GB frozen
archives with SHA-256 manifests; 63 test files; reported clean-room reproduction complete; no test
CI; 2 commits) measures the same entry-price question on 1,470 copied trades Days 1-60:
archived-price rule mid+$0.01 = +20.53% (CI 10.6..30.5), leader-price floor
max(mid+$0.01, leader_price) = -0.58% (CI -2.7..+1.5), leader's own return same events +6.89%;
92.4% of mids sit below the leader's fill price. Order-book rebuild at price time (snapshot-age
and $100 ask-depth gates) is usable on only 132/1,470 (603 stale, 354 empty ask side, 368 not
captured): archived +7.09% vs floor -6.62%. Nothing adopted: no live component; our book already
measures booked-vs-intent-vs-ask on our own cohorts. Reference only for this card's realism
wording; no ask raised.
```
