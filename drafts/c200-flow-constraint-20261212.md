# C-200 flow constraint — what actually limits copyable-signal flow, and which gate to relax first

**Date:** 2026-12-12 · **DB:** `prisma/dev.db` opened `mode=ro` (no writes) · **RuleSet:** v75 (active, created 2026-12-03 18:05:33)
**Decision window:** the 30 days ending at the last journal row, 2026-12-12 22:40 UTC (= `createdAt >= (SELECT MAX(createdAt)-30*86400000 FROM DecisionJournal)`)
**No git commits. No DB modifications.**

---

## 0. Headline

1. **Refusal is conjunctive, not singular.** 71% of the 22,708 skip rows in the window (16,053) carry **two or more independent gate families**. Lifting any *one* of those gates admits literally zero rows. Every "just loosen X" proposal has to be priced as a multi-gate change.
2. **The main-path book is not gate-starved, it is score- and quality-starved.** Only two gates have material sole-blocked volume on score-cleared (copyScore ≥ 80) rows — the **TTR floor** (1,784 rows) and the **category blacklist** (1,630 rows) — and neither is a safe lever: the measured population one notch above the TTR floor (main-path legs at 2–6h TTR) returns **−15.75% ROI (n=1,315, CI [−22%, −10%])**, and the blacklist's categories return **−9.91% (n=3,079, CI [−16.3,−1.2])**, cs2 alone −17.40%. Loosening either imports losses at main-path clip sizes.
3. **The short-TTR lane is the exception and it is cleanly gated.** 68% of lane opportunities die on exactly **one** C-200 execution gate each: band-skip 505 wmd, blacklist 243, hour-blackout 148, high-entry cap 147, slug cap 49 (disjoint; sums to the 1,562 lane refusals exactly).
4. **Relax first: `c200SkipBandRange` (the 0.4–0.6 dead-zone skip) — C-200 scoped only.** It is 46% of lane refusals and the cheapest volume in the book: **measured cost −1.56% ROI (n=553 lane legs, notional $1,312, CI [−9.9%, +6.5%])**, i.e. ≈ −$0.04 per added leg at $5 dead-zone clips. It roughly **doubles** lane flow, cutting the wait for n ≥ 300 filled lane legs from ~46 days to ~23.
5. **Drift is not a lever at all.** Zero sole-blocked rows in 30 days (the 8 that exist all have copyScore < 35), and the population it would admit is measured at **−4.9%/leg last 30 days** (per-signal, ex-dust, n=2,718, CI [−9%, −1%]). Do not touch `maxPriceDrift`.

---

## 1. Where refusal reasons are actually recorded (schema, not guesswork)

```
PRAGMA table_info(DecisionJournal) ->
  id, venue, observedTradeId, walletAddress, marketId, decision, copyScore, confidence,
  reasonsJson, risksJson, walletQualityScore, roiScore, consistencyScore, copyabilityScore,
  categoryFitScore, entryTimingScore, spreadScore, liquidityScore, thesisScore,
  simulatedPositionSize, ruleSetVersion, isDemo, createdAt, rawConfidence,
  adjustedCopyScore, sentimentDelta, priceAtDecision, alreadyDecidedAtEntry
```

Findings:

- **There is no `legBlocks` column and no separate signals table.** Per-bot refusals are appended as plain strings into the **`risksJson`** JSON array (score-trades.ts:1471–1480, `risksJson = JSON.stringify([...result.risks, ...legBlocks])`), and a copy whose legs all got blocked is **relabelled `decision='skip'`** on the same row.
- So `risksJson` is a **mixed bag**: scorer `risks` (advisory notes) + scorer `hardSkips` (blocks) + per-bot `legBlocks` (blocks, prefixed `STANDARD: ` / `BANKROLL_200: `) + the informational marker `short-ttr lane (relaxed drift & score bar)`.
- `DecisionJournal` volume: 347,121 `skip` / 36,476 `watchlist` / 12,670 `paper_copy` all-time; **22,708 / 1,096 / 687** in the 30-day window.
- Reading the scorer (src/lib/scoring/trade.ts) confirms the block semantics: `hardSkips` (wallet score, spread, liquidity, drift, TTR, price-band, OBI, confidence) returns `skip` unless `laneRescuesGateFailures` — and the lane may rescue **only** strings containing `drift` or `resolves in`. Consequence: **on the 1,562 lane rows the `price drifted` string is informational (already rescued), not a block.** Corrected drift blocks below account for that (−1,410).

