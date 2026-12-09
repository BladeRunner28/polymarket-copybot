# Profit review — 2026-12-09

**Basis (declared on every line):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not
notional); hit = OUTCOME arm — the held token **is** `OutcomeReview.finalOutcome`'s winner (last review
wins), never the booked `realizedPnl>0` sign; clock = `openedAt` entry vintage; dedupe = first leg per
(bot,wallet,market,outcome); CI = **event-family**-clustered bootstrap (2000 draws) where the family is
`league-home-away`, because three markets of one game are not three independent bets. Fee = Polymarket
taker 5%·p·(1−p)·shares ⇒ **5%·(1−p) of dollars at risk**, netted in every ROI unless labelled gross.
Instrument committed with this file: `scripts/profit-fill-selection-20261209.py` (read-only, `mode=ro`).
Nothing applied. No RuleSet touched.

Population: 6,536 deduped settled legs, 5,018 labeled (76.8%). **Modern era = the 24 days since
2026-11-15**, the window where `DecisionJournal.priceAtDecision` exists: 654 legs, 550 C-200, **487
outcome-labeled intents over 473 markets, $6,095 of risk**. That 24-day window is the whole of this
review; the pre-modern era is used only as a control.

---

## 1. The correction: yesterday's "no edge anywhere" was an instrument artifact

Yesterday I closed with "there is no measured edge in this book, in either channel, on either side of
the price range." That was computed on **filled legs, scored on booked PnL** — the exit-policy sign.
`ccf051f4` measured the gap between that sign and settlement on the same legs: **45.5% EXIT vs 46.8%
OUTCOME** on the lane, and **34.6% vs 48.2%** on the all-legs population — a **13.6pp** difference. A
band ROI computed on the first number cannot answer a calibration question. Today's read uses the
second number and **all intents**, not only fills, because an unfilled intent still tells you whether
the price we would have paid was right.

Same tokens, four prices, one hit rate (44.4%, n=466, short-TTR lane):

- **wallet's own price (0.407): +12.21%** gross, ex-top-1 **+$290** — the signal is not one leg.
- **our decision-time price (0.419): +4.07%**, ex-top-1 −$42.
- **our resting limit (0.415): +5.09%**, ex-top-1 +$12.
- **booked on the 105 legs that filled: +$285.91 (+23.3%)**.

The copy lag from the wallet's price to ours costs **~8pp of ROI**, and it is the single largest
deduction in the chain. Everything after that is noise. That is what a copy-trading book looks like
when the signal is real but thin.

## 2. THE FINDING — the edge is band-localised, and it flipped sign in November

Modern era, all labeled intents, counterfactual at the decision price, net of fee:

| band | n | families | hit | mean p | cf ROI | ex-top-1 | family CI |
|---|---|---|---|---|---|---|---|
| <0.20 | 99 | 94 | 14.1% | 0.118 | **+2.91%** | −$201 | [−47.8,+70.2] |
| 0.20–0.40 | 205 | 171 | 27.8% | 0.313 | **−19.38%** | −$455 | [−39.0,+1.3] |
| 0.60–0.80 | 181 | 157 | **77.3%** | 0.685 | **+10.39%** | **+$173** | **[+0.5,+19.3]** |

Three things follow.

- **0.60–0.80 is the first cell in this book whose edge survives every cut I can apply.** +10.4% net,
  ex-top-1 still +$173 of +$179 (no single leg), **+14.41% after dropping the largest wallet** (n=69),
  and both halves of the window agree (+10.79% Nov 15–30, +9.59% Dec). Its break-even entry slippage
  is **+7.22c** — we could pay seven cents worse than the decision price and still break even. That is
  the one number that decides a thin-book question, and it is the only cell in the book with real
  headroom.
- **0.20–0.40 is the leak: −19.38% on 35% of modern risk**, ex-top-1 *worse* (−$455), both halves
  negative (−18.77 / −21.01), and its break-even slippage is **−5.00c** — negative before you even
  ask how bad the fill can get. Its family CI includes zero by 1.3pp, so I am not calling it proven.
  I am calling it a **−19% point estimate on n=205 that cannot be improved by any fill**.
- **Paired reallocation test** (0.60–0.80 minus 0.20–0.40, family-clustered): **+7.7 to +52.5pp,
  excludes zero.** That is the load-bearing statistic; the individual cells are weaker than the pair.

The sign flip is the part that decides the instrument question. Hit-rate excess vs the price paid, by
era, on the same bands:

- 0.20–0.40: **+4.1pp pre-modern (n=332) → −2.9pp modern (n=204)**
- 0.60–0.80: **+0.8pp pre-modern (n=385) → +9.1pp modern (n=182)**

