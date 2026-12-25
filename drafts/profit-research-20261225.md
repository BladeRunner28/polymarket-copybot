# No change: the book moved −$6.25 on 6 legs, and the day's only real news is external — Kalshi's maker-vs-taker gap scored at 33.7pp, and it says a maker still loses on the cheap tail

http://192.168.1.10:3013/drafts/profit-research-20261225

**Date:** 2026-12-25 08:10 CST · **RuleSet in force:** v82 (created 12-23 02:02:01Z — unchanged 54 h) · **Entry:** 38
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:10 CST), `scripts/profit-research-20261225.py` (new today, **18/18 self-checks PASS**), `scripts/lip-ledger.py --fetch`, `scripts/ml-observe-read.py`
**Basis (unchanged for the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of the fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net basis: `net = realizedPnl − feeUsd − feeExitUsd`, stamped 530/530.

---

## 0. The one paragraph

**No RuleSet change.** Filled book **530 legs / $6,873.26 / −$989.44 / −14.40% CI [−38.0, +17.1]** (prev 524 / −$983.19 / −14.40%) — the delta is 5 new verdicts (−$5.75, four dota2 at $4.96 + one boxing main) plus 1 late-settled UNDER (−$0.50). Net of the stamped fee ($267.02) the book is **−$1,256.46 / −18.28% CI [−41.9, +13.3]**, ex-$100 **−7.33%**. Nothing in the fill-confirmed book clears the standing bar (0 of 5 bands, CI low ≤ 0 everywhere); the one positive vertical is tail-carried (sports +31.9% → **ex-top3 −20.1% CI [−43.1, +10.0]**); the $100 clip still carries **81.8%** of the gross loss with 0 open and 6/40 forward. Independently confirmed the 07:45 review's cap defect on the rows: **3 of 3** sub-0.20 legs opened since v81 book **$17.37** (cap $5.00; all three still unfilled, so no dollars lost yet) — that is a pending approval (`apr-rec-51b9d2983c5c`), not re-proposed here. Externally one item lands and it is a **caution, not an unlock**: Savi-Swar scored its Q1 (post hoc) — takers −42.03% vs makers −8.36% per contract, gap **33.67pp CI [30.81, 36.63]** — but makers still lose **63.09% on 1–10c** contracts, and dollar-weighted the gap vanishes. Our own sub-0.10 band ex-$100 is 17 legs / $400 / −$94.15 (**−23.5%**) — the same shape. `cadensmith04/kalshi-sports-efficiency` (no licence → read-only) separately finds Kalshi pregame sports calibrated (slope 0.988, CI [0.939, 1.036]) with a tail bias worth ~1c/contract that dies at 1c of slippage (deflated Sharpe p 0.56). Both **corroborate, neither transfers**.

---

## 1. The measurement

**Filled book: 530 / $6,873.26 / −$989.44 / −14.40%, CI [−38.0, +17.1]. Δ +6 legs, +$29.80 cost, −$6.25 PnL.**

- **Δ identity:** 5 new verdicts (12-24 16:08Z → 21:54Z, −$5.75 on $24.81; 4 esports + 1 sports-main) + 1 late-settled (12-25 04:55, `bknbl-new-tas-…-total-181pt5` UNDER, verdict 12-18 04:25, −$0.50). All BANKROLL_200, all clipped $4.96–4.99.
- **Net basis:** fee $267.02 → **net −$1,256.46 / −18.28% CI [−41.9, +13.3]**; ex-$100 gross −$179.59 → fee $155.63 → **net −$335.22 / −7.33%**.
- **Ex-$100:** 507 / $4,573.26 / −$179.59 / **−3.90% CI [−24.7, +17.6]**; ex-top1 −9.8% · ex-top3 −16.6% · **ex-top5 −21.2%** · ex-top10 −27.9%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **81.8% of the gross filled loss**; **0 open**; forward clock **6/40**; no fill since 11-27.

**Filled by band (0 of 5 clear the standing bar):**

- 0.00–0.10: n=24 −72.1% CI [−99.9, −2.9] (7 of them $100-clip legs; **ex-$100: 17 legs, $400, −$94.15 = −23.5%**)
- 0.10–0.20: n=51 −4.0% CI [−67.8, +80.1] · 0.20–0.40: n=232 (was 227) −5.1% CI [−25.4, +17.3]
- 0.40–0.60: n=111 −4.3% CI [−25.6, +16.7] · 0.60–0.80: n=112 +2.8% CI [−10.8, +15.7]

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged 12 days**, no verdict since 12-13
- **sports:** 240 / $2,652.23 / +$844.78 / **+31.9% CI [−25.9, +95.9]**, win 45.0% vs be 34.9%, **ex-top3 −20.1%** (tail-carried)
- **esports:** 187 (+4) / $2,205.62 / **−$856.45 / −38.8% CI [−59.2, −13.5]**, win 36.4% vs be 52.9%
- **other:** 46 (+2) / $458.98 / −$193.38 / −42.1% CI [−71.5, +4.2] — 26-token residue

**Fill-adjudication coverage by lane (settled legs):** B200 **1,594 / 3,641 = 43.8%** · STANDARD **0 / 10,290 = 0.0% — day 38** · attainable ceilings 29.5% / 6.4% (both < 60% gate) · question forward flow **0 legs/7d**.

**RuleSet eras (stamp = `createdAt`), filled legs:** v78 54 / −$120.91 · v79 1 / −$20.00 · **v81 2 / $9.92 / +$5.10** · **v82 15 / $74.43 / +$13.37 (+18.0%)**. Pooled v78+ **72 / $418.62 / −$122.44 / −29.25%**; v81+ **17 / $84.35 / +$18.47**.

**Lane split (filled):** main 135 / $3,742.89 / −$1,176.22 / **−31.4% CI [−68.7, +21.1]** (net −35.88%) · short_ttr 395 / $3,130.37 / **+$186.78 / +6.0% CI [−18.0, +35.0]** (net +2.77%). Main-lane filled legs opened since 12-09: **57**.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — closed on its own refutation clause, no change.** 815 dispatches / 293 analysable / 51 sell-side = 17.4%. Post-12-11 cutover **37/148 = 25.0%** (prev 36/141), **2.54 fills/day → 79 d**; pre-cutover 9.7%. Post-cutover by vertical: **esports 37/112, sports 0/26, other 0/9, question 0/1**. Still esports-only, ~2.6× short of the 6.7/day bar.
2. **STANDARD fill adjudication — 0.0% day 38, frozen by v82.** Question-class flow 0/7d.
3. **$100 clip cap:** dormant — 0 open, 6/40 forward, no fill since 11-27. **Related, not this item:** the approved v81 **$5 sub-0.20** clamp is being defeated — 3 of 3 legs since v81 book **$17.37** (`dota2-navi-ch1` 12-24 16:49, `dota2-v2-yes` 12-24 17:55, `dota2-kalmy-navi` 12-25 02:10), all unfilled. Confirmed on the rows here; the fix is pending as `apr-rec-51b9d2983c5c` (07:45 review) and is **not** re-proposed.
4. **ML objective re-point:** observe **13,042 obs / 3,745 markets** (prev 12,958 / 3,729), 12,960 settled, baseline net ROI **−5.678%**, **0 of 15** tests clear zero, NOT ESTABLISHED.
5. **LIP:** live menu **8,923** (prev 9,438); **0 above gate**; max live ceiling **0.010729** (`KXAAAGASM-26DEC31-3.40`, 24h, pool $515, 1.22× below); measured ledger **0.0000762 $/contract-hour** over **98,645 counted hours** (782 programs) = **172× below gate**. **CLOSE** stands.

**Approvals state:** 6 pending in `data/approvals.json`, the one that bears on a live cap being `apr-rec-51b9d2983c5c`.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (`docs.polymarket.com/changelog.md` → redirects to `/changelog/predictions.md`, read 08:20 CST): newest still **Dec 15** (positions `metadata`). No fee, incentive or endpoint change since the 12-11 price-history removal.
- **Kalshi changelog** (`docs.kalshi.com/changelog.md`, read 08:20 CST): newest entries are forward-dated (**Dec 31 2026** `funding_amount` 6dp; **Jan 7 2027** settlement-balance definition); the **Dec 24** batch (dedicated read host `external-api-read.kalshi.com`) was reported on 12-23. **Maker fee 0 on standard series; no incentive-program or fee change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, 14:14Z): 239,350 rows / 237,159 usable, live menu **8,923**, **0 above gate**; the feed-wide 51,855 above-gate programs are all in the ≤2h families (68,201 rows, median ceiling 0.04) that are still absent from the live menu. Nothing reopens.
- **Savi-Swar/prediction-markets — Q1 now SCORED** (new commits 12-25 03:11Z; MIT). Q1 = the Kalshi favorite-longshot maker-vs-taker replication, **labelled post hoc** (the held-out pull was re-pinned after Kalshi returned "not found" for one event; their own rule reports it beside the pinned run):
  - population 30,004 markets / 24,416 pass filters / **51,971 snapshots**, closing 2025-09-01 → 2026-10-31, each snapshot giving one taker and one maker position.
  - **takers −42.03% per contract after fees (CI −44.06 to −40.02); makers −8.36% (−10.27 to −6.33); gap 33.67pp (CI 30.81 to 36.63), Holm p 0.0010.** Paper's window (Bürgi-Deng-Whelan) was 31.46% / 9.64%.
  - **makers lose 63.09% on 1–10c contracts** and gain 1.35–13.07% above that; **weighted by dollars the gap is gone** (+0.78% vs −0.71%, CI [−12.05, +5.15]); C0 (reproducing the paper's maker average) **failed** (−4.00% vs −9.64%).
  - **Transfer review:** population is Kalshi, not our Polymarket copy book; the maker leg is a synthetic counterparty to an observed trade (no queue, no fill probability), so it cannot support a rule here. It **corroborates item 1's direction** (a taker pays 33.7pp for crossing) **and adds a caution we cannot yet test in our own tape**: being a maker is not free money, and its loss concentrates in the cheap tail — which is where our own sub-0.10 filled band sits (−72.1% raw, **−23.5% ex-$100**).
- **cadensmith04/kalshi-sports-efficiency** (created 2026-12-24, **no licence → read-only**, no transfer): 33,898 settled Kalshi game markets (NBA/NFL/CFB/CBB/MLB), minute candlesticks at 24h/6h/1h/5m pre-start. Calibrated overall (logistic slope **0.988, CI [0.939, 1.036]**, 12,066 games); tail bias real but small — 95c+ favorites win **+2.5c/contract** vs priced, 5–10c longshots **−3.8c**, ~**1c net of fee**; a walk-forward of six frozen tail rules made **−$5 dev / +$428 partially-seen / −$40 forward week** on $10k, deflated Sharpe **p 0.56**, and **1c of worse execution removes it**. Same conclusion we hold: the residual bias is at or under the execution cost.
- **arXiv q-fin.TR:** two new since 12-24 — **2612.40535** (2026-12-24, auto-deleveraging fairness: perp/clearing, no prediction market) and **2612.40434** (2026-12-24, *The Price of Being Right*: a 769-page theory monograph on lower bounds for price informativeness, 133 Lean modules, no data or fill model). **Neither transfers** — no CLOB, no fill model, no population we trade; the monograph's "empirical protocol" is not measured here.
- **GitHub noise:** a cluster of repos created 12-24/12-25 carrying a tracking URL in the description (`194-242-56-10.sslip.io`) — spam, ignored. `maxwinnick/kalshi-forecast-accuracy` (FIN 342 class project), `Siriapps/prediction-market-engine` (C++20 order-book/paper sim), `FairVenue/prediction-market-settlement` offer no measurement to transfer.
- **Community:** Reddit Atom feeds **blocked again** (login wall served for all three subs, day 8); HN Algolia nothing new on polymarket since the BBC death/war-contracts bill (12-22).
- **Carried, unchanged:** Kalshi 35-day lookback; cross-venue arb $208.60 aggregate (12-22) < $300 bar.

---

## 4. The clock — still the one cell approaching a re-open

**December esports vintage (fill-confirmed, deduped): n=114 / $813.24 / −$106.12 / −13.0% CI [−46.0, +25.3], ex-top5 −0.2%** (prev n=110, ex-top5 +2.7% — it moved down on 4 legs). 36 legs short of its pre-registered n≥150 re-open bar; inflow 56 legs/7d = **8.0/day → ~4.5 days**. If it turns CI-negative at n≥150 it earns a *new* vintage-conditioned pre-registration, nothing more. **Refuted by:** CI spanning zero at n≥150 — then the esports cell is noise and no pre-registration is written.

---

## 5. Ranking

1. **No RuleSet change today.** 0 of 5 bands has CI low > 0, the positive vertical is tail-carried, and the fee sits on top (net −18.28%). **Refuted by:** any filled band (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds).
2. **`apr-rec-51b9d2983c5c` stays the pending item that matters** — the approved $5 sub-0.20 cap books $17.37 on 3/3 post-v81 legs; confirmed independently here, not duplicated. **Refuted by:** a post-fix sub-0.20 leg booking ≤$5.05.
3. **Nearest scheduled read — Dec esports n=114 → n≥150 in ~4.5 days** (§4). **Refuted by:** CI low ≤ 0 at n≥150.
4. **v82 forward sample:** 15 filled legs, +$13.37 (+18.0%) — small; 100 filled net-basis legs is the read that lets a band be judged against its own fee hurdle.
5. **Item 5 (LIP) closed** — 0 of 8,923 live above gate, measured 172× below. **Unlock:** a live program with ceiling ≥$0.0131.
6. **Item 1 closed** — 25.0% post-cutover, 2.54 fills/day, esports-only. **Unlock:** ≥6.7 sell-side fills/day. Its external support strengthened today (33.7pp gap) and so did its caution (makers lose 63% at 1–10c).
7. **Item 2 frozen by v82** — 0.0% day 38; ceilings 6.4% / 29.5% were always below its 60% gate. Reopens only if STANDARD is unpaused.
8. **Item 4 0/15** — unchanged; baseline −5.678%.
9. **Watch items, no action:** Kalshi-sports tail bias (~1c, dies at 1c slippage); $100 clip dormant (6/40); v78+ pooled 72 legs.

---

## 6. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-research-20261225.py`** (new) — yesterday's instrument advanced one day (cut 12-24T14:11Z, END 12-25T14:00Z), plus an **over-cap enumerator** for post-v81 sub-0.20 clips (prints each leg and turns the old "no sub-0.20 leg exceeds $5" check into a reported violation count, so a defeated cap reads as a count, not a red X). **18/18 self-checks PASS**, read-only (`mode=ro`).
- **`scripts/profit-research-ledger-append-20261225.py`** (new) — idempotent ledger write, entry 38.
- No production code touched; nothing to revert.

---

## Reproduction

```
python3 scripts/profit-path-research.py                       # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261225.py                   # 18/18 self-checks PASS
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
.venv-ml/bin/python scripts/ml-observe-read.py                # NOT ESTABLISHED, 0/15
```
