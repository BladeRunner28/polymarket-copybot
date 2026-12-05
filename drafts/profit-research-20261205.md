# Profit research — 2026-12-05 (entry 18)

**Headline: item 2's 60% gate is unreachable by construction, so it should be closed — not
waited on.** Only **29.3%** of C-200's question legs and **6.2%** of STANDARD's can ever receive
a fill verdict (opened after the L2 epoch AND on a market the recorder mapped), and forward
question flow is **6 legs/week across both lanes = 6.7 years to the booth's own 300-leg gate**.
The class that carries the claimed profit cannot be adjudicated by the instrument we have, at any
horizon. The filled book is unchanged in substance: **374 legs / $5,672 / −$794.79 (−14.0%)**, ex-$100 **+0.4%**, no cell
passes the bar. **No rule change is justified today.**

Instruments: `scripts/profit-path-research.py` (extended today with the item-2 gate arithmetic and
forward-flow sections), `scripts/profit-residual-read.py` (re-run, unchanged). Every number below
re-runs from those two files.

Basis (all figures): cost = `simulatedPositionSize` (dollars at risk); pnl = `realizedPnl`,
`status IN ('closed','resolved')` (TR-15 OR); `isDemo=0`; dedupe = first leg per
bot|wallet|market|outcome; clock = **entry vintage**; CI = **market-clustered** bootstrap, 2,000
draws, seed 20261204. **Gross of taker fees** — the book has never booked one; measured drag is
2.4–2.9% of notional (see §5). Attainable-coverage figures use the L2 epoch 2026-08-31T12:45Z and
the recorder's asset map (18,195 markets).

---

## 1. What moved since 12-04

- Filled class: **374 legs / $5,672 / −$794.79 (−14.0%)**, CI [−42.8, +22.7]. Yesterday 373 /
  $5,652 / −$774.79. The delta is **one $20 sports clip that lost in full** (−$20.04). No new
  $100 fill in **8 days** (last: `nba-mia-nyk`, 11-27).
- ex-$100: **351 legs / $3,372 / +$15.06 (+0.4%)**, CI [−24.8, +30.1], ex-top-5 **−23.0%**.
  Yesterday +$35.06 on 350. The $20 loss is the whole move.
- $100 cohort unchanged: **23 legs / $2,300 / −$809.85 (−35.2%)**, 2 wins of 23; forward clock
  still **6 filled of 40**, zero $100 entries after v75.
- Question and esports filled cohorts are frozen, not merely negative: question's newest verdict
  is **13.1 days old** (11-22), esports' 1.2d. Their CIs exclude zero (question −50.4%
  [−73.3, −17.3]; esports −54.5% [−77.2, −21.3]) but they describe a closed cohort, not current
  flow.
- Sports (the only live filled vertical) is +35.8% all-time on 217 legs ($875) but **−$457
  ex-top-3**, and its last-7d PnL is **−$159.95 on 29 legs** vs +$163 on 40 legs on 12-02. That
  flip is window composition (profitable legs aged out), not a change in the strategy — the 7d
  window is not a trend series.

## 2. Item 2 is answerable today, and the answer is NO — by construction, not by waiting

The approved item says: *"if ≥60% of the question-market legs tape out as filled at non-negative
ROI, the profit is real."* Measured on the deduped settled book:

- **C-200 question**: 885 legs, $10,794 at risk, **+$4,685**. By fill status: filled 55 legs
  **−$776**; unfilled 64 **+$1,109**; **NULL 766 +$4,352**. Post-L2 654; on a mapped market 259;
  stamped 119. **Attainable coverage 29.3%** even if every bookable leg were adjudicated.
- **STANDARD question**: 2,077 legs, $25,043, **+$1,462 — 100% NULL**. Post-L2 431; mapped 129;
  stamped 0 in the DB. **Attainable coverage 6.2%.**

Read the gate either way and it fails:

- *as class coverage*: 29.3% (C-200) and 6.2% (STANDARD) are both below 60%, permanently;
- *as fill rate among stamped legs*: C-200 question fill rate is **46.2%** (55/119) and its
  filled ROI is **−50.4%**, so the non-negative-ROI clause fails too.

