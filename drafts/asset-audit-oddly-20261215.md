# Asset audit — `skraptt/oddly` (2026-12-15)

**Verdict: ⚪ WATCH — take the method and the null, take no code.** MIT, substantive (299 KB Python,
17 test files, CI green), and unusually honest: its own stratified backtest says the signals it ships
are **not** a measured edge. Three days old, 0★, no live mode. Its value to us is a third-party null
that corroborates our closed wallet-selection decision and the caveats any Phase D insider gate must
inherit.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-oddly-20261215

---

## What it is

An explainable, rule-based anomaly detector for Polymarket trades: four rules (1 fresh wallet in a
single market, 2 pre-resolution concentration, 3 improbable accuracy, 4 coordinated wallets), a keyword
"market outcome-risk" multiplier, a stratified backtest over a 33,976-market frame, and a read-only
FastAPI/HTMX dashboard. Python 3.12 / uv / DuckDB / pydantic / httpx. No API keys (public Polymarket
Gamma + Data API; historical fills from a public CC-BY-4.0 HF dataset). No live mode — it is a batch
CLI + dashboard; "a scheduled ingest of new resolutions with a daily review queue" is named as a next
step, not built.

## Anatomy that drove the verdict

| Fact | Value |
|---|---|
| Licence | **MIT** (`LICENSE`, `Copyright (c) 2026 skraptt`; no directory carve-outs) |
| Stars / forks / issues | ★0 · 0 · 0 |
| Activity | created 2026-12-12, **pushed 2026-12-15** (3 days old); v0.1.0 2026-12-13; authored from scratch (not a dump) |
| Size | 88 files; `.py` 299 KB / 54 files; `.md` 49 KB / 8 files; 17 test files |
| Tests / CI | `uv sync --locked` + `uvx ruff check` + `uv run pytest`; latest 3 runs on `main` `completed/success` (2026-12-15) |
| Keys / telemetry | none required; no telemetry markers; wallets stay pseudonymous |

Not executed (cron constraint, and worker rules forbid cloning/running candidate code). Everything
below is read from the GitHub API: source, `config/rules.yaml`, `docs/methodology.md`,
`docs/writeup.md`, and the Actions API. CI state is **reported**, not run by me.

## Verified machinery (read-only)

- **Rule 3's statistical test** — `src/oddly/rules/improbable_accuracy.py::tail_probability` is an
  exact Poisson-binomial tail `P(X >= wins)` by DP (states `0..wins-1` tracked, `>= wins` absorbed into
  one state); the recursion is correct (`done += dist[wins-1]*p`, then descending update). It gates on
  `ingest_coverage` so only wallets with complete history are tested, and states in-repo that the
  p-value is not corrected for the number of wallets tested (each alert reports how many were tested).
- **Rule 2's "deciding time"** — price-implied: start of the final unbroken run where the winning
  outcome trades ≥ 0.90 until resolution (not `resolved_at`, which lags the announcement), plus a
  complete-market gate so the price path isn't partial.
- **Backtest design** — 33,976-market frame (resolved binary, ≥ 20k shares, no sports or auto-series,
  2023-12-15..2026-08-31); seeded 6,000-market draw gave 264 "surprises" (winner still cheap shortly
  before the end); control strata of 300 then 1,500 markets; per-stratum weighted **lift** = wins ÷
  wins implied by entry prices, with 90% bootstrap intervals resampling markets within stratum.
- **Their results (their numbers, not re-run):** all late long-shot buys **lift 1.02** (90% 0.56–1.63);
  last-hour buys **0.27** (0.06–0.59); positions ≥ 10k USDC collapse 11.92 → **0.80** once controls
  grow; entry < 0.05 8.29 → **6.96** (CI 0.83–12.61); wallet won a late long shot elsewhere 1.65 →
  **1.21**; coordinated-wallet groups **lift 1.01**; seven wallets at p ≤ 0.001 on partial data turn
  ordinary on full histories (167–990 positions each, lift 0.66–1.25).
- **Unmeasured inside the repo:** Rule 1 (fresh wallet) and wallet-age features had no wallet
  histories loaded; the market-risk score is a hand-weighted keyword table (Gamma's category empty for
  most markets); shared funding is not checked (`funding_checked: false`).

## Fit table against our stack

| Component | Fit | Card |
|---|---|---|
| Late-long-shot / last-hour / coordination anomaly features | ❌ **not a gate** — their own lift 1.02 / 1.01 is a null, and our wallet-selection decision is closed on four independent nulls; do not re-open as selection features | none (closed); `phase-d-insider-gating` is Backlog |
| Exact Poisson-binomial tail + "complete history or do not test" discipline | ⚪ **concept / math to reimplement** (MIT, ~25 lines) — an upgrade candidate for Phase D's statistical arms; no card asks to change the score now | `phase-d-insider-gating` |
| Market outcome-risk keyword score | ⚪ concept only — uncalibrated hand weights; never enter a composite without shadow-measuring against the price-only baseline | none asks |
| Stratified surprise-vs-control lift + bootstrap design | ⚪ concept — a clean method reference for a Phase D / insider read; our label-integrity conventions already do the population work | `phase-d-insider-gating` |
| Python/DuckDB ingest + dashboard stack | ❌ duplicates our TS/Prisma pipeline and dashboard; no live mode to copy | none |

## Integration proposal

**None now**: no code, no dependency, no card. Verdict WATCH; the audit input is appended to the
existing `phase-d-insider-gating` card note (it stays Backlog — no timing change). Re-review only if
the repo ships a live mode, or a wallet-history-complete backtest shows a lift whose interval excludes
1 — that is the one result that would turn its rules into a candidate gate.

## Risks / caveats

- Three days old, single author, 0★; tests/CI green is **reported** off the Actions API, not run here.
- Doc lag: `pre_resolution.py`'s module docstring still quotes the 300-control lift (1.65) while
  `config/rules.yaml`/methodology use the 1,500-control 1.21 — a stale comment, not a logic difference.
- Multiple testing is uncorrected by design; an alert is "worth a look", not significance.
- No keys or telemetry; the HF backfill is CC-BY-4.0, but no data is taken.
- Do not use this as wallet-selection tuning — it settles against a decision already closed.

---

### Registry block (appended to `data/roadmap.json` card `phase-d-insider-gating`; card is Backlog so no timing change)

`AUDIT INPUT (2026-12-15, watch; drafts/asset-audit-oddly-20261215.md): skraptt/oddly is MIT, substantive (299KB Py, 17 test files, CI green) but 3 days old / 0★ and ships no live mode. Its stratified backtest (264 surprise + 1,500 control markets, weighted lift, bootstrap 90% CI) is a third-party NULL on the trade features an insider gate would use: all late long-shot buys lift 1.02 (0.56-1.63), last-hour buys 0.27 (0.06-0.59), coordinated-wallet groups 1.01, and 7 wallets at p<=0.001 on partial data collapse to lift 0.66-1.25 on full histories (167-990 positions each). No code adopted. Two MIT concepts to reuse behind our own gates: exact Poisson-binomial tail (src/oddly/rules/improbable_accuracy.py::tail_probability) and the complete-history-or-do-not-test coverage gate. Re-review only if a live mode or wallet-history-complete backtest shows a lift CI excluding 1.`
