# Deep dive — `0xalmach/polymarket-arbitrage-trading-strategy`

**Date:** 2026-12-11 · **Trigger:** `copybot-edge-scan` NEW=1 (candidate #7) · **Verdict: ⚪ WATCH — no adoption; one narrow cross-check worth taking**

---

## 1. Provenance: real code, but a lead-generation funnel around it

Not the dropper cluster. Evidence it is genuine engineering:

- **The fee law is correct and identical to ours.** `src/fees.rs` implements
  Polymarket `fee = C · feeRate · p · (1−p)` with makers paying nothing and rates 0.05
  (sports/finance/elections/BTC-5m) / 0.01 (most) / 0 (geopolitics), and Kalshi
  `ceil_cent(0.07 · C · P · (1−P))` rounded per order. A content farm does not get the
  probability-weighted curve right, and it matches our `src/lib/fee.ts` and our own measured
  0.05/0.01 split exactly.
- **Real CI:** `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`
  on ubuntu/windows/macos, plus `cargo run --release` producing a demo report.
- 26 Rust files / 79 KB, MIT, 5 unit-tested strategies (`market_maker`, `negrisk`, `dutch_book`,
  `cross_venue`, `fair_value`), plus `basket.rs`, `book.rs`, `fees.rs`, `math.rs`.

What it is *for*, though:

| signal | reading |
|---|---|
| homepage | `https://t.me/almachquant` — a Telegram channel |
| size | 11.2 MB, of which **10.4 MB is `assets/demo.mp4`** + 953 KB GIF + 154 KB poster |
| audience | 0 stars, 0 forks, 0 watchers, 0 followers, 0 following, 2 public repos |
| owner | acct created 2019-08-17, bio "Quantitative Trader & Software Engineer", **claims company `@Polymarket`** |
| activity | pushed 2026-12-11 14:54Z — 26 min before our scan caught it |
| topics | `polymarket-arbitrage-bot`, `polymarket-trading-bot`, `polymarket-trading-strategy` (SEO) |

So: **a credible technical artifact built as the proof-of-competence for a paid Telegram/quant
funnel.** The claimed `@Polymarket` affiliation is **unverified** — `polymarket.com/@almach`
returns 200, but that is an SPA route that 200s on any handle, and the gamma profile API
requires auth (401). Do not treat the affiliation as established.

## 2. Strategies measured against OUR data, not its README

### Strategy 1 — binary Dutch book (complete set). **DEAD on live data.**

The premise is sound: YES+NO = a risk-free $1 (or merge via CTF `mergePositions`), so
`ask_yes + ask_no < 1` is free money. Measured by me on **77 live, order-book-enabled binary
markets** (top 100 by 24 h volume, both token books pulled from the CLOB):

| statistic | ask_yes + ask_no | bid_yes + bid_no |
|---|---|---|
| min | **1.0010** | 0.9150 |
| median | 1.0070 | 0.9930 |
| mean | 1.0084 | — |
| max | 1.0850 | **0.9990** |
| **count < 1.00 (buy-side arb)** | **0 / 77** | — |
| **count > 1.00 (mint-side arb)** | — | **0 / 77** |

The book is priced to the half-cent: asks never sum below 1.0010, bids never above 0.9990.
**There is no complete-set arbitrage on the most liquid live markets.** The floor is 0.1c above
parity and any fee at all (0.01-rate two-leg at p=0.5 ≈ 0.5c) puts it firmly negative. 23 further
markets returned **empty asks** — no book, therefore not executable at any price.

### Strategy 2 — NegRisk multi-outcome. **Negative where measured; and its naive form emits fake edges.**

The repo's argument is real (many thin books accumulate independent half-spreads, so Σ drifts
from 1). Complete Basket tested — **Fed Decision in January, 5 brackets, $1.72M/24h**:

| bracket | bestAsk | spread |
|---|---|---|
| 50+ bps decrease | 0.008 | 0.001 |
| 25 bps decrease | 0.009 | 0.002 |
| No change | 0.250 | 0.010 |
| 25 bps increase | 0.740 | 0.010 |
| 50+ bps increase | 0.015 | 0.001 |
| **Σ ask(YES)** | **1.0220** | **edge −2.20c/basket** |

