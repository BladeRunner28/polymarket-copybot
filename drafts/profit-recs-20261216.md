# No change — and the gate I named as the unlock cannot pass at its own n

http://192.168.1.10:3013/drafts/profit-recs-20261216

**Date:** 2026-12-16 07:40 CST · **RuleSet in force:** v77 (applied 2026-12-13 07:06 CST)
**Instrument (committed with this file):** `scripts/profit-20261216.py` — read-only, 8/8 self-checks PASS
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk. Level = one deduped bet
(first leg per bot|wallet|market|outcome by `openedAt`). CIs = market-clustered bootstrap (2,000 draws,
seed 7; seeds 1–20 for robustness). `hit%` in the book tables is the EXIT sign (`realizedPnl > 0`);
section D states the OUTCOME basis explicitly. Clock = entry vintage unless named.

---

## 0. The one number

**The 0.40–0.60 cell slipped again on a second straight filled loss, and the arithmetic on the
pre-registered gate now says it can never fire at its own bar.**

| short-TTR C-200 0.40–0.60 | 12-15 read | today (12-16) |
|---|---|---|
| n | 79 | **80** |
| cost / pnl / ROI | $107.78 / +$18.49 / +17.2% | $112.77 / +$13.50 / **+12.0%** |
| clustered CI95 | [−6.5, +40.8] | **[−12.4, +37.4]** |
| CI low > 0 across 20 seeds | 0/20 | **0/20** |
| ex-top-5 | +6.1% | **+1.4%** |

The intervening leg is `jap-gam-rey-2026-12-16-total-2pt5`, opened 04:57 UTC at px 0.571, $4.99 clip,
settled 12:30 UTC at **−$4.99** (`rv=77`). Three consecutive reads have gone +22.8% → +17.2% → +12.0%.

**The unlock number I gave yesterday does not work.** At today's mean (+12.0%) and today's dispersion
(half-CI 24.9pp at n=80), the pre-registered gate (`apr-c200-40-60-filled-sizing-prereg`: n≥150,
CI low>0 on ≥18/20 seeds, ex-top-5>0, ≥2 entry months) would still read **CI low ≈ −6.2%** at n=150.
To actually clear zero at this mean you need **n ≈ 345** filled legs, and at the post-v77 fill rate
(1.06 filled legs/day) that is **~249 days**. The same arithmetic on the other bands:

- 0.10–0.20: needs n≈207 from 26 → **255 d** at 0.71/d
- 0.60–0.80: needs n≈2,589 from 102 → **2,337 d** (6.4 years) at 1.06/d
- 0.20–0.40: at +2.5% it never clears (−2.5% short of the ~17k legs required)

So "wait for the gate" was wrong as stated yesterday. The filled-money estimator cannot decide the
sizing question inside the ladder's horizon at any band's current fill rate and mean.

---

## 1. Edge attribution — two bases, same sign, and the difference is power not direction

Filled C-200 settled: **short-TTR 342 legs / $2,774.49 / +$314.72 / +11.3% / CI [−15.7, +44.8] /
ex-top-5 −16.3%**; main 107 / $3,635.88 / −$1,172.55 / −32.2% / CI [−73.2, +18.7]. Ex-$100 filled:
**426 / $4,110.37 / −$47.98 / −1.2% / CI [−23.5, +24.3]**. The $100 tier (23 legs, $2,300, −$809.85)
is 94.4% of the filled loss and has not filled since 11-27.

Outcome basis (hit = venue `finalOutcome` matches the leg; break-even hit rate = p) on the same bands:

