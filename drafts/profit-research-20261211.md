# Profit research — 2026-12-11

**Instrument:** `scripts/profit-path-research.py` (numbers §1) + `scripts/standard-fill-stamp.ts`
(numbers §2–3). Both committed. Every figure below re-runs from them.

**Basis (unchanged):** cost = `simulatedPositionSize` (dollars at risk, not notional);
PnL = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR); `isDemo=0`;
dedupe = first leg per (botId, walletAddress, marketId, outcome); clock = entry vintage
(`openedAt`), never settlement date; CI = market-clustered bootstrap (resample markets).

---

## 1. The provable book — delta only

| measure | today | 12-10 | delta |
|---|---|---|---|
| fill-confirmed | 400 legs / $5,987 / **−14.5%** CI [−42.5, +19.4] | 391 / −15.0% | +9 legs, +0.5pp |
| ex-$100 clip | 377 / $3,687 / **−1.5%** CI [−23.9, +23.7] | 377 / — | unchanged |
| $100 clip | 23 / $2,300 / **−35.2%** | 23 | **93.5% of the filled loss** |
| question (filled) | 56 / $1,551 / **−50.2%** CI [−73.1, −18.5] | 56 | unchanged |
| esports (filled) | 80 / $1,489 / **−54.1%** CI [−76.1, −23.2] | 80 | unchanged |
| sports (filled) | 226 / $2,540 / **+35.2%** CI [−23.6, +108.4], ex-top-3 **−18.9%** | 226 | unchanged |

- The $100 clip's share of the filled loss rose from 63% (11-17 path doc) to **93.5%** only
  because everything else nets to −$56; it is not a new loss.
- The two losing verticals now both exclude zero on the clustered CI. The one positive
  vertical does not survive removing three legs. That is the whole filled book.
- New verdicts in 24h: 13 legs (4 filled, 9 unfilled), −$9.97. Nothing structural.

**Coverage by lane:** BANKROLL_200 39.9% all-time (recent vintages 87.5–100%);
STANDARD **0% in the ledger (day 24)** — and §2 is why that number is now misleading.

---

## 2. The find — STANDARD books the mid, and the mid is not buyable

The STANDARD fill booth has crossed its own pre-registered gate for the first time:
**488 book-stamped legs** (gate 300) out of 1,123 post-L2 legs (43.5% coverage), 243/249 in
the current scope. Read at the row the module itself calls honest — *first snapshot, no
waiting, no hindsight*:

- the booked price sits **within 0.5c of the mid on 70.9%** of legs and equals the **ask on
  only 8.6%** → STANDARD books `entryPrice = currentPrice`, and `currentPrice` is the mid;
- the best ask at that instant is **+0.777c above the mid** (mean spread 1.55c), and the
  first ask is **+1.028c worse than the booked price** — at-or-better on **9.6%**, worse by
  ≥1c on 36.1%;
- cost of that, priced per leg (shares = size / booked price, so it is the real dollar hit):

| band | n | ask-vs-mid as % of cost |
|---|---|---|
| 0.00–0.10 | 35 | **+15.2%** |
| 0.10–0.20 | 57 | **+5.9%** |
| 0.20–0.40 | 138 | +2.2% |
| 0.40+ | 258 | +1.2% |
| **all** | **488** | **+3.02%** (median +0.5c; not tail-driven) |

What that does to the lane that "carries the profit", applying the measured rate to the
lane's own cost (a rate, not a per-leg recomputation — the 488 stamped legs are $7,191
against the lane's $10,161 of 90-day cost):

- **90-day STANDARD: +1.8% (+$182 on $10,161) → −1.2% (−$125)**
- **all-time STANDARD: +7.2% (+$8,426 on $117,558) → +4.1% (+$4,876)**
- on the 463 settled stamped legs themselves: **+7.0% → +2.8%**; question subset
  **+10.5% → +3.0%**

So the central finding now has its missing half: the class that carries the profit was
never measured, and the first measurement says **half to two-thirds of its edge is the
half-spread it books itself at**. This needs no new predictor.

**Caveat that travels with the number:** "attainable" is reachability, not a fill — a best
ask at our level means a seller was willing there, ignoring queue and size. And 30-60m
min-ask is hindsight; only the first-snapshot row is what a taker could take now.

---

## 3. The booth's verdict contradicts itself (Lane A proposal, no code changed)

`evaluateRefutation` reads `summary.total`, i.e. the **30–60m max-hindsight** bucket:

- 30–60m: mean (attainable − mid) **−1.16c**, median **0.00c** → prints **"NOT REFUTED"**
- first snapshot: mean **+0.25c**, median **0.00c** → inside the card's own ±0.3c band
  → the same test **would fire REFUTED**
- `firedOnMedian: true` is already returned alongside `fired: false`

Because min-ask is monotone in window width, the verdict is decided by which bucket you
pick, not by the market: widen the window and "the gap is real" is guaranteed. Proposal:
report the verdict at **both** rows (additive field `refutation.bookFirstSnapshot`), keep
the existing key unchanged, and let the user decide which is the card's statistic. One-line
diff; not shipped today because it changes a published verdict (Lane A).

