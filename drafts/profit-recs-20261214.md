# The lane that trades is not the lane that holds — and its one CI-positive cell is sized at half the quiet one's clip

http://localhost:3013/drafts/profit-recs-20261214

**Date:** 2026-12-14 07:40 CST · **RuleSet in force:** v77 (applied 2026-12-13 07:06:42)
**Instrument (committed with this file):** `scripts/profit-20261214.py` — read-only, four self-checks PASS
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk. Level = one deduped bet
(first leg per bot|wallet|market|outcome). CIs are market-clustered bootstraps (2,000 draws, fixed seeds).
Excess = **hit(outcome) − mean entry price** on `OutcomeReview.finalOutcome` (100% labelled in this cell).
The identity for a BUY is exact: break-even hit rate **is** p; expected ROI = hit/p − 1.

---

## 0. The one number

**C-200 short-TTR 0.60–0.80 is the only band in the active lane whose price-vs-hit gap is CI-positive
in both the 30-day and 90-day windows:**

```
30d   n=208  hit 77.4%  px 0.687  excess +8.72pp  CI [+2.77, +14.36]
90d   n=439  hit 73.1%  px 0.685  excess +4.58pp  CI [+0.31,  +8.55]
life  n=593  hit 72.5%  px 0.689  excess +3.59pp  CI [−0.06,  +7.25]
```

It books **$9.68/clip**. The 0.0–0.2 cell — whose 30d excess is **+2.77pp, CI [−3.09, +9.50]**
(CI includes zero, point estimate a third as large) — books **$19.75/clip**. The best-measured cell in
the lane that actually trades gets half the clip of the noisiest one. That is the allocation defect
today, and it is the opposite of what v77's clip map implies.

---

## 1. The book changed shape; the prior briefs answer the old shape

The open book is still 98% STANDARD, **but the flow is not**:

| book | legs | cost (dollars at risk) | MTM |
|---|---|---|---|
| OPEN STANDARD | 289 | $3,116.88 | +$670.50 |
| OPEN C-200 | 9 | $51.49 | −$21.85 |
| **24h flow STANDARD** | **1** | **$18.00** | — |
| **24h flow C-200** | **19** | **$100.70** | — |

STANDARD is never sent a short-TTR copy (`scripts/score-trades.ts:824`), and the short-TTR lane is
essentially the entire copy funnel: C-200 settled bets are **1,960 short-TTR vs 811 main** (2,771 total),
and 12 of 19 C-200 legs opened in the last 24 h are short-TTR. So "98% of the open book is STANDARD"
is a legacy inventory fact (mean age >120 d), not the lane being allocated. The question that matters
is what the short-TTR lane earns per band — and this is the first read split that way.

---

## 2. The active lane by band, on the basis that needs no cost convention

```
band      clip 30d   excess life              excess 90d              excess 30d
0.0–0.2   $19.75     +4.93 [+0.69,+9.46]      +3.69 [−0.65,+8.21]     +2.77 [−3.09,+9.50]
0.2–0.4   $ 9.59     +1.25 [−2.68,+5.13]      −0.05 [−4.46,+4.42]     −2.02 [−8.07,+4.43]
0.4–0.6   $ 6.63     +1.36 [−3.18,+5.81]      −0.64 [−6.01,+4.70]     n=3
0.6–0.8   $ 9.68     +3.59 [−0.06,+7.25]      +4.58 [+0.31,+8.55]     +8.72 [+2.77,+14.36]
```

Life: 0.0–0.2 is CI-positive historically but its 30d excess is a third of 0.6–0.8's and its CI
includes zero. 0.2–0.4 (the $5-capped cell, 208 bets) is negative over 30d and flat over 90d. 0.6–0.8
is the only band positive in all three windows and CI-positive in the two recent ones. **Every band
except 0.0–0.2 is sized $6.6–9.7**; only the lottery cell gets $19.75. The v77 band machinery is
working mechanically — the short-TTR base $10 × premium 2.0 × `c200BandSizeFactor 0.5` = $9.92 — but
the 0.5 band factor exactly cancels the approved ×2 premium, so the strongest recent edge is funded
at 1×.

---

## 3. The fill split, reported honestly (not bundled)

The 30d cell is 208 legs = **56 filled + 152 unfilled**, and the signal's excess lives in BOTH classes:

```
30d FILLED    n=56   hit 76.8%  px 0.688  excess +7.95pp  CI [−3.18,+18.00]
              money: cost $545.72  pnl +$46.15  ROI +8.46%  CI [−8.84,+24.96]
30d UNFILLED  n=152  hit 77.6%  px 0.686  excess +9.00pp  CI [+1.67,+15.57]  (booked $0)
```

