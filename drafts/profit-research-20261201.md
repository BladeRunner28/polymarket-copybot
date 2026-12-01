http://localhost:3013/drafts/profit-research-20261201

# Profit research — 2026-12-01

**The approved STANDARD fill-adjudication item (2) is not starved of data — it is starved of an
answer, and the evidence it does have says the cent it was chasing is not there.** 1,137 of
STANDARD's 10,129 settled legs are *bookable at all* (a book file exists), and **all 1,137 are
already stamped** — headroom of zero. What was missing was that the booth evaluated its
pre-registered refutation on *one 2-hour snapshot* (n=199 vs a 300-leg gate), so it printed
"NOT EVALUABLE" while the union it feeds carried **446** mid-carrying legs. Evaluated on the
union, the gate is met and **the arm a taker can act on refutes the booking thesis**: the finest
bucket that clears 300 legs (1–5m, n=364) reads mean(mid − booked) **−0.07c**, 67.3% of legs
inside ±0.3c. The −1.18c gap the booth quotes is the 30–60m bucket, i.e. **drift after the
decision, not a better price at it.**

Instrument: `scripts/profit-path-research.py`, `scripts/standard-stamp-scope-read.py`,
`scripts/standard-union-refutation.py` (all committed with this note; every figure re-runs).

---

## 1. The book, measured first

Basis, unchanged all week: cost = `simulatedPositionSize` (**dollars at risk**), PnL =
`realizedPnl` `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0`, dedupe first leg per
(bot, wallet, market, outcome), **entry vintage**, CI = market-clustered bootstrap (2,000 draws,
resample markets).

- **Filled book: −$679.79 on $5,471.49 = −12.4%, n=361, CI [−42.0, +25.3]** (yesterday −11.8%,
  n=356). Five new legs, +$49.83 of risk, **−$41.45** of PnL — all five sub-$10 sports clips.
- **Ex-$100 clip: +$130 on $3,171 = +4.1%**, but ex-top-5 **−$638 = −20.8%, CI [−35.8, −4.3]**.
  The positive sign is five $20 legs (best: nba-atl-bos 196.5 at 0.069, +$268.02). No filled cell
  survives its own tail; this is the same read as 11-28, unchanged.
- **$100 clip: 23 legs, $2,300, −$809.85 (−35.2%), 119% of the filled loss.** No new $100 fill in
  **72h+**. Forward clock since approval: **6 filled settled of 40**.
- **Verticals:** question **55 legs, −$776 (−50.4%, CI [−73.3, −17.3]), newest verdict 9.1d old**;
  esports 73, −$750 (−53.9%, CI [−76.7, −21.5]), newest 2.6d; sports 207, +$976 (+42.9%) but
  **ex-top-3 −$356 (−15.7%)**, last 7d 42 legs +$143.16 / **ex-top-3 −$243.82**.
- **Fill-adjudication coverage:** BANKROLL_200 100% on every vintage since 11-16; **STANDARD 0.0%
  (n=10,129), 15th day.**

So: the provable loss is still a closed cohort (question + esports, 128 legs, 54% of provable
risk) and the only live cohort is tail-carried. Nothing in today's numbers justifies a new
predictor, a new gate, or a size change.

## 2. Item 2 answered — and the answer is "no cent"

Two measurements, both new today.

**(a) Adjudicability ceiling — the population, not the writer, is the constraint.**
`standard-stamp-scope-read.py`:

- STANDARD settled legs: **10,129**. Book file present for a leg: **1,137 (11.2%)** — 236 of the
  5,415 July legs, 440 of 3,666 August, 148 of 733 September, **100% from October on**.
- Of the 859 legs in the 59-day gap between the L2 epoch (08-31) and the booth's scope anchor
  (10-29), **859 are already stamped**. Bookable-but-unstamped legs across the whole lane: **0**.
- The anchor is therefore *not* withholding anything. The 11-21 finding that "16% of question legs
  are adjudicable" is a **corpus** limit (recorder coverage before October), not a probe defect.

