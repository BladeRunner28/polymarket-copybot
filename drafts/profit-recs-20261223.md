# After the two fixes: a flat book, minus the taker fee — and nothing left to cut

http://192.168.1.10:3013/drafts/profit-recs-20261223

**Date:** 2026-12-23 08:05 CST · **RuleSet in force:** v82 (`standardMaxOpenPositions` 1300 → 263 = STANDARD paused; the swarm +25 re-keyed to ≥3 **distinct** wallets in code, commit `b331225d`)
**Instrument (committed with this file):** `scripts/profit-20261223.py` — read-only, DB `mode=ro`, **16/16 self-checks PASS**
**Cost basis everywhere:** `simulatedPositionSize` = dollars at risk (never × entryPrice). `gross` = `realizedPnl` **as stored — it is GROSS of the fee**. `fee` = `COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0)`, stamped on every settled row (law `rate·p·(1−p)·shares`, `src/lib/fee.ts`). **`NET` = gross − fee.** Level = one deduped leg (first per bot|wallet|market|outcome by `openedAt`). CIs = market-clustered bootstrap 2,000 draws, seed 7. `excess` = hit% − mean entry price (pp); `hurdle` = mean `rate·p·(1−p)` in pp; `ex_net` = excess − hurdle. Read at 2026-12-23 13:53 UTC.

---

## 0. The one paragraph

**Both overnight asks executed (v82 STANDARD pause; swarm re-key). With them in place the residual C-200 lane is a coin flip minus commission, and there is no cell left worth cutting.** Live-era C-200 filled, deduped, post-v68, clip<$90, **non-swarm**: n=271, $2,786.21 cost, **gross +$70.01 (+2.5%)**, **fee $91.02 (3.27% of cost)**, **NET −$21.01 (−0.8%)**; outcome excess **+0.10pp CI [−5.04,+5.38]** against a fee hurdle of **1.01pp** → **ex_net −0.91pp**. Every band that carries dollars fails its own hurdle (0.20–0.40 −3.0% net, 0.40–0.60 −21.7%, 0.60–0.80 −1.5%; 0.10–0.20 −4.1%). The only net-positive band is 0.00–0.10 at +30.5% — **one leg** (+$268.02, 2026-11-27): ex-top-1 of that band is **−$189.13**. The whole +$70 is five cheap $20 short-TTR legs opened 11-20 → 12-15, all **before v81's $5 clamp**, so ex-top-5 the book is **−$611.04 (−21.9%) gross / −$697.44 (−25.0%) net**. Flow is at a record low: **204 decisions today → 1 paper_copy**; open C-200 = **2 legs / $9.95**. Capital turns over fine (median hold 9.1h, $31.85 average deployed of a $1,000 cap) — the constraint is that there is **no measured edge anywhere in the book**, and the one fixed cost (the taker fee) exceeds the point-estimate edge by 10×. **Recommendation: none.** No band, lane or sizing change clears a bar. The measurement that would unlock one is named in §5.

---

## 1. What changed in 24 h, and reproduction of yesterday's numbers

| RuleSet | created (UTC) | change |
|---|---|---|
| v82 | 2026-12-23 02:02 | `standardMaxOpenPositions` 1300 → 263 — exactly ONE field vs v81 (§A) |

The swarm re-key is `b331225d` (code, not a RuleSet field) — the +25 now needs ≥3 **distinct** wallets in the prior hour; in the live era **0 of 1,077** C-200 decisions ever had ≥3, so the boost is now dead code (as intended).

Yesterday's figures, re-read today (the DB moved by one settled leg):

| live-era C-200 filled, clip<$90 | 12-22 brief | today (§B) | note |
|---|---|---|---|
| swarm tagged | n=51, −$266.58 (−40.5%), OUT −13.97pp CI [−24.81,−1.36] | **n=52, −$256.52 gross / −$280.75 net (−42.3%), OUT −12.71pp CI [−23.69,−0.58]** | reproduces; one more leg settled |
| non-swarm | n=271, +$70.01 (+2.5%), OUT +0.46pp CI [−5.15,+6.11] | **n=271, +$70.01 (+2.5%) gross, −$21.01 (−0.8%) NET, OUT +0.10pp CI [−5.04,+5.38]** | cost & PnL identical; outcome n moved 259→262 |
| live total | n=322, −$196.57 (−5.7%) | **n=323, −$186.51 gross / −$301.76 net (−8.7%)** | |

