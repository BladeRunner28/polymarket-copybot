# Profit review — 2026-12-08

**Basis (identical every day):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not
notional); PnL = `realizedPnl`, status IN (`closed`,`resolved`) (TR-15 OR), `isDemo=0`; dedupe = first
leg per (bot|wallet|market|outcome); clock = entry vintage (`openedAt`); CI = market-clustered
bootstrap (2,000 draws, 95%). Lane = `short_ttr` iff the decision journal's `reasonsJson` carries
`Short-TTR lane` (every lane copy carries it; main-lane copies never do). Instrument committed with
this file: `scripts/profit-lane-filled-20261208.py` (read-only, `mode=ro`). Nothing applied.

Population after dedupe: **6,514 settled legs** (from 13,564 raw rows). C-200 = 2,673.

---

## 1. The finding: the band verdict was a clip-size verdict in disguise

Yesterday I reported the fill-verified 30-day band split as `<0.20 −23.0%` and concluded no
reallocation. That number is correct **for the population it measured**: 28 of the `<0.20` filled legs
were Kelly-path clips averaging **$90**. The same band, at the clips the live lane actually books
(**$20–40**), reads **+54% (n=22, +$238)**. The band was never the variable. The clip was.

Split every C-200 filled leg by clip size (`§CLIP`):

| clip bucket | n | risk | ROI | ex-top-1 | hit vs break-even |
|---|---|---|---|---|---|
| $0–20 | 328 | $2,699 | **−4.5%** | −$170 | 45.7% vs 45.0% (z=+0.25) |
| $20–40 | 32 | $640 | +37.8% | **−$26** | 15.6% vs 11.3% |
| $40–70 | 4 | $200 | −80.5% | −$150 | 0.0% vs 12.3% |
| $70+ | 23 | $2,300 | **−35.2%** | −$1,362 | 8.7% vs 13.7% |

The **$70+ class is 39% of the fill-verified risk and 95% of its loss (−$810 of −$850)**, and removing
its best leg makes it *worse* (−59%). It is not a tail artifact; it is the class. **Not one filled cell
in the book is positive without its single best leg** — including the long-shot lane cell (+$210 becomes
−$58). **v75's $25 cap already removed the only dimension that separates win from loss.** That is
the whole actionable content of today's read: the cap is right, and it must not be raised.

## 2. The lane is the book, and the book is one leg

Fill-verified, by lane (`§LANE`):

| cell | n | risk | gross | net of stamped fee | ex-top-1 | hit vs BE |
|---|---|---|---|---|---|---|
| short-TTR lane, all-time | 310 | $2,494 | **+$235 (+9.4%)** | +$155 (+6.2%) | **−$33** | 45.5% vs 43.8% (z=+0.58) |
| short-TTR lane, 30d | 132 | $1,509 | +$317 (+21.0%) | +$269 (+17.8%) | **+$49 (+3.2%)** | 46.2% vs 44.5% |
| Kelly main lane, all-time | 77 | $3,346 | **−$1,085 (−32.4%)** | −$1,238 (−37.0%) | −$1,637 | 20.8% vs 24.8% (z=−0.81) |
| Kelly main lane, 30d | 39 | $1,741 | −$590 (−33.9%) | −$668 (−38.4%) | −$1,142 | 20.5% vs 25.4% |

Three things follow, and only the first is comfortable:

- **The lane is 80% of fill-verified legs (310/387) and 100% of live flow** (21 of 23 opens on 12-07/08
  were lane copies at $9.92–$19.95). Thursday's "the book" is this lane.
- **The lane's profit is one leg.** Top leg `nba-atl-bos-2026-11-27-total-196.5` = +$268 = 114% of the
  all-time total; ex-top-3 is −$334. On the 30-day cohort the same leg is 85% of +$317. Ex-top-1 the
  cohort is **+3.2% gross, and the lane's stamped fee is 3.17% of risk — net of one leg and the fee the
  lane earns +$0.05%**. The live lane's expected contribution is zero, not 21%.
- **The Kelly path's admits are the losing cell,** but this is *historical and already fixed*: 28 of its
  77 filled legs are $70+ clips, which v75 capped at $25 on 12-03. The last 14 days book 12 filled
  main-lane legs at ~$27. I am not recommending a further cut on 39 legs (z=−0.7); the point is that the
  edge test did not select winners in the fill-verified class, so "only trade where q>price" is not a
  licence to scale the main path either.

Neither lane is distinguishable from zero (z = +0.58 / −0.81). The honest sentence is: **there is no
measured edge in this book, in either channel, on either side of the price range.**

## 3. What that costs, in the units of the ladder

Live flow is 22 C-200 legs / $256.55 per day. At the lane's *lifetime* gross rate (+9.4%) that is
**+$24/day**; net of the 3.2% fee, **+$16/day**. Ex one leg and net of fee it is **~$0/day**. The rung
is $250/day. So the entire live channel, priced at its own best-measured rate, is **6–10% of the rung** —
and the only way to close the gap is volume, which multiplies an edge the same instrument cannot
distinguish from zero at n=310.

Fill mix makes this worse, not better: **75–78% of lane intents never fill** (30d: 408 unfilled / 132
filled; 14d: 229/64). The 22% that fill are the entire measured book; the rest are the market telling us
our resting price was not there.

