# Both live tests read negative one settlement before the v77 stop — and the new CI-negative cell is a wallet, not a band

http://192.168.1.10:3013/drafts/profit-recs-20261220

**Date:** 2026-12-20 07:40 CST · **RuleSet in force:** v78 (`shortTtrPremiumBandFactor` 4 since 12-17; the 0.40–0.60 relax and the 0.20 main-path floor are v77; `c200MaxTimeToResolutionHours` 168; `maxMarketLegsPerMarketId` 2)
**Instrument (committed with this file):** `scripts/profit-20261220.py` — read-only, **17/17 self-checks PASS**; `scripts/profit-20261219.py` repaired, re-runs **21/21 PASS**
**Cost basis everywhere:** `PaperTrade.simulatedPositionSize` = dollars at risk (never × entryPrice). Level = one deduped bet (first leg per bot|wallet|market|outcome by `openedAt`), except where a line says RAW. CIs = market-clustered bootstrap (2,000 draws, seed 7; seeds 1–20 in §B). `hit%` = EXIT sign (`realizedPnl > 0`) unless the line says **OUTCOME** (hit = `OutcomeReview.finalOutcome` matches the leg's outcome token; **break-even hit rate = entry price**). Clock = entry vintage (`openedAt`).

---

## 0. The one paragraph

**No RuleSet change is justified today, and the reason is not "nothing is happening" — the book's live-era edge is still zero.** 272 labelled legs since v68 read **−0.59pp** outcome excess (CI [−5.6, +4.66]) on $3,264.74 of risk: the C-200 filled book is indistinguishable from a coin weighted by the market's own price. One pre-registered decision is **two settlements away**: the v77 0.40–0.60 relax cohort reads **n=23, −$7.38, −9.3%** today and reverts at n=25 if it prints below −10%; **two full losses put it at −16.6% (REVERT), a break-even pair at −8.6% (KEEP)**. Its whole footprint is 2.4% of live-era cost ($79 of $3,265), so the firing is a hygiene event, not a P&L event.

---

## 1. What changed in 24 h (16 new settled legs: 13,826 → 13,842 raw)

| item | 12-19 read | today (12-20) | delta |
|---|---|---|---|
| v77 relax cohort (settled-filled) | n=20, −$1.46, −2.3%, 3.37/d | **n=23, −$7.38, −9.3%, CI [−49.5,+34.3], 3.34/d** | 3 legs, −$5.92 |
| short-TTR C-200 0.40–0.60 (filled) | n=84, +8.4%, CI [−15.5,+33.4], ex5 −3.7% | **n=87, +3.6%, CI [−19.8,+28.9], ex5 −8.8%** | 4 legs settled, −$6.37 |
| short-TTR C-200 0.60–0.80 (filled) | n=104, +1.0%, CI [−12.6,+14.5] | **n=104, +1.0%** | 0 legs settled |
| post-v77 C-200 filled book | n=53, $274.82, +$68.26 (+24.8%) | **n=63, $354.11, +$24.57 (+6.9%)** | 10 legs, −$43.69 |
| v78 revert bar (100 filled legs) | 1 / 100 (deduped) | **3 / 100 RAW rows** (−$16.43) · 1 / 100 deduped | unit ambiguity, §5 |
| 0.60–0.80 all-intent 30d outcome excess | n=204, +7.30pp, CI [+1.10,+13.07] | **n=195, +6.60pp, CI [+0.66,+12.5]** | CI low **halved** in one day |
| trailing 7 settled days (filled) | +$18.45 | **+$29.59** (all-lane −$107.14) | 1.7% of the $1,750 rung |

---

## 2. The decision that lands tomorrow: v77's 0.40–0.60 relax

§C, pre-registered window 2026-12-13 13:06 UTC → 2026-12-20 10:09 UTC (6.88 d): 69 deduped intents (10.03/d), 27 filled, 42 unfilled, 23 settled-filled.

- **n=23, cost $79.12, P&L −$7.38, ROI −9.3%, CI [−49.5, +34.3], $3.44/leg (clip $2.25–$4.99), 3.34 filled/d.**
- The ROI arm is **2 filled legs away** (~12-21 UTC). At the mean clip:
  - 2 full losses → **−16.6% → REVERT**
  - 1 win + 1 loss → −8.6% → KEEP
  - 2 full wins → −0.6% → KEEP
- Split by lane inside the cohort: **main n=13, +$6.05 (+20.7%)**; **short-TTR n=10, −$13.43 (−26.9%)**, whose outcome basis is hit 40.0% vs 0.523 mean price = **−12.32pp** (n=10, CI [−41.1, +17.3]). Tempting to say "revert short-TTR only" — that is post-hoc subgroup surgery on a pre-registered rule, and it is not proposed. The pre-registered population is the cohort.
- Shadow: the post-v77 filled book **without** the relax cohort is n=40, $275.00, **+$31.95 (+11.6%)** vs +$24.57 (+6.9%) with it. A KEEP verdict is worth **−$1.07/day** at today's point estimate.

The throughput arm stays split (cohort 3.34/d < 5 → REVERT vs lane read) and its fix is already pending (`rec-6d8f14a29276`); the band-only revert guard is pending (`rec-66af948ffd79`). Do not pre-empt the read.

---

## 3. Live-era edge by price band — where the risk sits vs where the point estimate is (new, §E)

Population: post-v68 C-200 filled deduped, clip < $90 (n=292, $3,264.74, −$93.42, −2.9%, CI [−25.4, +24.6]; **outcome excess −0.59pp, CI [−5.6, +4.66], 272 labelled**).

| band | n | share of live $ | EXIT ROI | outcome hit | mean px | excess | CI (pp) |
|---|---|---|---|---|---|---|---|
| 0.00–0.10 | 12 | 8.3% | +10.6% | 9.1% | 0.065 | **+2.56** | [−6.9, +20.8] |
| 0.10–0.20 | 25 | 15.4% | +8.4% | 18.2% | 0.153 | **+2.92** | [−11.0, +20.5] |
| 0.20–0.40 | 139 | **47.8%** | −10.6% | 28.2% | 0.312 | **−3.00** | [−10.9, +5.1] |
| 0.40–0.60 | 23 | 2.4% | −9.3% | 52.2% | 0.509 | +1.27 | [−19.2, +22.2] |
| 0.60–0.80 | 93 | 26.1% | +1.0% | 69.6% | 0.686 | +0.99 | [−8.6, +10.0] |

Read it with the first principle: break-even hit rate is the price, and every CI above spans zero. The only thing the table says with any confidence is **where the volume is**: **47.8% of live-era risk sits in 0.20–0.40, the band with the worst measured outcome excess (−3.00pp)** — but that band was capped at $5 by v77 (post-v77 it books $4.96/leg on 24 legs), so the concentration is legacy accumulation, not current sizing. The cheap tail (<0.20) has the best point estimates on 33 labelled legs and is already the subject of a pending forward read (`n=100` short-TTR <0.20 legs, hit ≥ BE+3pp). Nothing to do on this table today; it is the map for the next sizing decision.

---

## 4. The one new CI-negative cell ex the $100 tier is a wallet, not a band (§F)

`§G` of the 12-19 read printed verticals; today the **"other" vertical** joins the CI-negative list: **n=24, $259.39, −$119.50 (−46.1%), CI [−69.8, −15.6]**. Decomposed:

- **7 wallets**; the negative core is **women's college basketball (`cwbb`), n=9, $124.61, −$66.81, −53.6%, CI [−81.8, −2.7], one wallet (0x885ffdf3) on 9 of 9 legs.**
- That wallet's **whole copied C-200 filled record: n=138, $1,358.78, +$139.95 (+10.3%)**, opened 2026-09-26 … 12-11, median hold 0.64 d. `WalletProfile`: status **watch**, rank 170, globalScore 74.5, roi30d 0.73.
- The cell **ex that wallet: n=13, $114.93, −$46.80, CI [−79.2, +6.8]** — spans zero.

So blocking "other" or "cwbb" would be blocking a net-winning wallet's cold fortnight on 9 legs; the remaining 13 legs are noise. **No category block, no wallet demotion.** (The dead `$100` tier is unchanged and still accounts for **89.1% of the filled book's lifetime loss**: 23 legs / $2,300 / −$809.85, all sub-0.20, 2 opened in the last 30 d, none since the 0.20 floor.)