---

## 2. ACCEPTANCE CHECK — histogram reconciles to the skip total

Programmatic, over the window (`sqlite3`, read-only):

```
SQL: SELECT count(*) FROM DecisionJournal WHERE decision='skip'
     AND createdAt >= (SELECT MAX(createdAt)-30*86400000 FROM DecisionJournal)

RECONCILIATION
  skip rows                              22708
  risk strings attached                  55042   (avg 2.42 per row)
  -> gate blocks                         53166
  -> advisory / lane markers              1876
        info: short-TTR lane marker          1562
        advisory: mean-reversion risk         264
        advisory: near-certainty thesis        28
        advisory: spread note                  19
        advisory: long TTR                      3
  -> unclassified                            0
  check: gates+advisory+unclass          55042 == 55042 -> True
  rows with >=1 risk string              22708  (0 rows with an empty reasons list)

  gate-block histogram (instances)
    confidenceFloor         11324
    ttrFloor                11208
    driftGate               10530
    categoryBlacklist        4082
    botBandSkip              3028
    liquidityFloor           2861
    priceBandCap             2814
    dedupeOpenCopy           2376
    kellyNoEdge              1960
    spreadCap                1767
    hourBlackout              630
    slugCap                   400
    botEntryCap               186

  ROW-LEVEL (mutually exclusive, sums to the skip total)
    exactly 1 gate family      6655
    2 gate families            6251
    3 gate families            7789
    4 gate families            1155
    5 gate families             854
    6 gate families               4
    TOTAL                     22708     <- matches the skip count exactly
```

Both numbers stated: **22,708 skip rows**, **55,042 attached reasons**, **53,166 gate-block instances**, **0 unclassified**, and the mutually-exclusive row histogram sums to **22,708**. No gap.

---

## 3. Ranked histogram, with the re-offer correction

Counting a reason once per poll inflates it, because the same (wallet, market, out‑come) is re-scored on every sweep. `wmd` = distinct **(wallet, market, day)** opportunities; `sole` = rows where that family is the *only* blocker (i.e. rows a single relaxation actually admits).

| # | Gate family | instances | rows | markets | (wallet,market) | **wmd** | polls/wmd | wmd/day | sole rows | sole & score≥80 | sole wmd/day @≥80 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | confidenceFloor | 11,324 | 11,324 | 3,394 | 3,513 | **3,629** | 3.1 | 121.0 | 166 | 29 | 0.5 |
| 2 | ttrFloor | 11,208 | 11,208 | 2,883 | 3,025 | **3,076** | 3.6 | 102.5 | **1,827** | **1,784** | **11.6** (17.6 incl. past-close markets) |
| 3 | driftGate | 10,530 (9,120 real) | 10,530 | 3,413 | 3,537 | **3,647** | 2.9 | 121.6 | **8** | **0** | 0.0 |
| 4 | categoryBlacklist | 4,082 | 2,424 | 408 | 454 | **469** | 5.2 | 15.6 | 1,713 | 1,630 | 7.5 |
| 5 | botBandSkip (0.4–0.6) | 3,028 | 3,028 | 731 | 763 | **770** | 3.9 | 25.7 | 48 | 0 | 0.0 |
| 6 | liquidityFloor | 2,861 | 2,861 | 1,011 | 1,030 | 1,061 | 2.7 | 35.4 | 61 | 10 | 0.1 |
| 7 | priceBandCap (near-certainty) | 2,814 | 2,814 | 1,030 | 1,036 | 1,059 | 2.7 | 35.3 | 313 | 54 | 0.7 |
| 8 | dedupeOpenCopy | 2,376 | 2,376 | **267** | **271** | 285 | **8.3** | 9.5 | 2,376 | 0 | 0.0 |
| 9 | kellyNoEdge | 1,960 | 1,960 | 290 | 299 | 302 | 6.5 | 10.1 | **0** | 0 | 0.0 |
| 10 | spreadCap | 1,767 | 1,767 | 934 | 948 | 969 | 1.8 | 32.3 | 60 | 19 | 0.1 |
| 11 | hourBlackout | 630 | 560 | 214 | 215 | 216 | 2.6 | 7.2 | 52 | 34 | 0.3 |
| 12 | slugCap | 400 | 400 | 92 | 95 | 97 | 4.1 | 3.2 | 9 | 0 | 0.0 |
| 13 | botEntryCap (>0.80) | 186 | 186 | 147 | 147 | 148 | 1.3 | 4.9 | 22 | 0 | 0.0 |

