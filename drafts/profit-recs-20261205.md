# Profit review — 2026-12-05

**The favourite lane is the wrong bet, and it is now measured on 1,348 settled legs: our own
tracked wallets' favourite buys return −4.23% net of fee at the price they actually paid,
CI [−5.8, −2.7]. The external favourite-longshot literature does not reach our flow. Meanwhile
the book pays $15.21/day of a fee it never books — more than every tuning proposal of the last
month combined — and the band the whole programme argues about needs 20,136 legs to resolve a
question the book answers in 60.**

Instrument: `scripts/profit-band-funnel.py` (committed with this file, `--selftest`, read-only).
Second instrument quoted where marked: `scripts/profit-taker-entry.py` (already committed
2026-11-18, re-run today — reproduce with `python3 scripts/profit-taker-entry.py`).
Basis on every ROI line: cost = `PaperTrade.simulatedPositionSize`, **dollars at risk**; pnl =
`realizedPnl`; deduped to the first leg per bot|wallet|market|outcome; fee = the committed law in
`src/lib/fee.ts` (`rate·(1−p)` of notional, rate 0.05 default); CI = market-clustered bootstrap,
2,000 draws, seed 20261205. Live RuleSet **v75**, verified.

---

## 1. The funnel: 3,230,112 observed trades, 733 copies

Thirty days of the observation sweep, by the price band of the wallet's own entry:

- observed **3,230,112** trades from ~1,100 wallets; we dispatched **733** copies — **2.27 per
  10,000**.
- copy rate per 10k candidates: 0.0-0.2 **2.62** · 0.2-0.4 **6.48** · 0.4-0.6 **0.35** ·
  0.6-0.8 **5.30** · 0.8-1.0 **0.14**.
- the favourite band is **28% of everything we observe** and **1.9% of what we copy**; per
  candidate we are **46× more likely** to copy a 0.2-0.4 trade than a favourite.

Where the favourite flow dies, on the 6,918 favourite refusals (only **20 wallets**, 3,545
markets): near-certainty ceiling **70.3%**, confidence<min **57.9%**, min-TTR **35.4%**,
liquidity **33.6%**, adverse drift **17.5%** (median 1.4c), spread **14.0%**. Drift-only
refusals: 186/30d = 6.2/day.

The 0.95 ceiling is doing its job and the 70% it kills should stay killed — a 0.96 contract pays
4.2% on a win and −100% on a loss, so one error erases 24 wins. That is not a lane; it is a
reverse lottery at our clip.

## 2. The fee is a band tax nobody books

Fee law is `C·rate·p·(1−p)`, i.e. **rate × (1−p) of notional**. On the 30d deduped book:

- fee **$456.37 / 30d = $15.21/day**, **3.42% of notional**. Sensitivity: $365 at rate 0.04,
  $639 at 0.07.
- the book is **−1.22% gross and −4.64% net**. The fee is 2.8× the measured gross edge.
- fee/notional by band: 0.0-0.2 **4.40%** · 0.2-0.4 **3.45%** · 0.4-0.6 2.02% · 0.6-0.8 1.59%
  · 0.8-1.0 **0.68%**. Cheap contracts are the expensive place to trade.
- **only 0.8-1.0 clears its own fee** (+7.27% gross → +6.60% net), and that is 17 legs.

The EOD prints **+14.8% lifetime on C-200 and +7.2% on STANDARD**, both gross. It also prints, in
its own copy-cost note, that the sidecar's modelled 2¢ maker credit is worth **≈$4,390 of the
$5,280 lifetime C-200 PnL**, and that at the measured fill share the same lane reads **+2.5%
lifetime / −11.8% on 30d**. Today's S5 says the same thing from the other end: the flow pays, our
fill does not.

Over seven days the fee is **$106**, against the **$70.74** seven-day credit the ladder last
printed (12-02). The book is paying more in unbooked fee than the entire credit the ladder is
advancing on.

## 3. The settled observation cohort — and the verdict on the favourite lane

S5 settles a sample of real observed wallet trades against venue truth
(`clob.polymarket.com/markets/<conditionId>` → `tokens[].winner`), priced at **the wallet's own
entry price**, held to settlement: 2,021 markets cached in `data/observed-settle-sample.jsonl`
(the cache is frozen — `SETTLE_CACHE_MAX` — so re-runs reproduce this table exactly).

Tracked wallets (anyone we have ever copied), by band:

- 0.0-0.2: 633 legs, win 24.2% at mean price 0.082 — mean EV **+9,589%**, **median −104.5%**
- 0.2-0.4: 743 legs, win 39.4% at 0.309 — **+26.2%**, median **−103.2%**
- 0.4-0.6: 664 legs, win 52.9% at 0.503 — **+2.7%**, CI [−4.8, +10.7]
- 0.6-0.8: 811 legs, win 70.5% at 0.699 — **−0.5%**, CI [−5.0, +3.8]
- 0.8-1.0: 1,348 legs, win 91.9% at 0.957 — **−4.23%**, CI [−5.8, −2.7]

Read the mean and the median together, because they are the whole payoff asymmetry: the cheap
band's **median leg loses everything** and its mean is carried by a handful of 10-100× winners.
That is the same tail that makes the booked book positive and ex-top-10 negative. It is not an
edge you can size; it is an edge you can only survive.

**The favourite tail, sub-band by sub-band (tracked wallets):**

- 0.85-0.90: 111 legs — **−13.3%**, CI [−22.4, −5.0]
- 0.90-0.95: 178 legs — **−8.6%**, CI [−14.7, −3.2]
- 0.95-0.99: 347 legs — −0.6%, CI [−2.7, +1.1]
- 0.99-1.01: 599 legs — **−3.5%**, CI [−5.2, −2.0]

By category at ≥0.85: politics **−5.7%** (325), sports **−5.6%** (176), tech **−8.1%** (107),
weather −2.2% (237), econ +0.6% (44).

This is the population the pending ask `apr-rec-08212f631767` proposes to build a lane on —
entry ≥0.90, Crypto+Politics, "853 refusals at mean price 0.956", on the strength of a documented
external FLB of +0.83c per dollar. On our own flow, at ≥0.90, we measure **−8.6%** (0.90-0.95)
and **−0.6%** (0.95-0.99), and politics in that tail is −5.7% on 325 legs. The external result is
about 58.7M market-wide favourite purchases; it is not a property of the 20 wallets we copy.

Selection caveat, stated in the direction that matters: this population is conditioned on wallets
*we already chose*. If the choice were good, the measured EV would be biased UP. A negative
reading under that bias is the stronger result, not the weaker one.

**Contradiction, reported not resolved.** `scripts/profit-taker-entry.py` reads the 0.80-1.01 cell
at **+15.4% at the ask** on 26 legs / 19 bets and fails its own binomial test by 0.2pp (85.41%
lower bound vs 85.62% breakeven). Today's 1,348-leg settlement read says −4.2%. I do not choose
between them silently: 26 correlated legs from the gate-passed subset is the outlier, and the
534-leg sub-band reading is what a lane would actually earn. If the two ever disagree again, the
settled census wins on population and loses on nothing else.

## 4. The cheap band is not just negative — it is unlearnable

Half-width of the market-clustered 95% CI at current n (90d), and the legs needed for ±5pp:

- 0.0-0.2: 4.9 legs/day, **±33.7pp**, needs **20,136** legs — 11 years at this rate
- 0.2-0.4: 8.3/day, ±10.4pp, needs **3,210**
- 0.6-0.8: 8.0/day, ±5.0pp, needs **732** — 91 days
- 0.8-1.0: 0.6/day, ±5.2pp, needs **60** — 100 days

Every claim about the long-shot band — including "the long-shot band carries the lane" — rests on
442 legs against a 20,136-leg requirement. It is not evidence; it is a coin the book keeps
flipping. The favourite band is 20× cheaper to learn about and we dispatch 0.6 legs/day into it.

---

## R1 — LANE R. DECLINE the favourite lane on 1,348 settled legs.

- **Hypothesis.** The favourite-longshot premium documented market-wide does not survive in our
  tracked wallets' own flow, so a ≥0.90 lane would run at a negative expectation.
- **Measurement.** `scripts/profit-band-funnel.py` §S5 on `prisma/dev.db` + 2,021 venue-truth
  markets, 2026-12-05: tracked-wallet favourite buys ≥0.80 = **1,348 legs, −4.23% net, CI
  [−5.8, −2.7]**; ≥0.90 sub-bands −8.6% and −0.6%; politics −5.7% on 325.
- **Decision rule.** Decline `apr-rec-08212f631767` unless it is re-scoped to a **forward**
  shadow (trades taken after 2026-12-05) with a ≥300-leg net-of-fee CI excluding zero.
