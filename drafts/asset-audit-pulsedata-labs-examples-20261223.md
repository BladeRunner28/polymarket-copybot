# Asset audit — `akadiev12/pulsedata-labs-examples` (2026-12-23)

**Verdict: ❌ DROP — a metered-API funnel, not a donor.** 19 files / 65 KB, and every line of it is a thin
client for **paid Apify actors** and **RapidAPI plans**. The arbitrage "logic" runs on the vendor's box and
cannot be read, the repo's own code contains no fee, depth or size model, and the one premise it sells —
cross-venue divergence ≥ 5% — is the class this project has already measured dead. Nothing raised.

Surfaced by the 2026-12-23 08:42Z edge scan (NEW #2 of 2).

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-pulsedata-labs-examples-20261223

---

## Metadata (off the API)

| field | value |
|---|---|
| created / pushed | 2026-12-21T04:05:50Z / 2026-12-23T05:52:19Z (2 days old) |
| homepage | **`https://apify.com/eduardofcp`** — the seller's marketplace page |
| licence | MIT (genuine `LICENSE` + a second one under `mcp-server/`) |
| language / size | JavaScript / 33 KB reported (65 KB of files) |
| topics | apify, n8n, automation, polymarket, kalshi, grants-gov, sports-odds, anvisa |
| stars / forks | 0 / 0 |

## What the repo actually contains

The README is a **product table**: five "pay-per-event" Apify actors (prediction markets, sports odds, US
federal grants, ANVISA Brazil medicines, SEC Form D) plus RapidAPI monthly plans, a badge row linking to
both storefronts, and a one-line cURL quickstart that posts to
`api.apify.com/v2/acts/eduardofcp~prediction-markets-intel/run-sync-get-dataset-items?token=$APIFY_TOKEN`.
`SKILL.md` (4.4 KB) is the same pitch written for AI agents.

Everything in the tree is a transport shim:

- `examples/prediction_markets_arbitrage.py` (2.2 KB) — `urllib` POST to the Apify actor with
  `{"platforms":["polymarket","kalshi","manifold"], "detectArbitrage": true, "minDivergencePct": 5.0}`, or
  the same thing as a RapidAPI `GET`. It prints the first 3 records. **No strategy code.**
- `examples/` — four more scripts of the same shape (sports odds, grants, ANVISA, SEC Form D).
- `mcp-server/src/index.js` (8.9 KB) — `callApifyActor()` + five tool definitions; `server.json` marks
  `APIFY_TOKEN` as `isSecret: true`. Every advertised capability executes on the vendor's side.
- `n8n-templates/*.json` — three workflow templates. The only arithmetic in the whole repo is one
  `n8n-nodes-base.code` node, "Filter & Score Divergences" (1,879 chars):

  ```js
  divergences.filter(d => Number(d.spread_pct||0) >= minSpread && Number(d.liquidity||0) >= minLiq)
  ```

  plus a `signal_key` built from `buy_yes_platform|sell_yes_platform|title.slice(0,90)` for dedupe.

Grep across all `.py/.js/.mjs/.json` for `fee|depth|liquidity|private_key|wallet`: **no fee model, no depth
or size check, no key handling** anywhere (the only hits are the prose blurb inside the n8n sticky note).
`spread_pct`, `similarity_score`, `yes_probability` and `counterpart_yes_probability` all arrive
pre-computed from the paid actor.

## Where the risk is, and what the repo admits

- **It sells a cross-venue divergence signal computed by an unreadable matcher.** `similarity_score` is the
  match axis — exactly the surface that fabricated edges in our own cross-venue work (a compound
  "…**and**…" question paired with a single-condition market pays 0 in one branch; our Kalshi×Polymarket BTC
  gate failed on the same class). Nothing in the repo lets a reader audit how a pair was matched.
- **The repo knows this and delegates the check to an LLM.** The template's `AI Arbitrage Risk Analyst`
  node is prompted to inspect both titles for "hidden resolution-criteria mismatch risk" and returns
  `conviction` + `resolution_mismatch_risk` (HIGH/MEDIUM/LOW). A hard gate we implement in code is here a
  prompt; the fallback when the model returns nothing is `{conviction: 'MEDIUM', risk: 'UNKNOWN'}` — i.e. an
  unparseable answer still alerts.
- **Manifold is in the platform list.** One of the three venues is play-money, so a "divergence" there is
  not an arbitrage at all.
- **Liquidity is a number the vendor supplies** (`d.liquidity`) and is compared to a threshold; there is no
  depth-at-price check, so a 5% "spread" on $50 of book passes.

## Tests, CI and licence

- One workflow, both legs green on the last three runs (2026-12-23T05:52Z): `python -m py_compile
  examples/*.py` and `npm test` in `mcp-server` (a JSON-RPC smoke test). Real, and trivial — it proves the
  examples are syntactically valid and the transport answers, nothing about the signal.
- MIT is genuine (the licence file exists at the root and under `mcp-server/`), so the *repo* is
  borrowable — there is simply nothing in it worth borrowing.

## Fit table

| item | verdict | card |
|---|---|---|
| Cross-venue divergence scanner (Polymarket/Kalshi/Manifold) | ❌ remote + unreadable matcher; premise measured dead | `kalshi-pm-btc-pair-prereg` (GATE FAIL), `btx*` lanes parked |
| n8n alert plumbing (sheet dedupe → Telegram/Slack) | ❌ we have alerting; a Google-Sheet dedupe keyed on a title prefix is weaker than our own journals | — |
| MCP server for a paid data vendor | ❌ a tool-surface grant with no local logic; requires a paid token | — |
| Fee / depth / resolution handling | ❌ absent from the repo; the one such check is an LLM prompt | — |

## Honest caveats

- I did not run the examples or the MCP server: every path requires a paid `APIFY_TOKEN`, and the vendor's
  actor is the only thing that would produce data. The audit reads the repo and the vendor's README.
- Pricing was not evaluated beyond what the README states (pay-per-event actors, monthly RapidAPI plans) —
  it is irrelevant once the signal itself is unmeasurable.
- Worth a one-line addition to the edge-scan filter rather than a card: this is the `[PAYWALL]` class the
  scan notes already describe — a 2-day-old repo whose homepage is a marketplace storefront, README a
  product table, and code a thin client. Tag it, do not audit it.
