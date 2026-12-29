http://192.168.1.10:3013/drafts/profit-recs-20261229

# The 10-26 drift fix was priced on a price-side-inverted shadow; the cohort it admitted is −11.5% NET — HOLD the decay bar

**Date:** 2026-12-29 08:4x CST · **RuleSet in force:** v83 (unchanged) · **Instrument:** `scripts/profit-20261229.py` (committed with this file, **12/12 self-checks PASS**; reads `prisma/dev.db` mode=ro and `data/drift-shadow.jsonl`; `--truth-check` re-fetches 5 venue winners; `scripts/drift-direction-read.py` repaired in the same commit)
**Basis:** OUTCOME = `OutcomeReview.finalOutcome` names the leg's own token, else resolved-only `realizedPnl` sign; **px** = mean `entryPrice` (our booked price); **excess** = hit% − px; **hurdle** = mean `rate·p·(1−p)`; **ex_net** = excess − hurdle. EXIT = `realizedPnl` GROSS, NET = gross − (`feeUsd`+`feeExitUsd`), over `simulatedPositionSize` = **DOLLARS at risk**. Dedupe: first leg per bot|wallet|market|outcome. CI = market-clustered bootstrap, seed 7.

---

## 0. The one paragraph

**The eight-week-old directional drift fix (2026-10-26) was approved on a shadow read that is 27.6% garbage, and the cohort it admitted since then is the worst one on the lane.** `data/drift-shadow.jsonl` carries **3,997 named-outcome rows written before the 2026-11-09 token-identity fix** whose recorded `currentPrice` is the **complement token's price** — their calibration is inverted (recorded 0.80–1.00 "hits" **36%**; recorded 0.10–0.20 "hits" **65%**; five for five on the venue archive: NRG recorded 0.80, MOUZ won). They are 27.2% of the favourable cohort, and they are why the 10-20 read printed favourable **+7.40pp ex_net** (their ROI +25.8%) against a calibrated **+2.35pp CI [+1.74,+3.95]**, which lives almost entirely in **0.60–0.80 favourites** the lane does not trade. On the acted book the favourable cohort is real and negative on dollars: **n=90 filled, $822.20 at risk, NET −$94.29 (−11.5%)**, ex_net **+0.45pp CI [−7.08,+10.50]** — i.e. a coin that pays the fee. **No rule moves today.** One ask: hold the tripped per-signal drift decay bar, because the only live licence to loosen `maxPriceDrift` is currently reading a cohort the clean data says **loses** (−3.36pp ex_net, CI [−3.76,−1.08], n=3,709 post-fix blocked).

---

## 1. The contradiction, and the artifact behind it

Two honest measurements disagree, and the disagreement is itself the finding.

- **The shadow (blocked candidates, 10-20 read, re-run today unchanged):** favourable `+25.8%` ROI CI [+22.6,+29.5] vs adverse `−12.6%` CI [−14.5,−10.5] (`scripts/drift-direction-read.py`, pre-repair output).
- **The acted book (the cohort that fix admitted, n=90):** NET **−$94.29**, −11.5% on $822.20; ex_net **+0.45pp**.

The shadow splits into a calibrated half and an inverted half:

| population (settled, ex-$0.10 dust, deduped) | n | hit | mean px | excess |
|---|---:|---:|---:|---:|
| YES/NO — pre-11-09 | 6,802 | 77.3% | 76.6% | **+0.65pp** ✓ calibrated |
| YES/NO — post-11-09 | 1,473 | 62.1% | 66.2% | −4.04pp ✓ calibrated |
| **named outcome — pre-11-09** | **3,997** | 47.8% | 54.1% | **−6.25pp, INVERTED** ✗ |
| named outcome — post-11-09 | 2,236 | 57.9% | 59.3% | −1.40pp ✓ calibrated |

The bad class by recorded price: 0.0–0.2 → hit **64.7%** vs px 15.1%; 0.2–0.4 → 52.9% vs 31.2%; 0.6–0.8 → **36.2%** vs 68.6%; 0.8–1.0 → **36.0%** vs 91.8%. A token recorded at 0.90 cannot hit 36% unless the recorded 0.90 belongs to the other token. Venue check (`--truth-check`, clob archive, 5/5):

- `cs2-mouz-nrg-2026-09-17-game2` — recorded **NRG @ 0.800** (wallet paid **0.180**) → venue winner **MOUZ**
- `cs2-shin-eb1-2026-09-17-game1` — recorded **EHISTO BASE @ 1.000** (wallet 0.400) → **ShindeN**
- `cs2-gls1-elemen1-…-map-handicap-away-1pt5` — recorded **ELEMENTALS @ 0.795** (wallet 0.230) → **Galorys**
- `itf-faurel1-batsab1-2026-09-17` — recorded **YANNIS BATSABAKEN @ 0.840** (wallet 0.140) → **Thomas Faurel**
- `itf-dourad1-soares1-2026-09-17` — recorded **MARIANA SOARES @ 0.735** (wallet 0.250) → **Jennifer Rosa Dourado**

