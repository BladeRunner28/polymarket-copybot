# Reward-formula cross-check — was the 0.70× our arithmetic?

**Date:** 2026-12-11 · **Trigger:** the one live question attached to `0xalmach/polymarket-arbitrage-trading-strategy`
**Verdict: NO — the formula is correct and independently validated. The 0.70× is a sparse-book
midpoint artifact, not a modelling error and not a venue underpay. The rewards family stays CLOSED,
for a sharper reason than we had.**

---

## 0. Correction to our own record first

We have been describing 0.696 / 0.698 as **our** pilot. It is not ours. It is the external study
`tlafargue/polymarket-research`, `studies/2026-07-09-rewards-pilot-live.md`, executed from *their*
separate private pilot repo (5 markets, $190 capital, min-size, ~40 h). We have never run a live
rewards position. Any reasoning that treats 0.70× as our own measurement is mis-attributed.

## 1. Three implementations, one formula

| term | Polymarket docs (authoritative) | almach repo | external study |
|---|---|---|---|
| order score | `S(v,s) = ((v−s)/v)² · b` | identical | `S = ((v−s)/v)²` |
| side totals | `Q_one = Σ S·BidSize`, `Q_two = Σ S·AskSize` | identical | "average-of-sides othersQ" |
| two-sided boost | `Q_min = max(min(Q_one,Q_two), max(Q_one/c, Q_two/c))` if mid ∈ [0.10, 0.90] | **identical** | — |
| outside the band | `min(Q_one,Q_two)` (two-sided only) | identical | — |
| scaling `c` | 3.0 on all markets | 3.0 | — |
| quote size used | — | `order_size: 100` (one min-size lot) | `myQ = 0.25·ms` |
| in-game `b` | present | present (`b: 1.0`) | suspected `b < 1` in sparse books |

`src/strategies/market_maker.rs` is a **faithful implementation of the published rule** — including
the `c = 3.0` single-sided discount, the `[0.10, 0.90]` midpoint band, tick snapping, and the
`[tick, 1−tick]` clamp. `RewardParams` defaults (3c band, min_size 100, c 3.0) match the venue.

So the repo does **not** expose an error in our/their formula. It confirms it.

## 2. The study's own per-market numbers already disprove the "venue underpays" reading

Payout calibration, day 1 (their measurement):

| market | modeled | realized | ratio | book character |
|---|---|---|---|---|
| Glean | $2.283 | $1.668 | 0.73 | sparse |
| Heart Attack | $0.828 | $0.483 | 0.58 | sparse |
| Databricks | $0.441 | $0.213 | **0.48** | sparse |
| Padres | $0.241 | $0.237 | **0.98** | tight, competed (5–8% share) |
| Ken Martin | $0.173 | $0.158 | **0.91** | tight, competed |
| **day 1 total** | **$3.97** | **$2.76** | **0.696** | |
| **day 2 total** | **$6.48** | **$4.53** | **0.698** | |

The ratio is **monotone in book tightness**. On tight, competed books the formula is essentially
exact (0.98, 0.91, and 1.06 on day 2). The shortfall concentrates on **sparse books** (0.48–0.73),
which the study attributes to Polymarket's sampled/dust-adjusted midpoint disagreeing with a
book-derived mid exactly where the 07-04 study predicted, and/or `b < 1`.

**Therefore 0.70× is not a calibration constant to apply everywhere — it is the sparse-book case.**
Applying a blanket 0.70× to a modelled book over-penalises tight markets by ~30%, and a rewards
model built on tight books should use ~0.95×.

Also settled by that study and relevant to any re-open: the **$1 minimum is not per-market** (it is
account-level at worst — every market paid every day including sub-$1 amounts), so per-market dust
zeroing is too pessimistic and was not the mechanism.

## 3. Why the family stays closed — unchanged, but now precisely located

Closing was **never** about the payout ratio. At min-size the income is large relative to capital:
$2.76/day realized on $190 = **1.45%/day**. The strategy died on **adverse selection**:

- 7 fills from 5 information events over ~40 h: **−$18.33 marked** against **+$7.52 realized rewards**.
- One fill dominates: Databricks, 50 sh NO @0.72, sweep + 15c gap (0.26 → 0.41), **−$11.75**.

That is toxicity — the exact thing `market_maker.rs` does not model (`toxic ×0`, `pickoff ×0`,
`informed ×0`, `fill_prob ×0` in that file) and the exact target of Phase 2 of the two-$1,500 plan.
So the repo cannot rescue the family: it has the quoting half we can write ourselves and lacks the
half that decides the outcome.

## 4. What changes as a result

- **Verdict on the repo: unchanged (WATCH, no adoption).** The one live question attached to it is
  now answered, and the answer did not depend on vendoring its code — it needed one formula, which
  is a faithful copy of the public docs.
- **Rewards stays closed.** Reason refined from "the venue pays 0.70× of model" to "payouts are
  near-exact on tight books; the family dies on fill toxicity, which nothing in our stack models".
- **If rewards ever reopens**, the calibration is **~0.95× on tight/competed books, 0.70× on sparse
  books**, and the $1 floor can be ignored at the per-market level.
- **No new ask.** This is a Lane R finding; it closes a question rather than opening one.

**Refutation:** if a live re-run on tight books (share ≥5%, mid away from 0.10/0.90 edges) returns a
realized/modelled ratio below 0.85, the formula is wrong after all and this note is wrong. The
study's n is 5 markets over 2 days — enough to locate the shortfall on sparse books, not enough to
pin its size.
