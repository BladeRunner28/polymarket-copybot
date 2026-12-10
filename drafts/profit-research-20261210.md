# Profit research — 2026-12-10

**Verdict: no rule change. Every revenue-side program on both venues is $0.00 at our flow, and
the rebate ladders that would have paid for the spread are 26x–141x out of reach. The only lever
left on the book is execution — and the measurement that unlocks it (STANDARD fill adjudication)
has been at 0.0% for 24 days.**

Instrument: `scripts/profit-path-research.py` (re-run for every figure here; today's addition is the
`REBATE TIER PROBE` block). Basis unchanged: cost = `simulatedPositionSize` (dollars at risk),
PnL = `realizedPnl` where status ∈ (closed, resolved) (TR-15 OR), `isDemo=0`, dedupe = first leg per
(bot, wallet, market, outcome), clock = entry vintage, CI = market-clustered bootstrap.

---

## 1. Measurement (changed basis: none — same script, same window definition)

| filled class | n | cost | PnL | ROI | clustered 95% CI |
|---|---|---|---|---|---|
| ALL fill-confirmed | 396 | $5,958 | −$856 | −14.4% | [−42.1, +22.3] |
| ex-$100-clip | 373 | $3,658 | −$46 | −1.3% | [−23.4, +25.2] |
| $100 clip | 23 | $2,300 | −$810 | −35.2% | (8.7% win vs 14.4% breakeven) |

Delta vs 12-09: **+5 legs, +$58 cost, +$30 PnL** — five small sports verdicts (newest 12-10T04:00Z).
The $100 tier did not move: same 23 legs, same −$809.85, **0 new entries since v75**, forward
refutation sample still **6 of 40** filled-settled (all six in the 2–24h tenor).

Verticals (fill-confirmed):

- **sports** 225 / $2,531 / **+$903** / +35.7%, CI [−21.7, +104.1] — **ex-top-3 −18.6%**, CI [−42.1, +10.3]
- **question** 56 / $1,551 / **−$779** / −50.2%, CI [−73.1, −18.5] — newest verdict 1.4d old
- **esports** 79 / $1,484 / **−$800** / −53.9%, CI [−76.3, −22.9]
- **other** 36 / $391 / −$180 / −45.9%

The $100 clip now carries **95%** of the filled loss (was 91% yesterday) because today's new legs were
small wins. Nothing in that is a trend: it is the same 23 legs against a slowly growing denominator.

Fill-adjudication coverage (the standing hole):

- BANKROLL_200: **1,344 / 3,391 = 39.6%** (100% on every vintage since 11-25)
- STANDARD: **0 / 10,213 = 0.0% — 24th consecutive day**

Item 2's 60% gate remains unreachable by construction: attainable coverage 29.4% (C-200) / 6.2%
(STANDARD); forward question flow **5 legs/7d → 8.1 years** to the booth's own 300-leg gate.

---

## 2. Approved path — deltas only

1. **Maker-vs-taker shadow** — unchanged; still refuted on fill scarcity (0.6–2.2 fills/day vs the
   6.7/day the card needs). Today adds external corroboration, §3.5.
2. **STANDARD fill adjudication** — no movement (0.0%, day 24). Item closed as *answered NO* on
   12-05; reopening needs a new adjudication path, not more waiting.
3. **$100 clip cap** — enforced in practice: 0 new $100 entries since v75; refutation sample 6/40.
4. **ML objective re-point** — no movement. §3.4 is the first paper that makes the fill/toxicity
   target concrete, but the instruction stands: do not fund a predictor before adjudication covers
   the class that carries the profit.
5. **Kalshi LIP** — re-read, still CLOSE (§3.3).

---

## 3. Today's external items, each priced

### 3.1 Polymarket rebate ladders are $0 at our flow — NEW measurement

Both programs pay **0% below $200,000 of 30-day weighted volume** (`wV = size × (1−p)`, fee-paying
trades only). Source: docs.polymarket.com/programs/taker-rebates.md and maker-rebates.md, read 2026-12-10.

