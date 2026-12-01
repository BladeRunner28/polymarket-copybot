http://localhost:3013/drafts/profit-recs-20261201

# Profit review — 2026-12-01

**The rule you applied yesterday is live and has had nothing to block for four days — and the loss it was meant to stop has moved, not disappeared.** RuleSet **v74** went active **2026-11-30 14:17:45Z**; since then **zero** legs have met its cohort (Kelly clip ≥ $60, ttr 2–24h). The last one was **2026-11-27 17:18**. The recent ≥ $60 cheap clips are **long-dated** (187.7h, 56.2h, 235.7h on 11-29/11-23/11-21), which is a *different* card's population, and the cohort's own shadow file was never created — so the 25-row falsification clock this rule needs has not started and will not start on its own.

**What is actually being left on the table is a price band, not a tenor.** C-200 with entry **< $0.20** is **49 legs / $4,668 / −$851.18 (−18.2%, −$24.92/day)** over the 34-day live era, and it is the only cell that loses money at a rate that matters: the whole book is **−$362.59 (−2.3%, −$10.62/day)** on $15,595. **The fill is where it dies: 19 filled legs are the entire −$851.18 (−48.1%), while the same cell's 30 unfilled legs carry only −4.9% as their p(fill)=1 counterfactual — a 43pp penalty for being filled.** 45 of the 49 legs are ≥ $60 clips (Kelly-funded to the $100 rail).

**The $10 cap that fixes it was approved on 2026-11-11 and has never been runnable** — `c200BandClipCaps` had **0 readers under `src/`**, so `apply-v73-c200-cheap-band-clip.ts` refused by design, same defect as yesterday's block. I shipped the reader, applied nothing (field ships `""` = OFF). The apply is one command.

| basis: cost = `simulatedPositionSize` (dollars at risk), PnL = fill-aware, CIs market-clustered 2,000 draws | value |
|---|---|
| book, 34d live era | −$362.59 on $15,595 = **−2.3%**, −$10.62/day |
| C-200 px<0.20, 34d | **−$851.18 on $4,668 = −18.2%**, −$24.92/day, hit 2% at mean 0.123 |
| C-200 px<0.20, 21d / 7d | −$275.22 (−10.4%) / −$100.00 (−12.5%), hit 4% / **0%** |
| the same cell, filled vs unfilled | **−48.1%** (19 legs) vs **−4.9%** counterfactual (30 legs) |
| cap shadow $10 on that cell | 21d **+$246.59 (+$11.74/day)**, 34d +$756.76 (+$22.16/day), 7d +$90 (+$12.86/day) |
| cap shadow $25 (the approved value) | 21d +$203.65 (+$9.70/day), 34d +$622.13 (+$18.21/day) |

Instrument: `scripts/profit-cheap-cap-read.py` (committed with this note, self-test 4/4).

---

## 1. Why the block is quiet and the band is not

The 11-24 review concluded *"the loss is tenor-localised, not band-scoped"* and the 11-29 queue built the ≥ $60 / 2–24h block on it. Both statements were right about their population. Today, on the remaining book, they rank differently:

- **Tenor:** the block's cohort is 0 legs since 11-27. At current flow it is a rule with no customers. Yesterday's expected −$28.67/day is not being earned — nothing is there to block. That is not a failure of the rule; it is a fact about the population, and it is why the shadow has no rows.
- **Band:** the cheap Kelly path still dispatches **1.1–1.4 legs/day above $10** (8 of 8 cheap legs in the last 7 days; 27 of 27 in 21 days). It is the only sizing lever in the queue that binds every day.

Under a band-local dedupe (first leg per wallet|market|outcome *within* the cheap band, rather than globally) the same cell is **150 legs / −$554.42**, and the $10 cap is worth **+$608.07** on the era. I quote the conservative global-dedupe figure in the headline because that is the basis every prior review used; the difference is real and I am not hiding it.

**The tenor split of the cheap cell does not rescue the tenor story:** 2–24h is 126 legs / $4,680 / −$721.23 (−15.4%) and **≥ 7 days is 14 legs / $1,300 / −$149.29 (−11.5%)**. A price-band cap reaches both; a tenor cap reaches one. That is the whole argument for the band as the axis.

## 2. The fill penalty is the finding, not the win rate

The cell's hit rate is **2%** on 49 legs against a 12% break-even price — but the honest decomposition is not "we picked bad lotteries". It is:

- **filled: 19 legs, $1,768, −$851.18 (−48.1%)** — this is the entire loss;
- **unfilled: 30 legs, $2,900, −$141.07 (−4.9%)** as carried `realizedPnl` (what the same legs would have booked at p(fill)=1).

