# Plan: two $1,500 lanes to profitability, 50% profit roll-back

**Date:** 2026-12-06 · **Author:** Hermes · **Status:** Lane A proposal — needs approval before any live change
**Operator directive:** breakeven is not acceptable; each lane runs on **$1,500** of initial capital;
**50% of profits roll back** into its capital pool.

---

## 1. The baseline is worse than anything we have been reporting

Our book has been quoting a number that includes legs we never bought. Fill verdicts on the live era:

| verdict | legs | notional | booked PnL | what it means |
|---|---|---|---|---|
| **filled** | 209 | $4,309 | **−$1,037.83** | **what we actually bought — −24.1%** |
| unfilled | 560 | $10,544 | **+$366.14** | never traded; this credit is fictitious |
| NULL | 464 | $5,899 | −$250.80 | unadjudicated |

**The real fill-verified result is −24.1% per leg, not −18.4%.** Every plan begins from there.

## 2. What "profitable" has to mean at $1,500, arithmetically

With 50% of profit rolled back, capital grows at half the profit rate. The bar to **double $1,500 in
12 months** is **+0.190%/day**, i.e. **$5.70/day**, i.e.:

| leg count/day | required edge per leg |
|---|---|
| 18 (today) | **+1.27%** |
| 40 | +0.57% |
| 60 | +0.38% |

**Volume is a first-class objective, not an afterthought** — doubling the leg count halves the edge
required. What each edge rate delivers:

| edge/leg | 18 legs/day | 40/day | 60/day |
|---|---|---|---|
| +0.5% | $2.25/d, x2 in 30.4mo | $5.00/d, 13.7mo | $7.50/d, 9.1mo |
| +1.0% | $4.50/d, 15.2mo | $10.00/d, 6.8mo | $15.00/d, 4.6mo |
| +2.0% | $9.00/d, 7.6mo | $20.00/d, 3.4mo | $30.00/d, 2.3mo |
| +3.0% | $13.50/d, 5.1mo | $30.00/d, 1.0% | $45.00/d, 1.5mo |

**Swing required from −24.1% to +1.27% = 25.4pp.** That is the size of the problem.

## 3. Why this cannot be a selection plan

Every apparently positive cell in this book has now been tested for robustness. All of them die:

| candidate | headline | after removing the top winner |
|---|---|---|
| sports category | +14.6% net, 82 legs | **−16.6%** (one $100 longshot paid +$548) |
| $20–59 size tier | +33.6%, 25 legs | **−$59.49** |
| 0.80–1.0 favourite band | +16.5%, 26 legs | −4.23% on 1,348 legs when re-measured |
| 0.90–1.0 refusals | −0.9pp, 330 legs | CI [90.3%, 95.8%] contains break-even |

Plus **four independent nulls on wallet selection** (our own ρ=+0.048; external split-half Spearman
0.011 on 24.2M legs; best past decile −4.7% out of sample; Akey et al. persistence "modest").

**Conclusion: there is no positive cell to concentrate on. The plan must change the MECHANISM, not the
selection.**

## 4. The plan

### Phase 0 — make the numbers true (week 1–2) · blocks everything

Nothing below can be judged on today's ledger. Required:
1. **Book the taker fee** (columns + backfill + EOD line). Currently `src/lib/fee.ts` says "NOT WIRED"
   and every figure is gross by ~2.15% of notional.
2. **Book the fill verdict** so `unfilled` legs stop crediting PnL. That single change moves the
   reported baseline by $366 of fiction.
3. Retire the dead in-book queue behind a $25/day evidence bar.

**Gate:** fill-verified PnL reconciles to SQL to the cent; fee populated on 100% of settled legs.
**No Phase 1 measurement is valid before this.**

### Phase 1 — C-200 becomes a MAKER lane (week 2–8) · $1,500

This is the only untried mechanism with a documented large effect. Every large-sample study finds
makers beat takers — Becker 72.1M trades (+1.12% vs −1.12%), Akey et al. (maker volume share the
strongest predictor, +9.0pp/SD), Whelan (−9.64% vs −31.46%). **Our book is the taker side, and the
taker side is the documented losing side.**

