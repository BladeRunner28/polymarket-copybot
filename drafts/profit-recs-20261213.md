# The book is 98% one lane whose edge is a coin flip — and the ladder is reading rows, not positions

http://localhost:3013/drafts/profit-recs-20261213

**Date:** 2026-12-13 07:40 CST · **RuleSet in force:** v77 (applied 07:06:42 today, commit `44a5edc2`)
**Instruments (committed with this file):** `scripts/profit-book-clock-20261213.py`,
`scripts/refusal-counterfactual.py --by-reason` (extended, not forked)
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk. CIs are
market-clustered bootstraps (2,000 draws, markets resampled, seeds fixed in code).

---

## 0. The one number

**STANDARD's edge, per distinct bet, is +2.60% with a CI of [−2.26, +7.93].** It includes zero.
Last 90 days: **+0.44%, CI [−12.62, +14.97]** on 596 bets.

That is the lane holding **98.3% of the open book** ($3,209 of $3,264). The familiar **+$8,331 /
+7.1%** is a *raw-row* sum over 10,236 legs — the same bet copied an average of 2.6× — and it does
not survive the per-bet convention that the band report, the fill card and the 11-13 reachable-basis
draft all use. The two frames are not in conflict: cost and PnL both drop the same repeat legs, and
the repeats are where the P&L was.

```
raw rows      10,236 legs   $117,676   +$8,331   +7.09%
per bet        3,869 legs   $ 46,648   +$1,215   +2.60%   CI [-2.26,+7.93]
per bet, 90d     596 legs   $  9,057   +$   39   +0.44%   CI [-12.62,+14.97]
```

So the standing question — *is volume allocated where the edge is?* — has a harder answer than
"yes/no": **there is no demonstrated edge to allocate.** Every sizing lever in the book is therefore
a bet on a point estimate that straddles zero.

---

## 1. What v77 changed, and what it retired

v77 (07:06 today) set `c200MainPathMinEntryPrice 0.20`, cleared `c200SkipBandRange` for C-200 only,
and turned the sub-0.20 `Math.max` floor into a cap. Read against §D below, the floor is exactly
right: in the last 14 days C-200 put **$1,789 of its $3,931 (45%) into px<0.20**, the cell whose
filled legs return **−26.23%**. The floor refuses that cell from today.

**This retires yesterday's R1.** The approved halt (`apr-rec-e8d226ed0644`, `apr-rec-11bab9195ccc`)
priced the main path at **$17.99 clips**; v77 capped 0.20–0.40 at **$4.96** on 6 of 6 legs. The halt's
remaining value is the difference between a $5 leg and a $0 leg at −5.8% filled ROI — about
**$0.30/leg, ~$2/day at current flow**. It also explains why the halt can stay unapplied without
costing the $5.6/day quoted yesterday. **I am not re-raising it**; the ask should be closed as
superseded, not executed.

---

## 2. Three levers that died on their own test today

**a) The open book is a graveyard, and it costs nothing.** 294 open STANDARD legs, mean age **123.6
days** (median 133.1). Of the $3,209: **$1,328 (41.4%) is already marked ≤0.03** — a −$1,225 certain
loss sitting open — $54 decided-win, $1,827 live. The +$612 MTM is **45 legs**: 42 in 0.70–0.97
(cost $486, MTM +$1,414) plus 3 decided wins. The mark is internally consistent (MTM vs
price-implied MTM gap = $0), so this is the true shape of the book, not a stale-mark artifact.

I expected this to be a capital-velocity lever. **It is not.** The gross-exposure gate is
C-200-scoped (`scripts/score-trades.ts:721` reads `c200RunningExposure`), and STANDARD's count cap is
`standardMaxOpenPositions: 1300` against 294 open. **The dead 41% occupies no gate, blocks no
candidate, and costs $0.00/day.** Recorded as a measured dead end so the "free the stranded capital"
proposal is not re-derived a fourth time.