The STANDARD booth is **not** broken: today's runs stamp **229 of 234 in-scope legs (97.9%)** into
`data/standard-fill-stamp-*.jsonl`. The problem is scope — the booth's anchor is 2026-10-29, so its
in-scope population is **2.2% of the 10,500-leg STANDARD book**. The DB's "0 of 10,190" is merge
lag (Lane A, waiting); the 60% gate is not.

**Forward flow closes the last escape hatch.** Legs *decided* in the last 7 days: C-200 163
(question 2), STANDARD 42 (question 4) — **6 question legs/week**, 6.7 years to 300 legs. There is
no future window in which this class becomes evaluable. Item 2 has been reported as "waiting" for
over two weeks on a measurement that can never arrive.

Recommendation (Lane A, before/after): **close item 2 as answered NO.**
- *Before*: item 2 open; the standing rule is "no new predictors until fill adjudication covers
  the class that carries the profit"; day count 19; the merge held out as the unlock.
- *After*: item 2 closed. The question-class NULL PnL (**$5,814**: C-200 $4,352 + STANDARD $1,462)
  is declared permanently unprovable and must not be credited by the ladder if it still is. New
  predictors are gated by their own bar (n ≥ 50, ex-top-5 > 0, clustered-CI low > 0), not by an
  unsatisfiable one.
- *Refuted by*: a **tape-based** adjudicator (venue public trades, not our L2 book) stamping ≥60%
  of those NULL legs as filled at non-negative ROI. That is a different instrument and would be
  new evidence; the book arm cannot do it.
- *Cost*: 0 code. Closing a card and, separately, a booking decision if the NULL credit is still
  live.

## 3. The path — deltas only

1. **Maker shadow: no forward writer; the thesis is refuted where it can be measured.** The
   11-22 union read stands: booked +$1,380.67 on $14,412 (+9.6%) vs fill-aware −$896.40, delta
   **−16.3pp, CI [−33.2, −1.2]** (873 markets). At the mid, 0/32 STANDARD question legs were
   reachable (11-24). Nothing new today.
2. **STANDARD adjudication:** in-scope 234, stamped 229 (97.9%); DB merge still 0/10,190. See §2 —
   the measurement exists; the merge only relabels.
3. **$100 cap:** v75 live; 6 filled of 40 forward, 0 new entries since 12-02. Closed book, right
   answer.
4. **ML re-point:** no fill/adverse-selection model exists on disk; the daily ML run still scores
   the outcome model against a gate it has never cleared (AUC bar 0.729 vs price, unchanged).
   Unexecuted, not refuted.
5. **LIP:** fresh feed 238,025 rows, **9,694 live programs, 0 above gate, max live ceiling
   $0.010729 = 0.82× the $0.0131 gate**. Best *measured* program ceiling $0.00112/contract-hour —
   **11.7× below** the gate; net of adverse drift **+$0.0000816**. `DECISION: CLOSE` unchanged.

## 4. External — change detection only

- **Polymarket changelog** (docs.polymarket.com/changelog.md, fetched 12-05): newest is **Dec 4,
  2026** — Data API additions: `GET /v2/positions/snapshot` (end-of-day positions with cost basis
  and mark source, for tax exports), `event_title`/`group_item_title` on `/v2/positions`,
  `sort_by=AVG_PRICE` (400 on CLOSED/REDEEMABLE_LOST rows), and UMA state on `/v2/resolutions`.
  **No fee or liquidity-program change.** Protocol V2 (Dec 1) open risk unchanged: still **zero**
  crypto/finance/commodities legs opened since 12-01, so V2 support remains untested, not refuted.
- **Kalshi changelog** (docs.kalshi.com/changelog.md, fetched 12-05): Dec 3–10 entries are API
  surface, not economics — `value_dollars`/`revenue_dollars` on settlements (the legacy cent
  fields round sub-cent payouts down to 0; we read no portfolio endpoints), `GET /dlp_programs`
  (bid-based DLP, needs bidding/selection — not a $25-clip lane), `allowed_leg_misses` on combos,
  SBE binary WebSocket, FIX amend/cancel details. **No fee change; maker fee remains 0** on
  standard series. Nothing here changes a keyless read or a rule.
