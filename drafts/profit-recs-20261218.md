# The post-v77 live book is one longshot; the v78 doubling's exit bar is 97 days out, not 60 — and its 30-day reach check is a coin flip

http://192.168.1.10:3013/drafts/profit-recs-20261218

**Date:** 2026-12-18 07:40 CST · **RuleSet in force:** v78 (`shortTtrPremiumBandFactor` 4 — applied 2026-12-17 13:05 UTC; `c200SkipBandRange` still `""`; the 0.20 main-path floor live since v77)
**Instrument (committed with this file):** `scripts/profit-20261218.py` — read-only, **16/16 self-checks PASS**
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk (never × entryPrice). Level = one deduped bet (first leg per bot|wallet|market|outcome by `openedAt`). CIs = market-clustered bootstrap (2,000 draws, seed 7; seeds 1–20 for robustness). `hit%` = EXIT sign (`realizedPnl > 0`); the OUTCOME basis (hit = `OutcomeReview.finalOutcome` matches the leg's token, break-even hit rate = entry price) is labelled wherever used. Clock = entry vintage (`openedAt`).

---

## 0. The one number

**Since v77 (4.88 days), the C-200 settled-filled book is 44 legs / $240.98 / +$58.95 — and one sub-0.20 leg is +$83.46 of it. Ex that leg the live book is −$24.51 (−10.2%). The two bands the last two RuleSets touched are both bleeding on the filled basis, and the newer change (v78, clip ×2) cannot be judged until late March.**

| post-v77 C-200 settled-filled (deduped, entry vintage) | n | cost | PnL | ROI |
|---|---|---|---|---|
| whole book | 44 | $240.98 | **+$58.95** | +24.5% |
| **ex the single best leg** (`dota2-cok-z10-2026-12-15` @0.193, +$83.46) | 43 | $240.98 | **−$24.51** | **−10.2%** |
| short-TTR 0.40–0.60 (the v77 relax band) | 6 | $29.92 | −$11.74 | −39.2% |
| short-TTR 0.60–0.80 (the v78 doubled band) | 5 | $59.54 | −$28.09 | −47.2% |
| main 0.40–0.60 (v77 relax, main path) | 9 | $20.24 | +$0.94 | +4.6% |
| main 0.20–0.40 | 8 | $39.70 | +$16.12 | +40.6% |
| main 0.60–0.80 | 6 | $26.92 | +$10.78 | +40.0% |
| short-TTR 0.20–0.40 | 8 | $39.70 | −$7.56 | −19.0% |
| short-TTR 0.10–0.20 | 2 | $24.96 | +$78.50 | — (the one +$83.46 leg) |

**The v77 relax cohort is now −21.5%** (`n=15`, $50.17, −$10.80, CI [−67.3, +27.9]), and its own throughput arm reads **3.07 filled legs/day** (< 5 → REVERT) under the cohort population — the split with the lane reading (9.01/d → KEEP) is unchanged from yesterday and R1/R2 on that test are still pending. **The v78 exit bar is 100 filled legs; the cell now fills at 1.02/d, so it lands ~2027-03-25**, not the ~60 days the 12-14 approval priced at 1.9/d.

---

## 1. What actually changed since yesterday

| item | 12-17 read | today (12-18) | delta |
|---|---|---|---|
| short-TTR C-200 0.40–0.60 (filled) | n=82, +9.7%, CI [−12.7,+34.9], ex5 −1.4% | **n=83, +5.5%, CI [−17.8,+29.5], ex5 −5.2%** | 1 leg: `dota2-yes-modus-2026-12-17-game2` @0.506, −$4.99 (**5th straight decline**) |
| short-TTR C-200 0.60–0.80 (filled) | n=103, +3.4%, CI [−9.7,+16.6], ex5 −0.4% | **n=104, +1.0%, CI [−12.6,+14.5], ex5 −2.7%** | 1 leg: `dota2-modus-mnsp-2026-12-17-game2` @0.661, **−$19.85 (the v78 doubled clip)** |
| v77 relax cohort (settled-filled) | n=13, −$3.56, −8.3% | **n=15, −$10.80, −21.5%**, CI [−67.3,+27.9] | 2 legs, −$7.24 |
| v78 revert bar | 0 legs | **1 / 100 filled legs**; bar lands ~**2027-03-25** | first contact = full clip loss |

Both watch cells have **0/20 positive-seed CI lows** (0.40–0.60 range −20.2…−17.2; 0.60–0.80 −13.9…−12.3). The survivor scan is still **NONE** (all four n≥50 cells fail: ex-top-5 negative on every one).

**New measurement — fill selection in the v77 relax cohort (OUTCOME basis, §E).** The 42 deduped intents opened since v77 split 17 filled / 25 unfilled; label coverage 32/42 (15 filled, 17 unfilled):

- filled: n=17 (15 labelled), hit **46.7%** vs px 0.518 → **−5.16pp** CI [−30.0, +19.8]
- unfilled: n=25 (17 labelled), hit **64.7%** vs px 0.504 → **+14.32pp** CI [−9.4, +36.6]
- all cohort: +5.19pp CI [−13.3, +21.2]

That is the same shape as the 12-11 dota2 observation and the **opposite** of the 0.60–0.80 30-day split on 12-14 (filled +7.95pp vs unfilled +9.00pp, not adverse). It is not load-bearing — both CIs span zero and 10 of 42 intents have no outcome label — but it is a reported mechanism: in the 0.40–0.60 band, the resting limit's fills are the losing half, while the pre-registered ROI arm reads the **filled** population. That arm is reading the right thing.

---

## 2. The v78 exit test cannot speak: three measured defects

`drafts/profit-recs-20261214.md` §6 pre-registered: keep while the post-change 0.60–0.80 short-TTR sample holds **filled ROI ≥ +5% AND excess ≥ +3pp** over the next **≥100 filled legs**, revert if the sample reads **ROI ≤ 0 or excess ≤ 0**, or if **fewer than 30 filled legs arrive in 30 days**. Measured against today's cell (`scripts/profit-20261218.py` §D):

1. **The clock.** The approval priced "≈60 days at the current 1.9 filled legs/day". The cell's actual post-v77 rate is **5 filled / 4.88 d = 1.02/d** (pre-v77 30d was 1.83/d; pre-v77 7d 1.86/d — the flow step-change is at v77: short-TTR 0.60–0.80 intents fell from 94 in the 14 days before v77 to **6 in the 4.88 days after** (6.71/d → 1.23/d), while total C-200 intents stayed flat (16.6 → 17.0/d) and the 0.40–0.60 relax took **51% (42/83)** of them). At 1.02/d, 99 legs remain → **97 days → ~2027-03-25** (87 days at the post-v78 1.13/d).
2. **The reach check.** "Fewer than 30 filled legs in 30 days" was a fine reach test at 1.83/d (λ=30×1.83=55, P(<30)=0%). At the cell's current 1.02/d (λ=30.7) **P(<30) = 42%** — the check is a coin flip that would revert the doubling for "not reaching" when it reached exactly as expected.
3. **The dead zone.** Keep needs ROI ≥ **+5%**; revert triggers at ROI ≤ **0%**. Today's filled cell reads **+1.0% ROI / +4.08pp excess** — inside the undefined (0%, +5%) zone on the ROI leg. The rule as written has no verdict for the zone the cell is already in.

**What is NOT refuted:** the approval's own basis was the 30-day **all-intent** outcome excess. Today: 30d all-intent **+7.35pp CI [+1.34, +13.19]** (n=204, 100% labelled); lifetime all-intent +3.32pp CI [−0.42, +7.11] (n=598). Still CI-positive on 30d. The filled subset is +4.08pp CI [−4.47, +12.09]. **Reverting v78 on one leg would be a whipsaw against an unrefuted signal — do not do it.** Fix the bar so the bar can decide.

**Stakes, in dollars:** the doubling has deployed **+$9.93** extra risk so far (1 leg, −$19.85 realised). If the bar waits 97 days it will deploy ~**$982** of extra risk (99 × $9.92) before it reads — on a cell whose point estimate is +1.0% ROI (CI spans zero) and whose expected value at the realised filled ROI is **+$0.20/day, CI [−$2.56, +$2.95]** (+0.08% of the $250 rung). The dollar cost of the defect is small; the point is that a live sizing change is running with no readable exit for a quarter.

---

## 3. Where the money is (and isn't)

**The filled book, lifetime (deduped, 464 legs, $6,496):** −$874.84, **−13.5%** CI [−39.3, +20.6]. 92.6% of that loss (**−$809.85**) is the **$100-tier**: 23 legs, all `BANKROLL_200`, all **sub-0.20** (7 legs at 0.00–0.10 = −$699; 16 at 0.10–0.20 = −$111), cost $2,300, opened **2026-09-28 … 2026-11-27** — 2 legs in the last 30d (−$200), none since the 0.20 main-path floor. **Dead, not live.** Ex-$100: 441 legs, **−1.5%** CI [−22.8, +23.1], ex-top-5 −19.9%. Short-TTR filled: 350 legs, $2,834, **+$279.51 (+9.9%)**, ex-top-5 **−17.2%**; main: 114 legs, −31.5% (same $100 tier).

**Band map (short-TTR C-200 filled, OUTCOME basis for excess):**

- `0.00–0.10` n=13: excess **+1.24pp** CI [−6.96,+16.78], f* 1.3%, live $20.00/leg, ROI +20.0%, **+$0.275/cap-day**
- `0.10–0.20` n=26: **+4.78pp** CI [−10.05,+20.57], f* 5.6%, $18.82/leg, ROI +40.7%, **+$0.696/cap-day**
- `0.20–0.40` n=124: **−0.34pp** CI [−9.01,+7.99], f* −0.5%, $8.75/leg, ROI +1.2%, +$0.021/cap-day
- `0.40–0.60` n=83: **+3.86pp** CI [−7.05,+14.69], f* 7.6%, $4.99/leg, ROI +5.5%, +$0.069/cap-day
- `0.60–0.80` n=104: **+4.08pp** CI [−4.47,+12.09], f* 12.8%, $9.92/leg mean (now $19.84), ROI +1.0%, +$0.014/cap-day

No filled band has a CI-positive excess. Lane all-intent: **+2.18pp CI [+0.22, +4.29]** (n=1,990) — the signal carries ~2.2c per $1 before execution; lane filled: +2.42pp CI [−2.34, +7.03]. That gap is the fill lever already retired on 12-12 (−$16/day at the ask). Volume is not allocated away from edge anywhere I can measure: **there is no cell with a CI-positive filled edge to allocate to.**

**Capital velocity (§I):** short-TTR +$0.158/cap-day (median hold 0.49 d); main −$0.698. Trailing 7 settled days: filled **−$9.98**, all lanes −$104.80, vs the $1,750 rung. Cash: C-200 $7,020.80 on 10 open legs ($59.33); STANDARD $7,122.25 on 291 open legs ($3,135.88, MTM +$712.77 — stale-exit replay already returned NULL 11-12; not re-litigated).

**Esports (12-16 unlock bar):** 66.7% of 7d B200 intents; filled esports n=132 (**bar n≥150 NOT MET**); filled esports ≥0.20 −6.9% CI [−38.1,+25.5], last 14d +4.3%; **89.8%** of the esports loss is the same sub-0.20 $100 legacy tier. No gate raised.

---

## 4. Contradictions and corrections

- **$100-tier definition (three numbers, same class):** yesterday quoted "8 legs / −$653" (the 0.20-floor cohort) and "92.4% of esports loss"; today the ≥$90 clip set is 23 legs / −$809.85 = 92.6% of filled loss and 89.8% of the esports loss. Different populations (clip ≥ $90 vs px < 0.20 vs esports-only); I report today's and do not overwrite yesterday's.
- **Fill-selection sign flips by band:** 0.60–0.80 30d (12-14) filled ≥ unfilled; v77 0.40–0.60 cohort (today) filled −5.2pp < unfilled +14.3pp. Small n, both CIs span zero. Not load-bearing; reported because it is the likely mechanism of the cohort's −21.5%.
- **Instrument repair (Lane B, committed with this file):** `scripts/profit-20261217.py` crashed when re-run today on an open cohort leg (`realizedPnl is None` formatted with `:+.2f`). One-line guard; it now completes **12/12 PASS**. The 12-17 numbers in it are unchanged.
- **Not re-litigated:** STANDARD fill adjudication (fillStatus NULL → not measurable here); the steady-state STANDARD 0.4–0.6 baseline (−7.67% did not reproduce on 12-12); v78's 30d all-intent excess (still CI-positive).

---

## 5. Axes checked and found empty today (so they are not re-derived tomorrow)

- **Survivor scan (money: n≥50, ex-top-5>0, CI low>0): NONE** across both lanes and all bands.
- **Sizing:** the v78 doubling is 1 leg into its own test; the v77 relax is inside its pre-registered window (stop fires at the 12-27 read; its ROI already reads −21.5% at n=15, n≥25 arrives ~12-21); no other cell clears a CI. No RuleSet change is proposed.
- **Capital velocity:** cash is not the constraint ($7.0k/$7.1k idle vs ~$241 deployed post-v77); the constraint is flow × edge.
- **Fillability / entry mechanism:** fill lever retired 12-12; taker ask-basis read closed negative. Cheap-tail fillability remains unmodelled — do not size the 0.10–0.20 cell (+$0.696/cap-day, n=26, CI spans zero) on the strength of its point estimate.
- **STANDARD:** 291 open legs are stranded by the scoping gap, but the 168h exit replay failed its own rule (−$763 PnL for −78% capital-days, recorded NULL).

---

## 6. Recommendation (ranked by expected value)

### R1 — LANE R (pre-registration edit; read-only) — repair the v78 exit test before 2027-01-16

- **Hypothesis.** The v78 (`shortTtrPremiumBandFactor` 4) exit test, as written on 12-14, cannot return a verdict on the doubling within a quarter — its 100-filled-leg bar lands ~2027-03-25 at the cell's post-v77 rate of 1.02 filled legs/day, its 30-day reach check (30 legs) has a 42% false-fire probability at that rate, and its keep/revert thresholds leave the (0%, +5%) ROI zone undefined — which is where today's filled cell (+1.0% ROI, +4.08pp excess) already sits.
- **Measurement.** `scripts/profit-20261218.py` §D, reading `prisma/dev.db` (mode=ro). Post-v77 short-TTR 0.60–0.80 settled-filled rate 5/4.88 d = **1.02/d** (pre-v77 30d 55/30 = **1.83/d**, the ~1.9/d the 12-14 rule priced). 99 legs left → **97 d → 2027-03-25** (87 d at the post-v78 1.13/d). Poisson P(<30 arrivals in 30 d | λ=30.7) = **42%**. Thresholds parsed from the committed 12-14 draft: keep `filled ROI ≥ +5% AND excess ≥ +3pp`, revert `ROI ≤ 0 or excess ≤ 0` → dead zone (0, +5) confirmed.
- **Decision rule.** Pre-register: read the post-v78 short-TTR 0.60–0.80 filled sample **at 2027-01-16** (30 days after v78) and **revert `shortTtrPremiumBandFactor` 4 → 2 if n ≥ 20 and (filled ROI < +5% OR excess < +3pp)**; lower the 30-day arrival floor from **30 → 12** filled legs (P(<12 | λ=30.7) ≈ 3%); resolve the dead zone as failing the keep bar = revert; keep the 100-leg bar as the final read. Expected n at the 30-day read: ~31 (P(n<20) ≈ 1.5%).
- **Refutation.** (a) If the post-v78 cell runs **≥ 2.0 filled legs/day** over the next 14 days, then 100 legs arrives within ~45 days and the clock claim is wrong; (b) if the 2027-01-16 read lands at n < 20 (the bar is unreachable even at 30 days); (c) if the 2027-01-16 read shows **filled ROI ≥ +5% AND excess ≥ +3pp**, the doubling passed its own keep bar and shortening the clock was unnecessary; (d) if the operator's intent for the 100-leg bar was explicitly to grant a full quarter regardless of signal, withdraw.
- **Expected effect.** At point estimate **≈ $0/day** (the doubling is worth +$0.20/day at the cell's realised filled ROI, CI [−$2.56, +$2.95]; the 30-day read changes *when* the decision is made, not what the cell earns). It avoids ~2 months of doubled-clip exposure on an unproven cell (≈ $982 of extra risk across the 99 remaining legs) and removes a 42% spurious-revert risk. **Cost: 0.3 h** (edit the pre-registration text; no DB/RuleSet write).

**No second recommendation.** The v77 relax is inside its pre-registered window — the 12-27 read lands at ~n=43 at the current 3.07 filled/d, and the ROI arm will read it below the −10% stop at today's −21.5% — so ending it is a scheduled decision, not a new ask; R1 (drop the throughput arm) and R2 (band-only revert) from 12-17 are still pending in the approvals inbox. Nothing else computed today clears a CI to justify a size change.

---

## 7. IF YOU WEREN'T HERE

I would not touch the RuleSet today: keep the 0.20 floor, keep v78's clip at $19.84 for now (the 30d all-intent excess is still CI-positive; one leg is not a verdict), and do not pre-empt the v77 read — let it fire on 12-27 and execute it **band-only** (`c200SkipBandRange` → `"0.4-0.6"`, floor untouched). The one thing I would fix with my own hands is the **v78 exit test**: make it read on 2027-01-16, because a pre-registered bar that cannot speak until late March is not a bar — it is a licence to double a ±$2.5/day coin flip for a quarter.

---

## Reproduction

```
python3 scripts/profit-20261218.py     # 16/16 self-checks PASS, read-only
python3 scripts/profit-20261217.py     # 12/12 self-checks PASS (instrument repaired)
```

Wrote: `drafts/profit-recs-20261218.md`, `scripts/profit-20261218.py`, `scripts/profit-20261217.py` (one-line None guard). Read: `prisma/dev.db` (mode=ro), RuleSet v77/v78, `drafts/profit-recs-20261214.md` (thresholds), `data/recommendation-inbox.jsonl`, `data/roadmap.json`. No RuleSet or approval store row was written except the recommendation raised via `scripts/recommend.py` (lane R).
