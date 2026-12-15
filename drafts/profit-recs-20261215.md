# No change is justified — the one grazing cell fell over on a single leg, and the ×2 hold is now overdetermined

http://192.168.1.10:3013/drafts/profit-recs-20261215

**Date:** 2026-12-15 07:40 CST · **RuleSet in force:** v77 (applied 2026-12-13 07:06:42)
**Instrument (committed with this file):** `scripts/profit-20261215.py` — read-only, 8/8 self-checks PASS
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk. Level = one deduped bet
(first leg per bot|wallet|market|outcome by `openedAt`). CIs = market-clustered bootstrap (2,000 draws,
seed 7; seeds 1–20 for robustness). `hit%` in the book tables is the EXIT sign (`realizedPnl > 0`);
the slippage section states the OUTCOME basis explicitly. Clock = entry vintage unless named.

---

## 0. The one number

**The only fill-confirmed cell that grazed the standing bar one day ago is gone — killed by one leg.**

| short-TTR C-200 0.40–0.60 | 12-14 08:10 read | today (12-15) |
|---|---|---|
| n | 78 | **79** |
| cost / pnl / ROI | $102.80 / +$23.48 / +22.8% | $107.78 / +$18.49 / **+17.2%** |
| clustered CI95 | [+0.9, +45.0] | **[−6.5, +40.8]** |
| CI low > 0 across 20 seeds | 14/20 | **0/20** |

The intervening leg is `dota2-iac-redjoh-2026-12-14-game1`, opened 12-14 10:25 UTC at px 0.546,
clip $4.99, settled 15:46 UTC at **−$4.99** (`rv=77`). That single loss moved the interval's lower
bound from +0.9% to −6.5% and the seed-stability count from 14/20 to 0/20. A cell whose evidence
is one leg thick from flipping is not a sizing license; the pre-registered gate for it
(`apr-c200-40-60-filled-sizing-prereg`: n≥150, CI low>0 on ≥18/20 seeds, ex-top-5>0, ≥2 entry
months) reads **fail** at n=79, and at ~2 filled legs/day it is months away.

**The parked ×2 on short-TTR 0.60–0.80 got weaker the same way.** Two fill-confirmed legs settled
since the 12-14 08:10 read — both losses on the same market (`dota2-synaps-4p-2026-12-14`, px 0.666
and 0.721, $9.92 each, −$9.92 each). The cell now reads **n=102, $827.20, +$22.22, +2.7%,
CI [−10.9, +16.3], ex-top-5 −1.2%** (12-14 research: n=100, +5.2%, CI [−9.2, +18.3], ex-top-3
+2.8%). Its pre-registered 100-filled-leg revert bar is **not met** — and two of its most recent
forward fills are losses. If the 12-14 15:46Z bulk-approval sweep is confirmed item-by-item, the
x2 (`apr-rec-3dee3a9b4062`) is the item to **void**.

---

## 1. Edge attribution — the filled book has no positive cell left to size

Fill-confirmed settled legs: **439, $6,349.83, −$949.86, −15.0%, CI [−41.6, +17.1]**.
Split by lane and band (basis EXIT; CI = market-clustered):

- **short-TTR C-200: 338 legs, $2,739.58, +$246.17, +9.0%, CI [−19.1, +42.8].** Every band is
  CI-including-zero; the two cheap bands that carry the point estimate are tail-carried:
  - 0.00–0.10: n=13, +20.0%, CI [−100.0, +249.7], ex-top-5 **−62.8%**, $19.59/leg
  - 0.10–0.20: n=24, +26.1%, CI [−73.4, +145.9], ex-top-5 **−78.8%**, $19.47/leg
  - 0.20–0.40: n=120, +3.0%, CI [−27.0, +32.6], ex-top-5 −13.2%, $9.02/leg
  - 0.40–0.60: n=79, +17.2%, CI [−6.5, +40.8], ex-top-5 +6.1%, $1.36/leg average (live clip ~$5)
  - 0.60–0.80: n=102, +2.7%, CI [−10.9, +16.3], ex-top-5 −1.2%, $8.11/leg
