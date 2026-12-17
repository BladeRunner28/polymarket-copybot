# Asset audit — `devsoniclk/jev-polymarket-executor` (2026-12-16)

**Verdict: 🔴 DROP — the headline feature is a stub, and it executes on a decision engine we have
already measured as worse than the market price.**

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-jev-polymarket-executor-20261216

---

## Why this one is not a coincidence

This repo's decision engine is **`typesafe/jev-1.13` over OpenRouter's Decisions API
(`POST /api/alpha/decisions`) — the same model and endpoint our own `src/lib/shadow-jev.ts` uses**
(pre-registered 2026-10-06, `JEV_MODEL_DEFAULT = "typesafe/jev-1.13"`). So this is a third-party
executor wrapped around the engine already in our shadow lane, and our own measurement of that engine
stands as the prior:

| Arm (our `data/jev-shadow-summary.json`, generated 2026-12-17T00:44Z) | n | AUC | Brier | mean net PnL/stake |
|---|---|---|---|---|
| Price-only baseline | 40,864 | **0.6247** | **0.2400** | +0.2353 |
| **Jev `typesafe/jev-1.13`** | 4,003 | **0.5109** | **0.2815** | **−0.2934** |

`beatsPriceOnly: false`, and the pre-registered gate at the base rate makes it worse:
`keptMeanPnlPerStakeNetOfFee −0.5353` vs `copyAll −0.2934` → `improves: false`. On our population
Jev lands at coin-flip discrimination and *below* the market's own implied probability. An executor
built on it is a faster way to lose.

## Anatomy

| Fact | Value |
|---|---|
| Licence | **none** — no `LICENSE` file; README carries an MIT badge with nothing backing it |
| Stars / forks / issues | ★0 · 0 · 0 |
| Activity | created 2026-09-24; **pushed 2026-12-16**; 5 commits total |
| Size | 17 files / 128,450 B; 13 `.py` / 3,309 LOC (all compile) |
| Tests / CI | 2 test files (`test_risk_manager.py`, `test_timestamps.py`); **no CI** |
| Deps | no `requirements.txt` / `pyproject` — README says `pip install requests python-dotenv pyyaml` |

## Verified defects (read from the tree)

- **Live execution cannot work.** `polymarket_client.py::place_order()` builds an order dict and
  POSTs it to `https://clob.polymarket.com/order` with `POLY-API-KEY` / `POLY-PASSPHRASE` headers and
  the literal comment `# Signature would go here with api_secret`. There is no `py_clob_client`, no
  `web3`, no `eth_account`, no EIP-712 signing anywhere in the repo. Polymarket's CLOB requires an
  EIP-712-signed order plus HMAC-signed REST auth, so the live path is rejected — the README's
  "Sign EIP-712 Order Message → Submit Signed Limit / Market Order" sequence diagram is aspirational.
- **Not standalone.** `signal_aggregator.py` reads `../jev-polymarket/data/decisions.jsonl` (weight
  0.45), `../jev-news-sentiment/data/*.jsonl` (0.30), `../jev-crypto-decisions/data/*.jsonl` (0.25) —
  three sibling repos not in this tree.
- **Model id unverifiable against the public catalogue.** OpenRouter's `/api/v1/models` (473 models
  today) lists `typesafe/jev-router` but no `jev-1.13`. The endpoint itself is real (401 unauth, not
  404), so this is a routing-name question, not a missing API.
- No secrets in the tree (AKIA / ghp_ / sk- / PEM / xox / AIza pattern scan: clean).

## What is in there, for the record

`paper_mode: true` by default; `min_edge 0.08`, `kelly_fraction 0.25`, `max_per_trade $10`,
`max_exposure $100`, `daily_loss_limit $50`, `circuit_breaker_losses 3`, `expiry_buffer_seconds 75`,
`min_volume $1,000`, `min_liquidity $500`. `capital_risk_manager.py` implements a "3-phase
capital-preserving" protocol (seed tiny until cumulative profit ≥ initial capital, then widen).
Nothing here is new to us and nothing was measured.

## Verdict

**DROP.** No licence (code cannot be reused), live path is a stub, the signal source is three
unshipped private repos, and the engine it wraps is one our own pre-registered read already
falsified (AUC 0.511 vs 0.625 price-only; gate `improves: false`). Nothing adopted, nothing raised.
