http://localhost:3013/drafts/profit-recs-20261128

# Profit review — 2026-11-28

**Every band in this book loses its entire edge at one cent of entry slippage.** Re-marked at +1c, the live resolved legs go from +4.7% to **−42.9%** and the book from +$21/day to **−$193/day**; the all-time cheap band goes +39.8% → +5.5%. Fillability is the one input that is unmodelled, and the whole measured edge is smaller than the tick it depends on. That is the finding; every sizing card in the queue is priced on the far side of it.

Instrument: **`scripts/profit-truth-basis.py`** (new today, `--selftest` PASS, §S1–S9), committed with this file. Basis on every line: cost = `simulatedPositionSize` = **dollars at risk**; PnL = `realizedPnl`; deduped first leg per (bot|wallet|market|outcome); DB `mode=ro`. Market-clustered bootstrap CIs, `n/a` below 6 clusters. **6,212 decided legs, $74,199 at risk.**

---

## 1. The one-cent cliff

Same resolved legs, same outcomes, every entry repriced +1c / +2c / +3c, dollars at risk held constant (§S9 — resolved only, because the (1−p)/p identity holds only there):

- **0.0–0.2** (304 legs, $8,388): **+39.8% → +5.5% → −3.0% → −10.1%**
- **0.2–0.4** (584): +11.5% → −10.4% → −13.1% → −15.6%
- **0.4–0.6** (688): −3.3% → −5.3% → −7.1% → −8.9%
- **0.6–0.8** (655): +3.1% → −12.8% → −14.0% → −15.2%
- **0.8–1.0** (189): +3.0% → −19.3% → −20.2% → −21.1%

On the live era the same arithmetic is worse: 670 resolved legs, **+4.7% booked → −42.9% at +1c** (§S5), because the wins that carry the live book are the cheapest entries — the ones whose payoff a tick destroys fastest.

The fill model already books our entries **0.83c below** the wallets we copy (2026-11-27 §E5), and the `profit-fill-never-reachable` card (not re-run today) records 96% of C-200's booked profit on legs the market never brought to our price in 24h. A model that claims to beat the market on the passive side, on the thinnest books in the system, is exactly the assumption a 1c cliff removes. **So the honest statement about the book is: it has no measured edge, it has a measured fill assumption.** Every band sign above is a statement about fills, not about wallets.

## 2. What the "headroom" statistic was actually measuring

Per leg, break-even hit = p is right. Across legs it cannot be averaged, because a win pays (1−p)/p and that is convex in p. The exact decomposition, resolved legs only (§S8):

> **ROI = M · hit_ntl − loss_ntl**, where M = dollars won / dollars risked by the winners

- **0.0–0.2**: 304 legs, $8,388, **24.0% of notional void**, hit_ntl 13.5%, M **7.57×**, loss_ntl 62.5% → **+39.8%**
- **0.2–0.4**: 584, $7,265, 19.0% void, hit_ntl 29.5%, M 2.13×, loss 51.4% → **+11.5%**
- **0.4–0.6**: 688, $6,417, **0.1% void**, hit_ntl 48.9%, M **0.97×**, loss 51.0% → **−3.3%**
- **0.6–0.8**: 655, $7,242, 14.7% void, hit_ntl 61.0%, M 0.45×, loss 24.4% → **+3.1%**
- **0.8–1.0**: 189, $3,367, 21.4% void, hit_ntl 71.3%, M 0.14×, loss **7.4%** → **+3.0%**

Two things fall out that the queue has never had:

- **The favourite bands do not make money by predicting; they make it because only 7.4% of their notional ever loses.** At 0.8–1.0 a win pays 0.14×, so the band is a bet on **voids and refunds**, not on accuracy. Any clip cap that flattens size in those bands removes the only thing holding them up — yesterday measured exactly that shape (+6.01% post-rule, −13.35% ex-top-1).
- **303 resolved legs ($5,182, 9.8% of resolved notional) booked exactly $0.** They are refunds/voids: capital returned, neither win nor loss. Every hit-rate table in the record uses `realizedPnl > 0`, which counts them as **losses** — and in the cheap band a quarter of notional is void, so its "17.6% hit" is the floor, not the rate.

