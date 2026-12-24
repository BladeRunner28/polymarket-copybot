# The bar you approved yesterday cannot be read: its population is half the cell we just re-keyed, and the legs the reviewer left out carry the "edge"

http://192.168.1.10:3013/drafts/profit-recs-20261224

**Date:** 2026-12-24 07:50 CST · **RuleSet in force:** v82 (unchanged since 12-23 02:02 UTC; `standardMaxOpenPositions` 1300→263 = STANDARD paused; one field from v81)
**Instrument (committed with this file):** `scripts/profit-20261224.py` — read-only, DB `mode=ro`, **12/12 self-checks PASS**, read 2026-12-24 13:46 UTC
**Cost basis everywhere:** `simulatedPositionSize` = dollars at risk (never × entryPrice). `gross` = `realizedPnl` **as stored — GROSS of the fee**. `fee` = `COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0)`. **`NET` = gross − fee.** Level = one deduped leg. CIs = market-clustered bootstrap 2,000 draws, seed 7. `excess` = hit% − mean entryPrice (pp); `hurdle` = mean `rate·p·(1−p)`; `ex_net` = excess − hurdle. Hit = `OutcomeReview.finalOutcome`; legs with **no** review row are given the outcome **inferred from the payoff** (resolved + `realizedPnl ≤ −0.99·size` = loss; `realizedPnl > 0` = win) and **both bases are printed** on every load-bearing cell.

---

## 0. The one paragraph

