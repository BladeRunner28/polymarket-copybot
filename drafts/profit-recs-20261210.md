# Profit review — 2026-12-10 · the capital clock

**Basis (on every line):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**,
not shares × price); hit = OUTCOME arm (held token == `OutcomeReview.finalOutcome`, last
review wins); clock = `openedAt` vintage; hold = `resolvedAt`/`closedAt` − `openedAt`;
dedupe = first leg per (bot,wallet,market,outcome); CI = **event-family** bootstrap
(`league-home-away`), 2000 draws; fee = 5%·(1−p) of dollars at risk, netted.
**Lane-only.** §1–§3 exclude the Kelly main path — mixing an admission that is already
condemned into a band table attributes its losses to whichever price it happened to buy.
Instruments committed with this file: `scripts/profit-capital-clock-20261210.py`,
`scripts/profit-drift-gate-20261210.py` (both read-only, `mode=ro`).
Nothing applied. No RuleSet touched.

Population: **561 settled C-200 legs in the 25.0-day modern era** (since 2026-11-15), 486
outcome-labeled. The lane is 480 of them.

---

## The finding: the book turns in half a day, so there is no turnover lever — and the
## profit is three legs

Both were unmeasured until today. Read together they change what the next dollar should do.

**1. Holding time is 0.5–0.6 days, not 12.** Every prior read of "capital stranded" used
open-leg *age*; nothing measured closed-leg holding time, because 524 of 561 modern legs
carry no `closedAt` — but they do carry `resolvedAt`, and the two are the same clock:

| band (filled, lane) | n | risk | hold | hold-to-settle | **edge/capital-day** |
|---|---|---|---|---|---|
| <0.20 | 19 | $380 | 0.5d | +73.9% | **+134.8%** (2 legs, see below) |
| 0.20–0.40 | 42 | $414 | 0.5d | −7.1% | **−12.9%** |
| 0.60–0.80 | 48 | $471 | 0.6d | +9.6% | **+15.2%** |

The short-TTR lane resolves through the hourly `update-pnl` run (observed stamps: 4.2h,
5.5h, 7.2h, 12.0h, 16.4h after entry). So **a dollar of lane risk turns ~2×/day**. There is
no stuck-capital problem *in the lane* to fix, and the whole "capital velocity" axis
collapses to a rank ordering that the band ROI already gave — except the mid band looks
twice as bad per day (−12.9%/day) as per trade (−7.1%), which is the number that matters
when the capital is free to rotate this fast.

**2. The +23% lane ROI is three legs.** Filled lane, hold-to-settle, n=109, $1,265:

- full lane **+$296.96 (+23.47%)**
- ex-top-1 **+$29.88 (+2.36%)**
- ex-top-2 **−$99.27 (−7.85%)**
- ex-top-3 **−$208.87 (−16.51%)**
- realised (EXIT sign) **+$333.70 (+26.37%)**; ex-top-2 **−$64.34 (−5.09%)**

All three dropped legs are `<0.20`. The `<0.20` filled cell is 19 legs, 4 wins,
+$280.85 — and **ex-top-2 it is −$115.38**, family CI **[−75.7, +265.4]**, with 13 of 19
legs on one wallet (`0x885ffd`, +$166 of the +$281). The band's 80 unfilled intents, priced
at the decision price, are **+2.49%**. So the longshot band is: break-even plus a lottery,
and the lottery is what paid for the month.

I am not proposing to cut it. The top-tier read is the opposite of yesterday's instinct:
at p≈0.11 you need 11% and you collect 8:1, so a $20 clip on a cell you cannot measure is
the *cheapest* variance in the book, and it is the only thing that has actually paid. The
honest statement is that the book has **one reliable engine worth +$1.82/day** (0.60–0.80
filled: $471 × 9.64% over 25 days; +$6.95/day if every intent in that band filled) and
**one lottery that happens to be in the black**.

**3. The exit policy is not the leak — and this is the first time that has been tested.**
Filled legs, realised vs hold-to-settlement, by band (negative gap = the exit sold value
that settlement would have paid):

- **0.20–0.40: realised −1.50% vs hold −7.08%, gap −5.59pp, family CI [−10.4,−3.4]** — the
  exit is *earning its keep* in the band that bleeds, and the CI excludes zero.
- <0.20: −4.45pp (realised +78.4% vs +73.9%); 0.60–0.80: **+0.70pp, CI [−1.6,+5.5]** —
  holding favourites would have been 0.7pp better, i.e. noise.

