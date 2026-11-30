http://localhost:3013/drafts/profit-recs-20261130

# Profit review — 2026-11-30

**One rule is the whole book.** Fill-aware, deduped, live era (v68+, 814 legs / $15,168 / 33.2 days): the book is **−1.8%**. Remove a single class — C-200 Kelly clips ≥$60 that resolve inside 24h — and the same 33 days are **+5.9% ($680)**. That class is **37 legs / $3,700 / −$953.06 (−25.8%, CI [−1553,−456])**, and on the **last 14 days it is 14 legs / $1,400 / −$600.00 (−42.9%, CI [−1000,−300])** while everything else earned **+8.3%**. It is the only scope in the book whose CI excludes zero on the loss side, and it is the only one that has *worsened* over the last week.

**The rule to stop it was approved yesterday and cannot run.** `mainPathShortTtrSkipClipUsd` has no reader in `src/`, so `scripts/apply-mainpath-short-ttr-block.ts` refuses by design (its own guard: a field nothing reads is a silent no-op). The approved decision has been inert for ~21 hours and is still accruing at −$42.86/day on recent flow. **I shipped the reader and the shadow** — nothing applied, no RuleSet touched, no write path run — so the apply is now one command for the operator.

Two new measurements change what the queue should do next: the **short-TTR lane's "+13.2%" is 62% phantom** (+4.3% fill-aware, ex-top-1 −0.5%), and **capital velocity** is the only place the book still shows a rate worth having (STANDARD +$115/1k-cap-day vs C-200 −$103). Both are printed by committed instruments.

| basis | value | source |
|---|---|---|
| book, fill-aware, 33.2d | −1.8% (−$273 on $15,168) | `profit-fill-basis.py` §S9 |
| book ex-blocked-class, fill-aware | **+5.9%** (+$680 on $11,468), ex-top-3 −2.4% | `profit-mainpath-block-read.py` §S2 |
| blocked class, 33d | 37 legs / $3,700 / −$953.06 (−25.8%) CI [−1553,−456] | §S2 basis C |
| blocked class, last 14d | 14 legs / $1,400 / −$600.00 (−42.9%) CI [−1000,−300] | §S11 |

Cost basis everywhere: `simulatedPositionSize` = **dollars at risk**; PnL = `bookedPnl` (a leg stamped `unfilled` books $0); dedupe first leg per (bot|wallet|market|outcome); CIs market-clustered, 2,000 draws.

---

## 1. Where the money actually goes

### The lane × band table (fill-aware, live era)

Nobody had cut the live book by lane **and** band on the honest column. The band table in yesterday's review hides the fact that three sizing regimes book the same price bucket: C-200 Kelly clips run to $100, the short-TTR channel is a fixed $10, STANDARD sizes flat.

| lane | 0.0–0.2 | 0.2–0.4 | 0.6–0.8 | 0.8–1.0 |
|---|---|---|---|---|
| **C-200** | −18.6% (48 legs, $4,568) | −3.8% (68, $1,197) | +4.9% (20, $374) | +6.8% (15, $1,400) |
| **short_ttr** | +15.2% (99, $1,952) | −2.8% (190, $1,850) | −0.3% (191, $1,744) | — (1 leg) |
| **STANDARD** | +35.0% (33, $360) | +23.9% (66, $745) | −9.9% (62, $738) | +18.1% (19, $214) |

Read it as dollars, not percentages. **C-200 cheap is 30% of the book's risk at −18.6%.** The short-TTR lane posts the two biggest flow cells in the book (120 legs in 14d in 0.2–0.4, 115 in 0.6–0.8) both at ≤0, and its one big positive cell is 0.0–0.2 — the band where its hit rate is cheapest to be wrong about.

Flow shares of the last 14 days: short_ttr **74.1% of legs** but $3,393 of risk; C-200 **10.9% of legs** but $2,077 of risk — and that risk earned **−31.4% [−51.4,−12.2]**.

### The short-TTR lane: the +13% is not all a position

The roadmap has quoted "short_ttr lane +13.2% on 424 legs" since 2026-11-28 and it has been the standing temptation to raise `shortTtrSizeUsd` from $10. On the fill-aware column:

