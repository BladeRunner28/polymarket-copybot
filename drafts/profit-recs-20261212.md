# Profit review — 2026-12-12 · the unfilled legs were worth zero

**Basis (on every line):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not
shares × price); **EXIT** = `realizedPnl` (the ledger the dashboard, the drawdown gate and the
ladder all read); **OUTCOME** = recomputed at the **entry price** from the last
`OutcomeReview.finalOutcome`, fee 5%·(1−p) netted; **INTENT** = the same legs including ones the
fill model never filled (those book exactly $0.00); dedupe = first leg per
(bot, wallet, market, outcome); CI = market-family bootstrap (first 3 slug tokens), 4,000 draws;
window = `openedAt ≥ 2026-11-15` (26.0 d) unless stated. Read-only
(`mode=ro&immutable=1`). Instrument committed with this file in the same commit:
**`scripts/profit-basis-20261212.py`**.

---

## 1 · The ledger, split the way the money is actually split

Same population, same dedupe, three ways of counting it:

| C-200 modern, settled | n | cost | EXIT | CI95 | OUTCOME-at-entry |
|---|---|---|---|---|---|
| short-TTR **filled** | 118 | $1,352.10 | **+24.30%** | [−18.7,+78.3] | +22.18% |
| short-TTR **unfilled** | 400 | $4,813.62 | +0.00% | — | **−0.04%** (396 labelled) |
| main **filled** | 32 | $1,092.39 | **−70.36%** | [−90.6,−34.3] | −33.75% |
| main **unfilled** | 49 | $2,057.36 | +0.00% | — | −2.10% (5 labelled) |

Two things fall out that the book has never printed side by side.

**(a) The line I have been quoting as "the lane" (+22.01% on 12-11) is the short-TTR lane only,
and it reproduces: +24.30% EXIT / +22.18% OUTCOME.** The two bases agree here — I checked
because they disagreed in the 12-11 write-up's framing, where the ledger was never on the page.
No defect. The lane's CI still straddles zero.

**(b) The 400 legs we never filled are worth −0.04% at our own entry price.** Not +$148. Not
"missed edge". Zero, on $4,813.62 of intent risk, 396 of 400 labelled at settlement. The 77% of
the lane that the fill model declines is a coin flip, not the profit we left behind.

## 2 · Where that leaves yesterday's dota2 claim — corrected

On 12-11 I wrote that dota2's **11 unfilled** intents would have made **+$148.83** against
**−$28.94** on the **8 that filled**, and used it to close the blacklist question and to imply a
general fill-selection leak. The category read stands. The generalisation does not: at the lane
level the same test on **400 unfilled legs** returns **−0.04%**. dota2 was a category effect that
happened to land on 11 legs, not evidence that unfilled intents are where the money is.

This matters practically: it retires the "improve fill rate" hypothesis class. Filling more of
what we see does not recover an edge — the 12-05 taker read already showed the fill set improves
from −7.1% (at our bid) to −1.6% (at the ask) and stops there, and the 12-07 card priced that at
−$16/day net of fee. **There is no fill lever. The intents are worth what they are worth at the
price we can actually get, and that is zero.**

## 3 · Four things that looked like money today and are not

**(a) The cleanest-looking ROI cell in the book is a dead window.** STANDARD entries ≥0.80,
last 60 days: **n=22, $268.40, +18.50%, CI [+16.6,+20.1], 22 wins out of 22**, four wallets. It
is the cleanest-looking number in the repository. Lifetime, same band: **n=145, −0.22%,
CI [−7.1,+6.7]**, 128/145. The 22 winners are Oct 16 – Nov 09 plus one leg on 12-05; nothing
since. It is a five-week pocket that closed, not a band effect — and it is exactly the population
the approved favourite-band card (`apr-rec-08212f631767`) does **not** rest on (that one rests on
853 refusals at mean 0.956 in Crypto/Politics, a side we have never taken). Do not size it.

**(b) The "only CI-negative band" does not reproduce.** STANDARD 0.40–0.60, my recompute:

- lifetime, **non-deduped** (the money basis — every copy is real dollars): **n=3,790, $47,681,
  +8.05%, CI [−15.97,+28.93]**
- lifetime, **deduped** (the distinct-bet basis): **n=1,234, $16,179, −5.22%, CI [−10.93,+0.97]**
- 90d, either basis: **n=162, $2,916, −8.65%, CI [−21.44,+16.51]**

The baseline's −7.67% CI [−14.48,−0.89] on 1,027 deduped legs does not come back at either
horizon; the lifetime deduped CI-low is +0.97, i.e. **includes zero**, and the money basis is
**positive**. A cut of this band is not licensed on today's data. I am not proposing it, and the
next reviewer should not quote the old CI without re-running §8.

