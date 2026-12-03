http://localhost:3013/drafts/profit-recs-20261203

# Profit review — 2026-12-03

**I went looking for the next rule and found three, then killed all three on their own data. The honest
answer today is: no new entry filter survives — and the one thing actually costing money is a rule
that was approved 24 hours ago and still is not in the live RuleSet.**

Cost basis on every line below: `PaperTrade.simulatedPositionSize` = **dollars at risk**, never a share
count. Level = one deduped bet (first leg per bot|wallet|market|outcome). Era = the admitting
`DecisionJournal.ruleSetVersion >= 68`. Instrument: `scripts/profit-capital-day.py` (new, `--selftest 6/6`,
committed with this note).

---

## 1. The filled C-200 book decomposes into exactly three cells

The lane's live era is 197 **filled** legs / $3,980 at risk / **−$765.90 (−19.25%)**. It is not a smear.
It is three pieces (§S8):

| cell | legs | $risk | PnL | ROI | clustered CI95 | ex-top-3 | wallets |
|---|---|---|---|---|---|---|---|
| clip ≥ $60 (**v74 blocks**) | 17 | $1,700 | −$822.10 | **−48.36%** | [−95.2, +33.9] | −95.4% | 10 |
| clip < $60, spread ≤ 2c | 133 | $1,668 | **+$252.40** | **+15.13%** | [−22.7, +63.2] | −15.9% | 22 |
| clip < $60, spread > 2c | 47 | $612 | −$196.20 | **−32.09%** | **[−59.2, −1.7]** | −52.1% | 7 |

Unfilled legs (484, +$343.30) are excluded: a leg with no print is a bet we never placed, and its
non-zero rows are the stamp false-negatives already raised on 12-02.

Read the table as a trader:

- **v74 landed on the right cohort.** Its class is the entire loss and it now admits zero legs
  (max clip since v74 = $50). But the class's CI *includes* zero and it had 0 wins in 17 — it is a
  variance stop, exactly as its own field docstring says, not a measured edge.
- **The +15.13% "good" cell is one leg.** Remove the single best leg and it reads **−0.95%**;
  remove five and it is **−25.41%**. There is no edge in the tight residual.
- **The −32.09% cell has the only CI in the book that excludes zero.** That is what I tried to ship.
  It does not survive §2.

## 2. Why the spread cap is not a rule: the effect does not replicate across wallets

I built the case for a C-200-scoped 2c spread cap on that −32.09%. Then I ran the within-wallet test
(§S9), the only identification that separates "wide books are bad" from "this wallet is bad on wide
books". Two wallets carry ≥10 filled wide legs:

| wallet | tight ≤2c | wide >2c | gap |
|---|---|---|---|
| `0x885ffdf3…` (31 of 47 wide legs) | 32 legs, **+$364 (+106.8%)** | 31 legs, **−$220 (−57.4%)** | 164pp |
| `0x17dd123a…` (11 wide legs) | 13 legs, −$35 (−7.3%) | 11 legs, −$10 (−9.3%) | 2pp |

One wallet shows a 164-point gap, the other shows nothing. **The effect is wallet-specific, not a
spread effect**, and a global 2c cap would block 16 legs from the other 21 wallets that earned +10.6%.
An interaction measured on one wallet is too thin to ship and too large to ignore — which is a state
to hold open, not to resolve by fiat.

I also tested the version a trader would prefer, spread **relative to price** (§S6, clip < $60):
≤2% → −8.58%, 2–5% → −6.33%, 5–10% → **+31.93%**, >10% → −2.11%. Not monotone, so the relative form
is refuted outright. Absolute cents is the right unit (our screen edge is measured in probability
points) and the absolute form is wallet-confounded. **No spread rule is justified today.**

## 3. Why a performance brake is not a rule either: the book mean-reverts

The tempting clamp — "stop when the trailing record is negative" — is anti-predictive (§S7,
live era, trailing 60 legs vs the next 20, 620 overlapping windows):

- trailing ROI < 0 → next-20 mean ROI **+4.1%** (338 windows)
- trailing ROI ≥ 0 → next-20 mean ROI **−3.6%** (282 windows)
- Spearman(trailing, forward) = **−0.265**; STANDARD the same shape at **−0.515**

A kill switch on realised performance would have cut the book at the start of its better stretches.
The book's leg-level PnL is noise with negative autocorrelation. **No brake.**

## 4. Where the money actually went, in one line

C-200 monthly: Sep **+38.7%** on $10,436 · Oct **+32.0%** on $5,121 · Nov **−1.4% on $12,771** ·
Dec **−12.4%** on $644. November traded **2.5× October's notional at a −34pp worse return**. Volume is
not the constraint and never was; the copied edge left while the flow grew. The 7d ladder reads
**$69.24 vs $1,750 (4.0%)** — and after v74 plus every candidate above, the residual book is +$252 on
133 legs that is one leg deep. **This is not a tuning gap. It is a signal-source gap**, and the next
real move is a different source of signals, not another threshold.

Capital, for the record (§S1/§S5): C-200 has **12 open bets / $400** against an exposure cap near
$3,447 and turns **$380 capital-days/day** at 0.9-day holds — under-deployed but correctly so, since
the marginal leg has no measured edge. STANDARD carries **84 open bets / $1,140 at 83.4 weighted days**,
92% of it older than a week, 76% older than a month: 95,099 stranded capital-days against 43,982
consumed by the last 30 days of finished legs. The 168h whole-book exit replay already closed
NO-CHANGE (−$763 PnL for −78% capital-days), so I am not re-proposing it.

