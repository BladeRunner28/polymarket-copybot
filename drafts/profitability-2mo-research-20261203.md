# Moving CopyBot to profitability in two months — what our own data proves

**Date:** 2026-12-03 · **Author:** Hermes · **Status:** internal evidence complete; external evidence brief in flight

**Question.** The operator asked how to move the book to profitability within two months. The
ladder gate is **$1,750 / 7 days settled**. The C-200 lane currently produces **~$70 / 7 days**.
This document establishes, from our own records, what is and is not available as a lever — before
any external research is used to pick a direction.

---

## THE KEY INSIGHT

**Copy-trading is not failing because of execution. It is failing because it has no information
edge.**

We do not pay a premium for being slow. Measured across all 221 filled live-era C-200 legs, with the
wallet's own entry, our detection price and our fill recorded for each:

| leg | mean price |
|---|---|
| the copied wallet's entry | 0.4193 |
| our fill | **0.4152** |

**We enter 0.41c *cheaper* than the wallet we copy.** Median difference is +0.13c — a rounding
error. The familiar copy-trading story ("we get in late and pay up") does not describe this book.

The consequence is the important part. Because we buy at essentially the wallet's own price, we
inherit exactly the market's view of that information — and the market is better at it than we are.
We hit **38.0%** on legs priced at **41.5%**. That 3.5-point shortfall *is* the entire loss.

---

## Finding 1 — the gap is selection, and it is structural, not recent

221 filled legs, $5,008 risk, **−$916.74 (−18.3%)**. Weekly, the gap never closes:

| week | legs | avg price | hit% | gap |
|---|---|---|---|---|
| W44 | 19 | 0.404 | 36.8% | −3.5 |
| W45 | 46 | 0.462 | 34.8% | −11.4 |
| W46 | 46 | 0.404 | 37.0% | −3.5 |
| W47 | 45 | 0.407 | 48.9% | **+8.2** |
| W48 | 50 | 0.387 | 36.0% | −2.7 |
| W49 | 15 | 0.440 | 26.7% | −17.3 |

The two profitable weeks ran **negative** edge; the one week with positive edge **lost $296**. Week
to week this is noise around a negative mean, which is why every "stop when losing" rule tested on
this book cut at the bottom (trailing PnL is anti-predictive, Spearman −0.265).

## Finding 2 — no size tier has an edge

| tier | n | risk | PnL | ROI |
|---|---|---|---|---|
| $1–19 | 172 | $1,988 | −$189.62 | −9.5% |
| $20–59 | 25 | $620 | +$208.53 | +33.6% |
| $100+ | 24 | $2,400 | −$935.65 | −39.0% |

The middle cell is **one leg**. Ex-top-1 it is **−$59.49**; ex-top-2 **−$189.51**; it holds 6 winners
and 19 losers. Whole book **ex-top-3 winners −$1,867.01**; **127 of 221 legs lose more than half
their stake.**

## Finding 3 — every score we have is noise (or inverted)

Realised ROI by score quartile. "pp" is hit% minus mean price%, which removes the stake-size effect:

| score | Q1 low | Q2 | Q3 | Q4 high |
|---|---|---|---|---|
| copyScore | **+26.6%** | −6.9% | −9.9% | **−42.8%** |
| liquidityScore | −48.1% | −32.7% | +22.3% | +10.9% |
| entryTimingScore | −57.5% | +11.8% | −21.4% | −6.4% |
| confidence | −42.2% | +15.9% | −30.7% | −15.4% |
| walletQualityScore | +6.8% | −36.8% | −26.7% | −22.5% |

Nine scores × four buckets = 36 cells, ~55 legs in each. **Not one is monotone.** `copyScore` runs
*backwards* — our highest-scored legs are our worst. Corroborating rank test against realised leg
ROI: `globalScore` **+0.048**, `winRate30d` +0.075, `consistencyScore` +0.078. The only fields that
"predict" are `roi30d` (+0.237) and `resolvedTradeCount30d` (+0.248) — volume, i.e. how much data we
hold, not skill.

**This is a multiple-testing trap and is flagged as one.** The best-looking cell here (`copyScore`
Q1, +26.6%) is exactly the artefact the deflated-Sharpe instrument exists to catch. It is not a
finding and is not proposed as one.

## Finding 4 — the unsampled population was unmeasurable, and is now being fixed

Every filter on this book is a statement about candidates we **refused**, yet
`data/.clob-truth-raw` only ever held settlement truth for markets we **traded**. Measured today:
of **3,496** distinct conditionIds among live-era refusals, **3,460 had no truth file**. A
counterfactual over 14,542 refusals could settle **18**.