Concretely: **rest post-only quotes in WIDE books only** (spread > 5c), minimum size, never cross.
External measurement for that regime is **+4.7c/share** — on a $25 clip at 0.50 that is ~9% of the
clip. Our fee goes to **zero**, and we stop paying the 1.68c mean spread.

Why wide books only: the same external study finds back-of-queue makers in tight books (84% of volume)
lose **−0.33c/share**. Tight books are where we currently trade. That is not a detail, it is the
whole experiment.

**Kill criterion (pre-registered):** at **≥300 filled maker legs**, if net-of-fee PnL/leg is **≤ −10%**,
the copy mechanism is declared dead and the lane is retired. **Success criterion:** net/leg ≥ +1.27% at
≥18 legs/day, or ≥ +0.38% at ≥60 legs/day.

### Phase 2 — ML is re-pointed at FILL TOXICITY, not outcomes (week 4–12) · $1,500

ML's present target is unwinnable and should be abandoned: price-only AUC is **0.7292** against a best
model **0.7339** — a **+0.005** headroom. Price already contains the outcome signal. And the live gate
is **inverted** (keeps 1,453 legs at −$0.535/leg, vetoes 2,547 at −$0.154/leg — it selects the 3.5×
worse side), which is a bug worth finding but not worth betting on.

**The new target: given a resting quote, will its fill be adversely selected?** Fill probability and
fill toxicity are *not* efficiently priced — that is precisely why the maker side pays. This target has
real extractable signal, unlike outcome prediction.

This is the mechanism that decides whether Phase 1 works: the external liquidity-rewards pilot died on
**event-reveal pickoff** (5 information lumps hit 5 markets in under 2 days; one 50-share NO fill went
−$11.75). A model that predicts toxicity converts a failed strategy into a viable one, and there is no
equivalent model that rescues outcome prediction.

**Data:** 769 fill-labelled legs since 2026-09-26 (209 filled / 560 unfilled). Needs ~2,000 for a
defensible fit — accumulate, do not shortcut.
**Gate:** beat a quote-characteristics-only baseline (spread, depth at touch, time-to-event, category,
price band) on out-of-sample AUC by **>0.02** at ≥2,000 labelled fills. **Kill:** below that, retire ML
and move its $1,500 to Phase 1.

### Phase 3 — scale what survives (month 4–24)

Only the winning mechanism gets capital. The 50% roll applies from the first profitable month.

## 5. The honest expectation

**I expect Phase 1 to read negative on tight-book flow and only become interesting if the wide-book
filter holds up in our own data — which is untested.** I expect Phase 2 to be the more likely of the
two to produce something real, because fill toxicity is a target with genuine unexploited signal,
whereas outcome prediction has ~0.005 AUC of headroom.

**What this plan does buy, unconditionally:** it converts "is there an edge?" into two bounded,
pre-registered experiments with dated kill criteria, on paper capital at $25 clips. If both die, we
will know that in ~3 months for a cost measured in compute, not dollars — and the $3,000 stays intact.

**What it does not do:** it does not promise profitability. Anyone who tells you $3,000 becomes
$1,750/week in this system is selling something. The 12-month bar here is a **doubling of each lane**,
which is ~$5.70/day — modest, achievable *if* a real edge exists, and impossible without one.

## 6. Pre-registered kill/refutation table

| phase | test | kill if | date |
|---|---|---|---|
| 0 | fill-verified PnL reconciles; fee 100% populated | does not reconcile | 12-20 |
| 1 | ≥300 filled maker legs, net/leg | ≤ −10% | 02-07 |
| 2 | fill-toxicity AUC vs baseline, ≥2,000 labels | delta ≤ +0.02 OOS | 03-07 |
| 3 | surviving mechanism at scale | net/leg ≤ 0 over 90d | 06-30 |

**Refutation that reopens a closed item:** any phase reading positive on a forward, fill-verified,
fee-netted, clip-normalised cohort with a CI excluding zero.
