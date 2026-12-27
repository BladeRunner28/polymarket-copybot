http://192.168.1.10:3013/drafts/profit-recs-20261227

# The probe's own decision rule will revert the cap on a null result, and the flow is betting one match 4 times

**Date:** 2026-12-27 07:50 CST · **RuleSet in force:** v83 (unchanged since 2026-12-26 02:04 UTC; no new version today) · **Instrument:** `scripts/profit-20261227.py` (committed with this file, **10/10 self-checks PASS**, read 13:46 UTC)
**Basis:** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); gross = `realizedPnl` (GROSS of fee); fee = `COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0)`; NET = gross − fee; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = `openedAt`; level = one deduped leg; CI = market-clustered bootstrap 2,000 draws seed 7; excess = hit% − mean entryPrice (pp); hurdle = mean `rate·p·(1−p)` (pp); ex_net = excess − hurdle; family = `eventFamily()` from `src/lib/event-family.ts` (ISO-date prefix, else first 3 dash tokens), re-implemented verbatim.

---

## 0. The one paragraph

**Nothing in the book changed verdict today — the book lost $41.66 in 24 h and still clears no CI — but the decision this book owes you in ~6 days is mis-armed, and I can show it with arithmetic.** The pre-registered sub-0.20 probe (apr-rec-471f07be55d0, restated 12-25 in apr-rec-51b9d2983c5c) says *"keep the cap only if the 14-day followed cohort's excess is negative with a market-clustered CI excluding zero, else revert"*. At the 30-leg bar a fair market cannot prove a negative: simulated on the actual post-v81 price mix, the rule **keeps the cap 8.1% of the time and reverts 91.9% of the time on a zero-excess band**. In win counts it keeps only at ≤4/30 (13.3% hit) and **reverts at 5/30 — 16.7% hit, ex_net −0.8pp, still a losing band**. A revert restores `c200LongshotBandFactor` 3.5 = a **$17.37 clip**, +$50/day of stake at today's 4.0 filled legs/day. Second finding: the clip is per **leg**, but the live flow books 2–4 legs on the same match (4 on TEAM TIDEBOUND in 3 markets, 3 on SPIRIT ACADEMY), so the bet the bot thinks is $4.96 is **$14.89 filled**. Both are Lane A, both are about the same thing: the size that was capped is not the exposure the cap was meant to bound.

---

## 1. Correction to yesterday's brief

Yesterday's brief (§6, "the measurement that unlocks a change") described the probe's revert clause as *"keep-if-negative was the approval's bar; if the clustered ex_net CI low comes back > 0 the factor goes back to 3.5"*. **That is the opposite of the recorded rule.** The approval text (apr-rec-471f07be55d0) reads: *"decision rule = keep the cap/block only if the 14-day followed cohort's excess is negative with a market-clustered CI excluding zero, else revert"*, and the 12-25 approval that shipped v83 restates it identically: *"keep only if clustered excess CI excludes zero on the loss side"*. I quoted the direction from memory yesterday and got it backwards. The rule as written **reverts on a null**; it does not hold the cap on a null.

---

## 2. The book today (24 h delta, everything else unchanged)

**Residual (live-era v68+, deduped, filled, clip<$90, settled, non-swarm):** n=304, cost $2,967.35, gross +$31.27 (+1.05%), fee $97.79 (**3.30% of cost**), **NET −$66.52 (−2.2%)**, excess −0.01pp, ex_net −1.02pp CI [−4.84,+5.20]. Yesterday: n=293, NET −$24.86. **The 24 h change is −$41.66 on 11 settled legs (hit 9.1% vs px 22.8, ex_net −14.57pp CI [−24.75,+4.24]).**

- **Since v83 (35.7 h):** 12 settled legs, cost $59.54, gross −$44.50, fee $2.32, **NET −$46.82 (−78.6%)**, hit 8.3% vs px 22.5 → ex_net **−15.05pp CI [−23.95,+2.19]**. One winner in twelve (`dota2-tr7-tt2-game2` +$9.89).
- **v78+ clip ≤ $5.10:** n=64, NET −$11.56 (−3.8%), ex_net +0.90pp CI [−10.05,+13.70]. The "live-size cohort is +12.0%" of yesterday is now **−3.8%** — it moved $42 in a day, which is the point about n=53.
- **Cell scan (46 cells, n≥25, 1-2 way over band × cs × lane × cat × wallet): 0 with a CI95 excluding zero in either direction** (CI = market-clustered bootstrap on per-leg NET ROI). Worst by dollars: cs 70–80 −$139.13 (n=45, ROI CI [−57.4,+6.1]), wallet 0x52b7fc8a −$111.52 (n=76, ROI CI [−45.6,+18.5]), cs70–80 short-TTR −$103.45 (n=43).
- **Concentration unchanged:** ex-top-1 NET −$333.61; the top leg (11-27) adds +$267.09.