| band | scope | n | hit% | px | excess | CI95 | headroom |
|---|---|---|---|---|---|---|---|
| 0.00–0.10 | life all-intent | 129 | 10.9 | 0.071 | +3.77pp | [−1.17, +9.84] | +3.8c |
| 0.10–0.20 | life all-intent | 164 | 20.7 | 0.145 | **+6.23pp** | **[+0.04, +13.19]** | +6.2c |
| 0.20–0.40 | life all-intent | 520 | 31.7 | 0.307 | +1.02pp | [−3.27, +5.09] | +1.0c |
| 0.40–0.60 | life all-intent | 516 | 50.8 | 0.496 | +1.16pp | [−3.48, +5.71] | +1.2c |
| 0.60–0.80 | life all-intent | 596 | 72.3 | 0.689 | +3.38pp | [−0.19, +6.99] | +3.4c |
| 0.60–0.80 | 30d all-intent | 209 | 77.0 | 0.687 | **+8.32pp** | **[+2.66, +13.84]** | +8.3c |
| 0.40–0.60 | life filled | 79 | 54.4 | 0.489 | +5.48pp | [−5.01, +16.67] | +5.5c |
| 0.60–0.80 | life filled | 102 | 72.5 | 0.681 | +4.44pp | [−4.36, +13.23] | +4.4c |
| 0.60–0.80 | 30d filled | 58 | 74.1 | 0.689 | +5.28pp | [−5.97, +16.27] | +5.3c |

Two cells clear a naive `n≥150 AND CI low>0` outcome-excess screen: **0.10–0.20 life all-intent
(+6.23pp, CI low +0.04pp — one hundredth of a point)** and **0.60–0.80 30d all-intent (+8.32pp)**.
Neither is the standing fill-confirmed bar and neither survives the filled subset:

- 0.10–0.20 filled: +5.75pp, n=25, CI [−9.45, +21.77]
- 0.60–0.80 30d filled: +5.28pp, n=58, CI [−5.97, +16.27]

And the lane-wide filled excess is **+3.12pp CI [−1.64, +8.33]** on n=340 — same point estimate as the
all-intent read (+2.40pp CI [+0.39, +4.43] on n=1,971), so **there is no fill-selection penalty**: the
filled subset simply has 1/5.7 of the sample. That is the one place the book has statistical power, and
what it says is "about +3 cents of edge per leg, ±3 cents".

---

## 2. Sizing vs edge — the clip map is inverted against the only risk-adjusted ranking

The Kelly fraction a binary bet at price p licenses is **f\* = excess/(1−p)**, i.e. the cheap bands
need a *larger* excess to deserve the same size — the opposite of what the clip map does.

| band | filled excess | mean px | f\* (point est.) | live $/leg (30d) |
|---|---|---|---|---|
| 0.00–0.10 | +1.24pp | 0.065 | 1.3% | **$20.00** |
| 0.10–0.20 | +5.75pp | 0.142 | 6.7% | $18.96 |
| 0.20–0.40 | +0.12pp | 0.313 | 0.2% | $9.09 |
| 0.40–0.60 | +5.48pp | 0.489 | 10.7% | **$4.99** |
| 0.60–0.80 | +4.44pp | 0.681 | **13.9%** | $9.75 |

Ranked by f\*, the band that deserves the biggest clip is 0.60–0.80 (13.9%), and the smallest among
the cheap cells is 0.00–0.10 (1.3%). The live map puts the maximum clip ($20) on the 0.00–0.10 cell
and the minimum ($4.99) on the 0.40–0.60 cell: **4.0× the clip in the opposite direction of an 8.2×
f\* ratio — the two are ~33× apart relative to each other.** Within the lane the largest clip sits in
the most tail-carried cell (0.10–0.20: 5 wins in 26 legs carry +$583.51; ex-top-5 −$383.02 = −77.8%).

**I am not proposing a fix to that today, and the reason is the same as yesterday:** every f\* is a
point estimate whose CI includes zero, so re-ranking clips on it would be re-ranking on noise. What
is now measured, though, is that the current map is not just "roughly" off — it is inverted in the
direction that costs the most variance per dollar of edge.

---

## 3. Why the survivor bar cannot be passed by a cheap band

