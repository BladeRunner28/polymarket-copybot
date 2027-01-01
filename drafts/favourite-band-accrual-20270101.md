http://192.168.1.10:3013/drafts/favourite-band-accrual-20270101

# The favourite-band bar cannot accrue, and the band the caps refuse loses (2027-01-01)

**Card:** `profit-favourite-band-taker-read` (R2 of the 2026-11-18 profit review,
`drafts/profit-recs-20261118.md`). **Lane B, read-only measurement** — nothing applied, no rule,
size, threshold, gate, settlement or ledger row touched, no published artifact rewritten.

## Basis (printed with every figure)

- **acted (A):** `PaperTrade` `isDemo=0`, `entryPrice` in [0.80, 1.01],
  `DecisionJournal.ruleSetVersion >= 68` (the regime the R2 reading was taken on);
  dedupe first leg per `botId|wallet|market|outcome`; **clock** `openedAt`; **level** one deduped leg.
- **refused (B/C):** `DecisionJournal` non-copy decisions, `isDemo=0`, `priceAtDecision` in the band,
  **clock** `createdAt >= 2026-10-27`; **level** one refused row, plus a distinct-bet view
  (one row per `marketId|outcome`).
- **label:** OUTCOME — the venue's winning token from `data/.clob-truth-raw` (`tokens[].winner`),
  never our exit sign: a refusal never had a leg to exit. Hold-to-settlement, **no** fill, fee,
  spread or exit modelling (a positive edge is an upper bound on what the refusal costs; a
  negative one evidence the refusal was right).
- read 2027-01-01 09:2x CST. Instrument `scripts/favourite-band-accrual-read.py` (8 self-test arms,
  `prisma/dev.db` `mode=ro`) → `data/favourite-band-accrual.json`.

## A. The bar's own population: 36 acted legs in regime v68+, ONE in the last four weeks

| window (clock = openedAt) | acted band legs |
|---|---|
| regime v68+ total | 36 (BANKROLL_200 16, STANDARD 20) |
| since the 2026-11-11 ledger repair | 1 |
| last 4 weeks (28d) | 1 |
| last 8 weeks | 17 |
| newest leg | 2026-12-05 (STANDARD, entry 0.850) |

Monthly, regime v68+: 2026-10 **5**, 2026-11 **30**, 2026-12 **1**. The R2 decision rule needs
**150 settled favourite intents** — 114 short. At the **4-week rate (0.25 legs/week) the ETA is
456 weeks (~8.8 years)**; at the 8-week rate (2.12/week, dominated by the 11-03..11-09 burst) it
is 54 weeks. Either way this is not a clock that is about to strike: the band is **suppressed by
the live caps** (`c200MaxEntryPrice` 0.80 v47, `standardMaxEntryPrice` 0.85 v44, symmetric
`maxEntryPrice` 0.88), and **1,994 candidates priced in the band have been REFUSED since
2026-10-27** against 36 acted legs in the whole regime.

So the "calendar-bound" reading carried on this card since 2026-11-18 is wrong in the direction
that matters: the bar does not fill because the population stopped arriving, not because time has
not passed.

## B. The refusal side: the band the caps refuse is NEGATIVE except a thin 0.95+ class

Refusal rows in band 1,994 → 989 joined to a decisive venue winner (19 no truth file, 162 not
decisive, 824 priced at exactly 1.00 = no odds, excluded). `reasonsJson` is empty on 1,706 of
1,994 rows, so this is the **PRICE-conditional** population, not the cap-attributed one: some of
these would have been refused by another gate anyway. 718 distinct (marketId, outcome) bets.

| sub-band | rows | bets | hit% (OUTCOME) | pay% | edge_pp (rows) | edge_pp (bets) | pnl/$1 |
|---|---|---|---|---|---|---|---|
| 0.80–0.85 | 188 | 137 | 76.1 | 82.6 | **−6.5** | −5.2 | −0.0652 |
| 0.85–0.90 | 261 | 198 | 83.9 | 87.6 | **−3.7** | −2.1 | −0.0374 |
| 0.90–0.95 | 341 | 258 | 90.0 | 92.3 | **−2.2** | −2.0 | −0.0224 |
| 0.95–1.01 | 199 | 125 | 100.0 | 97.5 | **+2.5** | +2.9 | +0.0255 |

