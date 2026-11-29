# Tenor clip cap — $10 on C-200 Kelly clips whose leg resolves inside 24h

**LANE A PROPOSAL. Nothing is applied.** No `apply-vNN.ts` was run, `prisma/dev.db` was not
written, nothing was merged. The apply step is the operator's, after this document.

| | |
|---|---|
| card | `profit-mainpath-short-tenor-clip` (roadmap, Backlog) |
| approval | `apr-profit-mainpath-short-tenor-clip`, decided 2026-11-29T16:17:42Z via the approvals inbox |
| kanban | `t_93a47213` |
| proposed level | `mainPathShortTtrClipUsd = 10` — default `0` = off |
| instrument | `scripts/profit-tenor.py` (committed, `--selftest` 22/22) |
| independent check | `scripts/profit-tenor-clip-verify.py` (new, this commit) |
| served at | `:3013/drafts/profit-tenor-clip-20261129` |

**Verdict in one line: the card's delta claim reproduces exactly, and the card should still not be
built — it is dominated by the ≥$60 block on every basis, and once either the block or the approved
cheap-band field is in place this cap is worth nothing (or less).**

---

## 1. What is being decided

The card proposes a new RuleSet field that clips **C-200 (Kelly-path) clips at $10 when the leg's
time-to-resolution is 2–24h**, keyed on the sizer branch (not on price, not on `reasonsJson`), applied
after `clampPaperSize`, and shipped alone. Its stated value was **+$31.74/day booked**, measured
2026-11-24 on 603 legs / 27.1 days, and its selling point was that it was **the only scope in the
matrix whose delta CI excluded zero on all three fill bases**.

Three things have happened to that card since it was written, and they are the whole decision:

1. **2026-11-25 — demoted to second.** Its delta CI survived, but the book it *leaves behind* failed
   concentration (post-rule +1.2% at touched-5m, ex-top-1 −4.4%, ex-top-3 −9.8%), and the residual
   cell it leaves — `2-24h cheap <$15` — read −50.4% on 26 legs. Build order imposed: cheap-band
   field first, this field only after 7 days of forward data and the residual ≥$60 cell still
   negative on ≥20 forward tape-touch legs.
2. **2026-11-26 — its ranking superseded** by `profit-mainpath-short-tenor-block` (block the ≥$60
   clips in the same tenor, +$39.02/day).
3. **2026-11-27 — the operator approved closing the clip queue to ONE card**: that block, as an
   interim variance stop. The same approvals batch that approved *this* proposal (16:17:42Z) also
   approved that decision (16:17:44Z).

So the honest read is not "price it and ship it". It is: **re-derive it on today's book, price the
escalation the card itself pre-registered, and check whether the build order it sits under is still
executable.** All three are measured below.

---

## 2. The claim under test, re-measured on today's book

Population (identical to the parent instrument, re-derived from the DB with its own query, its own
dedupe and its own tenor lookup): **780 settled legs / 656 markets / 32.7 days / $14,748 of dollars at
risk / PnL +$33.5 (+0.2%)**, `isDemo=0`, `ruleSetVersion ≥ 68`, deduped to the first leg per
bot|wallet|market|outcome.

