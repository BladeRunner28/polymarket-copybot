http://192.168.1.10:3013/drafts/profit-recs-20261231

# The approved "pay the offer" switch is priced on a gap that closed in December — and the whole ex-dota2 loss is one cell that produces 0.72 legs/day

**Date:** 2026-12-31 07:40 CST · **RuleSet in force:** v83 (active; `c200Blacklist` 12 entries, **no dota2**) · **Instrument:** `scripts/profit-20261231.py` (committed with this file, **12/12 self-checks PASS**; `--selftest`; reads `prisma/dev.db` mode=ro and `data/recommendation-inbox.jsonl`)

**Basis (stated because every number below carries it).** POPULATION = C-200 (`BANKROLL_200`), `isDemo=0`, deduped first leg per wallet|market|outcome. **FILLED-SETTLED** = `status in (resolved, closed)` and `fillStatus='filled'`. COST = `simulatedPositionSize` = **dollars at risk**. NET = `realizedPnl − feeUsd − feeExitUsd`. OUTCOME = `currentPrice` ∈ {0,1} (`0.99/0.01` bands) on resolved legs; **46 closed/early-exit rows carry a mid-range exit price and are excluded from the hit/excess columns only** (checked in §1: the earlier probe of this data set would have booked those as losses — that is why my October filled excess reads **+10.29pp here, not +6.58pp**). EXCESS = `hit% − price` per leg; the break-even hit rate of a buy **is** its price. CI = **market-clustered bootstrap** of `sum(net)/sum(risk)`, 2000 trials, seed 7 — the same estimand as the printed ROI.

---

## 0. The one paragraph

**Two mechanism asks sit approved on the same mechanism, four milliseconds apart, prescribing opposite changes: `rec-e5d35ca086f0` "C-200 should pay the offer" (12-07 15:54:02.443Z) and `rec-fb5400fc2df7` "convert C-200 from taker to WIDE-BOOK MAKER" (.447Z). Neither has been applied in 24 days. The evidence for the taker one has since expired: the +5.5pp fill-selection gap it was priced on is **+0.26pp ex-dota2 in December** (filled −1.49pp vs unfilled −1.23pp), and the taker-at-intent arm is negative in every band that carries flow once fees are charged. Withdraw it — do not apply it on a December book.** The second finding is bigger and uncomfortable: **strip dota2 (approved to block, unapplied) and the book is flat**, +$5.88 on $355.59 since the v75 clip cut (47 legs); **the entire −$159.91 ex-dota2 loss is the sub-0.20 cell** (9 legs, 0 wins, −$165.79). The one positive cell left — 0.6–0.8 ex-dota2, +18.6% CI [−6.9,+41.7], n=20 — produces **0.72 filled legs/day**, and $250/day would need **139 legs/day** at today's $9.67 clip (54 at the $25 cap). **The binding constraint is now flow in positive cells, not sizing, gates, or capital; $6,833 sits idle.** No third rule change is justified; the measurement that unlocks one is the copyScore floor.

---

## 1. The approvals tree: one mechanism, two opposite approvals, neither applied

`§F` probe (read-only):

| ask | state | decided | claim |
|---|---|---|---|
| `rec-e5d35ca086f0` | approved | 12-07 15:54:02.443Z | "the maker fill costs 5.5pp of EV and buys only losers" → **pay the offer** |
| `rec-fb5400fc2df7` | approved | 12-07 15:54:02.447Z | "convert C-200 from taker to **wide-book maker**" |
| `rec-5c588ce338eb` | approved | 12-30 21:32:18.721Z | apply the dota2 class block (RuleSet still **v83**, no dota2) |

A bulk approval of the 12-07 profitability plan blessed both sides of the same mechanism question. The C-200 book takes a resting bid at `intent − $0.02`; the two asks cannot both be executed, and whichever a future operator picks, this review says: **neither, on today's book.**

**What happened to the selection gap (`§B`, per-leg excess, market-clustered CI):**