**The one thing yesterday's table did not carry: the fee.** `realizedPnl` is gross — verified to the cent on resolved legs (gross == realized on every one). `feeUsd`/`feeExitUsd` are stamped on **all 271** non-swarm legs (none NULL), and `netPnl()` (`src/lib/fee.ts`) is read by **nothing live**; `FEE_NET_LEDGER` is unset in `.env`. So the number every published surface prints — and the number the ladder advances on — is the gross one.

---

## 2. Axis 1 — EDGE ATTRIBUTION: every band that carries dollars fails its own fee

**Live-era C-200 filled, non-swarm (post-v68, clip<$90, deduped, n=271). `hurdle` = the fee for one leg in hit-rate points, `rate·p·(1−p)`.**

| band | n | cost | gross | fee | NET | net ROI | excess | hurdle | ex_net | CI (excess) |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.00–0.10 | 11 | $222 | +$78.89 | $11.05 | +$67.84 | +30.5% | +2.56pp | 0.30 | +2.25 | [−6.90, +20.87] |
| 0.10–0.20 | 26 | $532 | +$3.05 | $24.71 | −$21.66 | −4.1% | +1.78pp | 0.63 | +1.15 | [−10.91, +18.31] |
| 0.20–0.40 | 116 | $1,097 | +$5.86 | $38.71 | −$32.85 | −3.0% | −0.17pp | 1.08 | **−1.25** | [−9.14, +8.81] |
| 0.40–0.60 | 27 | $102 | −$19.72 | $2.44 | −$22.16 | −21.7% | −3.55pp | 1.23 | **−4.78** | [−22.07, +14.71] |
| 0.60–0.80 | 91 | $833 | +$1.93 | $14.11 | −$12.18 | −1.5% | +0.77pp | 1.05 | **−0.28** | [−8.52, +10.17] |
| **all** | **271** | **$2,786** | **+$70.01** | **$91.02** | **−$21.01** | **−0.8%** | **+0.10pp** | **1.01** | **−0.91** | **[−5.04, +5.38]** |

- **Fee hurdle peaks mid-band** (the first principle: `rate·p·(1−p)` is largest at p≈0.5) and the book sits at mean price 0.44 — the worst place to pay it. At p=0.07 the hurdle is 0.30pp and the payoff is 14×; at p=0.69 it is 1.05pp and the payoff is 0.45×.
- **The cheapest band does clear its hurdle, but on one leg** (§3). Excluding it, every band with ≥25 legs is net-negative.
- No band's *gross* excess CI excludes zero (table, last column): after the swarm removal there is no CI-negative band left to cut and no CI-positive band to fund. That is the whole answer on this axis.

**By lane** (§B) — the asymmetry that was the last review's second-order point, still unresolved:

- `main` (copyScore ≥ 80, 42 of 44 legs): n=44, $460.77, gross −$29.67 (−6.4%), **NET −$46.92 (−10.2%)**, outcome excess **+11.64pp CI [−2.63, +25.96]** (n=35), ex_net +10.54pp.
- `short_ttr` (copyScore < 80, median 60.3): n=227, $2,325.44, gross +$99.68 (+4.3%), NET +$25.91 (+1.1%), excess **−1.68pp CI [−7.31, +4.23]** (n=227), ex_net −2.68pp.
- So the lane that holds **84% of the risk** reads −2.7pp net and the lane with 16% reads +10.5pp net — but neither CI excludes zero and the difference (13.3pp) has a market-clustered CI of **[−0.81, +28.88]**. Not a proposal: a pre-registration (§5).

**By month** — the bleed was a clip size, and it is already closed:

| window | n | gross | NET | net ROI | ex | hurdle | ex_net |
|---|---|---|---|---|---|---|---|
| Nov | 145 | +$223.37 | +$165.97 | +9.7% | −2.09pp | 1.00 | −3.09 |
| Dec | 126 | −$153.36 | −$186.98 | −17.3% | +2.54pp | 1.03 | +1.50 |
| last 7d | 46 | −$112.18 | −$122.27 | −39.9% | −0.40pp | 1.07 | −1.47 |
| last 30d | 172 | +$29.97 | −$20.01 | −1.2% | +0.24pp | 1.02 | −0.78 |

