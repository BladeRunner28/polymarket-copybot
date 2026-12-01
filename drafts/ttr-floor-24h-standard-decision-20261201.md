# The approved 2 → 24h TTR floor: its own kill-switch is already true, and the gate reaches nothing

**2026-12-01 · Lane A PROPOSAL · approvals `apr-profit-floor-ttr-24h-standard` · card `profit-floor-ttr-24h-standard` · kanban `t_253adab8`**

**Status: NOTHING APPLIED.** No `apply-vNN` run, no `prisma/dev.db` write, no RuleSet change,
DB opened `mode=ro`. Live floor is still `minTimeToResolutionHours = 2` in RuleSet **v74**. The
apply step is the operator's, and this document's recommendation is **not to run it**.

New instrument: `scripts/ttr-floor-residual-read.py` (read-only, committed with this write-up).
Every figure below comes from it or from `scripts/ttr-floor-reach-probe.ts`.

---

## 0. Verdict first

**Do not flip the floor. Close the card as REFUTED.** Three independent reasons, any one of
which is sufficient:

1. **The gate reaches nothing.** Raising `minTimeToResolutionHours` 2 → 24 moves **0 of 22,464**
   scorer grid cases and **0 of 730** settled band legs. The short-TTR lane rescue clears the
   exact skip the floor would add, for every leg in the lane window `[2, 72]h` — which is the
   whole band.
2. **On the population it *could* reach, its own refutation bar is already met.** The residual
   (the 691 band legs RuleSet v74 does not already skip) returns **+3.49%**, against a
   pre-registered refutation of ">= +3% on >= 150 blocked legs". That is +3.49% at n=691.
3. **The loss the rule was approved to remove is already removed — by a different field.** The
   only cell in the band whose market-clustered CI excludes zero is the C-200 main-path
   `$100` clip that RuleSet **v74** (applied 2026-11-30) now skips: 39 legs, −$1,444.72,
   −37.04%, CI [−52.2, −21.5]. Take those 39 legs out and the remaining band is *positive*.

The card's expected numbers — book **+27.43 → +30.99 $/1k-capital-day**, implied capital
**$182k → $161k** — are realized as **$0.00**, because the change they price is a block that
cannot happen. The card's own revert path, "flip now … revert if the band reaches >= +3% at
n=150", has its kill-switch **already satisfied at the moment of the flip** (§5).

---

## 1. What changed between the approval and today

| date | event | effect on this card |
|---|---|---|
| 2026-10-23 | Card APPROVED (source: `profit-recs`, commit `656017b`) | shadow to run, then flip unless band >= +3% |
| 2026-10-23 | The 14-day clause retired, replaced by **n-driven** trigger (commit `8b58687`, option A) | 4.29 band openings/day made day-14 unmeetable (~60 legs) |
| 2026-11-23 | Kanban `t_90f4309a` corrected the basis STANDARD → all lanes and measured **reach = 0** | trigger reads FLIP, but the lever is inert |
| 2026-11-30 | **RuleSet v74** applied: `mainPathShortTtrSkipClipUsd` 0 → 60 | the band's losing cell stopped being admitted |
| 2026-12-01 | TTR-floor decision stranded by the old approvals path, re-surfaced by `1e78005d`, clicked approved | this proposal |

The v74 apply is the change the card's founding measurement no longer describes. On the day the
card was approved, the `$100` short-tenor clips were in the book and losing; they are not in it now.

## 2. Reach — the gate is inert (re-measured at v74, not quoted from v73)

`minTimeToResolutionHours` is one hard skip at `src/lib/scoring/trade.ts:124`. The short-TTR lane
rescue at `trade.ts:268-272` clears a `resolves in … < min …h` skip whenever the leg is
`laneEligible`: `ttr ∈ [shortTtrMinHours, shortTtrMaxHours]`, adverse drift ≤ `shortTtrMaxDrift`,
and `copyScore ≥ shortTtrMinCopyScore`. Live v74: window **[2, 72]h**, score bar **35**, drift
**0.05**. The entire 2-24h band is inside it.