| 30d population | legs | cost | wV | fee paid | tier | rebate |
|---|---|---|---|---|---|---|
| provable (filled) | 158 | $2,649 | $1,828 | $81.87 | none | **$0.00** (109x short of Gold) |
| all legs (ceiling) | 753 | $11,201 | $7,791 | $356.09 | none | **$0.00** (25.7x short) |

Even if the ladder were reached, Gold's 10% is **0.28pp of cost** — an order of magnitude below the
5–30pp execution gap it would have to pay for. This closes "the fee drag can be bought back by venue
rewards": it cannot, at any tier we could plausibly reach.

### 3.2 Kalshi `GET /dlp_programs` — new endpoint, empty

docs.kalshi.com changelog, 2026-12-10: new keyless endpoint listing Designated Liquidity Provider
programs. Probed `api.elections.kalshi.com/trade-api/v2/dlp_programs` → `{"bidding_periods":[],
"incentivized_series":[]}`. **0 bidding rounds, 0 incentivized series.** It is also a selected-DLP
program (application + quoting obligations), not a retail reward — no path for a $10-clip book.
Value today: **$0.00**.

### 3.3 Kalshi LIP — re-read, CLOSE stands

`scripts/lip-ledger.py --fetch --schedules`, fetched_at 2026-12-10T14:15:49Z:

- live menu (active+upcoming): **9,201 programs, 0 above $0.0131** (0.0%); max live ceiling
  **0.010729** (a new 24h AAA-gas program, $515 pool — up from 0.00446 yesterday, still 18% below gate)
- recurring schedules: **0 of 609 above gate**; best $0.002083/ch (6.3x below); no ≤2h window exists
- measured ledger: **+0.0000931 $/contract-hour net of adverse drift** over 37,161 counted hours =
  **141x below the gate**; best measured program's *structural ceiling* is $0.001120/ch (11.7x below)
- DECISION: CLOSE. Nothing to build.

### 3.4 Papers (hypotheses, not imports)

- **arXiv 2612.12087** (q-fin.TR, 2026-12-07) *Adverse Selection and Fill Timing in Limit Orders: A
  Dynamic Competing-Risks Framework* — jointly models fill timing and post-fill toxicity; toxicity
  detection gains are **large at short markouts and vanish at long horizons**; no encoder wins both.
  Transfer: their population is passive limit orders on conventional LOBs, ours is a taker book — it
  is not evidence for any rule here. It does sharpen item 4's target into a falsifiable one (fill
  timing + 1–5m markout toxicity, not outcome), which is exactly what we may not fund before
  adjudication. Recorded as a design constraint, not a build.
- **arXiv 2612.10349** *Bounds on Trading Exposure in Event Contracts* — accountability-level /
  dollar-at-risk bounds on event-contract positions (word-contract market with $86k face for ~$952
  of YES purchases). No transfer: our clips are $10–25 and nowhere near a position limit. Not useful.
- **arXiv 2611.41626** *A Portfolio Underwriting AMM for Tail Liquidity in Rare-Event Prediction
  Markets* — on Polymarket books outside the most liquid quartile, 10K shares cost **6.6x the mid**;
  selling rare-event claims locks nearly full payout as collateral. This corroborates the sub-0.10
  finding from the other side: our 7 sub-0.10 $100 clips (−99.9%) were buying exactly that scarcity.
  A mechanism paper for a seller; we are the buyer. No rule.

### 3.5 Independent live maker book — the strongest external read of the day

GitHub `Tanuj-07/prediction-market-making` (README, results final 2026-10-19): a real-money
market-making bot on **Polymarket US**, daily high-temperature brackets (NY/MIA/CHI/LA/SF), fair value
from Kalshi's mid, post-only (98% maker fills), 1–3 contracts per quote, **23,628 fills over 44 days**.