**Cross-check against a published instrument (no new population):** the band totals reproduce
`scripts/refusal-counterfactual.py` exactly — 0.80–0.90 = 449 rows (hit 80.6 vs pay 85.5,
−4.9pp), 0.90–1.01 = 540 rows (93.7 vs 94.2, −0.5pp). This run is a **sub-band split** of that
same population, which is where the new information is: the earlier "0.90–1.01 flat" cell is
**two cells with opposite signs**, and the earlier ceiling card
(`profit-entry-ceiling-censored-pool`, which measured only >= 0.85) never saw the 0.80–0.85
bucket that the C-200 cap refuses: it is the worst sub-band at **−6.5pp / −5.2pp on bets**.

## C. Concentration — no cell is a tail, and the one positive cell is asymmetric

Per-bet pnl/$1 (`marketId|outcome`): median/mean/ex-top-10-sum
0.80–0.85 **+0.1650 / −0.0517 / −9.07** · 0.85–0.90 **+0.1200 / −0.0211 / −5.69** ·
0.90–0.95 **+0.0750 / −0.0200 / −6.16** · 0.95–1.01 **+0.0312 / +0.0288 / +3.11**.

The median bet is positive in every bucket and the mean is negative in three — a textbook
"many small wins, a few full losses" shape. In 0.95–1.01 all 125 bets won at a mean price of
97.1%: +2.9pp looks positive but at fair odds 125/125 happens **2.5%** of the time, and **one
loss costs −97.1% of stake** (33 wins to cover it). That is the already-decided class the
ceiling card already flagged as having no fee-adjusted value; the book's own gate for it
(`training-exclude-already-decided-rows`) is still awaiting approval.

## Verdict

1. The R2 favourite-band lead **does not survive the larger population**. The acted cell is 36
   legs from a 3-week burst in Nov; the 1,994 candidates the caps refuse, held to settlement,
   lose in every sub-band except the near-certainty 0.95+ class — and that class is a
   +2.5pp-with-a-97x-tail trade, not a lead.
2. The card's "calendar-bound" status is **corrected to not-accruing**: 1 acted leg in the last
   4 weeks, ETA ~8.8 years at that rate.
3. **No rule change is proposed.** Keep both caps. Recommendation raised on the approvals page
   (lane R): close the card as measured, or keep watching it with no cap change.

## Decision recorded (2027-01-01)

Approvals inbox `apr-profit-favourite-band-taker-read`, **option a — CLOSE the card as measured,
keep both caps** (clicked 2027-01-01T19:25Z; kanban `t_f9fcc397`).

- Card `profit-favourite-band-taker-read`: column `Backlog` → `Done`, tag `closed-2027-01-01`,
  closure block appended to the note. Verified through `approvals-intake.py`'s own classifier:
  `closure_evidence(card)` printed `''` → `tag:closed-2027-01-01`, so the card is no longer queued.
- **Both caps unchanged** — `c200MaxEntryPrice` 0.80 (v47), `standardMaxEntryPrice` 0.85 (v44),
  `maxEntryPrice` 0.88. No RuleSet write, no prisma write, no rule, size, threshold, gate,
  settlement or ledger row touched. The read's artifact (`data/favourite-band-accrual.json`) has no
  live reader.
- Reopen trigger stays as written below.

## Refutation of this read

A **forward** act of >= 20 new favourite-band legs (post-2027-01-01, v84+) clearing their own
cost-weighted break-even at the ask would reopen it; or a cap change that re-admits the band and
a >= 100-bet forward cohort in 0.80–0.85 that turns positive net of the venue fee.

## Rollback

`git revert <this commit>` (new instrument + artifact + draft + roadmap notes). Nothing else
reads the artifact; no rule, size, threshold, gate, settlement or ledger row was touched. The
closure edit is a separate text-only commit (`data/roadmap.json` card fields + this decision
section).