- **Refutation.** A forward 300-leg shadow at ≥0.90 reading net EV > 0 with a market-clustered CI
  excluding zero reopens it. So does a category restriction I did not test (crypto at ≥0.90 has
  too few legs here to read).
- **Effect.** Avoids a lane whose best estimate is −4% per intent-dollar; at the book's current
  $442/day of notional that is ~−$18/day not taken. **Cost: 5 minutes to decline.**

## R2 — LANE A. Apply the fee to the ledger before any further tuning decision.

- **Hypothesis.** Every tuning decision since October was taken on a gross number, and the
  unbooked fee is larger than every candidate edge measured in that time, so the sign of at least
  one accepted change is wrong.
- **Measurement.** `scripts/profit-band-funnel.py` §S3: **$456.37/30d = $15.21/day, 3.42% of
  notional**; book −1.22% gross → **−4.64% net**; only 0.8-1.0 clears its own fee; seven days of
  fee ($106) exceeds the $70.74 the ladder credited.
- **Decision rule.** Book it if the net-of-fee re-read leaves **any** prior tuning decision
  (v75 clip, 24h TTR floor, band factors) with a negative net effect; if none flips, retire the
  fee card formally instead of leaving it approved-and-unapplied for a 17th window.
- **Refutation.** If the net re-read changes no decision's sign, the fee is a reporting item only
  and this recommendation is wrong about its importance.
- **Effect.** $0 of realised P&L; it re-bases the ladder gate and every future ROI on the right
  side of the fee. **Cost: 2h (the columns and backfill already exist).**

## R3 — LANE A. C-200 should pay the offer, not rest under it.

- **Hypothesis.** Our 2c-under maker bid buys adverse selection, and the same intents taken at the
  ask are worth more than the subset that fills at our bid.
- **Measurement.** `scripts/profit-taker-entry.py` §S2/S4/S7, re-run 2026-12-05, 934 intents /
  38.2 days / $16,888: fills at our bid **−7.1%** (−$12.54/day); **all intents at the ask −1.6%**
  (−$6.91/day); at ask+1c **−5.8%**. Taker pays **−2.5pp of price** and buys **+8.0pp of
  selection**; net **+5.5pp ≈ +$5.6/day**.
- **Decision rule.** Adopt if a forward 500-intent cohort shows taker net-of-fee EV ≥ maker EV
  with a market-clustered CI excluding zero — and specifically if it still holds **at ask+1c**,
  because that is where the advantage halves to +1.3pp.
- **Refutation.** A forward cohort where taker ≤ maker, or where ask+1c ≤ maker, means the +5.5pp
  was the 2026-11 sample and the maker stays.
- **Effect.** **+$5.6/day** at current flow if it holds — larger than every in-book proposal of
  the last month. It does not make the book profitable; it makes it less unprofitable.
- **Fill assumption (axis 5).** Taker fill is certain by construction; the number that decides the
  trade is **breakeven slippage ≈ 0.7c** — the entire advantage dies there, so the forward cohort
  must be read at ask+1c, not at the touch.

## No fourth recommendation.

The ranking is R1 > R3 > R2 by dollars, and the answer to "should I tune the book" is still no:
at v75's clip the book is worth ~$0/day, perfect foresight on 30d flow is 46% of rung 1, and the
only variable that flips the sign is the fill.

**IF YOU WEREN'T HERE:** I would decline the favourite lane today. It is the one decision on the
table that adds volume to a population measuring −4.2% on its own best available basis, and the
evidence against it is 50× larger than the evidence for it.

---

### Instrument (Lane B, shipped in this commit)

`scripts/profit-band-funnel.py` — new read-only instrument: §S1 observation-vs-copy funnel by band
and refusal census; §S2 fill-honest ledger (booked vs adjudicated class); §S3 the fee as a band tax
(gross → net by band, with a rate sensitivity); §S4 learning rate (CI half-width and the n needed
for ±5pp); §S5 a settled sample of *observed* wallet flow priced at the wallet's own entry and held
to venue truth, split tracked/untracked, by favourite sub-band, and by entry vintage. `--selftest`
passes; DB opened `mode=ro`; no RuleSet read or write, no prisma write.

Cache: `data/observed-settle-sample.jsonl` (2,019 markets, committed so the table reproduces
without the network).

Reproduce:
```
python3 scripts/profit-band-funnel.py --settle 400     # S1-S5, ~2 min warm
python3 scripts/profit-taker-entry.py                  # the taker arms R3 rests on
```
