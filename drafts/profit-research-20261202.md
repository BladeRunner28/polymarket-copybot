http://localhost:3013/drafts/profit-research-20261202

# Profit research — 2026-12-02

**The book's profit is not in "legs nobody verified" — it is in 795 legs the instrument verified as
NOT FILLED, and the price they booked is identical to the legs that did fill.** Unfilled books
**+$2,269 (+18.3%)** on $12,375, filled books **−$700 (−12.7%)** on $5,491, and both classes book
**1.32c inside a 1.9c spread** (92.6% of all measured legs book inside the spread, not at the touch).
So the difference between winning and losing is not a better price on the phantom legs. It is
**whether a print happened at all** — which is adverse selection, and it is the only mechanism in
this book with a clean sign.

That also breaks item 1's decision rule: a *perfect* maker fill on the filled cohort is worth
**+8.26pp**, landing at **−4.8%** — it clears the "+5pp vs crossed" bar and still loses money.

Instrument: `scripts/profit-fill-class-read.py` (new, committed with this note, S1–S5, read-only) +
`scripts/profit-path-research.py`. Every figure re-runs.

---

## 1. The book, measured first (unchanged basis)

cost = `simulatedPositionSize` (**dollars at risk**), PnL = `realizedPnl` `status IN
('closed','resolved')` (TR-15 OR), `isDemo=0`, dedupe first leg per (bot|wallet|market|outcome),
**entry vintage**, CI = market-clustered bootstrap (2,000 draws, resample markets).

- **Filled: −$700 on $5,491 = −12.7%, n=362, CI [−43.1, +27.3]** (yesterday −12.4%, n=361).
  One new leg: +$20 of risk, −$20.4 of PnL.
- **Ex-$100: +$110 on $3,191 = +3.4%, CI [−21.5, +33.8]** — but **ex-top-5 −$658 = −21.3%,
  CI [−36.8, −5.2]**. Unchanged: no filled cell survives its own tail.
- **$100 clip: 23 legs, $2,300, −$810 (−35.2%), 119% of the filled loss.** No new $100 fill in
  **116h** (last: nba-mia-nyk 11-27T17:40Z). Forward clock since approval: **6 filled settled of 40**.
- **Verticals:** question 55 legs **−$776 (−50.4%, CI [−73.3, −17.3]), newest verdict 10.0d old**;
  esports 73, **−$750 (−53.9%, CI [−76.7, −21.5])**, newest 3.6d; sports 208, +$956 (+41.7%)
  but **ex-top-3 −$376 (−18.1%)**, last 7d 40 legs +$163 / **ex-top-3 −$224**.
- **Fill-adjudication coverage:** BANKROLL_200 **36.3%** (1,164 of 3,211 settled filled-stamped);
  STANDARD **0.0% (0 of 10,132), 16th day**.

Nothing in today's numbers changes yesterday's read: the provable loss is a closed question/esports
cohort, the live cohort is tail-carried, and no new predictor or gate is justified.

## 2. What the fill stamp actually says (S1, S4)

The standing framing — "profit sits in legs that never traded or were never adjudicated" — implies a
data gap. It is half right, and the wrong half matters.

- **`unfilled` is an audited verdict, not a gap.** 795 of 795 deduped unfilled legs carry a
  `fillResolvedAt` timestamp and `fillBasis='book-window'` (799/799 including duplicates). The
  instrument looked at the book window and found **no print at our price**. That class books
  **+$2,269 on $12,375 = +18.3%**.
- The genuinely unaudited class is **NULL: 5,175 legs, $57,829, +$5,868 (+10.1%), 0 of 5,175
  stamped** — that is where STANDARD's 10,132 unadjudicated legs live.
- The five largest "unfilled" profits are ordinary $20–$100 clips at 5–14c
  (ufc-prelag-nelari +$589.66; will-anthropic-best-ai-model +$575.00; forgotten-island +$380.00).

So the profit is not unfalsifiable; it is **counterfactual**: a paper position priced where no trade
occurred, then settled at full value. That is a stronger and more useful statement than "unverified".
It also means item 2's question is already answered for the C-200 class — the unfilled legs *were*
adjudicated and lost their claim.

## 3. The price is not what separates the winners from the losers (S2–S3)

For every settled leg, the nearest snapshot within −1…+15 min of `openedAt` gives the touch; the side
is read from where the booked price sits (inside [bid,ask] ⇒ we hold YES and would pay the ask;
inside [1−ask,1−bid] ⇒ we hold NO and would pay 1−bid; legs inside both or neither are counted
ambiguous, never guessed).