Overround runs **against** us by 2.2c before fees.

**The methodology trap, demonstrated on my own first pass:** summing only the outcomes a
volume-ordered sample happens to contain produced "edges" of **+21.6c, +63.9c and +97.8c** on
three events. All three were **partial baskets** (3 of 5, 3 of many). A partial basket is not a
complete set — the unseen outcomes hold the missing probability mass. `negrisk.rs` warns about
this in prose ("every outcome adds its own half-spread and its own stale quote") but `scan()`
**sums whatever books it is handed with no completeness check and no freshness/timestamp gate**.
That is precisely the failure mode our own external work already recorded (apparent 78c gaps are
stale-quote artifacts under a freshness gate). As written the scanner is a false-positive
generator; against us it would have produced three "opportunities" that do not exist.

### Strategy 5 — Avellaneda–Stoikov market making. **The one genuinely valuable artifact.**

Correct and complete: reservation price `r = m − q·γ·σ²·τ`, optimal total spread
`δ = γσ²τ + (2/γ)·ln(1 + γ/k)`, snapped to tick, clamped to `[tick, 1−tick]`, inventory skew,
hard inventory cap pulling the breaching side, and quotes kept inside the reward band.

It implements **Polymarket's published reward score** properly:
`S(v,s) = ((v−s)/v)² · b`, `Q_one = Σ S·bid_size`, `Q_two = Σ S·ask_size`,
`Q_min = max(min(Q_one,Q_two), max(Q_one/c, Q_two/c))` when mid ∈ [0.10, 0.90], else two-sided
`min(Q_one,Q_two)`, with `c = 3.0`, band 3c.

**But its blind spot is the exact thing that killed our rewards pilot.** Keyword census of the
file: `inventory` ×20, `skew` ×4, `adverse` ×1, and **`toxic` ×0, `pickoff` ×0, `fill_prob` ×0,
`informed` ×0, `stale` ×0**. A–S assumes fill arrivals are an uninformed Poisson process
(`A·e^(−k·distance)`) — wrong exactly around information events. Our live pilot died on
event-reveal pickoff (5 information lumps hitting 5 markets inside 48 h; one 50-share NO fill went
−$11.75). This implementation would have made the same trades.

### Strategies 3 & 4 — cross-venue and fair value. Weakest of the five for us.

Cross-venue needs a Kalshi side that we measured as parity-infeasible (no keyless wallet data),
and `fair_value` is outcome prediction, where our own measurement leaves **+0.005 AUC** of
headroom over price — the target is saturated.

## 3. What is actually worth taking

**One thing: the reward-score formula, as a check on our own model — not as code.**

Our rewards pilot's realised payout ran **0.70× modeled** two days running (0.696, 0.698). We
never established whether that gap was the venue underpaying or **our own formula being wrong**.
`market_maker.rs`'s `Q_min` two-sided discount and the mid ∈ [0.10,0.90] condition are a
second, independent implementation of the published rule. Recomputing our pilot's 27 markets under
their scoring and comparing to the 0.70× would tell us which it was. That is ~1 h, read-only,
and it decides whether the rewards family is closed for the reason we think.

**What not to take:** the Rust code (we have no Rust lane and no need), the arb scanners (measured
dead/negative above), or the strategies as strategies.

## 4. Recommendation

**WATCH, no adoption.** It is honest code wrapped around a marketing funnel, and its two
arbitrage strategies are refuted on live data by direct measurement. Log the single cross-check
above as a Lane R read if the rewards family is ever reopened; otherwise it changes nothing.

**Refutation:** if a completeness-and-freshness-gated NegRisk scan over a wider event population
finds Σ ask(YES) < 1 − fees on fully-enumerated baskets with ≥2 independent quotes deep, then
Strategy 2 is live and this verdict is wrong. My measurement covers one complete basket, which is
enough to refute the *naive* form but not the whole family.
