# The 07:40 sizing proposal does not survive the fill-confirmed basis — and the one filled cell that grazes the bar is seed-fragile and $1.32/clip

http://192.168.1.10:3013/drafts/profit-research-20261214

**Date:** 2026-12-14 08:10 CST · **RuleSet in force:** v77 · **Entry:** 27
**Instruments (committed with this file):** `scripts/profit-path-research.py`, `scripts/profit-research-20261214.py` (new today), `scripts/profit-delta-daily.py`, `scripts/lip-ledger.py`
**Basis everywhere:** cost = `simulatedPositionSize` (dollars at risk); pnl = `realizedPnl`, status IN (closed,resolved) (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap, 2,000 draws, seed 7 (latter) / seed-robustness section.

---

## 1. The finding

**The 07:40 review's Lane A proposal — ×2 clip on C-200 short-TTR 0.60–0.80 — rests on an outcome-basis read (+8.72pp excess, CI [+2.77,+14.36]). On the fill-confirmed basis, the same cell is +5.2% ROI (n=100, $807.35 at risk, +$42.06, CI [−9.2, +18.3], ex-top3 +2.8%): positive point estimate, indistinguishable from zero.** It would need ~699 filled legs (7× the current sample) at that ROI to exclude zero. Doubling the clip doubles risk on a cell whose provable ROI cannot be told from zero.

## 2. The book today (no rule change)

- **Filled all:** 429 legs, $6,299.35 at risk, −$920.65, **−14.6%**, CI [−41.5, +19.5]. Prev day 416 / −14.7%. Delta **+13 legs, −$6.75** (14 new verdicts, −$26.70; one leg dropped by dedupe re-basing: core 415).
- **Ex-$100 clip:** 406 legs, $3,999.35, −$110.80, **−2.8%**, CI [−25.1, +22.7] (prev −2.6%). The sign is negative at every ex-top-N: ex-top1 −9.5%, ex-top3 −17.2% (CI [−32.4, −1.5]), ex-top10 −29.2%.
- **$100 clip:** 23 legs, $2,300, **−$809.85, −35.2% = 88.0% of the filled loss.** Last fill 2026-11-27; forward clock still **6 of 40** ($600 lost, 0 wins); zero new $100 entries since approval.
- **Verticals:** question 57 legs, $1,556, **−$784, −50.4%** CI [−73.0, −18.0] (newest verdict 0.8d); esports 100 legs, $1,701, **−$798, −46.9%** CI [−70.5, −17.3]; sports 232 legs, $2,613, +$859, +32.9% CI [−26.1, +98.8] but **ex-top3 −19.8%**; other 40 legs, −$198, −46.1%.
- **Coverage:** BANKROLL_200 1,410 of 3,457 settled (40.8%); **STANDARD 0 of 10,242 — day 27.**
- **Path items:** no movement. Item 1 (maker shadow) and Item 2 (STANDARD adjudication) unchanged; Item 3 closed 12-13; Item 4 unstarted; Item 5 LIP reopened the check only to close it again (below).

## 3. Pricing the 07:40 proposal on the filled basis

Band 0.60–0.80, short-TTR C-200, filled only — **n=100, $807.35, +$42.06, +5.2%, CI [−9.2, +18.3], ex-top3 +2.8%, $8.07/leg**.

By entry month (filled): Sep n=6 +31.6% · Oct n=13 +38.0% · **Nov n=57 −1.3%** · Dec n=24 +14.2%. The recent-vintage read is what the outcome-basis proposal is buying, on 24 legs.

Fill class of the same cell over all 593 settled legs: filled 100 · unfilled 246 · null 247. So the cell's outcome-basis profit is still ~83% unadjudicated/unfilled.

The neighbouring bands on the filled basis (short-TTR C-200) show where the fill-confirmed money actually sits:

- 0.00–0.10: n=13, +$50.85 (+20.0%), **ex-top3 −77.5%** — two legs carry it
- 0.10–0.20: n=24, +$121.99 (+26.1%), **ex-top3 −61.8%**
- **0.40–0.60: n=78, $102.80, +$23.48, +22.8%, CI [+0.9, +45.0], ex-top5 +11.3%**
- 0.60–0.80: n=100, +$42.06 (+5.2%), CI [−9.2, +18.3]

## 4. The one cell that grazes the standing bar — read it with both hands

**Standing bar: n≥50 AND ex-top5>0 AND clustered CI low>0. Today one cell passes it for the first time: short-TTR C-200 0.40–0.60** (n=78, +22.8%, CI [+0.9,+45.0], ex-top1 +18.2%, ex-top5 +11.3%, fill class 78 filled / 119 unfilled / 315 null).

Why it does not ship:

- **Seed-fragile:** CI low > 0 on only **14 of 20** bootstrap seeds (range −1.5 to +1.9).
- **Economically nil:** cost/leg $1.32 (v73/v77 band factor), so +22.8% = **+$0.30/leg**; total cell +$23.48.
- **One vintage:** 61 of 78 legs are October; Sep n=16 is −49.4%; Dec has 1 leg.

So: still **no filled cell a sizing change can be built on**. The 0.40–0.60 cell is the first candidate worth re-reading weekly (n and seed stability), not a lever.

## 5. Venue and external change detection

- **Polymarket changelog:** unchanged since 12-11 (newest: `/prices-history` 410). **Today 15:00–16:00 UTC is the NEX cutover** carrying market-feed `epoch`/`seq` (announced 12-09). `scripts/record-l2.ts` has no `book.hash`/`seq` consumer, so no prep needed; re-check the L2 log after 16:00 UTC. Dec 18 crypto taker delay 150→100ms, Dec 29 `book.hash` → `""` (both already known).
- **Kalshi changelog:** unchanged (newest Dec 17: margin orders `subaccount`, `strike_period` omission, deprecation flags). No fee or incentive change. Maker fee still 0 on standard series.
- **Kalshi LIP** (`lip-ledger.py --fetch`, re-read not assumed): live menu **6,658** active+upcoming programs, **0 above the $0.0131 gate**, max ceiling **0.010729** on a $515 pool (KXAAAGASM-26DEC31-3.40). Measured ledger **0.0000903 $/contract-hour = 145× below gate** → **CLOSE** stands.
- **arXiv q-fin.TR:** new **2612.18365** (2026-12-11) "Market Making and Informed Trading: Leakage of Information and Adverse Selection" — a theory result that a maker who quotes conditionally on a private toxicity signal leaks it and can *raise* adverse-selection cost. Design constraint on item 4 (a fill-toxicity signal used in quoting), not an import: monopolist-maker continuous-time model, no data, no prediction-market population.
- **Community/tooling:** Reddit blocked from this host again (r/Polymarket, r/Kalshi, r/algotrading RSS → blocked page). HN: Show HN **ProbPing** (12-10, fee-adjusted Polymarket–Kalshi spreads/resolution diffs) and an FT story on Polymarket's raise — neither changes a tradeable number. GitHub `qizwiz/juice-board` (Lean-verified cross-venue fee/edge pricer, Kalshi/Polymarket/US; **no licence → read-only**), read for ideas only.

## 6. Ranking (what to do, in order)

1. **No rule change today.** The only live sizing proposal (×2 on short-TTR 0.60–0.80) is not supported by the fill-confirmed standard: +5.2% CI [−9.2, +18.3], needs ~699 filled legs. If the user wants a fill-confirmed gate on that card: approve only when the filled cell's clustered CI low > 0; refuted if the filled cell's CI low stays ≤ 0 at n=300.
2. **Watch the 0.40–0.60 filled cell** (n=78 → weekly re-read): unlock = CI low > 0 on ≥18 of 20 seeds AND n≥150. Refuted if it flips negative on any seed above n=100.
3. **Item 2 (STANDARD 0% adjudication, day 27)** remains the largest unmeasured class — the whole $3,100 open book sits there; nothing else changes what can be proven.
4. **Item 5 closed** (0/6,658, 145× below gate).

---

## Reproduction

```
python3 scripts/profit-path-research.py             # 429 filled legs, CIs, coverage, verticals
python3 scripts/profit-research-20261214.py         # proposal cell on filled basis, survivors, seed robustness
python3 scripts/profit-delta-daily.py --hours 30    # today's delta legs
python3 scripts/lip-ledger.py --fetch && python3 scripts/lip-ledger.py
```
