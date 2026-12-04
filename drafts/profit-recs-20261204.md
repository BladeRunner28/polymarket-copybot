# Profit review — 2026-12-04 (post-v75, first read)

**The book has no money left on the table. The last sizing lever paid yesterday and nothing else in it
is worth more than $3/day — while rung 1 needs 35× the notional we deploy. Stop tuning the book; the
only lever left is flow, and it is already queued.**

Instrument: `scripts/profit-ceiling.py` (committed with this file, `--selftest 6/6`, read-only).
Basis everywhere: cost = `PaperTrade.simulatedPositionSize` **dollars at risk** (never × entryPrice);
pnl = `realizedPnl`, closed∪resolved, `isDemo=0`; **deduped to the first leg per
bot|wallet|market|outcome**; clock = entry vintage; CI = market-clustered bootstrap, 2,000 draws,
seed 20261204. Rung 1 = **$250/day** (7-day gate $1,750), per GOAL POLICY v2.

---

## 1. Yesterday's ask landed — and here is what it was actually worth

`RuleSet v75` (2026-12-03 18:05) carries `c200MaxTimeToResolutionHours = 168` **and**
`kellyMaxSizeUsd 100 → 25`. Both applied by a sibling job, both mine. No re-derivation; one thing
was never measured and is now:

**The $25 clip is the whole sizing fix.** Repricing every fill-verified C-200 leg in the last 30 days
at `min(size, $25)` turns **−$467.03 into +$2.30** on the same 179 legs — **+$469/30d = +$15.6/day**,
and the noise band (`0.0-0.2`) flips from **−20.01% uncapped to +9.81% at $25**. The band factor 3.5
was not "over-weighting a lottery" in the abstract; it was sizing the only band whose left tail is
total loss. Capped, the band pays.

**A further cut pays nothing.** `min(size,$10)` on the cheap band: **−$0.82/day** (30d) and −$0.23/day
(60d), CI [−16.4,+10.3]pp. Refuted on its own numbers. **Sizing is closed** — there is no clip
dimension left to harvest.

## 2. The number that bounds the entire programme

Perfect foresight on every leg settled in the last 30 days — skip every loser, keep every winner,
zero fees — is the absolute upper bound of any filter this book could ever get:

- BANKROLL_200: 633 legs, net −$194.97, winners +$2,512.38 → **$83.75/day**
- STANDARD: 144 legs, net +$37.19, winners +$910.02 → **$30.33/day**
- **Both lanes: $114.08/day = 45.6% of rung 1.**

A realistic filter captures a fraction of perfect foresight (the last four proposals were
+$2..+$9/day, i.e. 2–8% of it). So even a perfect oracle on today's flow leaves rung 1 **55% short**.

Flow arithmetic (`S6`): we opened **18 legs / $229.40 in the last 24h**. At the only positive
deduped lane number (STANDARD, +3.11%), rung 1 needs **$8,065/day = 35× current notional**; at a
generous +10% clip edge, **11×**. There is no sequence of filters that closes a 35× gap.

## 3. The fill verdict is the only filter that changes the sign

Fill-verified C-200, deduped (`S1`):

- lifetime **373 legs / $5,651.96 / −$774.79 (−13.71%)**, CI [−43.5,+24.6]
- 30d 179 / $3,497.23 / −$467.03 (−13.35%); 60d 293 / $5,202.05 / −$702.14 (−13.50%)
- booked, same lane: **2,578 legs / $30,499.16 / +$5,858.89 (+19.21%)**

**A 33pp sign gap, and 113% of the booked profit sits on rows with no fill verdict**: unfilled
+$2,269.50, NULL +$4,364.18, filled −$774.79. The unfilled rows are the late-stamped class — legs
settled *before* their stamp arrived — so I will not call them phantom; I will call them
**indistinguishable from phantom on every surface we publish**, which is the same problem.

STANDARD is worse instrumented, not better: **0 of 3,822 deduped settled legs carry a `fillStatus`
in the ledger** (the booth writes a shadow JSONL only). Its headline is also undeduped: the EOD's
**+$8,484.62 / +7.2% on 10,186 rows** is **+$1,433.30 / +3.11% on 3,822 distinct bets**, CI
[−1.0,+7.6]. The 6,364 duplicate rows carry +$7,051 of it — and they are a *closed* defect (4,202
dup rows in July, 3–4/month since October), so this is a reporting-basis error, not a live leak.

STANDARD by month, deduped, is boringly positive: Jul +2.93, Aug +3.85, Sep +1.68, Oct +3.98,
Nov +2.17, Dec −8.36% (14 legs). That is the only stable positive record in the company — at ~3%,
which needs 35× the flow.