That is why "negative headroom in every band" (2026-11-27) does not survive: it compares a count-weighted hit rate to a count-weighted price in a population where a fifth of the capital is refunded and the payoff is convex. **On the corrected decomposition only 0.4–0.6 is negative — and it is negative precisely because it is the one band with no refund escape (0.1% void) and a payoff multiple of 0.97×, i.e. a coin flip.**

## 3. The band cut, on outcome truth

Resolved-only, deduped, fine buckets (§S3). The only cells whose CI excludes zero are **two negatives and two positives, and the two positives are narrow**:

- **0.05–0.10**: 240 legs, hit 16.2% vs 7.2c paid, **+67.7%**, CI **[+6.0, +142.0]**
- **0.25–0.30**: 240 legs, hit 33.8% vs 27.4c, **+34.2%**, CI **[+11.2, +58.0]**
- **0.20–0.25**: 188 legs, hit 15.4% vs 22.3c, **−34.9%**, CI **[−54.5, −13.4]**
- **0.00–0.05**: 37 legs, hit 10.8% vs 3.8c, **−48.8%**, CI [−72.4, −23.6]

Everything from 0.30 to 0.95 is inside the noise, signs mixed. The 0.20–0.25 ↔ 0.25–0.30 inversion is not a calibration curve — it is two different populations of bet at the same price. **A bot that cannot tell those apart does not have a band model, it has a band habit.**

Live era, priced on its own resolved legs for the first time (§S5):

- all decided: **744 legs, $14,330, −0.2%**, CI [−12.5, +14.6]
- **resolved: 670 legs, +4.7%, CI [−10.5, +23.0]** → indistinguishable from zero
- **closed: 74 legs, −20.1%, CI [−31.4, −10.3]** → the only live cell whose CI excludes zero
- flow: **23.3 legs/day, $450/day of risk** — not the $68.70 in yesterday's brief, which was C-200 carried only

At +4.7% the live book earns **$21.30/day**. The 7-day ladder advance needs **$1,750**; the book risks **$3,150/week** and earns **$147/week**. It cannot advance by construction, and at the +1c re-mark it is **−$193/day**. The bar is not ambitious, it is arithmetically out of reach — which is why clip inflation keeps being proposed as if it were a growth lever.

## 4. Velocity: the lanes are not the same business

§S6, capital-days = dollars at risk × hold time:

- **C-200**: 2,432 legs, mean hold **35h**, **+$148.62 of PnL per $1k capital-day**. Open book: 18 bets, $309, **0 days** old.
- **STANDARD**: 3,780 legs, mean hold **316h** (9× longer), **+$2.52 per $1k capital-day** — **59× less productive**. Open: 95 bets, **86 days** old, +$125 unrealised.
- Decided-but-unbooked: **27 legs, $326, −$217, mean age 88d** (24 at ≤0.02 losing −$246; 3 at ≥0.98 worth +$30).

STANDARD also carries **62.1% of its risk above 0.50** against 24.7% for C-200. It is the lane where capital is parked and where the payoff is thinnest, and no band-level card in the queue prices that.

---

## Recommendations (ranked by expected value)

### R1 — LANE A, propose. No band gets more clip until its fills are reconciled to the tape inside 1c.
- **Hypothesis:** the band ROIs are a function of the fill model, not of the wallets: at +1c every band's edge is gone, and the live resolved book goes +4.7% → −42.9%.
- **Measurement:** `scripts/profit-truth-basis.py` §S9 (slippage ladder) and §S5 (live era); tape reconciliation from the existing `profit-fill-tape.py` and the `profit-fill-never-reachable` card.
- **Decision rule:** fund a band only when its **tape-confirmed** entry slippage has median ≤ +1c on ≥100 legs **and** its reachable-basis ROI stays ≥ 0 at the booked price. Below that no clip change is measurable, so none is justified.
- **Refutation:** the tape shows median slippage ≤ +0.5c on ≥100 legs in a band and that band's reachable ROI stays ≥ +10% → the fill model is calibrated there, R1 is withdrawn for that band and its up-size card may proceed.
- **Expected effect:** it blocks the loss the queue is about to authorise. Funding 0.6–0.8 at 10× its 18.2% share of $450/day, on a −12.8% re-marked band, is **≈ −$735/week**; 0.8–1.0 is worse. **Cost: 2h** (one join against the tape; no RuleSet field).

