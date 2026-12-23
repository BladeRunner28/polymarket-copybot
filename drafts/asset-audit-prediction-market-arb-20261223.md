# Repo audit — anbauj/prediction-market-arb ("Delta-X Arbitrage") — 2026-12-23

**Verdict: DROP. The pipeline's order books are fabricated, so its "detected edge" is invented; and there is no licence.**
Candidate from `copybot-edge-scan` 2026-12-23T20:45Z (0★, Python, 69 KB, 24 files).

## What it is

A "detection-first multi-venue prediction market arbitrage pipeline" across **Kalshi, Polymarket and
ProphetX**: schema normalisation → title matcher + resolution-risk flags → depth-walked fee-aware
detector → paper trading with "detected vs realized edge" analytics → a safety-locked execution stage.
2,167 LOC total, 3 commits (`Add files via upload` 2026-10-10, two today), CI green on both of today's pushes.

- **No `LICENSE` file** (`license: null`), while the README carries an **MIT badge**. A badge is not a
  licence → all-rights-reserved. Copy nothing.

## The decisive finding: every order book is synthetic

| Client | What `fetch_public_markets()` actually does |
|---|---|
| `ingestion/polymarket_client.py` | GETs `gamma-api…/markets?limit=10` for **titles only**, then **fabricates the book**: `yes_bid = p−0.01`, `yes_ask = p+0.01`, three hardcoded levels (`size 1100/3200/7500` asks, `1200/3500/8000` bids). `expiry_date="2026-11-05"`, `expiry_timestamp = now + 68d`, `volume_24h=450000.0` are all literals. |
| `ingestion/kalshi_client.py` | same shape — API call for metadata, then constructed bids/asks; `get_simulated_markets()` fallback. |
| `ingestion/prophetx_client.py` | `fetch_public_markets()` → `get_simulated_markets()` **unconditionally, no network at all**; prices jittered with `random.uniform(-0.01, 0.01)`, sizes `random.randint(...)`. |
| all three | on any exception the client silently returns `get_simulated_markets()`, whose template comments state the mispricing is planted: *"Polymarket here has mispricing (e.g. YES ask = 0.50 … → ARBITRAGE!)"* |

So the "Detected Edge vs Realized Edge" gap analysis is a difference between two numbers computed from
invented depth, and the demo fixtures are hand-tuned to make the detector fire. This is a student
portfolio project (the README now says so explicitly), not a donor.

## Other verified defects (secondary, but worth recording)

- **Fee model is wrong for our era.** `calculate_polymarket_fee()` charges **0% trade fee** + $0.15 gas +
  0.1% friction. The venue now charges a taker fee `rate·p·(1−p)` (crypto 0.07 → ~4.2% of notional at
  p=0.40 under `src/lib/fee.ts`). The donor's net ROI is therefore overstated on every Polymarket leg by
  roughly 0.5·rate per balanced set (up to ~3.5% of notional).
- **Kalshi's taker formula is correct** — `0.07·p·(1−p)` per contract — but that is a published, two-line
  formula we already model; it is not a finding.
- **Matcher is token Jaccard ≥ 40%** with a 12-entry synonym dict (`fed↔federal reserve`, `inflation↔cpi`, …)
  — no expiry/underlying alignment beyond risk flags, which is exactly the class of matcher our own ruleset
  records as producing false pairs (cross-asset pairing).
- **`DepthWalker.walk_asks` assumes asks arrive sorted cheapest-first; nothing in the codebase sorts them.**
  `grep -rn 'sort' ingestion/ detector/ matching/` returns only the docstring claim. With the CLOB's
  most-expensive-first ordering this walks the book backwards.
- Tests: **5 passed (0.01 s)** in `tests/test_pipeline.py` — schema/unit assertions over the synthetic data
  (one literally asserts the fabricated `poly_gas == 0.15`). CI green, but it proves nothing about live data.

## Fit table

Nothing to adopt. The only accurate arithmetic (Kalshi's fee) is public; the rest is either wrong for
our era or fabricated. **No roadmap card, no approval ask** — a pure DROP raises nothing.

## Sources

- Clone `/tmp/audit_20261223/prediction-market-arb`; `detector/fee_calculator.py:12,20`, `detector/depth_walker.py:11`,
  `ingestion/polymarket_client.py:16-75`, `ingestion/prophetx_client.py:12-54`
- Run: `uv venv --python 3.12` + `pytest -q` → `5 passed in 0.01s`
- Live premise context (why the Polymarket leg is stale): `src/lib/fee.ts` header — `fee/notional = rate·(1−p)`