| short_ttr lane | exit column | fill-aware | deployed only |
|---|---|---|---|
| 483 legs / $5,571 | **+11.2%** (+$625.83) | **+4.3%** (+$238.98) | 134 legs / $1,484 → +16.1% |
| concentration | — | ex-top-1 **−0.5%**, ex-top-3 **−4.9%** | — |

**+$386.85 of the $625.83 (62%) is PnL on legs the resolver stamped `unfilled`** — a $10 intent that never traded still booked the wallet's win. Strip the phantom and strip one leg and the lane earns nothing. This is not "no edge"; it is "no measured edge", which for a sizing decision is the same answer.

### Capital velocity (the axis nobody has priced on the honest column)

| lane | median hold | capital-days | booked $ | $/1k-cap-day |
|---|---|---|---|---|
| C-200 | 0.43d | 7.6k | −$782.53 | **−$103.39** |
| short_ttr | 0.52d | 3.7k | +$238.98 | **+$65.10** |
| STANDARD | 0.43d | 2.3k | +$270.51 | **+$115.39** |

All three lanes now turn over in about half a day, so the open-book stranding the baseline names (1,269 legs / 76-day weighted age) has largely drained: the v68+ open book is **8 C-200 legs / $278 and 24 STANDARD legs / $356**. Velocity is no longer a lever — the rate is, and one lane's rate is negative at any turnover.

---

## 2. What changed since yesterday (mine to correct)

1. **The blocked class is smaller than the card's headline, and just as decisive.** The 2026-11-29 proposal quoted −$1,144.72; fill-aware it is **−$953.06** — the difference is exactly **3 legs / −$291.66** stamped `unfilled` but booked. Direction, CI and the ranking do not move; the number the apply's ladder arithmetic should use is the smaller one.
2. **The block is no longer the whole loss on a recent clock — it is the whole loss, full stop.** Last 14 days: every other leg in the book earned +8.3%.
3. **The kept book is not an edge, it is the absence of a hole.** Ex-top-3 on the kept book is **−2.4%** (33d) / **−2.3%** (14d). Blocking the cell is right because the cell is CI-clean negative; it does not create a fundable book.

---

## Recommendations (ranked by expected value)

### R1 — LANE B, shipped in this commit: make the approved block runnable, and make it falsifiable

- **Hypothesis:** with `mainPathShortTtrSkipClipUsd` readable by the scorer, the operator's one-command apply removes a class that is losing 26–43% of its risk, moving the fill-aware book from −1.8% to +5.9% on the same 33 days without touching any other decision.
- **Measurement:** `scripts/profit-mainpath-block-read.py` §S2 (four fill bases + the deployed arm) and §S11 (last-14d split); `scripts/profit-fill-basis.py` §S9–§S11. Code: `src/lib/mainpath-ttr-block.ts` (pure predicate + shadow writer), call site in `scripts/score-trades.ts` after the Kelly rail / ET haircut / band factor so the predicate reads the size that BOOKS, 9 test arms in `tests/mainpath-ttr-block.test.ts` (boundaries: $59.99 vs $60.00; 23.99h vs 24.00h; missing tenor never blocks). The tenor test is the card's — **< 24h, no lower bound**: the measured cohort starts at 2h only because `minTimeToResolutionHours` = 2 makes anything shorter unreachable at admission, and hard-coding 2h would open a hole the moment that floor moves.
- **Decision rule:** apply when the class's fill-aware ROI CI upper bound < 0 **and** it carries ≥10 legs in the trailing 14 days. Met twice: −$953.06 (CI [−1553,−456]) and 14 legs / −42.9% (CI [−1000,−300]).
- **Refutation:** the shadow's would-block cohort earning ≥ 0 fill-aware over **25 forward rows** → set the field back to 0 at that review. This is computable because the writer emits a row **before** the skip decision, so the rule keeps a counterfactual after it ships.
- **Expected effect:** −$28.67/day of loss removed on the 33-day clock, −$42.86/day on the current one; C-200 settle-clock drawdown −$712 → −$354. It is a variance stop, not a measured negative edge (0 wins in 12 carried cheap legs, P=0.19 at fair prices) — quote it as drawdown, never as expectancy.
- **Cost: 1.5h (spent).** Verified: `tsc` clean, **1,279/1,279 vitest**, `apply-mainpath-short-ttr-block.ts` now prints its plan instead of refusing. **Nothing applied** — RuleSet still v73, field still 0, no prisma write.

