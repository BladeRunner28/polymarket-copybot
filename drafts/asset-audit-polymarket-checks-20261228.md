# Asset audit — millibook/polymarket-checks

**Verdict: WATCH — MIT, real stdlib-only code, green CI, but 4 days old; concept/reference only, nothing vendored.**
One keeper: the donor's versioned fee-era ledger plus its measured proof that Gamma rewrites archived-market
`feeSchedule` values. Verified in OUR population today: our `feeBasis='venue'` stamps carry **no trade-time era
dimension**, and gamma's current rate disagrees with our stamp on ~23% of leg-weighted sampled pre-2026-11-20 legs.
Raised as one Lane R read; no rule, size or code changed.

- Repo: https://github.com/millibook/polymarket-checks
- Queue item claimed 2026-12-28 12:20 CST · discovered 2026-12-28 08:36 CST (research-weekly-20261228)
- Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polymarket-checks-20261228
- Read-only: no clone, no install, no execution of candidate code (file contents pulled via `gh api … -H Accept: raw`).

---

## 1. What it is

An **offline diagnostic CLI + Python library** that checks exported Polymarket backtest trade tables for five
classes of backtest bug: historical fee errors, 1-second snapshot look-ahead, settlement-mechanism flips (Chainlink
TWAP), reversed outcome / V2 `positionIds`, and latency-blind fills / reused liquidity (chronological L2 replay).

- `src/polymarket_checks/`: ~315 KB Python over 20 files (`fees.py` 19.5 KB, `checks.py` 22 KB, `inputs.py` 41 KB,
  `book.py` 37 KB, `clocks.py` 13 KB, `settlement.py` 8.8 KB, `identity.py` 7 KB, `rules/polymarket.toml` 6.6 KB).
- `cases/`: 6 JSON suites (fees, clocks, settlement, identity, book, demo) — README says 50 test vectors.
- `tests/`: 4 files, ~90 KB (test_cases, test_cli, test_invariants, test_v013_architecture).
- `skills/polymarket-checks/SKILL.md` — agent-facing instruction surface, read as untrusted text (see §6).
- Zero runtime dependencies (`dependencies = []`, `requires-python >=3.11`); `parquet` extra pulls duckdb only.
- No network in `src/` (grep: no url/socket/request/subprocess imports); the only HTTP script is the optional
  `scripts/probe_upstream.py`, which is not invoked by tests or the CLI.

## 2. Anatomy that drove the verdict

| Fact | Value | Read |
|---|---|---|
| Licence | **MIT** — real `LICENSE` file (1,066 B), `license-files=["LICENSE"]` in pyproject | borrowable with attribution; no carve-outs, no NC clause, no bundled third-party data in the wheel except `cases/` |
| Stars / forks / issues | 11 / 3 / 0 | thin community signal; not a disqualifier (substance is in the tree) |
| Created / last push | 2026-12-24 / 2026-12-26 | **4 days old**; 6 commits, 3 tags (v0.1.1 → v0.1.3), 2 releases in 3 days — alive, but no history to judge maintenance |
| Size / files | 189 KB / 51 files | code outweighs docs 4:1 (315 KB .py vs 72 KB .md) |
| Tests / CI | yes / **yes** (ci.yml + publish.yml + upstream.yml) | `actions/workflows/ci.yml/runs` → 3 recent runs, all `completed / success` (12-25, 12-25, 12-26) |
| Keys / telemetry | none / none | README's "token" hit is `token_id` |
| Hype | none | no return claims; its own `docs/limitations.md` enumerates 7 things it cannot prove |

Claim-vs-substance: the README describes exactly the five checks the source implements; the evidence page carries
disagreement rates and sample sizes rather than P&L promises.

## 3. Verified machinery (read in source)

- **Fee formula** (`fees.py`): `calc_taker_fee` = `round(shares · rate · (p·(1−p))^exponent, 5)` with
  `ROUND_HALF_UP`, makers zero, `formula = "shares_p_one_minus_p"`. That is the **same law** as our
  `takerFeePerShare` / `feeUsdAtEntry` (`src/lib/fee.ts`, `src/lib/scoring/price-edge.ts`) — the donor adds the
  `exponent` field (1 on current markets) and an explicit 5-decimal rounding convention.