- **Forums:** Reddit `.rss`/`.atom` still **403** from this host (15th day). No forum claim used.
- **arXiv q-fin.TR** (25 newest, fetched 12-05): one Polymarket paper — *Political Orientation and
  Participation in Prediction Markets* (arXiv:2611.29576, 11-22): 1.14B transactions, 3.1M
  wallets, 764k events; 1% of wallets = 79.2% of volume, large-stake Trump/Harris wallets allocate
  similarly, small-stake ones diverge. Descriptive network structure, no fill model, no rule —
  **not transferable**. *Settlement Observability under CFTC Section 16.03* (arXiv:2612.01108,
  12-01) is an audit-identification framework; no venue latency, no rule.
- **GitHub (MIT, read-only candidates):**
  - `Neel-Sh/kalshi-bot` (MIT, pushed 11-28): maker-side, post-only bids on the favourite side.
    Its measured priors **corroborate two of ours**: forecast models do not beat these markets
    (weather Brier 0.143 vs 0.110; BTC 15m vol 0.1638 vs 0.1615, −2¢/contract), and **BTC 15m
    maker is −12¢/contract when fills are conditioned on adverse moves** — the same adverse
    selection that closed our KXBTCD/KXBTC15M maker families on breadth (51.2% of tickers
    positive vs the 60% gate). Its one positive claim — weather favourites **50–95¢ at the bid
    +4.1–6.6%** (2,316 quotes, 9 cities, 75 days, z 2.7–3.8) — is a **hypothesis**, not an import:
    our own KXHIGHNY maker read is **+0.85¢/contract, CI [−0.66, +2.28]** (2,321 settled cells,
    174 tickers) — positive, underpowered, consistent with their short sample.
  - `ThierryTheories/btc-event-fair-value-pricer` (MIT, pushed 12-01): Deribit-implied fair value
    for Polymarket daily BTC binaries. README is one line, no published numbers, no results —
    read-only, no prior yet.
  - `RasmusCodes/prediction-markets` (MIT, ★6): simulator + AMM + backtester + an empirical paper
    on Kalshi/Polymarket. Lab, not a strategy.

## 5. The ranking (what is left, by evidence × dollars)

1. **No tradeable edge — this is still #1.** Zero cells pass n ≥ 50 + ex-top-5 > 0 +
   clustered-CI-low > 0. The best positive powered-ish cell is **0.40–0.60: n=77, +$18.71 on
   $98**, ex-top-5 **+$10.9**, CI [−2.4, +39.6] — positive in mean *and* tail but on **$1.27
   average clips**; at $25 clips it is worth ~$2/day, and the CI includes zero.
2. **Fee avoidance — $15.21/day (30d book, `profit-band-funnel.py`) / 2.4–2.9% of notional.** The
   largest single number on the board, and it is a cost, not a profit pool. Both ways to avoid it
   fail: Polymarket maker is −16.3pp (adverse selection), Kalshi maker is 0/3 families through the
   breadth gate.
3. **Weather-favourite maker (Kalshi) — the only external prior that is positive and not yet
   refuted on our data.** Our KXHIGHNY read: +0.85¢/contract, CI [−0.66, +2.28]. Next measurement
   would be a pre-registered 30-day forward shadow on the 22-city family at a declared fill rule;
   refuted by pooled EV ≤ 0 or < 60% of city-tickers positive at n ≥ 2,000 fills.
4. **LIP — $0.** 0/9,694 live, best measured ceiling 11.7× below gate. Closed.

## 6. What would justify a change next

1. A tape-based adjudication of the NULL question legs (≥60%, non-negative ROI) — the only thing
   that reopens item 2.
2. A fill-confirmed cell reaching n ≥ 50, ex-top-5 > 0, CI low > 0 — none exists; the instrument
   prints `survivors: NONE` every run.
3. A pre-registered weather-maker forward read clearing its own gate — a hypothesis today.
4. A post-12-01 crypto/finance order that dispatches and never fills — the only evidence that
   Protocol V2 support is real work.

Verdict: **no change is justified today.** The day's one decision-grade result is that item 2's
gate cannot be met, so the honest move is to close it and let new-predictor work be judged on its
own bar.