### R2 — LANE A verdict: no clip goes up on the short-TTR lane

- **Hypothesis:** raising `shortTtrSizeUsd` (10) multiplies a tail, not an edge, because 62% of the lane's quoted PnL is on legs that never filled and the rest is one leg.
- **Measurement:** `scripts/profit-fill-basis.py` §S10 (exit vs fill-aware, deployed-only, ex-top-1/3) and §S9 (per-band, per-lane).
- **Decision rule:** raise the channel's size only when its **fill-aware ex-top-3 ≥ +3% on ≥300 deployed legs**. Today: ex-top-3 **−4.9%** on 483 legs, ex-top-1 −0.5%.
- **Refutation:** 300 forward legs at ex-top-3 ≥ +3% withdraws it. **A faster one:** if a resolver re-run proves the +$386.85 phantom class actually filled, the lane's booked ROI becomes +11.2% and this verdict is wrong on a basis change alone — which is why the ledger restate (yesterday's R1) is downstream of this card, not parallel to it.
- **Expected effect:** holds ~$242/day of lane risk at $10 instead of ~$600–1,200/day into a −4.9% ex-top-3 book. **Cost: 0h** (no field to build).

### R3 — LANE B, cheap insurance: the block's own forward test is the only thing keeping it honest

- **Hypothesis:** a rule whose class stops being booked cannot be re-measured from `PaperTrade`, so without the shadow the block becomes permanent on evidence that ages out.
- **Measurement:** `data/mainpath-ttr-block-shadow.jsonl` (written by the call site on every cohort candidate, enabled or not) marked against market resolution.
- **Decision rule:** at 25 forward would-block rows, mark the would-be legs to settlement and compute fill-aware ROI; **withdraw if ≥ 0**. Nobody has to remember to do it: the review of 2026-12-14 is the date it is due at the current 0.6 cohort legs/day.
- **Refutation:** if the shadow stays empty for 14 days while the journal shows cohort legs dispatching, the writer is not being reached and the keeper is broken — that is a defect, not a pass.
- **Expected effect:** caps the downside of a $28/day rule to a 25-leg check. Not edge. **Cost: 0.5h** (marker unwritten; the writer shipped).

---

## IF YOU WEREN'T HERE:

I would have the reader landed and the apply run — one command, `npx tsx scripts/apply-mainpath-short-ttr-block.ts --yes` — because the class is the only CI-clean negative in the book, it took 43% of the last 14 days' C-200 risk, and the approval for it already exists; everything else in the queue is rounding error against it.

---

## What I could not measure, stated as negatives

- **The kept book has no demonstrated edge.** +5.9% (33d) / +8.3% (14d) fill-aware, both −2.3/−2.4% ex-top-3. There is no band, lane or clip tier that clears zero after its own top 3 legs, so "no clip goes up anywhere" still holds — this month's evidence adds no new positive cell.
- **The 3 ambiguous legs** ($−291.66 in the cell; 42 live legs / +$343.26 book-wide) are still unresolved: the restate depends on re-running the resolver's 60m evidence, and 14 of 42 touch inside 60m. I priced the direction, not the restatement.
- **Fillability of the short-TTR lane is not modelled** — every $10 leg is `fillStatus = NULL` (treated as filled), and this lane is 74% of the flow. If STANDARD-style unfilled stamps exist there, its +4.3% is an upper bound.
- **Not re-tested:** gate tuning (closed NO-CHANGE), exit policy (v70 retirement stands), the λ̂ refit, the cheap-band cap (dominated by the block: 73% of the cohort is px<0.20, so a $25 cap makes the block inert — ship one). Lane B only: every change above is an instrument or a code path with the field at 0; no RuleSet read/write, DB `mode=ro`, nothing applied.