**b) The TTR floor looked like the only filter that costs money. It is one wallet.** Sole-reason
"resolves in Nh < min 2h" refusals — 1,773 rows, 511 markets, **66.6/day** — price at **hit 50.0% vs
paid 42.9% = +7.0pp**, hold-to-settlement. That is the first positive refusal cohort found in this
book. Then:

```
all sole-reason TTR          1,773   +7.0pp
  ex-top wallet              1,391   -1.1pp
  ex-top-5 wallets             922   -6.8pp
  0.4-0.6 cell, ex-top         832   -1.5pp   (the cell that looked best: +9.5pp gross)
```

One wallet of thirty supplies **+$140.1 of the cohort's +$125.0**. With `profit-wallet-persistence`
already measured negative on 11-12, promoting a wallet on 382 legs is the exact multiple-testing
error this job exists to catch. **No TTR change is licensed** — not the global floor, not the
short-TTR lane's own `shortTtrMinHours: 2`.

**c) Every gate is right, measured against the refusals.** Same instrument, same basis, all filters:
sole-reason `category blacklist` **−10.9pp**, `confidence floor` −9.1pp, `spread cap` −2.1pp; any-reason
`band skip` −8.2pp, `drift gate` −5.4pp (9,237 rows), `mean-reversion` −8.5pp. Only `liquidity` (+1.7)
and `near-certainty` (+0.2) are non-negative, and both are inside their CIs. **The gates are not the
throughput problem; the refused flow is worse than the accepted flow.**

---

## 3. Where the two bases disagree — reported, not resolved

Per the mandatory rule, here is what contradicts previous measurements rather than what flatters today:

| cell | this run | prior measurement | verdict |
|---|---|---|---|
| C-200 0.60–0.80 excess | **−4.79pp CI [−9.3,−0.5]** life (453 legs); −5.01 90d | yesterday's brief: **+9.71pp CI [+0.48,+18.34]** | sign contested on population choice. The ×2 stays OFF; do not lift it and do not "fix" it |
| STANDARD reachable ROI | **+14.2% CI [−20.4,+54.1]** (142 legs, 60m window) | 11-13 draft: **+2.5%** (706 legs, 24h tape) | reconcilable in principle (later-touch legs are worse), but at 142 legs the CI spans 74pp. **Unusable at this n** |
| STANDARD booked ROI | per-bet **+2.60%** CI [−2.26,+7.93] | 11-13 draft restated **+2.5%** | **agree** |
| STANDARD fill coverage | **0 of 10,236 legs carry any fill label, every month** | — | the lane that holds 98% of the book has never had a position-level ROI |

Section H, for the record: 473 stamped legs split **+14.2% reachable / +1.9% never reachable** — the
opposite sign of C-200, where the never-reachable legs carry the profit. That asymmetry is the most
interesting unpriced thing in the book. It is also, right now, unmeasurable: first-touch buckets
(0-10s +10.6%, 1-5m +67.5%, 5-30m −8.6%, 30-60m +39.4%) all have n≤63 and CIs spanning ±80pp.

---

## 4. Volume vs edge, as it stands post-v77

| lane | 14d new notional | filled/per-bet ROI | read |
|---|---|---|---|
| C-200 px<0.20 | $1,789 (45% of lane) | −26.23% filled (n=69) | **closed today by the 0.20 floor** — correct |
| C-200 0.20–0.40 | $1,214 | −5.84% filled (n=172) | $5 cap; still negative |
| C-200 0.40–0.60 | $10 | +19.13% filled (n=77) vs −1.66pp excess (618 legs) | **re-admitted today with the lane's LARGEST clips and two bases of opposite sign** |
| C-200 0.60–0.80 | $918 | +5.05% filled vs −4.79pp excess | ×2 stays off |
| STANDARD (all) | $710 / 67 legs | +2.60% per bet, CI includes 0 | 98% of the book |

