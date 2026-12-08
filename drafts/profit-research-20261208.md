# Profit research — 2026-12-08

**Basis (identical every day):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not
notional); PnL = `realizedPnl`, status IN (`closed`,`resolved`) (TR-15 OR), `isDemo=0`; dedupe = first
leg per (bot|wallet|market|outcome); clock = entry vintage; CI = market-clustered bootstrap (2,000
draws, resample markets). Instruments committed with this file: `scripts/profit-path-research.py`
(extended today with the V2 probe and the maker-rebate read), `scripts/profit-fee-category.py`.
Nothing here is applied to a rule.

---

## The answer today: no change is justified. One venue risk was retired, one venue "opportunity" was priced out.

---

## 1. Measurement (delta vs 12-07, basis unchanged)

Fill-confirmed book: **387 legs / $5,839 at risk / −$850 / −14.6%**, clustered CI **[−43.8, +22.8]**.
Yesterday: 386 / $5,829 / −$854 / −14.7%. Delta = **one `other` leg (+$9.55 cost, +$4.22)**. No basis change.

- **ex-$100 clip:** 364 legs / $3,539 / −$40 / **−1.1%** CI [−24.1, +25.7]; ex-top-5 **−23.5%** CI [−37.7, −8.3].
- **$100 clip:** 23 legs / $2,300 / **−$810 / −35.2%**, 2 wins. Unchanged for the 11th day, **no new $100
  entry since v75** (max clip since: C-200 $25, STANDARD $18).
- **Vertical (question vs sports):** sports 221 / $2,491 / **+$854 (+34.3%)**, ex-top-3 **−21.1%**
  — unchanged since 12-07; last-7d 14 legs −$121.92 (ex-top-3 −$156.57). question 55 / **−$776 (−50.4%)**
  CI [−73.3, −17.3], **newest verdict 2026-11-22 = 16.0d frozen, 0 new in 7d**. esports 76 / **−$769
  (−53.4%)**. other 35 / −$160 (−43.0%).
- **Fill-adjudication coverage by lane:** C-200 **1,312/3,359 = 39.1%** all-time, **100% on every
  entry-vintage day since 2026-11-23**; STANDARD **0/10,205 = 0.0%** (22nd day).
- **Item 3 forward clock:** 6 filled settled of 40; 1 open; 14 of 20 post-approval $100 legs are 2–24h tenor.

The composition has not moved: the loss is the $100 clip (23 legs, 95% of it), the profit is sports
carried by 3 legs. Neither cell clears n≥50 + ex-top-5>0 + CI-low>0.

## 2. Approved path — deltas only

| item | state | moved today? |
|---|---|---|
| 1 maker shadow | refuted on fills 12-06 (0.6–2.2 fills/day vs 6.7 needed) | no |
| 2 STANDARD adjudication | answered NO 12-05 (attainable 6.2%, gate 60%) | no |
| 3 $100 clip cap | live since v75; 0 new clips; 6/40 refutation sample | no |
| 4 ML re-point | not started | no |
| 5 LIP | CLOSE | **yes — see §3c** |

## 3. What is new today (all three from venue chatter, all priced against our numbers)

**a) Polymarket Protocol V2 cutover — live since 2026-12-01 14:00 EST, and it has NOT broken the book.**
The changelog (`docs.polymarket.com/changelog/predictions.md`, read 2026-12-08) says new
crypto/finance/commodities/weather markets and, from Dec 2, major-league **future-game markets** use
Protocol V2 while existing CTF markets keep their contracts. Our book is 74% sports flow, i.e. the
family that moved on Dec 2 — so a V2 break in resolution or booking would have frozen every figure in
this series. Probe:

- **pre-V2 (11-22→12-01 19:00Z):** 276 legs, 258 resolved (93.5%), 1 open, 83.3% adjudicated, 56 filled
- **V2 era:** 198 legs, 171 resolved (**86.4%**; **96.6% of the 177 closed**), 21 open, 81.8% adjudicated, 27 filled

Resolution, booking and adjudication all continue on V2 markets. Also worth stating: **zero crypto,
finance or weather legs exist in our flow** (0 of 198), so the families V2 changes most are ones we do
not trade. **Risk retired; no action.** Refutation: a V2-era cohort whose `resolved_of_closed` share
falls below ~90% would mean the resolution route needs work.

**b) The 2026-11-20 maker-rebate change cannot pay for a maker lane.** Same changelog entry: maker
rebates moved from daily market-wide pools to **volume tiers paying 3/7/10/15% of the taker fee the
maker fills generate**; makers still pay no trading fee. This is the one venue change that reads as
"item 1 is back on the table". Priced on the filled book at the published schedule
(`docs.polymarket.com/trading/fees.md`, read 2026-12-08: Sports/Finance/Tech/elections/Other 0.05,
non-election Politics/Economics/Culture/Weather 0.01, Geopolitics 0):

- sports: fee on entry **$86.51** on $2,491 → rebate **$2.60 @3%**, **$12.98 @15%** = **0.52% of cost** (top tier)
- esports 0.57% · other 0.48% · question 0.12% (top tier)