The standing bar's ex-top-5>0 arm removes the 5 biggest legs. In a 26-leg long-shot cell that removes
**every winner** — the bar is mechanically unreachable until the cell has enough wins:

| band | n | wins | top-5 pnl | ex-top-5 roi | n needed for ex-top-5>0 (own hit & px) |
|---|---|---|---|---|---|
| 0.00–0.10 | 13 | 1 | +$210.85 | −62.8% | 379 |
| 0.10–0.20 | 26 | 5 | +$583.51 | −77.8% | 90 |
| 0.20–0.40 | 121 | 36 | +$175.03 | −13.6% | never (at this hit rate) |
| 0.40–0.60 | 80 | 44 | +$11.91 | +1.4% | 43 (already passes) |
| 0.60–0.80 | 102 | 71 | +$31.95 | −1.2% | 107 |

So today's survivor scan (money basis: n≥50, ex-top-5>0, CI low>0) reads **NONE**, as it did
yesterday, but the scan is not neutral across bands: it is designed for balanced books and biased
against the long-shot bands that supply the lane's payoff. If the standing bar is kept, the cheap-band
arm should be the outcome-basis excess (which is what is powered) rather than ex-top-5.

---

## 4. Capital velocity and the ladder

- PnL per capital-day: short-TTR **+$0.179** (342 legs, 1,757 capital-days, median hold 0.51 d);
  main **−$0.710** (107 legs, 1,651 cd, 0.18 d); all **−$0.252**.
- Open book: C-200 11 legs / $58.90 / MTM +$3.32; STANDARD 291 legs / $3,154.88 / MTM +$694.27.
  Cash: C-200 **$7,038.24**, STANDARD $7,122.25. Idle cash is not the constraint.
- Trailing 7 settled days: **+$76.05 all / +$35.02 filled** vs the $1,750 rung (4.3% / 2.0%).
  12-15 printed +$88.22 filled on the UTC settle basis; **+$83.46 of that is one $20 leg**
  (`dota2-cok-z10`, px 0.193 — a short-TTR sub-0.20 clip), i.e. 94.6%.
- Last-30d entry-vintage filled: n=187, $2,685.49 ($89.5/day), **−$434.80, −16.2%, CI [−44.9, +23.1]**.
  At that flow the ladder is not reachable by any clip change; the gap is flow × edge, and edge is 0±3c.

---

## 5. Contradictions reported, not buried

1. **The STANDARD union artifacts still disagree on the same 506-leg union** (n moved 503→506):
   `standard-fill-stamp.jsonl` unionRefutation says `fired=true` (first-snapshot mean **+0.28c**,
   median 0.00c, 69.2% within ±0.3c); `standard-fill-stamp-union-refutation.json` says `fired=false`
   (widest-bucket mean **−1.25c**, 54.7% within band, while its own first-snapshot row reads +0.28c).
2. **My own 12-15 ask (`rec-1e132e9616a2`) was backwards, and I am withdrawing it.** That ask said the
   verdict should be taken from the first-snapshot statistic. The 12-15 08:10 research shows
   `src/lib/standard-fill-stamp.ts` (unchanged since 10-29) computes `evaluateRefutation()` from
   `summary.total = buildCell(WIDEST_BUCKET, …)` — the pre-registered statistic **is** the widest
   bucket, so the reader's "NOT REFUTED" is the on-spec verdict and the merge block's first-snapshot
   `unionRefutation` is the off-spec one. It was sweep-approved (choice null, 12-15 21:39Z) and
   unapplied; it should be voided rather than implemented. Raised to the inbox below.
3. **Outcome-basis vs money-basis readings of the 0.60–0.80 band** remain split exactly as flagged on
   12-14/12-15: 30d all-intent excess is CI-positive (+8.32pp [+2.66, +13.84], n=209) while the
   filled money ROI is +2.7% CI [−10.9, +16.3] (n=102). The two are consistent (+5.3c headroom ≈
   +7.7% ROI at px 0.689); the filled sample is simply too small to see it.