December's *outcome* excess is **positive** (+2.54pp) while its realized net is **−17.3%** — the gap is notional weighting: the December loss is five $20 legs at 0.064–0.193 that all went to zero (`dec 0.00–0.10` n=4 −$85.00; `dec 0.10–0.20` n=12 −$118.77). Net of fee those 16 cheap legs are −$217.30. **v81 (12-22 11:05 UTC) caps 0.0–0.2 at $5, so the class that produced the December loss is closed** and there is no post-v81 sample yet (§§D: 3 legs).

---

## 3. Axis 2 — CONCENTRATION: the "+2.5%" is five legs, all in a class v81 already capped

| cut | gross | gross ROI | NET | net ROI |
|---|---|---|---|---|
| all (n=271) | +$70.01 | +2.5% | −$21.01 | −0.8% |
| ex-top-1 | −$198.01 | −7.1% | −$288.10 | −10.3% |
| ex-top-3 | −$438.48 | −15.7% | −$526.51 | −18.9% |
| ex-top-5 | −$611.04 | −21.9% | −$697.44 | −25.0% |
| ex-top-10 | −$812.70 | −29.2% | −$896.41 | −32.2% |

The five legs: 11-27 0.069 $20 +$268.02 · 11-22 0.133 $20 +$130.02 · 11-20 0.153 $20 +$110.45 · 11-26 0.183 $20 +$89.10 · 12-15 0.193 $20 +$83.46 — **all `short_ttr`, all 0.00–0.20, all $20 clips, all opened before v81**. That is the whole positive record of the residual book. Any future proposal to "size the cheap band back up" is arguing for those five legs to recur, and the 0.00–0.10 band's own ex-top-1 is −$189.13.

---

## 4. Axis 3 — CAPITAL VELOCITY, and the fill filter

**Velocity is not the problem — there is nothing to turn over.** (§E) C-200 non-swarm: median hold **9.1h** (p25 5.0, p75 16.8), **249 of 271** resolve naturally (22 stale-exit closes), capital-days **1,625.9** over 51 days = **$31.85 average deployed** against a $1,000 base cap. Gross per capital-day **$0.0431**; net **−$0.0129**. The stranded capital is STANDARD's frozen book: **365,110 of 365,137 open capital-days**, 263 legs / $2,836.68, MTM −$456.94 — paused by v82 and a closed measurement (extending the stale exit to STANDARD is worth +$11).

**The fill filter does not clearly select winners or losers** (§F, live-era C-200, labelled, three dedupe rules):

| rule | filled | unfilled |
|---|---|---|
| raw (all legs) | n=310, hit 40.0%, px 41.9, **ex −1.92pp** | n=611, hit 42.7%, px 40.9, **ex +1.83pp** |
| dedupe earliest | n=310, ex −1.92pp | n=610, ex +1.89pp |

Gap (filled − unfilled) **−3.81pp ≈ 1.1 SE** (SE ~3.5pp). The sign is the one that would matter if it were real — our fills are the marginally worse tail — but it is not established, and chasing fills is not the fix (2026-11-13 fill-class card: re-pricing intents at intent price returns −2.3%, +2c worse still). **No fillability proposal here**: there is no thin-book boost to price a breakeven slippage for.

---

## 5. Verdict — no change is justified; the measurement that would unlock one

**No band cut, no lane cut, no sizing change, no gate change.** Every cell's excess CI spans zero; the fee is the only deterministic term in the ledger and it is negative; the one positive cell is one leg in a band already clamped to $5.

**Why I am also NOT proposing to pause C-200** (the honest alternative): net of fee it is negative (−$0.8% live-era; December −17.3% net), but post-v81 the flow is 3 legs and 1 copy in 24 h — a pause would save at most a couple of dollars a day and would destroy the only forward sample that can change the answer. STANDARD was paused because it was bleeding $13.7/day; C-200 is not.

**The measurement that would unlock a change** (and the bar, pre-registered):

1. **Main-vs-short-TTR reallocation.** `main` (copyScore ≥ 80) reads ex_net **+10.54pp** on n=35 (CI [−2.63, +25.96]) against `short_ttr` **−2.68pp** on n=227 (CI [−7.31, +4.23]) — a 13.3pp gap whose CI is [−0.81, +28.88]. **Bar: the next 100 filled main-lane legs at the live rule set read net-of-fee excess with CI low > 0** (and ex-top-3 ROI ≥ 0). Flow is **34 main legs in 14 days → ~27 days at this rate** (§G). If it trips, the proposal writes itself: move C-200's volume weight from the short-TTR lane to the main path (and cut the short-TTR lane's 84% risk share, which is the single biggest mis-allocation on the book).
2. **The post-v81/v82 net sample.** 3 legs today. 100 forward filled legs on the `NET` basis is the read that either re-opens the cheap band (ex_net +1.15pp on 0.10–0.20, one leg in the way) or closes the lane's last question.