**(b) The pre-registered refutation, evaluated on the union.** The booth prints
"NOT EVALUABLE: n=199 of the required 300" because it evaluates its own snapshot. On the union
(`data/standard-fill-stamp.jsonl`, 1,079 legs), the gate is **MET**. Per-arm, mean(mid − booked):

- 0–10s: **n=176, +0.14c**, 69.9% in band — under the 300 gate
- 10–30s: n=291, +0.17c · 30–60s: n=299, +0.14c — under the gate
- **1–5m: n=365, −0.07c, 67.4% in band — CLEARS the gate, fires the refutation**
- 5–30m: n=445, −0.78c · 30–60m: **n=446, −1.18c**, 54.3% in band — clears the gate

**Reading.** At every horizon a taker could act on, the booked price *is* the mid, so there is no
cent to capture by re-booking — the booking change the 10-29 card priced at +$1,439 is
**refuted** on its own population. The −1.18c at 30–60m is the market moving away *after* the
decision; booking that number would be booking adverse drift, not a price improvement. The
no-patience arm (0–10s) cannot mature either: 189 legs have settled since the 10-29 anchor over 33
days (5.7/day), 26% of them carry a 0–10s observation, so the arm gains ~1.5 legs/day and needs
**83 days** to reach 300 — **past the 2027-01-02 go-live**.

**What I am NOT recommending:** changing the arm to make the gate easier. 1–5m already clears it
and already answers. Re-registering to a looser arm would be choosing the population after
seeing the answer.

## 3. Path deltas (no restatement)

1. **Maker-vs-taker shadow — not built, day 15 of 30.** Still no writer in `src/` (grep:
   `makerShadow|restAtMid|shadowMid` → only `scripts/kalshi-maker-shadow-sim.py`, 11-12). The
   30-day refutation ("<200 legs ⇒ strategy cannot exist") fires ~12-17 with no measurement.
2. **STANDARD fill adjudication / booking change — evidence complete, decision refuted** (§2).
   The DB write-back remains Lane A and, on this evidence, should not ship.
3. **$100 clip — cohort inert, cap not applied.** No $100 fill in 72h, so the cap's live value is
   now zero and any change is prophylactic. The *other* approved cap (the $0.20-band $10/$25 clip,
   approved 11-11) became runnable on 12-01 07:53 when a sibling session shipped its reader —
   still at default OFF, still the operator's call.
4. **ML re-point — no new fit.** `fit-fill-model.py` archive artifacts date to September/October;
   the forward gate (≥50 L2-anchored C-200 legs) has not moved. `ml-ledger` 12-01 still scores the
   outcome objective (AUC 0.729 vs price-only, margin 0.0005).
5. **LIP — stays CLOSED.** `lip-ledger.py --fetch` (fresh 2026-12-01T14:15Z): 237,160 programs,
   **net of adverse drift +$0.0000863/contract-hour vs a $0.0131 gate (152× below)**, best measured
   program ceiling **$0.001120 (11.7× below gate, even at 100% share)**. 70,220 programs clear the
   gate *on ceiling* — **69,298 of them are ≤2h windows**, and the **>48h bucket (where a lane
   with our capital can sit) has 0 of 68,747 above it**. Nothing to build.

## 4. Online — what actually changed

- **Polymarket changelog, Nov 30** — CLOB **WebSocket v2 connections are capped at 24h**
  (market + user channels, `/beta/ws/`). Our L2 recorder uses the v1 path and reconnects on
  `onclose` with a 30s backoff (`scripts/record-l2.ts`), so the cost is ~30s of book per market
  per day. **No action** — but if the recorder ever moves to `/beta/ws/`, the reconnect path is
  the thing that must exist first. https://docs.polymarket.com/changelog.md (2026-11-30)