The 0.4–0.6 asymmetry is worth naming even though I am not proposing on it: v77 hands the band that
was just re-opened the lane's **biggest clip** (no band-size factor, no clip cap — `c200BandClipCaps`
covers only 0.20–0.40) while the band that kept a measured negative return keeps a **$5 cap**. One
$10 leg exists. If the prereg shows the band is a loser, this is the line to revisit; at n=1 leg it
is not a recommendation.

---

## 5. Recommendations (ranked by expected value)

### REC 1 — The ladder must read positions, not rows (Lane A, propose only)

- **Hypothesis.** The advance gate's settled-7-day sum is loaded with legs that were never positions,
  so a zero-edge book can still print its way to the next rung.
- **Measurement.** `query_bankroll.js:136` sums `realizedPnl` over **every** leg (it computes
  `unfilledPnl` at :138 and does not subtract it); `scripts/profit-book-clock-20261213.py` §B splits
  the classes: C-200 **unfilled +$2,297.07 on 974 legs** vs **filled −$945.23 on 419**. Carded as
  `ladder-credit-positions-only` (+$370.8 phantom in one settled window; regime $7.1/day not $26.8/day).
- **Decision rule.** Adopt when the positions-only 7d sum is printed beside the raw sum for 7
  consecutive days and the gate reads the positions-only arm. Revert is one line.
- **Refutation.** If the two sums differ by <5% on any complete 7d window, the defect is immaterial and
  the ask should be dropped rather than shipped.
- **Effect:** zero today (the gate reads −$90/7d, no advance is near). Its value is entirely
  preventive: it is the only thing standing between a coin-flip book and a 10× size step. **Cost: ~3h**
  (the card already exists; this is one predicate and one printed line).

### REC 2 — Price STANDARD's reachable basis before any STANDARD size change (Lane R)

- **Hypothesis.** STANDARD's per-bet +2.60% either survives a 24h reachability test — in which case
  sizing up the lane is licensed — or it collapses, in which case 98% of the book's capital is
  allocated to a coin flip and the lane's clip should not grow.
- **Measurement.** `python3 scripts/profit-fill-tape.py --since=2026-10-29` restricted to
  `botId='STANDARD'` (264 legs in scope today, +5/day), joined to `realizedPnl`, market-clustered CI,
  reconciled against the two existing numbers (+2.5% on 706 legs, 11-13; +14.2% on 142 legs, §H).
- **Decision rule.** At n≥300 reachable legs: ROI ≥ +5% with CI excluding 0 → propose a STANDARD clip
  increase; ROI ≤ 0 → propose voiding unreachable STANDARD legs from every published figure and from
  the ladder.
- **Refutation.** If the 24h-reachable ROI lands within ±2pp of +2.60%, fills do not matter to this
  lane and no further fill instrumentation should be built for it.
- **Effect:** unlocks (or closes) the only material sizing question in the system. **Cost: ~2h**,
  read-only.

### No third recommendation.

Nothing else is licensed by the data I computed today. Explicitly **not** recommended, each because
its own test failed above: any TTR-floor change (§2b), the ×2 on 0.6–0.80 (§3), lifting the STANDARD
0.4–0.6 skip (§2c, −8.2pp), freeing "stranded" open capital (§2a, costs $0/day), promoting a wallet
(§2b + 11-12 persistence), and capping 0.4–0.6 at $5 (§4, n=1 leg).

---

## 6. IF YOU WEREN'T HERE

I would ship **REC 1**: re-base the ladder on positions. It is the only change available today that
alters the risk trajectory without needing a single new observation — and with the per-bet edge at
+2.60% CI [−2.26,+7.93], a ladder that can advance on unfilled legs is the mechanism by which a coin
flip gets a 10× clip.

---

## Reproduction

```
python3 scripts/profit-book-clock-20261213.py                 # §1,2a,3,4
python3 scripts/refusal-counterfactual.py --by-reason --dry    # §2b,2c
```

Interpreter note: `python3` (system 3.9) has a broken numpy in this environment; both scripts are
written numpy-free so they run on it. `profit-book-clock` takes ~70s (bootstrap over 10k-leg cells).