- **filled: 1.32c below the ask** on a 1.83c spread (−13.0% on the 234 classifiable legs)
- **unfilled: 1.33c below the ask** on a 1.90c spread (+3.5% on 585)
- **NULL: 1.02c below the ask** (+4.5% on 2,389)
- **2,972 of 3,208 classifiable legs (92.6%) book inside the spread.** The book has *no crossed
  cohort at all* — it is a mid-priced paper book end to end.

Two consequences, and I state them against my own intuition going in:

1. **My hypothesis was wrong.** I expected the unfilled profit to be an artefact of better booked
   prices. It is not: the gap is 1.33c vs 1.32c, a 0.01c difference. The phantom legs are not
   priced better than the real ones.
2. **The mid-fill assumption is a capital understatement, not a profit overstatement.** Meeting the
   ask on the same contracts would have required **$2,682 more capital (6.14% of $43,695)**. Per
   contract it is 1.3–3.5% of stake; dollar-weighted, small-price legs make it larger. Every ROI in
   this record is computed on capital that is ~6% too small.

## 4. The one clean sign in the book: the print (S1 vs S2)

Same price, same spread, same lane, same clips — the only measured difference between **+3.5%** and
**−13.0%** is whether a print occurred at our price. A print means a counterparty was willing to
sell into our mid, i.e. the market was moving through us. That is textbook adverse selection, and it
is the one thing in this book that is (a) measured, (b) consistent across every cut, and (c) not a
restatement of the price.

This is the target item 4 should predict — "did this quote fill, and if it filled, was I selected
against" — not the outcome. It is also the reason a maker is not automatically better (§5).

## 5. Item 1's decision rule has a defect: it can pass while losing (S5)

Item 1's rule is *"shadow beats crossed by ≥5pp with CI excluding zero ⇒ ship as default dispatch."*
Arithmetic on the filled cohort (n=234, $4,669, −13.0%):

- mean gap-to-ask 1.32c, dollar-weighted **8.26% of stake**
- a **perfect** mid fill on the same legs returns **+$386 = +8.26pp**
- best case: **−4.8%** — which *clears* the +5pp bar (it needs ≥ −8.0%)

**A fully successful maker conversion passes its own test at −4.8%.** The bar is relative to the
crossed book, and the crossed book is bad enough that a losing strategy beats it. The rule needs an
absolute floor (e.g. "and ≥ 0% with CI excluding zero" — which today's arithmetic says it would
still fail), or it ships a money-loser.

That is a Lane A observation, not a change. What is a change: the **pre-registered prediction** below,
recorded before any shadow exists, so the inevitable result cannot be read as a success.

## 6. Path deltas (deltas only)

1. **Maker-vs-taker shadow — not built, day 16 of 30.** No writer in `src/` (grep
   `makerShadow|restAtMid|shadowMid|postOnly` over `src/` + `scripts/`: zero hits). Refutation clock
   fires ~12-17 with no measurement.
2. **STANDARD fill adjudication — answered NO yesterday**, unchanged; the new S1 read sharpens why:
   the C-200 unfilled class *was* adjudicated and its profit is counterfactual, so more adjudication
   is unlikely to convert phantom profit into real profit.
