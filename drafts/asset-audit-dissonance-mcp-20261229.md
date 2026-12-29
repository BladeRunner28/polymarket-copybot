# Asset audit — dissonancefi/dissonance-mcp — 2026-12-29

**Verdict: DROP as a dependency (hosted spread service, their matching is server-side and unauditable) — but its
own published accuracy scoreboard is empty, which is the finding worth keeping.** MIT + real `LICENSE`, 26 files,
1,512 LOC of TypeScript, **2/2 tests pass**, created and pushed 2026-12-29T06:48Z (one commit), 0★, homepage
`dissonance.fi`. Candidate from `copybot-edge-scan` 2026-12-29T09:23Z.

## What it is

MCP server + CLI + `SKILL.md` for "Dissonance.fi cross-venue prediction-market spreads, 11-venue coverage, and
fee-adjusted arbitrage math". `src/server.ts` 206, `src/tools.ts` 241, `src/client.ts`, `src/arb.ts` (the only
local computation). **IOC screen: clean (exit 0).**

**Tests:** `node --test test/mcp.test.mjs` → **2 pass** after `npm ci` (the first run failed with
`Cannot find package '@modelcontextprotocol/sdk'` — that was the missing dependency in my shallow clone, not a
defect; re-run after install is green, and the integration test exercises the live public tools in 5.5 s).

## The local fee math is right, and it is the third donor to state the order-level ceiling

```ts
// src/arb.ts:53-60
const rate = orderType === "maker" ? 0.0175 : 0.07;
const rawUsd = rate * contracts * price * (1 - price);
return Math.ceil(rawUsd * 100 - 1e-12) / 100;   // ceil on the WHOLE ORDER
```

That is the venue law we model plus the ceiling **our `fee.ts` does not implement** (measured consequence on our
clip in the batch note). Polymarket's side is `polymarketFeeBps` with **default 0** — an optimistic assumption
presented as an input, not a defect. It computes both directions (Kalshi YES + Poly NO, and the mirror) and
requires the caller to supply both prices, so the *matching* question — the one that decides whether a cross-venue
spread is real — is left outside the tool.

## The finding: their published validation has scored zero links

Everything else is a `GET` to `https://dissonance.fi` (public, key-gated above the free tier). I read their own
public telemetry:

- `/api/v1/public/stats` → **3,769,834 matches** across 11 venues, 64,163 Polymarket + 62,097 Kalshi active
  markets. Sounds enormous.
- `/api/v1/map/coverage` → **mapped (quotable) markets: Polymarket 3,566 of 64,163 (5.6 %), Kalshi 592 of 62,097
  (0.95 %)**, predict.fun 1,618/10,045, pascal 1,315/6,455, opinion 349, polymarket_us 296, limitless 271,
  sx_network 92, predictit 40, prophetx 6, hyperliquid 3 → **8,101 mapped in total**. The "11-venue, 3.8M match"
  headline is ~8.1k quotable pairs.
- `/api/v1/map/accuracy` (their own verdict on their own links) → `{"n_links":0, "n_events":0, "n_yes_events":0,
  "agree":0, "disagree":0, "void_mismatch":0, "unscorable":0, "rate":null, "interval":null}` as of
  2026-12-29T10:12Z. **Zero settled links have ever been scored.** The definitions block says the score is over
  "links that both venues have settled … on the version of the link that was active when the first leg closed" —
  and it is empty.
- `/api/v1/map/coverage` also volunteers a real gap: *"Trades stored before 2026-12-24 are incomplete: about 43 %
  of fills were lost when several fills shared one transaction. They cannot be recovered from our data."*
- `/api/v1/public/signals/latest?limit=3` → `items: []`, `min_edge: 0.01`, `last_qualifying: {net_edge:
  0.01873587, published_at: 2026-12-29T02:05:33Z}` — one qualifying 1.87 % signal in the ~8 h before I looked.

So: a vendor whose product is cross-venue equivalence, publishing an accuracy scoreboard with **n=0** — the same
shape as the other hosted donors, except this one tells you its own n. Our four attempts at cross-venue pairs all
produced non-equivalent propositions (three pairs in the matching-guards card), so an empty scoreboard is not
evidence of quality.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `calculateArbEdge` (Kalshi taker/maker with **order-level ceil**, both directions, bps slippage) | `src/lib/fee.ts` (no ceiling term) | ⚪ same family; the ceiling is the missing term — **fourth independent donor to state it** (see `bt-fee-maker-calibration`) |
| `/map/accuracy` empty · `/map/coverage` 8,101 of ~2M | our own probes + `cross-venue-matching-guards` | ❌ nothing to adopt; the number is the finding |
| MCP/CLI packaging + `SKILL.md` | 6 MCP servers registered | ❌ surface, not signal |
| Hosted signals/`/api/v1/opportunities` | keyless probes + our books | ❌ server-side matching, unauditable above the free tier |

**No approval ask** (nothing adoptable; the fee-ceiling note is already covered by the approved-but-unapplied
`rec-30732f35195a` fee-provenance lane and the `bt-fee-maker-calibration` card).

## Sources

- Clone `/tmp/audit_20261230b/dissonance-mcp` (26 files, HEAD `5111706`); `src/arb.ts` read in full
- `npm ci` + `node --test test/mcp.test.mjs` → 2 passed
- Live public endpoints read 2026-12-29T10:12–10:13Z: `/api/v1/public/stats`, `/api/v1/map/coverage`,
  `/api/v1/map/accuracy`, `/api/v1/public/signals/latest` (403 without a UA header; needs `-A`)
- IOC screen: exit 0
