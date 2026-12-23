# No change: one leg moved the book (+$10.06), the stamped fee turns −14.8% gross into −18.6% net, and v82 freezes item 2 rather than resolving it

http://192.168.1.10:3013/drafts/profit-research-20261223

**Date:** 2026-12-23 08:10 CST · **RuleSet in force:** v82 (created 02:02:01Z — `standardMaxOpenPositions` 1300 → 263, a **one-field** change from v81) · **Entry:** 36
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:10 CST), `scripts/profit-research-20261223.py` (new today, **17/17 self-checks PASS**), `scripts/profit-maker-arm-read.py --since 2026-11-15`, `scripts/lip-ledger.py --fetch`, `scripts/ml-observe-read.py`
**Basis (unchanged for the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **this is GROSS of the fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). **Basis added today (not a change to the series):** `net = realizedPnl − feeUsd − feeExitUsd`, stamped on 514/514 filled legs — see §3.

---

## 0. The one paragraph

**No RuleSet change.** The filled book moved **+$10.06 on 1 leg**: a dota2 main-lane leg opened 12-22 19:32Z at px 0.3304, clip $4.96, → +$10.06. Book **514 legs / $6,793.84 / −$1,002.31 / −14.80% CI [−38.7, +17.4]** (prev 513 / −$1,012.37 / −14.90%). The day's one new lens was already established by the 07:40 review: `realizedPnl` is **gross**, and the stamped taker fee is **$264.17 = 3.89% of the fill-confirmed book's dollars at risk**, taking the book to **−$1,266.48 / −18.64% CI [−42.6, +13.7]** and ex-$100 to **−7.68%** from −4.30% — the fee is a quarter again on top of the entire gross loss. What changed on the approved path: **v82 applied at 02:02Z** (STANDARD's open-position cap 1300 → 263 = paused, 0 filled legs under it yet, 2 open B200 legs); the swarm +25 is re-keyed to ≥3 distinct wallets in code. **Item 2 is now frozen, not answered** — STANDARD is paused at 0/10,289 adjudicated (day 36) and its attainable ceiling was 6.4% against a 60% gate, so the question-class profit claim (+$6,169 all-time, all unadjudicated) will simply never be tested unless STANDARD is unpaused. Everything else is flat or closed: LIP 0 of 8,157, item 1 post-cutover 27.5% (2.86 fills/day → 70 d), ML observe 0 of 15. External: no venue fee or incentive change; the US Congress passed a bill banning death/war event contracts on CFTC-regulated venues (12-21) — **our book holds 0 filled legs in that class**, so it is a menu/regulatory watch item, not a P&L item.

---

## 1. The measurement

**Filled book: 514 legs / $6,793.84 / −$1,002.31 / −14.80%, CI [−38.7, +17.4]. Prev 513 / −$1,012.37 / −14.90%. Δ +1 leg, +$4.96 cost, +$10.06.**

- **Δ identity:** 1 new verdict (12-22 22:02Z, `dota2-v2-z10-2026-12-22-game1`, px 0.3304, clip **$4.96**, **main** lane, B200) = +$10.06; late-settled **0**; 0 $100-clip legs. By vertical: esports 1, everything else 0.
- **Ex-$100:** 491 / $4,493.84 / −$192.46 / **−4.30%**, CI [−24.1, +17.9]; ex-top1 −10.3% · ex-top3 −17.2% · **ex-top5 −21.9%** · ex-top10 −28.7%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **80.8% of the gross filled loss**; **0 open**; forward clock **6/40**; no fill since 11-27.

**Filled by band (0 of 5 clear the standing bar; none changed sign):**

- 0.00–0.10: n=24 −72.1% CI [−99.9, −2.9] (7 of 24 are $100-clip) · 0.10–0.20: n=51 −4.0% CI [−67.8, +80.1]
- 0.20–0.40: n=217 (was 216) −5.9% CI [−27.2, +16.8] · 0.40–0.60: n=110 −4.2% CI [−25.3, +17.6] · 0.60–0.80: n=112 +2.8% CI [−10.8, +15.7]

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged 10 days**, no verdict since 12-13
- **sports:** 240 / $2,652.23 / +$844.78 / **+31.9% CI [−25.9, +95.9]**, win 45.0% vs be 34.9%, **ex-top3 −20.1% CI [−43.1, +10.0]** (tail-carried)
- **esports:** 173 (was 172) / $2,136.15 / **−$855.73 / −40.1% CI [−61.5, −12.4]**, win 37.0% vs be 54.3%
- **other:** 44 / $449.03 / −$206.97 / −46.1% CI [−74.2, −1.8] — a 26-token residue

**Fill-adjudication coverage by lane (settled legs):** B200 **1,571 / 3,618 = 43.4%** · STANDARD **0 / 10,289 = 0.0% — day 36** · attainable ceilings 29.5% / 6.4% (both < 60% gate) · question forward flow **1 leg/7d** (B200 0, STANDARD 1).

**RuleSet eras (stamp = `createdAt`), filled legs:** v78 53 / $309.28 / −$120.41 (−38.9%) · v79 1 / −$20.00 · v80 0 · **v81 2 / $9.92 / +$5.10** (the −$4.96 leg and today's +$10.06 leg) · **v82 0**. Pooled v78+ **56 filled / $339.20 / −$135.31 / −39.9%**.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — flat, still closed on its own refutation clause.** 791 dispatches / 276 analysable / 50 sell-side = **18.1%** (1.32/day → 200 legs in 152 d). Post-12-11 cutover **36/131 = 27.5%** (prev 36/129 = 27.9%), **2.86 fills/day → 70 d**; pre-cutover 14/145 = 9.7%. Post-cutover by vertical: **esports 36/98, sports 0/25, other 0/7, question 0/1** — still esports-only and ~2.3× short of the 6.7/day bar.
2. **STANDARD fill adjudication — 0.0% day 36, and now FROZEN by v82.** No new information is accruing on this item while STANDARD is paused; the 07:40 pre-registration on main-vs-short-TTR is the replacement measurement. Question-class flow is 1 leg/7d (STANDARD).
3. **$100 clip cap:** 0 open, forward clock 6/40, no fill since 11-27. Dormant.
4. **ML objective re-point:** observe **12,862 obs / 3,699 markets** (prev 12,794 / 3,684), 12,804 settled, baseline net ROI **−5.821%**, **0 of 15** tests clear zero, NOT ESTABLISHED.
5. **LIP:** live menu **8,157** (prev 8,125); **0 above gate**; max live ceiling **0.010729** (`KXAAAGASM-26DEC31-3.40`, 24h, pool $515, 1.22× below); measured ledger **0.0000799 $/contract-hour** over **90,514 counted hours** (782 programs) = **164× below gate**. **CLOSE** stands.

**Executed since yesterday (not mine to propose):** v82 STANDARD pause, swarm +25 re-key to ≥3 distinct wallets (`b331225d`).

---

## 3. Today's new lens — the fee on the fill-confirmed book

Every number in the 35-entry series is gross of the taker fee. Re-running the same 514 legs on `net = realizedPnl − feeUsd − feeExitUsd` (stamped on 100% of them):

- **all filled: $6,793.84 / gross −$1,002.31 (−14.80%) → fee $264.17 → net −$1,266.48 (−18.64%)**, CI [−42.6, +13.7]
- **ex-$100: gross −$192.46 (−4.30%) → fee $152.78 → net −$345.24 (−7.68%)**
- **$100 clip: gross −$809.85 (−35.2%)** → the clip is still the book; the fee is spread almost entirely over the small legs (ex-$100 carries 58% of the fee on 66% of the cost)
- **Read it as a fixed cost, not a discovery:** 3.89% of dollars at risk on a book whose point estimate is −14.8%; the fee is 79% of the ex-$100 gross loss. It does not change any band's sign or the ranking, and it makes the "flat gross" language from this morning's review *worse* net (−0.8% → an un-laned live-era read, §5 of `profit-recs-20261223`).
- **Not yet wired:** nothing live reads `netPnl()`; `FEE_NET_LEDGER` is unset — already raised at 07:40, not re-proposed here.

---

## 4. Venue and external scan (change detection only)

- **Polymarket changelog** (`docs.polymarket.com/changelog.md`, read 08:15 CST): newest still **Dec 15** (positions `metadata`). No fee, incentive or endpoint change since the 12-11 price-history removal.
- **Kalshi changelog** (`docs.kalshi.com/changelog.md`, read 08:15 CST): newest **Jan 7 2027** (margin/settlement-balance forward entry), then the **Dec 24** batch (read-host routing, 409 `order_in_progress`, RFQ detail permissions). **Maker fee still 0; no incentive-program or fee change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, 14:15Z): 238,425 rows / 236,237 usable, live menu **8,157**, **0 above gate**, historic 53,059/236,237 (22.5%) all in the 15-minute families, which are still absent from the live menu. Nothing reopens.
- **US policy — new and material to the venue menu, zero to this book:** Congress cleared a bill (Monday 12-21) banning CFTC-regulated venues (Kalshi, Polymarket US) from **death / assassination / terrorism / war / military-operation** event contracts; it now goes to the President — BBC, 2026-12-22, `https://www.bbc.com/news/articles/c6y88941pj2vo` (HN 12-22T07:45Z). **Transfer check (§4 of script):** 25 settled deduped legs match the war/death keyword set = 0.4% of legs, $379 of $81,118 cost (0.5%), and **0 of them filled** — 21 are esports `kill-over` lines, the geopolitical ones are four unfilled question legs (us-x-iran ceasefire $100 unfilled −$16.27; china-x-taiwan military clash $8.80 +$0.26). **No P&L path; watches Kalshi's market menu, not our lane.**
- **arXiv q-fin.TR:** one new paper since 12-19 — **2612.36065** (2026-12-22) *Online Queue-Position Estimation from Level-2 Order Books Using Level-3 Supervision*. Population: 71 US equities + CME ES futures; no prediction-market data. Its mechanism claim bears on item 1's book arm: with no L3 feed, queue position is unobservable and fixed queue-fraction heuristics are what every L2 backtester assumes; a single L2-observable signal (cancel size matched against recent additions) cuts median position error 6.57% → 2.98%. **Read-only hypothesis, not an import** (we keep book snapshots, not L3; the book arm is 49 legs). Transfer test if ever taken up: recompute the book-arm hit rate under a cancel-size-aware queue model and see whether maker@bid moves off 6/49 = 12.2%.
- **GitHub:** **shivam-mehrotra/prediction-market-calibration** (MIT, created 2026-12-23 00:02Z) — 13 days of Kalshi **15-minute BTC/ETH** order books, **2,002 settled markets**, 8 pricing models vs the market midpoint: **every model is worse** (Brier gap +0.0037 to +0.0058, intervals excluding 0, resampled by market, not snapshot). Transfer fails on all three counts (class we do not trade, Brier not net ROI, no fill model) — but it is independent corroboration that the LIP-qualifying 15-minute family has no forecasting edge over its own mid. Also **klintworthbowthorpe/prediction-rule-diff** (created 2026-12-23 08:14Z, **no licence** → read-only) — offline settlement-rule regression tester; nothing to use now.
- **Community:** Reddit Atom feeds **403** on all three subs (day 6); SSRN search 403. HN Algolia surfaced only the BBC bill story. No claim from a forum supports a rule.
- **Carried, unchanged:** Kalshi 35-day lookback; cross-venue arb last measured $208.60 aggregate (12-22) < $300.

---

## 5. Ranking

1. **No RuleSet change today.** Nothing in the fill-confirmed book clears the standing bar (0 of 5 bands, CI low ≤ 0 everywhere), the one positive vertical is tail-carried (sports ex-top3 −20.1%), and the fee is a deterministic negative on top. **Refuted by:** any filled band (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds).
2. **Nearest scheduled read — the December esports vintage cell:** n=100 / $743.77 / **−$105.40 / −14.2% CI [−48.6, +24.8]**, ex-top5 **−0.1%**. 50 legs short of its n≥150 re-open bar; inflow 57 legs/7d = **8.1/day → ~6.1 days**. If it turns CI-negative at n≥150 it earns a *new* vintage-conditioned pre-registration, nothing more.
3. **The 07:40 pre-registered bar (main-vs-short-TTR, net-of-fee excess, next 100 filled main legs):** my filled main-lane legs opened since 12-09 = **55** (my lane label is a reason-string match and its pre-v78 default is `main`, so it is not comparable to the live-era non-swarm cut — tracked here only as flow, the 07:40 script is the authoritative reader). **Refuted by:** CI low ≤ 0 at n=100.
4. **Net-basis forward sample:** v81+ filled = **2 legs** ($9.92, +$5.10), v82 era **0 filled**. 100 filled legs on the NET basis is the read that would let a band be judged against its own fee hurdle.
5. **Item 5 (LIP) closed** — 0 of 8,157 live above gate, measured 164× below. **Unlock:** a live program with ceiling ≥$0.0131.
6. **Item 1 closed** — 27.5% post-cutover, 2.86 fills/day, esports-only. **Unlock:** ≥6.7 sell-side fills/day.
7. **Item 2 frozen by v82** — its 60% gate was already structurally unreachable (ceilings 6.4% / 29.5%); it reopens only if STANDARD is unpaused, and its question-class profit claim stays unverified until then.
8. **Carry-forward, no action:** $100 clip dormant (6/40); v78+ pooled at 56 filled legs; policy bill a menu watch item; fee/net ledger wiring already in the inbox.

---

## 6. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-research-20261223.py`** (new) — the day's derivations: delta identity incl. late-settled, RuleSet eras on `createdAt` (v78–v82) plus the one-field v81→v82 diff assert, the **fee/net basis** on the filled book and ex-$100, lane split, legs opened under v81/v82, the war/death policy transfer check, item 1 cutover split, LIP and ML blocks. **17/17 self-checks.** Read-only (`mode=ro`).
- No production code touched today. Nothing to revert.

---

## Reproduction

```
python3 scripts/profit-path-research.py                       # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261223.py                   # 17/17 self-checks PASS
python3 scripts/profit-maker-arm-read.py --since 2026-11-15   # 18.1% / 1.32 per day
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
.venv-ml/bin/python scripts/ml-observe-read.py                # NOT ESTABLISHED, 0/15
```