| check | result |
|---|---|
| `npx tsx scripts/ttr-floor-reach-probe.ts` (v74) | **0 of 22,464** grid cases change |
| control A — lane disabled | 75 reached *(probe can fail)* |
| control B — lane window 2-12h | 15 reached, all at ttr 23.9h |
| control C — lane score bar 999 | 1,115 reached |
| settled band legs the rescue would not clear | **0 of 730** |

Read control C carefully, because it is the only way this gate ever bites: with the rescue's score
bar at 999 the floor reaches 1,115 grid cases. The gate is not harmless in principle — it is
harmless *while the lane window covers the band*. That matters for §7.

## 3. The band today, and where its loss actually sits

Forward window (the shadow's own clock: settled, `openedAt ≥ 2026-10-23`, 39.6 days, `isDemo=0`,
deduped to one leg per `bot|wallet|market|outcome`, **886 settled legs**, TTR re-based onto the
entry instant, cost basis = `simulatedPositionSize`):

| cell | legs | notional | PnL | ROI | market-clustered CI |
|---|---:|---:|---:|---:|---:|
| **2-24h band (all)** | **730** | **$12,152.68** | **−$1,156.88** | **−9.52%** | **[−20.1, +3.2]** |
| — short-TTR lane | 478 | $5,586.13 | +$433.01 | +7.75% | [−7.2, +27.4] |
| — main, clip <$15 | 139 | $1,206.85 | −$106.96 | −8.86% | [−29.7, +13.7] |
| — main, clip $15-30 | 70 | $1,259.70 | −$228.49 | −18.14% | [−39.0, +3.2] |
| — main, clip $30-60 | 4 | $200.00 | +$190.28 | +95.14% | n too small |
| — **main, clip ≥$60** | **39** | **$3,900.00** | **−$1,444.72** | **−37.04%** | **[−52.2, −21.5]** |
| kept ≥24h | 156 | $4,379.40 | +$591.25 | +13.50% | [−12.5, +50.3] |

Two things to notice:

- The band as a whole is **−9.52%** with a CI that **spans zero**. The one cell that separates is
  the `$100` clip: **−37.04%, CI [−52.2, −21.5]**, and it is not a tail — ex-top-5 it is
  **−$1,491.66 / −43.87%, CI [−61.3, −26.2]**. That cell is now skipped by v74.
- The band is **82.4% of settled legs and 73.5% of settled notional** in this window. The founding
  measurement's "38% of legs / 40% of finished notional" described a book where the short-TTR lane
  did not yet route most flow into [2, 72]h. **Quote the share from the current window, not from
  the founding read.**

## 4. What the floor would be blocking if it could bind — and the refutation ledger

Apply v74's predicate (`BANKROLL_200` main path, final booked clip ≥ $60, ttr < 24h) in hindsight
to the band:

| arm | legs | notional | PnL | ROI | CI |
|---|---:|---:|---:|---:|---:|
| **v74 class — already skipped** | 39 | $3,900.00 | −$1,444.72 | −37.04% | [−52.2, −21.5] |
| v74 class, ex-top-5 | 34 | $3,400.00 | −$1,491.66 | −43.87% | [−61.3, −26.2] |
| **residual — still admitted** | **691** | **$8,252.68** | **+$287.84** | **+3.49%** | **[−9.8, +18.1]** |
| residual, ex-top-5 | 686 | $8,122.68 | −$725.56 | −8.93% | [−16.2, −0.9] |
| residual, ex-top-10 | 681 | $8,037.69 | −$1,058.74 | −13.17% | [−19.6, −6.5] |
| residual — short-TTR lane | 478 | $5,586.13 | +$433.01 | +7.75% | [−7.2, +27.4] |
| residual — main funnel | 213 | $2,666.55 | −$145.17 | −5.44% | [−28.2, +22.9] |