| claim (2026-11-24, 603 legs / 27.1 d) | today (780 legs / 32.7 d) | verdict |
|---|---|---|
| $10 cap, C-200, 2–24h = **+$31.74/day** booked | **+$29.76/day** (+$973.12 over the window) | reproduces (drift −6%, longer window) |
| delta **CI excludes zero on all three bases** | booked **[+237,+1687]** · touched 1h **[+617,+1761]** · touched 5m **[+365,+1391]** | reproduces on all three |
| binds **55** clips after the approved cheap cap | binds **98** standalone (the card's 55 was a 27-day post-$25-cap window) | scope/level moved — see §5 |
| marginal **+$5.91/day** *after* the approved cheap cap | **−$0.59/day** after the cheap field at **$10**; +$3.54/+$5.86/+$2.95 after it at **$25** | **fails** at the approved level |
| target cell is a loss engine | 101 legs / $4,921 / **−$1,090.0 (−22.2%)**, ex-top-1 −27.0%, ex-top-3 −29.0%, ex-top-5 −30.7% | reproduces |

The cell is real and it is the book's worst concentrated cell. **That part of the card was right and
still is.** The question is only what to do about it.

---

## 3. Three fill bases, four arms — cap vs block vs order

Every arm is an exact linear rescale on dollars at risk (`pnl × min(cap,size)/size`), market-clustered
bootstrap, 2,000 draws, seed 7. `touched` = the venue's minute mid printed at or below our price inside
the horizon (cached tape). Rows are one leg.

| arm | booked | touched 1h | touched 5m |
|---|---|---|---|
| **cap $10** (this card) | +$29.76/day [+237,+1687] | +$35.49/day [+617,+1761] | +$25.69/day [+365,+1391] |
| **block ≥$60** (the 11-27 decision) | **+$38.06/day [+677,+1829]** | **+$38.06/day [+716,+1768]** | **+$28.89/day [+463,+1442]** |
| cap $10 **given** the block | **−$4.50/day [−565,+114]** | +$1.23/day [−64,+139] | −$0.31/day [−102,+77] |
| block **given** the cap $10 | +$3.81/day [+68,+183] | +$3.81/day [+72,+177] | +$2.89/day [+46,+144] |

Read it as an order, not a menu:

- The block is worth **more** than the cap on all three bases (+$38.06 vs +$29.76 booked; +$28.89 vs
  +$25.69 at the strictest 5m basis) on **half the legs** (37 vs 98).
- **After the block, capping at $10 costs money** on two of three bases and its CI spans zero on all
  three. The block removes the legs; what is left in the cell pays enough at its own size that a $10
  cap is net negative.
- **After the cap, blocking still pays** +$2.89…+$3.81/day with a CI that excludes zero on all three
  bases.
- The blocked legs are not phantom: at 1h the same $1,244.72 is carried by 29 reachable legs (the 8
  blocked legs that never traded are all zero-PnL rows). At 5m, 22 reachable legs carry $944.72.

Basis note that applies to every row: the cap curve on this cell is **monotone to zero** — $5 +$32.79,
$10 +$29.76, $15 +$27.72, $25 +$24.87, $60 +$15.22, none $0.00. A cell whose tightest cap always wins
has no measured right to exist at any size; the honest constant is the one the operator will accept,
and that is a block, not a mid-point.

---

## 4. The kept-book test — where the cap actually fails

A rule is judged by the book it leaves. Same legs, post-rule:

| arm | kept book ROI | ex-top-1 | ex-top-3 | ex-top-5 |
|---|---|---|---|---|
| nothing (today, booked) | +0.2% | −3.5% | −7.2% | — |
| **cap $10** booked | +9.3% | +4.2% | **−0.8%** | −3.2% |
| cap $10 touched 1h | +11.1% | +3.7% | **−3.8%** | — |
| cap $10 touched 5m | +7.7% | +2.9% | **−4.3%** | — |
| **block ≥$60** booked | **+11.6%** | **+6.6%** | **+1.7%** | −1.5% |

The cap's kept book is **negative on its own three best legs removed, at every basis** — this is the
exact defect that demoted the card on 2026-11-25, and it reproduces five days later. The block's kept
book survives ex-top-3 (+1.7%) and only fails at ex-top-5 (−1.5%).

**What each rule leaves behind inside its own cell** (n ≥ 5, post-rule dollars):

| after the rule | cell | legs | risk | PnL | ROI |
|---|---|---|---|---|---|
| cap $10 | main 2–24h, 0.00–0.20, clip ≥$60 (now $10 each) | 27 | $270 | −$129.2 | **−47.8%** |
| cap $10 | main 2–24h, 0.20–0.40, $15–30 | 49 | $490 | −$63.3 | −12.9% |
| block ≥$60 | main 2–24h, 0.20–0.40, $15–30 | 49 | $882 | −$114.0 | −12.9% |
| block ≥$60 | main 2–24h, 0.60–0.80, $15–30 | 8 | $144 | +$30.5 | +21.2% |

The cap shrinks the worst cell to $270 of risk and it **still loses 47.8% of it**. That is truncation,
not a stop. The block's leftover is a $114 loss on a $882 cell — smaller and not concentrated in the
same direction.

---

## 5. The build order cannot be executed as written

The card's gate is "cheap-band $10 first (zero new code), this field only after 7 days of forward data
and the residual ≥$60 cell still negative on ≥20 forward tape-touch legs." Checked against the repo
today:

| premise | verified state | verdict |
|---|---|---|
| cheap-band field is built | active **RuleSet v73** (2026-11-13) carries **no clip field at all** — no `c200BandClipCaps`, no tenor field; `kellyMaxSizeUsd` 100, `shortTtrSizeUsd` 10 | **not built** |
| …so the 7-day forward clock is running | zero forward days exist, because zero legs have been sized by a clip field | **clock never started** |
| cheap-band field is "zero new code" | `grep -rn c200BandClipCaps src/` → **0 readers**; `tests/rule-field-guard.test.ts` **asserts** `isRuleFieldImplemented("c200BandClipCaps") === false`; the apply script's own header lists **four** code edits needed before it can write | **false — it is new code too** |
| the staged apply script writes the approved level | `scripts/apply-v73-c200-cheap-band-clip.ts` still writes **`"0.0-0.2:25"`**; the level was corrected to **$10** on 2026-11-24 ($10 strictly dominates $25 on all three bases) | **stale constant** |

Consequence: the gate that puts this card second cannot resolve to "go" — its own precondition is
unbuilt, and the field it waits behind is not a zero-cost prerequisite. Worse, when that precondition
*is* met, the answer is already measured:

> **After the cheap-band field at $10, the tenor cap is worth −$0.59/day booked** (−$19.17 over the
> window), and the parent instrument prices the other two bases at −$0.31/day (touched-1h) and
> −$1.85/day (touched-5m). The parent also reaches the same −$19.1 booked from a *different*
> cheap-band scope, because the tenor rule's incremental reach after the cheap cap is by construction
> limited to legs at px ≥ 0.20 — the marginal is scope-independent.

So "hold until the cheap rule ships" resolves to "do not build", unless the cheap field ships at $25
(when the marginal is +$3.54/+$5.86/+$2.95/day — positive, but this is the level the 2026-11-24 read
already rejected as dominated).

---

## 6. The decision

**A — DO NOT BUILD this field. Close it as refuted-by-order and ship the ≥$60 block instead (recommended).**
The block is already the operator's 2026-11-27 choice; today it reads +$38.06/day with a
CI that excludes zero on all three fill bases, both halves negative (−24.7% / −42.1%; the parent
instrument's split reads −23.4% / −44.4%), a kept book that
survives ex-top-3, and a delta carried entirely by reachable legs. This cap would subtract $4.50/day
from it. Cost of this option: **0h** (nothing to build), and the queue keeps exactly one clip card.

**B — Build the cap, no block.** Take it only if a floor is unacceptable and a cap is required: it is
worth +$29.76/day (78% of the block's dollars) on 2.6× the legs, and its kept book fails ex-top-3 on
all three bases. Cost: ~1h (field + reader + boundary probe), plus it spends the one clean clip
mechanism on the weaker instrument.

**C — Hold for the cheap-band field, then re-price.** This is the card's own gate, and it is priced
above: at $10 the answer is −$0.59/day, i.e. withdraw; at $25 it is +$3.54/day. Not recommended —
it defers a decision that is already measurable.

### The number that decides between A and B, if you want one line

The block keeps the same legs' dollars **+$38.06 vs +$29.76 per day** and survives concentration on all
three bases where the cap does not. Same cell, same population, one decision at two strengths.

### Scale check, so this is not oversold

+$38.06/day is **15.2% of rung 1** ($250/day = $1,750 per rolling 7 days). It is a variance instrument
on a book whose *owned* basis reads −4.9% (see §8), not a path to the rung, and it does not make the
book profitable — it stops one cell from deciding the day.

---

## 7. Before/after — every figure that moves if the recommended option (A) is executed

Option A builds nothing, so **no published figure moves on this card's account.** The figures that
move belong to the block card, and they are listed there; for completeness:

| figure | before | after the block | retro-edit? |
|---|---|---|---|
| RuleSet | v73, no clip field | v74 with one block field, default `0` = off | no |
| settled-book PnL (32.7 d, booked) | +$33.5 (+0.2%) | +$1,278.2 on the same legs (counterfactual) | no — rescale only |
| ladder rung 1 | $250/day | unchanged | no |
| drawdown / capital-days | — | −$3,700 of dollars at risk in the cell over 32.7 d | no |
| daily report, band tables | — | unchanged (pricing path untouched) | no |

If instead **B** ships: swapped figures are +$1,006.6 / +$9.3% post-rule ROI, ex-top-3 −0.8%, and the
residual 0.00–0.20 ≥$60 cell still losing 47.8% of $270.

**Revert (whichever ships):** the field defaults to `0`/off, so the revert is a RuleSet write-back to
v73 (or to the new version's own previous value). No `PaperTrade` row is retro-edited by either rule;
history does not move.

---

## 8. Overridable flags — one line each, with the number that changes

- **F1 — scope.** C-200 Kelly path × ttr 2–24h × not the short-TTR lane (read from the sizer branch,
  never from price or `reasonsJson`). Widening to lane-wide loses money: $10 lane-wide = +$24.26/day
  booked vs +$29.76 scoped.
- **F2 — level.** $10. The curve is monotone to zero ($5 +$32.79 → $60 +$15.22), so if a cap ships at
  all, $10 is the least-bad cap; nothing in the data supports a mid-point.
- **F3 — basis.** All deltas are a rescale on the ledger's `realizedPnl`. **47.1% of the booked
  notional is on legs that were never positions** (§9), so the same book reads +0.2% booked, −17.2%
  deployed, −4.9% owned. The delta's *sign* is robust across bases; its *level* is a booked-basis
  number.
- **F4 — the staged cheap-band constant** in `scripts/apply-v73-c200-cheap-band-clip.ts` still reads
  `0.0-0.2:25`, which the 2026-11-24 read measured as dominated by `0.0-0.2:10`. I did not change it:
  that file is the execution surface for an approved Lane A rule, and moving a rule parameter in a
  proposal-only run is exactly what this lane forbids. **Change one string, or run it and ship $25.**
- **F5 — nothing applied.** No DB write, no RuleSet write, no `apply-v*`, no merge.

---

## 9. Evidence trail

**Commands (both read-only, DB opened `mode=ro`):**

```
python3 scripts/profit-tenor.py                 # §S12/S20/S21/S25/S30 — the committed instrument
python3 scripts/profit-tenor.py --selftest      # 22/22 OK
python3 scripts/profit-tenor-clip-verify.py     # the independent re-derivation (new)
```

**Agreement between the two instruments** (this is the check that matters — the second one shares no
code with the first):

| figure | profit-tenor.py | tenor-clip-verify.py |
|---|---|---|
| population | 780 legs / 656 mkts / 32.7 d / $14,748 / +$33.5 | identical |
| cell (C-200, 2–24h, main path) | 229 legs both lanes / $6,029 / −$1,188.6; C-200 subset 101 legs / −$1,089.97 (−22.2%) | 101 legs / $4,921 / −$1,090.0 (−22.2%) |
| cap $10 delta | +$973.12 = +$29.76/day | +$973.12 = +$29.76/day |
| cap binds | 98 | 98 |
| kept book ex-top-3 | −0.8% booked / −3.8% 1h / −4.3% 5m | −0.8% booked |
| block ≥$60 | 37 legs / $3,700 / −$1,244.7 / −33.6% / CI [+678,+1858] | 37 / $3,700 / −$1,244.7 / −33.6% / CI [+677,+1829] |
| marginal tenor given cheap $10 | −$19.1 (−$0.59/day) | −$19.17 (−$0.59/day) |

Only difference: bootstrap seeds, which move the CI bounds by ≤$30 and no verdict.

**Structural checks (all run today):** active RuleSet row = v73 (2026-11-13); `json_extract` for both
clip fields returns NULL; `grep -rn c200BandClipCaps src/` = 0 readers;
`tests/rule-field-guard.test.ts:27` asserts the field is not implemented;
`scripts/apply-v73-c200-cheap-band-clip.ts:8` still declares `"0.0-0.2:25"`.

**The book the rule acts on, three ways** (so nobody reads the delta as a live PnL):

| class | legs | notional | PnL | ROI |
|---|---|---|---|---|
| booked (all settled) | 780 | $14,748 | +$33.5 | +0.2% |
| deployed (`fillStatus='filled'`) | 177 | $3,732 | −$643.4 | −17.2% |
| owned (filled OR tape-touched ≤5m) | 449 | $9,203 | −$448.6 | −4.9% |
| not owned (neither stamp) | 331 | $5,545 | +$482.1 | +8.7% |

---

## 10. What I could not measure, stated as negatives

- **No tape re-derivation of my own.** The three-basis table's `touched` populations come from the
  parent instrument's cached venue tape (same reader as `scripts/profit-fill-tape.py`); I re-derived
  the populations and the rescale, not the tape. A touch is a lower bound on the fill (queue position
  is unmodelled), so every "reachable" figure is an upper bound on the rule's ownable value.
- **A cap cannot re-select legs.** Both arms are linear rescalings of outcomes that already happened.
  Neither can say whether the cell would still be negative on the next 100 legs — only that it was on
  these 101, in both halves (−5.4% then −34.6% for the C-200 cell; −24.7%/−42.1% for the blocked tier).
- **The block is not clean either.** On the carried population (172 legs, 60 d) the 2026-11-27 read
  puts the post-rule book at +6.01% but **−13.35% ex-top-1**, which is why that card is framed as an
  interim variance stop and not an edge. Nothing in this queue clears ex-top-1.
- **The ledger level is under repair.** The 2026-11-29 review found the live-era reported PnL
  808% phantom (+$42.48 reported vs −$300.78 booked) with a restate proposed. Every delta here is a
  *relative* rescale on legs whose absolute PnL may move once that restate lands; the sign of a
  per-cell comparison survives it, the day-rate does not necessarily.
- **Not tested here:** the λ̂ refit's interaction with either rule (card `profit-lambda-owned-population`),
  and the cheap-band field's own value. Both stay with their own cards.
