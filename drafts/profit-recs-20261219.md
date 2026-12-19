# The +$1,528 MLS settlement is a July-vintage stack the rules no longer allow — and its class has been dead since September

http://192.168.1.10:3013/drafts/profit-recs-20261219

**Date:** 2026-12-19 07:40 CST · **RuleSet in force:** v78 (`shortTtrPremiumBandFactor` 4 since 12-17; the 0.40–0.60 relax and the 0.20 main-path floor are v77; `c200MaxTimeToResolutionHours` 168; `maxMarketLegsPerMarketId` 2)
**Instrument (committed with this file):** `scripts/profit-20261219.py` — read-only, **21/21 self-checks PASS**
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk (never × entryPrice). Level = one deduped bet (first leg per bot|wallet|market|outcome by `openedAt`); **§F is RAW legs (not deduped)** because a stack read must keep 25 legs 25 legs. CIs = market-clustered bootstrap (2,000 draws, seed 7; seeds 1–20 in §B). `hit%` = EXIT sign (`realizedPnl > 0`); OUTCOME basis labelled wherever used. Clock = entry vintage (`openedAt`).

---

## 0. The one number

**STANDARD settled +$1,528.37 today on 25 legs of ONE market, one wallet, bought 16 July – 12 August at a 0.142 average, held 129–155 days. It is 15.6% of STANDARD's lifetime realized P&L and it is worth exactly zero as evidence about tomorrow: the class it belongs to went from +36.3% (July entry vintages) to −62.2% (December), and the rule set stopped being able to build it on 2026-09-17.**

| STANDARD `will-` entry vintage (raw legs) | n | cost | P&L | ROI |
|---|---|---|---|---|
| 2026-07 | 3,442 | $34,383.00 | +$12,473.23 | **+36.3%** |
| 2026-08 | 882 | $10,501.60 | +$1,221.79 | +11.6% |
| 2026-09 | 127 | $2,286.00 | +$66.03 | +2.9% |
| 2026-10 | 6 | $102.78 | −$14.64 | −14.2% |
| 2026-11 | 20 | $305.12 | −$126.12 | −41.3% |
| 2026-12 | 3 | $56.00 | −$34.82 | **−62.2%** |

**Nothing else moved the needle the other way.** The post-v77 C-200 filled book is 53 legs / $274.82 / **+$68.26 (+24.8%, CI [−27.6, +91.9])** — and ex its single best leg (`dota2-cok-z10` @0.193, +$83.46) it is **−$15.20 (−5.5%)**. Since v68 (the live era) the C-200 filled book is **−17.8% on 299 legs, CI [−43.8, +16.7]**, outcome excess **−0.48pp CI [−5.64, +4.86]**.

---

## 1. What changed in 24 h