- **Polymarket maker rebates, primary source** — tiers start at **$200,000 of 30-day maker
  weighted volume**; under that the rate is **0%**. At our ~$450/day of booked risk, a full
  maker conversion is ≈$13.5K/30d — **7% of the first tier**. Maker conversion is pure
  cost-avoidance, and can never be a rebate play at this book's size.
  https://docs.polymarket.com/programs/maker-rebates.md (read 2026-12-01; forum corroboration
  r/PredictionMarkets 2026-11-26)
- **Kalshi changelog, Nov 26 – Dec 4** — SBE binary WebSocket, `allowed_leg_misses` on combos,
  decimal order entry on perps, corporate-action and position-sort endpoints. **All margin/perps.**
  No change to `incentive_programs` terms, prediction-market fees, or deprecations we consume.
  https://docs.kalshi.com/changelog.md (read 2026-12-01)
- **arXiv 2607.17991** — "Optimal Market Making in Prediction Markets" (submitted 2026-07-20):
  stochastic control with inventory *and settlement* risk, optimal bid/ask characterised and
  verified numerically. A hypothesis for item 1's shadow design (quotes must widen with time to
  resolution and inventory), **not an import** — it has no fill model for our venue and no
  calibration to Polymarket books. https://arxiv.org/abs/2607.17991
- **GitHub** — `Polymarket/poly-market-maker`: MIT, but last push **2024-07-05**, i.e. pre-v2
  CLOB; read-only curiosity, no live-lane use. The hobby MMs found (yluoc/polymaker,
  warproxxx/poly-maker) all quote post-only around a microprice — the same shape as item 1's
  shadow, which is the one thing this repo still does not have.
- **Reddit**: `.rss` and `.json` both **403** for this host today; forum claims above came through
  search snippets and are treated as change detection only. The one claim with transfer value
  (maker rebates start at $200K) was verified against the docs, not taken from the forum.

## 5. Ranking (what is worth doing, in order)

1. **Stop treating item 2's booking change as pending** — it is answered, negatively (§2). Close
   it on the card with the refutation, keep the stamps as a coverage instrument. *(This is the only
   decision today's evidence supports.)*
2. **Item 1's shadow writer** — the largest unmeasured lever, day 15 with no writer. Nothing new
   to design; the refutation clock is already running and will fire empty.
3. **Item 3's cap** — runnable, no live cohort; apply or close it on cost-benefit, don't leave it
   "approved but inert" for a third week.
4. **Nothing new on LIP** until `lip-ledger.py` prints a >48h program above gate (0 of 68,747).

## 6. Lane B shipped today (with revert)

The union refutation was **unfalsifiable as wired**: a gate the accumulated evidence satisfies
reported "NOT EVALUABLE" every tick because the booth evaluated only its 2-hour snapshot.

- `scripts/standard-union-refutation.py` — evaluates the card's refutation on the union, replicating
  `summariseStamps()`' widest-bucket semantics. **Parity-checked** against the booth's own run:
  on the 12-01 snapshot it reproduces n=199 / mean −1.32c / 53.27% in band, exactly the booth's
  n=199 / −1.3209c / 0.5327.
- `scripts/cron-scripts/copybot-standard-fill-chain.sh` — new stage 2b runs it after the merge and
  **speaks only when the decision state changes** (key = gate|fired, not the sentence, which embeds
  a live leg count). Verified end-to-end: run 1 spoke once ("gate 300 MET … −1.18c over 446 legs"),
  run 2 was silent, state carried `unionRefutationKey: "MET|NOT FIRED"`.
- Revert: `git revert <this commit>` — no DB write, no rule, no size, nothing in the trade path.

## 7. What would change the answer

- A 1–5m arm mean outside ±0.3c **with** n≥300 on a *forward* vintage — not the pooled history.
- Item 1's shadow reaching 200 legs (any bucket) — then compare shadow-filled vs crossed ROI on
  the same legs, ≥5pp with CI excluding zero.
- Any >48h Kalshi LIP program above $0.0131/contract-hour on ceiling.