---

## 3. The fee law nobody has written down: fee/size = rate·(1−p), so cheap legs pay the most

`src/lib/fee.ts` `feeUsdAtEntry`: fee = sizeUsd · rate · (1−price). Divide by the dollars at risk and the rate is **rate·(1−p)** — maximal at p→0 (5% of stake), minimal at p→1. The per-share fee peaks at 0.50; the *proportional* fee is worst in the cheap tail, which is exactly where 100% of the live flow now sits.

| band | fee % of cost | required hit | realised hit | gap | n |
|---|---|---|---|---|---|
| 0.00–0.10 | 4.97% | 11.2% | 9.1% | −2.12pp | 11 |
| 0.10–0.20 | 4.34% | 19.4% | 12.9% | −6.47pp | 31 |
| 0.20–0.40 | 3.53% | 34.5% | 31.2% | −3.31pp | 141 |
| 0.40–0.60 | 2.39% | 54.1% | 48.1% | −5.97pp | 27 |
| 0.60–0.80 | 1.72% | 70.0% | 69.6% | −0.42pp | 92 |

- **The probe's own break-even is 21.0%** at its filled price mix (mean px 0.168, fee 4.16% of cost) — a 0.168 longshot must win **25% more often than its price** to pay for the fee. Post-v83 settled (mean px 0.225): break-even 26.4%, realised 8.3%.
- **$100 of stake in the current flow costs $3.90 in fee** before any view is taken (3.90% of cost post-v83). Every band's gap is negative; the best (0.60–0.80, −0.42pp, n=92) is dormant.

---

## 4. The unit of risk is the match, not the leg

No rule field has an event/family unit: `maxMarketLegsPerMarketId = 2` is per marketId, and `maxMarketSlugPositions = 15` counts the research **category** (`src/lib/exposure-cap.ts:40`), not the event. Market ids `dota2-xtreme-tt2-2026-12-27`, `…-game1`, `…-game2`, `…-game3` are four markets of one match, all resolving on the same team.

**Post-v83 flow: 23 C-200 legs across 14 match families; max 4 legs/family.**

- `dota2-xtreme-tt2-2026-12-27` — **4 legs** ($19.85 booked, 3 filled = **$14.89 filled exposure**), all TEAM TIDEBOUND, NET −$10.29.
- `dota2-z10-spirit1-2026-12-26` — 3 legs ($14.89), SPIRIT ACADEMY, −$10.29. `dota2-legend1-yes` — 2 legs, LEGENDS GAMING, −$10.34. `dota2-p-spirit1` 2 legs, `dota2-tr7-tt2` 2 legs (+$4.77), `dota2-yes-4p` 2 legs, 4PIRATES, −$10.35.
- **Live era, first leg of a family vs the stacking (settled, non-swarm, n=304):** first legs n=238, NET −$349.11 (−14.7%), ex_net −0.39pp CI [−5.04,+6.02]; **extra legs n=66, NET +$282.59 (+48.3%), ex_net −3.28pp CI [−12.78,+9.20]**. The extra legs' dollars are **one leg** (+$267.09, `nba-atl-bos-total-196pt` 11-27): ex-top-1 the dropped set is **+$15.50** on $585.54. The **same-outcome-token** subset (same team, two markets) is n=56, NET +$15.00, **ex_net −6.53pp CI [−17.66,+6.47]**.
- **So the honest shadow of "one leg per family" is −$282.59** (i.e. it would have removed a win), and ex-that-leg ≈ zero. I am **not** claiming family stacking loses money — it is break-even on the era and the point estimate on same-token duplicates is negative with a CI that spans zero. The claim is about **exposure size and sample independence**: the bot books $4.96 and holds $14.89 on one team; and the probe's leg count treats `-game1`, `-game2`, `-game3` of one match as independent observations (since v81: 7 filled legs on **6** distinct families; since v83: 6 on **5**).
- Family-clustered CI on the residual book: [−4.96,+5.29] vs market-clustered [−4.84,+5.20] — the CI is *not* materially understated at the era level, because the stacking is new. It will be for the probe.

