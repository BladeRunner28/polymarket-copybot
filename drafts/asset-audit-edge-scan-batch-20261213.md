# Repo audit — edge-scan batch 2026-12-12, plus the Kalshi maker

**Audited:** 2026-12-13 · **Source:** `copybot-edge-scan` (job `69f32469caf4`), candidates [5],[5],[3]
**Verdict: none of the three is usable. One is a security risk, one is empty, one does not exist.**

---

## 1. `420358249q-hub/axiomdesk-mcp` — DO NOT INSTALL

**15.6 KB · 9 files · Python · MIT · 0 stars · created 2026-12-12 (one day before the scan)**

Advertised as an "*Official* MCP server" for "AxiomDesk cross-market prediction & Deribit IV arbitrage
feed (HTTP 402 + BEP20/Polygon/Base)". Reading the code, it is a **thin `httpx` client** — 15.6 KB total,
no strategy logic, no computation. Every tool is a GET/POST to:

```
https://opponent-ntsc-guy-hiking.trycloudflare.com
```

Four problems, in ascending severity:

1. **Ephemeral infrastructure.** A `trycloudflare.com` quick-tunnel hostname, no domain, no company, no
   contact. That URL exists on borrowed time; anything built against it dies with it. "Official" is a
   claim, not a fact.
2. **Unauditable by construction.** The only thing in the repo is a transport shim. The "Deribit IV
   surface, Breeden–Litzenberger replication, NegRisk parity" claims execute on a remote box we cannot
   read. There is no way to distinguish a real model from a random-number generator with a price list.
3. **It exposes a payment tool.** `create_onchain_order` creates a **live on-chain stablecoin invoice**
   (BEP20 USDT/USDC, Polygon, Base). Installing this into Hermes hands a remote party a tool-call surface
   that can initiate crypto payment, reachable by any prompt-injection that can influence a tool call.
   The "10 free credits per IP per 24h" trial is a standard funnel step toward that.
4. **What it sells, I measured as dead.** Its two headline engines are cross-venue Polymarket↔Kalshi
   parity and NegRisk/bucket complete-set Dutch books. On 2026-12-11 I measured exactly those:
   `ask_yes + ask_no` **min 1.0010 / med 1.0070** across 77 live order-book-enabled markets — **0 of 77
   at or below parity**, and a fully-enumerated 5-bracket Fed basket summing to **Σ ask(YES) = 1.0220**, a
   **−2.20¢** basket. The product is a subscription to an edge I have already measured to be negative.

**Recommendation: do not install, do not add to MCP config, do not spend further time.** If it appears in
a future scan it is now auto-tagged `[PAYWALL]`.

## 2. `CodeX2124/Polymarket-Copy-Trading-bot` — zero code files

**27 files · 3,566 KB · language `None` · no license · 3 stars · created 2025-11-06**

Description: *"A production-focused copy trading system for Polymarket that lets users mirror trades from
selected leader accounts, manage risk, and visualize performance"* — then the phrase "Polymarket Copy
Trading" repeated **nine more times**. That is SEO padding, not documentation.

The tree contains **0 source files** — not one `.py`, `.ts`, `.js`, or `.sol`. The 3.5 MB is entirely
FontAwesome webfonts (`fa-solid-900.svg` 902 KB, `fa-brands-400.svg` 719 KB, `.eot/.ttf/.woff` variants)
and PNG screenshots (`Settings.PNG`, `Dashboard-activities.PNG`, `Dashboard-positions.PNG`,
`Target wallet.PNG`).

It is **screenshots of a product that does not exist in the repository.** There is nothing to read, port,
or learn from. This targets our exact niche, so it will keep appearing in searches for Polymarket copy
trading; the only correct response is to note it and move on.

## 3. `FeraTerra/polymarket-hyperliquid-whale-copy-alpha` — does not exist