So every exit-policy hypothesis (hold longshots, hold favourites) dies here. The band
result is an **admission** result, which is exactly what the mid-band cap and the Kelly
halt already address.

## Flow: the drift gate is *not* the blocker (negative, and it closes the best idea I had)

The obvious flow unlock: `shortTtrMaxDrift` is 0.05 (5c) and the risk string even prints
"short-ttr lane (relaxed drift & score bar)" on refused rows — but the hard gate
(`src/lib/scoring/trade.ts:117–123`) uses `effectiveDriftTolerance` = **0.004 (0.4c)**;
`shortTtrMaxDrift` only decides which sizer a trade gets. The lane's relaxed bar cannot
admit anything.

I expected that to be a leak. `data/drift-shadow.jsonl` (54,801 refusals, 12,490 resolve
rows) says otherwise:

- **Drift is the ONLY refusal on 20 of 27,789 rows that record the field (0.072%)**; 4 in
  the modern era. Every other refused candidate is *also* refused by confidence, ttr or
  score, so loosening drift moves almost nothing.
- The refused population is not worth admitting: modern, all blocks, net ROI by adverse
  drift is **−3.49% (0.4–1c), +0.52% (1–2c), −6.62% (2–5c), −13.99% (5–10c), −25.16% (10c+)**.

Verdict: the drift bar is protective, the lane's 5c bar would admit a losing set, and the
intent scarcity is upstream (wallet/market supply + the confidence/score bars that already
closed NO-CHANGE). That is a **no** on the only flow idea I had today, and it should stop
the next reviewer from re-proposing it.

## State: the two decisions that matter are made — and still not in the book

- Active RuleSet **v75**: `kellyEnabled=1`, `kellyMaxSizeUsd=25`,
  `c200BandSizeFactor=0.5` on 0.6–0.8, `c200BandClipCaps=''` — i.e. **neither approved
  12-09 card is applied**.
- The Kelly main path **traded again today**: 2026-12-10 13:28Z, **$18.00 at 0.635**
  (`col-bha-asm-2026-12-10-bha`), 1 main-path copy since the approval.
- Ladder clock: **C-200 settled 7d = −$96.29** (24h = +$29.80). The $250/day rung needs
  $1,750 on the 7d sum. The gap is not a sizing gap.
- Open risk: **$3,364 across 325 legs, 379,348 dollar-days** — but 230 of those legs
  (STANDARD, <0.20, $2,338, mean age **118.9d**) are the legacy book, and STANDARD's exit
  scope was measured dead ([+$11 total] to extend it; whole-book exit −$763). C-200 itself
  holds **$79.95**. The exposure cap is $3,599.50 with $3,519 unused: **capital is not the
  constraint; flow is.**

## Reproduction deltas — CIs moved since yesterday, stated not buried

Same query, same method, more legs and labels:

- 0.20–0.40: −17.89%, family CI **[−38.2, +3.9]** (12-09 draft printed −19.38%,
  [−39.0,+1.3]). Market-clustered reads [−38.4,−0.9] — **excludes zero**; family-clustered
  still does not. The pair test (0.6–0.8 minus 0.2–0.4) remains **[+6.5,+51.3]pp**.
- 0.60–0.80: +9.60%, family CI **[+0.1, +18.7]** (was [+0.5,+19.3]). The lower bound is now
  **0.1pp**. The approved ×2 lift still stands on the point estimate, but the CI-low is one
  bad leg from zero — which is precisely the pre-registered refutation for escalating to
  ×5 ($50). **Do not escalate.**

---

## Recommendations (ranked by expected value; Lane A = propose only)

**R1 — LANE A — Execute or decline the approved Kelly-halt card (rec-e8d226ed0644) today.**
*Hypothesis:* the main path's admission is anti-predictive, so leaving it enabled costs
$6.5–32/day for every day the approval sits unapplied. *Measurement:*
`scripts/profit-capital-clock-20261210.py` §5 (live RuleSet read + main-path copies since
the 13:49Z approval) and §2 (main filled, n=19: realised −66.93%, hold-to-settle −70.74%).
*Decision rule:* applied before the next review (2026-12-11 07:40) → re-read §5 and require
`kellyEnabled=0` **or** a lane-scoped skip with 0 main-path copies in 24h; if not applied,
mark the card DECLINED and stop carrying it. *Refutation:* a forward ≥25 filled main-path
legs with hit ≥ break-even − 2pp — then the halt was wrong and the card is withdrawn.
*Effect:* **+$6.5/day** at the post-v75 clip, **+$32/day** at the era's average clip.
*Cost:* 0h operator (one rule field, or one skip branch if lane-scoped).

