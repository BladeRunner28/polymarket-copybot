# Asset audit — polyquantlabs/polymarket-l2-starter

**Verdict: DROP — paid-data vendor funnel; the repo is 8 KB of glue over 736 KB of sample Parquet, the archive behind it
is metered ($129 one-time / $199 per month, sandbox key needs an email), the licence file is a truncated 237-byte MIT
grant and the "8.13B+ archived records" claim has no artifact in the tree to check.** No ask raised.

- Repo: https://github.com/polyquantlabs/polymarket-l2-starter
- Queue item claimed 2026-12-28 12:20 CST · discovered 2026-12-28 08:36 CST (research-weekly-20261228)
- Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polymarket-l2-starter-20261228
- Read-only: no clone, no install, no execution; contents pulled via `gh api … -H Accept: raw`.

---

## 1. What it is

A starter kit for a commercial historical L2 orderbook archive: 7 small Parquet "sample" slices
(`clob_l2_deltas_sample`, `clob_trades_sample`, `clob_snapshots_60s_sample`, `markets_catalog_sample`, `cex_ticks`,
`cex_trades`, `oracle_twap_ticks`), one ~130-line DuckDB script (`analyze_microstructure.py`, 5 KB), a 4 KB Colab notebook,
and `sync_lake_client.py` — a Bearer-token client that pulls manifests/partitions from a PolyQuant server
(`POLYQUANT_URL`, default `http://127.0.0.1:8080`).

Everything substantive (the 28+ day archive, the live "regime feed", the MCP server `polyquant-mcp`) is either
behind a paid plan or a `pip install polyquant-labs` package not in this repo.

## 2. Anatomy that drove the verdict

| Fact | Value | Read |
|---|---|---|
| Licence | **NOASSERTION**; `LICENSE` is 237 B and grants only the first sentence of MIT ("…to deal in the Software without restriction.") — no conditions, no warranty clause | not a standard MIT text; GitHub's classifier is right to refuse it. Reads fine for sample data; unusable as a rights base for vendoring anything |
| Stars / forks / CI | 3 / 0 / **no CI**, no tests directory despite anatomy's `tests=yes` heuristic | no quality gate |
| Created / last push | 2026-12-22 / 2026-12-25 | 4 days of commits, all README/doc/Colab edits after the first day |
| Size | 3,190 KB — **736 KB is Parquet samples**, 8 KB `.py`, 4 KB `.ipynb`, 3 KB `.md` | claim size (README: "8.13B+ archived records across 3,480+ markets") is ~800× the in-tree artifact |
| Keys | `POLYQUANT_INTERNAL_TOKEN` / `pq_sandbox_…` API key + email | our never-handle-keys rule bars it outright; the sample day is user-pull only |
| Monetisation | README §"Full 28+ Day Historical Backtest Pass ($129 one-time) or Live API ($199/mo)" + `#pricing` links | the funnel is explicit in the README |

## 3. What is real (and whether we need it)

The sample Parquet schema is sensible and the two ideas are worth a line each:

- **Forward-only ASOF markout** in `analyze_microstructure.py`: `ASOF LEFT JOIN … ON t.asset_id = b.asset_id AND
  b.ts_ms >= t.target_60s_ms` — matches the first book event at/after fill+horizon, never backward. Buckets by
  `time_to_resolution_s` (`<1h` final hour vs `>=1h` mid-life) with a `side` sign. The idea is a correct causal
  markout direction; the script merges snapshots' `mid` with trades' `price` as one reference timeline, which
  makes the two sources non-comparable inside one bucket.
- **Sequence/clock hygiene columns**: per-asset `seq`/`prev_seq`/`seq_gap`/`ts_reset`, `exchange_ts_ms` vs
  `receive_ts_ms` + `feed_lag_ms`, and L1 sizes stamped on each trade (to separate sweeps from top-of-book hits).
  We already record L2 in-house (`scripts/record-l2.ts` + `l2-retention.ts`) and hold a fill model in the Rust
  sidecar; the only thing the donor adds is the **seq-gap / resync** field convention, which is a one-line schema
  note, not an adoption.

## 4. Fit table vs roadmap

| Donor component | Ours | Verdict |
|---|---|---|
| Sample Parquet schema (seq-gap, recv ts, feed lag, TTR) | `record-l2.ts` / `l2-retention.ts`; `MarketSnapshot` | ⚪ concept only — seq-gap column convention |
| Forward-only ASOF markout helper | `bt-sim-replay` / horizon-margin replay scripts | ⚪ concept only; donor's own mixes mid and trade prints into one timeline |
| `sync_lake_client.py` (Bearer-token vendor sync) | our keyless Gamma/CLOB/Kalshi pulls | ❌ key-gated vendor client; never-handle-keys |
| 736 KB sample slices | — | ❌ 7 tiny samples; the 24 h day and 28-day pass are behind email/payment |
| `pip install polyquant-labs` / `polyquant-mcp` | — | ❌ out-of-tree product, not auditable here |

## 5. Caveats / risks

- The licence text is a truncated MIT (grant sentence only); do not rely on it for redistribution.
- `sync_lake_client.py` posts a Bearer token to a configurable base URL (default local) and verifies `sha256` on
  downloads — reasonable hygiene, but it still requires the vendor token.
- No fabricated market data observed in the tree (no claimed numbers are computable from the samples here); the
  unverifiable part is the headline record count and the paid archive itself.

## 6. Recommendation — DROP, no ask

Nothing to adopt, nothing to measure on our book. If the historical L2 archive were ever wanted, the free
`2026-12-23` sample day would have to be **pulled by the user** (`polyquant sandbox-key --email …`) and handed
over as a file — a standing "never-handle-keys" position, not an ask. The seq-gap / forward-ASOF notes are recorded
here only.

## Sources

- GitHub API: repo metadata + tree, `LICENSE` (237 B), `README.md`, `sync_lake_client.py`,
  `analyze_microstructure.py`, `notebooks/polymarket_passive_maker_backtest.ipynb`, commit log 2026-12-22..25
