# The 40 MB/day budget is unreachable — but so is the 2 GiB ceiling, and raising the budget alone changes NOTHING

**Lane A decision proposal, card `repo-growth-budget-vs-irreducible-tape`. Nothing applied.**
Written 2026-11-29. Approved-for-proposal via `apr-repo-growth-budget-vs-irreducible-tape`.
No `apply-vNN` run, no `prisma/dev.db` write, no threshold changed, nothing merged from a branch.
Every figure below is re-derivable from two committed scripts (§7).

---

## 0. The finding the card did not have

The card says option (a) is *"accept — raise DEFAULT_DAILY_BUDGET_BYTES from 40 MB to ~50 MB so
the alarm stops firing on a cost the override already accepted"*. **Measured on the live verdict
function, that change does not stop the alarm and does not stop the nightly Discord message.**

The verdict has **two independent ALARM arms**, and `.git` is already 313.3 MiB past the ceiling:

| arm | test | state today |
|---|---|---|
| budget | `median > dailyBudget` | 59.1 > 40 → fires |
| ceiling | `daysToCeiling(current, median, ceiling) <= 90` | `.git` 2361.3 MiB ≥ 2048 MiB → returns **0 days** → fires **even on a zero-growth night** |

Run against the committed instrument, with its own `--budget-mb` / `--ceiling-mb` knobs:

```
--budget-mb 50                    → ALARM rc 1  ("ceiling ALREADY EXCEEDED …; median 59.1 is over the 50.0 budget")
--budget-mb 55                    → ALARM rc 1  (same, "over the 55.0 MB/day budget")
--budget-mb 50 --ceiling-mb 8192  → ALARM rc 1  ("median 59.1 MB/day is over the 50.0 MB/day budget")
```

Those three runs are today's window, which still reads 59.1. On the **projected 47.5** series — the
state the line will be in from 2026-12-03 — the same pairs read: `50 / 2048` → **ALARM, ceiling arm
only** (the line still prints, now blaming one thing instead of two); `50 / 8192` → **WARN** (still
prints, because 47.5 > 0.75 × 50); `64 / 8192` and `70 / 8192` → **OK** (silent). So raising 40 → 50
does not remove the nightly Discord message at any point on the timeline; it only shortens it. Two
further arithmetic facts, both from the same script:

* **Silence requires a budget ≥ median / 0.75 = 63.4 MB/day at the projected 47.5** — because
  `budgetVerdict()` WARNs above 75 % of the budget and `--quiet` prints WARN. A budget of 50,
  or of 60, can never be silent at this growth rate.
* **A 2 GiB ceiling is arithmetically unsatisfiable at this growth rate.** 2048 MiB ÷ 47.5 MB/day
  = **43 days of total headroom from an empty store**, against a 90-day alarm window. Measured on
  the night the instrument shipped (2026-10-31): `.git 1413.8 MiB, median 43.7 MB/day crosses the
  2048.0 MB ceiling in 15 days (alarm window 90)` — the policy was born already breached. Since
  then the line has printed **29 ALARM in 29 runs, 0 OK, 0 WARN**. It has never carried information.
  To be green with a 90-day window at 47.5 MB/day you need a ceiling above
  2361.3 + 90 × 47.5 = **6636 MiB**; the smallest power of two that clears it is **8192 MiB**.

That reframes the decision: the card asks which thing to give up (capture fidelity or the budget
number). The measured answer is that **capture fidelity buys nothing on this instrument** — even
cutting both tapes to zero leaves the line red — and the budget number alone buys nothing either.
The only combination that produces a green, *meaningful* line is (budget above the floor ÷ 0.75)
+ (a ceiling that a quarter-year of growth can fit inside).

## 1. Basis, so the numbers can be argued with

`npx tsx scripts/repo-growth-budget.ts --days 7` → `data/repo-growth-budget-read.json`.
Window = **7 complete UTC days 2026-11-22..28**, level = **blob**, clock = **commit dates**,
bytes = **on-disk object size** (`%(objectsize:disk)`, loose zlib / delta-packed) — the unit the
budget and the ceiling are actually paid in. `2026-11-29` is excluded as partial. Re-run today:

| | |
|---|---|
| window total | **413.3 MiB** |
| daily median / p90 / max | **59.1** / 71.1 / 71.1 MiB |
| `.git` on disk | **2361.3 MiB** (pack 2356.9, loose 2.2 MiB / 42 objects) |
| churn (path re-committed same day) | **0.00–0.07 MiB/day** → the "written once" claim is measured, not asserted |