Not present in the window at all: `walletScoreFloor` (minWalletGlobalScore=40 never binds), `obiGate`, per-market cap, per-wallet cap, long-shot cap, open-position cap (C-200 book is at 6 open legs against a 225 cap).

**Re-offer noise, measured:** `dedupeOpenCopy` fires 2,376 times on **271 distinct (wallet, market) pairs** (8.8 re-poll each — these are re-polls of legs we *already hold*, not lost opportunities). `categoryBlacklist` re-polls 5.2×, `botBandSkip` 3.9×. A reason that fires 500 times on 3 markets is 3 markets.

---

## 4. Top 5 reasons: lost (wallet, market, day) opportunities and the governing field

| Rank | Reason | wmd (30d) | wmd/day | Governing RuleSet v75 field | Verdict |
|---|---|---|---|---|---|
| 1 | `confidenceFloor` — `confidence X < min 0.7` / `0.55 (long-shot floor)` | 3,629 | 121.0 | `minConfidence=0.7`, `longshotMinConfidence=0.55`, `longshotMaxPrice=0.2` | **Not a lever.** 97% co-blocked. Sole population = 93 wmd (3.1/day), only 29 rows at score≥80. Measured: `confidenceOnly` shadow, per-signal ex-dust **+5.8% (n=98, CI [−21%, +39%])**, and **−21.4% in the last 30 days (n=9)**. `lowconf-shadow-summary.json` whole-population ex-dust is +$0.04/trade (n=32,494 polls): the gate's refusals are worth nothing. *Note:* 5,911 of the 11,324 confidence blocks (52%) sit on rows that received a +25 swarm/regulatory boost **after** `confidence` was computed (`copyScore − (35+rawConfidence·65) = +25` on 5,911 rows; +15 on 172; 30.5% have gap 0), so the confidence bar is effectively stricter than `minCopyScore` for boosted rows. Documented ordering (trade.ts:190), not a bug — but it means the bar is two bars. |
| 2 | `ttrFloor` — `resolves in X h < min 2h` | 3,076 | 102.5 | `minTimeToResolutionHours=2` (lane window `shortTtrMinHours=2`, `shortTtrMaxHours=72`) | **Binding, but the population is bad.** Of the 1,827 sole-blocked rows, **677 are markets already past their resolution time** (`ttr ≤ 0h`, median operand 0.1h) — dead, not copyable (wmd 215). The live remainder is 1,150 rows / 360 wmd, of which **1,133 rows / 347 wmd (11.6 opportunities/day) clear copyScore ≥ 80**. Measured analogue: main-path legs at 2–6h TTR = **−15.75% (n=1,315, CI [−22,−10])**; lane legs at 2–6h = +11.02% (n=370, CI [−10,+38]). See §6. |
| 3 | `driftGate` — `price drifted X against us > max 0.0040` | 3,647 (of which 1,410 strings sit on lane rows and are informational) | 121.6 | `maxPriceDrift=0.004`, `highScoreMaxDrift=0.004`, `longshotDriftPct=0.08`, `shortTtrMaxDrift=0.05` | **Not a lever — provably.** **Zero** sole-blocked rows at any admissible score (the 8 sole rows are copyScore<35). `drift-shadow-summary.json`: **−$0.12/leg all-time ex-dust, −$0.48 last-7d cohort**; my own read of the last 30 days per-signal ex-dust is **−4.9% (n=2,718, CI [−9,−1])**. Relaxing it admits nothing and would admit a losing population. |
| 4 | `categoryBlacklist` — `v45 blacklist category "cs2"` etc. | 469 | 15.6 | `c200Blacklist` = cs2,lol,nfl,val,swe2,clacton,bitcoin,sea,itf,mls,clf,nevada; `standardBlacklist` adds elon,mex,dota2,crichundred | **Binding and protecting us.** Sole-blocked & score≥80: cs2 **1,071 rows / 7.5 wmd/day**, nfl 453, mls 73, sea 26, lol 7. **Measured cost of admitting: blacklisted categories −9.91% ROI (n=3,079, notional $34,345, CI [−16.3,−1.2]); cs2 alone −17.40% (n=864, CI [−23.5,−11.3]); nfl −77.6% (n=20).** Lane only: +2.84% (n=159, CI [−18,+26]) — the damage is a main-path phenomenon. Do not lift for the main path. |
| 5 | `botBandSkip` — `band skip (0.4xx in 0.4-0.6)` | 770 | 25.7 | `c200SkipBandRange='0.4-0.6'`, `standardSkipBandRange='0.4-0.6'`, `c200DeadZoneBandFactor=0.125`, `shortTtrDeadZoneBandFactor=0.5` | **Split verdict.** For the **main path** it is largely redundant: 1,840 rows are blocked by `band skip + kelly no-edge` **both**, so lifting either alone changes nothing, and `kellyNoEdge` has **0 sole-blocked rows**. For the **lane** it is the #1 blocker: 505 wmd / 16.8 per day, 46% of all lane refusals — and it is the **cheapest volume available** (§6). |