Selection is **not** adverse in this cell (unlike the 0.2–0.4 cheap-tail story) — the never-filled
legs read *higher* excess than the filled ones. Life splits three ways: 100 filled (+5.91pp
[−2.82,+14.53], money +5.21% [−8.50,+18.06]), 246 unfilled (+5.70pp [+0.35,+11.22]), and **247 NULL
never-stamped legs at +0.54pp [−5.45,+6.43]**. The NULLs are why the lifetime point estimate is only
+3.59pp; the recent (30d) window has no NULLs.

So the claim that survives scrutiny is the *30d all-intent* excess (CI-positive, n=208); the
*filled-only* subset is positive point but its CI spans zero. I am not hiding one behind the other —
the recommendation below is priced on the filled subset and refuted on filled-only data.

**Fillability / break-even entry slippage:** break-even entry = hit rate **77.4c** vs 68.7c paid =
**+8.7c of headroom** — nearly 90× the ~0.1c paper fill credit. A few cents of slippage does not
threaten this cell; the threat is estimation error, which is what the refutation is built on.

Robustness (30d): **205 markets for 208 bets** (one bet per market — no event concentration); ex-top
wallet +12.24pp [+2.90,+20.65] (n=78), ex-top-2 +18.21pp [+6.94,+27.72] (n=45); the largest wallet
0x885ffdf3 supplies 130 bets at +6.61pp [−1.06,+13.95] but only **−0.41% realized ROI** (its money is
flat, its outcome excess is positive). Both months agree: Nov +8.86pp [+1.06,+16.68], Dec +8.52pp
[−1.22,+17.43].

---

## 4. Contradictions and corrections (stated, not buried)

- **The 2026-12-13 "×2 stays off" rested on a number that does not reproduce.** That brief quoted
  C-200 0.60–0.80 life excess **−4.79pp CI [−9.3,−0.5] (453 legs)**. Replicating its population
  definition (fillStatus != `unfilled`, life) on today's DB gives **n=347, +2.09pp CI [−2.77,+6.87]** —
  not −4.79pp, and not CI-negative. The excluded class (246 never-filled legs) is **+5.70pp
  [+0.35,+11.22]**. The sign is positive in every population I can construct from the table. The
  2026-12-12 read (+9.71pp [+0.48,+18.34], n=87) is the one that agrees with today's direction.
  Caveat that travels: the 12-13 population also carried 453 legs; I get 347 for fs != unfilled and
  593 with NULLs included — the residual gap is a label/dedupe difference I could not identify.
- **STANDARD <0.20 does not read CI-positive today.** 2026-12-12 quoted +7.20pp [+0.31,+15.10]
  (n=143); today per-bet dedupe gives **+3.86pp [−0.93,+9.25]** (n=289), 90d +2.85pp [−3.96,+10.36],
  30d −0.20pp [−9.82,+12.54]. Under my convention the "STANDARD cheap edge" is not licensable; I am
  not picking the friendlier number.
- **STANDARD 0.4–0.6 "only CI-negative band −7.67% [−14.48,−0.89]":** today life **−5.86% CI
  [−12.24,+0.55]** (1,212 bets, $15,917, −$932) — negative point, CI includes zero; the skip stays
  in place regardless (30d has 0 bets there).
- **The measured baseline "trades above 0.50 have negative edge"** is a pooled historical read
  dominated by main-path legs and older regimes; on the active short-TTR lane, 0.60–0.80 is the one
  cell whose recent excess is CI-positive. I looked at the population myself before contradicting it.

---

## 5. Axes checked and found empty today (so they are not re-derived tomorrow)

- **Capital velocity / stranded open book.** Unchanged from yesterday: 289 open STANDARD legs,
  $3,116.88, MTM +$670.50; the ≤0.03 marked bucket (132 legs / $1,308) blocks no gate
  (C-200-scoped exposure gate; count cap 1,300 vs 289). $0.00/day.
- **STANDARD 0.0–0.2 money ROI** is +44.02% life CI [+1.14,+91.55] (306 bets, $3,719, +$1,637) but
  its outcome excess is only +3.86pp (CI includes 0) and 30d excess is −0.20pp, and it receives
  ~1 STANDARD leg/day. The ROI is skew (ex-top-5 falls to +13.6%); not a sizing license.
- **STANDARD 0.6–0.8 30d is CI-negative on money** (−25.43% CI [−48.21,−0.99], 39 legs, $380) but the
  lane is legacy flow (1 leg/day) and the cell has no current admission path (STANDARD skips
  short-TTR and 0.4–0.6). No rule.
- **Main-path 0.2–0.4** filled remains negative (30d −35% on 31 bets before the cap; now $5-capped by
  v77). Already handled by the live rule.
- **TTR floor, drift/spread/confidence gates, wallet promotion:** yesterday's refusals counterfactual
  (all refused flow worse than accepted; TTR +7.0pp is one wallet) stands. No re-litigation.
