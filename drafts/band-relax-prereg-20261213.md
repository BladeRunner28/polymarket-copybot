# Pre-registration — the v77 C-200 band relax gets a forward exit test

**Date:** 2026-12-13 · **Author:** copybot-research-daily · **Status:** nothing applied
**Basis:** RuleSet v77, applied 2026-12-13 07:06:42 CST (commit `44a5edc2`) under the operator's
12-13 08:32Z approval of "this review job executes an approved Lane A item on its next run".

## What changed and what it is priced at

v77 sets two fields, both C-200-only:

| field | v76 | v77 | effect |
|---|---|---|---|
| `c200MainPathMinEntryPrice` | absent (0) | 0.20 | refuse C-200 main-path entries below 0.20 |
| `c200SkipBandRange` | `"0.4-0.6"` | `""` | C-200 stops hard-skipping the 0.40–0.60 band |

`standardSkipBandRange` stays `"0.4-0.6"` — STANDARD still skips the band (the fact sheet's own
skip histogram confirms it: `STANDARD: band skip (0.465 in 0.4-0.6) x76` in the last 24 h).

The 0.20 floor is the load-bearing half: the 25-leg Kelly cohort's loss sits 100 % in px<0.20
(8 legs, 0 wins, −$653.04 = 86.1 % of the loss on 69 % of the risk).

The relax is the half that can *dilute*: `c200SkipBandRange 0.4-0.6` was 46 % of all lane
refusals (701 block instances / 505 wmd over 30 d), and the population it admits measures
**−1.56 % ROI on n=553 lane legs, CI [−9.9 %, +6.5 %]** (includes zero, i.e. unpriced). The
stated purpose is throughput — +3.9 filled legs/day (3.93 → ~7.8), halving the wait for the
n≥300 filled lane legs any future size increase is gated on. Its own pricing says notional-weighted
lane ROI dilutes +18.7 % → ~+14.0 %. That is a trade worth making *if it is measured*; there is
no shadow for it (`ls data/ | grep band-relax` = empty).

## The read

**Hypothesis.** C-200 admits in 0.40–0.60 opened after 2026-12-13 13:06Z raise filled-leg
throughput to ≥ 6/day and settle no worse than −10 % notional-weighted ROI.

**Measurement.** Settled-clock read on `PaperTrade`, `isDemo=0`, `botId='BANKROLL_200'`,
`entryPrice BETWEEN 0.40 AND 0.60`, `openedAt >= 2026-12-13T13:06:00Z`, `ruleSetVersion >= 77`;
window to 2026-12-27 22:00 CST. Expected n ≈ 40–55 filled legs (3.9/day × 14 d at the change's own
rate). Throughput arm: `grep -c` filled legs/day from the monitor/score logs over the same window
against the 3.93/day baseline.

**Decision rule.**
- if filled legs/day ≥ 6 **and** settled notional-weighted ROI ≥ −10 % at n ≥ 25 → keep the relax;
- if settled ROI < −10 % at n ≥ 25 → revert `c200SkipBandRange` to `"0.4-0.6"`;
- if throughput < 5 filled legs/day by 12-27 → the relax did not deliver its own purpose → revert.

**Power.** At n≈50 the ROI arm resolves only a ~10 pp effect — it is a catastrophe stop, not a
verdict, and it must never be quoted as one. The throughput arm is a count and is well powered.

**Cost.** Read-only, zero risk.
**Reversibility.** `npx tsx scripts/apply-v77-mainpath-floor-band-relax.ts --revert --yes`
(one field back; no PaperTrade row is retro-edited).
