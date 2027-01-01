http://192.168.1.10:3013/drafts/profit-recs-20270101

# The copyScore floor refuses 2 intents a month — the flow constraint is the 25-wallet copy set, and yesterday's goal arithmetic was on a retired target

**Date:** 2027-01-01 07:40 CST · **RuleSet in force:** v84 (active since 2027-01-01 00:05 UTC / 12-31 18:05 CST; `c200Blacklist` 13 entries, dota2 added) · **Instrument:** `scripts/profit-20270101.py` (committed with this file, **12/12 self-checks PASS**; reads `prisma/dev.db` mode=ro and `scripts/score-trades.ts`)

**Basis (stated because every number below carries it).** POPULATION = BANKROLL_200 (C-200), `isDemo=0`, deduped first leg per wallet|market|outcome. **FILLED-SETTLED** = `status in (resolved, closed)` and `fillStatus='filled'`. **COST** = `simulatedPositionSize` = **dollars at risk**. **NET** = `realizedPnl − feeUsd − feeExitUsd`. **OUTCOME** = `currentPrice` ∈ {0,1} (`≥0.99` won, `≤0.01` lost) on **resolved** legs; closed/early-exit rows are excluded from the won% and excess columns only. **EXCESS** = `won − price`; the break-even hit rate of a buy is its price. **ROI CI** = market-clustered bootstrap of `sum(net)/sum(risk)`, 2000 trials, seed 7. **INTENTS** in §B = DecisionJournal rows joined ObservedTrade (observation rows never reach the journal), distinct `observedTradeId`; **BETS** in §E = distinct (wallet, market, outcome) — one wallet slicing an order into hundreds of prints is ONE bet.

---

## 0. The one paragraph

