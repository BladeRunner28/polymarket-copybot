# Profit research — 2026-11-29 (entry 12)

**Basis (every figure below):** cost = `simulatedPositionSize` = **dollars at risk**;
PnL = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR); `isDemo=0`;
dedupe = first leg per (botId, walletAddress, marketId, outcome); clock = **entry vintage**
(`openedAt`), never settlement date; CI = market-clustered bootstrap (2,000 draws, resample
markets). Tenor = `MarketSnapshot.timeToResolution` at the last snapshot ≤ openedAt+15m.
Instruments: `scripts/profit-path-research.py`, `scripts/profit-fee-reprice-filled.py`,
`scripts/fill-price-truth.py`, `scripts/lip-ledger.py`, and new
`scripts/profit-cap-counterfactual.py`, `scripts/profit-delta-daily.py`.

---

## The finding: the $100 clip is not one thing — it is a tenor

| $100 filled legs (n=23, $2,300, −$809.85) | n | at risk | PnL | ROI | win / BE |
|---|---|---|---|---|---|
| entered **2–24h** from resolution | 15 | $1,500 | **−$887.71** | **−59.2%** | 6.7% (1/15) vs ~14% |
| entered **≥24h** | 8 | $800 | +$77.86 | +9.7% | 12.5% (1/8) |

Every dollar of the $100 tier's loss is in the short-tenor block, and the long-tenor
"positive" is one leg: the ≥24h cell is **−$474.37 ex-top-1** (a single +$552.23 win on
`atp-shevche-ruud-2026-11-11`).

That reconciles two facts that have been sitting in conflict for eight days:

- **2026-11-21:** the $25 cap was withdrawn because its residual cell
  (px<0.20, clip≥$60, **ttr≥24h**) read positive. It still is: n=8, +$77.86, +9.7% — the hold
  condition is met, and a 2–24h scope leaves it untouched.
- **Item 3 of the approved path:** the $100 clip carries ~127% of the filled loss. True — in
  the 2–24h block only.

So the two decisions do not contradict each other. They are the *same* cap scoped to
different tenors, and only the 2–24h scope is supported.

## What the decided card is worth, and its ex-top-N

The roadmap card "ship the **≥$60 / ttr 2–24h BLOCK** as an interim variance stop" is decided
and unshipped (`c200BandClipCaps` and any equivalent key are absent from RuleSet v73 and from
`src/`). Priced on the settled book:

- **Block** (drop clip≥$60 & ttr<24h): removes 15 legs / $1,500 / **−$887.71** → book
  **+$250.70 on $3,876.90 = +6.47%**.
- **Clamp** $100→$40, 2–24h only: de-risks $900 → **−$104.38 on $4,476.90 = −2.33%**.
- **Clamp** $100→$40, all tenors: de-risks $1,380 → −$151.10 = −3.78% (it also cuts the
  long-dated winner, which is why the scoped arm is better despite smaller de-risking).

Tail ladder on the post-block book: **+6.47% → −7.78% (ex-top-1) → −19.09% (ex-top-3) →
−25.29% (ex-top-5) → −32.44% (ex-top-10)**. The block buys drawdown, not edge — the $100 tier
is **per-contract fair** (n=18 resolved, gap −3.32c, CI [−11.94, +9.55], p_fair 0.556), so
removing it cannot add expected value. Quote it as a variance stop or not at all.

## The refutation clock cannot mature before go-live

6 filled $100 legs settled in 17.8 days since approval = **0.337/day**; the pre-registered
sample is 40 → 34 remaining → **ETA 2027-03-09**, while **go-live is 2027-01-02 (34 days out)**.
Item 3 as written is unfalsifiable on its own terms before the anchor date. It needs a
cheaper falsifier: *the 2–24h ≥$60 class returns to ≥0% on 25 filled legs post-rule* (25 fills
≈ 74 days at 0.337/day — still past go-live for a $100-only count, but reachable if the class is
counted at ≥$60 rather than at exactly $100).

## Today's levels (delta vs entry 11, same basis)

- **filled:** n **351** (was 341), cost $5,376.90 (+$108.90), PnL **−$637.01** (−$637.00),
  ROI **−11.85%**, CI **[−43.8, +28.1]**. Seven fresh filled verdicts, −$9.94, all sub-$25;
  **no new $100 fill** in 48h.
- **net of taker fee (live schedule since 11-20):** fee $158 = 2.94% of at-risk →
  **−14.79%**, CI [−46.6, +25.0]. Repricing worth +$45.3 (+0.84pp) on this book.
- **ex-$100:** n=328, +$172.84 on $3,076.90 = **+5.62%**, CI [−20.1, +37.0]; tail −3.1% /
  −13.1% / −20.0% / −28.6% at ex-top1/3/5/10 (ex-top5 CI [−36.0, −2.7] excludes zero).
