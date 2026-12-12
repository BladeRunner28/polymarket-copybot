# Profit research — 2026-12-12

**Instruments (all committed with this file):** `scripts/profit-path-research.py` (§1, §4),
`scripts/standard-fill-stamp.ts` (booth, §4), **`scripts/profit-penny-era-20261212.py`** (§2 — new),
**`scripts/standard-haircut-20261212.py`** (§3 — new). Every figure below re-runs from one of them.

**Basis (unchanged):** cost = `simulatedPositionSize` (**dollars at risk**, not notional);
PnL = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR); `isDemo=0`;
dedupe = first leg per (botId, walletAddress, marketId, outcome); clock = entry vintage
(`openedAt`), never settlement date; CI = market-clustered bootstrap (resample markets).
**This is the booked (EXIT) basis throughout.** The 07:47 sibling review (`0f1115b7`) prints the
same legs on the OUTCOME-at-entry basis; the two are different instruments, not a contradiction.

---

## 1 · The provable book — delta only

| measure | today | 12-11 | delta |
|---|---|---|---|
| fill-confirmed | 410 legs / $6,141 / **−13.6%** CI [−40.3, +21.1] | 400 / −14.5% | +10 legs, +0.9pp |
| ex-$100 clip | 387 / $3,841 / **−0.7%** CI [−22.4, +23.4] | 377 / −1.5% | +10 |
| $100 clip | 23 / $2,300 / **−35.2%** | 23 / −35.2% | **97% of the filled loss** |
| question (filled) | 56 / $1,551 / **−50.2%** CI [−73.1, −18.5] | 56 | unchanged |
| esports (filled) | 86 / $1,588 / **−47.1%** CI [−70.2, −12.5] | 80 / −54.1% | +6 legs |
| sports (filled) | 229 / $2,578 / **+34.3%** CI [−24.7, +101.2] | 226 | ex-top-3 **−19.0%** |

- The $100 clip's share of the filled loss rose 93.5% → **97.0%** only because everything else
  now nets to −$25. No new losses.
- **ex-$100 does not survive its own tail:** −0.7% ex-top-0 → **−15.7%** ex-top-3 → −28.1%
  ex-top-10. Three legs carry the sign. Nothing in the non-$100 book is distinguishable from zero
  in either direction.
- New verdicts in 24h: sports 12 legs in 7d (+$9.44, ex-top-3 **−$34.12**), esports 12 (+$20.77,
  ex-top-3 **−$89.91**), other 11 (−$67.47). Same pattern at smaller scale.

**Coverage by lane:** BANKROLL_200 **40.3%** (1,382/3,429, recent vintages 87.5–100%);
STANDARD **0% in the ledger, day 25**. STANDARD's booth stamped **497 of 1,133** post-L2 legs
(**43.9%**, was 488/1,123 = 43.5%). The booth is read-only by design; the ledger gap is the
booth not having a writer, not a missing measurement.

---

## 2 · The measurement of the day: the band we doubled twice is not the thing losing

v62 (2026-10-12) raised `c200LongshotBandFactor` 2.5 → 3.5 on the claim *"<0.20 is the only
significantly positive band: excess +18.73pp, z=+6.38"*. That claim was re-measured today at
**+7.20pp lifetime, +2.50pp 90d, −1.74pp 30d** (sibling §3d). So: is the band still an edge?

All lanes, booked PnL, sub-0.20:

- **pre-v62:** 445 legs / $8,886 / **+81.0%** (+$7,202)
- **v62-v74:** 240 legs / $9,265 / **−5.3%** (−$491), mean clip **$19.97 → $37.21**, p90 $20 → **$100**
- **v75+:** 59 legs / $1,125 / **−20.0%** (−$225), 8.8 days

Two facts the table hides, both printed by the script:

1. **The factor bit.** Mean clip in sub-0.20 went from $19.97 to $37.21 (p90 $20 → $100). The
   change is real and it is an exposure change, not a cosmetic one.
2. **The loss is the $100 clip, again.** Removing legs ≥$90:

| era | all | ex-$100 |
|---|---|---|
| pre-v62 | +81.0% | **+50.0%** CI [+11.5, +97.2] |
| v62-v74 | −5.3% | **+23.2%** CI [−11.1, +61.8] |
| v75+ | −20.0% | **−20.0%** CI [−30.0, −11.0] (n=59, no $100 legs) |

So the honest read: **the band did not invert on any leg we could size.** Post-v62 sub-0.20 without
the $100 clip is *positive* (+23.2%) and its CI spans zero. The single CI-separated negative
non-$100 cell in the whole book is the **last 8.8 days** (−20% on 59 legs, $25/day), which is
either the edge decaying or a short window; 59 legs cannot tell them apart.

**No cut is licensed, and I am not proposing one.** The tempting move — revert the ×3.5 — is
refuted by the ex-$100 column: on the population the factor actually sizes, the band still earns.
*Unlock:* forward sub-0.20 ex-$100 reaching **n≥200** (3 weeks at 6.7 legs/day) with CI-high
still < 0 → then cut the factor to 2.5. *Refutation:* if that cohort's CI-low exceeds +10%,
revert this paragraph, not the rule.

---

## 3 · The booking haircut, now reproducible — and 12-11's number was mixed-basis

`standard-haircut-20261212.py` recomputes yesterday's hand-computed "3.02% of cost" per leg, as a
fraction of cost: `(ask − booked) / booked`, dollar-weighted. At the **first snapshot** (0–10s, no
waiting, no hindsight), on 191 legs / $2,985:

- **ask is +1.014c above the booked price = 3.54% of cost** (unweighted mean 3.97%, median 1.45%)
- by band: 0.00–0.10 **9.33%**, 0.10–0.20 **12.35%**, 0.20–0.40 2.90%, 0.40+ 1.41%
- booked price sits within 0.5c of the mid on **73.3%** of legs; at-or-better only **8.9%**

The same script at the widest window prints **−1.52%** — *negative*. That is the whole reason the
method is stated: min-ask over 60 minutes is hindsight, and the sign of the "haircut" flips with
window width. **12-11's 3.02% did not reproduce at either window** (band counts in that table —
35/57/138/258 — match the 5–30m bucket, while the ask−booked figure came from the first-snapshot
row). Same sign, same order, better method: quote **3.54%**, first snapshot only.

At 3.54% of STANDARD's 90-day cost ($10,161) that is **−$360**, taking the lane from +1.8% to
**−1.7%** (12-11 said −1.2% on 3.02%). Recommendation unchanged, number corrected.

---

## 4 · Approved path — deltas only

1. **Maker-vs-taker shadow — day 25/30.** Latest `c200-printthrough` run (2026-12-12 07:56Z,
   1,408 intents): reached-at-1h **191 (13.6%)**, seller-at-level **93 (6.6%)**. The card's own
   gate needs 6.7 reaches/day; the measured rate has been 2.12/day → ~64 by 12-17 against 201
   needed. **This one will refute on schedule**; nothing to decide until it does.
2. **STANDARD fill adjudication — MOVED.** Booth +9 legs (488 → 497, 43.9%). Ledger still 0%.
   Question-class attainable ceiling unchanged: 29.4% (C-200), 6.3% (STANDARD) vs the 60% gate.
3. **$100 clip cap** — in force; no new $100 fill since 11-27; forward clock **6 filled settled
   of 40, all −100%** (−$600). Waiting.
4. **ML objective re-point** — not re-measured today; no new evidence either way.
5. **Kalshi LIP** — re-read in full: **0 of 9,365 live/upcoming programs above $0.0131**, max
   ceiling **$0.010729** (was $0.002305 on 12-11). The ceiling moved because the live menu now
   includes the 24h `KXAAAGASM` AAA-gas market with a $515 pool — 1.2× below the gate at 100%
   share of a market that has no capacity. **Still CLOSE.**

---

## 5 · Outside the book