- **main-path C-200: 101 legs, $3,610.25, −$1,196.03, −33.1%, CI [−73.9, +20.4].** This is the
  $100-clip story and it is **dormant**: the 23 legs at $100 are **all** main-path and **all** in
  0.00–0.20 (7 at 0.00–0.10, 16 at 0.10–0.20), $2,300 cost, **−$809.85 = 85.3% of the filled
  loss**, last filled 2026-11-27. Ex-$100 main is 78 legs, $1,310.25, −$386.18, −29.5%
  CI [−57.2, +2.2]. Main 0.20–0.40 is n=62, −16.3%, CI [−51.5, +20.8], and v77's $5 band cap
  already shrank its live clips to $2.25–4.96.
- **Survivor scan (n≥50 AND ex-top-5>0 AND CI low>0): NONE.** All four cells with n≥50 fail:
  short-TTR 0.20–0.40 (ex-top-5 negative), the two watch cells (CI low < 0), main 0.20–0.40
  (ROI negative, CI includes zero, ex-top-5 negative).

The 30-day entry-vintage filled book is **$2,652.92 deployed (~$88/day), n=179, −$554.79, −20.9%,
CI [−48.1, +16.0]** — still contaminated by the six $100-tier fills opened 11-16…11-27, so it is
not evidence that live flow is losing; the live flow is simply too small to prove anything either way.

---

## 2. Capital velocity — idle cash is not the cost; missing edge is

- Median hold: short-TTR 0.51 d, main 0.19 d, all filled 0.41 d. PnL per capital-day:
  short-TTR **+$0.141**, main **−$0.726**, all **−$0.280**.
- Open book: C-200 **4 legs / $21.62** (all opened today); STANDARD **289 legs / $3,116.88**,
  MTM **+$671.53**, median age 129–151 d in the 0.00–0.60 bands.
- Cash: C-200 **$6,983.49**, STANDARD **$7,122.25**. There is no capital constraint binding
  anywhere — the binding constraint is flow (~$88/day filled) and an unproven edge. A dollar of idle
  cash is not costing PnL because there is no positive-expectancy destination to put it in. The
  other strands (the STANDARD open book) were already measured: extending the stale exit to STANDARD
  is worth +$11 total and the 168 h replay was recorded NULL (`profit-exit-schedule-and-scope`).

---

## 3. Sizing vs edge — band-aware, but nothing to point it at

v77's C-200 clips are band-differentiated: $20 in <0.20, $9.92 in 0.60–0.80, ~$5 in 0.20–0.60,
$2.25–4.96 on the main path after the $5 cap. That is roughly **inverse** to the filled point
estimates (the best point estimate, 0.40–0.60, is the smallest clip) — but the point estimate is
CI-including-zero and now seed-unstable, so up-weighting it would multiply noise, not edge:

- A shadow $5 → $10 clip on 0.40–0.60 would scale its realized +$18.49 to +$37 (≈ +$0.86/leg extra)
  on a cell that traded **2 filled legs in December** and whose CI lower bound is −6.5%. Not a
  proposal; an illustration that the cell's dollar value is nil even if it were real.
- The one live negative-population change available (cap main-path <0.20 clips at $5 like 0.20–0.40)
  is not worth a rule: the $100 tier is dormant and the only post-v77 main <0.20 fills were two legs
  ($20 + $25) in seven days.

---

## 4. Fillability — headroom exists, but the estimate is the problem

Outcome basis (hit = venue `finalOutcome` matches the leg; break-even hit rate = p;
`headroom` = hit% − mean price in cents):

- short-TTR C-200 life, all-intent: n=1,967, hit 48.0%, px 0.457, **+2.38pp CI [+0.41, +4.34]**,
  headroom **+2.4c**
- short-TTR C-200 life, filled: n=338, hit 47.3%, px 0.444, +2.97pp CI [−1.85, +8.02], headroom +3.0c
- short-TTR C-200 30 d, filled: n=131, hit 48.9%, px 0.455, +3.38pp CI [−4.17, +11.31], headroom +3.4c
- filled 0.40–0.60: n=79, hit 54.4%, px 0.489, +5.48pp CI [−5.01, +16.67], headroom +5.5c
- filled 0.60–0.80: n=102, hit 72.5%, px 0.681, +4.44pp CI [−4.36, +13.23], headroom +4.4c

