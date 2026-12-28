# C-200 forward fee-class read — rec-8797e0aa11f8, interim (bar 39/100 filled legs)

Run: backlog worker, 2026-12-28 09:xx CST. Item: approved inbox rec `rec-8797e0aa11f8`
(approved 2026-12-23T23:19:03Z, lane R, read-only; the L366 half of `paper-ledger-fee-fidelity`).
Instrument: `scripts/c200-fee-class-forward.py` (`--selftest` 10/10, `--no-fetch`, incremental
venue-class cache). Artifact: `data/c200-fee-class-forward.json`.

## Basis

- population: `PaperTrade` isDemo=0, botId=`BANKROLL_200`, `fillStatus='filled'`, opened ≥
  2026-12-23T23:19:03Z (the rec's decidedAt — parsed from the ISO date and cross-checked against
  `data/approvals.json`), dedupe = first leg per (bot, wallet, market, outcome)
- level: one deduped filled leg · clock: `openedAt` (UTC)
- fee law: `fee = cost * rate * (1 - p)` (src/lib/fee.ts); cost = `simulatedPositionSize` (dollars)
- venue class: keyless gamma `/markets/slug/<slug>` → `feeType`, `feeSchedule.{rate,takerOnly,rebateRate,exponent}`

## Progress against the pre-registered bar

60 C-200 legs opened in the forward window (39 filled, 21 not filled), opened
2026-12-24 04:10 .. 2026-12-28 14:52 UTC. **Bar is 100 filled legs → NOT MET (39/100, 39%).**
Interim read only; the rec's decision rule cannot fire yet. Nothing proposed, nothing applied.

## The maker-class premise, corrected

The rec's part (b) asked "is the sidecar's modelled fill maker-class (`maker_credit() > 0`)".
That predicate is **true on 100% of fills by construction**: `rust-sidecar/src/main.rs:96`
returns 0.02 in mode `modelled` and 0.02×band_share (min share 0.028) in mode `measured` for
every price in [0,1) — minimum credit 0.000560. It cannot separate maker from taker. And the
sidecar is a paper shadow (source prints "MAKER Shadow Execution"): no order reaches the venue,
so a venue-side maker/taker verdict is unobservable by construction.

Falsifiable substitute used here: the venue's own published class. On all 39 forward slugs the
venue publishes `takerOnly=true` with `rebateRate` 0.15 (sports_fees_v3, 38 slugs) or 0.25
(culture_fees, 1) — i.e. the fee is charged to takers only, so a genuine resting maker pays 0.
Whether OUR fill is maker-class is the open decision on card `c200-maker-fill-assumption`
(awaiting-approval); this read does not reopen it.

## Venue rate vs the stamped proxy rate

| item | value |
|---|---|
| forward filled slugs with a published venue rate | 39/39 (0 errors) |
| feeType | sports_fees_v3 38, culture_fees 1 |
| published rate | 0.05 ×38, 0.01 ×1 |
| stamped `feeRate` | 0.05 ×38, NULL ×1 |
| agreement stamped vs venue | 38/38 = 100.0% |

So the fee RATE input is already right on this forward population — no fee-input change is
warranted by the venue-rate arm. Flagged: 1 open leg (`elon-musk-of-tweets-december-26-december-28-2026-40-64`,
culture_fees, venue rate 0.01) carries no fee stamp yet; a default 0.05 stamp when it settles
would be 5.0× the venue rate on a ~$5 leg.

## Three stampings on the 39-leg interim book

| stamping | n | notional | gross | fee | fee/notional | net | net ROI | median net | ex-top-10 |
|---|---|---|---|---|---|---|---|---|---|
| BOOKED (proxy taker) | 39 | 210.89 | -78.31 | 7.61 | 3.61% | -85.92 | -40.7% | -5.13 | -162.11 |
| VENUE_TAKER (venue rate) | 39 | 210.89 | -78.31 | 7.65 | 3.63% | -85.96 | -40.8% | -5.13 | -162.12 |
| MAKER_ZERO (entry fee 0) | 39 | 210.89 | -78.31 | 0.19 | 0.09% | -78.50 | -37.2% | -4.96 | -156.25 |

The forward book is negative on gross before any fee (gross -$78.31 on $210.89 = -37.1%): the
maker-zero stamping would recover $7.42 of fee on 39 legs but does not make the cohort
profitable, and n=39 is far below the bar and concentration-dominated (ex-top-10 -$156.25).
No edge claim, no ledger change, no rule/size/threshold/settlement/fee input touched.

## Next

The bar reaches ~100 filled legs around 2027-01-05 at the current ~8.7 filled legs/day. Re-run
`python3 scripts/c200-fee-class-forward.py` then (venue classes are cached; the run is keyless
and ~20 s). Rollback: delete the two new files (`scripts/c200-fee-class-forward.py`,
`data/c200-fee-class-forward.json`) and this draft.
