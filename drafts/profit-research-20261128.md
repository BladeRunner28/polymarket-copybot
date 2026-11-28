http://localhost:3013/drafts/profit-research-20261128

# Profit research — 2026-11-28

**The fill-confirmed book's first positive read in ten days is one leg, and the loss that is still being booked sits in a cell that neither approved fix can reach.** Ex-$100 filled reads +5.8% today (was −2.2% yesterday); remove the single biggest win and it is −3.2%, remove five and it is **−20.8%, CI [−37.6, −3.9]**. Meanwhile six $100 clips booked *after* the 11-11 approval filled, all six went to zero, and 14 of the 16 settled post-approval $100 clips sat inside the 2–24h window (the two ≥24h legs never filled) — where the approved floor is measured **inert** (0 of 647 legs change admission) and the $25 cap that would have bound was **withdrawn** on 11-21.

Basis (unchanged): cost = `simulatedPositionSize` (dollars at risk); PnL = `realizedPnl`, `status IN ('closed','resolved')` (TR-15 OR); `isDemo=0`; dedupe first leg per (bot|wallet|market|outcome); clock = entry vintage; CI = market-clustered bootstrap, 2,000 draws. Instrument: `scripts/profit-path-research.py` (extended today: ex-top-N ladder, $100 forward clock, post-approval tenor split), `scripts/profit-tenor.py`, `scripts/lip-ledger.py`.

---

## 1. The measured book

- **filled: n=341, $5,268 at risk, −$637, −12.1%, CI [−44.3, +31.3]**
- delta vs yesterday: +13 legs, +$278 risk, +$135 PnL
- **$100 tier: n=23, $2,300, −$810, −35.2%, win 8.7% vs break-even 14.4%** — 127% of the filled loss
- **ex-$100: n=318, $2,968, +$173, +5.8%, CI [−21.2, +38.5]**

The tail ladder on that ex-$100 class, same basis, is the finding:

- ex-top1: −3.2% · ex-top3: −13.6% · **ex-top5: −20.8%, CI [−37.6, −3.9]** · ex-top10: −29.7%, CI [−44.2, −14.3]
- the whole positive is `nba-atl-bos total 196.5` at 6.9c, $20 clip, **+$268.02**

So yesterday's "the ordinary book has stopped losing" does not survive one leg being removed. It is the same longshot-payoff convexity that made the cheap band look positive: one 14× win on a $20 clip is the entire class.

Verticals (filled, all unchanged in composition except +2 esports, +3 sports legs):

- question: n=55, −50.4%, CI [−73.3, −17.3]
- esports: n=72, −55.4%, CI [−78.1, −22.1]
- sports: n=131, +91.9%, CI [−10.0, +196.4], **ex-top3 −3.6%**
- other: n=83, −27.7%

Bands: 0.00–0.10 n=19 −68.2% (1 win, ex-top3 −94.0%); 0.10–0.20 n=37 +2.4% but ex-top3 **−57.3%**; 0.20–0.40 n=139 −5.2%; 0.40–0.60 n=77 +19.1% CI [−1.3, +40.3]; 0.60–0.80 n=69 +7.1% CI [−9.9, +23.3].

**Read as a whole: no filled cell in this book has a positive ROI that survives its own top 10 legs.** That is now true of question, esports, sports, every band, and — on the live-era population — of the 72h–7d cell (+81.8% on 42 legs, ex-top10 −10.6%, one wallet 72% of the PnL) and the short-TTR channel (+13.2% on 424 legs, ex-top3 −0.5%, ex-top10 −10.4%, one wallet 88%).

## 2. The loss that keeps being booked, and why neither approved fix binds it

All $100 clips opened since the 11-11 approval (`scripts/profit-path-research.py` forward clock, entry vintage ≥ 2026-11-11T18:41Z):

- 17 legs booked / $1,700 · **6 filled settled, all −100%, −$600** · 10 unfilled booked at $0 · 1 open
- refutation sample for the cap: **6 of 40 filled**
- tenor at entry: **14 of the 16 settled legs are 2–24h, and all 6 fills are among them** · 3 legs ≥24h, none filled · 0 unjoined
- all are main-path Kelly legs (a sampled `reasonsJson` has no `Short-TTR lane` tag), i.e. exactly the pending card's cell

Two approved things were supposed to stop this, and both are measured dead:

- **The 2→24h floor is inert.** `data/ttr-floor-shadow.json` (fresh 13:20Z) says verdict FLIP, action **DO NOT APPLY**: the short-TTR lane rescue clears every leg in [2,72]h, so **0 of 647 band legs** change admission; the reach probe moves 0 of 22,464 grid cases. Raising the floor blocks nothing.
- **The $25 cap was withdrawn on 11-21**, because its residual after the floor (px<0.20, clip≥$60, ttr≥24h) was profitable. That hold condition still reads **+$113.8 on 17 legs (+6.7%)** today — so the withdrawal stands and the cap stays out.

