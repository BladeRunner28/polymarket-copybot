http://192.168.1.10:3013/drafts/profit-recs-20261230

# Your 12-29 dota2 decision is inert: the wallet and the category are the same bet (97%), and only one of the two is executable

**Date:** 2026-12-30 07:49 CST · **RuleSet in force:** v83 (created 12-26 02:04Z) · **Instrument:** `scripts/profit-20261230.py` (committed with this file, **14/14 self-checks PASS**; `--selftest`; reads `prisma/dev.db` mode=ro and `data/recommendation-inbox.jsonl`)
**Basis:** POPULATION = C-200 (`BANKROLL_200`), `isDemo=0`, deduped first leg per wallet|market|outcome (the `profit-band-report.py` key), clock `openedAt`. COST = `simulatedPositionSize` = **dollars at risk**. NET = `realizedPnl − feeUsd − feeExitUsd` (`realizedPnl` is fill-aware: `unfilled` settles at 0.00). **CI = market-clustered RATIO bootstrap** (sum(net)/sum(risk), 3000 trials, seed 7) — the same estimand as the printed ROI, not a mean-of-legs CI. HIT / EXCESS on filled-settled legs only; excess = hit% − mean entry price (fees are the extra hurdle and are not applied to that column).

---

## 0. The one paragraph

**At 12-29 13:26Z you answered `rec-efe3cfdee254` with option (b) — demote wallet `0x52b7fc8a` (SimpleTony) track→watch instead of blocking the dota2 category. Eighteen hours later the wallet is still `status='track'`, score 85.7, rank 23 of 4,524, and it put through four more dota2 legs after the decision.** The flip cannot work as written: `scan-wallets.ts:146` recomputes `status` from `walletStatus()` (track when `globalScore ≥ minWalletGlobalScore+10` = 50 and penalty < 50 — SimpleTony is 85.7/0) and there is **no wallet-level exclude anywhere in Rules** (both blacklists are category lists, `src/lib/rules.ts:270`), so a manual flip is undone the next time the 25-per-2h scanner reaches the wallet (pool 4,524 ≈ 15-day rotation, last scanned 12-27 14:24Z). Option (a) — one string in `c200Blacklist` — needs no code and would have caught **39 of 39** post-v83 dota2 legs. And on the numbers the two options are the same bet: **191 of 196** settled SimpleTony legs are dota2, and post-v83 dota2 is **34 filled legs, −$110.36 on $173.67 at risk (−63.5%, CI [−94.8%, −21.5%]), hit 11.8% against a mean price of 26.9% — a −15.2pp excess on the lane's only fills.** The bleed is ~−$25/day at the current run rate and 90% of C-200's filled at-risk dollars. **Apply the class block.** Two asks, both Lane A, neither applied.

---

## 1. The decision is recorded; the tree says otherwise

| probe (script §D, 12-30 13:40Z) | value |
|---|---|
| `rec-efe3cfdee254` state / choice | `approved` / **`b`** (decided 2026-12-29T13:26:41Z) |
| `WalletProfile` SimpleTony | `status='track'`, `globalScore=85.7`, penalty 0, lastScannedAt **12-27 14:24Z** |
| rank by score | **23 of 4,524** (25 tracked rows) |
| active `c200Blacklist` | `cs2, lol, nfl, val, swe2, clacton, bitcoin, sea, itf, mls, clf, nevada` — **no dota2** |
| `standardBlacklist` | already has `dota2` |
| legs admitted **after** the decision | 14 total, **4 from 0x52b7fc8a / dota2**, net **+$14.08** (2 of 4 won) |

The four post-decision legs (12-29 15:48Z → 19:39Z, all `ZERO TENACITY`, all $4.96, all filled) happened to be the wallet's best day of the week. That is not a reprieve: it is one match's game-line ladder, four legs, and the class's lifetime record is 222 filled legs for **−$1,037.44**.