**(c) The paper fill is a ~1pp free credit.** `entryPrice` sits **below**
`DecisionJournal.priceAtDecision` on every leg: mean **−0.38c in 0.20–0.40 (−1.21pp of cost)**,
**−0.10c in <0.20 (−0.84pp)**, −0.31c in 0.60–0.80. So every ROI in this book is inflated by
roughly a point, and by construction: no leg anywhere carries a venue-confirmed fill
(`fillBasis`: `book-window` 1,387, `None` 422, `tape-lower-bound` 2; STANDARD carries none). The
correction is small enough not to move a decision today, but it must be subtracted before anyone
claims the cheap band is the edge.

**(d) The basis-free read says the one real edge is decaying.** Hit minus mean entry price needs
no cost basis at all (break-even hit rate **is** p). Exactly two cells survive on the **lifetime**
population with a CI that excludes zero:

- **STANDARD <0.20: excess +7.20pp, CI [+0.31,+15.10], n=143.** But: 90 d **+2.50pp**
  [−4.62,+9.77], 60 d **+1.39pp**, 30 d **−1.74pp** [−12.71,+9.06]. The historical edge is not
  the current one; it is down to a coin flip inside 90 days.
- **C-200 0.60–0.80: excess +9.71pp, CI [+0.48,+18.34], n=87** — the band the operator approved
  a ×2 for. Sign is positive in every window (+6.4pp 30 d, +7.0pp 60 d, +9.5pp 90 d), but only
  the lifetime CI excludes zero. This refines rather than reverses 12-11's "hold the ×2": the
  band's excess is real in aggregate and **absent in the wallet that supplies most of its flow**
  (0x885ffdf3: **+1.1pp on n=36** in today's `--cross` run, was −0.4pp on n=32 yesterday). A ×2
  would double the aggregate and the no-edge cell together. Hold stands.

## 4 · Where the money is: the one cell that separates from zero is a loss

Main path, filled, modern: **−70.36%, CI [−90.6,−34.3]**, n=32, $1,092. Post-v75 (since
2026-12-03 12:05 CST, 8.8 d): **n=10 filled, $181.46, −$49.09 (−27.05%)**, at **1.13 filled
legs/day** and an average clip of **$18.15**.

That is the halt's price tag, and it is the same order as the $6.5/day I quoted on 12-11 rather
than the larger number the era-wide rate would give: **$5.57/day** at the post-v75 realised rate,
**$14.47/day** if the era-wide −70.36% is applied to today's clip. The halt is worth between five
and fifteen dollars a day and nothing else in this book is worth anything measurable.

**State since the operator's 20:15 CST click on 12-11:** 9 opens, of which the **main path is 1
leg — $17.99 @0.285, unfilled**, so the eleven hours of delay cost $0.00 *booked*. The cost of
the delay is not the elapsed time, it is the next fill: at 1.13 fills/day and $18.15 a fill, each
passing day is one more coin-flip at −27% to −70%. That is the argument for typing it today, and
it is already on the page as **`apr-rec-11bab9195ccc`** (pending; raised by the tuning review at
07:07, **not re-raised here**).

## 5 · The rest of the book, so nobody re-litigates it

- **STANDARD is not stranded capital.** Open book **294 legs / $3,180.88, MTM +$381.24 (+12.0%)**,
  median age **132 d**, max 150 d, **371,746 capital-days**. 230 legs / $2,215.60 are >120 d and
  **96% are `will-*` slugs** (long-dated "will X happen" markets), but they are marked **up**, not
  written off (137 legs at <0.05, 76 at 0.20–0.50, 31 at 0.50–0.90, 16 at ≥0.90). The recycling
  rail is off (`standardStaleExitHours=0`, band min 0.6), which costs turnover, not marks. There
  is no better use for that capital today, so this is not a leak.
- **STANDARD has no cell that separates from zero on the money basis** at 90 d or lifetime: best
  is <0.20 at +50.38% lifetime but CI [−4.8,+113.1] (n=143). The basis-free excess for that same
  cell *does* exclude zero lifetime (+7.20pp [+0.31,+15.10]) and has decayed to +2.5pp over 90 d
  (§3d). A pause is not licensed and neither is a boost: 30 d is −18.75% (n=117), CI [−45.1,+10.4].
- **The short-TTR lane's own pre-registered read is 38/100.** The 12-08 card
  (`apr-rec-5fa1f9f30029`, n=100 lane filled <0.20 legs, hit ≥ BE+3pp) has 38 legs. At ~1.5/day
  it is ~6 weeks out. No action until it lands.

---

## Recommendations (ranked by expected value; Lane A = propose only)

**R1 — LANE A — EXECUTE the Kelly halt (`apr-rec-11bab9195ccc`).**
*Hypothesis:* the main path's admission is anti-predictive, and every filled leg it takes books
−27% to −70%, so leaving it enabled costs the realised rate per fill.
*Measurement:* `scripts/profit-basis-20261212.py` §1 (main filled: n=32, $1,092.39, −70.36%,
CI [−90.6,−34.3]) and §7 (post-v75: n=10, $181.46, −$49.09, 1.13 fills/day, $18.15 clip; 1 main
leg opened since the 20:15 click, unfilled).
*Decision rule:* `kellyEnabled=0` in the active RuleSet, **or** a lane-scoped skip with zero
main-path copies in 24 h. If neither by the next review, mark the card DECLINED and stop carrying
it — an approval that never applies is worse than a decline because the loss keeps booking.
*Refutation:* a forward cohort of ≥25 filled main-path legs with hit ≥ break-even − 2pp.
*Effect:* **+$5.6/day** realised, **+$14.5/day** at the era rate. *Cost:* 0 h (it is already
written; only the applier is missing).

**R2 — LANE B — APPLIED IN THIS COMMIT — the standing report can no longer print one basis.**
*Hypothesis:* a lane ROI quote with no basis label is how a +22% licence line and a −18% ledger
line came to describe the same 118 legs across two reviews.
*Measurement:* `python3 scripts/profit-band-report.py --bases` now runs
`scripts/profit-basis-20261212.py`, which prints EXIT and OUTCOME-at-entry per band, the
filled/unfilled split per lane, the fill-model credit by band, and the dedupe-basis contradiction
in §8.
*Decision rule:* any band or lane ROI quoted in a future review must name its basis and reproduce
here; a recommendation resting on an unlabelled ROI is out of order.
*Refutation:* if 100 filled legs produce identical EXIT and OUTCOME columns (i.e. the bases
converge), the extra column is decoration — collapse it.
*Effect:* **$0/day directly**; it is the guard that killed today's own 0.4–0.6 cut claim.
*Cost:* 1 h (written, run, wired).

**No sizing change is licensed anywhere else, and I am not going to invent one.** The only
CI-separated population in this book is a loss. The highest-value measurement that would unlock a
*positive* change is the short-TTR lane at **n≥300 filled legs** (118 today) with a family CI-low
above zero; on the current fill rate that is ~8 weeks. If it lands there, the lever is
`shortTtrSizeUsd` 10→20, which at today's flow is worth ~$1.5–2/day. If it lands with CI-low ≤ 0,
the lane is unmeasurable at this clip and should be retired rather than resized.

**IF YOU WEREN'T HERE:** I would write v76 — halt plus the approved $5 cap on 0.20–0.40, with the
×2 on 0.60–0.80 left off — because the click already exists and the only missing piece is an
applier; and I would take that authority **only** if you pick option (a) on
`apr-rec-d1d9a7995515`, which is the card that names the owner.

## Reported contradictions (not quietly resolved)

- **"dota2's 11 unfilled intents = +$148.83" (my 12-11 line).** True for dota2. False as a fill
  effect: 400 unfilled lane legs are −0.04% at entry.
- **"STANDARD 0.4–0.6 is the only CI-negative band, −7.67% CI [−14.48,−0.89]" (measured
  baseline).** Does not reproduce: lifetime deduped −5.22% CI **[−10.93,+0.97]** (includes zero),
  lifetime money-basis **+8.05%**, 90 d −8.65% CI [−21.44,+16.51].
- **"<0.20 is the only significantly positive band, excess +18.73pp z=+6.38" (roadmap card 187,
  Sept).** It halves and thins out: STANDARD <0.20 lifetime **+7.20pp CI [+0.31,+15.10]** (so it
  does still exclude zero, unlike the claim it replaces), but 90 d +2.50pp, 60 d +1.39pp, 30 d
  −1.74pp. C-200 <0.20 lifetime excess is **+1.12pp** [−6.91,+10.97]. A 2.6× overstatement of the
  edge by September's read, and no current window supports acting on it.
- **12-11's "+22.01% lane" and today's ledger agree (+24.30% EXIT / +22.18% OUTCOME)** — no
  contradiction there, but the two bases were never printed together, which is what R2 fixes.

## Reproduce

```
python3 scripts/profit-basis-20261212.py      # §1 three bases §2 90d by band §3 the 0.80+ pocket
                                              # §4 STANDARD §5 fill credit §6 open book §7 state
                                              # §8 0.4-0.6 by dedupe basis §9 hit excess + CI
python3 scripts/profit-band-report.py --bases # the standing report + the basis ledger (R2)
```

No RuleSet row, no PnL mutation, no `apply-v*`. Read-only.

## Raised to the approvals inbox (this run)

- none new. R1 is pending as `apr-rec-11bab9195ccc` (raised 07:07 by `copybot-tuning-review-daily`);
  re-raising it under this job's name would create a second card for one decision. R2 is a Lane B
  repair, applied and committed here.
