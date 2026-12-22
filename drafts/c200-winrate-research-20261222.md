# Why the C-200 win rate fell to 47.7% — and what actually loses the money (2026-12-22)

**Answer: the win rate did fall, but it is a price-level (mix) story, not an edge collapse — and the
leak that costs the cash is one bucket: sub-0.20 entries taken at large clips on high copy-scores.
Executed today: RuleSet v79 restores the C-200 0.40–0.60 skip (band-only revert, the stop that fired
at n=25).**

Dashboard: http://192.168.1.10:3013/drafts/c200-winrate-research-20261222

---

## 1. What the 47.7% is

`47.7%` = C-200 win rate on the **booked basis** (`fillStatus <> 'unfilled'`, n=2,558) — the
`scoredRows()` population in `src/lib/win-rate.ts` (the 2026-12-09 audit noted the same metric read
48.0% at n=2,439). On the strict **filled-only** basis it is **40.3% (n=511)**, because 2,047 of the
2,558 rows are pre-October legs with `fillStatus = NULL`, where the phantom p(fill)=1 booking assumed
every order filled.

By month opened (booked basis):

| Month | n | win rate | avg entry price | excess vs price | PnL |
|---|---|---|---|---|---|
| 2026-07 | 138 | 21.7% | 0.444 | −22.7pp | −$502.75 |
| 2026-08 | 1,006 | **56.1%** | 0.527 | +3.4pp | +$461.48 |
| 2026-09 | 920 | 45.4% | 0.465 | −1.1pp | +$3,681.56 |
| 2026-10 | 153 | 47.1% | 0.406 | +6.5pp | −$11.75 |
| 2026-11 | 194 | 38.1% | 0.414 | −3.3pp | −$550.48 |
| 2026-12 | 147 | 41.5% | 0.427 | −1.2pp | −$292.66 |

**Win rate tracks the entry price almost one-for-one.** Lifetime band win rates are 25.4% (<0.20) /
34.7% (0.20–0.40) / 47.1% (0.40–0.60) / 67.2% (0.60–0.80) against prices 0.113 / 0.305 / 0.494 / 0.736.
Mean price fell 0.527 → ~0.42, and the band mix moved with it: legs below 0.40 were **24% in August
and 64% in November** (sub-0.20 alone 4.3% → 19.6%). Holding each month's own mix against lifetime
band rates gives 42–50% for every month Aug→Dec — i.e. the level shift is composition; the residual
is November's within-band drag.

## 2. What actually loses money

Filled legs only (the real positions), lifetime: **n=511, win 40.3%, PnL −$1,003.78 on $6,786.95 cost
(ROI −14.8%)**.

| Band | n | cost | PnL | ROI | win | price paid | excess |
|---|---|---|---|---|---|---|---|
| **<0.20** | 75 | $3,412.51 | **−$868.91** | **−25.5%** | 10.7% | 12.8% | −2.1pp |
| 0.20–0.40 | 215 | $2,269.85 | −$156.26 | −6.9% | 28.4% | 31.0% | −2.6pp |
| 0.40–0.60 | 109 | $207.23 | −$3.90 | −1.9% | 52.3% | 49.5% | +2.8pp |
| 0.60–0.80 | 112 | $897.37 | +$25.29 | +2.8% | 71.4% | 68.3% | +3.2pp |

- **Excluding sub-0.20, the lane is −$134.87 (ROI −4.0%, win 45.4%)** — one band is 87% of the loss.
- The loss is **size, not truth**: within sub-0.20 by copy score, the <60 and 60–70 buckets are
  roughly flat (+$87.48 on 34 legs, +$95.42 on 8), while **70–80 is −$305.32 (14 legs, avg size $73.9)
  and 80+ is −$746.49 (19 legs, avg size $81.9)** — the long-shot band factor 3.5× multiplying a
  high score into an $80 clip on a 13% shot.
- By RuleSet era (filled): pre-v68 176 legs −$6.95 (45.5% win); **v68–v76 247 legs −$958.12 (36.4%)**
  of which sub-0.20 50 legs −$789.73 (avg size $48.2, max $100, 10.0% win); **v77 38 legs +$66.79
  (50.0%)**; **v78 50 legs −$105.50 (34.0%)**, of which 4 sub-0.20 legs at $20 = −$80.00 (0% win).
- Post-v68 filled, ex sub-0.20: n=279, win 43.0%, −$205.60 (ROI −7.9%); ex sub-0.20 *at ≥$40 clips*:
  n=316, −$113.64 (ROI −3.4%).

## 3. What was done in the last month, honestly

- The last ten days were **instrument repair** (fill-aware bookings on the EOD wallet-split line,
  `copyLegs`, the Analytics scatter, `decisionCounts` demo rows). Those lowered reported numbers
  because the old numbers were inflated by 1,027–1,045 never-filled legs — they did not lose money.
- Two **RuleSet changes** landed since 12-13: **v77** (12-13) removed the C-200 0.40–0.60 skip, and
  **v78** (12-17) doubled `shortTtrPremiumBandFactor` 2→4 (clip $9.92 → $19.84). v77's own
  pre-registered stop fired at **n=25 on 12-20 19:11 UTC (−19.5%)** and settled n=27 at −14.7%; the
  revert was raised, approved at 16:46Z on 12-21 and **had not been executed until today**.
- **Executed now — RuleSet v79**: `apply-v77-mainpath-floor-band-relax.ts --revert --band-only --yes`
  → `c200SkipBandRange = "0.4-0.6"` restored, `c200MainPathMinEntryPrice` left at 0.20 (the floor the
  `--revert` path used to drop; the `--band-only` flag is new, per `apr-rec-66af948ffd79`).
  Verified: RuleSet v79 active (78 → inactive), `tsc --noEmit` clean, vitest **1457/1457**.
- **ML lane**: nothing to promote — JEV AUC 0.5109 vs price 0.6247, gate `improves: false`; the ML
  chain is measurement-only by design.

## 4. What would raise it (and what would not)

1. **Sub-0.20 at size is the lever.** Whether by a probe-size cap ($5) or a block, the filled history
   says the band pays 10–11% against a 12.8% price and carried 87% of the lane's filled loss. Needs a
   pre-registered forward read, because the current clips ($20) are already 4× smaller than the era
   that lost the money.
2. **Win rate is the wrong KPI.** Raw win rate is a mix statistic: it fell because we bought cheaper
   claims. The honest health line is `win rate − price paid` **by band**, plus band-ROI, plus the
   band-mix-adjusted series.
3. **What will not raise it:** more instrument repairs; the audits (no edge in a month of deep dives);
   and waiting for v78's 100-leg bar — its keep basis (30d all-intent excess) is now +6.24pp
   CI [−0.32, +12.51] and post-v78 filled is −$105.50 on 50 legs.

## Caveats

- Every number is a read of `prisma/dev.db` today (mode=ro): `botId='BANKROLL_200'`, `isDemo=0`,
  `status IN ('closed','resolved')`; "filled" = `fillStatus='filled'`; "booked" = not `'unfilled'`.
- Win = `realizedPnl > 0`. Fees are inside `realizedPnl`; the price-normalised excess is pre-fee by
  construction (entry price vs outcome), so it overstates by roughly the fee per share.
- The CIs on the sub-0.20 forward cohort are wide — the forward reads are pre-registered, not assumed.