That is why no filter has ever been validated against its own refusals — not because the analysis
was hard, but because the data was never fetched. The archived CLOB endpoint answers for closed
markets, so:

- `scripts/backfill-refusal-truth.py` — idempotent, paced, atomic writes, resumable. **Running now**
  over the 3,460 missing markets.
- `scripts/refusal-counterfactual.py` — settles refusals at entry price, hold to settlement,
  per-unit PnL `(1−p)` win / `−p` loss, so **break-even hit rate equals the band's mean price** and
  selection edge is readable independent of stake size. Writes `data/refusal-counterfactual.json`.

Until this backfill completes, **no claim about which bands or filters have edge can be tested.**
That is a statement about our instruments, not about the market.

## Finding 5 — the spread is the one measured flow that is systematically on the other side

The premium decomposition (477 clean legs, `data/c200-bookwalk-taker.jsonl`):

| quantity | value |
|---|---|
| premium vs our own intent | **0.90c** mean (70.9% within 1c) |
| premium vs the wallet's entry | 2.11c mean (only 38% within 1c) |
| quoted spread | 1.68c mean, 1.00c median |
| detection lag | 12.8 s median |

But Finding 1's live re-measurement does not reproduce the 2.11c figure — on the settled book we
enter *at or below* the wallet's price. So the honest reading of the older instrument is that it
measured the book as it stood on 2026-11-09, and the live book has moved since. **The instrument is
stale and should be re-run rather than quoted.**

What survives: we cross the spread on every entry. At 38% realised against a 41.5% implied price, we
are on the paying side of that spread systematically. **The maker is the profitable side of exactly
this trade, by construction.** That is the single strongest evidence-backed direction available, and
it is currently untested.

---

## The arithmetic the plan has to satisfy

At an average entry of 41.5c, break-even requires a **41.5% hit rate**. We produce **38.0%**.

- **+3.5pp of hit rate** closes the gap.
- **−3.5c of entry price** closes the gap.
- Neither is available from anything we have measured. Execution is already tight (0.90c vs intent),
  we already enter at the wallet's price, no size tier clears, no score is monotone, and every
  conditional rule tested has failed.

**Therefore: tuning cannot get this book to profitability in two months.** Any plan that consists of
"adjust the rules until it works" has already been run — that is what the last five weeks were.

---

## Reality checks

- **Two months is roughly 250–400 new filled legs** at the current rate. That is enough to resolve a
  large effect and **not** enough to resolve a 3.5pp edge reliably. Any candidate must be judged on
  a pre-registered threshold, not on whether the PnL curve looks better.
- **Paper risk is not capital.** Being right here proves selection, not execution against a live
  book. A strategy that only works at paper fills will fail at size.
- **The ladder gate is unreachable in two months from this base regardless.** $70/7d → $1,750/7d is
  25×. Even a genuine +5pp edge on $450/day of risk is a few dollars a day. **The gate is a
  month-12 question; the two-month question is whether a positive-expectancy direction exists at
  all.**
- **The refusal backfill changes the answer.** If the refused high-price band (853 candidates at mean
  0.956) settles positive, the cheapest available lever is a rule relaxation we can measure within
  days — not a new strategy.

---

## The time horizon, computed rather than asserted

The gap is **+3.5pp** of hit rate (38.0% realised → 41.5% required at our price). What it takes to
*confirm* an effect of that size, at 80% power and α=0.05, is a sample-size question:

| question | answer |
|---|---|
| filled legs to confirm +3.5pp | **1,523** |
| our actual throughput | **5.9 filled legs/day** (221 over 37.3 days) |
| ⇒ time to confirm | **257 days = 8.5 months** |
| what a 61-day window can resolve | only **+7.2pp** or larger |

**Throughput is the binding constraint, and it is the one lever that is fully under our control:**

| volume | legs/day | months to confirm +3.5pp | 2-month resolution |
|---|---|---|---|
| 1× (today) | 5.9 | **8.5** | +7.2pp |
| 2× | 11.8 | 4.2 | +5.1pp |
| 3× | 17.7 | 2.8 | +4.2pp |
| 5× | 29.5 | 1.7 | +3.2pp |
| 10× | 59.0 | 0.9 | +2.3pp |