The current wallet cohort is a **favourite-copying** cohort. It was not in September/October. Every
pooled-all-time band number in the repo averages the two regimes and describes neither.

## 3. What the fills actually cost — and the hypothesis that died

I came in expecting the resting bid to be adversely selected: we rest 0.3c under the market, so we
should only fill when the price falls through us. It is visible in the mark, **not in the outcomes**:

- filled (n=122): hit **44.3%** vs 42.4% break-even, +1.9pp, **+1h markout −3.11c**
- unfilled (n=365): hit **43.3%** vs 41.0%, +2.3pp, **+1h markout +0.24c**

The fill costs ~3.3c of mark, and buys back ~nothing in hit rate — but **it does not change the sign**,
and the filled and unfilled populations are the same bet. That kills the "adverse selection is eating
the edge" story (and therefore any taker-arm proposal built on it) for the book as a whole. A taker arm
is only defensible **inside 0.60–0.80**, where the 7.2c headroom exists and 75% of intents never fill.

## 4. The biggest single leak is not a band — it is the Kelly path

Modern era, filled legs only:

- **short-TTR lane: 105 legs, 49 wins (46.7%), +$285.91 on $1,225 (+23.3%)**
- **Kelly main path: 25 legs, 4 wins (16.0%), −$758.52 on $959 (−79.1%)**, average clip $38.4,
  every entry price ≤ 0.385
- post-v75 (from 12-03 12:05, after the $25 cap): **3 legs, 0 wins, −$39.02, avg clip $16.2**

Yesterday I wrote that the Kelly cell "is already fixed" because v75 capped the clip. The cap cut the
average clip 41.4 → 16.2 and **did not change the win rate at all**: 4/22 before, 0/3 after. The clip
was never the disease; the **admission** is. Kelly buys where its model says q>p, and in the modern era
those legs settle at a 16% hit rate against a 27% average price. Its counterfactual CI on the 21
labeled intents is **[−95.5, −12.0]** — **the only cell in the book whose loss CI excludes zero.**

That is the wrong bet, stated plainly.

## 5. Clip arithmetic: an approved rule that does not bind

Every lane leg is journaled at **$10.00**, but the booked size is band-mapped:

- <0.20 → **$20.00** (= 10 × longshot 2.0)
- 0.20–0.40 → $9.97
- 0.60–0.80 → **$9.92** (= 10 × **premium 2.0** × **band factor 0.5** × 0.992)

So the 2026-09-20 approved **halving of 0.60–0.80 is exactly cancelled by the v71 ≥0.60 premium tilt**:
the ruleset says half, the book books full. The monthly clip series proves when it happened — 0.60–0.80
lane clips averaged **$2.38 in October** and **$9.36 in November**. Any band-factor change on this band
is a no-op *on the nameplate* and a ×2 *in effect*; the operator has to read the net multiplier, not the
field. That is why R2 below is expressed as a net factor and not as "set the factor to 2".

## 6. In ladder units, honestly

Live lane flow is ~7.5 favourite-band intents/day and **1.9 fills/day**. At +10.4% and the maximum
$25 band clip that is **$47.5/day of risk → ~$5/day of profit**. To reach the $250 rung at this edge
you need either **50× today's fills at $25 clips** or **a ~$1,265 clip at today's fill rate** — 12.6×
the retired $100 rail and 50× the current band clip. **No sizing or band change reaches the rung.**
The rung is a flow problem. Saying anything else would be arithmetic theatre.

---

## Recommendations (ranked by expected value; Lane A = propose only)

**R1 — LANE A — HALT the C-200 Kelly main path (block it entirely, or at minimum its p<0.40 subset,
which is 25 of 25 modern fills).**
*Hypothesis:* the Kelly admission is anti-predictive in the live regime, so blocking it removes a
measured loss without removing any measured gain. *Measurement:*
`scripts/profit-fill-selection-20261209.py` §18 (booked, filled, modern era) and §2 `main` (outcome
counterfactual at three prices). *Decision rule:* block when the filled cohort's booked ROI < 0 **and**
its outcome-counterfactual CI excludes zero — both hold: −79.1% on $959, CI [−95.5,−12.0]. *Refutation:*
a forward main-path cohort of ≥25 filled legs with hit ≥ break-even − 2pp restores it. *Effect:*
+$32/day at the era's average clip, **+$6.5/day at the post-v75 clip** — the largest single dollar
figure in this review. *Cost:* 0h as a rule; ~1h if it needs a new skip field (there is no lane-scoped
skip today, only band-scoped).

