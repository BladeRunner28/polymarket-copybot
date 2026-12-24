# No change: the day's 10 legs are all $4.96 dota2 fills (+$19.12), the book is −14.40% gross / −18.25% net, and the only thing on the clock is the Dec esports cell (n=110, ~4.7 days to its n≥150 read)

http://192.168.1.10:3013/drafts/profit-research-20261224

**Date:** 2026-12-24 08:10 CST · **RuleSet in force:** v82 (created 12-23 02:02:01Z — `standardMaxOpenPositions` 1300 → 263; **unchanged 30 h**) · **Entry:** 37
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:10 CST), `scripts/profit-research-20261224.py` (new today, **18/18 self-checks PASS**), `scripts/profit-maker-arm-read.py --since 2026-11-15`, `scripts/lip-ledger.py --fetch`, `scripts/ml-observe-read.py`
**Basis (unchanged for the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of the fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net basis (carried from 12-23): `net = realizedPnl − feeUsd − feeExitUsd`, stamped 524/524.

---

## 0. The one paragraph

**No RuleSet change.** The filled book moved **+$19.12 on 10 legs** — all esports, all **dota2**, all **$4.96** clips, all BANKROLL_200 (9 short_ttr, 1 main) — taking it to **524 / $6,843.46 / −$983.19 / −14.40% CI [−39.9, +16.3]** (prev 514 / −$1,002.31 / −14.80%). Net of the stamped fee ($265.90) the book is **−$1,249.09 / −18.25% CI [−43.7, +12.6]**, ex-$100 **−7.22%**. Standing cells unchanged: $100 clip 23 legs −$809.85 −35.2% = **82.4% of the gross loss**, 0 open, 6/40 forward; question 57 legs −50.4% CI [−73.0, −18.0]; sports +31.9% but ex-top3 −20.1%; STANDARD 0/10,289 adjudicated (**day 37**, frozen by v82); question forward flow **0/7d**. The one thing on the clock: the **December esports cell n=110** (−10.9%, ex-top5 **+2.7%**, 40 short of its n≥150 re-open bar at 8.6 legs/day → **~4.7 days**). On the approved path: **item 2 frozen** (0.0%), **item 1** 25.5% post-cutover (2.65/day → 75 d), **item 3** dormant, **item 4** 0/15, **item 5** 0 of 9,438 live above gate (168× below measured). The 07:50 brief's R1 (amend the main-lane bar before leg 1) is **pending** on the approvals page. External: no venue fee/incentive change; **no new arXiv or GitHub item changes any rule** — one pre-registered study landed today whose scored cross-venue result supports the *existing* "arb is sub-cost" line.

---

## 1. The measurement

**Filled book: 524 legs / $6,843.46 / −$983.19 / −14.40%, CI [−39.9, +16.3]. Prev 514 / $6,793.84 / −$1,002.31 / −14.80%. Δ +10 legs, +$49.62 cost, +$19.12 PnL.**

- **Δ identity:** 10 new verdicts (12-23 14:55Z → 12-24 13:19Z), 0 late-settled, 0 $100-clip. Every leg is BANKROLL_200, dota2, clip $4.96: 9 short_ttr + 1 main; 4 wins (+$12.12, +$8.08, +$10.06, +$18.62) and 6 full losses. Delta ROI **+38.5%** on $49.62 — 10 legs, not a sample.
- **Net basis:** fee $265.90 → **net −$1,249.09 / −18.25% CI [−43.7, +12.6]**; ex-$100 gross −$173.34 → fee $154.51 → **net −$327.85 / −7.22%**.
- **Ex-$100:** 501 / $4,543.46 / −$173.34 / **−3.80% CI [−23.8, +18.6]**; ex-top1 −9.8% · ex-top3 −16.5% · **ex-top5 −21.2% CI [−33.6, −7.7]** · ex-top10 −27.9%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **82.4% of the gross filled loss**; **0 open**; forward clock **6/40**; no fill since 11-27.

**Filled by band (0 of 5 clear the standing bar; none changed sign):**

- 0.00–0.10: n=24 −72.1% CI [−99.9, −2.9] (7 $100-clip legs in it) · 0.10–0.20: n=51 −4.0% CI [−67.8, +80.1]
- 0.20–0.40: n=227 (was 216) −4.9% CI [−25.9, +17.8] · 0.40–0.60: n=110 −4.2% CI [−25.3, +17.6] · 0.60–0.80: n=112 +2.8% CI [−10.8, +15.7]

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged 11 days**, no verdict since 12-13
- **sports:** 240 / $2,652.23 / +$844.78 / **+31.9% CI [−25.9, +95.9]**, win 45.0% vs be 34.9%, **ex-top3 −18.4%** (tail-carried)
- **esports:** 183 (+10) / $2,185.77 / **−$836.61 / −38.3% CI [−59.6, −12.2]**, win 37.2% vs be 53.5%
- **other:** 44 / $449.03 / −$206.97 / −46.1% CI [−74.2, −1.8] — 26-token residue

**Fill-adjudication coverage by lane (settled legs):** B200 **1,584 / 3,631 = 43.6%** · STANDARD **0 / 10,289 = 0.0% — day 37** · attainable ceilings 29.5% / 6.4% (both < 60% gate) · question forward flow **0 legs/7d** (B200 0, STANDARD 0).

**RuleSet eras (stamp = `createdAt`), filled legs:** v78 53 / −$120.41 (−38.9%) · v79 1 / −$20.00 · **v81 2 / $9.92 / +$5.10** · **v82 10 / $49.62 / +$19.12 (+38.5%)** (all 10 of today's delta). Pooled v78+ **66 filled / $388.82 / −$116.19 / −29.9%**; v81+ **12 / $59.54 / +$24.22**.

**Lane split (filled):** main 134 / $3,737.93 / −$1,190.31 / **−31.8% CI [−69.6, +21.1]** (net −36.30%) · short_ttr 390 / $3,105.53 / **+$207.12 / +6.7% CI [−18.7, +35.4]** (net **+3.47%**). Main-lane filled legs opened since 12-09: **56** (was 55).

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — closed on its own refutation clause, no change.** 805 dispatches / 286 analysable / 50 sell-side = 17.5% (1.28/day → 200 legs in 156 d). Post-12-11 cutover **36/141 = 25.5%** (prev 36/131 = 27.5%), **2.65 fills/day → 75 d**; pre-cutover 9.7%. Post-cutover by vertical: **esports 36/106, sports 0/26, other 0/8, question 0/1**. Still esports-only and ~2.5× short of the 6.7/day bar.
2. **STANDARD fill adjudication — 0.0% day 37, frozen by v82.** 263 open STANDARD positions exist but 0 new adjudication; question-class flow 0/7d.
3. **$100 clip cap:** 0 open, forward clock 6/40, no fill since 11-27. Dormant.
4. **ML objective re-point:** observe **12,958 obs / 3,729 markets** (prev 12,862 / 3,699), 12,884 settled, baseline net ROI **−5.721%**, **0 of 15** tests clear zero, NOT ESTABLISHED.
5. **LIP:** live menu **9,438** (prev 8,157); **0 above gate**; max live ceiling **0.010729** (`KXAAAGASM-26DEC31-3.40`, 24h, pool $515, 1.22× below); measured ledger **0.0000782 $/contract-hour** over **94,666 counted hours** (782 programs) = **168× below gate**. **CLOSE** stands.

**Approvals state:** 1 pending — the 07:50 R1 (amend the main-lane bar: exclude swarm-boosted legs, add a 60-day supply stop). Not re-proposed here.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (`docs.polymarket.com/changelog.md`, read 08:20 CST): newest still **Dec 15** (positions `metadata`). No fee, incentive or endpoint change since the 12-11 price-history removal.
- **Kalshi changelog** (`docs.kalshi.com/changelog.md`, read 08:20 CST): newest **Jan 7 2027** forward entry; the **Dec 24** batch (read-host `external-api-read.kalshi.com`, 409 `order_in_progress`) is the one already reported 12-23. **Maker fee 0 on standard series; no incentive-program or fee change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, 14:1xZ): 239,787 rows / 237,596 usable, live menu **9,438**, **0 above gate**, historic 52,566/237,596 (22.1%) all in the 15-minute families still absent from the live menu. Nothing reopens.
- **GitHub — new and on-topic: `Savi-Swar/prediction-markets`** (MIT, created 2026-12-24 05:50Z, prereg freeze 2026-12-24). Pre-registered Kalshi/Polymarket study, three questions; Q2/Q3 scored on held-out windows with a second independent implementation:
  - **Q3 cross-venue no-arbitrage band:** 491,363 matched minutes (38 FOMC bucket pairs, 400 NBA + 300 NFL pairs): median |d| **0.5–0.7c**, 95th pct 1.5–1.8c, game-pair violations **0.17%**, settlement disagreement **0/867**. C1 **out**: FOMC violations 20.2% — 94% of those minutes are in buckets priced within 5c of 0/1, median violating edge **0.4c vs 0.2c** cost, 86% of edges ≤1c; pricing resolution risk at the rule-of-three bound removes every FOMC violation.
  - **Q2 news absorption:** CPI/jobs/FOMC move the next-meeting market vs placebo (median |M| 1.23bp vs 0.09bp, p=4.2e-8), τ50 2 min, τ90 11 min, Polymarket ≈ Kalshi (5 releases).
  - **Q1 (favorite-longshot, Kalshi maker vs taker, replicating Bürgi-Deng-Whelan 31.46% taker / 9.64% maker loss)** — **not yet scored**. That is the only part of this repo that bears on item 1 and it is a watch item, not evidence.
  - **Transfer review:** their population is matched FOMC + NBA/NFL pairs across Kalshi/Polymarket — a class we do not trade cross-venue — and they observe trades, not books (no fill model). It therefore cannot open a lane; it **corroborates the existing "cross-venue arb is sub-cost" finding** ($208.60 aggregate measured 12-22 vs $300 bar) with an independent, fee-and-lockup-aware measurement, and it is a caution against reading near-certain FOMC bucket gaps as arbitrage.
- **arXiv q-fin.TR:** one new paper since 12-22 — **2612.39489** (2026-12-23) *Loss-Versus-Rebalancing for Proprietary AMMs: A Local-Time Comparison with Constant-Function Market Makers*. Population: on-chain PropAMMs/CFMMs on Ethereum; LVR = half the price's local time against the depth measure; re-centring turns LVR into a per-window charge (Bachelier strangle). **No prediction-market CLOB, no fill model, no transfer** — read-only; nothing to import for the maker arm.
- **GitHub noise:** ~15 repos created 12-23/12-24 with a tracking URL in the description (`194-242-56-10.sslip.io`) — spam/honeypot, ignored. `punkrock77-eth/hubal-agent` (MIT, read-only scanner, "edge not proven") and `StaRKCrypto/prediction-market-quant` (MIT, Kelly/arb math) offer no measurement to transfer.
- **Community:** Reddit Atom feeds **403** on all three subs (day 7); HN Algolia shows nothing new since the BBC death/war-contracts bill (12-22), already measured at 0 filled legs.
- **Carried, unchanged:** Kalshi 35-day lookback; cross-venue arb $208.60 aggregate (12-22) < $300.

---

## 4. The clock — the one cell approaching a re-open

**December esports vintage (fill-confirmed, deduped): n=110 / $793.39 / −$86.28 / −10.9% CI [−46.2, +27.1], ex-top5 +2.7%** (prev n=100, ex-top5 −0.1%). It is 40 legs short of its pre-registered n≥150 re-open bar; inflow 60 legs/7d = **8.6/day → ~4.7 days**. If it turns CI-negative at n≥150 it earns a *new* vintage-conditioned pre-registration, nothing more. **Refuted by:** CI spanning zero at n≥150 — then the esports cell is noise and no pre-registration is written.

---

## 5. Ranking

1. **No RuleSet change today.** Nothing in the fill-confirmed book clears the standing bar (0 of 5 bands, CI low ≤ 0 everywhere), the one positive vertical is tail-carried (sports ex-top3 −20.1%), and the fee sits on top (net −18.25%). **Refuted by:** any filled band (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds).
2. **Nearest scheduled read — Dec esports n=110 → n≥150 in ~4.7 days** (see §4). **Refuted by:** CI low ≤ 0 at n≥150.
3. **The 07:50 R1 is pending, not duplicated here** — the main-lane bar needs the swarm exclusion and a supply stop before leg 1 is counted (1 pending on the approvals page).
4. **v82 forward sample:** 10 filled legs, +$19.12 (+38.5%) — encouraging, far too small to read; 100 filled net-basis legs remains the read that lets a band be judged against its own fee hurdle.
5. **Item 5 (LIP) closed** — 0 of 9,438 live above gate, measured 168× below. **Unlock:** a live program with ceiling ≥$0.0131.
6. **Item 1 closed** — 25.5% post-cutover, 2.65 fills/day, esports-only. **Unlock:** ≥6.7 sell-side fills/day.
7. **Item 2 frozen by v82** — 0.0% day 37; its 60% gate was already structurally unreachable (ceilings 6.4% / 29.5%). Reopens only if STANDARD is unpaused.
8. **Watch item, no action:** Savi-Swar Q1 (Kalshi favorite-longshot maker-vs-taker) when scored; $100 clip dormant (6/40); v78+ pooled 66 filled legs; fee/net ledger wiring already in the inbox.

---

## 6. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-research-20261224.py`** (new) — dynamic RuleSet frontier read (no hard-coded version), the full 12-23→12-24 delta identity with lane labels, fee/net basis, band/vertical/esports-month CI, coverage, forward flow, item 1 cutover split, LIP and ML blocks. **18/18 self-checks PASS**, read-only (`mode=ro`).
- No production code touched; nothing to revert.

---

## Reproduction

```
python3 scripts/profit-path-research.py                       # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261224.py                   # 18/18 self-checks PASS
python3 scripts/profit-maker-arm-read.py --since 2026-11-15   # 17.5% / 1.28 per day
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
.venv-ml/bin/python scripts/ml-observe-read.py                # NOT ESTABLISHED, 0/15
```