- **verticals (filled, corrected today — see Lane B):** question 55 / $1,539 /**−50.4%**
  CI [−73.3, −17.3]; sports 197 / $2,179 / +46.8% (**ex-top3 −16.0%**); esports 73 / −53.9%;
  other 26 / −48.5%. No filled vertical is positive after its top 3.
- **coverage:** BANKROLL_200 **1,098 / 3,145 = 34.9%** adjudicated (354 filled);
  STANDARD **0 / 10,111 = 0.0%** (11th day). Today's stamp: 193 in scope, **193 book-stamped
  (98.0%)**, tape arm 0, gate 300 → **NOT EVALUABLE**; mean mid **−1.385c** (the attainable ask
  sat below our booked price: booking is conservative, not optimistic).
- **burn:** −$21.23/day gross on the 30-day intent clock, of which the $100 clip is −$26.99/day
  (the rest of the book is +$5.76/day).

---

## Progress on the approved path (deltas only)

1. **Maker-vs-taker shadow** — 0 legs, day 11 of 30, still no writer. Its own refutation fired
   2026-11-24 (0 of 32 mid-booked STANDARD legs were reachable). Recommend **closing** the item
   rather than spending 19 more days; the approval's refutation condition is already met.
2. **STANDARD fill adjudication** — stamp 188→**193** book-stamped of 197 in scope; still 0%
   merged into `fillStatus` in the DB. Gate 300 not met.
3. **$100 clip cap** — the field is still absent; today's tenor split shows the scope it needs
   (2–24h) and prices the decided block (+$887.71 ex post).
4. **ML objective re-point** — no change. Today's gate read (`data/ml1-gate-read.json`, 05:40):
   0 of 5 arms clears; entry_price AUC 0.7194 is the best arm, thesis 0.4967, copy_score 0.5443.
5. **LIP** — **CLOSE (8th reading):** live menu 8,416 programs, **0 above gate $0.0131**, max live
   ceiling **0.003282** (4.0x below); quote overlap 521 programs, best 0.001120; measured net
   **+$0.0000870/contract-hour** on 25,911 counted hours.

---

## Online (change detection only)

- **Polymarket changelog** (docs.polymarket.com/changelog.md, fetched 2026-11-29): newest entry
  still **2026-11-25** (market clarifications). The 11-20 fee/rebate block now spells out the
  maker-rebate tiers (0/3/7/10/15% of taker fee generated; $200k/30d floor vs our $7.4k maker
  volume) — no change, and still 0% for us. 12-14 CLOB deprecations unchanged; none of our paths
  call them. PolyBolt Chainlink-key requirement lands tomorrow (does not touch `record-l2.ts`).
- **Kalshi changelog** (docs.kalshi.com/changelog.md): newest entries 2026-11-27 (decimal order
  entry on equities/perps) and a scheduled 2026-12-03 note on `intra_exchange_instance_transfers`
  status. No fee, no liquidity-program, no prediction-market incentive change. The
  `incentive_programs?type=margin_taker_volume` taker program is dated 2026-09-10 and is
  **Margin/perps only** — population we do not trade, no account, no wallet attribution: no
  transfer.
- **arXiv q-fin.TR** (export.arxiv.org, 2026-11-29): newest since the last read are
  **2611.30584** (technical indicators, equity returns — no transfer to a price-only book) and
  **2611.24028** (algorithmic market making → rough volatility via the book). The latter is a
  hypothesis about market-maker flow, not an import; our maker question was settled empirically
  on 11-24 (0/32 fills at the mid).
- **Reddit** r/Polymarket, r/Kalshi, r/algotrading: **blocked, 7th day** (404 / 429 / 403
  interstitial on .rss and old.reddit). Community signal unsampled; no forum claim used.
- **GitHub** (`search/repositories?q=polymarket+OR+kalshi&sort=updated`): the updated-first page
  is all ★0 single-author dashboards/scrapers; nothing worth reading for ideas.

---

## Lane B fix shipped: the vertical label lied

`profit-path-research.py` and `profit-fee-reprice-filled.py` carried different `SPORTS` token
sets, so the same leg was "sports" in one instrument and "other" in the other. The whole NBA
block read "other". Fixed by unioning both sets in both files.

Before → after (filled cells, ROI unchanged per leg):

- sports: 138 legs / +84.9% / ex-top3 −5.4% → **197 / +46.8% / ex-top3 −16.0%**
- other: 85 / −26.5% → **26 / −48.5%**
- question, esports: unchanged (55, 73 legs).

Consequence for the record: the sports cell is **not comparable across 2026-11-28 and
2026-11-29** — the definition changed under it, and it was never a claim (ex-top3 negative
under both maps). Revert: `git revert <commit>` or restore the two token sets.

---

## Ranking — where money can be made (highest first)

1. **Ship the decided 2–24h ≥$60 block.** Hypothesis: the $100 tier's loss is a short-tenor
   artifact (all $888 of it sits at ttr<24h; the ≥24h cell is +9.7%). Measurement: block
   counterfactual +$887.71 on the settled book (→ +6.47%, ex-top-1 −7.78%). Decision rule: ship
   as a variance stop in the sizing path (`kellyMaxSizeUsd=100` is what produces the clips;
   `shortTtrSizeUsd=10` does not apply — these legs are main-path Kelly). **Refuted by:** the
   2–24h ≥$60 class returning ≥0% on 25 filled legs post-rule, or the block failing to reduce
   realized drawdown over 30 days vs a shadow arm.
2. **Early exits — the only provable negative left.** n=48 filled early exits, **−7.23c/share**,
   CI [−10.56, −5.37], p_fair 0.009, −$450 of the $637. It rejects fair-odds on its own
   population. Not on the approved path and no card carries it. **Refuted by:** hold-to-resolution
   counterfactual on the same legs beating the exit PnL (already read once at +$922 on its own
   class — needs re-read before any rule).
3. **STANDARD fill adjudication (item 2).** 98% book-stamped, 0% in DB, gate 300. This is what
   decides whether the +$6,169 question profit is real; mean mid −1.385c says booking is
   conservative on price, silent on fill.
4. **Maker shadow (item 1)** — close it, do not build the writer.
5. **LIP (item 5)** — CLOSE, 8th reading.
6. **ML re-point (item 4)** — no change; 0 of 5 arms clears, price is still the best model.

## Negative result

Nothing in the venue layer moved today, and no new predictor is justified: the filled class is
per-contract fair (p_fair 0.969) except the two mechanical boxes (short-tenor $100 clips,
early exits). The only new fact is the tenor split, which does not create a new rule — it
retro-fits the scope of a rule already decided.