**Both reads must travel together, and they point opposite ways.** The plain residual is **+3.49%**,
which *meets the card's own refutation threshold* (≥ +3% at n ≥ 150) — that is the number the
pre-registered rule is evaluated on. But **ex-top-10 the residual is −13.17%, CI [−19.6, −6.5]**:
the positive mean is ten legs. So the honest finding is not "the band is now profitable" — it is
**"the band can no longer be shown to lose, and it cannot be shown to win either."** Nobody should
read +3.49% as a green light to size the band up.

Payoff asymmetry on the residual (the check that keeps a thin mean honest): win rate 21.1%, mean win
$18.81, mean loss −$4.51, breakeven hit rate = average entry **0.413**, geometric mean per leg
−100% with 29.2% of carried legs at full loss. That is a cheap-longshot cohort paying for its
winners out of the losers — not a margin to lean on.

**The card's three refutation clauses, all evaluated** (two were still listed as "not yet
evaluable" in `data/ttr-floor-shadow.json`):

| clause | text | reading today | fires? |
|---|---|---|---|
| (a) | shadow ≥ +3% on ≥150 blocked legs | reachable population: **691 legs, +3.49%** (full band: 730 legs, −9.52%) | **YES** on the reachable population |
| (b) | flat 0.6-1.0 cells widen to ≥ +10% on 150 forward legs | **329 legs, +0.51%** | no |
| (c) | 3-7d ex-top-10 < 0% on a 60d read | 42 legs +81.78%; **ex-top-10 (n=32) −10.61%** | **yes, weakly** (n=32) |

## 5. The card's own revert path cannot be executed

The card records option **(B)** as the fallback: *"flip now on the historical 3,396-leg read with a
forward kill-switch — revert if the band reaches ≥ +3% at n=150."* The reachable band reads
**+3.49% at n=691**. The kill-switch is satisfied before the rule exists. Executing B would mean
flipping a rule and reverting it in the same breath — while the flip itself changes nothing to
revert (§2), so the "flip now, bank $1,303 all-time / $1,528 over 90d" branch banks **$0.00**.

## 6. Calibration — the instrument reproduces the founding study

The founding study was STANDARD-only, all-time, on the **pre-2026-11-23 undeduped** basis. Re-run
as-of the approval date so later settlements cannot drift it:

| arm | legs | notional | PnL | ROI | CI |
|---|---:|---:|---:|---:|---:|
| as-of 2026-10-23, undeduped, STANDARD | **3,400** | $42,144.60 | −$4,723.99 | **−11.21%** | [−20.1, −1.4] |
| today's book, deduped, STANDARD | 1,548 | $19,326.46 | −$1,067.66 | −5.52% | [−11.9, +1.3] |
| founding study (card text) | 3,396 | — | — | −13.0% | [−21.8, −4.0] |

Population reproduces to **4 legs (0.1%)**; ROI agrees in sign and CI direction but sits
**1.7pp better** (−11.21% vs −12.95%). That gap is post-study booking, not a different
measurement: the 2026-11-11 ledger price-side repair and the outcome backfills re-based entries
and labels on rows the study read first. **So quote the study's −13.0% as history with that
caveat, never as today's number.** All-time across both lanes today the band is 3,188 legs /
**+1.05%, CI [−8.1, +11.4]**, and its all-time residual is **+3.32%, CI [−3.7, +10.2]** — the same
shape as the forward window, from an independent cut.

## 7. If you flip anyway — three consequences, in order of how much they cost you later

1. **A latent bind.** The floor is inert *only while the lane window covers the band*. The day a
   card moves `shortTtrMaxHours` below 24 — a change that has been proposed twice — the floor
   becomes live and blocks 2-24h legs that nobody re-measured, under an approval written when the
   losing cell was still in the book. Control C (score bar 999 → 1,115 reached) is that future.
2. **A rules record that lies.** The RuleSet would read "resolves in <24h → skip" while the rescue
   clears it. The next session that greps the live ruleset concludes the band is closed and stops
   measuring it — the exact failure the reach probe was committed to prevent.
3. **Zero realized PnL.** §0.3: the delta is $0.00, not +$1,303.

## 8. Options (recommended first)