---

## Recommendation (one, and it is an execution decision, not a new measurement)

### R1 — LANE A, decision needed: **apply or void `c200MaxTimeToResolutionHours = 168` today.**

- **Hypothesis:** the field was approved on 2026-12-02 inside a 5.26-second batch, has been absent from
  the live RuleSet for 24h, and the cohort it targets is still receiving flow — so "approved" is
  currently costing money without deciding anything.
- **Measurement:** `scripts/profit-capital-day.py` §S1 (3 open C-200 legs / **$300** today at px
  0.054–0.059, ttr 2,989h and 16,960h: Rams-2027, Buttigieg-2028, Shapiro-2028) and §S8 context; the
  class's booked record from 12-02 stands at **22 legs / $1,322 / −$285.22 (−21.6%)**, CI excluding zero
  (`scripts/profit-longdated-clip.py` §S4/S5). RuleSet v74 `rulesJson` has **both**
  `c200MaxTimeToResolutionHours` and `c200BandClipCaps` absent — read directly today.
- **Decision rule:** apply if the class is ≤ −10% over ≥ 20 legs. It is −21.6% on 22. Rule says apply.
- **Refutation:** the next **20 forward ≥168h legs earning ≥ 0**, or **≥ 50% of them resolving**
  (which would mean the ttr snapshot is stale at entry and the boundary is mis-measured) — either
  withdraws the field.
- **Expected effect:** +$2.04 … +$6.86/day on the class's CI-bounded pace (35.3d era), and it stops
  0.65 legs/day of capital that sits 93h+ median and mostly never resolves. **Cost: 1h.** If the 12-02
  batch is voided instead, say so and the card retires — leaving it approved-but-unapplied is the only
  option with no decision in it.

## NO-CHANGE verdicts (each with the number that killed it, so no later job re-proposes it)

1. **Spread cap 2c — REFUTED** by §S9: one wallet shows a 164pp tight/wide gap, the second wallet that
   qualifies (11 wide legs) shows 2pp. Re-open only when a **second** wallet reaches **30 filled wide
   legs** and also shows a ≥20pp tight-vs-wide gap.
2. **Trailing-performance brake — REFUTED** by §S7 (Spearman −0.265 / −0.515, forward ROI *higher*
   after losing windows). Do not propose a kill switch on realised PnL without a persistence read first.
3. **Scaling the tight residual (+15.13%) — REFUTED** as an edge: ex-top-1 −0.95%, ex-top-5 −25.41%.
   The bar to scale remains the one on the card: ≥150 forward tight legs with ex-top-10 ROI positive
   and a clustered CI excluding zero.
4. **Re-proposing the STANDARD 0.4–0.6 band cut — pointless.** `c200SkipBandRange = "0.4-0.6"` (v62)
   hard-skips it for both lanes; the live-era reach is zero. The −7.67% figure is history, not a lever.

---

## IF YOU WERE NOT HERE:

With Lane A authority I would **apply `c200MaxTimeToResolutionHours = 168` this morning and change
nothing else** — it needs no new data, it is already approved, and three legs of its cohort are open
right now. Everything else I could build today died on its own tail or its own interaction term, and
shipping any of it would be fitting a rule to 1–3 legs. If the 12-02 batch is void, void the field with
it; the state that cannot continue is "approved, unapplied, still bleeding".

With the authority I do have (Lane B) I shipped the velocity instrument that makes this visible:
`scripts/profit-capital-day.py` now prints capital-days, the filled/unfilled split, the three-way clip×spread
decomposition, and the persistence test that killed the brake — so the next review starts from a
measured denominator instead of another headline ROI.

## What I could not measure, stated as negatives

- **No cell in this book has a demonstrated positive edge.** The tight residual's +$15.13% is one leg;
  the only CI-negative cell is one wallet. Both statements are in the committed §S8 output.
- **The spread at entry comes from the last `MarketSnapshot` at or before `openedAt`**, so its age is
  whatever the collector cadence allowed (≤30 min). A fast market can move a bucket between the
  snapshot and the fill; §S8 uses the same table the decision path reads, not a reconstruction.
- **`fillStatus` is populated on C-200 only.** STANDARD's live-era 202 legs are all NULL, so the
  filled/unfilled split cannot be measured on that lane and §S8 prints only what exists.
- **The auto-tuner cannot reach this verdict.** `src/lib/rule-updater.ts:82` splits spreads at
  `maxSpread × 0.6` = 3.6c and moves in 0.8× steps; `maxSpread` has been 0.06 since v60 (73 days).
  At a 3.6c split the "wide" class is 21 legs and the comparison dilutes both lanes. Left untouched —
  changing a tuner threshold is Lane A and the evidence above does not support a specific value.
- **Not re-tested:** gate tuning (two NO-CHANGE reads), exit policy (v70 retirement + the 168h replay),
  wallet selection (FDR audit: 0/25 track wallets survive correction, the set beats its bands by only
  +2.59pp — which is smaller than one 2.5c spread), the per-market leg cap (three-clause NO-CHANGE),
  the 0.20–0.40 short-tenor cell (CI includes zero).

Lane B only in this run: one new read-only instrument. No RuleSet read/write, no prisma write, no
`apply-vNN.ts` run, DB opened `mode=ro`. RuleSet remains **v74**; `c200MaxTimeToResolutionHours` and
`c200BandClipCaps` remain **absent** — verified by `json_extract` on the live row today.