- **Versioned fee-era ledger** (`src/polymarket_checks/rules/polymarket.toml`, schema 1.1.0, verified 2026-12-25):
  - `crypto_updown_short` 0.07 from 2026-03-30 to 2026-11-20T23:59Z (notes: *"Gamma API retroactively reports 0.01
    or 0.05 on archived markets from this era; sampled Data API v2 activity residuals confirm 0.07 on verified
    Aug 14 fills"*); then BTC 5m/15m **0.05**, non-BTC crypto **0.01**, `crypto_other` 0.01.
  - `sports` 0.03 → **0.05** at 2026-07-10.
  - `standard_005` (finance, tech, politics_elections, combos) 0.05 and `standard_001` (economics, culture,
    weather, mentions, politics_other) **0.01** from 2026-11-20T23:59Z; `geopolitics` 0.00.
  - Settlement rules: 5m = spot through 2026-08-06 → 30s TWAP 08-07..08-13 → 60s TWAP from 08-14; 15m/4h 60s from
    08-07; native TWAP stream 2026-09-09T13:46:47Z. Protocol milestones: CLOB v2 2026-04-28, data-api v1 retirement
    2026-11-02, fee repricing 2026-11-20T23:59Z, V2 crypto rollout 2026-12-01.
  - `lookup_fee_rule(trade_time, category, asset, period)` resolves by trade timestamp; raises on overlapping
    intervals; an omitted asset/period matches only wildcard rules ("never guessed silently").
  - **Gap in the donor's own ledger:** no pre-2026-11-20 rule for the standard categories (politics/finance/tech/
    econ/culture/weather). Our own 2026-10-22 card measured the in-force schedule then as politics/finance/tech/
    mentions **0.04**, econ/culture/weather/other **0.05** — so a pre-Nov-20 politics trade returns NO rule here.
  - `fee_precision.legacy_clob_fee_rate_flags = [0, 1000]` — the CLOB `/fee-rate` boolean trap our
    `src/lib/fee-capture.ts` already documents.
- **Clock separation** (`clocks.py`): six clocks (exchange_ts_ms, recv_ts_ns, bucket_start_ns, available_ts_ns,
  decision_ts_ns, resolved_ts_ms); gate is `max(recv, available) <= decision_ts_ns`; a bar label is only a lower
  bound on completion.
- **Identity** (`identity.py`): zips `outcomes` with `positionIds` (v2) or `clobTokenIds` (v1); rejects missing
  `positionIds`, duplicates and index-0 assumptions.