A 43pp gap between "we got it" and "we did not" is the signature of a **fill-conditioned** process: the sidecar posts at `intent − $0.02`, which at a $0.11 price is an **18% undercut**, so the legs that reach us are the ones that have already moved against the thesis. This is the same mechanics the 2026-11-30 review called "phantom" from the other side: we book the wins we never owned and own the legs that were already dead.

Two consequences, and they are separate claims:

1. **Bookkeeping (already carded, not mine to change):** quoting a cheap-band ROI without conditioning on fill is quoting the average of a −48% population and a −5% one.
2. **Sizing (this review):** for a *filled* leg at 0.123 with a 2/49 hit rate, **no clip size makes the cell positive**. It is currently funded to $100. The cap is a damage limit, not an edge.

## 3. What this does to the ladder

The lane's rung 1 is $250/day. The book earns **$10.62/day on $456/day of deployed risk** (34-day live era), and it is **−8.4% ex its own three best legs**. Cutting the cheap cell's dollar loss by ~90% moves the run-rate to roughly **+$11/day** — it does not move the rung, it stops the lane paying $25/day to learn that cheap fills are adverse. Anyone quoting the ladder against this cell's gross ROI is quoting the wrong number; I am not proposing it as the path to the rung, only as the removal of the largest measured leak.

---

## Recommendations (ranked by expected value)

### R1 — LANE B shipped + LANE A apply: the cheap-band cap, at **$10**, not the approved $25

- **Hypothesis:** the C-200 cheap cell's loss is clip-proportional (its ROI is flat in size), so capping the cell at $10 keeps ~10% of the risk and ~10% of the loss: the cell's **ROI stays ≈ −18%** while its **dollar loss falls ~90%** ($4,668 → ~$470 of era risk).
- **Measurement:** `scripts/profit-cheap-cap-read.py` §S2 (cell per clock), §S3 (filled vs unfilled), §S5 (cap shadow at $10/$25/$40 on 3 clocks), §S7 (forward binding rate), §S8 (reader count = 0 before this commit). Data: `prisma/dev.db` read-only, live era rv ≥ 68, dedupe first leg per bot|wallet|market|outcome. Shadow model stated in the header: linear rescale above the cap, **no re-selection, no fill-rate change** — both are limits, not assumptions I can test here.
- **Decision rule:** act when (a) the cell's 21d loss exceeds 10% of the $1,900 lane principal — met ($275 = 14.5%) — **and** (b) the cap removes ≥ 50% of the modelled cell loss — met at $10 ($246.59/$275.22 = 90%) and at $25 ($203.65 = 74%). Apply the value that dominates on all three clocks: **$10 > $25 by $2.04–$4.04/day on every clock**, so **$10**.
- **Refutation:** over the **first 40 capped cheap legs**, if the capped cohort's fill-aware ROI is **≥ 0**, the class was paying for itself at $100 and the 34-day loss was a variance event — set `c200BandClipCaps` back to `""`. (Second, weaker refutation: if capped legs' **fill rate collapses** — < 10% filled — the cap is not buying risk reduction, it is buying fewer positions at the same adverse selection; withdraw and re-read at $25.)
- **Expected effect:** **+$11.74/day on 21d flow, +$12.86/day on the last 7 days, +$22.16/day on the 34d era;** modelled whole-book cap-$25 swing −$362.59 → +$190.33. Cost: **1.5h (spent)** — `src/lib/band-size.ts::parseBandClipCaps/applyBandClipCaps`, the `Rules` field + `DEFAULT_RULES` entry, the call site in `scripts/score-trades.ts` placed **after** the band factor and **before** the short-TTR block (so the block reads the capped size, not a $100 clip that books at $10), 9 boundary tests in `tests/band-clip-cap.test.ts`, and the guard test updated from "must throw" to "must pass". Verified: **`tsc` clean, 1,289/1,289 vitest**, `apply-v73` now prints its plan instead of refusing. **Nothing applied — RuleSet still v74, field still unset.**
- **To apply (operator, one edit + one command):** set `VALUE = "0.0-0.2:10"` at `scripts/apply-v73-c200-cheap-band-clip.ts:42`, then `npx tsx scripts/apply-v73-c200-cheap-band-clip.ts --yes`.
- **Interaction, stated because it is load-bearing:** this cap makes 73% of the v74 cohort unreachable (that cohort is px < 0.20), so the block and the cap overlap rather than compose. Ship this one, let it run, then judge the block on the px ≥ 0.20 remainder.

### R2 — LANE A verdict: the cheap Kelly path's `q̂` must be conditioned on FILL, and no clip size is justified until it is

