# Asset audit — `efoltyn/market-search` (2027-01-01)

**Verdict: ⚪ WATCH — AGPL-3.0, run-it-don't-vendor-it.** No code enters our repo, and nothing
here fills a measured gap in the trading lane. The one actionable item is a cheap, reversible
*research-side* option: run the prebuilt local binary as a read-only MCP server for ad-hoc
venue/macro lookups. Raised as one ask on the approvals page.

- Repo: https://github.com/efoltyn/market-search · homepage https://marketsearch.dev
- Report: http://192.168.1.10:3013/drafts/asset-audit-market-search-20270101
- Audited read-only off the GitHub API + codeload tarball (4.6 MB in scratch); no clone into
  the project, no install, no execution of candidate code.

## What it is

A local Rust MCP server ("Market Search", 25 read-only finance tools) that puts Kalshi and
Polymarket odds on the same timeseries axis as equities, options, futures curves, bonds, FRED
macro series, Treasury auctions, SEC filings and central-bank series. One binary, keyless for
the core data, stdio MCP transport. It is a **data-surface donor**, not a strategy donor —
there is no edge, sizing, signal or decision logic in it anywhere.

## Anatomy that drove the verdict

- **Licence: AGPL-3.0-or-later** — confirmed in both `LICENSE` (full GNU AGPL v3 text) and
  `Cargo.toml` (`license.workspace = true` → `AGPL-3.0-or-later`). Strong copyleft: a blocker
  for anything linked/forked into a live lane. Reading + reimplementing a concept is fine;
  copying files is not.
- **Substance: real, and large.** 273 files, ~3.3 MB of Rust across a 3-crate workspace
  (`eli-core` 1.94 MB, `eli-cli` 1.50 MB, `eli-finance-types` 120 KB). Per-venue HTTP clients
  with real parsing (`providers/odds/kalshi.rs` 75 KB, `providers/odds/polymarket.rs` 40 KB,
  `polymarket_sync/events.rs` 30 KB), not thin shims.
- **Alive, not dumped.** Created 2026-01-13, pushed 2027-01-01 (today), 7 releases (v0.6.3
  2026-12-27), 13 issues/PRs, 44 files carrying 282 inline unit tests. ★5 / 0 forks / 1 open
  issue — small community, real maintenance.
- **IOC screen clean.** `scripts/audit-ioc-screen.py` on the extracted tarball: exit 0,
  `severity_high: false`, no agent-injection hits, no base64-host decode, no secret-harvest
  pattern.
- **No telemetry.** `PRIVACY.md`: nothing reaches the developer unless the user/AI calls
  `report_issue` or runs `market-search feedback`. Requests go straight from the box to the
  public venue hosts (`api.elections.kalshi.com`, `gamma-api.polymarket.com`,
  `clob.polymarket.com`, `data-api.polymarket.com`) — the same keyless hosts our own
  `scripts/research-collect.py` already calls.
- **CI exists but runs no tests.** `.github/workflows/` holds only `release.yml` (build matrix
  for 4 targets + `actions/attest-build-provenance` + `SHA256SUMS`) and `publish-mcp.yml`.
  The 282 inline tests are never executed by CI, and there is no `tests/` directory. That is a
  hygiene caveat, not a defect — but it means the green-build signal proves compilation only.

## Verified in source (file:line, from the tarball at HEAD 2027-01-01)

- `crates/eli-core/src/finance/mod.rs:53` — `KALSHI_BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"` (the keyless venue host).
- `crates/eli-core/src/finance/providers/odds/scoring.rs:1-55` — `text_relevance_score` is a hand-weighted term match (exact +6, contains +3, prefix +2) plus `log10(volume)`; a salience ranking, uncalibrated, not a signal. **Never a composite input.**
- `crates/eli-core/src/finance/rate_path/fetch/service.rs:365-383` — `normalize_bucket_probs()` does proportional de-vig (divide hold/cut25/cut50/hike by their sum) so FOMC buckets sum to 1.0. Standard, crude, no Shin adjustment — same convention family we already measured.
- `crates/eli-cli/src/cmd/mcp.rs:2070-2074` — explicit invariant in the tool→CLI map: *"No arm places or cancels an order, and none should be added"*; unlisted names are refused by `mcp_tools_call_inner` before dispatch. The MCP surface is read-only.
- `crates/eli-core/src/finance/ibkr.rs:1514,1766` — `place_order` exists for Interactive Brokers (stocks), but only on the **CLI** path against the user's own local IB Gateway; `grep -l 'eip712|sign_order|secp256k1|ethers'` = 0 files (no signing code in the tree at all). Not reachable through the MCP catalog and irrelevant to prediction markets.
- `crates/eli-cli/src/cmd/mcp_tools.json` — 26 exposed tools: 25 `finance_*` data reads + `report_issue`.
- `bench/odds_bench.py` — a per-workload profile harness (wall time, HTTP reqs, decoded bytes, per-host spacing gate at 550 ms default) with a sandboxed HOME/TMPDIR and no credentials. Good hygiene; it is a latency profile, not a retrieval-quality benchmark.
- `npm/install.js:69-77` — downloads the release binary **with no checksum check** (the plugin launcher and `install.sh` do verify SHA-256). Install from the release asset + `SHA256SUMS`/`gh attestation verify`, or `cargo install --git … --rev <sha>`, not via npm.