The wallet's price was the right side; the bot's recorded price was the complement. That is the pre-2026-11-09 token-identity defect, and the drift-shadow file still carries it.

**What the fix is actually worth, on calibrated rows only:**

| cohort (calibrated: YES/NO both eras + named post-11-09) | n | hit | px | ex_net | CI95 |
|---|---:|---:|---:|---:|---|
| favourable drift | 3,880 | 85.2% | 82.4% | **+2.35pp** | [+1.74, +3.95] |
| adverse drift | 6,631 | 62.7% | 65.1% | −3.21pp | [−3.44, −1.30] |
| favourable 0.10–0.20 | 49 | 16.3% | 14.1% | +1.62pp | [−8.20, +13.91] |
| favourable 0.20–0.40 | 217 | 36.4% | 31.6% | +3.73pp | [−1.70, +12.33] |
| favourable 0.40–0.60 | 354 | 55.9% | 50.7% | +4.05pp | [−0.65, +10.90] |
| **favourable 0.60–0.80** | 580 | 76.9% | 70.6% | **+5.30pp** | **[+2.51, +9.98]** |
| favourable 0.80–1.01 | 2,680 | 96.1% | 94.4% | +1.39pp | [+0.79, +2.54] |

That is the whole story of the fix's upside: **the only CI-positive favourable cell is 0.60–0.80 favourites** — a band the lane barely trades. Every band C-200 actually trades (0.10–0.40) has a CI spanning zero even before the fee.

**And the shadow can never clean this up by waiting:** all 5,328 favourable rows are **pre-2026-11-09**; post-11-09 favourable rows **n = 0**. After the 10-26 gate began admitting favourable drift, those candidates are no longer *blocked*, so they are never written to a blocked-candidate shadow. The only instrument that can price the fix is the acted book.

---

## 2. The acted book: the cohort the fix admitted pays the fee

C-200 live era (v68+), filled, settled, deduped, non-swarm: **n=323, $3,071.55 at risk, gross −$36.57, fee $101.21, NET −$137.78 (−4.5%)**.

| signed drift (detected − wallet entry) | n | cost | NET | netROI | OUT n | hit | px | ex_net | CI95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **favourable** (< −0.5¢) | 90 | $822.20 | **−$94.29** | **−11.5%** | 89 | 42.7% | 41.2% | **+0.45pp** | [−7.08, +10.50] |
| flat (±0.4¢) | 15 | $140.64 | +$32.18 | +22.9% | 15 | 46.7% | 45.3% | +0.32pp | [−25.63, +27.99] |
| adverse (> +0.4¢) | 218 | $2,108.71 | −$75.67 | −3.6% | 217 | 38.2% | 40.8% | −3.53pp | [−8.55, +3.06] |
| ALL | 323 | $3,071.55 | −$137.78 | −4.5% | 321 | 39.9% | 41.1% | −2.24pp | [−6.01, +3.90] |

Controls on the favourable cohort (every one of them says "not a discovery, not a rescue"):

- **non-short-TTR only:** n=43, NET −$98.86 (**−23.6%**)
- **second half of the sample:** n=51, NET −$87.75 (−26.8%); first half n=39, NET −$6.54
- **dota2 inside it:** n=49, NET −$88.30 (**−28.7%**) — the entire favourable loss is one category
- **ex-top-wallet:** n=69, netROI −0.9%, ex_net +5.63pp CI [−3.56,+17.00]
- **by band:** 0.20–0.40 fav n=49 hit 22.4% vs 30.6% = **−9.20pp** CI [−19.17,+4.26]; 0.60–0.80 fav n=23 +12.96pp CI [−2.20,+27.19]

**Acted book by outcome type × era** (the token-identity fix is a clean boundary):

| | n | NET | netROI | ex_net | CI95 |
|---|---:|---:|---:|---:|---|
| YES/NO post-11-09 | 46 | **+$276.47** | +50.3% | +2.55pp | [−10.39, +19.23] |
| named post-11-09 | 247 | **−$270.32** | −12.3% | −1.36pp | [−5.75, +4.90] |
| YES/NO pre-11-09 | 19 | −$134.53 | −69.3% | −23.42pp | [−40.55, −4.38] |
| named pre-11-09 | 11 | −$9.40 | −7.0% | −4.97pp | [−29.47, +17.76] |

Every cell spans zero on the outcome basis except the 19-leg pre-fix YES/NO cell. The recent bleed is the **named-outcome** book (esports team-name markets, 247 legs, −$270) — consistent with the approved-but-unapplied 12-28 card to block `dota2` on C-200 (`apr-rec-efe3cfdee254`), which is not mine to apply.

---

## 3. Tested and rejected today (so nobody re-opens them)