Honourable mentions: `priceBandCap` (2,814 inst; sole 313 = 206 rows >0.95 + 53 <0.05 for the lane + 54 at score≥80; the <0.05 half is the dust tail that `nearcertainty-tail-shadow.json` measures at **0% win rate**); `kellyNoEdge` (1,960 inst, **0 sole** — pure redundancy with the band rail); `liquidityFloor` (2,861 inst but only 61 sole rows / 10 at score≥80 — 1,061 wmd over 1,011 markets, i.e. each market refused ~once: not a repeat-offer artefact, just thin markets).

---

## 5. Genuinely binding vs re-offer / noise

**Genuinely binding (sole blocker on a row that otherwise clears its score bar):**

| Gate | sole rows | sole @ score≥80 (main path) | sole @ 35–80 (lane) | Real? |
|---|---|---|---|---|
| ttrFloor | 1,827 | 1,784 (1,133 live) | 43 | yes, but imports a −15.75% band |
| categoryBlacklist | 1,713 | 1,630 | 83 | yes, and correct (−9.9%/−17.4%) |
| priceBandCap | 313 | 54 | 259 | yes, and correct (dust tail = 0% win) |
| confidenceFloor | 166 | 29 | 137 | yes, but the admitted population is worth ~0 |
| hourBlackout | 52 | 34 | 18 | yes (hours 08:00 and 20:00 ET; 490/140 instances) |
| spreadCap / liquidityFloor | 60 / 61 | 19 / 10 | 41 / 50 | yes, small |
| botBandSkip / botEntryCap / slugCap | 48 / 22 / 9 | 0 | 48 / 22 / 9 | lane-only |
| driftGate / kellyNoEdge / dedupeOpenCopy | 8 / 0 / 2,376 | 0 | 0 | **no lever** (drift 0, kelly redundant, dedupe = already-open) |