At the *highest* tier the rebate is **half a percent of capital**, against a book at −14.6% — it would
cover **3.6% of the gap** — and it still requires the fill that item 1 already failed to get.
**Decision: do not reopen item 1 on rebate grounds.** Refutation: a rebate worth ≥2% of cost (≈4× the
top tier here, i.e. a mid-price book at 4× our size) would justify re-pricing the fill-rate gate.

**c) LIP: the first live program clears the gate — and it is outside everything we can quote.**
`scripts/lip-ledger.py --fetch` run 2026-12-08 08:1x (fresh fetch, 120-page cap):

- live menu **7,716** programs (active 5,394 + upcoming 2,322); **above gate 1** (was 0 of 7,608 for days)
- the one: **KXCHISNOWM-26DEC-2**, 24h window, $1,000 pool, ceiling **$0.020833**/contract-hour (1.59× the $0.0131 gate)
- our **quotable** universe: 540 tickers → 402 programs, **0 above gate**, max ceiling **$0.001120** (11.7× below)
- measured ledger: **25,675 counted hours**, net of adverse drift **+$0.0000843**/contract-hour — **155× below** gate

So the feed-level count changed (1 of 7,716) and the decision did not: a single 24h program cannot
reach the ≥50 counted-hour requirement, it sits outside our quote coverage, and the measured net on
what we *can* quote is unchanged. **Verdict stays CLOSE.** Watch trigger: the above-gate families
remain the 15-minute ones (KXTEMPMIAH, KXCRYPTOLEAD15M, KXLIGAPROMATCH; 64.3% of ≤2h programs clear),
absent from the live menu. Reopen if a ≤2h family reappears in active status.

## 4. External scan (change detection only; no claim imported)

- **Kalshi changelog** (`docs.kalshi.com/changelog.md`, read 2026-12-08): API-shape only —
  `value_dollars`/`revenue_dollars` on settlements, price-optional amends, subaccount rename,
  decimal order entry for Metals/Energy/Indices slipping to 2026-12-15. **No fee, no LIP, no maker
  program change.** Nothing for us.
- **Reddit / forums:** host-blocked (scanner health `EMPTY`, pullpush returned nothing usable). No
  forum claim to transfer-test today.
- **GitHub:** 39 items in the corpus, top scorers are link lists and cross-venue arb scanners
  (`danaszova/spreadradar`, 1 star) — nothing with a mechanism we lack.
- **arXiv, three read, all rejected or parked:**
  - *The Pairing Bias* (2611.41622, 2026-11-30) — **rejected: no transfer.** Its population is on-chain
    AMM token pairs (hub volatility import, exit sharing), not CLOB event contracts.
  - *Bounds on Trading Exposure in Event Contracts* (2612.10349, 2026-12-07) — position-limit /
    influence arithmetic on Kalshi event contracts. Read-only context for influence risk, no rule.
  - *NoLBERT Calls It* (2611.41813, 2026-11-30) — **parked as the only economically large claim in
    weeks:** an LLM reading prior earnings calls, added to the Kalshi **mentions** price a week before
    the call, earns **+5.4¢/contract after fees, t=3.7** on later calls. Transfer test fails today on
    population (we hold zero Kalshi mentions tape, no transcript pipeline) — it is a *new lane*, not a
    filter on this one. Refutation if built: forward +5.4¢ not reproduced on our own quote data, or
    the mentions spread + fee eats it.

## 5. Lane B shipped: an instrument variable that lied

The new maker-rebate block printed **nothing** on first run. Cause: the `$100-tier tenor` block
reassigned the module-level `filled` list inside its loop (`filled = [r for r in settled if ...]`),
leaving every later block reading the **last bucket's** legs — the empty `unknown` bucket. Renamed to
`tf`; the tenor block's own output diffed **idempotent** before/after (`tenor block unchanged`), and the
rebate block now prints. This is the second time a shadowed name in this file hid a population; any
block added below line ~490 would have reported on 0 legs rather than failing.

Revert: `git revert <commit>`.

---

## Ranking — where a dollar of attention goes next

1. **Exit policy (the only open measurable).** 40 filled exits, hold-to-resolution +$446 vs realized
   −$330 (gap +$776, CI spans zero). Needs 40 *new* filled exits ≈ 9 weeks, lands before go-live.
   Refutation: forward delta ≤0 with a clustered CI excluding zero.
2. **V2-era sports flow (3.9 fills/day).** The only class still producing fill evidence; +34.3% but
   −21.1% ex-top-3, so it is tail-carried, not edge. Nothing to change until n grows; refutation of
   "sports pays" is the same cell read with ex-top-3 ≤0 at n≥50.
3. **Kalshi mentions signal (new lane, read-only).** Largest external claim on record, zero data on
   disk. Only worth a build if the operator wants a second venue with a signal lane.
4. **Maker rebates — closed today.** 0.52% of cost at top tier; cannot fund a maker lane.
5. **Kalshi LIP — closed.** 1 of 7,716 above gate, outside quote coverage, measured net 155× below gate.

**What would change the answer tomorrow:** a filled cell reaching n≥50 with ex-top-5 ROI>0 and a
clustered CI low >0, or 40 new filled exits resolving the sign of §1.
