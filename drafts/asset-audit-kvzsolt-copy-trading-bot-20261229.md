# Asset audit — kvzsolt/Polymarket-Copy-Trading-Bot-Rust-Python — 2026-12-29

**Verdict: DROP as a code donor (nothing to vendor — we already own this lane) but ONE concept is worth an ask:
`fee_evidence_known`, a per-fill boolean that says whether the fee was OBSERVED from the venue or MODELLED, with
unobserved fees reported as NULL rather than a modelled number.** Candidate from `copybot-edge-scan`
2026-12-27T05:07Z (1★, Python+Rust, 9.5 MB). MIT + real `LICENSE`, 798 commits, created 2026-03-29.

## What it is

The largest and most serious donor in this series: **985 Python files, 82 Rust files**, Postgres persistence
(asyncpg + alembic migrations), CCXT 4.5.92 as the Polymarket transport ("CCXT prediction namespace is the only
Polymarket venue transport"), `web3`/`eth-account` for EIP-712 signing, a Rust low-latency engine alongside,
docker-compose, osv-scanner, 444 test files, and a `release_gate/` test tree. Requires `python>=3.13,<3.14`.

- **I could not run its tests here** — no Python 3.13 on this box (only 3.9 and 3.14) and the pin is
  `>=3.13,<3.14`. Reported honestly; the 444 test files and the release-gate tree are the evidence I have.
- IOC screen: **clean (exit 4, LOW only)** — the one credential hit is `verify_package.py:291
  or name.endswith(".env")`, a package gate that *excludes* env files. No harvesting.

**Config surface** (its risk layer, for comparison with our RuleSet): `max_position_pct 0.10`,
`max_position_fraction 0.10`, `max_positions 12`, `stop_loss_threshold 0.15` with a
`stop_loss_grace_period_seconds 180`, `one_entry_per_market` / `global_one_entry_per_market` toggles,
`max_total` / `max_daily` / `max_per_market` exposure buckets, validators that refuse
`max_position_pct > 1` or negative sizes. Discovery schemas carry `roster_score`, `win_rate_15d_range (0.35,
0.75)`, `sizing_multiplier_min 0.75` — a wallet-selection layer of the same shape as our copyScore.

## The keeper: `fee_evidence_known`

A migration (`20260908_07_fill_fee_evidence.sql`) adds `fee_evidence_known boolean NOT NULL` to `fills`, and
**every performance query refuses to blend the two**:

```sql
-- leader_performance_repository.py:36
CASE WHEN f.fee_evidence_known THEN f.fee ELSE NULL END AS fee
-- fills_repo.py:71
"CASE WHEN BOOL_AND(fee_evidence_known) IS FALSE THEN NULL ..."
```

So a fill whose fee did not come from the venue contributes **NULL**, not a modelled rate. The default is
`FALSE` (test `test_completion_populated_upgrade.py:85` asserts a legacy fill reads `fee_evidence_known False`)
— i.e. evidence must be earned, the model number is never assumed to be one.

**Why this matters to us.** We stamp a modelled fee on every leg (`C·rate·p·(1−p)`, with `feeSchedule.rate`
captured for ~40 slugs) and the whole residual book is read through it: today's profit-recs says the stamped 5 %
rate matches the venue's own schedule on **76/76 matched legs** — a sample check, not a per-leg provenance bit.
A flag would let every instrument split observed from modelled fees and print the two hurdle rates separately,
instead of one blended number — the same discipline as our `fee-schedule` capture but at the row level.

Raised as **`apr-rec-*` (Lane R, pending)**: add `feeEvidence` (`venue` | `model`) to the fee stamp, then report
the C-200 fee hurdle on each population separately; decision rule = adopt the flag into the printed instruments
if the venue-evidenced subset is ≥ 20 legs and its hurdle differs from the modelled one by > 0.25 pp.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `fee_evidence_known` per-fill provenance bit | `fee.ts` stamp + `data/fee-schedules.jsonl` capture (40 slugs) | ✅ **keeper — one Lane R ask** |
| Postgres + alembic + asyncpg persistence | Prisma/SQLite | ❌ not portable, no need |
| Rust low-latency engine | TypeScript + sidecar | ❌ |
| CCXT "prediction namespace" transport | our direct CLOB/Gamma/Kalshi readers | ❌ (we read the venues first-hand) |
| Risk layer (max_position_pct 0.10, stop-loss 0.15 + 180 s grace, 12 positions, per-market buckets) | RuleSet v83 exposure cap, band map, per-market rails | ❌ coarser than ours; consistent with our shape |
| 444 tests, release gates, structured redacted logs | our vitest suite, gate scripts | ⚪ credit due — the most disciplined donor in this series |
| Wallet discovery (roster_score, win-rate bands) | copyScore + drift gate + swarm detection | ❌ |

## Sources

- Clone `/tmp/audit_20261229/Polymarket-Copy-Trading-Bot-Rust-Python` (798 commits, 1,237 files)
- Read at source: `python/pyproject.toml`, `config/schemas_core.py`, `config/schemas_discovery.py`,
  `config/trader_config.py`, `storage/postgres/{leader_performance_repository,fills_repo,paper_account_repo}.py`,
  `migrations/20260908_07_fill_fee_evidence.sql`
- IOC screen: exit 4 (LOW only) — `scripts/audit-ioc-screen.py`
- Tests: **not run** (requires python 3.13, unavailable here)