Split by class and by the three named contributors (`scripts/repo-growth-policy-projection.ts`):

| contributor | MB / 7d | share | MB/day |
|---|---|---|---|
| `data/kalshi-tape/` | 166.1 | 40.2 % | **23.7** |
| `data/kalshi-1c-queue/` | 135.0 | 32.7 % | **19.3** |
| `data/kalshi-lip-programs.jsonl.gz` (excluded today by Lane B) | 81.3 | 19.7 % | **11.6** |
| everything else (511 paths) | 30.9 | 7.5 % | 4.4 |
| class `tape-kalshi` overall | 386.8 | **93.6 %** | 55.3 |

Projection once the excluded path stops being paid — **subtract 11.6 MB/night uniformly**
(labelled: the nightly blob size varies, so this is a projection, not a per-day measurement):

| date | 11-22 | 11-23 | 11-24 | 11-25 | 11-26 | 11-27 | 11-28 |
|---|---|---|---|---|---|---|---|
| observed | 60.6 | 61.1 | 55.4 | 56.8 | 59.1 | 49.3 | 71.1 |
| projected | 48.9 | 49.5 | 43.7 | 45.2 | 47.5 | 37.6 | 59.5 |

**Projected median 47.5 MB/day** (p90 59.5). That is 43.0 MB of the two Kalshi tapes + 4.4 MB of
everything else. The card's 47.5 reproduces exactly.

## 2. What the residual actually is (measured, not assumed)

The two tapes are hourly / daily gzipped files written once. The **duty cycle is not the 93 % the
capture card assumes** — it is measured per run in `data/kalshi-tape/coverage.jsonl`:

| day | runs | captured minutes | duty |
|---|---|---|---|
| 11-22 .. 11-28 | 80–87 / day | 1124–1222 / day | **78.1 %–84.9 %** |

85 runs × 14 min ≈ 1190 captured min/day against the 96 quarter-hour ticks a 93 % design needs —
11 ticks/day are being lost (lock-skip or overrun), so the tape already runs ~83 % duty, not 93 %.
Cost per captured minute, measured both ways: **0.0199 MB of .git** per captured minute (instrument)
and 0.0185 MB per captured minute of stored prints (`prints-*.gz`, 215.3 MB over 11-20..29) — i.e.
1 MB of repo buys **50 minutes of venue tape**. The 1c-queue buys the other trade: 672 captured
min/day (48 × 14-min windows, 46.7 % duty) at 24,700 poll cycles/day (1.5 s), ~48.7 MB written,
19.3 MB paid → **1 MB of repo buys 35 minutes of 1.5-second queue depth.**

## 3. Option set, priced on those numbers

### (a) Accept the cost — **but the constants are 70 and 8192, not 50 and 2048**

| | as carded | corrected |
|---|---|---|
| `DEFAULT_DAILY_BUDGET_BYTES` | 40 → 50 MiB | 40 → **70 MiB** |
| `DEFAULT_CEILING_BYTES` | unchanged 2048 MiB | 2048 → **8192 MiB** |
| nightly line | ALARM → **ALARM (ceiling only), then WARN — prints every night either way** | **silent** from the night the window reads 47.5 (2026-12-03) |

Verified through the live predicate: `budget 70 / ceiling 8192` on the projected series = **OK**.
Re-arm points of that pair, so it is a tripwire and not a mute button:

* **WARN** when the 7-day median exceeds **52.5 MB/day** (now 47.5 → a LIP-sized re-commit defect
  of +11.6 MB/day still trips it);
* **ALARM** when the median exceeds **70 MB/day** (+47 %);
* **WARN ceiling** when `.git` reaches **3915.6 MiB** — **32.7 nights** away at 47.5 MB/day;
  **ALARM** at 8 GiB in **123 days**.

Cost: zero capture risk, `.git` grows 47.5 MB/day ≈ 16.9 GiB/year. The nightly push is incremental
so its cost does not scale with repo size; the cost that does scale is a fresh clone / first fetch.
Honest limit of this option: because ALARM needs median > budget and silence needs budget ≥ 1.33 ×
median, **a single budget arm can only alarm on a new defect of +22.5 MB/day at the recommended
70 (+47 %), or +16.5 MB/day (+35 %) at the tightest silent budget of 64** — a LIP-sized re-commit
defect (+11.6 MB/day) lands as WARN, never ALARM. Fixing that is a separate, separable change (§4).