- **Polymarket changelog:** newest entry still **2026-12-11** (`/prices-history` 410). Nothing new
  (https://docs.polymarket.com/changelog.md, read 2026-12-12).
- **Kalshi changelog:** newest entries **2026-12-17** — subaccount on margin orders, order-group
  market multipliers, spec error-model, `strike_period` omission, `limit` clamping. **No fee, no
  incentive, no LIP change** (https://docs.kalshi.com/changelog.md, read 2026-12-12).
- **Tradytics, "The 10-cent tax"** (2026-12-01, https://tradytics.com/studies/the-10-cent-tax):
  34,308 Polymarket **finance** markets, 10.9M taker fills, 637,274 wallets. Takers at **1–5c
  recover $0.26/$1.00** (event-CI $0.17–0.38), 6–10c $0.59, 11–20c $0.82; wallets with ≥75% of
  stake in ≤10c contracts: 99% negative, **$0.12 back per $1.00**. *Transfer review:* Polymarket,
  taker side, settled — the same mechanism we sit in. Its 1–5c −74% matches our filled
  **0.00–0.10 cell at −71.6%** (n=23) to within the study's own CI. **Corroboration, not a rule:**
  it says the longshot *level* is what costs, which our own ex-$100 era table does not support at
  our sizes. It also prices the maker side at only ~2.3% of collateral per contract — the same
  order as the 3.54% haircut, i.e. the maker lane pays units of percent, not tens.
- **ProbPing** (https://probping.com/spreads/, read 2026-12-12): 53 live Polymarket↔Kalshi pairs
  with fee-adjusted net edge. Visible edges: **+0.83c, +0.23c, +0.06c, −0.01c** on 98–100c pairs
  (0.2–0.8% of capital); every pair is flagged *unverified match* with rule-diff HIGH/MEDIUM.
  Same order as our 0.2–0.3% sampler. **No new arb lane.**
- **arXiv q-fin.TR** (25 listings read 2026-12-12): one new since 12-11 — 2612.16128 (asymmetric-
  information stock trading, 12-10). Not prediction-market, not execution. No import.
- **GitHub (read-for-ideas):** `JNeuvonen/keronisengine` (C++20, Polymarket-capable, 0 stars,
  pushed 12-07) and `matiascorrea2024-star/prediction-markets-intelligence-api` (no licence →
  read-only, 1 star) are odds/arb plumbing, not fill models. Nothing to read for this question.
- **Community: no channel again today.** reddit.com `.json`/`.rss` and `rss.reddit.com/r/*` are
  blocked from this host (login wall / 0 bytes); PullPush's archive is stale at 2026-10-13.
  Substituted HN Algolia as change detection (below). Stated as a gap.
- **HN Algolia** (stories, read 2026-12-12): the only new market-structure item in ten days is
  ProbPing (12-10) and SpreadRadar (12-09) — both cross-venue scanners. No fee/reward news.

---

## 6 · Ranking

**1. Charge the ask, not the mid, in STANDARD's booking (unchanged proposal, corrected number).**
*Hypothesis:* the lane's edge is booked at a mid it cannot transact at. *Measurement:* 191
first-snapshot legs, ask−booked +1.014c = **3.54% of cost** (9.3% sub-0.10, 12.4% in 0.10–0.20).
*Decision rule:* book the ask once ≥300 stamped legs exist — 497 exist. *Refutation:* on the next
300 stamped legs, if ask−booked lands within ±0.3c on the **first-snapshot** row, the mid is
attainable and the change is void. *Before/after:* 90-day STANDARD +1.8% → **−1.7%** (−$360 on
$10,161); all-time +7.2% → **+3.6%** (−$4,162 on $117,558). **Value ≈ $360/90 days; $4,162 on the
all-time book.** Lane A — not shipped.

**2. Nothing else is licensed.** The $100 cap is in force and its sample is 6/40, all losers.
The sub-0.20 band is *not* a cut candidate on today's measurement (ex-$100 it is +23.2% across
post-v62). Maker-first will refute on schedule. LIP pays $0 at 1.2× below gate.

**3. One thing to watch, no action:** post-v75 sub-0.20 ex-$100, 59 legs, **−20.0%**
CI [−30.0, −11.0]. At 6.7 legs/day it reaches the n=200 unlock in ~3 weeks.

---

*Deliverable: this draft. Sibling review from 07:47 today is `drafts/profit-recs-20261212.md`
(`0f1115b7`) — OUTCOME-at-entry basis, fill-lever class retired there, not re-derived here.*