## 4. What is NOT supported, so it does not ride along

- **No lane size increase.** Not on +$317/30d: ex-top-1 that is +$49; ex-top-3 −$192.
- **No band reallocation.** <0.20 has the best per-dollar point estimate (+30.7%, n=35) *and* the
  worst confidence: 5 wins against 3.9 expected, and **−$58 (−8.4%) ex-top-1**. 0.20–0.40 is −1.6%
  lifetime (n=109), 0.60–0.80 +3.1% (n=89) — both ex-top-1 ≤0 once the single +$268 leg is removed. The dead-zone 0.40–0.60 cell that
  reads +19% is $1.27 per leg (n=77, $98 total risk): noise, not edge.
- **No exit change.** `profit-fast-stop-replay.py` (11-18) already priced the +5m stop at 16 searched
  cells, mid-trigger +$327 CI [−441,+898], halves +$499/+$150; and `profit-exit-forward.py` (12-07)
  reads +$777 for *holding* 40 resolved exits. Two instruments, opposite directions, neither
  significant. Do not re-propose it; do not ship it.
- **No fee re-litigation.** Yesterday's phantom-fee and maker/taker asks stand unchanged
  (`rec-fd57d3bd94e8`, `rec-824a198e5c1c`, `rec-12a7a7199592`). Today's numbers use the stamped fee as
  recorded; the lane's net is +6.2% lifetime, and even at maker (zero fee) the ex-top-1 30-day figure is
  +3.2%, not 21%.
- **No contradiction with the fill-aware migration.** My totals (387 filled legs, −$850) reproduce the
  tuning review's (390, −$881) within dedupe; the small gap is the duplicate legs I drop.

## 5. The measurement that would unlock a change

The lane's `<0.20` cell is where the payoff asymmetry pays best: at p≈0.11 a 3 pp hit-rate edge is worth
~+27% ROI, while the same 3 pp at p≈0.68 is worth ~+4%. The cell is also the only one accelerating
(22 of its 35 lifetime legs are from the last 30 days). It needs **n=100 forward filled legs** before a
size decision: at 22/month that is ~4 months, and `§CLIP` already reads it any day.

Pre-registered: forward lane `<0.20` filled legs opened after 2026-12-08, **hit rate ≥ break-even + 3 pp
and ex-top-1 ROI > 0 at n=100** → propose long-shot lane size ×2. Refutation: hit ≤ break-even at n=100
→ close the cell at its v62 multiplier and stop re-measuring.

---

## Recommendations (ranked by expected value; Lane A = propose only)

**R1 — LANE A — hold the $25 clip and retire the band-level allocation question as confounded.**
*Hypothesis:* the loss dimension in the fill-verified book is clip size, not entry band, so any
band-scoped size rule is fitted on collinear data and any raise of the cap re-levers the one measured
loss class. *Measurement:* `scripts/profit-lane-filled-20261208.py` §CLIP / §LANE (DB, settled,
deduped, filled only). *Decision rule:* no clip above $25 and no band-scoped size change until a
forward $25–40 filled cohort reaches **n≥40 with ex-top-1 ROI > 0 and clustered CI-low > 0**.
*Refutation:* that forward cohort clears both bars → the cap is leaving money on the table and should
rise. *Effect:* $0 today; it prevents re-opening a class that is −35% on $2,300 and removing the
"<0.20 is −23%" band verdict that sent v75 in the first place. *Cost:* 0h (a decision).

**R2 — LANE R — pre-register the forward long-shot lane read (the only accelerating positive cell).**
*Hypothesis:* the lane's `<0.20` hit rate is ≥3 pp above its entry-price break-even, which at p≈0.11 is
worth ~+27% ROI; today's +30.7% (n=35) is one leg and proves nothing. *Measurement:* same script,
`§LANE` band table, forward clock 2026-12-08, filled only, ex-top-1. *Decision rule:* at n=100,
hit ≥ BE+3 pp and ex-top-1 ROI > 0 → propose size ×2; at n=60, if hit ≤ BE, close the cell.
*Refutation:* hit ≤ BE at n=100. *Effect:* zero until n=100, then a doubling of the book's only
positive-asymmetry cell. *Cost:* 0h (the instrument reads the DB).

**R3 — LANE B — none needed; the instrument that produced this read is committed.**
No defect found that changes a number here: `fillStatus` stamping, the fill-aware surfaces and the lane
tag all held. `scripts/profit-lane-filled-20261208.py` is the reusable base; it should be the standard
lane read until a `lane` column exists, because classifying by journal prose is the weakest link in
this chain.

**IF YOU WEREN'T HERE:** I would not raise a clip, a lane size or a band factor today. I would freeze
size at v75 and make the next money decision wait for the forward `<0.20` cohort — because the only
evidence that survives its own top leg is a −35% class we have already capped, and everything else is
a coin flip paying a 3% fee.

## Reproduce

```
python3 scripts/profit-lane-filled-20261208.py     # §LANE split, §CLIP buckets, ex-top-N, fees
python3 scripts/profit-fast-stop-replay.py         # C1–C13, exit=1 on its own self-check
python3 scripts/profit-exit-forward.py             # 40 resolved exits: exit vs hold
```

Read-only throughout (`mode=ro` / `immutable=1`). No RuleSet row, no PnL mutation, no apply-v*.
