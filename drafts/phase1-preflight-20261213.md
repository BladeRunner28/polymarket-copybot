# Phase 1 preflight — two measurements taken before building the maker

**Date:** 2026-12-13 · **Basis:** the two Lane A modules approved today (`src/lib/spread-floor.ts`,
`src/lib/maker-safeguards.ts`). Both are built and tested. These are the two things I measured *before*
anyone wires them, and both change what Phase 1 should expect.

---

## 1. The post-fill pause has nothing to defend against — yet

The 12-second post-fill quiescence was copied from a market maker that rests quotes. We do not rest
quotes. Measured against our own book:

```
filled legs                     418
market-outcome cells            410   (median legs per cell = 1)
follow-on fill within 12s         5
follow-on fill within 60s         5
follow-on fill within  5min       5
```

**Five legs out of 418**, and it is the *same five* at every horizon — there is essentially no rapid
re-fill activity in our book at all, because we take once and hold. So:

- The pause **cannot be validated on our data**. n=5 is not a sample.
- It is carried in `maker-safeguards.ts` because a maker *will* create the phenomenon — resting quotes get
  hit repeatedly — but it must not be described as evidence-backed on this venue.
- Any claim that the pause "protects us now" would be false. It protects a bot we have not built.

**Incidental correction.** These legs show mean ROI **+2.16%** while total PnL is **−$924.88** on $6,205 of
stake. Both are true: mean-of-ROI is dominated by tiny-stake legs with huge percentage moves, which is why
every figure in the plan uses **notional-weighted** ROI (−14.9% here, consistent with the −14.1% filled
figure). Do not quote the mean.

## 2. Two thirds of liquid books are too tight to quote at all

The spread floor is only useful if live books clear it. Measured on the 60 highest-24h-volume
order-book-enabled markets, 34 books readable:

```
spread: min 0.10c   median 0.25c   mean 0.66c   max 4.20c
maker floor (min_spread 1c + target edge 1c) = 1.00c
books clearing the floor: 11 / 34  = 32%
```

So **median spread is a quarter of a cent** and only a third of liquid books clear a 1¢ floor. That is the
floor doing its job — refusing to quote where the spread cannot pay — but it materially narrows Phase 1's
universe before any toxicity filter is applied.

The widest books that *do* clear it:

| spread | mid | market |
|---|---|---|
| 4.20¢ | 0.311 | Iran full airspace closure by Dec 15 |
| 2.00¢ | 0.710 | CS2: G2 vs THE ONE (PGL Major) |
| 2.00¢ | 0.340 | Iran full airspace closure by Dec 31 |
| 1.20¢ | 0.989 | BTC above $46,000 on Dec… |
| 1.00¢ | 0.395 | CS2: NAVI vs FURIA (BO5) |

## The tension Phase 1 has to resolve

**Wide books are wide because they are toxic.** The reward-formula cross-check
(`drafts/reward-formula-crosscheck-20261211.md`) found per-market realised/modelled reward ratios **monotone
in book tightness** — 0.48 on the sparse Databricks book rising to 0.98 on a tight sports book — and the
pilot's death was **adverse selection**, not payout.

Put plainly: the 11 books that clear the floor are drawn from exactly the population where the last pilot
died. A 4.2¢ spread on "Iran airspace closure" is not a 4.2¢ gift; it is the market's price for being
picked off.

**Therefore: the spread floor is necessary and not sufficient.** It removes the negative-EV-by-construction
quotes. It does not tell us whether the survivors are profitable, and our only evidence about them so far
is that they were not. Phase 1 needs the floor *plus* a fill-toxicity control — and the deterministic pause
is the only one testable before the label population exists.

### What would refute Phase 1
If, on the 11 clearing books, a rested quote's expected capture (spread minus adverse markout) is negative
over ≥200 fills, the wide-book-maker thesis is dead on this venue and the lane should be closed rather than
tuned. That is measurable prospectively the moment the maker path quotes, and it requires no ML.
