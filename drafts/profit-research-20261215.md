# The STANDARD fill-union contradiction resolves against the pending fix — and the 1c booking claim is dead on the card's own median

http://192.168.1.10:3013/drafts/profit-research-20261215

**Date:** 2026-12-15 08:10 CST · **RuleSet in force:** v77 · **Entry:** 28
**Instruments (committed with this file):** `scripts/profit-path-research.py`, `scripts/profit-research-20261215.py` (new today), `scripts/profit-delta-daily.py`, `scripts/lip-ledger.py --fetch`
**Basis everywhere:** cost = `PaperTrade.simulatedPositionSize` (dollars at risk); pnl = `realizedPnl`, status IN (closed,resolved) (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (latter runs 2,000 draws, seed 7). Every figure below re-runs from the scripts named.

---

## 1. The finding

**The two committed STANDARD fill artifacts disagree because they compute two different statistics on the same 503 legs — and the card's own code says the merge block is the off-spec one.**

- `src/lib/standard-fill-stamp.ts` (unchanged since the 2026-10-29 booth commit `7c75efa8`): `evaluateRefutation()` reads `summary.total`; `summariseStamps()` builds `total = buildCell(WIDEST_BUCKET, widest)` — the `30-60m` bucket. That is the pre-registered statistic.
- The booth's own 2026-12-01 snapshot proves it: `refutation.book` reads n=202, mean −1.3037c, which equals its `total["30-60m"]` cell (−1.3037c) and not its `first` cell (+0.3502c).
- `scripts/standard-fill-stamp-merge.py`'s `unionRefutation` (added 11-16) instead averages `book.firstAsk/firstBid` — the first snapshot — giving +0.28c and `fired=true`.

So the pending inbox card `rec-1e132e9616a2` ("make the reader report the first-snapshot test, FIRED") rests on a wrong premise: the 12-01 record did **not** decide on the first snapshot. The on-spec direction is the reverse — the merge block should compute the widest cell. **8/8 self-checks PASS.**

The decision, though, does not depend on that choice: **the "+$1,439.33 for a 1c better entry" claim is dead on the median in both windows** (0.00c), 69.2% of legs sit inside ±0.3c at the first snapshot, and the only NOT REFUTED reading is the widest-bucket mean, which is a selection artifact (§2).

## 2. Why the widest mean reads −1.26c: it selects the minimum ask

Same 503 mid-carrying legs, mid − booked in cents:

- **first snapshot:** n=503, mean **+0.28c**, median **0.00c**, 69.2% within ±0.3c, ask **+1.05c** above booked (at-or-better 9.5%), trim-5% mean +0.10c, mean inside |midC|≤3c **+0.04c**
- **widest 30-60m:** n=503, mean **−1.26c**, median **0.00c**, 54.5% within ±0.3c, trim-5% mean **−0.40c**, mean inside |midC|≤3c **−0.18c**
- **tail:** 53 legs (10.5%) with |midC|>3c carry **−550.2c of the −631.4c** total. The widest mid sits below the first-snapshot mid on **151 legs, above on 2**.
- **mechanism:** `byBucket["30-60m"]` is the snapshot with the **lowest ask inside the hour**, and the mid is read at that snapshot. A lower ask appeared on **155 of 503 legs (30.8%)**; on those legs the mid was **−4.98c** (median −1.70c) below the first snapshot, with **ask −5.26c and bid −4.71c** — the whole book repriced ~5c, not a quote bounce.

**Read:** on a typical STANDARD leg the booking **is** the mid (median 0.00c in both windows; the TS's own `firedOnMedian` is therefore **true**); the widest mean is pulled negative by 53 repricing legs, and its `fired=false` is a property of picking the hour's minimum ask. The spread cost is real and sits on the other side: a taker would pay **+1.05c** over the booked price.

## 3. The book today — no rule change

- **Filled all:** 439 legs, $6,349.83 at risk, −$949.86, **−15.0%**, CI [−41.6, +17.1]. Prev day 429 / −14.6% / −$920.65. **Delta +10 legs, −$29.21** (all ten dota2/cs2 esports, clips $2.25–9.92, verdicts 12-14 12:52→23:26).
- **Ex-$100 clip:** 416 legs, $4,049.83, −$140.01, **−3.5%**, CI [−25.7, +21.4] (prev −2.8%). Tail: ex-top1 −10.1%, ex-top3 −17.8% CI [−32.6, −2.2], ex-top5 −23.0%, ex-top10 −29.6%.
- **$100 clip:** 23 legs, $2,300, **−$809.85, −35.2% = 85.3% of the filled loss.** Last fill 2026-11-27; forward clock 6 of 40; zero new entries.
- **Verticals:** sports 232 / $2,613 / +$859, **+32.9%** CI [−26.1, +98.8], ex-top3 −18.1% · question 57 / $1,556 / −$784, **−50.4%** CI [−73.0, −18.0] · esports 110 / $1,752 / −$827, **−47.2%** CI [−69.3, −15.9] · other 40 / $429 / −$198, −46.1%.
- **Coverage:** BANKROLL_200 1,426 of 3,473 settled = **41.1%** (prev 40.8%); **STANDARD 0 of 10,242 = 0.0% — day 28.**
- **STANDARD booth:** union 1,139 legs, 503 mid-carrying (prev 502), reader verdict unchanged (widest −1.2552c, NOT REFUTED); the merge block still says FIRED (+0.28c).

## 4. Venue and external change detection

- **Polymarket changelog:** no entry after **Dec 11** (checked: 0 entries Dec 12–15). The **Dec 14 15:00–16:00 UTC NEX cutover** is consistent with a gap in our L2 corpus: **0 records in the 09:00 CST hour**, 1.2M in the next (08:00 CST had 166k) — the recorder resumed without intervention; it stores only `{ts, book|pc}`, so no `epoch`/`seq` consumer is needed. Known ahead: Dec 18 crypto taker delay 150→100ms, Dec 29 `book.hash`→`""`.
- **Kalshi changelog:** new **Dec 15** entry (decimal order-entry rollout dates moved for Metals/Energy/Indices and Trailing Equities) and Dec 17 entries (FIX IOC text, margin exit-trigger slippage caps, `subaccount` on margin orders, `strike_period` omission). **No fee or incentive change; maker fee still 0.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, re-read): live menu **7,681** (5,631 active + 2,050 upcoming), **0 above the $0.0131 gate**, max ceiling **0.010729** (KXAAAGASM-26DEC31-3.40, $515 pool). Measured ledger **0.0000890 $/contract-hour** over 57,667 h = **147× below gate** → **CLOSE stands**.
- **arXiv q-fin.TR, new since 12-11:** `2612.21695` (12-14) RelaLOB probabilistic mid-price forecasting on equity LOBs — no prediction-market population; `2612.10349` (12-07) position limits / accountability levels in event contracts (bounds on influence-motivated size) — a hypothesis only: our clips are $2–100 in sports/esports with no influence channel. Neither transfers.
- **Community / tooling (change detection only):** Reddit still blocked from this host (403 on old.reddit RSS, 429 on www). GitHub repos created 12-13→12-15: `neverloseimane/polymarket-bots-math` (MIT; fee/EV/complete-set functions — read-for-ideas), `Matnikxxx/Polymarket-latency-` (BTC 5/15m latency research, paper-only — not our population), `AngrybirdQ/pm-esports-public` (esports odds snapshots incl. CLOB books — a candidate data feed for esports, our worst filled vertical at −47.2%). No license = read-only.

## 5. Ranking

1. **Do not approve `rec-1e132e9616a2` as written.** Hypothesis: the card's premise ("the 12-01 research decided on the first snapshot") is false; the pre-registered statistic is the widest bucket (TS unchanged since 10-29; 12-01 booth block = total cell). Measurement: §1–2, 8/8 checks. Decision rule: reconcile in the merge script (`unionRefutation` → widest cell, plus `firedOnMedian`), a Lane B label repair that changes no decision (the chain's stage-2b reader is already the widest cell; no rule reads `unionRefutation`). **Refuted by:** any committed card text naming the first snapshot as the statistic (searched: 10-29 booth doc reports the widest window as the refutation statistic; 11-16 doc names no window).
2. **Retire the "+$1,439.33 for a 1c better entry" claim (Lane A, recommendation only).** The card's own median fires in both windows (0.00c); the first-snapshot mean is inside ±0.3c (+0.28c); the widest mean is a min-ask selection artifact. So the typical STANDARD booking is the mid and a taker pays +1.05c over it. **Refuted by:** a future union (≥300 mid legs) whose first-snapshot |mean| > 0.3c and median ≠ 0.
3. **Item 1 (maker shadow) gets a measured adverse number, not a rule.** On the 30.8% of STANDARD legs where a cheaper ask appeared within an hour, the mid was already −4.98c (median −1.70c) below the first snapshot when it did, with bid −4.71c — the "patient" price is selected by drift. Hypothesis: a maker fill at our price is conditional on a ~5c adverse repricing. Measurement: fill-confirmed shadow fills' post-fill mid drift. **Refuted by:** shadow fills whose post-fill drift is ≥ 0 (free improvement), which would revive the maker case.
4. **No RuleSet change.** Still no filled cell passes n≥50 + ex-top5>0 + CI-low>0; the $100 tier is dormant; item 2 (STANDARD adjudication, day 28) remains the only block on proving the question class; item 5 closed (0/7,681, 147× below gate).

---

## Reproduction

```
python3 scripts/profit-path-research.py             # 439 filled legs, CIs, coverage, verticals, item-2 ceiling
python3 scripts/profit-research-20261215.py         # union contradiction, tail/selection, 8/8 self-checks
python3 scripts/profit-delta-daily.py --hours 30    # today's 10 new ledgers
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION"
```