- `GET /repos/FeraTerra/polymarket-hyperliquid-whale-copy-alpha` → **404 Not Found**
- `github.com/FeraTerra/...` → **HTTP 404**
- GitHub repo search for the exact name → **`total_count: 0`**

Deleted, renamed, or made private between the scan and this audit. A **phantom candidate**: the digest
reported a repo that has no addressable content.

## Cross-cutting: our niche is full of spam

Three candidates, three failures, in one 6-hour scan window: one crypto-payment funnel, one screenshot
shell, one dead link. A fourth (`dexorynlabs/polymarket-trading-bots`) turned up on re-run with the same
keyword-stuffing signature. The signal-to-noise on auto-discovery of "Polymarket copy trading" repos is
effectively zero right now.

**Scanner repaired** (Lane B, `scripts/pm-edge-scan.py`):
- Drops repos whose description is keyword-stuffed (a 10–60 char phrase repeated 3+ times).
- Drops repos with `language: None` — GitHub found no primary language, i.e. assets/docs only.
- Tags `[PAYWALL]` when the description mentions 402 / on-chain / BEP20 / USDT / invoice / checkout, rather
  than dropping it — a paywalled feed may still be worth a look, but not a deep dive.
- Deliberately does **not** filter on stars: the best repo audited so far (`kel-reid/Kalshi-Trading-Bot`)
  has 0 stars.
- Filtering is **visible** — the digest now reads `github=OK(-2 filtered)` and prints each drop to stderr,
  because a silent filter looks like a quiet week and hides candidate loss.

Verified: 5 synthetic classifier cases all pass; the real scanner run reports
`candidates=39 NEW=0 · github=OK(-2 filtered)` and caught two spam repos including one the digest had not
shown. Regression-guarded that the Kalshi bot and the almach repo still pass the filter.

---

## Recommendations, combined with the Kalshi maker

The Kalshi audit (`drafts/asset-audit-kalshi-mm-20261213.md`) stands: **adopt the math, not the code.**
Its verdict and these three are consistent — among four repos reviewed, exactly **one** contains a
transferable idea, and it is arithmetic rather than software.

**1. Port the spread floor into the Phase 1 maker path — this is the only live action item.**
`max(MIN_SPREAD, ceil(2·ceil(Fee(S)) + TargetEdge))`, with two corrections for our venue: drop Kalshi's
ceil-to-integer-cent (Polymarket bills a percentage), and drop the fee term entirely (Polymarket charges
the taker; our maker pays **zero**). The floor collapses to `MIN_SPREAD + target edge` — which makes
Phase 1 *easier* than the plan assumed. Raised as `rec-04115cb4435b`.

**2. Test the post-fill pause as a deterministic toxicity defence.**
A flat 12-second no-requote window after any fill, plus a 6¢-in-20s fast-market pull. Given fill-toxicity
came back underpowered (n=404; needs 800–6,200 labelled fills), a fixed pause is the only toxicity
intervention testable *today*, and it needs no labels to evaluate — just PnL per filled leg with and
without it.

**3. Do not chase copy-trading repos for code.** Everything in our niche is either a screenshot shell, a
keyword farm, or a paid feed selling an edge that measures negative. The transferable material is
microstructure math, and it is arriving from *market-maker* repos, not copy-trading ones. The scanner now
enforces this by dropping the obvious noise before it reaches a digest.

**4. Keep the Kalshi repo on a watch, not an install.** Trigger to revisit: if open issue **#77** ships
stage 2 (Polymarket CLOB *execution*), it becomes the most directly relevant repo we have found — a
working two-venue maker whose safeguard parameters we would otherwise keep re-deriving from losses.

**5. The one thing worth copying wholesale is the parameter set, not the code:** price collar 10–90¢,
pre-settlement liquidation 90 minutes out, expiration blackout when mid enters 15–85¢ near settlement,
fast-market pull on 6¢/20s, post-fill pause 12s. Cheap to adopt, expensive to learn.