**Why the status flip evaporates.** `walletStatus()` (`src/lib/scoring/wallet.ts:305`) returns `track` whenever `globalScore ≥ minWalletGlobalScore + 10` (active rules: 40 + 10 = 50) and `oneHitWonderPenalty < 50`. A demoted row keeps its 85.7 score, so the next profile scan re-promotes it. `scripts/scan-wallets.ts:85-95` scans least-recently-scanned first across the whole 4,524-wallet pool (`SCAN_STATUS` unset in cron), 25 per 2h run — a full rotation is ~15 days. A flip today is a 1–2 week tourniquet that has to be re-applied forever, and it re-opens the same wallet the moment the scanner touches it. A durable wallet exclude needs a new RuleSet field **and** a new check at the admission gate — option (b) is a code project, option (a) is a JSON edit.

---

## 2. The money, computed fresh against v83

Filled-settled, deduped, net of fees (`scripts/profit-20261230.py` §A–§B):

| window | all C-200 | 0x52b7fc8a | ex-0x52b7fc8a |
|---|---|---|---|
| post-v83 (12-26 02:04Z→) | n=37, **−$100.47**, −51.9% CI [−87.1,−10.9] | **n=34, −$110.36**, $173.67 risk, **−63.5% CI [−94.8,−21.5]**, hit 12% vs px 26.9% | n=3, +$9.89 |
| 7d | n=56, −$93.30, −30.6% CI [−63.8,+6.8] | n=50, **−$121.96**, −45.9% CI [−77.5,−6.5] | n=6, +$28.66, CI [−9.6,+186] |
| 14d | n=121, −$256.11, CI [−57.8,−13.6] | n=89, −$251.24, CI [−71.2,−20.8] | n=32, −$4.87, CI [−41.5,+41.3] |
| 30d | n=215, −$505.67, CI [−49.9,−8.4] | n=105, −$210.09, CI [−64.5,+8.3] | n=110, −$295.58, CI [−51.3,−2.8] |
| 90d | n=532, −$1,264.44, CI [−42.1,+11.1] | n=137, **−$836.43**, −54.6% CI [−75.0,−25.5] | n=395, −$428.01, −8.1% CI [−39.6,+30.6] |
| lifetime | n=572, −$1,365.64, CI [−43.4,+10.3] | n=140, **−$818.84**, −52.5% CI [−74.2,−22.8] | n=432, −$546.80, CI [−38.8,+28.7] |

**Wallet = category.** 191 of 196 settled SimpleTony legs are dota2; its 5 non-dota2 legs are −$60.32. So (a) and (b) are the same bet to within 5 legs — the difference is that only one of them exists in the codebase today.

**But the class is not just the wallet.** Lifetime dota2, filled-settled, by wallet (§B): **222 legs across 14 wallets, net −$1,037.44**; SimpleTony 138 legs (62.2%) for −$795.63; the other 13 wallets −$241.81 on 84 legs (**−$2.88/leg**). Blocking the class is not forgoing another wallet's positive dota2 flow — there is none in 90 days.

Caveat stated: 572 filled-stamped lifetime legs at −$1,365.64 is not the EOD's settled-realized figure (+$2,658.88) — that number includes unstamped (`fillStatus` NULL) legs carrying PnL. Nothing here touches the EOD basis.

---

## 3. The mechanism: the fill is the trade

Post-v83 fill meter (§C): **dota2 34 filled / 5 unfilled = 87%**; **everything else 3 / 11 = 21%**. C-200 enters with a passive bid at `intent − $0.02`. A fill rate of 87% means the market came to our price, not the other way round — and the price only comes to a resting bid when it is moving the other way. That is what the hit column says: 11.8% hit against a 26.9% mean price. The class where our bid gets hit is the class where we lose.

