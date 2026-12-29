# Asset-audit triage — five unreviewed edge-scan candidates — 2026-12-29

Candidates surfaced 2026-12-27→12-29 that had **no draft and no audit** (checked against the 77 `drafts/asset-audit-*`
files and `data/edge-research-seen.json` entries with `first_seen >= 2026-12-27`). Same ruleset; IOC screen first
on each. **All five: DROP. None is worth a line of code; one is worth a re-usable fact.**

## 1. `akhan280/event-contract-arbitrage` — DROP (calculator site, no licence)

28★ (the most-starred item in this batch), 71 files, 1.3 MB, TypeScript **Next.js + Prisma**, homepage
`eventarb.com`, created 2024-11-05 (old repo, pushed 2026-12-29), `license: none`. It is a web calculator:
*"Event Contract Arbitrage Calculator … examine opportunity cost, spreads with fees included"* — Polymarket, Kalshi,
and (claimed) Robinhood.

**Worth quoting:** `src/lib/arbitrage.ts:9-12` — *"Kalshi: 0.07 × C × P × (1 − P), rounded up to the next cent per
order"* with `roundUpToCent`. That is the **correct law and the correct ceiling**, and the fourth independent
statement of it in two days (see `bt-fee-maker-calibration`). Nothing else to take: it prices a pair you hand it.
IOC screen clean (exit 0).

## 2. `tduic/prediction-market` — DROP, **own draft**: `asset-audit-tduic-prediction-market-20261229`

The one substantial repo here (332 unit tests pass, full fee law with exponent + per-venue precision +
order-level ceil). No licence → nothing vendorable. Audited separately.

## 3. `themoonlightlabs/poly-kalshi-quant` — DROP (agent-generated, wrong fee shape)

10 files, JavaScript, `license: none`, created 2026-12-27T21:26Z, description ends **"[created by @arjun via
agent-net]"** — a repo written by an agent network, with a `workers.dev` dashboard.
`node --test test/` → **8 pass**, so it is not broken. Its fee model:

```js
// src/engine.js:13
this.kalshiTakerFee = options.kalshiFee !== undefined ? options.kalshiFee : 0.015; // Kalshi ~1.5% fee
```

A **flat 1.5 % of notional**, the same wrong shape as the 12-26 donors (real: `0.07·p·(1−p)` ceiled per order —
which is 1.75 % of notional at p=0.5 but 1.9 % at p=0.55 and 0.63 % at p=0.10 of the *stake*). Its
"empirical calibration backtester" and "compute-wager settlement oracle" are not backed by any truth data I can
find in the repo. Nothing adoptable.

## 4. `metafoxdev/apify-polymarket-arb-scanner` — DROP (Apify actor, gross-only scan)

7 files, `license: none`, created 2026-12-27T22:27Z, homepage `metafox.dev/x402/docs`. An Apify Actor that sums
YES prices across a multi-outcome event:

```python
# src/main.py:53-55
prob_sum = round(sum(yes_prices), 5)
edge_bps = round((1.0 - prob_sum) * 10000.0, 1)
if only_edge and abs(edge_bps) < min_edge_bps: ...
```

**No fee term** — a gross underround, i.e. the complete-set family our de-vig work and the logic-arb probe already
cover (0 instants ≥ 1 % net over 576 markets / 1,760 books). It is also a paid-API funnel: same vendor as the
x402 MCP below. IOC screen clean.

## 5. `metafoxdev/metafox-x402-mcp` — DROP (pay-per-call bridge, 4 files)

Exactly four files (`LICENSE`, `README.md`, `mcp_stdio_bridge.py`, `server.json`), MIT, created 2026-12-27T18:50Z,
`license: MIT` with a LICENSE file, 140 KB. A **stdio bridge to a remote x402-paywalled MCP** — 15 "live tools"
priced per call in Base USDC, covering token rug/honeypot audits, Polymarket arbitrage, perp funding basis and a
wallet profiler. The bridge is glue; every number is computed and charged for on their side. The only reason to
have read it: it is the same vendor and same day as #4, i.e. two listings for one paid endpoint. IOC screen clean.

## 6. `yota8/polymarket-tg-alert` — DROP (study toy, no fee term, Chinese README)

16 files (10 of them `.idea/` JetBrains config), MIT, created 2026-01-29, pushed 2026-12-27T06:29Z, 0★.
`README`: *"This is an arbitrage monitoring bot based on telegram. Only for studying."* One real module,
`poly_monitor.py`, `ALERT_THRESHOLD = Decimal('0.001')` (0.1 % spread) — **no fee term anywhere**, so every alert
it raises is a gross spread the fee eats; `tools/find_token.py` and `tools/market_test.py` are ad-hoc probes. CI
workflows are flake8/bandit/radon (lint only). Nothing adoptable.

## Batch verdict

| Repo | Licence | Tests | Verdict | Keeper |
|---|---|---|---|---|
| `tduic/prediction-market` | none | **332 pass** | DROP (unlicensed) | fee law: exponent + 2dp/5dp precision + order-level ceil → `bt-fee-maker-calibration` |
| `akhan280/event-contract-arbitrage` | none | none | DROP | same order-level ceil, quoted correctly |
| `themoonlightlabs/poly-kalshi-quant` | none | 8 pass | DROP | flat 1.5 % fee — wrong shape |
| `metafoxdev/apify-polymarket-arb-scanner` | none | none | DROP | gross underround, no fee term |
| `metafoxdev/metafox-x402-mcp` | MIT | none | DROP | pay-per-call bridge (4 files) |
| `yota8/polymarket-tg-alert` | MIT | none | DROP | study toy, no fee term |
| **named today:** `sorrowlovey1/alpharadar-bot` | none | 5 pass | DROP | see own draft |
| **named today:** `dissonancefi/dissonance-mcp` | MIT | 2 pass | DROP | hosted; **its own accuracy scoreboard has n=0** |

**No approval ask from any of the five.** Batch note on `research-asset-audit-pipeline`; the fee-law facts on
`bt-fee-maker-calibration`.

## Sources

- Clones under `/tmp/audit_20261230b/{prediction-market,event-contract-arbitrage,poly-kalshi-quant,apify-polymarket-arb-scanner,metafox-x402-mcp,polymarket-tg-alert}` (shallow, `HEAD` recorded in each section)
- IOC screen on all five: exit 0 (`prediction-market` exit 4, LOW only)
- `node --test test/` on poly-kalshi-quant → 8 pass · `pytest tests/unit` on prediction-market → 332 pass
