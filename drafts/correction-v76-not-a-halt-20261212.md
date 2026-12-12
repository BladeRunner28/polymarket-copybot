# Correction: v76 does not halt the Kelly main path — it re-sizes it

**Date:** 2026-12-12 · **Source of the error:** my own commit `d4fdfd06` and the profit-recs framing it inherited
**Status:** the RuleSet change is correct and stays applied; the DESCRIPTION of what it does was wrong

---

## The correction

Commit `d4fdfd06` says it "HALT[s] the C-200 Kelly main path." It does not. `scripts/score-trades.ts:927`
states the semantics in its own comment:

```ts
// Short-TTR lane keeps its fixed size (channel design); STANDARD
// keeps legacy sizing; kellyEnabled=0 → legacy path untouched.
```

and the guard is a sizing branch, not an admission gate:

```ts
const isKellyCandidate =
  botId === "BANKROLL_200" && result.lane !== "short_ttr" && rules.kellyEnabled === 1;
if (isKellyCandidate && premiumCalibration) { /* Kelly sizes the leg */ }
```

With `kellyEnabled = 0` the `if` is false, so the leg falls through to **legacy sizing** and still opens.
Nothing is blocked. A Kelly *skip* would block (`continue`), but disabling Kelly is not a skip — it is a
re-size.

**What v76 actually does to the main path:** it removes the amplifier. Sub-0.20 main-path legs still book
at the legacy equivalent (`17.99 × 3.5` longshot factor, clamped), i.e. roughly $20 rather than the
$25–$100 the Kelly floor was producing. The band that carries 86.1% of the loss **keeps trading.**

## Consequence for the numbers I quoted

- I described the v76 change as worth **~$5.6/day realised**. That figure assumed blocked legs. Under
  legacy fallback the correct treatment is a **re-sizer**, and the two internal estimates in
  `drafts/kelly-path-forensics-20261212.md` diverge by 21× precisely because one treated the halt as a
  blocker (§4, +$28.06) and the other as a re-sizer (§7, +$595.99). Code settles it: **§7's treatment is
  correct and §4's +$28.06 must be withdrawn.**
- The forensics report's own §7 caveat was already right and I did not give it enough weight: "It removes
  the amplifier but not the admission: sub-0.20 main legs still book at $20 … 85% of v76's residual
  −$190.59 is still that band."

## What this means for the open asks

`rec-faed4a541a48` (refuse C-200 main-path entry below **0.20**) is now the load-bearing change, not a
refinement of v76. v76 alone leaves the losing band trading at ~$20 a leg; the 0.20 floor is what stops
it. Expected book: **−$458.01 as booked → +$137.98 under v76 → +$302.85 with v76 + the 0.20 floor.**

`rec-b3813a652181` (the `Math.max` → `Math.min` fix at `src/lib/paper.ts:161`) is the same defect seen
from the sizing side, and either one alone removes most of it.

## Process lesson

I applied v76 on the strength of a *click* plus a headline PnL figure, and wrote a commit message
describing behaviour I had not read the code for. The phrase "HALT the Kelly main path" came from the
recommendation's title, not from the source. The check that would have caught it is one grep for
`kellyEnabled` in the scoring path — 30 seconds — and it is now the standing rule for any Lane A write:
**before describing what a rule change does, read the branch it actually controls.**

The audit that found this was same-model (deepseek auditing deepseek), which is worth noting: it still
caught a 21× internal inconsistency and a false behavioural claim. Independence helps, but re-running the
arithmetic does most of the work.