Ceiling choice is the part that deserves the operator's judgement, not mine:

| ceiling | nights to the wall at 47.5 MB/day | verdict after 12-03 |
|---|---|---|
| 2048 (today) | already 313.3 MiB past | ALARM forever (0-day projection, even at zero growth) |
| 4096 | 37 | ALARM (inside the 90-day window) |
| **8192** | **123** | **silent now, WARNs at 32.7 nights** |
| 20480 (≈ one year of the accepted capture) | 381 | silent now, WARNs ~9.6 months out |

### (b) Cut a capture cadence — priced, and it does not fix the instrument

| cut | saving | what it costs | silences the line? |
|---|---|---|---|
| `kalshi-tape`: 96 → 48 ticks/day at the same 14-min window (duty 83 % → 46.7 %) | **10.3 MB/day** | half the venue's minute-level print history, permanently; the venue's tape is only ~8 weeks deep, so it cannot be back-filled — exactly what the 2026-10-12 override bought | **No** |
| `kalshi-tape`: shrink the window rather than the tick count (15-min tick, 8.5-min window) | ~7.5 MB/day (enough to read 40.0) | 43 % of wall time missing, in 6.5-min holes every 15 min | **No** |
| `kalshi-1c-queue`: poll interval 1.5 s → 3.0 s | **9.7 MB/day** | queue-depth resolution halves for the only Kalshi cell that clears (+0.64 c/contract, `kalshi-maker-read-prereg`, still open). Measured `snap_age_ms` p90 1517 ms → ~3.0 s, still inside the reader's own 6.0 s bar, so the read stays adjudicable | **No** |
| both of the above | ~20 MB/day → 27.5 | half the tape and half the queue resolution | **No** |

Every row of this table converts *red and capturing* into **red and not capturing**. `.git` would
grow at 27.5 instead of 47.5 MB/day (7.1 GiB/year less), which is the only thing (b) buys.

### (c) Leave it — priced

Zero work, and the nightly Discord message keeps arriving 365 nights a year with the same two
sentences. It has already done so **29/29** times since the instrument shipped. A reminder that has
never once been green is not a reminder; it is a constant, and constants train the reader to skip
the line — which is how a real new defect gets missed. This is the weakest of the three on the
measurement, and it is the option I would take only if the answer to "which wall" is "I don't want
to decide a wall".

### (d) Shrink `.git` instead of moving the wall — does not work, state it so it stops coming back

The measured `data/`-only history rewrite upper bound is 615.1 MiB: `.git` → 1746.2 MiB, still
under a 2048 MiB ceiling, but at 47.5 MB/day the projection is **6.4 days**, so the ceiling arm
still fires the next night. A 2 GiB ceiling permits **3.4 MB/day** of growth even after that
rewrite. The rewrite is a force-push across every clone and it buys ~13 nights of headroom — it is
not a fix for the alarm, only for a `.git` size problem, and it stays parked where it is.

## 4. Recommendation — one pick, and one separable add-on

**Take (a) corrected: `DEFAULT_DAILY_BUDGET_BYTES = 70 MiB`, `DEFAULT_CEILING_BYTES = 8192 MiB`.
Keep the 93 %-design / ~83 %-measured capture exactly as it is.** Reasons, in the order the
measurements support them: (1) every cadence cut in (b) leaves the alarm red, so the only thing it
buys is bytes, and the bytes it buys are the one asset the operator ruled irreplaceable in writing;
(2) the 90-day window and the 2 GiB ceiling are internally inconsistent at this growth rate and no
capture policy can reconcile them; (3) a pair that goes quiet now and re-arms 33 nights out, then
123 nights out, is the only version of this alarm that can ever be green and therefore the only one
worth reading.

Explicit overridable flags — each is one line, each carries the number that changes:

1. **Ceiling**: 8192 MiB *(a wall you will hit in 4 months — a real budget, 123 nights)*, or
   20480 MiB *(≈ one year of accepted capture, 383 nights — quieter, bigger repo)*, or **2048
   unchanged** *(zero change, permanent red — this is option (c) with the budget left alone)*.
2. **Budget**: 70 MB/day *(silent at 47.5, WARN above 52.5, ALARM above 70)*, or **64 MB/day**
   *(the measured minimum that can be silent: 63.4 → tightest tripwire, WARN threshold 48, tripped
   by a +0.5 MB/day drift — expected to flap)*.