- **Revert the 10-26 directional drift fix.** Rejected. The fix's shadow justification is contaminated, but the *clean* shadow says favourable drift is mildly **positive** (+2.35pp ex_net, CI [+1.74,+3.95], driven by 0.60–0.80 favourites), and the acted cohort's CI spans zero. Reverting on n=90 with a CI that spans is not licensed. What the fix lacks is a *revenue* case in the bands the lane trades, not a case for restoring the absolute gate.
- **Capital velocity as a lever for C-200.** Closed. C-200's open book is **5 legs / $29.30**, mean age 18h, median 7h, 4 capital-days — capital is not the binding constraint and never has been. Live-era settled: 1,087 legs, $12,263 cost, NET +$62.56, **7,718 capital-days → +$0.0081 per capital-day**, mean hold 14.0h.
- **STANDARD's stranded capital.** Real but not actionable: **263 open legs / $2,838.68, mean age 3,370h, median 3,500h, 244 legs >90 days, 36,932 capital-days** — frozen by design at the v82 cap 263/263, and STANDARD is out of both goals. Note the standing baseline's "1,269 open legs / 357 distinct bets" does **not** reproduce: `PaperTrade` open rows today are **286 non-demo (5 C-200 + 263 STANDARD + 18 demo excluded)**. Report the contradiction; the stranded-capital claim stands on the 263-leg STANDARD book, not on 1,269.
- **Fillability caveat.** Unchanged and still unmodelled: every acted-book figure is at our booked `entryPrice` (the −0.02 maker assumption). The favourable cohort is the one most exposed to it.

---

## 4. THE RECOMMENDATION (one, Lane A — raise only, nothing applied)

**Hold the tripped per-signal drift decay bar — do not bring a `maxPriceDrift` / `longshotDriftPct` relaxation forward on it.**

- **Hypothesis.** `decayBarPerSignal` (tripped: cohort7d −$0.12 vs the $0.50 bar, 37 consecutive days ≤ bar, `data/drift-shadow-summary.json`) is being read on a series that is **27.6% price-side-inverted**, and the relaxation it licenses would admit a cohort the clean recent data says loses money.
- **Measurement.** `scripts/profit-20261229.py` §E (drift-shadow.jsonl, 14,508 settled deduped rows, calibration-by-(type, era), clean-vs-mixed split, 5-market venue truth via `--truth-check`) and §C/D (the acted book). `scripts/drift-direction-read.py` now prints the calibrated population as its headline and quarantines the 3,997 rows.
- **Decision rule.** Mark the bar benchmark-only (or re-base it to the calibrated population) when **either** (a) the contaminated share of the bar's series > 10% — today **27.6%**, **or** (b) the clean post-fix blocked cohort's ex_net CI-low < 0 — today **−3.36pp CI [−3.76, −1.08], n=3,709** (YES/NO-only −4.88pp CI [−6.14, −1.84], n=1,473). Both fire.
- **Refutation.** If the calibrated YES/NO-only post-2026-11-09 blocked cohort reads **ex_net CI-low > 0** on ≥400 fresh rows (i.e. the drift gate is holding back a paying cohort), the bar is right and the relaxation should be brought forward — withdraw this ask. Likewise if the 3,997 named-pre rows are shown to be correctly priced (venue resolutions contradict the 5 spot-checks), the contamination argument dies.
- **Expected effect on profit.** Zero until someone acts on the bar; the value is that the one live licence to loosen the drift gate is currently pointed at a **−3.36pp** cohort. If a relaxation fires at today's blocked flow (~76 candidates/day post-fix) it admits roughly **−$0.34/leg at the $10 shadow stake ≈ −$26/day** of paper loss; the hold prevents that.
- **Cost.** 30–60 min (mark `decayBarPerSignal` benchmark-only or re-base it on the calibrated population; no RuleSet value changes).

**Corollary for the record — do not relax `maxPriceDrift` on this bar.** The clean reversed tail (`drift > 2¢`, calibrated: n=2,118, net −15.4% CI [−19.3,−11.9]) is the worst cell in the shadow, and the pre-registered 10-20 read that said otherwise was the contaminated one.

---

## 5. IF YOU WEREN'T HERE

**Hold the drift decay bar and let the pre-registered sub-0.20 probe run.** Nothing on this book has a CI-positive edge in the bands the lane trades; the one place a rule could still be loosened on this week's evidence (the decay bar) is backed by an inverted series and a −3.36pp clean cohort. Next unlock measurements are unchanged: the probe (7/30 filled, 0/7 settled, −$49.11) and the live-size cohort (v78+, ex_net −1.65pp CI [−10.85,+10.35], n=73 → needs n≥150).

---

## 6. Instrument and Lane B repairs done in this commit

- **`scripts/profit-20261229.py`** — new, sections A–F, `--selftest 12/12`, `--truth-check` (keyless clob archive, 5/5 confirm the complement-price signature). Reproduces today's acted-book and shadow numbers line for line.
- **`scripts/drift-direction-read.py` — Lane B repair, done here.** Its headline is now the **calibrated** population (YES/NO both eras + named from 2026-11-09), which changes its favourable read from **+25.8% ROI (CI [+22.6,+29.5]) to +3.6% (CI [+1.6,+5.9])**; the 3,997 contaminated rows are printed in a quarantined block with their inverted calibration. Docstring carries the guard and the reason. No decision path, no RuleSet, no prisma write touched.

QUEUED: 1 (Lane A — hold the per-signal drift decay bar; see §4)