**R2 — LANE A — Execute or decline the approved band-reallocation card (rec-d5ab443172b8),
and hold the escalation.**
*Hypothesis:* moving the same live risk out of the −17.9%/day cell into the +15.2%/day cell
raises PnL without adding flow. *Measurement:* §1 and §3 of the same script (per-band
$) + §6 (CI drift). *Decision rule:* apply the **$5 cap on 0.20–0.40** and the **net ×2 on
0.60–0.80** now; escalate to ×5 ($50) only at forward n≥60 with family-CI-low **> 0** —
today that bound is +0.1pp, so the escalation does not fire. *Refutation:* forward
0.20–0.40 (n≥40 joining after 12-09) ROI > 0 restores the band; forward 0.60–0.80
family-CI-low < 0 at n≥60 cancels the lift. *Effect:* **+$2.71/day** (cap) + **+$1.30/day**
(×2) = **+$4.0/day**. *Cost:* 0h.

**R3 — LANE B — The counterfactual ledger silently drops the fields every gate re-read
needs (`copyScore`, `confidence`, `ttrHours`, `spread`, `liquidity`).**
*Hypothesis:* `buildCounterfactualRow` writes a fixed key set and `appendDriftShadow`'s five
extra arguments are discarded, so no shadow read can ever separate lane-eligible from
main-path refusals — today's drift question could only be asked at the price grain.
*Measurement:* `scripts/profit-drift-gate-20261210.py` §1 — every modern candidate row
carries `currentPrice/walletEntryPrice/drift` and **no `ttrHours`** (7,976 of 7,976 rows),
against `src/lib/counterfactual-ledger.ts:139–155`; `src/lib/shadow-drift.ts:118–120` passes
them. *Decision rule:* fix and re-baseline when a golden-diff re-capture is reviewed;
verify by round-tripping one row with `ttrHours` and reading it back. *Refutation:* if the
golden diff shows the fields were dropped deliberately (a shape contract), annotate the
contract instead and close this. *Effect:* **$0/day directly**; it is what makes the next
flow decision answerable. *Cost:* 1h (writer + golden re-baseline + one test).

**IF YOU WEREN'T HERE:** I would apply R1 today. It is the only line item in this book worth
more than $10/day, it has been measured twice, it is approved, and the path it stops traded
again seven hours ago.

## Reported contradictions (not quietly resolved)

- **Yesterday: "0.60–0.80 is the only CI-positive cell."** True on 12-09; today its
  family-CI-low is **+0.1pp**. The cell is still the only reliably positive band, but it is
  no longer CI-separated from zero, and any statement stronger than "best available" is now
  unsupported.
- **Yesterday: "the lane books +23.3%."** It does — and it is **three legs**. On the
  realised sign the same 109 legs are **−5.09% ex-top-2**. Both numbers are true of the same
  population; the first is not a track record.
- **The standing "<0.20 is break-even" read (+1.00%).** That is the all-intents
  counterfactual. The *filled* subset settles at +73.9%, the unfilled at +2.5%: fills are
  informative in the cheap band and the aggregate blends them.
- **The baseline "1,269 open legs, weighted age 76.3 days, stranded capital-days".** Still
  true, but it is a STANDARD fact, not a C-200 one: C-200 holds 5 open legs / $79.95 /
  0.5-day mean age. Do not spend the lane's capital on a STANDARD problem whose three
  remedies are already measured dead.

## Reproduce

```
python3 scripts/profit-capital-clock-20261210.py     # §1 clock §2 exit-vs-hold §3 flow
                                                     # §4 parked §5 live state §6 CI drift
                                                     # §7 longshot robustness §8 ex-top-N
python3 scripts/profit-drift-gate-20261210.py        # §1 refusal census §2 settlement
```

Read-only throughout (`mode=ro`). No RuleSet row, no PnL mutation, no apply-v*.

## Raised to the approvals inbox (this run)

- `rec-d7c2b887db97` (A) APPLY OR DECLINE — the approved Kelly main-path halt
- `rec-8a5abca1f016` (A) APPLY OR DECLINE — the approved band reallocation
- `rec-c384dae6efc5` (B) FIX — counterfactual ledger drops the gate-re-read fields