**v84 is live (dota2 blocked, 0 dota2 legs since), and the ex-dota2 book reproduces to the cent: 56 filled-settled legs, −$159.91 on $522.82 since v75; strip sub-0.20 and it is +$5.88 on $355.59; the entire loss is 9 sub-0.20 legs, 0 wins, −$165.79.** Yesterday's third ask said the copyScore floor is "the only lever that can move legs/day 5×". It is not a lever at all: in the only positive band (0.6–0.8), over 30 days, of **1,372 decision rows the copyScore floor refused 2** (0.07/day; both `Not clean enough to copy`), worth **$3.61/month** if both had been admitted at the cell's $1.80 mean. The ask's own population (216 intents at copyScore 60–79.9 in the band) is 160 hard-gate skips and 40 already admitted by the short-TTR lane; only 2 are score-only refusals. **The refusal map is already-held (626), drift (439) and TTR (92).** And the capacity denominator was wrong: the adopted C-200 goal is **$250/week = $35.71/day**, not the $250/day retired on 2026-12-22 — that is **19.8 filled legs/day** at today's $9.67 clip (7.7 at the $25 clip) against **0.73/day** observed (3.7%). One supply lever has never been priced: **the copy set is capped at the top 25 wallets by score**, and the observed stratum just behind it (80–85, 39 observed wallets) prints **15.7× the distinct 0.6–0.8 bets of the entire tracked set in a week**. That is the read to run. Two smaller findings: the v45 class blacklist (now carrying v84's dota2) is keyed on `marketCategory` and a NULL category walks straight through it (11 legs, −$33.24), and the re-based sub-0.20 probe will not read for ~190 days.

---

## 1. The book after v84 (reproduces yesterday exactly)

`§A` filled-settled, ex-dota2, net of fees, cost = $ at risk:

| window | n | risk | net | of which ≥0.20 | sub-0.20 |
|---|---|---|---|---|---|
| since v84 (00:05 UTC today) | 0 | — | — | — | — |
| since v83 (12-26) | 7 | $49.62 | −$4.11 | −$4.11 (7) | 0 |
| **since v75 (12-03)** | **56** | **$522.82** | **−$159.91** | **+$5.88 (47)** | **−$165.79 (9)** |
| 30d | 60 | $605.70 | −$239.75 | −$21.66 (50) | −$218.09 (10) |
| lifetime | 354 | $4,754.48 | −$342.20 | −$84.79 (297) | −$257.41 (57) |

Bands since v75 ex-dota2: 0.0–0.2 **n=9, −$165.79, −99.1% CI [−104.4,−87.1]**, outcome-won 0.0% against a 0.123 mean price (8 resolved, 1 early exit); 0.2–0.4 n=15, −$8.09 (−7.5%), excess +0.2pp; 0.4–0.6 n=12, −$22.11 (−40.5%), excess −25.4pp; **0.6–0.8 n=20, +$36.08 (+18.6%), CI [−6.9,+41.7], outcome-won 84.2% against px 0.697 (+14.5pp)**, mean net **$1.80/leg** on a $9.67 clip. Two legs opened since v84: elon-musk YES @0.05344 $4.96 (`filled`, the only sub-0.20 leg on the re-based clock) and elc-wat NO @0.6813 $9.92 (fill verdict pending).

## 2. What actually refuses the positive cell (0.6–0.8, last 30d)

`§B` 1,372 decision rows: **paper_copy 124 (9.0%) · skip 1,231 (89.7%) · watchlist 17 (1.2%)**. Skip gates (one bucket per row):

| gate | n | share |
|---|---|---|
| coalesced into open copy (already held) | 626 | 45.6% |
| price drifted > tolerance against us | 439 | 32.0% |
| resolves in < 2h | 92 | 6.7% |
| class blacklist | 43 | 3.1% |
| confidence < 0.7 | 19 | 1.4% |
| spread > 0.06 | 11 | 0.8% |
| hour blackout | 1 | 0.1% |

The 17 watchlist rows are **15 token-circuit-breaker overrides** (a short-TTR copy refused after the score) and **2 copyScore-floor refusals**. Last 7d: 603 rows → 17 copies, 573 skips, 13 watchlist, **1 floor-only**.

## 3. The copyScore floor: the ask's own population says no

`§C` Floor-only refusals in 0.6–0.8: **2 intents in 30 days (0.07/day)**; lifetime since `priceAtDecision` exists (2026-11-15, 47.5d): **2 (0.04/day)**. Ceiling: 2/30d × $1.80 = **$3.61/month = $0.12/day**.

The ask's own bar ("≥200 skipped 0.6–0.8 intents with copyScore 60–80") is met on paper — and the read is still dead:

| 0.6–0.8, copyScore 60–79.9, 30d | n | what happened |
|---|---|---|
| paper_copy | 40 | admitted by the **short-TTR lane** (score ≥ 35) — already being copied |
| skip | 160 | a hard gate fires too (drift / TTR / spread / confidence) — the floor is not the blocker |
| watchlist | 16 | 14 token-circuit overrides; **2 floor-only** |

So lowering `minCopyScore` from 80 to 60 would admit ~2 intents a month, both in a band whose only flow is short-TTR. **The floor is not the flow lever.** Any "flow in Rules" story ends here: drift is a pre-registered HOLD (and its own 0.6–0.8 counterfactual measured −$2.37/trade, CI excluding zero), TTR is a 2h floor, and the rest is already-held dedupe.

## 4. Capacity on the goal that actually exists

`§D`. Adopted goals (`data/goal-targets.json`): C-200 **$250/week = $35.71/day** by 2027-03-31; stretch $500/week = $71.43/day by 2027-06-30.

| requirement | at today's $9.67 clip / $1.80 net | at the $25 clip / +$4.66 net |
|---|---|---|
| $35.71/day (base) | **19.8 filled legs/day** | **7.7** |
| $71.43/day (stretch) | 39.6 | 15.3 |
| observed 0.6–0.8 ex-dota2, 30d | **0.73 filled legs/day** (22 filled, 68 unfilled of 90 opened) | 3.7% / 1.9% of the two rows above |

Yesterday's "139 legs/day" divided $250/**day** — a target retired 2026-12-22. On the real denominator the gap is still ~10–27×, so nothing about the conclusion changes; the number every later brief should quote does.

## 5. Where the supply actually is: behind the 25-wallet cap

`§E`. The copy set is the **top 25 by globalScore** (`src/lib/wallet-universe.ts`, `MAX_TRACKED=25`; min 85.4, max 98.1 as read). The watch pool: 5 wallets ≥85, **127 in 80–85**, 565 in 70–80. Last 7 days, 0.6–0.8 band only:

| universe | rows | wallets | 0.6–0.8 prints | 0.6–0.8 distinct bets |
|---|---|---|---|---|
| tracked (copy-eligible) | 4,319 | 25 | 617 | **56** |
| watch 80–85 (observation) | 27,320 | 39 | 2,949 | **879** (24 wallets) |
| watch 70–80 (observation) | 139,752 | 173 | 18,812 | 7,764 (107 wallets) |

**15.7× the distinct bets (4.8× the prints) from 24 observed wallets of the 127 in that stratum.** The unit trap is live: one tracked wallet slices an order into 414 prints across 4 markets, so rows flatter whichever side slices more — both units printed, the bet column is the one that maps to a position. Stratum is itself concentrated (top wallet 282/879 = 32%, top-2 61%), observation rows carry a 4.9h mean lag (createdAt − trade timestamp) vs 0.85h for copy-eligible, and only 39 of 127 wallets were observed inside 7d — coverage limits bias the stratum estimate DOWN, not up, but the 24 observed may not be a random draw. Note also the live churn this run caught: `status='track'` rows moved 27→33 while it ran (a sibling scan promotes wallets with scores as low as 51.4; they sit outside the top-25 cap, so they cannot be copied — the cap, not the status, decides).

## 6. Two smaller findings (kept separate from the recommendations above)

**The v45 class blacklist lets a NULL category through.** The predicate is `if (t.marketCategory && botBlacklist.includes(t.marketCategory))` (`scripts/score-trades.ts:905`). When ObservedTrade.marketCategory is NULL the 13-class list — including the dota2 entry that landed 20 hours ago — cannot fire. Measured: **11 deduped C-200 legs all-time** in a blacklisted slug prefix with NULL category, net **−$33.24** on $145.78 (10 post-v45, −$27.03; **3 since v75, −$23.21**; newest `cs2-lvg-mornin-2026-12-25`, opened 12-26, $17.37, −$18.10). Residual hole in the last 30d: 4,001 copy-eligible prints in blacklisted prefixes, **4 with NULL category** (3 cs2 + 1 dota2). The mix is not one-way — the cs2 NULL subset netted +$5.01 on 5 legs — but the class total is negative and the mechanism is a pure bypass.

**The re-based sub-0.20 probe will not read inside the goal horizon.** `§G` clock since v84: **1 filled non-dota2 leg of 30 (0 settled)**. Since v77 (the post-rail regime): 3 filled in 19.0 days = **0.16 filled legs/day** → **30 filled legs ≈ 190 days → ~2027-07-10**, past the 3/31 goal and into the stretch window. Since-v75 rate (0.38/day) gives ~79 days (mid-March) but includes pre-v77 $17–20 clips; at the post-v77 clip the lane's expected loss is ~$0.10–0.20/day, so the probe is cheap to wait out but is not a decision instrument on the goal horizon.

## 7. What this does NOT support

- **Not "the floor is worth a read."** 2 refusals/30d (above). Recap: yesterday's R3 premise is refuted by its own population.
- **Not a gate change on drift or TTR.** Drift is a pre-registered HOLD with a negative 0.6–0.8 counterfactual; TTR 2h is the floor that keeps the 5-minute crypto bursts out.
- **Not a size increase in 0.6–0.8 yet.** The standing bar (|t|≥1.5 ∧ n≥25) is still one conjunct short; the pre-registered read (rec-ec9e76432ced) owns it.
- **Not a sub-0.20 stop.** 0/9 is P=0.31 at the cell's mean price; the probe exists for exactly this.
- **Not a wallet demotion.** Two wallets carry most of the ex-dota2 loss (0x885ffdf3 21 legs −$66.44; 0xeaac36f7 15 legs −$48.52), but per-wallet edge is not distinguishable from selection on these n (crowdintel-wallet-fdr-audit) — demoting on 15 legs is noise-chasing.
- **Not a re-litigation of STANDARD's stale exit** (retired v66→v70).

---

## R1 (Lane R, rank 1) — PRICE THE COPY-SET CAP (`MAX_TRACKED=25`). It is the only supply lever left, and it is unmeasured.

- **Hypothesis.** The binding constraint on C-200 flow is the 25-wallet copy cap, not the gate stack: the 80–85 stratum just behind the cap produces 15.7× the distinct 0.6–0.8 bets (4.8× the prints) of the entire tracked set in one week.
- **Measurement.** `scripts/profit-20270101.py §E` (ObservedTrade, last 7d, clock `createdAt`, level = one print and one distinct wallet|market|outcome bet; WalletProfile scores as read; read 2027-01-01 13:40 UTC) and `§D` for the requirement. The full read (2–4h) joins the stratum's bets to MarketSnapshot for spread/liquidity, applies the drift/TTR gates, and resolves outcomes through the archived CLOB (`data/.clob-truth-raw/<conditionId>.json`, `tokens[].winner`), reporting the same market-clustered CI.
- **Decision rule.** Run the read if the stratum's band rate is ≥2× the tracked set on a full 7d observation week — measured today **15.7× distinct bets, 4.8× prints** (879 vs 56 on 24 of 127 wallets). Propose a `MAX_TRACKED` change only if the read yields **≥10 gate-passing 0.6–0.8 bets/day** (vs 0.73 filled legs/day today) **and** their market-clustered outcome-excess CI-low ≥ 0.
- **Refutation.** Gate-passing flow < 2 legs/day, or outcome-excess CI-low < 0, or the 24 observed wallets prove unrepresentative of the 127 → the cap is not the constraint and the flow axis closes: **the lane's supply is exhausted at any tracked-set size**, and the honest answer becomes "no rule change can reach the goal; stop tuning".
- **Effect / cost.** The only lever that can move legs/day 5–10×; at 5× flow plus the $25 clip the cell still earns ~$17/day (half the base goal) — so even a pass is a partial answer, not the goal. **0h to approve, 2–4h to run.**

## R2 (Lane R, rank 2) — CLOSE the copyScore-floor read (`rec-23cd5e4d1c33`): it is answered and the answer is no.

- **Hypothesis.** The copyScore floor is not the flow constraint in 0.6–0.8; the 2h read cannot return a lever and should leave the queue.
- **Measurement.** `§B–§C`: 2 floor-only refusals in 30d (0.07/day); the ask's own 216-intent population is 160 hard-gate skips + 40 already admitted by the short-TTR lane + 2 floor-only; ceiling $3.61/month.
- **Decision rule.** Withdraw if floor-only refusals < 20 per 30d **and** they are < 10% of the band's 60–79.9 cohort — both hold (2; 0.9%).
- **Refutation.** A later 30d window showing **≥20 floor-only refusals** (0.67/day) or ≥10% of the band's 60–79.9 intents refused by the floor alone → the read becomes worth running.
- **Effect / cost.** Saves the 2h and removes a false "flow lever in Rules". **0h to decide, 0.5h to mark closed.**

## R3 (Lane A, propose only, rank 3) — CLOSE THE NULL-CATEGORY BLACKLIST BYPASS. The v84 dota2 block inherits it.

- **Hypothesis.** v45's per-bot class blacklist fires only when `marketCategory` is populated, so a blacklisted class arrives uncategorised and is copied; the dota2 entry added in v84 is keyed the same way.
- **Measurement.** `§F`: predicate probe of `scripts/score-trades.ts:905`; 11 deduped C-200 legs all-time with NULL category in a blacklisted slug prefix, net **−$33.24** on $145.78 (10 post-v45 −$27.03; 3 since v75 −$23.21; newest 12-26 cs2 −$18.10); 4 of 4,001 blacklisted-prefix copy-eligible prints in 30d carry NULL (3 cs2, 1 dota2).
- **Decision rule.** Propose a slug-prefix fallback to the same list when `marketCategory` is NULL/empty iff the population is ≥10 legs and net-negative — both hold (11 legs, −$33.24). One predicate in the existing gate; no threshold, size, fee or scoring field moves.
- **Refutation.** If those legs were net-positive, or NULL category never occurs inside blacklisted prefixes (it does: 3 cs2 + 1 dota2 in 30d), the hole is a paper curiosity and stays documented only.
- **Effect / cost.** ~$0.8/day at the since-v75 rate, and it closes the 1-in-1,500 bypass under the block the operator just approved. **0.5h.**

---

**IF YOU WEREN'T HERE:** I would run the R1 read and leave the RuleSet untouched — there is no rule change with a positive measured expectation on today's book, the one pending ask worth cancelling (the copyScore floor) is measured dead at 2 refusals in 30 days, and the only place supply could exist is behind the 25-wallet cap.

**Ranking rationale.** R1 first because it is the only item with a path to the goal and it is unmeasured; if it fails, the flow question is closed for good. R2 second: certain, cheap, and it stops a 2h read aimed at a gate that refuses 2 intents a month. R3 third: small dollars, but it is a one-predicate fix on the gate v84 just extended and it has a measured negative class.

**Reproduce.**
```
env -u PYTHONPATH python3 scripts/profit-20270101.py            # §A–§G
env -u PYTHONPATH python3 scripts/profit-20270101.py --selftest # 12/12
```

**Raised on the approvals page (all three, this run):** `rec-d97ee65bc912` (R) price the MAX_TRACKED=25 copy-set cap · `rec-cd32daaf4a83` (R) withdraw the copyScore-floor read as answered-negative · `rec-bf221b8bb94f` (A) close the NULL-category blacklist bypass. Applied nothing; no RuleSet, no prisma write.