### R2 — LANE A, propose. Block 0.40–0.60 lane-wide. Do not chase 0.20–0.25.
- **Hypothesis:** 0.40–0.60 is the only band negative on every basis — outcome truth −3.3% on 688 legs / $6,417, C-200 mark basis −14.4%, STANDARD closed −5.8% — and it is uniquely unable to earn a refund (0.1% void, against 14.7–24.0% elsewhere), with a payoff multiple of 0.97×.
- **Measurement:** §S8 (M, void share, loss share), §S1 (mark basis by lane), §S3 (fine buckets −7.2% / −5.1% / −3.4% at 0.45–0.60).
- **Decision rule:** block if outcome-truth ROI ≤ −3% **and** M < 1.0 **and** void share < 5% **and** the mark basis agrees in sign. Reads −3.3% / 0.97× / 0.1% / agrees. Explicitly **not** a bucket cut: 0.20–0.25 reads −34.9% but sits between +34.2% (0.25–0.30) and +11.6% (0.35–0.40), which is fitting a bucket, not a band.
- **Refutation:** live-era 0.40–0.60 outcome truth ≥ 0 on ≥150 deduped legs, **or** its void share rises above 10% (i.e. the band starts getting refunds the way its neighbours do) → withdraw.
- **Honesty flag:** this ROI's market-clustered CI **includes zero**. The case is the agreement across two bases plus a structurally neutral payoff, not a significant point estimate — do not approve it as though the CI were negative. **Expected effect ≈ +$5/day** (+$910 per measured book); its real value is removing 1,936 legs of coin-flip risk. **Cost: 1h.**

### R3 — LANE B, done in this commit. Instrument, and three corrections to the record.
- `scripts/profit-truth-basis.py` §S1–S9 with `--selftest` PASS: basis split, the count-vs-notional weighting defect, fine-bucket outcome truth, era cut, live-era pricing on resolved legs, capital-day velocity, payoff decomposition, slippage ladder. Nothing applied; no RuleSet read or write.
- **Correction 1:** 303 resolved legs / $5,182 (9.8% of resolved notional) book exactly $0 and are counted as losses by every `realizedPnl > 0` hit rate. Cheap-band void share is 24.0%, favourites 21.4%. Re-state any hit rate on a win/loss/void three-way split before it is used as a threshold.
- **Correction 2:** "negative headroom in every band" (2026-11-27) is a weighting artifact (§S8). Replacement statistic: ROI = M·hit_ntl − loss_ntl.
- **Correction 3 (baseline):** "the stale-exit block is scoped `botId === "BANKROLL_200"`" is stale — `scripts/update-pnl.ts:290` has a STANDARD rail, inert because **v70 retired it** (`standardStaleExitHours: 0`; measured cost −$831.70; refutation pre-registered as ≥20 cap blocks in 30 days). Do not re-propose it. And the baseline's "1,269 open legs / 357 distinct bets" does not reproduce: the open book is **381 legs / 113 deduped bets** (95 STANDARD, 18 C-200).
- **Cost: 0h.**

---

## IF YOU WEREN'T HERE:

I would put **one number on every pending sizing card — the band's ROI at +1c — and kill the cards where it is negative**, which is all of them except the cheap band, where it is +5.5% and dies at 2c. I would not resize anything today: the book's edge is currently narrower than the tick it would be filled at, and the queue has been arguing about multiples of a quantity that is zero.

---

## What I could not measure, stated as negatives

- **The live era cannot decide anything yet**: 670 resolved legs, +4.7%, CI [−10.5, +23.0]. At 23.3 legs/day, ~1,500 resolved legs (≈8 weeks) are needed for a ±10pp interval.
- **Slippage here is a re-mark, not tape evidence.** §S9 is arithmetic on booked entries; R1 is what would turn it into evidence about fills.
- **STANDARD's fill basis is still 0/10,067 adjudicated** (tenth day). Every STANDARD number is conditional on the fill model having existed at those prices.
- **Exit policy not re-tested.** v70's retirement stands on its own measurement; §S5's live closed class (−20.1%, 74 legs) is too small and too selected to reopen it.
