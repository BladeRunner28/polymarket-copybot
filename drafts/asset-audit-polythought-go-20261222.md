# Re-audit — `lein3000zzz/polythought-go` (2026-12-22)

**Verdict: ⚪ ONE concept worth an ask — a queue-position, size-capped MAKER fill rule, re-derived (the
donor's licence bars every other route). The 2026-11-09 taker-arm FAIL stands unchanged: their taker fill
model is byte-identical since the audit.**

Standing audits this re-audit answers to: `drafts/asset-audit-polythought-go-20261029.md` and
`drafts/polythought-go-taker-fill-20261109.md` (card `polythought-go-taker-fill`, FAIL).
Why today: the 04:33Z scan surfaced `mergekhanconcentrate/vqyvvj`, which is this repo plus one file —
tree diff at HEAD: **1,861 shared paths, clone-only = `SIGNALS.md`, upstream-only = the three
`.github/workflows/*.yml` CI files** (stripped). The clone's `SIGNALS.md` is two lines:
`# 📡 free trading signals — daily picks` → `https://194-242-56-10.sslip.io/m/gh` — the same seeding host
as the 2026-12-21 pair.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polythought-go-20261222

---

## What moved on their side (2026-10-29 → 2026-12-22)

- **149 commits** in the API window (≈145 genuinely post-audit; 64 of the 149 are merges), **bursty**:
  nothing between 10-30 and 11-23 (the 11-09 FAIL landed in a dead window), then 11-24, 12-11 and 12-12.
  1,728 → 1,864 tracked files; 324 → 399 `_test.go` files; 19★, last push 2026-12-12T20:06Z.
- **Licence, read not inferred**: `LICENSE` is **PolyForm Noncommercial 1.0.0** with a
  `Required Notice: Copyright 2026 Vladislav Severov aka lein3000zzz` line — verified at source today.
  It is **purpose-scoped, not obligation-triggered**: noncommercial purpose only, with no
  attribution-in-orders clause and no production-use trigger to satisfy. Trading for profit is commercial
  use, so **neither vendoring the code nor the "run theirs, read its output" fallback is available** —
  only re-deriving the arithmetic. GitHub's `NOASSERTION` is classifier failure on the notice line.
- **Taker model unchanged** — `internal/core/services/trading/paper.go` differs from the audited blob by
  exactly one hunk (an exported `TakerFee` wrapper so their new backtest package charges the same fee);
  `fee()` and `fill()` are byte-identical. The 477-leg book-walk instrument therefore still describes
  their code, and the 11-09 FAIL cannot read differently.
- **New: a maker fill model** in the live paper path (`internal/core/services/trading/paperwatch.go`,
  commits `c7685faa17` + `0015572083`, 2026-12-11) — see below. This is the one finding.
- **New: a backtest engine** (`internal/core/services/backtests`, ~5.7k non-test + 4.3k test LOC, 12-12)
  with a three-tier fill model (real trades within a window → their own recorded top-of-book → assumed
  spread) and honesty flags (`assumedFill`, `recordedFill`, `noTrades`, `queue`, `lookahead`,
  `copySizing`). Two things to record: their **tier (a) fills a marketable order at the printed trade's
  price rather than the ask it would have crossed — optimistic for takers**, so it must never be used to
  re-open the closed taker arm; and their quote recorder is *weaker* than ours (top-of-book, ≤1 row per
  token per minute, only tokens in use — against our `data/l2` top-25 at 5 s), which means any
  donor-faithful reimplementation on our data is strictly better than anything they can measure.
- **New data services**: a trade archive that pages a market's public past trades from
  `data-api.polymarket.com/v2/trades?condition=<conditionId>` — **keyless, no credentials in the client
  signature** — and a dataset store with **as-of reads** (`NewestBefore`/`LatestBefore`). Both are ideas
  we already hold in `bt-data-capture` / `bt-hist-archive-pull` / `ml-feed-*` as-of storage.

## The one keeper — the maker queue rule (verified at source)

`paperwatch.go` + `queue_test.go` (read directly, not from their prose):

- A resting paper order records **`QueueAhead`** at placement: the shares sitting at its own price. The
  test pins **30 ahead** behind a 30-share bid at 0.40, and **0** at an empty 0.45 level ("first in the
  queue"); a FAK never rests.
- Fills then come from the **live trade feed**: a trade **at** its price consumes what is ahead first and
  fills only what it traded **beyond** that, capped by the print's size; a trade **through** its price
  clears the level and fills outright. The pinned case: bid 10 @ 0.40 with 10 ahead → a 20-share sell at
  0.40 sets ahead 10 → a 15-share sell fills **5** of the 10 → a 3-share trade fills 3 more → order reason
  `rests on the book at 0.4, 8 of 10 shares filled`, **maker fee 0**, fill price 0.4.
- A book level shrinking below `Ahead` only cuts `Ahead` after a **2 s settle**, explicitly because
  Polymarket pushes a fill's new level size slightly before the trade that caused it.
- Trades on the sibling outcome are mapped onto our outcome by inverting price and taker side.

**Why this is ours to build and not theirs to hand over**: our own `src/lib/c200-fill-resolution.ts:28-32`
states the gap in words — *"a best ask at our level means a SELLER was willing at our price — it is
evidence the level was reachable, not a fill: **it ignores queue position and ignores size** (a resting
bid is swept only up to the printed size)"*. Nothing in `src/` or `scripts/` implements queue position
today; the gap is named in the `c200-maker-fill-assumption` card note and **no card asks for the rule**.
Inputs are all ours: `data/l2` top-25 at 5 s is finer than their recorder, and the public tape at
`data-api.polymarket.com/v2/trades` is keyless by conditionId.

## Fit against our roadmap

| Donor item | Verdict | Card |
|---|---|---|
| Queue-position + size-capped maker fill rule | ⚪ **concept → ask raised** (maker arm only) | `c200-maker-fill-assumption` (names the gap), `ml-u1-conditional-fill-model` (statistical alternative); **no card asks for the rule** |
| 2 s level-settle anti-double-count guard | ⚪ same ask, as a rule detail | as above |
| Three-tier backtest fills with honesty flags | ⚪ concept, partially ours | `bt-sim-replay`, `bt-engine-design` |
| Trade archive by conditionId (keyless) | ❌ already ours, larger | `bt-hist-archive-pull` (Polymarket-v1, 1.2B fills), `bt-data-capture` |
| As-of dataset reads | ⚪ concept, already represented | `ml-feed-*`, `ml-dataset-nightly-refresh` |
| Quote-liveness ("older than 65 min = not recording") | ⚪ record only, no card | `l2-recorder-supervision` |
| Their taker fill model | ❌ **unchanged; the 11-09 FAIL stands** | `polythought-go-taker-fill` |
| Everything else (workflow canvas, AI agents, MCP, Go service stack) | ❌ not portable | — |

## Honest caveats

- Licence: PolyForm Noncommercial → **concepts only, nothing copied**. Any reimplementation needs its own
  tests; the ask says so.
- No `go build`, no `go test` here: every code claim is read from source and from their own pinned unit
  tests, not from execution.
- Their `levelSettle = 2 s` and the "size push precedes the trade" premise are asserted by them, not
  verified against live Polymarket message ordering our tape would show.
- The queue rule belongs to the **maker** arm. It touches no rule, size or booked figure, and is not a
  Lane-A/B trade-path change.