- Trading PnL: **+$4.75 total** (+0.1%/day on ~$34 in use)
- Maker rebates **+$52.53**; liquidity rewards **+$11.36** (before Polymarket cut the weather pool
  $750→$185 on 09-23)
- Stopped when the rebate was withdrawn by a volume threshold the bot could not meet, leaving "only
  flat trading"

**Transfer review** — population: weather daily-high brackets vs our sports/question; size: 1–3
contracts vs $10–25; fill model: 98% maker vs our 100% taker; venue: Polymarket US (regulated,
different fee schedule) vs .com; period: Sep–Oct 2026. What transfers is the shape, and it is the same
shape our own tape shows: **a maker book with 23.6k fills and a cross-venue fair value earned nothing
on trading; its entire P&L was subsidy, and the subsidy is now gated at the same $200k/30d volume we
are 26x below.** It does not create a rule; it removes the last hope that item 1's low fill rate would
be compensated by rebates.

---

## 4. Ranking (hypothesis → measurement → decision rule → refutation)

**1. Do nothing to the rules today.** The fill-confirmed point estimate is negative and underpowered
(CI spans zero), no residual cell passes n≥50 + ex-top-5>0 + clustered-CI-low>0, and the $100 tier's
refutation sample has not moved in 15 days.

**2. The one measurement that would unlock a decision: adjudicate STANDARD (Lane B instrument).**
Without it the +$1,451 STANDARD question book is unfalsifiable and every rule proposal about the
question class is a guess. Decision rule unchanged (≥60% filled at non-negative ROI); refuted by an
attainable-coverage ceiling below 60%, which is where it already sits — so the honest form is *build
the adjudication path or write the class off*, not *wait*.

**3. Keep the $100 cap in place until 40 filled legs exist.** Refuted by a forward 40-leg $100-tier
sample earning ≥ the sub-$40 tiers.

**4. Nothing on the revenue side.** All four venue programs measured today (PM taker tiers, PM maker
tiers, Kalshi LIP, Kalshi DLP) are $0.00 at our size and structurally out of reach. Do not size,
chase volume, or build a rebate lane for any of them. That conclusion is refuted by any of: a program
threshold below $200k/30d wV, a live LIP program above $0.0131/contract-hour, or a non-empty DLP
bidding round in a series we trade.

---

## 5. Probe log (commands behind every external row)

```bash
curl -sL https://docs.polymarket.com/changelog.md            # Dec 9: hash→"" on Dec 29, NEX seq Dec 14
curl -sL https://docs.polymarket.com/trading/fees.md         # combos 0.05, maker 0
curl -sL https://docs.polymarket.com/programs/taker-rebates.md   # Gold $200k wV / 10%
curl -sL https://docs.polymarket.com/programs/maker-rebates.md   # Tier1 $200k wV / 3%
curl -sL https://docs.kalshi.com/changelog.md                # Dec 10: GET /dlp_programs
curl -s  https://api.elections.kalshi.com/trade-api/v2/dlp_programs   # both lists empty
python3 scripts/lip-ledger.py --fetch --schedules            # 0/9,201 live, 0/609 schedules
curl -sL "http://export.arxiv.org/api/query?search_query=ti:%22Adverse+Selection+and+Fill+Timing%22&max_results=3"
curl -sL https://raw.githubusercontent.com/Tanuj-07/prediction-market-making/main/README.md
```

**Instrument note (no action):** the Dec 29 change makes the market-channel `hash` an empty string and
tells integrators to use `epoch`/`seq`. `scripts/record-l2.ts` never reads `hash`, so nothing breaks —
but it also has no seq-gap detection, so after Dec 29 a dropped `price_change` is undetectable until
the next full `book` message. The recorder re-snapshots on `book`, so drift self-heals; flagged, not
fixed, because it changes no decision.

**Community change-detection unavailable today:** reddit .json 403s and the Atom endpoints return a
bot wall ("Prove your humanity") for r/Polymarket, r/Kalshi and r/algotrading. No forum claim entered
this analysis — nothing to transfer-review.