- **Ladder / STANDARD reachable basis:** already queued (apr-rec-6500cb0a38fe, apr-rec-c897897a2c76);
  not re-raised.

---

## 6. Recommendation (ranked by expected value — one)

### R1 — LANE A — restore the net ×2 premium on C-200 short-TTR 0.60–0.80

- **Hypothesis.** The 0.60–0.80 short-TTR band's hit rate exceeds the price paid by a positive,
  non-wallet-specific margin, so doubling its clip raises expected daily P&L without adding risk to
  any cell whose excess is negative or flat.
- **Measurement.** `scripts/profit-20261214.py` §B–§E. Reads `prisma/dev.db` read-only (mode=ro);
  population = 2,771 settled C-200 deduped bets, of which 1,960 short-TTR; the 0.60–0.80 cell is 593
  bets (100 filled, all 593 outcome-labelled). Change: RuleSet field
  **`shortTtrPremiumBandFactor` 2.0 → 4.0** — a lane-scoped field read only by the short-TTR branch
  (`score-trades.ts:1378-1381`), so main path and STANDARD are untouched; net clip becomes
  $10 × 4.0 × 0.5 = **$19.84** vs $9.92 today. One value + apply + boundary probe, ~1h.
- **Decision rule.** Apply (after operator approval) and keep while the post-change 0.60–0.80
  short-TTR sample holds **filled ROI ≥ +5% and excess ≥ +3pp** over the next ≥100 filled legs
  (≈60 days at the current 1.9 filled legs/day, or sooner if flow grows). **Revert** (`4.0 → 2.0`)
  if that sample reads filled ROI ≤ 0 or excess ≤ 0, or if fewer than 30 filled 0.60–0.80 legs
  arrive in 30 days (the clip change did not reach).
- **Refutation.** (a) If the next 100 filled 0.60–0.80 short-TTR legs show hit ≤ price (+0pp), the
  30d +8.72pp was a label/population artifact and the ×2 is withdrawn. (b) If the lifetime NULL
  class (+0.54pp) turns out to be the representative one and the 30d unfilled +9.00pp does not
  persist in live flow (forward 0.60–0.80 legs' outcome excess ≤ +1pp), withdraw. (c) If v77's
  pre-registered 0.4–0.6 exit test (`apr-rec-6897b1c880fc`) shows the short-TTR lane's hit-vs-price
  gap is a labelling artifact across bands, withdraw this alongside it.
- **Expected effect.** On the last 30d filled basis: the cell deployed **$18.2/day** of filled
  notional and earned **+$1.54/day** (+$46.15 / 30d at +8.46%). Doubling the clip doubles that
  filled notional → **+$1.5/day** at realized rates, **+$2.3/day** if the filled subset earns the
  excess-implied ~12.7% ROI. Small in absolute dollars because v77 shrank the lane to ~$100/day of
  flow; it is nevertheless the only positive, CI-bearing measurement in the lane and it costs one
  field. **Cost: ~1h.**
- **Relationship to prior asks.** This is the "×2 half" of the approved band reallocation
  (`apr-rec-d5ab443172b8`) that was later HELD (`apr-rec-7d41ce64b3ea`, "wallet bet not price bet").
  The hold's own load-bearing number (the −4.79pp life excess) does not reproduce today, and the
  top wallet now reads +6.61pp excess on 130 bets (ex-top-wallet +12.24pp). The operator can decline
  — the item is decided afresh on today's measurement, not applied.

**No second recommendation.** Nothing else computed today clears the bar: the remaining cells are
either CI-including-zero / negative, already fixed by v77, already in the approvals inbox, or blocked
by flow arithmetic (20 legs/$118.70 a day cannot reach $250/day at any observed edge). A change that
is not supported by a CI excluding zero would be an opinion, not a finding.

---

## 7. IF YOU WEREN'T HERE

I would apply the `shortTtrPremiumBandFactor 2.0 → 4.0` change and let the forward bar reverse it.
The active lane's best-measured cell is funded at half the clip of its noisiest one, and the prior
"hold the ×2" was resting on a life-excess number that does not reproduce from the database (my
replication: +2.09pp, not −4.79pp). With a +8.7c break-even slippage headroom and 205 markets for
208 bets, the risk is the estimate's sample, not the fills — which is exactly what a pre-registered
100-leg revert bar prices.

---

## Reproduction

```
python3 scripts/profit-20261214.py
```

Read-only (`file:prisma/dev.db?mode=ro`), no writes, no RuleSet touched. Self-checks at the end of the
script: cell partition + label coverage, lane partition, dedupe uniqueness, cost reconciliation — all PASS.
Environment note: `python3` (system 3.9) has a broken numpy here; this script is numpy-free.