What remains is the pending card `apr-profit-mainpath-short-tenor-clip` (main-path, 2–24h, clip ≥$60: 27 legs, $2,700, −$1,291.7, −47.8%, ex-top3 −18.0%, loss deepening as winners are removed). Today's six fills are six more legs of precisely that cell. **It is pending, so it does not ship from this lane.**

## 3. Progress on the approved path (deltas only)

- **Item 1, maker-vs-taker shadow:** no writer in the repo on day 7 (only `kalshi-maker-shadow-sim.py`). Nothing moved.
- **Item 2, STANDARD fill adjudication:** STANDARD still **0 of 10,095 (0%, 10th day)**; C-200 **1,071 of 3,118 (34.3%)**, 100%/day since 11-09. The booth is healthy — today **192 in scope / 188 book-stamped (97.9%), tape 0** — and the refutation needs 300 legs with a mid, so it is **NOT EVALUABLE at 188** (mean attainable-minus-booked −1.43c). The missing half is the Lane A booking merge, documented as waiting for the operator.
- **Item 3, $100 clip cap:** withdrawn 11-21 (above), 17 more clips booked since the original approval.
- **Item 4, ML objective re-point:** still outcome-modelled (`scripts/ml-train.py`, `ml-train-market.py`); no fill / adverse-selection target. Nothing moved.
- **Item 5, LIP:** re-fetched, **CLOSE** — see below.

## 4. External (every claim cited)

- **Polymarket changelog** (docs.polymarket.com/changelog.md, fetched 2026-11-28): newest entry **Nov 25, 2026** (`GET /market-clarifications`, already priced in the 11-25 read). No fee, endpoint or liquidity-program change since. The Nov 20 fee/rebate change was priced on 11-20.
- **Kalshi changelog** (docs.kalshi.com/changelog.md, fetched 2026-11-28): newest **Nov 27, 2026** — decimal order entry for the original 58 equities markets (Margin/perps, not prediction markets); Nov 26 entries are portfolio/margin/on-request-market plumbing. **No fee change and no incentive-program change on Predictions.**
- **Kalshi LIP, re-fetched 14:19Z** (`scripts/lip-ledger.py --fetch`, 236,069 usable programs): raw ceilings above $0.0131/contract-hour exist — 73,041 — but **72,110 of them are ≤2h windows**, and in the set that overlaps markets we actually quote (**514 programs**) the count above gate is **0** (tape arm 0 of 0). Measured economics on 232 counted-hour programs: **+$0.0000873/contract-hour net of adverse drift**, best measured program ceiling **$0.00112** = 11.7× below the gate. **DECISION: CLOSE.** Item 5's "0 of live" survives re-reading, with its mechanism now visible.
- **arXiv** (export.arxiv.org, q-fin.TR, newest-first): 2611.29576 (2026-11-22) — 1.14B Polymarket transactions, 3.1M wallets, 1% of wallets = 79.2% of participation. Useful as context for *why* a copy universe is concentrated, not as a rule (no fill model, no cost model). 2611.25762 (2026-11-19) — institutional rebalance execution game, not our lane. **Neither changes a decision.**
- **GitHub** (`api.github.com/search/repositories`, updated-desc): `shyameet/polymarket-lab` ranks wallets **by drawdown rather than profit** — read-only idea, parked: it is a new predictor, and the central finding forbids new predictors until fill adjudication covers the class that carries the profit.
- **Reddit:** host-blocked again (403 on `.rss`, 429 in a real browser). Community change-detection is unavailable from this host for a second consecutive day; no forum claim is used in this note.

## 5. Ranking — where money can actually be made

1. **Nowhere measured.** Every positive filled cell dies ex-top-10; every live-era positive cell dies ex-top-10 or at one wallet. The filled class is −12.1% with a CI spanning zero, and the point estimate has been negative for ten consecutive days.
2. **Cost and selection on the main-path 2–24h clip cell** (−47.8%, n=27, loss deepens ex-top3) is the only lever whose delta CI excludes zero. Pending approval; the correct proposal is that card, not the withdrawn cap and not the inert floor.
3. **Fill adjudication is the gate on everything else.** 188 of 300 STANDARD stamps exist; the profit claim cannot be settled before 300.

## 6. Negative result

**No change is justified today.** Nothing in the approved path can be executed as written (item 1 has no writer, item 2's merge is operator-gated, item 3 is withdrawn, item 4 is unstarted, item 5 is closed by measurement), and no external fact moved.

The measurement that would unlock one: **(a)** the STANDARD stamp reaching 300 legs with a mid (~4.4 new STANDARD legs/day → ~3 weeks), which turns item 2 from NOT EVALUABLE into PASS/FAIL; or **(b)** the operator approving `apr-profit-mainpath-short-tenor-clip`, whose before/after is already priced on three fill bases.