**Redundancy (lifting one gate cannot admit these):** the largest blocked sets among score≥80 rows are
`confidence + drift + ttr` **4,781 rows**, `band + kelly` **1,840**, `confidence + drift` 452, `band + slugCap` 308, `confidence + ttr` 298, `blacklist + hourBlackout` 172, `band + hourBlackout` 165, `confidence + liquidity + spread` 161.
→ 16,053 of 22,708 rows (71%) need **two or more** gates lifted simultaneously.

**Noise / not opportunities:** `dedupeOpenCopy` 2,376 (271 distinct wallet-market pairs, all copyScore<35, all already-open legs); 677 of the TTR rows are past-resolution markets; 1,410 drift strings are informational on lane rows; the poll inflation factor is 1.3–8.8× per family (§3 table).

**Lane anatomy (the ladder's engine).** 1,562 lane copies were refused, in five **disjoint** groups (each row has exactly one real block):

| Blocker | rows | wmd | wmd/day | share |
|---|---|---|---|---|
| `c200SkipBandRange` 0.4–0.6 | 701 | 505 | 16.8 | 46.2% |
| `c200Blacklist` | 430 | 243 | 8.1 | 22.3% |
| hour blackout (08:00) | 189 | 148 | 4.9 | 13.5% |
| `c200MaxEntryPrice` 0.80 | 183 | 147 | 4.9 | 11.7% |
| `maxMarketSlugPositions` | 59 | 49 | 1.6 | 3.8% |
| **total** | **1,562** | **1,092** | **36.4** | 100% |

Admitted lane opportunities in the same window: **509 wmd → 521 booked legs → 118 filled+settled** (notional $1,352.10, PnL **+$328.57 = +24.30%**, reproducing the established n=118/$1,352.10/+24.30%). So the lane **admits 32% of its opportunities and loses 68% to exactly one execution gate each.** That is the only place in this book where one gate = one lever.

---

## 6. Ranked flow levers (sized, with the measured edge of the population admitted)

Baseline flow, last 30 days: 757 skips/day · 22.9 `paper_copy`/day · **24.7 booked legs/day** (C-200 610, STANDARD 130) · **5.17 filled legs/day** · lane 17.5 booked/day, **3.93 filled/day**. Lane conversion rates used for sizing: **1.02 booked legs per wmd**, **22.6% of booked lane legs fill** (118/521).

| # | Lever (field) | Scope | Added wmd/day | ≈ added booked legs/day | ≈ added filled legs/day | **Measured edge of the admitted population** | Verdict |
|---|---|---|---|---|---|---|---|
| **1** | **Lift `c200SkipBandRange` ('0.4-0.6' → empty/`'0-0'`)** | **C-200 only** (`standardSkipBandRange` untouched) | **+16.8** | **+17** (lane flow 17.4 → ~34/day, **2.0×**) | **+3.9** (3.93 → ~7.8/day) | **−1.56% ROI**, n=553 lane legs, notional $1,312, **CI [−9.9%, +6.5%]**, avg clip $2.37 (dead-zone factor 0.5). All-book 0.4–0.6 post-v62: −4.59% (n=56, CI [−34,+23]); last 60d −11.8% (n=45). | **RECOMMEND — priced, near-zero cost** |
| 2 | Lift `c200Blacklist` (lane-focused: cs2/nfl) | both books | +8.1 | +8.3 | +1.9 | **cs2 −17.40% (n=864, CI [−23.5,−11.3])**, blacklisted bucket −9.91% (n=3,079, CI [−16.3,−1.2]); lane-only subset +2.84% (n=159, CI [−18,+26]) | No |
| 3 | Lift C-200 `c200MaxEntryPrice` (0.80) → 0.95 | C-200 | +4.9 | +5.0 | +1.1 | lane >0.80 legs **+7.12% (n=54, CI [+2,+11])**; but the whole 0.80–0.95 band is **−4.29% (n=1,431, CI [−6.3,−2.3])** — the lane sample is 54 legs | Hold — too thin |
| 4 | Remove C-200 hour blackout (08:00 ET) | C-200 | +4.9 | +5.0 | +1.1 | unmeasured for the lane; the rail exists because those hours were significantly negative (z=−2.99/−2.42) | No |
| 5 | Lower `minTimeToResolutionHours` 2h → 1h | global | +3.3 (main path only; lane-reachable share = 5 wmd in 30d) | +3.4 | +0.8 | **main-path 2–6h TTR = −15.75% (n=1,315, CI [−22,−10])**; lane 2–6h = +11.02% (n=370, CI [−10,+38]) | Only viable **routed through the lane** (see §7) |
| 6 | `minTimeToResolutionHours` 2h → 0.5h | global | +7.3 | +7.4 | +1.7 | same as #5; adds 219 wmd of which 212 main-path | No |
| 7 | Raise `maxMarketSlugPositions` (15) | C-200 | +1.6 | +1.7 | +0.4 | unmeasured | Optional |
| 8 | Lower `minLiquidity` (750) | global | +1.3 (sole) | +1.3 | +0.3 | unmeasured; 1,061 wmd over 1,011 markets = genuinely thin books | No |
| 9 | `minConfidence` 0.7 → 0.6 | global | +3.1 (sole) | +3.2 | +0.7 | +5.8% per-signal ex-dust all-time (n=98, CI [−21,+39]) but **−21.4% last 30d (n=9)** | No |
| 10 | `maxPriceDrift` 0.004 → 0.01 | global | **0.0** | 0 | 0 | **−4.9%/leg last 30d (n=2,718, CI [−9,−1])** | **No — admits nothing and loses** |
| 11 | `priceBandCap` / `maxEntryPrice` 0.95 → 1.0 | global | +5.6 (sole, 259 of 313 lane-reachable) | +5.7 | +1.3 | cheap side (<0.05): **0% win rate** in `nearcertainty-tail-shadow.json`; rich side 0.80–1.01 = −8.5pp excess | No |
| 12 | Anything about `dedupeOpenCopy` | — | **0** | 0 | 0 | 271 already-open wallet-market pairs | Noise |

Sum of every single-gate lever ≈ **+40 wmd/day**. That is the entire headroom inside a 757-skip/day stream — which is the arithmetic proof that **main-path flow is not gate-limited**. The observed-trade stream simply does not contain more than ~60 copyable opportunities/day at any admissible quality.

---

## 7. Recommendation

**Relax exactly one gate now: `c200SkipBandRange` for the C-200 book (leave `standardSkipBandRange` alone).**

- **Volume:** 505 distinct (wallet, market, day) lane opportunities per 30 days = **16.8/day**, 46% of all lane refusals. Lane flow goes **17.4 → ≈34 booked legs/day**, filled **3.93 → ≈7.8/day**. Lead time to the ladder's **n ≥ 300 filled lane legs** falls from ~46 days to **~23 days** (182 more legs to find).
- **Measured cost:** **−1.56% ROI on n=553 lane legs (CI [−9.9%, +6.5%])** ≈ **−$0.04 per added leg** at $5 dead-zone clips. That is the only population in the entire refusal set whose measured edge is statistically indistinguishable from zero rather than clearly negative.
- **What it does to the ladder's headline:** the band clips are ~3× smaller than a typical lane clip ($2.37/leg vs $7.84/leg all-time), so a notional-weighted blend is fairly forgiving: the lane's all-time ROI dilutes **+18.74% → ≈+14.0%**, and the last-30d filled population **+24.30% → ≈+19.9%**. An *unweighted per-leg* average (what a naive `mean(roi per leg)` ladder read would compute) instead lands at **≈+8.6%** and **≈+11.4%** respectively — quote both, and decide which basis the n≥300 rule is measured on before approving. Either way this is the only relaxation that buys leg count at a ~zero-cost edge, and the plan's own arithmetic (required edge halves when legs/day doubles) says that is the trade to make.
- **Main path: relax nothing.** There is no gate whose removal both adds volume and preserves measured PnL. The main-path book's real flow problem is the opposite of a blocked gate: legs it *does* book at 2–6h TTR return **−15.75% (n=1,315)** and at 24–48h **−7.27% (n=1,280)**, while 72–168h returns **+34.47% (n=2,421, CI [+29,+41])**. Turning on the already-built `mainPathShortTtrSkipClipUsd` rail (currently 0/OFF) would *cut* legs — but it would cut the negative-EV third of the book, and any TTR loosening would feed straight back into it.
- **If you later want lane volume beyond the band:** the only structural way to keep sub-2h signals at lane economics is to route them to the lane instead of the main path (the scorer's precedence is `copyScore ≥ 80 → main path` first, so `minTimeToResolutionHours 2 → 1h` sends 206 of 213 newly-admitted rows out at main-path clip sizes, where the measured band is −15.75%; only 7 rows would reach the lane). That is a code change plus a `shortTtrMinHours` change — **not** a single-gate relaxation, and should be priced as its own proposal.

**What to instrument if the band lift is approved:** the band population post-lift is 16.8 opportunities/day at $5 clips, so n≥150 settled band legs arrives in ~5 weeks post-approval — read it as its own sub-arm (`reports/by-price-band`), not blended into the lane total, so the ladder can size on the +18.7% half if the band half comes in flat.

---

## 8. Method, definitions, caveats

- All reads `sqlite3 ... mode=ro`; DATETIME columns decoded as Unix-ms (`datetime(col/1000,'unixepoch')`). No writes, no commits.
- `wmd` = distinct (walletAddress, marketId, UTC-day). Chosen because the sweeper re-scores the same pair up to 8.8×/day and `maxCopiesPerWalletPerDay=40` / `maxMarketLegsPerMarketId=2` mean a re-offer is not a leg.
- **Sole-blocker** = row where exactly one gate *family* appears in `risksJson`. This is the correct marginal unit: because the scorer's `skip` requires zero non-rescuable `hardSkips`, lifting gate G admits only rows where G is the sole survivor.
- Lane rows (1,562) carry `price drifted …` strings that the lane has already rescued (trade.ts:267–275 rescues `drift`/`resolves in` only) — those 1,410 strings are counted as informational, not blocks.
- Ledger measurements: `PaperTrade isDemo=0 AND realizedPnl IS NOT NULL AND simulatedPositionSize>0`, ROI = (realizedPnl+feeUsd)/notional, **market-clustered-free bootstrap, 2,000–4,000 resamples, 95% percentile CI**. These are *paper* fills; `fillStatus='filled'` subsets are far too small for band/category splits (418 filled all-time).
- Entry-band and blacklist numbers use the whole settled ledger (13,667 legs) so that gated populations have historical legs to measure; `nearcertainty-tail-shadow.json`, `drift-shadow-summary.json` and `lowconf-shadow-summary.json` supply the refusal-side counterfactuals. Shadow PnL is quoted at the shadow's own $10 stake; per-poll and per-signal bases are separated because polls over-count winners (drift: +147.7%/poll vs −1.2%/poll ex-dust).
- TTR-at-entry is reconstructed from `MarketSnapshot.timeToResolution` on the snapshot nearest the leg's `openedAt` (4,944 of 5,003 markets matched) — an approximation, not a stored field; it is used only for the band split, never for a headline claim.
- The lane 0.4–0.6 measurement is all-time (n=553); post-v62 lane legs in that band number only 8, so the CI is the point of the quote, not the mean.