| month (ex-dota2) | filled excess | unfilled excess | gap |
|---|---|---|---|
| 2026-10 | **+11.74pp** [+3.32,+20.22] (n=103) | +3.94pp [−2.13,+9.82] (n=226) | −7.81pp |
| 2026-11 | +1.20pp [−6.52,+8.80] (n=125) | **+7.85pp** [+3.52,+12.34] (n=382) | **+6.65pp** |
| 2026-12 | −1.49pp [−11.75,+8.96] (n=62) | −1.23pp [−6.48,+4.33] (n=245) | **+0.26pp** |

November was the month the ask was priced on: the intents we *missed* were CI-positive, the ones we got were not. In December **both halves are negative and the gap is 0.26pp** — inside noise. And the dollars agree: the unfilled counterfactual at `intentPrice`, net of fees, is **−$241.44 on $2,435.56 (−9.9%) since v75** (§B). The lifetime +$9,307.73 that looked like money missed is **80.9% ten legs**, every one of them a $100 clip from October/November (pre-v75).

**The taker arm, this clip regime only (`§C`, ex-dota2, since v75, net of fees; taker = *every* intent fills at intentPrice — an upper bound):**

| band | maker book (status quo) | taker at intent | taker +1c | breakeven slippage |
|---|---|---|---|---|
| 0.0–0.2 | n=8, −$161.46 (−104.3%) | n=53, −$103.46 (**−9.9%**) | −19.1% | **+0.00c** |
| 0.2–0.4 | n=15, −$8.09 (−7.5%) | n=71, −$172.25 (**−28.2%**) | −30.4% | +0.00c |
| 0.4–0.6 | n=11, −$21.39 (−43.1%) | n=50, −$43.05 (**−23.5%**) | −24.9% | +0.00c |
| 0.6–0.8 | n=19, **+$39.49 (+21.5%)** | n=74, +$49.05 (**+6.7%**) | +5.2% | +4.75c |

Crossing the spread is the *less bad* arm only in the cheap tail (where both lose) and it is the *worse* arm in the two bands that carry the flow (0.2–0.4, 0.6–0.8). Even its 30-day reading is thin: 0.0–0.2 +2.6% with **+$0.25c of headroom** — a price that misses by a quarter cent erases it. The 12-07 draft's own re-pricing said the same thing with fees (−$16 ± $12/day); December's data no longer even shows the gross gap the ask was approved on.

---

## 2. What is actually left of the book

`§A`, filled-settled, ex-dota2 (what survives the pending block):

| window | ex-dota2 | **ex-dota2 AND ≥ 0.20** | sub-0.20 cell |
|---|---|---|---|
| since v75 (12-03) | n=56, −$159.91 / $522.82 | n=47, **+$5.88** / $355.59 | n=9, **−$165.79**, 0 wins, px 0.123 |
| 30d | n=65, −$224.13 / $655.37 | n=55, **−$6.04** / $438.14 | n=10, **−$218.09**, 0 wins, px 0.119 |
| lifetime | n=354, −$342.20 / $4,754.48 | n=297, −$84.79 / $2,189.91 | n=57, −$257.41, −10.0% CI [−70.4,+66.1] |

**One cell is the entire loss and one cell is the entire gain.**

- **The loser:** sub-0.20 ex-dota2, 8 outcome-resolved legs, 0 wins, mean price 0.123. **P(0 wins | the price is fair) = 0.35** — a 0-for-8 is not a conviction, and lifetime this band is only −10.0% with a CI that spans zero. That is exactly why the pre-registered 30-leg probe exists and why I am not proposing a stop on 8 legs. It is also why the re-base (`rec-a508a94ef4e7`, approved, unapplied) matters: the probe's counter is now the only thing standing between this lane and an evidence-free verdict.
- **The winner:** 0.6–0.8 ex-dota2, n=20, **+18.6% CI [−6.9,+41.7]**, hit 84.2% against a 0.697 mean price (+14.5pp excess), mean clip $9.67, **mean net $1.80/leg**. The CI includes zero and it is n=20.
- Everything else is flat: ex-dota2 ≥ 0.20 since v75 is **+$5.88 on $355.59** in 47 legs across a month. That is the honest state of the lane once dota2 is blocked: **zero**.

---

## 3. The capacity answer — why no sizing change can get to $250/day

`§D`. Profit = edge × capital × turnover, and turnover is the one we keep not pricing:

| | today | at the $25 clip cap |
|---|---|---|
| 0.6–0.8 ex-dota2 flow | **0.72 filled legs/day** | 0.72 |
| net per leg | $1.80 (on $9.67) | $4.66 |
| **$250/day needs** | **139 legs/day** | **54 legs/day** |
| observed as % of requirement | **0.5%** | 1.3% |
| $5,000/day needs | 2,772 legs/day | 1,072 legs/day |

Cash is **$6,833.49** and idle. Capital is not the constraint, sizing is not the constraint, the gate stack is not the constraint: **the only cell with positive expectancy produces one leg every 33 hours.** Sizing it up at 5× gets you $3.40/day. Even a perfect band-aware sizing rule on today's flow cannot clear $5/day. This is the answer to the standing question "is our volume allocated where our edge is": the volume (7 legs/day) is not in the positive cell (0.72 legs/day) and no RuleSet field moves that — **only a wider supply of intents in 0.6–0.8 can.**

**The standing bar on the one cell (`§E`, conjunctive |t| ≥ 1.5 **and** n ≥ 25):**

| window | n | per-leg ROI mean | t | $ mean/leg | t |
|---|---|---|---|---|---|
| 14d | 4 | −1.8% | −0.04 | −$0.18 | −0.04 |
| 30d | **25** | +13.2% | **+1.14** | +$1.19 | +1.03 |
| since v75 | 20 | +19.1% | **+1.51** | +$1.80 | +1.44 |
| lifetime | 94 | +5.9% | +0.93 | +$0.24 | +0.40 |

**It is one conjunct short in both readings and fails outright on the 14-day clock** (t=−0.04, n=4). The bar is doing its job. Nothing to propose on size.

---

## 4. What this does NOT support (kept separate so nothing rides along)

- **Not a sub-0.20 stop.** 0 of 8 at 0.123 is P=0.35 under a fair price; lifetime CI [−70.4,+66.1]. The probe bar is 30 legs and the re-base counts non-dota2 legs; respect it.
- **Not a size increase** in 0.6–0.8. One conjunct short, and the 14d read is negative.
- **Not a "we only get filled on losers" story any more.** True in November (gap +6.65pp CI [+3.52,+12.34]); **false in December (+0.26pp, both halves negative)**. Anyone quoting the lifetime +$9.3k counterfactual is quoting ten $100 clips.
- **Not a capital-velocity finding.** STANDARD's stale exit was proposed and retired (v66 → v70) on the same 1.07M capital-day reasoning; I am not re-opening it.
- **Gate tuning stays closed**: the dota2 block is approved-and-unapplied (10 h), the family cap and the probe re-base likewise — application tasks, not new filters.

---

## R1 (Lane A, propose only) — WITHDRAW the 12-07 "pay the offer" approval. Its gap closed in December.

- **Hypothesis.** The +5.5pp fill-selection gap that justified the taker switch was a November / $100-clip artefact; at the v75 clip sizes the taker arm does not beat the maker book in any band that carries flow.
- **Measurement.** `scripts/profit-20261231.py §B–§C`: December ex-dota2 gap **+0.26pp** (filled −1.49pp, unfilled −1.23pp); taker-at-intent since v75 **−28.2%** (0.2–0.4), **−23.5%** (0.4–0.6), **+6.7%** (0.6–0.8, maker book +21.5%); unfilled counterfactual since v75 **−$241.44 on $2,435.56**.
- **Decision rule.** Withdraw if, on the since-v75 ex-dota2 book, (i) the December fill-status gap is under +2pp **and** (ii) no band with ≥$500 of intent notional shows a taker arm that is both positive and above the maker book. Both hold today (0.0–0.2 is the only band where taker beats maker, and it is −9.9%).
- **Refutation.** If a re-measure after the dota2 block lands shows a since-v84 ex-dota2 population where the taker arm is **positive and above the maker book** in any band carrying ≥$500 notional, the ask should be re-priced forward instead of withdrawn.
- **Effect / cost.** Avoids a change its own 12-07 re-pricing put at **−$10 to −$16/day**, and stops two approved-but-opposite asks from both being applied. **0 h to decide; 0.5 h to re-run after the block.**