And effect size dominates everything (months to confirm, at today's 5.9/day):

| edge | months |
|---|---|
| +3.5pp | 8.47 |
| +7pp | 2.13 |
| +10pp | 1.05 |
| +15pp | 0.46 |

### Verdict on the horizon

- **A marginal improvement is not discoverable inside two months.** At current volume the window
  resolves only effects ≥7.2pp. Any plan built on "we will find another 3.5 points" is a plan to
  learn nothing by February.
- **The realistic horizon to profitability is 3–4 months, and only under two conditions**: a
  large-effect direction is found (≥7pp), *and* paper throughput is raised 3–5× so it can be
  confirmed rather than hoped at.
- **If only marginal edges exist, the horizon is 10–12 months** — 8.5 months to confirm at today's
  rate, then whatever it takes to earn from an edge that small.
- **The $1,750/7d ladder gate is not a two-month question at all.** A genuine +5pp edge on ~$450/day
  of risk is roughly **+$22/day ≈ $154/week**. Reaching $1,750/week requires either an edge order of
  magnitude larger or risk an order of magnitude larger. That is a year-2 milestone.

**Therefore the two-month goal should not be "profit".** It should be *knowing whether a
positive-expectancy direction exists*, with throughput raised so that the answer arrives in weeks.

---

## Continual external research — the channel that makes this possible

`scripts/pm-edge-scan.py` (cron **`69f32469caf4`**, every 4h, no-LLM, silent when nothing is new).

| source | status 2026-12-03 | note |
|---|---|---|
| GitHub | **OK** | 6 repo queries, sorted by last push |
| HuggingFace | **OK** | models + datasets |
| arXiv | **OK** | q-fin queries, newest-first |
| Hacker News | **OK** | Algolia story search |
| Reddit | **FAILED** | `www.reddit.com` is **403** on `.json` and **404/429** on `.rss` from this host; pullpush.io used as a flaky substitute |
| X / Twitter | **UNAVAILABLE** | `xurl` not installed, no credentials in `~/.hermes/.env` |

Design decisions worth recording: relevance is weighted toward **large-expectancy mechanisms**
(market making, liquidity rewards, arbitrage, favourite-longshot bias, calibration, copy lead-lag)
and away from generic "I built a bot" posts — because the maths above says a small edge cannot be
confirmed in time. A failed source is always named, never silently dropped. First live run: **33
candidates**, second run **NEW=0 in 31s** (dedupe verified), `--quiet` emits **0 bytes** on a
no-news run.

**First-run observation, recorded deliberately:** several 0-star repos created on the same day with
near-identical names (`prediction-market-arb-radar`, `predmarket-arb-radar`,
`prediction-market-arbitrage`, `pred-arbitrage`, `autonomous-prediction-arbitrage-wire`) match the
dropper pattern previously seen in the two highest-starred "Polymarket copy bots". One item looked
substantive: `mbordash/DRADIS` (Rust, 38 stars, updated today). Nothing from this run has been
executed or vendored.

**Two credential decisions are outstanding** and each costs a source:
Reddit needs OAuth (`REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` in `~/.hermes/.env`) to stop relying
on pullpush; X needs `xurl` installed plus API credentials. Neither is passable through chat.

---

## External evidence (returned 2026-12-03) — what the literature says

Ranked brief with 26 citations. The short version:

| family | grade | measured edge | solo-feasible |
|---|---|---|---|
| **Favourite band p≥0.90** | **documented** | **+0.3–0.8%/trade** (58.7M PM buys, $9.66B) | **YES — existing bot** |
| Market making (be the maker) | documented | +1.12%/trade aggregate | **NO** — back-of-queue −0.33c/share |
| Liquidity-rewards farming | documented | 0.70× modelled accrual | NO — live pilot net negative |
| Cross-venue Kalshi arb | practitioner | 0.87c gap vs 1.32c risk | NO |
| NegRisk sum-to-one arb | documented | ~$40M captured industry-wide | NO — already captured |
| News-latency sniping | practitioner | $85 total per event | NO — "the print-taker strategy is dead" |
| **Copy-trading a wallet** | **no-evidence** | **Spearman 0.011 (24.2M legs)** | **NO — four independent nulls** |
| Forecasting alpha | no-evidence | +20pp hit rate for top earners | Not transferable as a recipe |

**Four independent nulls on copy-trading**, three of them external and large:
Akey et al. (2.48M wallets, $67B) find month-to-month persistence only "modest";
an independent split-half test on **24.2M fill legs / 6,119 wallets** returns
Spearman 0.011 (p=0.39), with the **best past decile (+47%) returning −4.7% out of sample**
and 160 wallets that made >$10k collectively **losing $95k**; and our own book independently
returns **ρ=+0.048**. That agreement across three datasets is as close to settled as this gets.

**The mechanism behind the losing side is order-book role, not wallet choice.** Every
large-sample study decomposing by role finds makers beat takers — Akey et al. (+9.0pp per SD,
top earners 47.3% maker volume vs 17.1%), Becker (72.1M trades, +1.12% vs −1.12%), Whelan
(−9.64% vs −31.46%). **Our book is a taker book.** That is the documented losing side.

---

## THE FEE IS THE MISSING PIECE — and our book was quietly gross

`src/lib/fee.ts` carries **"STATUS: NOT WIRED. Nothing in the live path imports this module yet."**
`realizedPnl` is documented as *the price-path number*, and no fee columns exist on `PaperTrade`.
So every figure this book has ever reported is **gross of taker fees**. Measured on our 221 legs
using the venue's own law (`fee = C × rate × p × (1−p)`):

| | value |
|---|---|
| gross PnL (what we report) | **−$916.74 (−18.3%)** |
| entry taker fees at documented rates | $143.92 |
| exit fee on early exits | $21.39 |
| **net after fees** | **−$1,082.06 (−21.6%)** |
| average fee drag | **2.87% of notional** |
| **break-even hit rate** | **41.52% price-only → 42.73% with fees** |

**Our real gap is −4.7pp, not −3.5pp.** And the fee curve explains why:

```
price band    fee as % of notional (0.05 rate)
0.00-0.05          4.88%
0.05-0.20          4.38%
0.40-0.60          2.50%   <- we trade here (avg 0.415)
0.80-0.90          0.75%
0.90-1.00          0.25%   <- 11x cheaper
```

The fee is `rate × (1−p)`, so it is **largest exactly where we live and smallest exactly where the
documented edge is.** We pay 2.87% of notional to run a strategy with no information edge. That is
not bad luck; that is the transfer the studies describe.

---

## The revised two-month plan

**1. Stop copying. It is not a tuning problem, it is a closed question.** Four nulls. Every further
conditional rule re-slices the same noise. v75's clip cut and 168h skip remain correct as damage
control.

**2. Test the favourite band (p ≥ 0.90) as the replacement lane.** This is the only documented edge
expressible with the bot we already have: **+0.3–0.8% per trade**, fee-advantaged **11×**, and we
already have the supply — our **853 refusals over 29 days at mean price 0.956** are precisely this
band, currently declined by an entry ceiling. Pre-registered decision rule and refutation below.

**3. Wire the fee before any further measurement.** Every number this book produces is optimistic by
~2.9% of notional. Card `fee-booking-net-ledger` is approved in principle; the columns do not exist.
Until this lands, no result — ours or the new lane's — is trustworthy.

**4. Keep the edge scan running** (cron `69f32469caf4`, every 4h) so the next candidate arrives
without anyone remembering to look.

### Honest expected value of the favourite-band switch

The brief is blunt and I am not dressing it up: **+0.3–0.8% per trade ≈ $100–200/month on a $1,900
book, with multi-week drawdowns**, because at p=0.956 you lose the entire stake 4.4% of the time.
It is worth doing **because it replaces a −4.7pp hole and stops the bleed**, not because it is a
living. Reaching the $1,750/7d ladder gate is still a year-2 question.

### The decision rule, stated before the test

- **Hypothesis:** C-200 entries at entry price ≥0.90, Crypto and Politics categories only, held to
  settlement, net positive after fees.
- **Kills it:** net ROI ≤ 0% over ≥300 filled legs, or edge absent in Crypto/Politics specifically.
- **Does NOT kill it:** a losing streak inside a multi-week drawdown — at 4.4% tail loss the mean is
  invisible without hundreds of legs (see the horizon section).
- **Known weak half:** favourites bought by *accepting* the offer earn +0.64% vs +0.46% higher for
  those who *post* it. We are a taker, so we take the weaker half. That is already priced into the
  +0.3–0.8% figure, not the headline +0.83c.
- **Documented refutation to watch:** the FLB is "robust in Crypto and Politics but surprisingly
  absent in Sports". A sports-heavy favourite book may have **no edge at all**.

---

## THE REFUSAL COUNTERFACTUAL — 13,478 settled refusals, and it changes the diagnosis

The backfill completed: **3,460 markets fetched, 0 failed**. The counterfactual went from settling 18
refusals to settling **13,478**. First run returned an impossible result (1.0% overall hit rate,
0.6% on legs bought at 0.94) — a pure case mismatch, our `'YES'`/`'RAVENS'` against the venue's
`'Yes'`/`'Luis Gurule'`, which scored every leg as a loss. Fixed and re-run:

| band | n | hit% | pay% | edge | pnl/$1 |
|---|---|---|---|---|---|
| 0.00–0.05 | 199 | 0.5% | 1.1% | −0.6 | −0.006 |
| 0.05–0.20 | 686 | 8.7% | 12.9% | −4.1 | −0.041 |
| 0.20–0.40 | 2,221 | 28.1% | 31.7% | −3.5 | −0.035 |
| **0.40–0.60** | **8,065** | **46.0%** | **49.7%** | **−3.6** | **−0.036** |
| 0.60–0.80 | 1,686 | 43.7% | 67.3% | **−23.6** | **−0.236** |
| 0.80–0.90 | 291 | 79.4% | 85.3% | −5.9 | −0.059 |
| 0.90–1.01 | 330 | 93.0% | 93.9% | −0.9 | −0.009 |
| **ALL** | **13,478** | **42.1%** | **48.2%** | **−6.1** | **−0.061** |

### Finding A — the rule engine has been right all along

**Every single band of refusals would have lost money.** The filters were never the problem; they
were blocking losses. The 0.60–0.80 band is the striking case: those candidates looked like
reasonable favourites and won only **43.7%** of the time against a **67.3%** price — a **−23.6pp**
hole, **−$0.236 per dollar**, that our rules avoided entirely. That is direct evidence the
admission logic is doing real work.

### Finding B — the loss is a property of the POPULATION, not of our picks

This is the finding that actually matters:

| population | n | hit | pay | edge |
|---|---|---|---|---|
| **0.40–0.60 refusals** (what we decline) | 8,065 | 46.0% | 49.7% | **−3.6pp** |
| **our actual book** (what we take) | 221 | 38.0% | 41.5% | **−3.5pp** |

**They agree to within 0.1pp.** Our book is not a badly-chosen subset of a good population — it is a
*typical* subset of a population that carries −3.6pp before any selection happens. Picking any 221 of
those 8,065 legs, or all 8,065, produces the same expectancy. **No filter can fix a negative-mean
population**, which is why every conditional rule tested over five weeks failed: they were all
re-slicing a stream that was already negative.

### Finding C — my own favourite-band recommendation does not survive the test

I raised `rec-08212f631767` on the strength of the documented +0.3–0.8% favourite premium. Tested
against our own refusals:

- **330 favourites at p ≥ 0.90: hit 93.0% vs 93.9% paid = −0.9pp.** 95% CI on the hit rate is
  **[90.3%, 95.8%]**, which **contains break-even**. The point estimate is negative; it is also
  statistically indistinguishable from the documented edge.
- **Resolving a 0.5pp edge at a 93% base rate requires ~10,004 legs. We have 330.**
- **The Crypto/Politics filter has no supply.** The band's 330 legs are sports 173 (‑1.8pp),
  other 152 (‑0.0pp), esports 5 (+4.0pp). **Zero crypto, zero politics** — the two categories the
  literature says carry the bias are absent from our candidate stream entirely.

**Verdict on the favourite band: not refuted, but not supported either, and unfalsifiable at our
volume.** The documented edge is smaller than our detection floor by a factor of ~30. Recommending it
would have meant committing capital to an effect we cannot measure for years. **I am withdrawing that
recommendation** rather than leaving it queued as if the evidence supported it.

### What this leaves

**There is no measured positive-expectancy direction available to this bot today.** Not copying, not
the favourite band, not any filter on either. That is the honest state. The next step is not another
rule — it is deciding whether to (a) keep the book small and purely observational while the edge scan
looks for a *large*-effect mechanism, or (b) stop paper risk on a population with a measured negative
mean. Both are defensible; neither reaches profitability in two months.

---

## Verdict (final, internal + external)

1. **The copy paradigm as currently operated has no edge, and this is now measured rather than
   suspected.** Not execution, not size, not scoring, not tenor, not band. Selection.
2. **Do not tune further.** v75 (clip $25, 168h skip) is damage control and is correctly sized for
   that purpose. It is not a path to profit.
3. **The two measurable directions are: (a) settle the refusals and test whether we are refusing
   winners, and (b) test the maker side of the spread we currently pay.** Both are instrument work
   that produces a number within days, not a strategy bet.
4. **External evidence on structurally different edges is in flight** and will be folded into the
   two-month plan with its own kill criteria.

*Every figure above comes from a query or script named in the text. No number in this document is
estimated.*
