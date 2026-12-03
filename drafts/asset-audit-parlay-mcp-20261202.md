# Asset audit — `parlay-run/parlay-mcp` (2026-12-02)

**Verdict: ❌ DROP.** A docs-and-config bundle (16 files, zero lines of implementation code) for a
**proprietary hosted** MCP service. MIT covers only the manifests/README; the Terms of Service forbid the
exact use we would put it to (trading automation, redistributable derived datasets), and the paid tier is
150 tool calls/month. There is nothing to vendor, nothing to reimplement, and the capability it advertises
is already built in-house.

---

## What it is

A connection/reference bundle for `https://mcp.parlay.run/mcp`, a read-only MCP server that searches and
compares prediction markets across Polymarket, Kalshi, Limitless (real money) and Manifold (sentiment,
mechanically excluded from the real-money tools). Six tools: `search_markets`, `market_brief`,
`discover_markets`, `compare_markets`, `scan_discrepancies`, `inspect_platform`. Its README states plainly:
*"it does not contain the MCP server implementation."*

Full git tree (verified off the API, not the README):

```
LICENSE 1,063 · README.md 6,746 · TERMS.md 8,693 · PRIVACY.md 6,640 · llms-install.md 5,118
GEMINI.md 1,944 · server.json 952 · .mcp.json 263 · .claude-plugin/plugin.json 252
gemini-extension.json 377 · glama.json 97 · .gitignore 8
commands/parlay/{arb,brief,trending}.toml (588 / 478 / 410)
docs/hero.png 142,257
```

Anatomy: ★6, forks 0, issues 0, created 2026-05-08, last push **today** (2026-12-02), 179 KB of which
142 KB is the README hero image. `tests=NO ci=NO lock=NO` — not a defect for a docs bundle, but it means
there is no code path in this repo that could ever be tested, run, or adopted.

Endpoint verified live from this host 2026-12-02 08:2x CST: `GET https://mcp.parlay.run/mcp` →
`HTTP 401 {"error":"invalid_token","error_description":"Missing or invalid access token"}`. Auth is
OAuth or a personal access token (`parlay_pat_…`) generated in a browser session.

## The licence split is the whole verdict

| Instrument | What it covers | Effect here |
|---|---|---|
| `LICENSE` (MIT, 1,063 B, "Copyright (c) 2026 Parlay") | repo contents only | no code to take; plain MIT, no NonCommercial carve-out |
| `TERMS.md` §10 | "The hosted Parlay service, server-side implementation, Parlay APIs, accounts, pricing, data products, brand assets, and **service outputs** are not licensed under MIT and remain proprietary" | the only valuable part is proprietary |
| `TERMS.md` §7 | forbids using Parlay "to facilitate gambling, **trading automation, order execution**"; forbids "resell, sublicense, redistribute, or **commercially repackage** Parlay access, API or MCP outputs, source-linked data, or **derived datasets** without written permission"; forbids "scrape, bulk download, cache for redistribution" | bars a CopyBot lane outright, including storing its outputs as corpus |
| `TERMS.md` §6 | source attribution must not be removed when redistributing outputs | any downstream use carries a branding obligation |

This is not a GPL-style "reimplement the concepts" situation — there is nothing to read. It is a **service
whose terms exclude our use case**, which makes it a harder stop than an unlicensed repo.

## Why it cannot be a lane input even ignoring the terms

- **Quota:** Free 15 tool calls/month; Pro $29/mo = **150 calls/month** (~5/day); Team 1,500/mo "coming
  soon". One `monitor:trades` cycle alone reads more venue state than that.
- **Credential:** requires a user-bound PAT secret. Not a trading key, but it is a hosted third-party
  credential and a hard dependency on a service that §12 says may change tools, quotas or shut down at
  any time — for a paper stack already carrying its own venue adapters.
- **Unauditable match quality:** every response carries `match confidence` (high/medium/low/
  not_applicable) from a matcher we cannot read, behind a proprietary service. Our Phase C work already
  established that false matches are the dominant failure mode on cross-venue reads (Kalshi/PM temperature
  ladders are offset by one degree by construction).

## Fit vs roadmap

| Component it offers | Card that asks for it | Verdict |
|---|---|---|
| `scan_discrepancies` — cross-venue price-gap feed | `phase-c` (Backlog, "Constraint-based cross-venue arb") | ⚪ **concept only, already covered** — `scripts/kalshi-slug-matcher.py` (full 22.7k-event cursor walk), `scripts/kalshi-contract-equivalence.py` (G1 event / G2 class / G3 strike gates), `scripts/kalshi-crossvenue-read.py` (fee + spread bar before anything is called an edge) are deeper and calibrated to our markets. No gap. |
| Unified per-response metadata (freshness, venues failed, liquidity status, risk flags) | none | ⚪ **concept** — same shape as our collector's `SOURCE FAILED` contract; nothing to add |
| `compare_markets` side-by-side settlement criteria | `kalshi-pair-settlement-rule-check` (Done) | ❌ nothing new |
| Search / brief / discovery / trending tools | none | ❌ duplicates the DeepSeek + local-LLM research layer, and is a paid hosted call |
| Any code, SDK, matcher, data model | — | ❌ **there is no code in this repo** |

## What we could reuse

Nothing executable. The one idea worth naming is the **`scan_discrepancies` command template**
(`commands/parlay/arb.toml`), which hard-codes the disclaimer list we already apply by rule: *observed
gaps are not guaranteed arbitrage; resolution criteria may differ across venues for ostensibly the same
event; fees and timing may eliminate the spread*. That is a prose template, not an asset.

## Cost, risk, recommendation

- **Cost to adopt:** $29/mo + a PAT secret + a ToS violation for any automated path. Engineering: n/a.
- **Risk:** terms breach (§7 trading-automation clause), silent matcher errors, quota exhaustion,
  provider shutdown, and a corpus we would later have to delete (§7 derived datasets).
- **Recommendation: drop, no card, no follow-up measurement.** If a cross-venue aggregator is ever wanted
  as a *data-breadth* dependency, the donor to audit is its backend **PMXT** (`pmxt-dev/pmxt`, MIT,
  ★2,232, last push 2026-09-30) — already triaged inside `drafts/ccxt-audit.md` as "younger/smaller, not
  an adoption candidate today". Nothing here changes that.

## Roadmap note applied

Appended to card `phase-c` (guard against a future build depending on a hosted aggregator):

> AUDIT INPUT (2026-12-02, drop; drafts/asset-audit-parlay-mcp-20261202.md): parlay-run/parlay-mcp is a
> docs-only bundle over a proprietary hosted MCP aggregator; MIT covers only the manifests (TERMS §10),
> §7 forbids trading-automation use and redistribution/derived datasets, and the paid tier is 150
> calls/month. Its scan_discrepancies/compare_markets map to THIS card, which kalshi-slug-matcher +
> kalshi-contract-equivalence + kalshi-crossvenue-read already cover deeper. Do not take Phase C inputs
> from a hosted aggregator.