| item | 12-18 read | today (12-19) | delta |
|---|---|---|---|
| short-TTR C-200 0.40–0.60 (filled) | n=83, +5.5%, CI [−17.8,+29.5], ex5 −5.2% | **n=84, +8.4%, CI [−15.5,+33.4], ex5 −3.7%** | 1 leg: `dota2-lynx-z10-2026-12-18-game1` @0.541, +$4.23 |
| short-TTR C-200 0.60–0.80 (filled) | n=104, +1.0%, CI [−12.6,+14.5], ex5 −2.7% | **n=104, +1.0%, CI [−12.6,+14.5], ex5 −2.7%** | 0 legs (v78's 2nd contact resolved **unfilled**, $0.00) |
| v77 relax cohort (settled-filled) | n=15, −$10.80, −21.5% | **n=20, −$1.46, −2.3%**, CI [−45.4,+44.5], 3.37 filled/d | 5 legs, +$9.34 (all $2.25–$4.99 clips) |
| post-v77 C-200 filled book | 44 legs, +$58.95, +24.5% | **53 legs, +$68.26, +24.8%** | 9 legs |
| v78 revert bar | 1 / 100 filled legs | **1 / 100** (−$19.85) | bar at 0.84 filled/d → **~2027-04-15** |
| trailing 7 settled days (filled) | −$9.98 | **+$18.45** | 1.1% of the $1,750 rung |

Both watch cells still have **0/20 positive-seed CI lows** (0.40–0.60: −17.5…−14.6; 0.60–0.80: −13.9…−12.3). The v77 cohort's own ROI arm (n ≥ 25) is **5 legs away at 3.37 filled/d = ~1.5 days (~12-20/12-21)**; at today's −2.3% it is above the −10% stop.

---

## 2. The payout is a warning, not a licence

Three facts from §F, all measured today:

1. **Unreachable by construction.** The stack was opened before v55 (2026-09-17), which set `maxMarketLegsPerMarketId = 2`. Long-dated legs (hold ≥ 30 d) opened **after v55: n = 11 / $189.00 / +$34.27; after v68: n = 2 / $27.00 / −$27.00.** The C-200 lane additionally skips ttr ≥ 168 h since v75. The class the payout belongs to cannot be re-built today, in either lane.
2. **Dead before it was closed.** Long-dated holds by entry month: Jul 845 legs (STANDARD 830 / $7,862.60 / +$2,070.55), Aug 540 ($6,498.20 / +$104.28), Sep 33 ($594.00 / +$6.40), **Oct 0, Nov 2 ($27.00 / −$27.00), Dec 0**. The decay curve above and the extinction are the same story: the edge left months before the rules did.
3. **It moves no C-200 surface.** The ladder's advance sum reads `botId: "BANKROLL_200"` (`src/app/page.tsx:355`), and the exposure cap is `effectiveExposureCap(rules.maxGrossExposureUsd, basisNetWorth, c200Principal)` (`scripts/score-trades.ts:227`) where `basisNetWorth` is C-200's. §F2 asserts both from the source text. STANDARD cash rises by the payout; the ladder does not move a dollar.

**So: do not read a +$1,528 day as "the ladder is working".** The C-200 lane's trailing 7 settled days on the filled basis are **+$18.45 vs $1,750** (1.1%).

What is still open from the same vintage: **245 STANDARD legs opened ≥ 60 days ago, $2,562.20 cost, MTM −$390.41** (opened 2026-07-15…10-02; top: Barcelona 63 legs / $640 / MTM +$353, `will-no-fed-rate-cuts` 32 legs / $348 / MTM −$340, Man Utd 27 legs / $259 / MTM −$258). They resolve monthly through 2027. They are the residual, not a book to size.

---

## 3. Correction: yesterday's fill-selection sign does not survive more labels

Yesterday's §E reported, on the v77 0.40–0.60 cohort, **filled −5.16pp vs unfilled +14.32pp** (15 vs 17 labelled) — "the fills are the losing half". With 3 more days of labels it flips (§E, OUTCOME basis, post-v77 deduped intents):

- 0.40–0.60 **filled +1.08pp** (n=22, 17 labelled) vs **unfilled +2.42pp** (n=35, 25 labelled)
- all post-v77 **filled +5.81pp** (n=56, 48 labelled, CI [−6.0,+17.2]) vs **unfilled −0.27pp** (n=50, 36 labelled, CI [−14.7,+14.5])

Neither is load-bearing (every CI spans zero) and yesterday flagged it as such, but the sign claim is withdrawn: **at n=48/36 the filled half is the better half.** Do not use "filled = adverse selection" as a premise for anything in the 0.40–0.80 tests.

---

## 4. Where the money is: every CI-negative cell is the dead $100 tier

Filled C-200, deduped: **473 legs / $6,529.94 / −$865.53 (−13.3%, CI [−39.4, +20.4])**; **ex the $100 tier: 450 legs / $4,229.94 / −$55.68 (−1.3%, CI [−21.8, +23.3])**. The tier is **23 legs / $2,300 / −$809.85 = 93.6% of the filled loss**; 2 opened in the last 30 days (both −$200, none since the 0.20 main-path floor).

The CI-negative verticals and families are that tier, not a live bleed — §G splits each with and without it:

| cell (post-v68, filled deduped) | all clips | clip < $90 (the live book) |
|---|---|---|
| dota2 | n=102, −40.5%, **CI [−66.3,−4.0]** | n=97, −10.2%, CI [−44.2,+25.9] |
| will- | n=26, −50.2%, **CI [−80.4,−3.4]** | n=19, +7.6%, CI [−77.5,+119.0] |
| esports | n=103, −40.7%, CI [−65.3,−5.3] | n=98, −10.7%, CI [−43.4,+26.7] |
| sports | n=128, +15.1%, CI [−40.2,+87.4] | n=123, +8.2%, CI [−32.8,+60.9] |
| question | n=44, −38.4%, CI [−66.1,+3.1] | n=37, +11.7%, CI [−44.6,+79.9] |
| **all post-v68 clip < $90** | — | **n=282, $3,185.44, −$49.73, −1.6%, CI [−25.9,+26.2]** |

One thin cell is CI-negative *after* the tier and worth naming without acting on: **cwbb (women's college basketball), 9 legs / 8 markets / $124.61 / −$66.81 / −53.6%, CI [−81.8, −2.7]** — the only sub-family that stays negative ex-tier. n=9, one month. Watch it; a block on 9 legs is not a proposal.

Era table (§C2) — the only era that reads positive is the 6-day post-v77 window, and its CI spans:
since v68 **−17.8%** (CI [−43.8,+16.7], excess −0.48pp); since v72 −16.6%; since v74 −20.5%; since v75 −11.7%; **since v77 +24.8%** (CI [−27.6,+91.9], excess **+5.81pp CI [−6.08,+17.92]**, n=48); since v78 −2.3% (n=16).

---

## 5. Sizing: the whole live experiment is a $10–$17/day swing on a $250/day rung

§H, post-v77 filled legs:

| cell | n | cost | $/leg | clip range | risk/day |
|---|---|---|---|---|---|
| 0.40–0.60 short-TTR (v77 relax) | 7 | $34.91 | $4.99 | $4.99 | — |
| whole v77 cohort (settled-filled) | 20 | $64.15 | $3.21 | $2.25–$4.99 (median $2.25) | **$10.82** |
| 0.60–0.80 short-TTR (v78 doubled) | 5 | $59.54 | $11.91 | $9.92–$19.85 | ~$16.7 at 0.84/d |
| all post-v77 filled | 53 | $274.82 | $5.19 | $2.25–$20.00 | $46.35 |

The v77 relax band is sized at $2.25–$4.99 a leg (median $2.25; the 0.40–0.60 dead-zone factor is 0.5): a KEEP verdict is worth **−$0.25/day** at today's realised point estimate, and even a +20% ROI verdict would be ~$2/day. **The binding constraint on the ladder is not which band factor is right — it is flow × clip: 8.94 filled legs/day at $5.19 = $46.35/day of risk.** The ladder's $1,750/week needs ~40× that.

Capital velocity (§I, filled deduped): short-TTR **+$0.166/cap-day** (353 legs, median hold 0.48 d) vs main **−$0.700** (120 legs, median 0.17 d); all −$0.252. The MLS stack earned **+$0.0414 per $1-capital-day** (36,906 capital-days) — the long-dated class is a worse use of capital-days than the short-TTR lane even in the vintage that won.

Cash / open: C-200 8 legs / $67.14 / MTM −$6.77 / cash $7,028.62 · STANDARD 267 legs / $2,901.68 / MTM −$398.45 / cash $7,122.25.

---

## 6. Verdict: no RuleSet change is justified today

Ranked by expected value, the answer is: **do nothing to the rules; the measurement is not there yet.** The two live tests are inside their pre-registered windows (v77 ROI arm at n≥25 in ~1.5 days; v78 at 1 of 100 filled legs), the only CI-negative cells are the dead $100 tier, the only positive era is 6 days old with a CI spanning zero, and the day's big number belongs to a class that cannot be traded.

**What would unlock a change — the named measurements:**
1. **v77 ROI arm, n ≥ 25 (≈12-20/12-21):** revert the 0.40–0.60 relax (band-only, `c200SkipBandRange` → `"0.4-0.6"`) if settled ROI < −10% at n ≥ 25; the 12-27 read then lands at ~n=43. (Pending: `rec-6d8f14a29276` drop the throughput arm, `rec-66af948ffd79` make the revert band-only.)
2. **v78 doubling, 2027-01-16 read** (pending `rec-e577522420cb`): revert 4 → 2 if n ≥ 20 and (ROI < +5% or excess < +3pp); 30-day arrival floor 30 → 12. Basis today: 30d all-intent excess **+7.30pp CI [+1.1,+13.07]** (n=204) — unrefuted, so do not pre-empt it.
3. **Esports unlock (12-16 bar):** filled esports n=139 < 150; the ≥0.20 slice is −5.3% (125 legs). Nothing to do until n=150.
4. **STANDARD reachable basis** (queued 12-13): 300 reachable legs before any STANDARD size change.

**No new ask raised today** — the four items above are already on the approvals page and a re-raise is a no-op by construction.

---

## 7. IF YOU WEREN'T HERE

I would touch no RuleSet: keep the 0.20 main-path floor, keep v78's $19.85 clip (its 30-day all-intent excess is still CI-positive at +7.30pp [+1.1,+13.07]), let the v77 ROI arm read at n=25 in ~1.5 days and the 12-27 read fire **band-only**, and read v78 on 2027-01-16. The one thing I would fix with my own hands is the instrument: stop opening the DB `immutable=1` (see below) — a review that can silently miss the newest settlements is how a "n=19" and an "n=20" become two different verdicts on the same pre-registered rule.

---

## Instrument notes (Lane B, committed with this file)

- **`mode=ro` not `immutable=1`** (`scripts/profit-20261219.py`, and one line in `scripts/profit-20261218.py`). An immutable SQLite connection ignores the `-wal` file and reads the last checkpoint. Measured at 2026-12-19 13:43 UTC on this DB: `mode=ro` read 13,826 settled legs, `mode=ro&immutable=1` read 13,823 — it missed 3 settlements including `dota2-yes-kalmy-2026-12-19-game2` (+$2.38), which is a v77-cohort leg (n=19 vs n=20, −6.2% vs −2.3%). The daily scripts 12-15…12-18 (and many other `profit-*.py`) used `immutable=1`; their day-of numbers can lag a checkpoint by a few settlements. `profit-20261218.py` re-runs **16/16 PASS** after the change; `profit-20261219.py` is **21/21 PASS**.
- **Dedupe vs raw:** the dedupe convention (first leg per bot|wallet|market|outcome) collapses the MLS stack to 1 leg / $12.40 / +$71.67. §F is therefore a RAW read and prints both the stack (25 legs) and the one other-wallet leg (0xcfff4295288e, px 0.8525, $11.20, −$0.48).
- **Label-basis census:** PASS (2 arms, 2 NAMED, 0 UNNAMED).

---

## Reproduction

```
python3 scripts/profit-20261219.py     # 21/21 self-checks PASS, read-only, mode=ro
python3 scripts/profit-20261218.py     # 16/16 PASS after the immutable->ro one-line repair
python3 scripts/label-basis-stdout-census.py   # PASS
```

Wrote: `drafts/profit-recs-20261219.md`, `scripts/profit-20261219.py`, `scripts/profit-20261218.py` (one line: `mode=ro&immutable=1` → `mode=ro`). Read: `prisma/dev.db` (mode=ro), RuleSet v55/68/72/74/75/77/78, `src/app/page.tsx` (ladder scope), `scripts/score-trades.ts` (cap scope), `data/approvals.json` (pending list). No RuleSet or approval-store row written.
