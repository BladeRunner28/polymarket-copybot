# Repo audit — Ishant5436/polymarket-btc-bot (2026-12-23)

**Verdict: one keeper — the fee-class split (maker 0% vs taker), not the code. No licence, so read-only.**
Candidate from `copybot-edge-scan` 2026-12-23T20:45Z (1★, Python, 1,008 KB).

## What it is

An ML-driven bot for Polymarket's **5-minute BTC "Up or Down"** markets:
LightGBM ensemble inference → post-only (maker) GTD orders on the CLOB via a gasless
Polygon relayer, with a σ kill-switch and a live/offline feature-parity test suite.

- `created 2026-04-07`, pushed 2026-12-23; 78 tracked files, **15,228 LOC Python** + 5 `.js`/`.txt` artifacts.
- **No `LICENSE` file** (API `license: null`; the README ends with the word "MIT" — a claim, not a licence
  text, so all-rights-reserved). **Copy nothing; concepts only.**
- No test workflow in `.github/workflows` — the only Actions run is a *Copilot cloud agent* from
  2026-04-07. So there is **no community CI**: the green suite below is mine alone.

## Verified machinery (my own run, not their README)

| Check | Result |
|---|---|
| Their suite | `uv venv --python 3.12` + `pip install -r requirements.txt` → **169 passed in 4.90 s**, 0 failed, 0 skipped |
| Model artifacts | `data/models/ensemble/model_seed_{0..4}.txt`, ~84 KB each, LightGBM text dump, `objective=binary sigmoid:1`, `max_feature_idx=18` (19 features) |
| Feature names (from the dump) | `obi, momentum_1m/2m/5m/10m, hurst, fracdiff_close, vol_1m/5m/30m/60m, vwap_dev_5m/30m, trade_flow_imb_5m/30m, hl_range…` |
| Execution model | post-only maker, GTD 10 s expiry, σ kill-switch (3σ cancels), P&L floor −$0.20, max 3 resting orders, `ORDER_NOTIONAL` dollar sizing, `DRY_RUN`/`LIVE_TRADING_ENABLED`/`--validation-only` gates |
| Parity | `tests/test_pipeline_parity.py` asserts live and offline feature pipelines agree on seeded bars |
| Metrics | **none committed** — no AUC, win-rate, or backtest artifact anywhere in the tree |

Their fee table (README) is the part that matters to us:

- **Maker (`post_only`): 0%**, eligible for rebates
- Taker: "~1.56% (dynamic)"
- Gas: $0 (relayer)

## Premise verified live today (keyless probes, mine)

1. **The market family exists and is liquid.** `btc-updown-5m-*` events run on a rolling 5-minute cadence.
   The bucket active at probe time — `btc-updown-5m-1798065600`, *"Bitcoin Up or Down — December 23, 5:40PM-5:45PM ET"* —
   quoted **bid 0.39 / ask 0.40, spread $0.01, liquidity $16.3k**; the two preceding buckets traded **$56.1k** and **$78.5k**.
2. **We already ingest this family and essentially never trade it.** `MarketSnapshot` holds **790 rows**
   matching `question LIKE '%Bitcoin Up or Down%'` (July archive era), and `PaperTrade` holds exactly **1**
   leg against them: BANKROLL_200, $10 cost, gross **−$9.97**, fee **$0.49**.
3. **Fee arithmetic under our own fee law** (`src/lib/fee.ts`: `fee/notional = rate·(1−p)`):
   at p = 0.40 and the crypto proxy rate 0.07 → **4.2% of notional**, i.e. **~4× the 1-cent spread**.
   Their "~1.56% dynamic" is the same law at p ≈ 0.78 (`0.07·0.22`) — not a contradiction, a different price point.

**The sharp end:** on these 5-minute markets the taker fee is the dominant friction — bigger than the spread —
and the donor's whole design choice (post-only maker, 0%) makes it vanish. Our own C-200 book stamped
**$91.02 of fees on $2,786.21 of cost (3.27%)** over n=271, so the same asymmetry is live in our ledger.

## Fit table vs roadmap

| Donor component | Ours | Verdict |
|---|---|---|
| Fee-class split: maker 0% / taker dynamic | `paper-ledger-fee-fidelity` card already asks for "taker-fee model **+ maker/taker capture**"; `src/lib/fee.ts` models the taker law only | ⚪ **concept, and the card already owns it** — the donor's fee table is independent corroboration, not a new mechanism |
| Post-only GTD maker execution (10 s expiry) | `c200-maker-fill-assumption` shipped the per-band `maker_credit()` (0.028/0.084/0.229/0.188/0.185 × 2¢) in `rust-sidecar/src/main.rs` | ⚪ concept only — we already model maker improvement from measured L2 rates; theirs is a 10 s expiry, unmeasured |
| 19-feature set (Hurst, fractional differentiation, micro-price momentum, VWAP deviation, trade-flow imbalance) | `phase-ml1` / `phase-ml2` own feature work; our export already carries `feeRate` + `feeRateSource` | ⚪ concept only |
| Live/offline feature-parity tests | we have parity-by-construction through the export | ⚪ concept only |
| LightGBM training scripts, 5-seed ensemble, systemd deploy | not our stack | ❌ not portable |
| `agent.js` SolRouter research agent (LLM, separate bounty) | duplicates our research lanes | ❌ not portable, and not part of the bot |

## NOT portable

- **The code itself** — no licence.
- **The models** — trained on 1-minute Binance kline proxies over an undisclosed window; no metric persisted,
  so it can't be credited or reproduced. `implementation_plan.md` itself grades live/offline feature parity "Partial".
- **The `agent.js` SolRouter agent** — an LLM research agent written for a bounty; it wants `SOLROUTER_API_KEY`
  and is unrelated to the trading bot.

## Honest caveats

- The repo has been run only at a **−$0.20 P&L floor**: nothing here demonstrates the model has edge at size.
- No backtest artifact at all — the "ML-driven" claim is unverified by the repo's own artifacts; I ran the tests, not a backtest.
- `1★` and no test CI means the 169-test suite is a quality signal for *their* code hygiene, not for the strategy.
- Our own 790-row family history contains 1 trade, so we have **no** base rate of our own here either —
  which is exactly why this belongs in a pre-registered forward probe, not a strategy change.

## Keeper → one Lane R ask

**Measure the fee class of our own C-200 fills on 5-minute crypto markets** before touching the ledger.
See `data/approvals.json` (raised via `scripts/recommend.py --lane R`, ref this file) and the appended
`AUDIT INPUT` block on the `paper-ledger-fee-fidelity` card.

## Sources

- Clone: `/tmp/audit_20261223/polymarket-btc-bot` (shallow, 2026-12-23)
- Live probes: `gamma-api.polymarket.com/events?slug=btc-updown-5m-<bucket>`, `public-search?q=bitcoin+up+or+down`
- Our DB: `PaperTrade`, `MarketSnapshot` (read-only), `src/lib/fee.ts`, `rust-sidecar/src/main.rs:96 maker_credit()`
