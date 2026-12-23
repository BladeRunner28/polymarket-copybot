# Asset audit — `prdai-archive/polymarket-rnd` (2026-12-23)

**Verdict: ❌ DROP — three independent disqualifiers.** The description sells a strategy that does not exist
in the tree, the app's only data source returned **HTTP 410 Gone** when probed today, and there is **no
licence file at all**. Nothing raised, nothing carded.

Surfaced by the 2026-12-23 08:42Z edge scan (`copybot-edge-scan`, 21d window, NEW #1 of 2).

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polymarket-rnd-20261223

---

## Metadata (off the API)

| field | value |
|---|---|
| created / pushed | 2026-12-23T05:57:30Z / **05:57:38Z — 8 seconds apart** (one commit, hours before the scan) |
| language / size | TypeScript / 133 KB |
| blobs | 48 (30 `.tsx`, 9 `.ts`, `package-lock.json` is 322 KB of that 427 KB) |
| licence | **`null` — no licence file → all rights reserved, copy nothing** |
| stars / forks / homepage | 0 / 0 / none |

## The description does not describe the code

Description: *"Detects and exploits YES/NO probability mispricing in Polymarket for risk-neutral
arbitrage"*. The tree is **a "Polymarket Finished-Bet Analyzer"** — a Next.js 15 + shadcn/ui dashboard that
replays *a tracked wallet's completed bets* against your bankroll, deployed to Cloudflare Workers
(`@opennextjs/cloudflare`, `wrangler.jsonc`).

Grep over every `.ts/.tsx/.md` for `arbitrage|mispric|risk-neutral|kelly|edge`: **zero code hits** — the
only matches are the words "edge runtime API route" in the README. There is no arbitrage detector, no
mispricing model, no YES/NO sum, no order placement. All 4.6 KB of logic is `lib/polymarket/analyze.ts`.

## Its only data source is dead — measured today

`lib/polymarket/client.ts` calls exactly two endpoints. Probed 2026-12-23 with a live wallet from our own
book (`0x03805a13a0b3e058f55f6c6af95389d4f431073d`):

- `GET https://data-api.polymarket.com/closed-positions?user=…` → **410**,
  `{"error":"Data API v1 has been retired","migration":"https://data-api.polymarket.com/v2/"}`.
  Same 410 for `/trades`, `/activity`, `/positions/closed`, `/v1/leaderboard` — the whole v1 surface.
- `GET https://gamma-api.polymarket.com/public-profile?address=…` → **200** (still alive).

So the app cannot produce a report today: its one historical feed is retired. (Our own book knew this
already — measured 2026-12-11, the adapter throws `AdapterError(410)` naming the retirement and
`scripts/c200-printthrough.py:579` refuses to start under `DATA_API_VERSION=v1`. **No Lane B work here**;
recorded instead as a standing rule: any donor whose data claim rests on data-api **v1** routes is dead on
arrival.)

## What the logic does, and why it is not a copyable replay even on live data

`analyze.ts` in one pass: filter closed positions to the date window → group rows by `conditionId`
(Σ `totalBought` = `totalIn`, Σ `realizedPnl`, `roiPct = realizedPnl / totalIn × 100`) → allocate your
capital by `weight_i = market.totalIn / Σ totalIn` → `copiedPnl = capital × weight_i × ROI_i` → cumulative
timeline by **close** timestamp, plus hit rate, streaks and peak-to-trough drawdown.

Four reasons this is a story, not a backtest — each one the reason our own C-200 lane does not do it this
way:

1. **The weights are known only after the fact.** Capital is split by how much the wallet *eventually* put
   into each market, and across markets that overlapped in time. A 20-market window silently assumes 20×
   the bankroll, or a foresight allocation. There is no open-position / capital-recycling model anywhere
   in the file.
2. **The ROI is the wallet's own**, including its entry and exit prices. A follower buys after the leader,
   at a worse price; the analyst's number has no fee, no slippage and no size constraint.
3. **Closed positions only** — the wallet's open losers are absent, so the population is survivorship-cut.
4. **A silent truncation.** `getAllClosedPositions` pages `sortDirection=ASC` up to `MAX_PAGES=25 × 200 =
   5,000` rows "rather than spinning forever" — a wallet with more history gets its **newest** rows dropped
   and the report says nothing about it.

One thing that cannot be settled now: whether `totalBought` is dollars or shares. If it is shares, then
`roiPct = realizedPnl / totalBought` is not a return at all. With v1 retired there is no way to check the
field's units, so this is recorded as unverifiable rather than asserted.

## Fit table

| item | verdict | card |
|---|---|---|
| YES/NO mispricing detector (the description) | ❌ does not exist in the tree | — |
| Wallet completed-bets replay with proportional allocation | ❌ concept already rejected by construction — post-hoc weights, no capital recycling, no fees, closed-only | `c200-maker-fill-assumption` / our C-200 replay path |
| max-drawdown / streak insights | ❌ trivial re-derivation, no new primitive | — |

## Honest caveats

- License `null` ⇒ **read-only, copy nothing**; the audit quotes prose and re-derives nothing.
- One commit, 0★, created 8 s before its push, three hours before the scan that surfaced it, and a
  description that names a strategy the code does not contain — that combination is the standard signature
  of an account farming repos for a feed, not a project.
- I did **not** run `npm install`/`next build`: pointless with a 410 data source, and the licence forbids
  reuse anyway.
