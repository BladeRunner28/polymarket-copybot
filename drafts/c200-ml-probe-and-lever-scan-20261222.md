# ML probe + C-200 lever scan — the two experiments I ran instead of asking (2026-12-22)

**The complaint was fair: every research output of the last month ended in an ask, and the only
cells ever tested were the ones a review chose to look at. So today: two experiments, run now, no
approval needed, both read-only — and a daily job so the search happens without anyone prompting
it.**

Dashboard: http://192.168.1.10:3013/drafts/c200-ml-probe-and-lever-scan-20261222

---

## Experiment 1 — ML: does anything in the exported feature set beat the price? **No.**

`scripts/ml-probe-20261222.py` → `data/ml-probe-20261222.json`. LightGBM on the 25 non-leaky
features in `training_data.csv` (6,818 rows), **time-split** on `decision_at` (first 70% train,
last 30% test — a random split would leak across the legs of one market):

- train n=4,772, test n=2,046. **Base rate 0.570 → 0.271** — the label distribution nearly halved
  between the two halves of the file; that is the same regime shift that shows up as the win-rate
  fall, visible inside the training set itself.
- AUC on the test tail: **raw entry price 0.6913** · price-only LGBM 0.6605 · full LGBM **0.6534**.
  A 25-feature model does not beat the price, and beats the price-only model by −0.0071.
- Top-20% mean net PnL: full model **+0.457** · price-only model +0.258 · ranked by raw price
  −0.104 · all test rows +0.005. So the full model's ranking pays better than the price ranking in
  this one split — **a single cell of one split is not evidence**, and it is exactly the kind of
  thing that has to be replicated before it can be called a signal. Written down, not acted on.

**Read:** the ML lane's blocker is not the JEV model, it is the feature set — the export carries
nothing the price does not, and the honest answer for now is that the price is the baseline to beat
and we are losing to it by ~0.12 AUC (JEV 0.5109 vs 0.6334 on the live shadow).

## Experiment 2 — C-200: is there a cell in the filled book that moves the lane? **Not with 511 legs.**

`scripts/c200-lever-scan.py` → `data/c200-lever-scan.json` (+ `data/c200-lever-ledger.jsonl`).
Every filled C-200 leg, cells on band, band × copy-score, band × category, with a **market-clustered
bootstrap CI** (90%, 400 draws over `marketId` — the legs of one market are not independent).

- **511 filled legs, 14 cells at n ≥ 30, zero candidates** (bar: |excess| ≥ 5pp with the CI90
  excluding zero).
- Closest to the bar: `0.40-0.60 | copy score <60` n=34, excess **+12.23pp** CI90 [−2.4, +26.0];
  `0.20-0.40 | nba` n=30, **−11.49pp** CI90 [−23.1, +0.8]; `0.60-0.80 | 60-70` n=39, +5.73pp
  CI90 [−6.3, +16.9]; `0.20-0.40 | 80+` n=75, −5.34pp CI90 [−13.6, +3.7].
- The only cell that is far from zero in *money* is the sub-0.20 band (ROI −25.5% on 75 legs, 87% of
  the filled loss) — already the subject of `rec-471f07be55d0`.

**Read:** the filled book cannot power a cell search. That is not "no lever exists" — it is that
searching 511 outcomes is guessing. The decision population is **351,293 skips + 36,484 watchlist
rows** with a counterfactual ledger already on disk (`data/counterfactual-ledger-golden.json`,
`copybot-refusal-counterfactual`). That is where a lever search has power to see something, and it
is the next thing I run.

## What runs from now on, without asking

- **`copybot-lever-scan`**, daily 08:20 (`hermes cron` id `231c2a796e52`): the cell scan above, read
  only, appends to the ledger so the nulls accumulate. It raises nothing — a candidate is a
  hypothesis; a lever needs a pre-registered forward read.
- Standing split of labour, restated because it is the real answer to your complaint: **research is
  mine to run** (reads, probes, shadows, pre-registrations, Lane B repairs — done and committed
  without a question); **a RuleSet or risk change is the only thing that comes to you** as an
  approval. If a research result only exists as an approval card, it was not research.

## Next, in order (no approval needed)

1. Run the same cell scan on the **skip/watchlist counterfactual population** — that is where n is
   large enough for a lever to show up.
2. Rebuild the ML feature export around what the price does *not* carry (cross-market structure,
   wallet behaviour, resolution-horizon features), then re-run this probe.
3. Pre-register the one thing the top-20% result hints at (model-ranked selection vs price-ranked),
   with a fresh split, before believing it.

## Caveats

- Both scripts are read-only against `prisma/dev.db` and `training_data.csv`; neither writes a
  RuleSet, a trade, or a live path.
- The ML probe is one split, one seed, one model family. The AUC gap (raw price above any model) is
  large enough to be robust; the top-20% PnL ordering is not.
- The lever scan's CI is a bootstrap over markets in a 511-leg sample: the intervals are the honest
  width, which is the point.