---

## 5. Two measurement defects, one fixed here, one raised (Lane B + Rec 1)

1. **FIXED (Lane B, this commit): the 12-19 self-check failed today on a rounding tie.** `profit-20261219.py` asserted "post-v77 band partition reconciles to the post-v77 book" by summing **rounded** per-cell costs (354.10) against the rounded total (354.11) and failed 20/21 on $0.01 while the underlying numbers reconciled exactly. Both the 12-19 and 12-20 scripts now reconcile on unrounded sums (`cost_raw`/`pnl_raw`); re-runs **21/21** and **17/17 PASS**. No 12-19 number was wrong.
2. **RAISED (Rec 1, Lane R): the v78 100-filled-leg bar names no unit.** The tuning review counts **RAW PaperTrade rows** (3 filled legs since v78, −$16.43, 1.04/d); this review's population is **deduped** (1 leg, −$19.85, 0.35/d). The two readings put the bar at **~2027-03-23 vs ~2027-10-01** — a 3× difference in when a pre-registered exit test fires. §D prints both.

---

## 6. Verdict and the measurements that would unlock a change

**No RuleSet change is justified today.** Ranked by expected value:

**Rec 1 (ranked first, Lane R — raise, 0.1 h): pin the v78 exit bar's unit to RAW filled PaperTrade rows.**
- *Hypothesis:* the pre-registered "100 filled legs" bar for `shortTtrPremiumBandFactor` 4→2 is ambiguous between raw rows (3 since v78) and deduped legs (1); an exit test whose clock differs 3× by counting convention can fire or fail to fire on a definition chosen after the fact.
- *Measurement:* `scripts/profit-20261220.py` §D (prisma/dev.db mode=ro, RuleSet v78 created 2026-12-17 13:05 UTC): RAW = 3 rows / −$16.43 / 1.04/d → ~2027-03-23; deduped = 1 leg / −$19.85 / 0.35/d → ~2027-10-01. The tuning review's Cycle #121 reports 3.
- *Decision rule:* edit the pre-registration text (before the 2027-01-16 interim read) to say "n = 100 raw filled `PaperTrade` rows in the post-v78 short-TTR C-200 0.60–0.80 cell". No RuleSet write.
- *Refutation:* if the operator's intent is one bet per (wallet, market, outcome) — i.e. deduped — the ask is wrong and the bar is 2027-10-01; the pre-reg text would have said so.
- *Expected effect on profit:* none directly; it protects a pre-registered 4× sizing decision (~$20/leg) from a post-hoc unit choice. *Cost: 0.1 h.*

