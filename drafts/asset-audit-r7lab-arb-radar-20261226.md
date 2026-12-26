# Asset audit — R7lab/arb-radar — 2026-12-26

**Verdict: DROP as an instrument. It is well built (MIT, real LICENSE, 4,605 LOC, 9 tests green, a real MCP
server) — and its arbitrage mode is a false-pair factory: run live just now it printed 53 "arbitrage" matches
averaging 37.8pp, the top one a Kalshi RANGE BUCKET against a Polymarket THRESHOLD market at 98.8pp.**
Candidate from `copybot-edge-scan` 2026-12-25T20:58Z (0★, Python, 49 KB). Third cross-venue donor in four days.

## What it is

`venues.py` (1,914 lines) + `arb_radar.py` (1,961) + `tests/test_arb_radar.py` (730). Four commits, created
2026-12-25T20:39Z. A CLI **and a zero-key MCP server** exposing three tools:

1. `scan_prediction_markets` — normalised binary YES/NO probabilities, bid/ask, volume, liquidity across
   **Kalshi v2** (`api.elections.kalshi.com/trade-api/v2`), **Polymarket Gamma** (gzip, deliberately avoiding
   geoblocked CLOB calls) and **Manifold** (`api.manifold.markets/v0`).
2. `find_cross_venue_arbitrage` — semantically matched cross-venue pairs ranked by YES-probability divergence
   (`min_spread_pct` default 2.0).
3. `get_kalshi_orderbook_depth` — live Kalshi v2 L2 books, mid, spread in bps.

Metadata: `license: MIT` with a real `LICENSE` ("Copyright (c) 2026 R7Lab"); `glama.json`, `server.json`,
`Dockerfile`, and CI workflows that publish to Glama / an OCI image / an **Apify actor**
(`apify.com/r7lab/prediction-markets-arb-api`) — i.e. the OSS is real and the hosting is the paid part. That is
a normal open-core shape, not a funnel hidden in the code.

**My run:** `pip install httpx` (the one dependency — `requirements.txt` is `httpx>=0.27`; it is *not*
zero-dependency) then `python3 tests/test_arb_radar.py` → **9 tests, OK** (0.006 s).

## The arbitrage mode, run live (2026-12-26T00:11Z)

`python3 arb_radar.py --mode arbitrage --query bitcoin --min-spread 2.0 --max-items 4 --json` →
`total_matched: 53`, `matched_avg_spread_pct: 37.76`, `matched_max_spread_pct: 98.8`, `snapshot_total_markets: 300`.

The top "opportunity", verbatim:

- **A** — Kalshi `KXBTC-26DEC2617-B45875`, *"Bitcoin price range on Dec 26, 2026? — $45,750 to 45,999.99"*,
  **prob_a 0.005**, 24h volume $374.
- **B** — Polymarket `7926576`, *"Will the price of Bitcoin be above $46,000 on December 26?"*,
  **prob_b 0.993**, 24h volume $20,719.
- `prob_diff_pct: 98.8`, `match_score: 0.6482`, `implied_edge_label: "Buy YES Kalshi / Sell YES Polymarket"`.

**Those are not the same event.** A is a discrete range bucket; B is a threshold. They are not even mutually
exclusive complements — they overlap on the upper part of the range and disagree everywhere else. And "sell YES
Polymarket" is not an action an unhedged retail user can take on a market they do not hold. The runner-up rows
are the same pair against the neighbouring buckets, which tells you the matcher is keying on "$46,000"/"Dec 26"
tokens rather than on the propositions.

The tool is more honest than the last two donors about framing: it says *"YES probability divergence"* and
*"implied edge"*, not "riskless arbitrage", and it **prints `match_score`** in every row. But:

- **no minimum `match_score` guard** — the whole 53-row list clears `min_spread_pct` alone (the row above is
  admitted at 0.6482);
- **no fee term in the arbitrage path** (`grep -c fee arb_radar.py` → **0**; the 4 hits in `venues.py` only pass
  a `fee_schedule` field through);
- **no depth constraint in the arbitrage path** — the L2 book is a separate tool the caller is told to run
  "before sizing a Kalshi leg", which makes depth a user responsibility, not a filter;
- **Manifold is included in the same ranked list** — it is a play-money venue (Mana), so a "divergence" against
  it is not tradeable at all.

This is the third independent implementation in four days whose cross-venue "arb" is a title match between
different contracts (2026-12-24: 2028-vs-2027 window and compound-vs-rank rule; 2026-12-25: 15-min CF-Benchmarks
BRTI vs 5-min Chainlink TWAP; today: range bucket vs threshold). The pattern is the finding.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `find_cross_venue_arbitrage` (probability divergence, no fee, no depth, no match-score floor, includes play-money Manifold) | our fee-aware logic-arb probe (576 markets / 1,760 books, 0 instants ≥ 1% net) + `cross-venue-matching-guards` | ❌ exactly the output that would flood us with false pairs |
| `get_kalshi_orderbook_depth` (Kalshi v2 L2, mid, spread bps) | our own Kalshi book reads (`$KALSHI` keyless probes, depth in the ladder/box probes) | ❌ already ours |
| `scan_prediction_markets` (3-venue normaliser, gzip Gamma) | our `venues`/`adapters` readers | ❌ already ours |
| MCP packaging (`server.json`, Glama/Apify publish, 3 tools) | we already run 6 MCP servers; adding a 7th that only prints divergences adds surface, not signal | ❌ |
| Test suite (9 green) + gzip Gamma + `elections` Kalshi host | — | ⚪ credit due: it uses the CURRENT hosts and calls out the CLOB geoblock, so it is not stale — its defect is the premise, not the plumbing |

**No approval ask** (nothing adoptable). Evidence appended to `cross-venue-matching-guards` (third instance,
with today's live numbers) and to `research-asset-audit-pipeline`.

## Honest caveats

- I read the arbitrage path and ran it once with one query. I did not verify `match_score`'s formula line by
  line; I did verify what it produced on the top rows by opening both venues' market titles (quoted above from
  the tool's own JSON, which carries the venue URLs).
- `httpx` needed installing (the ambient `PYTHONPATH` on this Mac shadows venvs with a python3.14
  site-packages — always `env -u PYTHONPATH`).
- I did not call the hosted MCP/Apify endpoints; only the local CLI.

## Sources

- Clone `/tmp/audit_20261226/arb-radar` (4 commits); `/tmp/venv-radar` (py3.9 + httpx 0.28.1) → 9 tests OK
- Read at source: `venues.py` (endpoints, manifest fetchers, `fee_schedule` passthrough), `arb_radar.py` (tool
  schemas 80-222, ranking 517/744/914, table print 1686), `requirements.txt`, `README.md:27-107`
- Live: `arb_radar.py --mode arbitrage --query bitcoin --min-spread 2.0 --max-items 4 --json` at 2026-12-26T00:11:07Z