**R2 — LANE A — Reallocate the lane: cap 0.20–0.40 at $5, and lift 0.60–0.80 to a NET ×2 ($20).**
*Hypothesis:* moving the same live risk from the −19.4% cell to the +10.4% cell raises PnL without
adding flow. *Measurement:* same script, §4/§13 (band ROIs, family CIs, paired test [+7.7,+52.5]pp),
§14 (realised-only rescale), §17 (the ×2×0.5 cancellation — the lift must be applied as a net factor).
*Decision rule:* apply the $5 cap now (leak-cut on a CI-includes-zero cell, so it is proportionate, not
a claim of edge) and the ×2 lift now at n=181/famCI [+0.5,+19.3]; go to ×5 ($50) only when a forward
0.60–0.80 cohort reaches **n≥60 with family-CI-low > 0**. *Refutation:* forward 0.20–0.40 (n≥40, joins
after 12-09) ROI > 0 → restore the band; forward 0.60–0.80 family-CI-low < 0 at n≥60 → cancel the lift.
*Effect:* **+$3.10/day** from the cap and **+$1.30/day** from the ×2, ~+$4.4/day combined; more only if
the forward gate clears. *Cost:* 0h (two rule fields, next RuleSet version).

**R3 — LANE R — pre-register a band-scoped taker shadow on 0.60–0.80.**
*Hypothesis:* 75% of the band's intents (136 of 181) never fill; taking at decision+≤2c captures them
with 7.2c of headroom, worth ~4× the current band profit. *Measurement:* same script §4/§5/§11 plus a
shadow that records the best ask at intent time and whether a marketable order would have filled; gate
on the family-clustered net ROI of the taken legs. *Decision rule:* forward **n≥40 taken-at-ask legs
with net ROI > 0 and fill rate ≥70%** → switch the band's lane execution to taker. *Refutation:*
net ROI ≤ 0 at n=40, or fill rate <70% at ≤2c. *Effect:* **+$4–5/day at $10 clips**, ~+$10/day after
R2's lift. *Cost:* 1–2h to instrument (shadow only; no execution change).

**IF YOU WEREN'T HERE:** I would stop the Kelly main path today. It is the only channel in the book
whose loss CI excludes zero, it loses at every price it trades, and cutting its clip 2.5× changed
nothing but the size of the loss. Everything else on this page is a $1–5/day decision.

## Reported contradictions (not quietly resolved)

- **The calibration table says 0.60–0.80 is negative** (−0.0666, z=−3.16 after `2b102ead`). My modern
  slice says +9.1pp. Both are outcome-basis; the calibration pools Sep–Oct, where the same band reads
  **+0.8pp pre-modern and +9.1pp modern** (§16). The pooled number describes a cohort that is no longer
  trading. I am not overwriting the table — I am saying it is era-pooled and should be read by era.
- **The standing baseline says >0.50 is where edge is negative (64.4% of acted trades).** That is not
  true of the modern era: 0.60–0.80 is the only CI-positive cell, and 0.20–0.40 is the negative one.
  Different population (all-lane, older clock), same table shape, opposite conclusion.
- **Yesterday's "the clip was the variable, not the band."** True of the population it measured — 28
  legs at ~$90 clips that the live lane no longer produces (it books $10–20). It is not true of the
  live channel, where clip is constant and band separates +10% from −19%.
- **Yesterday's "no further cut on the Kelly path (z=−0.7)."** The modern-era booked record is −79.1%
  on 25 filled legs and the counterfactual CI excludes zero. The z=−0.7 came from a clip-scoped sample;
  the channel-level record is worse.

## Instrument defect found while measuring (Lane B, not fixed here)

**63 of 654 modern settled legs (9.6%) have no `OutcomeReview.finalOutcome` at all**, and the ungraded
dollars are **exclusively Kelly-path losses**: 8 filled main legs, −$407.01, **0 wins**; the other 55
ungraded legs are unfilled lane/main intents at $0. Every outcome-basis rate in the repo — the
calibration table, `/performance`'s win rate, and §2–§4 of this file — excludes exactly the losing tail
of the main path. The rates are therefore *optimistic* about the Kelly path, which makes R1 a floor,
not a ceiling. Not repaired here because a backfill writes OutcomeReview rows (data, not instrument);
it needs its own card.

## Reproduce

```
python3 scripts/profit-fill-selection-20261209.py
```

§2 decomposition, §4 band arms, §5 break-even slippage, §9 clip by band, §10–§11 stability and
robustness, §13 family CIs and the paired test, §14 realised rescale, §15 fill selection by band,
§16 era sign flip, §17 clip arithmetic, §18 Kelly path, §19 ungraded legs.

Read-only throughout (`mode=ro`). No RuleSet row, no PnL mutation, no apply-v*.