---

## 4. Approved path — deltas only

1. **Maker-vs-taker shadow** — day 24/30. On 565 unique intents since 11-17: the flat level
   was reached within 1h on **51 (2.12/day)** against the 6.7/day the card needs; **sell-side
   reach 0/565**. Refutation stands; window closes 12-17.
2. **STANDARD fill adjudication** — **MOVED** (this is the day's news): the booth now stamps
   488 legs at 43.5% coverage of post-L2 flow. The ledger still reads 0% because the booth
   is read-only by design. Question-class ceiling is unchanged: 29.4% attainable (C-200
   question legs) and 6.3% (STANDARD question legs) against a 60% gate → the gate as written
   is unreachable and item 2 should be re-scoped to "a rate on the attainable population",
   not closed as worthless.
3. **$100 clip cap** — in force; no new $100 fill since 11-27; forward clock **6 filled
   settled of 40, all −100%** (−$600). Nothing to do but keep accruing.
4. **ML objective re-point** — unchanged today (0/15 hits, every quintile negative; not
   re-measured). No new evidence either way.
5. **Kalshi LIP** — re-read in full today: **7,538 active programs, 0 above $0.0131,
   max ceiling $0.002305 (5.7× below gate)**, 0 windows ≤2h. Still CLOSE.

---

## 5. Outside the book

- **Polymarket, 2026-12-11:** `GET /prices-history` and `POST /batch-prices-history` now
  return **410 Gone**; use Data API `GET /v2/prices-history`
  (https://docs.polymarket.com/changelog.md, read 2026-12-11). Migration had been done
  everywhere except `scripts/profit-fill-tape.py` — two live call sites (24h reachability,
  1-minute re-check) were failing silently and printing "sample returned no data".
  **Fixed, verified, committed** (`b9c06a48`).
- **Polymarket, 12-09/12-14/12-18/12-29:** hash→`""` and max-only pUSD approvals on 12-29,
  `epoch`/`seq` with NEX on 12-14, crypto taker delay 150→100ms on 12-18. None touches a
  price we book; the L2 recorder does not read `hash` (checked).
- **Kalshi changelog:** 2026-12-17 entries are spec/error-model, `strike_period` omission,
  `functional_strike` removal and `limit` clamping — **no fee, no LIP, no incentive change**
  (https://docs.kalshi.com/changelog.md, read 2026-12-11).
- **GitHub (read-for-ideas):** `Pablozh123/prediction-market-terminal` (MIT, updated
  2026-12-11) publishes an independent book with the same defect: "the order response's
  `price` field is the cap, not the fill" → log-reconstructed +$288.67 vs wallet-reconciled
  +$175.09 (post-mortem 2026-07-18); and market-making PnL "loses to staleness, not to
  spread width" with fill-model sign unidentified. Transfer: same venues, same population,
  but their order-response price is a cap and ours is a mid — the mechanism transfers, the
  40% magnitude does not. Corroboration only; no rule imported.
- **arXiv q-fin.TR (last 24 listings):** nothing new that touches the book; 2612.12087
  (adverse selection and fill timing, 12-07) is already on the ledger. 2612.10372 (cost-aware
  inventory control in RFQ) is a hypothesis for another day.
- **Community:** Reddit `.rss`/`.json` blocked from this host today (0 bytes / "Blocked"),
  so there is **no community channel** in this run. Stated as a gap, not as "nothing found".

---

## 6. Ranking

**1. Charge the half-spread in STANDARD's booking (item 2b).** *Hypothesis:* the lane's edge
is priced at a mid it cannot transact at. *Measurement:* 488 stamped legs, ask−mid 0.777c =
3.02% of cost (15.2% sub-0.10). *Decision rule:* ship a booking change that books the ask
(not the mid) once ≥300 stamped legs exist — the gate is met — and credit the lane at that
basis. *Refutation:* on the next 300 stamped legs, if ask−mid lands within ±0.3c on the
first-snapshot row, the mid is attainable, the haircut is zero and the change is void.
*Before/after:* 90-day lane +1.8% → −1.2%; all-time +7.2% → +4.1%. **Value: $307 per 90
days at current flow; $3,550 on the all-time book.**

**2. Report the booth's refutation at both windows (§3).** Methodology only, no money; it
decides whether "the gap is real" is a finding or an artifact of the widest bucket.

**3. Nothing else.** The $100 cap is in force and its post-approval sample is 6/40, all
losers — waiting, not acting. Maker-first is refuted at 2.12 reach/day vs 6.7 needed.
LIP pays $0 at 5.7× below gate. No new predictor: the profit-carrying class now has its
first fill measurement and it says the edge is execution, not forecast.

---

*Deliverable: this draft. Next unlock: 300 more stamped STANDARD legs with the question-class
ceiling stated as a rate (29.4%), which the booth already reaches.*
