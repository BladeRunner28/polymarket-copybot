# Asset audit — acheng2007/arbbot — 2026-12-30

**Verdict: DROP as a dependency (`license: none` — nothing may be vendored) but it is the most rigorous system in
this series, and it is the first donor that solves the exact problem our own five false cross-venue pairs exposed:
it separates "same event" from "compatible settlement" in writing.** 378 files (155 py, 70 md, 45 tsx, 38 ts),
7.3 MB, **137 commits** (2026-09-19 → 2026-12-30), 1★, backend FastAPI + Postgres/alembic + a Next.js dashboard.
**567 backend tests pass in 80 s** after installing its own `requirements.lock`. IOC screen exit 4 — LOW only (its
own pydantic `env_file=".env"`), no HIGH. Candidate from `copybot-edge-scan` 2026-12-30T21:34Z.

## The fee subsystem — Decimal-only, versioned, bounded in time

`backend/arbbot/fees/{models,base,executable,polymarket,refresh}.py` (745 lines) with a **contract test suite**
(`tests/test_fee_contract.py` — **24 tests pass**) and venue-document fixtures committed alongside it:
`kalshi-fees.pdf`, `us-fees.txt`, `polymarket_fees/recorded.json`, `polymarket-us-fees.md`.

- **Floats are rejected at the boundary**: `exact_input()` raises `ValueError("Financial values require decimal
  strings, Decimal, or integers")` for `float`/`bool`; `Decimal` arithmetic runs in `localcontext(prec=80)` with
  explicit `ROUND_CEILING` / `ROUND_HALF_EVEN`.
- **Polymarket fee metadata is captured with a lifetime**: `PolymarketFeePolicy` requires
  `observed_at < expires_at <= observed_at + 15 min` and `effective_at < expires_at`, carries
  `payload_digest` (sha256) and a version string `POLICY_VERSION = "polymarket-linear-ceiling/2026-09-27"`,
  quantum `0.00001`. That is the same fact our `data/fee-schedules.jsonl` captures (4,428 rows,
  `feeSchedule{exponent,rate,takerOnly,rebateRate}`) — theirs also stamps *which policy version* produced a number.
- **Conservative bounds, not mid-points**: `executable.py` — *"Pure conservative order bounds. Depth levels are not
  individual executions"* — sums `coefficient · qty · price · (1−price)` per fill and has a **`us_standard` formula
  branch** noting *"Official cumulative cap applies even when aggregated levels fragment"* (the Polymarket-US
  cumulative cap our 12-28 audit read out of docs.polymarket.us).
- Fees are a **request/quote/result contract** (`FeeRequest` with `fills[]` up to 1000, validator that the fills
  sum to the requested quantity, per-venue market-id namespace check) — the same "evidence, not estimate" stance as
  our approved-but-unapplied `rec-30732f35195a`.

## The matching subsystem — the answer to our five false pairs

`backend/arbbot/matching/` (14 modules, 2,286 lines). Where every other donor scored titles, this one models the
**facts that decide the question**:

```python
# matching/contracts.py:1
"""Evidence-backed interpretations. Extraction proposes facts; reviews approve them."""
FieldName = Literal["event_type","entity","metric","reference_period","measurement","source",
                    "value_version","operator","threshold","units","observation_window","timezone", ...]
```

- **Typed facts with digests.** `tests/fixtures/contracts/labels.json` holds pairs like
  `kalshi:KXCPI-26OCT-T1.0` vs `-T0.9` where the fact `operator: ">"` and `threshold: "1.0"/"0.9"` are explicit —
  a 0.9-vs-1.0 threshold pair cannot be "matched" by similarity because the threshold is a field.
- **Settlement gates, not similarity.** `matching/settlement.py`: `payout_issues(review)` refuses any match whose
  scenarios lack explicit payouts (`explicit_settlement_payouts_required:<name>`) or whose payouts are not
  complementary (`unsupported_noncomplementary_payouts:<name>` — "checked again at the execution boundary, including
  models assembled internally with `model_copy`"). Unreviewed ⇒ `settlement_payouts_unreviewed`.
- **Label scopes that name the distinction we learned the hard way.** `tests/fixtures/jev/benchmark.json`
  (`format: authentic-jev-benchmark-v1`) labels pairs `event_label: same_event` with
  `label_rationale` **and** `label_scope: "Underlying event proposition only. This does not establish compatible
  settlement."` Our `cross-venue-matching-guards` refusal rule says the same thing in four conditions; this is the
  written form of it, plus a labelled corpus (`cross_exchange/labels.json`, `negative_risk/labels.json`) whose own
  status line is honest: *"Source-reading regression labels; not human settlement approvals."*
- `matching/classification.py` runs a **cached, audited, supervised** model call for advisory classification
  ("Durable advisory jobs, cache, immutable audit runs and bounded supervised execution") — an LLM proposes, a
  review approves, and the run is immutable; `benchmark.py` says *"Evaluate authentic, source-backed pair labels
  without fabricating model results."*

Scope note: it matches **Kalshi ↔ Polymarket US** (`PolymarketUSAdapter`), not Polymarket international, and there
is no order-placing path in the tree I read — `execution/` is publication/eligibility/invalidation of *estimates*
("Final transaction guard over exact market, book, health and configuration versions"), not an order sender.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| Typed contract facts (operator/threshold/reference_period/timezone/source + digest) | `cross-venue-matching-guards` (4-condition refusal, no fact extraction) | ✅ **reference design** — the one thing worth copying conceptually |
| Settlement-payout gate (`left_yes+left_no==1`, explicit scenarios, unreviewed ⇒ refuse) | same card; our rule is prose, theirs is an enforced gate | ✅ **reference** — names the check our rule implies |
| `label_scope` separating same-event from compatible-settlement + labelled corpora | our 5 false pairs (unlabelled) | ✅ **reference** — the honest labelling vocabulary |
| Fee contract: Decimal-only, `ceil_6dp`, ≤15-min metadata lifetime, payload digest, **versioned policy** | `fee.ts` + `data/fee-schedules.jsonl` (no policy version stamp) | ⚪ overlaps the approved-but-unapplied `rec-30732f35195a` — **no new ask** |
| `us_standard` cumulative-cap branch | our `fee.ts` (no cumulative cap; we don't trade PM-US) | ⚪ record only |
| Next.js dashboard, alembic migrations, Playwright e2e | our stack | ❌ nothing to take |
| Licence | **`license: none`, no LICENSE file** | ❌ nothing vendored |

**No approval ask** (unlicensed; the fee angle is already covered by an approved ask that is still unapplied).
Notes on `research-asset-audit-pipeline` and `cross-venue-matching-guards`.

## Sources

- Clone `/tmp/audit_20261234/arbbot` (378 files, 137 commits, HEAD `…`), shallow depth 1 then unshallowed for the
  commit count
- `backend/arbbot/fees/{models,polymarket,executable}.py` read (lines 1-70 / 1-60 / 1-66); `matching/{contracts,
  settlement,classification,benchmark}.py` headers; fixtures listed with python
- venv `/tmp/venv_ab` (python 3.14) + `requirements.lock` → **`pytest -q` → 567 passed in 80.39 s**
  (`tests/test_fee_contract.py` alone: 24 passed in 0.03 s)
- IOC screen exit 4 (LOW only)