4. **STANDARD fill adjudication is still 0/3,876 settled (0.0%)** — unchanged, not re-litigated.

---

## 6. Axes checked and empty (so they are not re-derived tomorrow)

- **Verticals:** ex-$100 filled is esports −10.8% (n=113, ex-top-5 −$381), question +2.6%, sports/other
  +2.9% — the −47%/-50% vertical headlines were the $100 tier, now blocked by v77. Consistent with the
  12-06/12-12 verdicts; nothing to act on.
- **Gates:** exhausted by prior reads (liquidity blocker, wallet copy cap NO-CHANGE; fill-rate lever
  retired 12-12; drift gate measurement-only). Not re-proposed.
- **Fillability:** break-even entry slippage is +2.4c lane-wide (all-intent), +3.1c filled, +8.3c in
  the 0.60–0.80 30d cell — fills are not what is failing; the estimate is.
- **STANDARD open book:** 291 legs / $3,155, MTM +$694 — exit replay NULL (12-11), cash ample.
- **v77 relax band throughput:** 0.40–0.60 is opening ~7 intents/day but settling only 1.06 filled
  legs/day against the pre-registered exit test's ≥6 filled/day — the 12-27 read is heading for its
  revert arm on throughput alone.

---

## 7. Verdict — no change is justified; the measurement is not there, and I am not pretending it will be

**Do not change any RuleSet field today.** No filled cell clears the standing survivor bar
(SURVIVORS: NONE); the only cell that grazed it three days ago (+22.8%) is now +12.0% after two
straight losses with a CI low of −12.4%; the only parked sizing ask (×2 on 0.60–0.80) has had no new
evidence since it was parked and its 30d outcome excess also softened (+8.72pp → +8.32pp). The
inversion in §2 is real and measured, but acting on it would be acting on point estimates whose CIs
all include zero.

**What would unlock a change** — stated precisely this time:

1. Not the n=150 gate as written — at today's mean it would read CI low ≈ −6.2% at n=150. If the
   operator wants a filled-money gate on 0.40–0.60 it has to be **n≈345** (~249 d at 1.06/d) or be
   re-based on the outcome-basis excess, which has the power today.
2. An outcome-basis gate on the 0.10–0.20 cell (the profit engine: 64% of the lane's filled PnL, the
   largest clip, life all-intent excess +6.23pp CI [+0.04, +13.19], n=164) at a pre-registered n bar
   and a seed-stability rule — the existing long-shot pre-register already names n=100 filled <0.20
   legs at hit ≥ BE+3pp, and the cell is at 26.
3. Or a filled-money survivor appearing in any future `profit-2026xxxx.py` run.

---

## 8. IF YOU WEREN'T HERE

I would change nothing in the RuleSet, and I would void `rec-1e132e9616a2` (my 12-15 first-snapshot
ask) before anyone implements it — the 12-15 research showed the pre-registered statistic is the
widest bucket, so implementing my ask would publish a *wrong* verdict over a *right* one. I would
leave the ×2 (`apr-rec-3dee3a9b4062`) unapplied.

---

## Reproduction

```
python3 scripts/profit-20261216.py
```

Read-only (`file:prisma/dev.db?mode=ro&immutable=1`); no RuleSet or rule-row write. 8/8 self-checks
PASS (partitions, cost reconciliation, STANDARD adjudication = 0, outcome-label coverage on filled
short-TTR = 340/342 = 99.4% — the two unlabeled legs are the ones that settled 10:28/12:30 UTC today,
i.e. before the next OutcomeReview pass).

**Measurements raised to the inbox:** 2 —
`rec-afc0db64dd60` (Lane A: VOID the STANDARD union verdict reversal — §5.2) and
`rec-fdbfbedff681` (Lane R: re-base the 0.40–0.60 filled gate to n≥345 or drop it — §0/§7).