## 4. Contradiction reported, not quietly chosen

The 2026-11-29 clip-queue decision killed a band-wide cheap cut because the **cheap band's $15-60
tier read +57.53%** (22 legs / $465.36). Today, on the fill verdict, the cheap band reads **−20.01%
at 30d uncapped (38 legs / $1,935.36)** and **+9.81% at the $25 cap**. Both are true on their own
population: the 11-29 figure is a *carried* basis, and carried includes the 837 rows the resolver
later stamped unfilled, which still carry +$2,269 of stored PnL. Under the only basis that removes
PnL from legs that never traded, the tier is not +57%, and the cap that reads +9.8% is the right
setting. This also matches my 12-03 finding that the tight cell's +15.1% is one leg (−0.95% ex-top-1).

## 5. R1 — LANE R. Retire the in-book tuning queue behind an evidence bar.

- **Hypothesis.** Every remaining in-book sizing/band/tenor proposal is worth <$25/day, so the queue
  is consuming operator decisions that the source rebuild needs.
- **Measurement.** `scripts/profit-ceiling.py` §S2/S3/S6 on `prisma/dev.db` (2026-12-04): perfect
  foresight $114.08/day (45.6% of rung 1); the best remaining cell is −$2.8/day; the best remaining
  cap is −$0.82/day; rung 1 needs 35× flow.
- **Decision rule.** Close the in-book cards (clip-cap confirm, band-clip-rebalance, mainpath
  short-tenor block, λ̂ refit) as measured; require **≥$25/day on a fill-adjudicated, deduped cohort
  with a clustered CI excluding zero** for any future in-book rule. Keep the ledger/fee/fill repairs —
  those change what we can *see*, not what we risk.
- **Refutation.** Any single in-book change that measures ≥$25/day on such a cohort reopens the
  question and this card is wrong.
- **Effect.** $0 P&L directly; it stops 3–4 more weeks of $3/day proposals and frees the decision
  budget for the only lever with 35× of headroom. **Cost: 15 min to decide.**

## 6. R2 — pre-registration only (no action today). C-200 filled 0.2-0.4 is the last negative cell.

- **Hypothesis.** After v75 the 0.2-0.4 band is the only cell still losing money.
- **Measurement.** `S7`: **133 legs / 131 markets / 25 wallets, −10.50% on $1,583.37**, CI
  [−34.9,+15.9]; hit 26.3% against a 30.79% mean price (headroom −4.5pp); 17 of 25 wallets negative;
  ex-top-3 markets −7.34%. Broad, but not significant.
- **Decision rule.** Propose a skip when a forward cohort reaches **300 filled legs** and the
  clustered CI excludes zero. At ~6 filled legs/day that is ~2027-02.
- **Refutation.** Forward 300 legs at ≥0, or a CI that still includes zero. If either, no rule.
- **Effect if it held:** −$2.77/day avoided. **Not worth a rule on 133 legs** — I am pre-registering
  it so no later job re-derives it as new.

## 7. No Lane A change is justified today.

That is the answer, not a hedge. The two lanes' edges are statistically indistinguishable from zero
(C-200 filled −13.7% CI [−43.5,+24.6]; STANDARD +3.11% CI [−1.0,+7.6]); the only lever that moved
money this week (the $25 clip) has already been applied; and every other measured candidate is worth
less than its own confidence interval. The measurement that would unlock a rule is a **forward,
fill-adjudicated, deduped cohort of ≥300 legs per lane whose clustered CI excludes zero** — about
50 days at current fill rates — or a new wallet source that produces one faster.

**IF YOU WEREN'T HERE:** I would retire the in-book queue today and spend the next decision on flow,
because perfect foresight on current flow is 46% of rung 1 and no filter can manufacture the other 54%.

---

### Instrument (Lane B, shipped in this commit)

`scripts/profit-ceiling.py` — new read-only instrument: fill-verified ledger (booked vs filled vs
unfilled vs NULL, 30d/60d/life, clustered CIs), perfect-foresight ceiling against rung 1, cheap-band
cap counterfactual on a `min(sz,$25)` baseline, band-blind sizing counterfactual, STANDARD monthly
cohorts, ladder flow arithmetic, and the 0.2-0.4 cell read. `--selftest 6/6 PASS`. No RuleSet read or
write, no prisma write, DB opened `mode=ro`. RuleSet still v75, verified.

Reproduce: `python3 scripts/profit-ceiling.py` (§S1–§S7), `--json` for machine read.