---

## 6. IF YOU WEREN'T HERE

Nothing. Do not spend a rule change on this book today: the two cuts that were real (the swarm trigger, the STANDARD lane) landed overnight, the residual lane is flat gross and −0.8% net of its own taker fee, and its entire +$70 is five pre-v81 $20 cheap legs. Keep the lane running at its $5 clip for the forward sample; watch the main-lane leg count (34 in 14 days) because that is the only sub-population from which a sizing proposal can be built.

---

## 7. Not proposed (measured dead ends, and two contradictions reported)

- **Drift gate (`maxPriceDrift` 0.004, 94 of 204 skip reasons today).** The gate's own shadow (56,303 candidates, 54,161 marked) reads ~0: last-30d refused candidates deduped by signal are **−2.07pp CI [−3.86, −0.20]**, and the shadow summary's per-signal ex-dust figure is −$0.50 on a $10 stake. The gate is refusing a zero-or-negative population. Not touched.
- **0.20–0.40 cut / 0.40–0.60 skip / sub-0.20 block.** All measured; v79 (0.4–0.6 skip), v81 ($5 caps) are live. Net of fee 0.20–0.40 is −3.0% but its excess CI is [−9.14, +8.81] — a cut on a CI-spanning cell is not a proposal.
- **Chasing fills / paying up.** Filled ex −1.92pp vs unfilled +1.89pp (≈1.1 SE) — direction matches the 2026-11-13 card, magnitude unproven. No fill lever.
- **Sizing / Kelly / clip changes.** Whole book at $5–$10 clips, mean $10.28; ex-top-5 is −25% net. Nothing to re-size.
- **Contradiction 1 — the fee basis.** `apr-fee-booking-net-ledger` was **approved 2026-11-12** and its read path is still not wired (`FEE_NET_LEDGER` unset; `feeNetLedgerEnabled()` called by nothing). The same card's own pre-registered clause 2 read **0 of 30 days** rung-flip on 2026-11-02 and recommended withdrawal; the operator approved it anyway. I am not re-proposing it (already approved, and it does not flip a rung day), but note that **every published PnL surface, including yesterday's brief and this one's gross columns, is gross of a fee that is 3.3% of live-era notional and 22–25% of all-time gross profit** (C-200 all-time gross +$5,058.98, fee $1,446.01; STANDARD +$9,780.77, fee $2,454.75).
- **Contradiction 2 — "the volume is growing".** It is not. Opened legs: 12-20 **32** C-200 → 12-21 **17** → 12-22 **9** → 12-23 **1** (to 13:40 UTC); decisions 859 → 291 → 421 → 204. The funnel is refusing ~95% and the band skips + drift + the swarm re-key all cut in the same 48 h. Nothing is broken (v82 is the intended STANDARD stop); this is the rule set working as approved, and it is the reason there is no sample yet.
- **STANDARD's pause rail counts 18 demo legs** (`{botId:'STANDARD', status:'open'}` with no `isDemo` filter → reads 281/263, effective non-demo threshold 245). Raised by today's tuning review as its Rec 1; not mine, and not touched here (it would change what the bot admits).

---

## 8. Reproduction

```
cd ~/polymarket-copybot
python3 scripts/profit-20261223.py     # 16/16 self-checks PASS, read 2026-12-23 13:53 UTC
```

DB `prisma/dev.db` opened `mode=ro`. The DB is live: a rerun prints its own read time and numbers move as legs settle. The script's §H self-checks assert the load-bearing claims: v82 is one field from v81; `realizedPnl` is gross (net differs on >90% of legs); the fee exceeds the gross PnL; the non-swarm book is gross-flat (|excess| < 2pp, CI spans zero); the fee hurdle exceeds the gross excess; the positive point estimate is concentration (ex-top-5 < 0); all five top legs are 0.00–0.20 short-TTR $20 clips opened before v81; the fill-filter gap is < 4pp under all three dedupe rules; label coverage ≥ 90%.