This is the same mechanism as **`rec-e5d35ca086f0` (approved 2026-12-07, 23 days, unapplied): "C-200 should pay the offer"** — its measurement was fills at the bid −7.1% vs all intents at the ask −1.6% on 934 intents. Blocking dota2 removes the worst expression of the passive arm; **it does not fix the arm.** I am not re-raising that ask — it is in the unapplied Lane A backlog (`rec-1545f5b68f8e` triage) and it needs its own forward read — but the reader should know the tourniquet is not a strategy: if the lane is ever restarted at size, the entry mechanism is the thing to change, and it has been approved for three weeks.

---

## 4. What the book is without it — the honest half

Ex-SimpleTony, filled-settled, 90d (§E): 395 legs, −$428.01 (**−8.1%, CI [−39.6%, +30.6%]**); lifetime 432 legs −$546.80 (CI [−38.8,+28.7]). By band:

| band (ex-0x52b7fc8a, filled, 90d) | n | risk | net | ROI | CI | hit vs px |
|---|---:|---:|---:|---:|---|---|
| 0.0–0.1 | 20 | $859.73 | −$597.18 | −69.5% | [−104.7,+26.9] | 5% vs 6.5% |
| 0.1–0.2 | 38 | $1,759.84 | +$278.29 | +15.8% | [−65.5,+122.6] | 16% vs 15.1% (+0.7pp) |
| 0.2–0.4 | 144 | $1,584.41 | −$125.25 | −7.9% | [−33.3,+19.1] | 28% vs 31.0% (−2.6pp) |
| 0.4–0.6 | 86 | $175.94 | +$8.56 | +4.9% | [−18.7,+30.3] | 58% vs 50.0% (**+8.1pp**) |
| 0.6–0.8 | 107 | $899.86 | +$7.57 | +0.8% | [−13.1,+14.3] | 70% vs 68.2% (+1.9pp) |

No cell is CI-positive. The 0.0–0.1 loss is historical big clips (the pre-v81 3.5x band factor; 30d ex-ST 0.0–0.1 is 4 legs / $115). **So: blocking dota2 stops about −$25/day (post-v83 run rate −$110.36 / 4.48 days) and 90% of the lane's filled at-risk dollars, and leaves a lane that trades ~0.7 filled legs/day on an edge this measurement cannot distinguish from zero.** That is the correct thing to do and the reader should not mistake it for a path to $250/day.

**No third change is justified today.** Every other candidate was checked: gate tuning (declared exhausted, untouched), band reallocation (0.4–0.6 was just re-blocked by v79 after its own stop fired at n=25), capital velocity (C-200 holds 1 open position — the lane is not capital-constrained, it is edge-constrained), sizing (nothing CI-positive to size). The measurement that would unlock a size decision: an ex-dota2 forward cohort of **≥100 filled C-200 legs with the market-clustered ratio CI low > 0** — at 0.7 filled legs/day that is ~140 days away, which is itself the finding.

---

## 5. The sub-0.20 probe is being graded on the class we are blocking

The pre-registered bar (`rec-ae8a4c1cf779`, 12-27) is **30 filled sub-0.20 legs post-v81**, graded on market-clustered ex_net CI. State today (§F): **7 / 30, and all 7 are 0x52b7fc8a · dota2, net −$36.19, 0 hits.** If the block lands, those seven legs are legs the block says should not exist. Grading the band's size on them is yesterday's defect one step downstream (an inverted pricing population → a contaminated outcome population): the cap would read "keep" from a class the operator just stopped, and the revert branch (`c200LongshotBandFactor 3.5` → $17.37/leg) would be refused for the wrong reason. Re-based to non-dota2: **0 / 30 clean.**

---

## 6. Recommendations (ranked by expected value)

### REC 1 — APPLY the class block: add `dota2` to `c200Blacklist` (Lane A, 15 min) — **the highest-EV change on the book** · `rec-5c588ce338eb`