A few cents of entry slippage (the sidecar's 2c credit is ~0.1–0.5c on these prices) would not
erase a real edge — the exposure is estimation, not fills. That is why the answer this week is
"no change", not "cap the fills": the bands cannot be shown to earn before costs, let alone after.

---

## 5. Contradictions reported, not buried

- **The 12-14 07:40 ×2 proposal does not survive its own fill-confirmed basis.** On the outcome
  basis (hit − price) the 0.60–0.80 cell read +8.72pp CI [+2.77, +14.36] over 30 d; on the
  fill-confirmed money basis it is **+2.7% CI [−10.9, +16.3] today**, and its last two settled legs
  both lost. Do not treat the outcome-basis excess as a P&L estimate.
- **Two committed STANDARD union artifacts disagree on the same 503-leg union.**
  - `data/standard-fill-stamp.jsonl` → `unionRefutation` (merge, first snapshot): n=503, gateMet
    true, mean(mid−booked) **+0.28c**, median 0.00c, 69.2% within ±0.3c, **fired=true**
    (REFUTED), ask arm +1.05c above booked = 4.67% of $7,381.77 notional.
  - `data/standard-fill-stamp-union-refutation.json` (widest bucket): n=503, mean **−1.26c**,
    **fired=false** ("NOT REFUTED"), while its own first-snapshot row reads +0.28c / 69.2% in band.
  The widest-bucket mid is the mid up to an hour after the decision (drift), not the mid at the
  decision; the 11-16 verdict and the 12-01 research both decided on the first snapshot. The 12-11
  review flagged this split and it was never raised to the inbox — I am raising it now (below), since
  it changes a published verdict and that is Lane A, not a silent edit.
- **STANDARD fill adjudication is still 0/3,875 settled (0.0%).** Unchanged; not re-litigated here.

---

## 6. Axes checked and empty (so they are not re-derived tomorrow)

- **Wallet target decay / gates:** no gate changes (gates exhausted by prior reads); the live main
  path is $2.25–4.96/clip and capped, so nothing there.
- **Ladder arithmetic:** trailing 7 settled days (12-09…12-15) = **−$75.82 all-basis, −$102.18
  filled**, against a $1,750 rung ($250/day × 7). Last-30d filled deployment is $88.4/day. At the
  observed edge and flow the gap is not closable by any clip change; a CI-positive cell is the
  prerequisite. Nothing here to apply.
- **Open STANDARD book (289 legs / $3,116.88, MTM +$671.53):** stranded, but the exit replay is
  NULL and cash is ample — leaving it alone is the measured answer.
- **Fill model / sidecar credit:** no change; headroom 2.4–5.5c.

---

## 7. Verdict — no change is justified; the measurement is not there

**Do not change any RuleSet field today.** The only filled-confirmed cell that had a CI low > 0
(short-TTR C-200 0.40–0.60) lost it on one leg; the only parked sizing ask (×2 on 0.60–0.80) has
weakened on two fresh losses and should be voided if the 14-item sweep is confirmed. There is no
cell with n≥50, ex-top-5>0 and a clustered CI low>0 in the survivor scan, and the live lane's
30-day point estimate (+3.38pp excess, CI spanning zero) is not distinguishable from noise.

**What would unlock a change:** the already pre-registered gate for the 0.40–0.60 cell at **n≥150
filled legs, clustered CI low>0 on ≥18/20 bootstrap seeds, ex-top-5>0, ≥2 entry months** (today:
n=79, 0/20 seeds — fails). Alternatively, any cell clearing the standing survivor bar in a future
`profit-2026121x.py` run. Until one of those occurs, the correct action is zero.

---

## 8. IF YOU WEREN'T HERE

I would change nothing in the RuleSet. If the 12-14 15:46Z approvals are confirmed, I would void
`apr-rec-3dee3a9b4062` (short-TTR 0.60–0.80 ×2) and decline the other Lane A items in that sweep —
today's two forward filled legs in that cell lost and the cell's CI lower bound is −10.9%.

---

## Reproduction

```
python3 scripts/profit-20261215.py
```

Read-only (`file:prisma/dev.db?mode=ro&immutable=1`); no RuleSet or rule-row write. 8/8 self-checks
PASS at the end of the run (partitions, cost reconciliation, STANDARD adjudication = 0, outcome-label
coverage on short-TTR C-200 filled = 100%).

**Measurements raised to the inbox:** 1 (the STANDARD union verdict contradiction — see §5).