3. **Separable, recommended but not bundled**: add a **residual arm** — the same budget test applied
   to growth *outside* the two accepted tape classes (projected residual: 4.4 MB/day), e.g. an
   ALARM at 8 MB/day. That is the arm that catches a sub-LIP re-commit defect, which no single total
   budget can (see the ALARM limit in §3a). ~15 lines in `src/lib/repo-growth-budget.ts` + tests;
   `classifyTrackedPath()` already returns `tape-kalshi`, so the split exists. Say the word and I
   price it as its own card — it is a second published threshold and needs its own yes.

Nothing here is applied. `scripts/apply-vNN.ts` is untouched, `prisma/dev.db` untouched.

## 5. When this proposal is wrong (refutation, pre-registered)

* **The floor is wrong if** the 7-day median read on **2026-12-06 22:30** (window 11-29..12-05, the
  first fully post-exclusion window) is **≥ 52.5 MB/day**. Then the 47.5 floor is understated, the
  70 MB/day budget is a mute button, and the budget must be re-derived rather than raised again.
* **The ceiling choice is wrong if** the median lands above 47.5 by more than the tape's own volume
  growth: at 52.5 MB/day the 8192 wall is 111 nights out instead of 123; at 59 MB/day it is 99.
  Re-run §7 and re-read, do not re-argue.
* **The card's own refutation is mis-timed and cannot fire as written.** It says *"if the next three
  nightly runs show repo-growth-budget under 40 MB/day … this card is VOID"*. The verdict reads a
  **trailing 7-day median**, so the next three nights still carry 6, 5 and 4 pre-exclusion nights:

  | night | window | post-exclusion nights | median it can read |
  |---|---|---|---|
  | 11-29 (tonight) | 11-22..11-28 | 0/7 | 59.1 |
  | 11-30 | 11-23..11-29 | 1/7 | 56.8 |
  | 12-01 | 11-24..11-30 | 2/7 | 55.4 |
  | 12-02 | 11-25..12-01 | 3/7 | 49.3 |
  | 12-03 | 11-26..12-02 | 4/7 | 47.5 |
  | 12-06 | 11-29..12-05 | **7/7** | 47.5 (the first clean read) |

  The honest test is the **2026-12-06** row (§5 bullet 1), not "the next three nights".

## 6. What is NOT in this proposal

* Not untracking or rotating either tape — Lane B measured rotation of the named shadow tapes at
  1.4 MB/day (0.2 %) and correctly declined it; nothing about the two Kalshi tapes can be repaired
  into compliance.
* Not a `filter-repo` rewrite, LFS migration, or a second data repo (option (d), §3).
* Not the `.git` gc — already done today (`-159.3 MiB`, Lane B, no rewrite).
* Not the 1c-queue `state.json` dedupe ledger (0.6 MB/day) — a lost copy duplicates rows into the
  tape, a worse trade than 1 % of the budget.

## 7. Reproduce every number above

```bash
npx tsx scripts/repo-growth-budget.ts --days 7            # §1 window, classes, contributors
npx tsx scripts/repo-growth-policy-projection.ts          # §0/§2/§3/§5 tables, the truth table
npx tsx scripts/repo-growth-budget.ts --days 7 --quiet --budget-mb 50                    # §0 line 1
npx tsx scripts/repo-growth-budget.ts --days 7 --quiet --budget-mb 50 --ceiling-mb 8192  # §0 line 3
python3 - <<'PY'   # §2 duty cycle: measured captured minutes per day
import json,collections
c=collections.defaultdict(float)
for l in open('data/kalshi-tape/coverage.jsonl'):
    r=json.loads(l); c[str(r['run_started'])[:10]]+=float(r['window_captured_seconds'] or 0)
for d in sorted(c)[-8:]: print(d, round(c[d]/60,1),'min', round(100*c[d]/86400,1),'%')
PY
```

`scripts/repo-growth-policy-projection.ts` is new (this proposal). It imports `budgetVerdict()` and
`daysToCeiling()` from `src/lib/repo-growth-budget.ts` — the **live** predicate, not a
re-implementation — so the truth table cannot drift from what the cron actually runs. It writes
nothing and exits 0.

**Revert / rollback:** nothing to revert — no constant, no DB row, no rule was changed. The two
files this proposal adds are `drafts/repo-growth-budget-decision-20261129.md` and
`scripts/repo-growth-policy-projection.ts`; `git revert <this commit>` removes them and touches
nothing else. The apply itself (the two constants) is the operator's, one field each, revertible by
restoring `40 * 1024 * 1024` and `2 * 1024 ** 3`.