**The residual book is net-flat to the cent, the fee stamp is now verified against the venue, and both load-bearing claims behind yesterday's approved pre-registration fail on today's read.** Live-era C-200 non-swarm: n=281, $2,835.83 cost, **gross +$89.13 (+3.1%), fee $92.75 (3.27%), NET −$3.62 (−0.1%)**, excess **+0.28pp CI [−4.92,+5.76]** against a **1.02pp** fee hurdle (the stamped rate matches the venue's published schedule **76/76** — not a proxy error). Yesterday's ask (rec-c9006517c11f, approved 12-23: *100 filled copyScore≥80 C-200 legs at net excess CI low > 0, then move volume off the short-TTR lane*) has two defects visible now: **(a) the +25 swarm boost adds copyScore, so 49 of 52 swarm legs (mean 93.5) sit inside `copyScore≥80` — the bar would pool the +6.82pp clean cohort with a −10.24pp cohort (53%/47% of the same population), one of which is the very cell just re-keyed; (b) the clean supply has collapsed to 0.40 filled legs/day over 5 days (0,0,0,0,1) and boosted legs are zero since 12-23 — 100 legs is ~250 days.** And the statistic does not match the money: the 35 cs≥80-clean legs the reviewer labelled read **ex_net +10.54pp and +7.7% NET**; the 8 legs with no review row turn them into **+6.82pp and −4.1% NET** — the "+10.5pp main-lane edge" is mostly the label set. **Recommendation: one ask, to fix the bar before leg 1 is counted. No Lane A change.**

---

## 1. What changed in 24 h, and reproduction of yesterday's numbers

No rule change: v82 is still the top row, still one field from v81. What moved is data.

| live-era C-200 non-swarm | 12-23 brief | today (§B, §D6) | note |
|---|---|---|---|
| n | 271 | **281** | the 10 legs settled since are the post-v82 cohort |
| cost / gross / fee / NET | $2,786.21 / +$70.01 / $91.02 / −$21.01 | **$2,835.83 / +$89.13 / $92.75 / −$3.62** | delta = +$49.62 / +$19.12 / +$1.73 / +$17.39 exactly |
| gross ROI / net ROI | +2.5% / −0.8% | **+3.1% / −0.1%** | net-flat |
| excess (label-only) | +0.10pp CI [−5.04,+5.38] (n=262) | **+0.25pp CI [−5.25,+5.48]** (n=267) | same basis |
| excess (+inference, all 280) | — | **+0.28pp CI [−4.92,+5.76]** | new basis today |
| cs≥80 clean, label-only | n=35, +10.54pp CI [−2.63,+25.96] | **n=35, +10.54pp CI [−2.63,+25.96]** | bit-identical |
| swarm, label-only | n=43, −13.77pp CI [−23.69,−0.58] | **identical** | unchanged |

Yesterday's book reproduces exactly — the 10 legs settled since account for the entire delta — and the two headline cells are bit-identical. **The thing yesterday's table did not have is the same cells with the unlabelled legs counted.**

---

## 2. The bar, and why it cannot be read as written

### 2a. `copyScore≥80` contains the cell we just re-keyed

`§D1`: the boost adds 25 to copyScore, so boosted legs average **93.5** (min 68.1, max 111.9) against **65.4** (max 89.4) for the clean book.

| cell | n | cost | NET | net ROI | excess | ex_net | CI (excess) |
|---|---|---|---|---|---|---|---|
| cs≥80, **non-swarm** | 43 | $395.73 | −$16.36 | **−4.1%** | +7.92pp | **+6.82pp** | [−4.79, +20.09] |
| cs≥80, **swarm** | 49 | $638.27 | −$267.83 | **−42.0%** | −9.20pp | **−10.24pp** | [−20.04, +2.77] |

**49 of 52 swarm legs are inside the bar's population.** The bar exists to test the gap between the lane reading +6.8pp (clean cs≥80) and the lane reading −2.06pp (short_ttr); as written it would pool the clean cohort with a −10.2pp cohort the operator just asked to be neutralised, so whether it trips would be a function of how many boosted legs arrive, not of the main lane.

### 2b. The supply that made the lane look testable is gone

`§D2` — copyScore≥80 decisions per day (DecisionJournal, isDemo=0):

| day | decisions | copyScore≥80 | paper_copy |
|---|---|---|---|
| 12-19 | 490 | 326 | 10 |
| 12-20 | 859 | 284 | 12 |
| 12-21 | 291 | 137 | 9 |
| 12-22 | 421 | 320 | 4 |
| **12-23** | 334 | **30** | 0 |
| **12-24** | 132 | **25** | 3 |

The re-key (code `b331225d`, live 12-22) cut the high-score stream ~90% in two days: the ~300/day plateau was the boost. `§D3`, main-lane (non short-TTR) filled legs, clean / boosted: 2,7,5,3,3,4,1,4,**0,0,0,0,1** / 1,1,0,1,0,2,2,1,2,6,3,**0,0** across 12-12…12-24.

| window | clean main filled | rate | 100 legs at that rate |
|---|---|---|---|
| last 5 d | **2** | 0.40/day | **~250 days** |
| last 7 d | 9 | 1.29/day | ~78 days |
| last 14 d | 35 | 2.50/day | ~40 days |
| last 5 d, clean+boosted (pre-rekey tail) | 14 | 2.80/day | ~36 days |

Yesterday's 27-day estimate was priced on the 14-day rate, which was mostly boost-driven. At the live clean supply the bar takes **~250 days**, and the boosted legs that made the lane look 2.5× larger are now zero. A bar that takes eight months to read is not a bar.

### 2c. The statistic is not the P&L — and the label set was holding it up

`§D6`/`§E`, the same 43 clean cs≥80 legs:

| basis | n | gross | NET | net ROI | ex_net |
|---|---|---|---|---|---|
| reviewer-labelled legs only | 35 | +$28.82 | **+$20.42** | **+7.7%** | +10.54pp CI [−2.63,+25.96] |
| + the 8 legs with no review row | 43 | −$3.58 | **−$16.36** | **−4.1%** | +6.82pp CI [−4.79,+20.09] |

The 8 missing legs are two winners (+$31.93, +$30.58) and six losers (−$17.99×5, −$4.96) — all $17.99/$25 clips at 0.21–0.39 except one $4.96: adding them takes ex_net from +10.54 to **+6.82pp**, CI from "nearly excludes zero" to clearly spanning it, and NET from **+7.7% to −4.1%**. Both bases are on the same 43 rows — the difference is entirely which legs the reviewer wrote a row for.

And even on the full basis the sign of the statistic disagrees with the sign of the money: **uniform-$1-stake EV/risk +8.9%, actual NET ROI −4.1%**. Mechanism, by price band inside cs≥80:

| band | n | mean clip | hit | mean px | ex | net ROI |
|---|---|---|---|---|---|---|
| 0.0–0.2 | 1 | $25.00 | 0.0% | 7.4 | −7.4pp | −104.6% |
| 0.2–0.4 | 24 | **$13.11** | 29.2% | 32.9 | **−3.73pp** | −3.9% |
| 0.4–0.6 | 11 | $2.25 | 72.7% | 50.9 | +21.79pp | **+40.1%** |
| 0.6–0.8 | 7 | $4.49 | 100.0% | 71.7 | +28.26pp | **+38.8%** |

Winners: n=22, mean clip **$6.79**, mean px 0.521. Losers: n=21, mean clip **$11.73**, mean px 0.340. The dollars sat on the cheap side — which under the old sizer took the larger clip — and the wins sat in the favourite tail. v81's flat $5 band caps end that distortion going forward, which is a second reason the historic +6.8pp is not evidence about the next 100 legs.

---

## 3. Everything else I checked today

**The fee is verified, not assumed** (`§C`): 76 of 281 live-era legs match a venue-published schedule in `data/fee-schedules.jsonl` by slug, and the stamped rate agrees on **76/76** (43 `sports_fees_v3` 0.05, 12 `weather_fees` 0.05, 8 `culture_fees` 0.05, 7 `politics_fees` 0.04, 4 `crypto_fees_v2` 0.07, 1 `nfl_cfb_oct26` 0.03, 1 `economics_fees` 0.05). The 1.02pp hurdle is real; "our proxy over-charges" is closed.

**By band, ex_net (worst place to pay a fee is mid-band, as the first principle says):** 0.00–0.10 n=11 **+2.25pp** (+30.5% net); 0.10–0.20 n=26 **+0.59pp** (−4.1% net); **0.20–0.40 n=126 −0.72pp CI [−7.90,+8.74]** (−1.3% net, 40% of book cost and 100% of today's flow); 0.40–0.60 n=27 **−4.78pp** (−21.7% net, v79 already skips); 0.60–0.80 n=91 **−0.28pp** (−1.5% net).

**copyScore is not monotone** (`§F`): cs 50–60 −0.88pp (n=106, +5.1% net), cs 60–70 −0.44pp (n=84, +14.2% net), **cs 70–80 −8.96pp CI [−21.66,+6.07] (n=39, −36.8% net — the worst dollar cell in the book)**, cs 80–90 +6.82pp (−4.1% net). The prior that "the score is a quality ranking" is not safe anywhere; the 70–80 cell is ~1–2 legs/day at $5 (~$0.30/day of expected damage), so this is not a proposal, only a warning for whoever next argues from a score threshold.

**The stale adverse exit is neutral here** (`§H`): 22 exited legs realised −$159.23; on the 21 with a known outcome, hold-to-resolution = −$148.27 vs −$148.18 realised → **delta −$0.09**. The prior card's +$922 finding belonged to the older, larger-clip book.

**Forward cohort** (`§G`): post-v81 12 filled legs, cost $59.54, gross +$24.22, fee $2.09, **NET +$22.13 (+37.2%)**; post-v82 10 legs, NET +$17.39. n=12 is not a sample — the point is the live flow is not bleeding. Open C-200 = 4 legs / $19.40; STANDARD 263 legs / $2,836.68 (paused). Decisions today 132 → 10 copies.

---

## 4. Ranked recommendations

### R1 (Lane R — the only one) — AMEND the approved bar before leg 1 is counted

- **Hypothesis.** The main-vs-short-TTR reallocation can only be decided from a clean, accruable copyScore≥80 population if the bar (i) excludes swarm-boosted legs and (ii) carries a supply-based stopping rule; as approved it would pool 49 boosted legs (ex_net −10.24pp) with 43 clean legs (+6.82pp, NET −4.1%) and needs ~250 days at the live clean supply.
- **Measurement.** `scripts/profit-20261224.py` §D1 (population overlap), §D2 (high-score decision supply by day), §D3 (clean main-lane accrual 0.40/day over 5 d), §D5/§D6 (both label bases), from `prisma/dev.db` (`mode=ro`) + `data/fee-schedules.jsonl`. Population = live-era C-200 filled, deduped, post-v68, clip<$90.
- **Decision rule.** Amend if, over the next 14 days, clean main-lane filled legs stay below **1.3/day** (0.40/day over the last 5). New text: *population = C-200 filled legs with copyScore≥80 **and** no `Swarm Detected` tag; stopping rule = evaluate at 60 days or 40 filled legs, whichever first; if fewer than 25 filled legs exist at day 60, the bar is VOID and no reallocation is proposed.*
- **Refutation.** If the clean main-lane supply returns to **≥2.5 filled legs/day for 14 consecutive days**, the 100-leg bar fills in ≤40 days — drop the stopping rule and keep only the population fix.
- **Expected effect on profit.** None directly. It stops a sizing decision being made on a statistic that pools the re-keyed cohort and reads positive on legs the reviewer omitted. **Cost ~30 min** (approvals record + re-register; no code, no RuleSet row).

**No Lane A recommendation.** Nothing clears a bar: the residual lane is net-flat (−$3.62 on $2,836), every band's excess CI spans zero, the positive cells are 11–43 legs, and the one large misallocation (84% of risk at ex_net −2.06pp) can only be corrected after the contrast is measured. Instrument repairs performed directly this run: **none** (script only).

---

## 5. IF YOU WEREN'T HERE

Publish the amended bar definition and leave the residual lane running unchanged at its $5 clips: no rule change on this book is supported by the evidence, and the measurement that would unlock one accrues at two clean legs per five days.

---

## 6. Not proposed, and the contradictions reported

- **The swarm cell is CI-ambiguous on the second label basis.** Label-only: **−13.77pp CI [−23.69,−0.58]** (excludes zero — yesterday's reading). With the 8 legs the reviewer skipped: **−10.54pp CI [−19.71,+2.53]** (spans zero), n=51 of 52. Same direction on every basis; significance is not. Either way the re-key is live and the cell is no longer produced (0 boosted legs since 12-23).
- **The fee-net read path** (`FEE_NET_LEDGER`) is still unset and `feeNetLedgerEnabled()` is called by nothing. The queue already carries 8+ approved asks on it (16–20 unapplied windows flagged 12-02→12-06); I am not adding a ninth. With the venue rate verified, every published PnL is gross of a fee that is 3.27% of live-era notional.
- **Pausing the residual C-200 lane** — still not proposed: it would save at most ~$0.50–2/day at $5 clips and would end the short-TTR forward read (ex_net −2.06pp CI [−6.72,+4.82], 5.6 legs/day, 100 legs in ~18 days), the only population left that can still move.
- **Raising the $5 band caps** — not proposed: the cells that would receive the dollars (0.20–0.40, ex_net −0.72pp; cs 70–80, −8.96pp) have no CI that supports it. The $1,000 cap sits 98% idle (4 open legs / $19.40), and that is the correct amount of risk given the evidence.

---

## 7. Reproduction

```
cd ~/polymarket-copybot
python3 scripts/profit-20261224.py     # 12/12 self-checks PASS, read 2026-12-24 13:46 UTC
```

Self-checks assert: v82 is one field from v81; swarm + clean reconciles to the live-era total; every live-era non-swarm leg carries a fee stamp with realizedPnl gross; the residual book is net-flat (|net ROI| < 3%, |excess| < 2pp, CI spans zero); the fee stamp matches the venue schedule on ≥90% of matched legs; swarm legs score >80 on average while clean legs score <80; ≥50% of swarm legs fall inside copyScore≥80; cs≥80 has positive excess and negative NET ROI; cs 70–80 is the worst score bucket; clean main-lane filled legs in the last 5 days ≤3; the stale-exit delta is <5% of exited realised; inferred labels are ≤10% of labelled legs.