- **Claims worth quoting (donor's own numbers, not re-run here):** `twap_60s ≥ price_to_beat` matched official
  settlement 863/863 rounds; spot vs TWAP disagreed on **8.00%** of 863 closes (95% CI 6.26–9.85%), 25.8% of the
  post-hoc `≤5 bps` bucket; 1s snapshot bucket label lags physical receipt by **+998 ms** median (1,256/1,800
  matched events had not arrived at `ts_s + 1.000 s`); 3-market Dec-18 latency curve (n=21 paired signals): +2.24¢
  last-trade → −0.12¢ at 0 ms $500 L2 walk → −0.86¢ at 205 ms. All small-window illustrative, and the donor says so.

## 4. What we already have vs what it would add (verified in our tree, 2026-12-28)

- `src/lib/fee.ts` (NOT WIRED, fee-booking card) + `src/lib/fee-capture.ts` already implement `C·rate·p·(1−p)`,
  the venue-rate preference, the `1000` flag trap, and the `feeBasis` (venue|proxy|unfilled) stamp. **No era
  dimension**: `grep -n "effective_from|effectiveFrom|era" src scripts` → 0 fee-era hits.
- `data/fee-schedules.jsonl`: 4,428 rows, rates 0.05 ×3,483 / 0.04 ×410 / 0.03 ×292 / 0 ×96 / 0.07 ×45 — captured
  2026-11-20T15:1xZ, i.e. **~9 h before the 23:59Z repricing**.
- `prisma/dev.db` (mode=ro): 14,263 PaperTrade legs; **12,995 pre-2026-11-20 legs carry `feeBasis='venue'`**
  (rates 0.05 ×8,541 / 0.03 ×2,778 / 0.04 ×1,294 / 0.0 ×392 / 0.07 ×321). 4,389 distinct (slug, rate) pairs.
- `src/lib/outcome-identity.ts` `positionIdentityKey` already exists; L2 capture in-house
  (`scripts/record-l2.ts`, `l2-retention.ts`); TWAP settlement rule already carried in
  `scripts/kalshi-pm-btc-updown-read.py` / `kalshi-pm-btc-pair-sampler.py`.

**Measured this audit (read-only, keyless):** for 4 top leg-weighted slugs in each stamped-rate bucket, queried
`gamma /markets/slug/<slug>` today and compared with the stamp. Today's `feeSchedule.rate` **differs from our stamp
on ~411 of ~1,778 leg-weighted sampled rows (~23%)**:
0.07→0.01 (79 legs, `crypto_fees_v2`), 0.04→0 (148, `zero_fees`), 0.04→0.01 (44, `politics_fees`), 0.04→0.05
(20, `tech_fees`), 0.05→0.01 (48, `economics_fees`), 0.03→0.05 (72, `sports_fees_v3`); the rest equal
(0.03→0.03 ×1,000 `sports_fees_v2`, 0.05→0.05 ×272 `sports_fees_v3`), plus 95 legs whose stamp is 0.0 and today
publishes no schedule (`None`).

**Reading:** the donor's "Gamma rewrites archived schedules" claim is corroborated **inside our own population**.
Our stamps look like the pre-repricing schedule (capture 9 h before the cut: sports_v2 0.03, politics 0.04, crypto
0.07), so the historical basis is probably era-consistent **by capture timing, not by rule**. A future re-capture
of `data/fee-schedules.jsonl` would silently restamp ~4.4k slugs at today's tiers — that is the latent hazard.

## 5. Fit table vs roadmap

| Donor component | Our baseline | Verdict |
|---|---|---|
| Versioned fee-era ledger (`rules/polymarket.toml`) + `lookup_fee_rule` | `src/lib/fee.ts`, `fee-capture.ts` (current schedule, no era); card **`paper-ledger-fee-fidelity`** | ⚪ concept — era field is the gap; donor ledger itself is incomplete pre-11-20 for standard categories |
| Fee formula w/ `exponent` + 5-dec rounding | `takerFeePerShare` identical law | ⚪ concept only; `exponent`=1 today |
| V1/V2 outcome identity check | `outcome-identity.ts` | ⚪ corroboration, nothing to take |
| TWAP settlement regime ledger | carded BTC lane scripts | ⚪ independent number (8.00% spot-vs-TWAP on ≤5 bps closes) for BTC lane notes |
| 1s bucket look-ahead check (`+998 ms`) | we poll at 30-min cadence; fills are sidecar intent−$0.02 | ❌ not portable |
| Latency-blind L2 fill replay (`book.py`, 37 KB) | `record-l2.ts` corpus; no maker-fill sim of this shape; donor's own n=21 illustration | ❌ not portable (concept only) |
| CLI / Python packaging | TS + Rust stack | ❌ would add a runtime for offline QA |

## 6. Risks / hygiene

- **Age:** created 2026-12-24, 3 releases in 3 days, 11★, single author org (Millibook) — grade as an early-stage
  tool, not a maintained dependency. Its CI is real and green, which is the strongest evidence available here.
- **Instruction surface:** ships `skills/polymarket-checks/SKILL.md` telling an agent to `uvx polymarket-checks …`.
  Read as untrusted text; no credential collection, no env walking, no exfiltration found in the tree; nothing
  quoted into our skills.
- **Its own `docs/limitations.md`** is unusually honest (UNKNOWN for missing L2, ambiguous maker/taker role,
  unmodelled maker queue, aggregate-VWAP fee bound) — a positive quality signal, not a defect.

## 7. Recommendation — one Lane R read, no adoption

Raise one ask (source `copybot-asset-audit`, lane R): **verify pre-2026-11-20 fee stamps against observed fill
residuals and freeze the 11-20 capture as the era basis.** Nothing is adopted from the repo, no code copied.

- Hypothesis: the 12,995 pre-2026-11-20 venue-basis legs' stamped rates are the era-true rates (capture timing),
  and only the ~23% today-mismatch is gamma's later rewrite.
- Measurement: sample pre-cut legs → pulled wallet's fill at that market from Data API v2 `/v2/activity` →
  residual `usdc_size − shares×price` → implied rate vs stamped rate vs the donor era ledger.
- Decision rule: if ≥10% of sampled legs differ from the stamped rate by >0.005 **and** aggregate fee delta >$25
  or flips a net sign → propose a Lane A era-restamp of the historical fee columns; else close with a null and
  record the 2026-11-20T15:1xZ capture as the frozen pre-repricing basis (Lane B doc), plus a guard that a
  re-capture cannot restamp historical legs.
- Cost: ~1 h read-only. Reversibility: report + note only.

## Sources

- GitHub API: repo metadata, tree, `LICENSE`, `pyproject.toml`, `docs/evidence.md`, `docs/limitations.md`,
  `src/polymarket_checks/{fees,checks,clocks}.py`, `rules/polymarket.toml`, `skills/…/SKILL.md`,
  `scripts/probe_upstream.py`, `actions/workflows/ci.yml/runs` (3/3 success), commits 2026-12-24..26
- Our tree: `src/lib/fee.ts`, `fee-capture.ts`, `outcome-identity.ts`, `data/fee-schedules.jsonl`,
  `prisma/dev.db` (mode=ro), `data/roadmap.json` (`paper-ledger-fee-fidelity`, `paper-trader-archived-fee-reprice`)
- Live: `GET https://gamma-api.polymarket.com/markets/slug/<slug>` ×20 slugs (2026-12-28, keyless)