- **Hypothesis.** Blocking the dota2 category on C-200 removes ≈$25/day of realised loss and ~90% of the lane's filled at-risk dollars, at a cost of ≤$242 per 90 days of other-wallet dota2 flow that is itself −$2.88/leg.
- **Measurement.** `scripts/profit-20261230.py` §A–§D (prisma/dev.db mode=ro; C-200, isDemo=0, deduped; filled-settled; clock `openedAt`; read 2026-12-30 13:40Z). Post-v83 dota2: 34 filled legs, −$110.36 on $173.67 (−63.5%, ratio CI [−94.8%,−21.5%]), hit 11.8% vs price 26.9%; the block intercepts 39/39 post-v83 dota2 legs (every one carries `marketCategory='dota2'`; 0 blank-category rows would slip through the v45 guard); lifetime 222 filled legs across 14 wallets −$1,037.44.
- **Decision rule.** Apply if (i) post-v83 dota2 filled ratio CI **high < 0** (today −21.5%), AND (ii) ≥95% of post-v83 dota2 legs carry `marketCategory='dota2'` (39/39 = 100%), AND (iii) the wallet's non-dota2 flow is <5% of its legs (5/196 = 2.6%). All three hold.
- **Refutation.** A clean forward read of **≥50 filled C-200 dota2 legs** (unblocked shadow, or after any re-admission) whose market-clustered ratio CI **includes 0** with hit ≥ price → the class is not negative, withdraw the block and re-admit dota2. (Secondary: if a durable wallet-exclude ships and 0x52b7fc8a's future C-200 filled legs read CI-low > 0, the wallet diagnosis was wrong and the wider block was over-broad.)
- **Expected effect.** ≈+$25/day of realised loss removed (post-v83 run rate; −$17.4/day on the trailing 7d), 90% of filled at-risk dollars, and the wallet's four post-decision legs become impossible. **Cost: 15 min** — `apply-v84.ts` copying v83's `rulesJson` with `dota2` appended to `c200Blacklist`; revert = drop the string, or re-activate v83.

### REC 2 — RE-BASE the sub-0.20 probe's 30-leg bar to non-dota2 legs (Lane A, 10 min) · `rec-a508a94ef4e7`

- **Hypothesis.** The sub-0.20 probe's current 7/30 is 100% legs of the class REC 1 stops, so grading the $5 cap on it would decide a size question with a population the operator has just ruled out.
- **Measurement.** `scripts/profit-20261230.py` §F (same DB, same basis): filled sub-0.20 legs since v83 = 7, from 0x52b7fc8a = 7, dota2 = 7, net −$36.19, hits 0. Clean count = **0/30**.
- **Decision rule.** Re-base iff REC 1 is applied: the bar counts 30 filled sub-0.20 legs with `marketCategory ≠ 'dota2'` from the v84 cut; the revert branch (`c200LongshotBandFactor 3.5`) still fires only on a CI-low > 0 read (per `rec-ae8a4c1cf779`). If dota2 stays open, no change.
- **Refutation.** If the operator declines REC 1 and leaves dota2 open, the 7 legs are legitimate evidence for the band and the re-base is void — decline it.
- **Expected effect.** Protects a size decision (revert = $12.41/leg of extra tail, the $4.96 → $17.37 clip) from being made on a blocked class; **cost 10 min** (amend the pre-registered rule text; no RuleSet write).

---

## 7. Lane B performed in the same commit

`scripts/profit-20261230.py` §D is a new **decision → live-tree probe** inside the review instrument: it reads the decided ask's `choice` field and checks the live object that choice names (`WalletProfile.status` for a demotion, `RuleSet.rulesJson` for a key) and prints the legs admitted in that class since the decision with their net. `approved-unexecuted.py` prints the pending list; `approval-apply-audit.py` probes repository state; neither read the `choice` — which is exactly how "option (b)" sat unrecognised for 18 hours. No shared script was edited (sibling sessions write to those). 14/14 self-checks.

**IF YOU WEREN'T HERE:** add `dota2` to `c200Blacklist` (apply-v84) today — it is the only executable form of the 12-29 decision, needs no code, and would have caught 39 of 39 legs.

QUEUED: rec-5c588ce338eb · rec-a508a94ef4e7 (both Lane A, profit-review, pending on the approvals page)