**Rec 2 and 3: none.** Everything else that could be acted on is already on the approvals page and a re-raise is a no-op: `rec-6d8f14a29276` (drop v77 throughput arm), `rec-66af948ffd79` (band-only revert), `rec-124f41454207` (fill-aware admission caps), `rec-e577522420cb` (v78 interim read).

**What unlocks the next change:**
1. **v77 ROI arm at n=25 (~12-21 UTC)** — revert `c200SkipBandRange` → `"0.4-0.6"` **band-only** if ROI < −10%; do not touch the 0.20 floor.
2. **v78, 2027-01-16 interim read (pending) / raw 100-leg bar ~2027-03-23** — its entire keep case is the 30-day **all-intent** outcome excess, now **+6.60pp CI [+0.66,+12.5]** (n=195), CI low halved from +1.10 in one day; the realised **filled** live-era book in that band is **+0.99pp CI [−8.6,+10.0]** (n=92). If the 30d CI loses positivity before the read, that is the basis gone.
3. **Cheap-tail forward read (pending)** — n=100 short-TTR <0.20 filled legs, hit ≥ BE+3pp.
4. **0.20–0.40** — its outcome excess is −3.00pp (CI [−10.9,+5.1]) on 124 labelled legs and it carries 47.8% of legacy live risk; it is capped at $5 since v77, so it needs no proposal, only the same read at larger n.

---

## 7. IF YOU WEREN'T HERE

I would touch no RuleSet: let the v77 ROI arm read at n=25 and, if it prints below −10% (the modal branch at today's −9.3% with 2 legs to go), execute the revert **band-only**, leaving `c200MainPathMinEntryPrice` at 0.2; leave v78 alone to its 2027-01-16 / 2027-03-23 reads; block no band and demote no wallet on 9 legs. My hands would only fix instruments: the 12-19 self-check rounding tie (done this commit) and the raw-vs-deduped unit of the v78 bar (Rec 1).

---

## Instrument notes (Lane B, committed with this file)

- **Rounding-tie repair:** `scripts/profit-20261219.py` — `stats()` now returns unrounded `cost_raw`/`pnl_raw` and its partition check compares those (it failed 20/21 at today's DB state purely on $0.01 of rounding). Re-run: 21/21 PASS.
- **Label-basis census:** `python3 scripts/label-basis-stdout-census.py` → **RESULT: PASS**.
- **Cost basis:** `simulatedPositionSize` = dollars at risk throughout; no band ROI or excess multiplies it by entry price.
- **v78 raw vs deduped:** both printed (§D) so the two readings of the same bar cannot silently diverge.

---

## Reproduction

```
python3 scripts/profit-20261220.py     # 17/17 self-checks PASS, read-only, mode=ro
python3 scripts/profit-20261219.py     # 21/21 PASS after the rounding-tie repair
python3 scripts/label-basis-stdout-census.py   # PASS
```

Wrote: `drafts/profit-recs-20261220.md`, `scripts/profit-20261220.py`, `scripts/profit-20261219.py` (rounding-tie repair: `cost_raw`/`pnl_raw`). Read: `prisma/dev.db` (mode=ro), RuleSet v68/77/78, `WalletProfile` (0x885ffdf3), `OutcomeReview`, `data/approvals.json` (17 pending, last decision 2026-12-16 19:37Z). No RuleSet or approval-store row written.