- **Hypothesis:** the cheap band's premium `λ̂ = −0.5308` (q ≈ 28% at a 13.5c ask) is fitted on **wallet prints**, while the legs we actually own hit **2%** at a 12.3% break-even; conditioning the fit on filled legs moves `q̂` below the entry price, i.e. the Kelly path's edge sign is an artifact of counting prints we never transacted.
- **Measurement:** `scripts/profit-cheap-cap-read.py` §S3 — filled 19 legs / −48.1% / hit 2% vs unfilled 30 legs / −4.9% carried; the existing card `profit-lambda-owned-population` measured the owned population at 13.0% pooled (7/54) with a 95% upper bound of 24.9% — **below** the 28% the sizer uses.
- **Decision rule:** refit `q̂` on filled cheap legs; if `q̂ < mean entry price` on ≥ 100 filled legs, the cheap Kelly path goes to **$0** (not $10) — a negative-edge leg is not fixed by a smaller clip.
- **Refutation:** if the filled-cheap hit rate over the next **100 forward filled legs** is **≥ the mean entry price** (i.e. ≥ 12.3% at today's prices), the 19-leg −48% is a small-sample artifact and the path stays funded — at $10, per R1.
- **Expected effect:** either stops a −$25/day class outright (~+$25/day) or clears the path to funding it; it cannot be quoted as edge until n ≥ 100. **Cost: 0h to decide today, ~2h to refit** (the λ̂ harness exists; `data/premium-calibration.json` is its output).

### R3 — LANE B: the block's keeper is unreachable — widen the shadow or the rule becomes permanent on stale evidence

- **Hypothesis:** `mainPathShortTtrSkipClipUsd`'s 25-forward-row test cannot accrue because the writer only records **in-cohort** rows (clip ≥ $60), and at today's mix that population is ~0/day; `data/mainpath-ttr-block-shadow.jsonl` has **never been created**, four days after the rule went live.
- **Measurement:** `ls data/mainpath-ttr-block-shadow.jsonl` → absent; the cohort census in §1 (0 legs since 2026-11-27 17:18); `src/lib/mainpath-ttr-block.ts` (writer emits only when `verdict.inCohort`).
- **Decision rule:** widen the writer to emit every Kelly-path row with `ttr < 24h` (clip recorded, `wouldSkip` computed) so the near-cohort counterfactual accrues; at 25 **would-block** rows the marker test runs as pre-registered.
- **Refutation:** if widening produces ≥ 25 near-cohort rows in 14 days **and** the would-block cohort earns ≥ 0 fill-aware, the block is withdrawn early — that is the same refutation as yesterday's R3, arriving sooner.
- **Expected effect:** $0 direct. It is the only thing keeping a −$28/day rule from becoming permanent on evidence that has aged out. **Cost: 0.5h.**

---

## IF YOU WEREN'T HERE:

I would edit `VALUE` to `"0.0-0.2:10"` and run `npx tsx scripts/apply-v73-c200-cheap-band-clip.ts --yes` — because it is the only sizing lever in the queue that binds every day (1.1–1.4 legs/day), the cell it caps is the book's entire loss at −48% per filled leg, the approval has existed for 20 days, and the reader now exists so the "yes" is finally executable.

---

## What I could not measure, stated as negatives

- **No cell in the book has a demonstrated positive edge.** CIs on every lane × band cell include zero over 34 days (841 legs): the whole book is **−$362.59**, and **ex its own top 3 legs it is −$1,312.86 (−8.4%)** — the three legs are +$552.23 / +$268.02 / +$130.02, all cheap longshots. "No clip goes up anywhere" still holds; R1 is a damage limit, not an edge.
- **The cap shadow cannot see re-selection or fill-rate effects.** Linear rescale assumes a $10 order fills exactly when a $100 order would; on a price-based maker model that is defensible, but it is not measured. The 7d clock (+$12.86/day) is the most forward-realistic read and is the one to trust least — 8 legs.
- **Fee-blindness is unbooked and I did not re-price it today.** At the 2026-11-20 schedule the drag is ≈ rate × (1−p) of notional per side (2.6% at p≈0.35, 3.6% at p≈0.10); on ~$6.8k of owned risk that is ~$200 over the era. It makes the book worse, not better, and it does not change R1's ranking (the cap removes risk, so it removes fee too).
- **`tests/permarket-leg-cap-read.test.ts` fails without `PYTHONPATH=`** (an inherited Hermes venv numpy 2.5.4 vs system python 3.9). Pre-existing, unrelated to this change; with `PYTHONPATH=` the suite is 118/118. Not fixed here — flagging it as the same class as the 2026-11-26 `calibrate-premium` PYTHONPATH shielding.
- **Not re-tested:** gate tuning (closed NO-CHANGE under two shadow reads), exit policy (v70 retirement stands), the 0.2–0.8 mid bands (negative ex-top-3 in all three lanes over 34d, but only −$147 of realised loss — too small to spend a rule on), wallet selection (27 wallets, 11 positive, top wallet +$661 on 2 legs; no multiple-testing-corrected evidence of skill).

Lane B only beyond R1's shipped reader: no RuleSet read/write, no prisma write, nothing applied.