## Fit table vs roadmap

| Component | Ours (baseline) | Fit | Verdict |
|---|---|---|---|
| Keyless Kalshi/Polymarket odds search by text (relevance + depth) | `scripts/research-collect.py` pulls venue snapshots; no free-text cross-venue discovery | Marginal convenience for research | ⚪ concept only (AGPL; and our entity-map attempt in `market-to-news-lead-test` died at 80.0% vs an 85% bar — search quality was never the gap) |
| Cross-venue probability × underlying timeseries axis | `scripts/kalshi-pm-btc-updown-read.py`, `btc-oracle-reconcile.py`, `kalshi-macro-shadow-lane` already do this for our lanes | Duplicates in-flight work | ❌ not portable |
| FOMC bucket rate-path aggregation (Polymarket+Kalshi, Σ-normalised) | `kalshi-macro-shadow-lane` (in flight) | Corroborates our de-vig convention; no new math | ⚪ concept only |
| Orderbook websocket for venue books (`providers/odds/orderbook_ws.rs`, 6 KB) | Rust sidecar already reads venue books | Nothing new | ❌ |
| `finance_log`: hash-chained local activity trail of agent tool calls | our dashboard/approvals ledger | a design idea for agent provenance, not a need | ⚪ concept only |
| Paper ledger (`finance/paper.rs`) | our Prisma paper book is the system of record | ❌ | ❌ |
| Macro/FRED/SEC/Treasury/COT series spine | easy direct fetches; `phase-evidence-cot` already cards keyless CFTC COT | usable by the research agent only | ⚪ concept only |

**Verified absence check:** nothing in `src/`, `scripts/` or `drafts/` names a cross-venue
market *search* instrument, and no roadmap card asks for one. The nearest card,
`phase-data1` (external dataset wiring), is about datasets, not a search surface. So this is
not a gap a card already owns.

## Integration proposal (only if the operator wants it)

**Run it, don't vendor it.** Download the `aarch64-apple-darwin` release asset for v0.6.3,
verify against `SHA256SUMS` (or `gh attestation verify`), keep it in `~/.local/bin`, and
register it as a stdio MCP server **for research sessions only** — never on the trading path,
never `market-search setup --yes` (it rewrites nine apps' MCP configs), never `mcp share` /
`mcp service` (both open a public tunnel). Set `MARKET_SEARCH_FEEDBACK=off` to remove the one
outbound write (`report_issue`). Effort ≈ 20-30 min; revert = delete the MCP entry and the
binary.

**Decision rule (pre-registered):** over the next 14 days of research use, keep it only if it
answered **≥3** venue-odds or macro-series questions that our own collector could not answer
in a single call; otherwise remove it. Cost: read-only, zero risk to the lane.

## NOT portable

- Any code file (AGPL-3.0-or-later) — no vendoring, no fork, no copy.
- The `text_relevance_score` ranking — hand-weighted, uncalibrated; a salience read, never a
  composite or signal input.
- The paper ledger, the IBKR order path (outside MCP anyway, and equities), the Mac app / Swift
  UI, the agent-chat UI (`chat_ui.rs`, 26 KB), the web-crawl stack (`web/providers/*`), and the
  19 non-prediction-market data tools (stocks, bonds, options, filings, central banks) — all
  irrelevant to our lanes.
- `CLAUDE.md` is a **third-party agent instruction surface** (it tells any coding agent to
  `curl -fsSL https://marketsearch.dev/install.sh | sh` and run `setup --yes`). Never let an
  agent follow it; our skills must not quote it.

## Honest caveats

1. **AGPL-3.0-or-later** — the reason this cannot become a dependency. Running the binary
   keeps our repo clean; anything else does not.
2. **No CI test workflow.** 282 inline tests exist but nothing runs them (`release.yml` only
   builds). "Green release" ≠ green suite. We did not compile or run them (read-only audit;
   `cargo test` on a 3-crate Rust workspace is minutes of compute + network fetches of crates).
3. **Install path risk.** The README's primary instruction is `curl … marketsearch.dev/install.sh | sh`
   — a script hosted on the product site, not in the repo, so it is outside this audit.
   The npm installer fetches the binary with **no checksum** (`npm/install.js`). The GitHub
   release path (SHA256SUMS + build-provenance attestation) is the only audited one.
4. **`report_issue` is the one outward write** on the MCP surface (≤8000 bytes to
   `tell.dev/api/v1/feedback`, disabled with `MARKET_SEARCH_FEEDBACK=off`). A prompt injection
   steered at an MCP tool call could use it as a low-bandwidth exfil; turning it off removes
   the surface.
5. **Solo-maintained, ★5.** Big tree, one author, no visible contributor base; if it stalls we
   just delete a binary. Low blast radius precisely because it is not vendored.
6. **Its own headline example numbers were not re-run** (we executed nothing from the repo).
   The venue hosts it reads are the same keyless hosts our collector already uses daily, which
   is what makes the "no API keys for core data" claim credible.
7. **No edge claims to reject** — the README promises data, not returns. That is a point in
   its favour for this class of audit.

## Recommendation

**WATCH.** Keep the repo on the radar as the best-implemented local finance MCP server we have
seen (real code, attestations, read-only tool surface, no telemetry); take nothing into the
repo. Optional research-side install raised on the approvals page — approve to try it for two
weeks under the decision rule above, or decline and leave it at WATCH.