## R2 (Lane A, propose only) — PRE-REGISTER the 0.6–0.8 ex-dota2 cell as the lane's only size candidate, and close the size axis if it fails.

- **Hypothesis.** Band sizing is not the problem — flow is; the one cell with positive measured edge (0.6–0.8, +18.6%, n=20) cannot be sized up on present evidence, and after one more bar check the question should be closed either way rather than carried another month.
- **Measurement.** `§A`, `§D`, `§E`: the cell at t=+1.51 / n=20 (since v75) and t=+1.14 / n=25 (30d), against the standing conjunctive bar |t|≥1.5 ∧ n≥25; flow 0.72 legs/day against the 54–139 legs/day that $250/day needs.
- **Decision rule.** Evaluate once at **n ≥ 30 filled 0.6–0.8 ex-dota2 legs since v84** on both windows (30d and since-v84): if |t| ≥ 1.5 on the dollar mean **and** n ≥ 25 in both, price a band-size increase; if either fails, **close the size-bands axis** and record it. At 0.72 legs/day this read lands in ~2 weeks after the block.
- **Refutation.** If the cell's since-v84 30-day reading turns negative before n=30, the pre-registration is moot and the axis closes immediately on that read instead.
- **Effect / cost.** Protects the only positive cell from being lost in noise, and ends an axis that has been "blocked" for six weeks. **$1–3/day if it fires.** **0.5 h.**

## R3 (Lane R) — PRICE THE COPYSCORE FLOOR. Flow in positive cells is the binding constraint and `minCopyScore` 80 is the largest unpriced gate on it.

- **Hypothesis.** The 0.6–0.8 intents refused by `minCopyScore 80` carry the same positive excess as the admitted ones, so the floor is where the missing 50–140 legs/day are being refused.
- **Measurement.** `§D` is the case for the read: the lane's whole positive expectancy is 0.72 legs/day; sizing is barred (§E) and capital is idle ($6,833.49). The read itself: DecisionJournal rows (`copyScore`, `priceAtDecision`, `marketId`) for score-cleared skips, bucketed by copyScore 60/70/80, outcome from the archived CLOB `/markets/<conditionId>` `tokens[].winner` (keyless), excess measured on **0.6–0.8 only** — the one band whose admitted population is not measured negative.
- **Decision rule.** Run it if ≥200 skipped 0.6–0.8 intents with `copyScore` 60–80 and a resolved outcome exist; propose a floor change only if that cohort's excess is ≥ +5pp with a market-clustered CI excluding zero.
- **Refutation.** If their excess is negative or its CI includes zero, the floor stays at 80 and the lane has no flow lever left in Rules — which would then be the finding.
- **Effect / cost.** This is the only lever that can move legs/day by 5×; if it prices negative it closes the last gate argument for good. **2 h.**

---

**IF YOU WEREN'T HERE:** I would apply the dota2 block (v84, `rec-5c588ce338eb`, approved 12-30 21:32Z, still unapplied at v83 — unchanged from yesterday and still the only change with a CI-excluding-zero loss behind it), and withdraw `rec-e5d35ca086f0` in the same edit, because the two things the operator is being carried toward are "stop the bleed" and "turn on a switch whose evidence expired three weeks ago".

**Ranking rationale.** R1 first: it is a live approval that two different operators could apply on any day, and applying it would cost $10–16/day on its own arithmetic; withdrawing costs nothing. R2 second: it decides the only positive cell and closes a six-week-old blocked axis, but it is small money. R3 third: highest upside by far and the only one that addresses the actual binding constraint (flow), but it is a read, not a change.

**Reproduce.**
```
env -u PYTHONPATH python3 scripts/profit-20261231.py            # §A–§F
env -u PYTHONPATH python3 scripts/profit-20261231.py --selftest # 12/12
```

**Raised on the approvals page (all three, this run):** `rec-af98b2905218` (A) withdraw the 12-07 pay-the-offer approval · `rec-ec9e76432ced` (A) pre-register the 0.6–0.8 ex-dota2 read and close the size axis if it fails · `rec-23cd5e4d1c33` (R) price the copyScore floor. Applied nothing; no RuleSet, no prisma write.