---

## 5. The probe's decision rule, simulated on its own price mix

Post-v81 filled sub-0.20 price pool (n=7): 0.123, 0.133, 0.163, 0.173, 0.193, 0.195, 0.195. Mean 0.168 → break-even hit 21.0%. Bar 30 filled legs reaches in **~6 days** at 4.0 filled legs/day (7/30 filled today; 0/6 settled hits, −$43.95 on $42.18).

- **Null simulation (zero-excess band, 30 legs, 2,000 trials, leg-level bootstrap = the *narrowest* CI available): the approved rule KEEPS 8.1%, REVERTS 91.9%.** Market-clustered is wider, so the real revert rate is ≥ 91.9%.
- **What it demands, by win count (30 legs):** 0–4 wins → KEEP; **5/30 (16.7% hit, ex_net −0.8pp, a loss) → REVERT**; 6/30 → REVERT.
- **The mirror rule would fire too:** "revert only on evidence the band pays (CI95 low > 0)" first fires at 6/30 (20.0% hit vs 21.0% break-even). **Neither branch is decisive at n=30** — which is exactly why the null branch must be written down, and the rule as written resolves the null by reverting.
- **Reality check on the 0/6:** at p=0.168 a fair coin loses all six **33%** of the time. Six legs cannot separate the band from its price; nobody should read 0/6 as a verdict.
- **What a revert restores:** the $17.37 clip. Live-era sub-0.20 legs booked >$5.10: n=37, NET +$33.24 (+4.3%) — but ex-top-1 −$233.85, and **the 6 legs of that shape since v78 are −$122.45**. At today's fill rate: stake/day $20.01 → $70.05 (+$50.04), fee/day $0.83 → $2.91; at the band's lifetime −25.5% ROI (apr-rec-471f07be55d0's own evidence) the extra stake is −$12.76/day.
- **Fill selection, the covariate the probe does not control (G2):** on the outcome anchor (token resolution, not the mark the 12-12 audit's D3 flagged), live-era **filled** n=353 hit 39.1% vs px 40.5 → −1.38pp, **unfilled** n=634 hit 42.9% vs px 40.7 → **+2.24pp**. Unfilled legs carry a counterfactual `realizedPnl` at their booked price, so both sides are measurable. Post-v83: filled 12, 8.3% vs 22.5 (ex −14.20pp); unfilled 2, 50% vs 43.3. The filled-only read the probe pre-registered is therefore a **downward-biased** estimator of the band's own post-fee excess by ~3.6pp. A "KEEP" at 5/30 is unremarkable; a "REVERT" says nothing about the band.

---

## 6. Recommendation 1 — Lane A (ranked first)

**Title:** Amend the sub-0.20 probe's decision rule before the 30-leg bar lands: hold the cap on a null.

- **Hypothesis:** the rule as written resolves a null 30-leg read by reverting `c200LongshotBandFactor` 3.5 → 1, so the cap will be undone by an absence of proof rather than by a result.
- **Measurement:** `scripts/profit-20261227.py` §E (reads `prisma/dev.db` mode=ro): 2,000-trial null simulation on the post-v81 filled price pool, leg-level bootstrap; the win-count table; the mirror-rule threshold; the revert arithmetic.
- **Decision rule:** hold the cap unless the 30-filled-leg market-clustered ex_net **CI lower bound > 0** (the band pays after fee). If that fires, revert to 3.5; if the CI spans zero, hold and re-bar at n=60 **distinct match families** instead of 30 legs (the leg count over-counts siblings: 6 filled legs on 5 families since v83).
- **Refutation:** if the 30-filled-leg read comes back with a market-clustered **CI lower bound > 0** (i.e. the band is measurably profitable while capped at $4.96), my proposal holds a cap on a paying band and is wrong — that is the revert condition it accepts. Conversely, if the cap survives and the band's forward 60-family ex_net CI-low > 0, the whole v81/v83 cap was a mistake and should be reversed wholesale.
- **Expected effect on profit:** removes a ~92% probability of putting $50/day of extra stake back on a band that is 0/6 filled and needs 21.0% hits to break even; expected saving $2.1/day (fee alone at zero edge) to $12.8/day (at the band's lifetime −25.5%), plus the variance of 4×$17 clips/day on a $500 bankroll.
- **Cost:** ~15 minutes (a decision + a note on the approval; no code, no RuleSet write).

## 7. Recommendation 2 — Lane A (ranked second)

**Title:** Cap C-200 sub-0.20 at one leg per match family — the clip is per leg, the bet is per match.

- **Hypothesis:** the $4.96 clip does not bound the exposure it was written to bound, because the same match resolves in 2–4 sibling markets and each gets its own clip.
- **Measurement:** `scripts/profit-20261227.py` §D (post-v83 leg/family table, filled exposure per family, first-leg vs extra-leg cohorts, same-outcome-token subset with market-clustered CI, and the shadow of a one-leg-per-family rule with ex-top-N).
- **Decision rule:** adopt the cap when the share of opened families carrying ≥2 legs exceeds **20%** (post-v83: 4/14 = 29%, top family at **3.0× the clip** — the trigger is met today), and do **not** adopt while the same-outcome-token cohort's ex_net CI-low is > 0 at n ≥ 150.
- **Refutation:** the same-outcome-token cohort (n=56, ex_net −6.53pp CI [−17.66,+6.47]) reaching **CI-low > 0** at n≥150 — then stacking sibling markets is where the edge lives and the cap must be removed. Also: if the era shadow of the rule stays ≤ −$25 per 100 legs, it is not a risk control but a tax.
- **Expected effect on profit:** ~**$0 expected dollars** — the drop shadow is −$282.59 on the era, of which one leg is +$267.09 (ex-that-leg +$15.50 on $585). What it buys: per-match exposure capped at one clip instead of 3–4, fee per independent bet halved, and a probe whose 30 legs are 30 bets. Costs ~40% of probe accrual (compensated by R1's 60-family re-bar).
- **Cost:** ~2 h (field + `eventFamily` wiring at the sizing step + apply script + shadow reader).

---

## 8. What I tested and rejected today

- **Re-open the fee booking / maker credit.** Settled: post-v83 paid `feeBasis='proxy'` 0.05 = 3.9% of cost, validated against the venue schedule (99.68% coverage, 12-12 backfill). One line: no.
- **Call the 0/6 probe read damning.** 33% chance under a fair coin. No.
- **A wallet cap on 0x52b7fc8a** (now n=76, NET −$111.52, −18.9%, ex_net −2.29pp CI [−10.50,+8.56]). CI spans zero; the wallet copy cap closed NO-CHANGE under its own shadow read. No.
- **Cut the STANDARD 0.4–0.6 band again.** Carded, pending 0, no change since the measured 1,027-leg CI-negative read; STANDARD still holds 263 legs / $2,822.88 MTM −$472.19 and rolled 2 new legs in 24 h (nhl-tor-mon +$5.40, nba-bkn-nyk open). Not re-litigated.
- **Cell-hunting for a band to upsize** (cs70-80 is the worst dollar cell at −$139.13, CI spans; 0 of 46 cells clear).
- **Per-event capping as a profit play** — the 11-24 null (27 legs / 24 families, no correlated block) was a different population; today there is a block, and the measured dollars still say ~zero. That is why R2 is framed as exposure, not edge.

**One instrument repair, done in this commit (Lane B):** yesterday's committed instrument died at its first post-commit run because a leg opened without an `entryPrice` for a few hours while the fill check was in flight (`TypeError: unsupported format string passed to NoneType`). `scripts/profit-20261227.py` filters on `entryPrice` and guards every format. Also noted: `scripts/profit-band-report.py` does not run in this environment (numpy `_core._multiarray_umath` import error, Python 3.9) — the base the mandate names is unavailable, which is why this instrument carries its own helpers.

---

## 9. IF YOU WERE NOT HERE

Hold the cap and **re-bar the probe at 60 distinct match families with a null-preserving rule** — the single highest-conviction action, because the only thing between this book and a $17.37 clip is a decision rule that reverts 91.9% of the time on no evidence.

**The measurement that would unlock the next change** (unchanged from yesterday, re-dated): the live-size cohort (v78+, clip ≤ $5.10, n=64 today, ex_net +0.90pp CI [−10.05,+13.70], NET −$11.56) at **n ≥ 150** — ~14 days at 6 settled legs/day. It has moved from +12.0% to −3.8% in 24 h, which is the whole argument for waiting.