3. **$100 clip — inert.** 96h+ with no $100 fill; v74 (≥$60 & ttr 2–24h) owns that cohort. The cap
   remains unapplied (`c200BandClipCaps` absent from v74's `rulesJson`; RuleSet is still v74).
4. **ML re-point — no movement.** `ml-ledger` ran 2026-12-02T11:35Z, same bar (AUC 0.729, margin
   0.0005), same price-only comparator. §4 is the only new statement about *what* to predict.
5. **LIP — stays CLOSED.** `lip-ledger.py --fetch` today: 239 programs, counted hours 27,131, net of
   adverse drift **+$0.0000868/contract-hour vs a $0.0131 gate (151× below)**; best measured program
   ceiling **$0.001120** (11.7× below, even at 100% share). Unchanged from 12-01.

## 7. Online — what actually changed

- **Polymarket Protocol V2 entered Phase 2 (2026-12-01 14:00 EST) and Phase 3 (today).** New
  crypto/finance/commodities/weather markets are created on V2; **major sports-league future games
  start creating on V2 today**, two weeks before the games. "V2 orders use ExchangeV3, signing domain
  version `3`, and new approval targets." https://docs.polymarket.com/changelog.md (Dec 1, 2026);
  https://docs.polymarket.com/migrate/polymarket-v2/overview.md (read 2026-12-02)
  - **Measured, not assumed:** gamma now returns a per-market `version` (`v2` 91 / `v1` 9 of the
    newest 100 open markets). A V2 market token (`7692902…328`, eth-updown-15m created 12-02) **does**
    serve `GET clob.polymarket.com/book` and **does** stream on the market WebSocket (1 book frame on
    subscribe). **Our read path is intact; nothing to change today.** The write path (ExchangeV3
    signing) is a go-live requirement, not a paper-book break.
- **Kalshi settlements change, Dec 3** — `GET /portfolio/settlements` adds `value_dollars` and
  deprecates `value` (whole cents, rounds down, so sub-cent combo payouts read `0`). We do not consume
  settlements from Kalshi, so no action; noted because it is exactly the class of rounding bug that
  would silently zero a combo leg. https://docs.kalshi.com/changelog.md (Dec 3, 2026)
- **Kalshi `GET /dlp_programs` (documented, dated Dec 10)** — a DLP bidding surface alongside
  `incentive_programs`. On the keyless predictions host it returns **404** today, so it is not yet a
  readable program feed. LIP gate unaffected.
- **arXiv q-fin.TR, 5 new papers 2026-12-02**: 2612.02319 (crypto-ETF options flow null),
  2612.02302 (pre-registered TA scripts), **2612.01403** (critical transaction cost in market-impact
  games — convex decay kernels), 2612.01108 (CFTC §16.03 settlement observability), 2612.01811 (LSTM
  architecture search). None is prediction-market microstructure; 2612.01403 is the only one touching
  the cost-vs-edge question and it is a theory result with no fill model for our venue — hypothesis
  shelf, not an import.
- **Reddit blocked today** — r/Polymarket `.rss` returned **429**, r/PredictionMarkets **403**, and
  the arXiv API returned 403 (listing HTML worked). No forum read; no forum claim is used anywhere in
  this note.

## 8. Ranking

1. **Do not ship item 1's decision rule as written** — add an absolute floor. The arithmetic bound
   says a perfect maker conversion lands at −4.8%, so "beats crossed by 5pp" can pass on a loser.
   *(Lane A, recommendation only; zero cost to decide.)*
2. **Item 1's shadow writer** — still the largest unmeasured lever, day 16 with no writer, and §5 now
   pre-registers what it should show: ≈ +8.3pp from spread capture alone, cohort still negative,
   unless the maker also changes *which* legs fill.
3. **Re-point ML at the print** — §4 is the only measured signal with a clean sign. This is a
   restatement of item 4 with a target now backed by a number, not a new item.
4. **Nothing on LIP** (151× below gate; 0 of the >48h bucket).
5. **Nothing on V2 reads** (verified working), **nothing on the $100 cap** (inert, v74 owns it).

## 9. Pre-registration (recorded before the shadow exists)

If item 1's shadow is built and run, the prediction from today's arithmetic is:

- shadow-filled cohort ROI ≈ **−4.8% to −6%** (crossed-filled −13.0% plus 8.3pp of spread capture),
  **not positive**;
- **refutation of this prediction:** a shadow-filled cohort reading **≥ 0%** on ≥200 legs. That would
  mean the maker changed *which* legs filled (adverse-selection avoidance), which is the real thesis
  and the only version of item 1 worth scaling;
- **corollary test:** if the shadow's filled set overlaps the crossed filled set by >80% of legs,
  there is no selection change and the ROI delta is pure price — expect +8pp and no more.

## 10. What I could not measure (negatives)

- **Side classification is book-derived, not token-derived:** `rawMarketJson` is empty for all 3.1M
  snapshots, so the outcomes array is unavailable offline and 33.3% of legs (1,393) fall in the
  ambiguous bucket (wide books) or have no snapshot. The 2,972 classifiable legs are not a random
  sample — they are the ones with a tight book. Direction of bias unknown; stated, not adjusted.
- **The mid-fill subsidy is priced at the nearest snapshot within 15 min**, which is not the entry
  instant; for fast sports books that is a wide window. The 1.3c gap is stable across all three fill
  classes, which is what makes it credible as a *booking convention* rather than a timing artefact —
  but it is not an execution measurement.
- **No claim about Kalshi maker economics today** — the maker shadow sim still has no forward sample.
- **No forum input** (Reddit 429/403); nothing in §7 relies on one.

## 11. Lane B shipped, with revert

One new read-only instrument, no DB write, no rule, nothing in the trade path:
`scripts/profit-fill-class-read.py` (+ its captured output `data/profit-fill-class-read.out`).
It exists because the record's central framing conflated "unfilled" with "unaudited", and S1 now
prints the stamp provenance beside every class so the next note cannot repeat it.
**Revert: `git revert <this commit>`** — it touches only `scripts/`, `drafts/`, `data/`.