| | option | realized delta | cost / collateral | verdict |
|---|---|---|---|---|
| **A** | **Do not flip. Close the card as REFUTED** (reach 0 + refutation (a) met) | **$0.00** | none | **recommended** |
| B | Flip the floor 2 → 24 anyway | $0.00 | §7 latent bind + misleading record | not recommended |
| C | If the intent is to *stop* the band: move `shortTtrMaxHours` 72 → 24 | negative — it removes the arm carrying the band | measured collateral: 41 lane legs at 24-72h, **−$30.21 (−7.27%, CI [−25.6, +16.7])**, a wash; and it kills the +7.75% lane channel | not justified — would need its own pre-registered card |
| D | Size the residual main path instead | — | `$15-30` tier is −18.14% at n=70, CI [−39.0, +3.2]: **not separable** | not a card today |

**Nothing is justified today,** and that is the finding: the one cell that separated was already
removed by v74, and what remains cannot be distinguished from zero. The measurement that would
unlock a new card is named above (D's tier reaching ~150 legs, or a binding lane-window change
whose own pre-registration prices the block).

## 9. Overridable flags (one line each — each carries the number that changes)

- **`RECOMMENDATION: DO NOT FLIP; close as REFUTED.`** The number that changes: book
  `+27.43 → +30.99 $/1k-capital-day` becomes `+27.43 → +27.43`; implied capital for $5k/day stays
  **$182k**, not $161k. If you override to flip, revert is one field (`minTimeToResolutionHours = 2`)
  and the realized delta is still $0.00 — nothing to observe either way.
- **`The band's loss is v74's, not the floor's.`** Number: −$1,444.72 of a −$1,156.88 band on 39
  legs (CI [−52.2, −21.5], ex-top-5 −43.87%). If you want that class widened or narrowed, the
  field is `mainPathShortTtrSkipClipUsd`, and its own falsifier (25 would-block rows in
  `data/mainpath-ttr-block-shadow.jsonl`) is still empty at 1.5 days — expected first row
  ~2026-12-14 at 0.6 qualifying legs/day. That is not a defect and it is not evidence yet.
- **`The residual is +3.49% but ex-top-10 −13.17%.`** Number: 10 legs carry the sign. If a future
  read shows the residual above +3% **ex-top-10**, that is a band worth its own card; today it is
  not.

## 10. What this document does NOT do

- It does not change the floor, the lane window, the v74 clip, or any RuleSet value.
- It does not write `prisma/dev.db` (read-only connection, `mode=ro`), does not run `apply-vNN`,
  and does not merge to main.
- It does not re-open the shadow's decision basis: `data/ttr-floor-shadow.json` still carries
  `verdict = FLIP`, which remains true of the *unreachable* band. The new arm is
  `reach.reachable_band_legs = 0`, and this read adds the residual that the artifact does not carry.

## 11. Reproduce

```bash
python3 scripts/ttr-floor-residual-read.py            # human read, sections A-I
python3 scripts/ttr-floor-residual-read.py --json     # machine-readable
npx tsx scripts/ttr-floor-reach-probe.ts              # the counterfactual itself, controls armed
```

Both are read-only. The probe loads the ACTIVE RuleSet through the same
`scoreTrade(..., rules)` call the scoring loop makes, so its verdict follows the live ruleset
rather than a constant.

## 12. Provenance

- approvals: `apr-profit-floor-ttr-24h-standard` (lane A, source `roadmap:profit-floor-ttr-24h-standard`)
- proposal: commit `656017b` (`scripts/profit-velocity.py`); option A adopted `8b58687`
- basis correction + reach measurement: `t_90f4309a`, `drafts/ttr-floor-all-lane-basis-20261123.md`
- v74 apply: `mainPathShortTtrSkipClipUsd` 0 → 60, 2026-11-30T14:17:45Z, card
  `profit-mainpath-short-tenor-block` / `drafts/profit-mainpath-short-tenor-block-20261129.md`
- this read: `scripts/ttr-floor-residual-read.py` (committed with this file)
