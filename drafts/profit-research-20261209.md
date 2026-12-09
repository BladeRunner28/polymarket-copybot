# Profit research — 2026-12-09

**Standard basis (every figure below, unless labelled otherwise):** cost =
`PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); PnL = `realizedPnl`,
`status IN ('closed','resolved')` (TR-15 OR); `isDemo=0`; dedupe = first leg per
(bot,wallet,market,outcome); clock = `openedAt` entry vintage; CI = **market-clustered** bootstrap,
2,000 draws. Instrument: `scripts/profit-path-research.py` (read-only, `mode=ro`).

**Second basis on disk today:** the 07:40 review (`drafts/profit-recs-20261209.md`, instrument
`scripts/profit-fill-selection-20261209.py`) reads **outcome labels + event-family clustering +
fees netted + modern era only (since 11-15)**. It is not the same population and the two are not
interchangeable; where they disagree, the basis is named.

---

## 1. Measure first

Fill-confirmed book: **391 legs, $5,900 at risk, −$886, −15.0%**, CI **[−43.3, +19.3]**.

- Delta vs 12-08: **+4 legs, +$61 risk, −$36 PnL** (new verdicts today: 2 esports + others; newest
  verdict 2026-12-09T13:46Z). Nothing structural moved.
- Ex-$100 clip: 368 legs / $3,600 / **−$76 (−2.1%)**, CI [−25.1, +25.5]; ex-top-3 **−18.2%**,
  CI [−33.7, −1.1]. The class is still carried by three legs.
- **$100 clip: 23 legs / $2,300 / −$810 (−35.2%)**, 2 wins, 8.7% vs 14.4% break-even, ex-top-3
  −$1,857. That one cell is **91%** of the −$886 filled loss. No new $100 fill since 2026-11-27.
- Penny band 0.00–0.10: 22 legs / $1,055 / **−$748 (−70.9%)** = 84% of the filled loss.
- Vertical (filled): **question 56 legs −$779 (−50.2%)**, CI [−73.1, −18.5]; **sports 222 legs
  +$860 (+34.4%)**, CI [−24.8, +103.1] but **ex-top-3 −20.7%**; esports 77 legs −$787 (−54.0%),
  CI [−76.4, −20.2]; other 36 −$180.
- Coverage: C-200 **1,334/3,381 = 39.5%** all-time, 100% on every entry vintage in the last 15 days;
  **STANDARD 0/10,206 = 0.0% (23rd consecutive day)**. Item 2's 60% gate remains unreachable by
  construction (attainable 29.4% C-200 / 6.2% STANDARD; question flow 10 legs/7d → 4.0 years to 300).

**Reconciliation with the 07:40 read (direction agrees, magnitude does not):**

- 0.60–0.80: **+4.4% on 91 booked filled legs** (+$31, ex-top-3 +$12) here vs **+10.4% net on 181
  outcome-labelled modern intents**, family CI [+0.5, +19.3], there. Different label (booked PnL vs
  settlement), different population (fills vs all intents), fees netted there. Same sign, both thin.
- 0.20–0.40: **−7.3% on 158 booked filled legs** here vs −19.4% on 205 outcome-labelled intents
  there. Same sign.
- Kelly main path: the 07:40 read's **−79.1% on 25 filled legs, CI [−95.5, −12.0]** is the only
  cell on either basis whose loss CI excludes zero.

## 2. Approved path — deltas only

1. **Maker-vs-taker shadow:** no new accrual (the 12-06 refutation stands: 9.4% of tape-analysable
   dispatches reach our level in 1h ≈ 0.6 fills/day vs 6.7/day needed for 200 in 30 days). Day 22
   of 30. Nothing to do.
2. **STANDARD fill adjudication:** 0/10,206, 23rd day; attainable coverage 6.2%. The 12-05 verdict
   (close as answered NO, not "wait") is unchanged.
3. **$100 clip cap:** executed as v75 (`mainPathShortTtrSkipClipUsd=60`, 11-30). 0 new $100 entries
   since 12-03 (max leg <$40 both lanes). Forward refutation sample frozen at **6 of 40 filled,
   −$600** — it cannot mature before go-live (0.337 fills/day → 2027-03-09).
4. **ML objective re-point:** no movement. `ml-train*.py` still train on outcomes; observe lane is
   11,140 observations / 3,213 settled markets, **0 of 15 nominal hits**, every quintile negative
   net (baseline −5.73%). No fill/adverse-selection model exists yet.
5. **LIP:** still CLOSE, and now closed on the second feed too (§3).

## 3. Research (external, cited)

**Polymarket changelog** (docs.polymarket.com/changelog, read 2026-12-09):

- **Dec 9: Holding Rewards 3.25% → 5% annualized**, paid on position value at mid, hourly sample,
  daily payout (also docs.polymarket.com/concepts/positions-tokens). **Priced against our book:
  $0.00/day.** The eligible set is a fixed list (help.polymarket.com/en/articles/13364459; that article's rate line
  still reads 3.25% from its June revision — the 5% is the changelog's): 2028 US
  president/nominee/party, 2026 midterms, five "leader out before 2027" markets, RU–UA ceasefire
  before 2027, 2026 crypto price ladders. Our open book is **$3,450.95 across 314 legs and 0 of it**
  sits in any eligible event — the "election" inventory is 2027 **French** presidential and 2027
  **Argentina**, which Polymarket does not pay on. New probe in the instrument prints this daily.
- Dec 4: `GET /v2/positions/snapshot` (end-of-day positions with cost basis) and UMA state on
  `/v2/resolutions`. Accounting/reconciliation surface — no decision changes; note only.
- **Dec 14 CLOB deprecations** (`associate_trades`, `asset_id` filters on `/orders` and
  `/v1/trade/open-orders`): `grep` across `src/ scripts/ rust-sidecar/src` finds **zero** use. No
  exposure.

**Kalshi** (docs.kalshi.com/changelog + `scripts/lip-ledger.py`):

- `GET /dlp_programs` (new): Designated Liquidity Provider listings — application-based, not a
  retail reward lane. Not applicable.
- **The one feed that could have reopened LIP does not:** `--schedules` (new 11-19 endpoint),
  **601 schedules, 0 above the $0.0131 gate**, best $0.002083/contract-hour (6.3× below), window mix
  1d:17 / 7d:464 / 14d:120, **no ≤2h window exists in the feed**. Cross-checks 509/598 series within
  25% of the program ceiling it describes, so it is the same economics, not a second chance.
- Programs: 235,036 usable, 63,340 above gate *structurally* (26.9%) — but 78.5% of those are ≤2h
  windows not on the live menu. **Live menu 7,962 programs, 1 above gate** (KXCHISNOWM-26DEC-2,
  same as 12-08), **outside our 540-ticker quote universe (0 above gate, max 0.001120)**. Measured
  ledger: **+$0.0000891/contract-hour over 32,793 counted hours = 147× below gate.** DECISION: CLOSE.

**arXiv q-fin.TR** (both 2026-12-07):

- *Adverse Selection and Fill Timing in Limit Orders: A Dynamic Competing-Risks Framework*
  (arXiv:2612.12087) — jointly models fill timing and toxic fills; all encoders beat an uninformed
  fill-timing baseline, but **toxicity gains are horizon-dependent and vanish at long horizons with
  a scarce toxic class**. Transfer check: equities-style passive orders, no prediction markets; it
  is a hypothesis for item 4 (fill/adverse-selection target), not an import. Its horizon warning
  matches our 1h markout (−3.11c on fills, no hit-rate difference).
- *Bounds on Trading Exposure in Event Contracts* (arXiv:2612.10349) — position controls in dollars
  at risk vs contract counts; relevant to capacity/limits framing, not to any rule we can fire.

**GitHub / forums:** MIT-licensed Kalshi LIP runners exist (`nickbitzis/kalshi-maker`,
`prettyzebrababy/kalshi-line-keeper`) — nothing to import: the reward schedule, not the bot, is the
blocker (0/601 schedules above gate). Reddit Atom endpoints returned 302/429 from this host today,
so **no forum change-detection read** — a source-status note, not a finding.

## 4. The ranking (no new item today)

Nothing in today's measurement justifies a new rule, so the ranking is the one already on the table
from the 07:40 review — Lane A, awaiting your approval:

1. **Halt the C-200 Kelly main path** (−79.1%, CI excludes zero; the only CI-negative cell).
2. **Cap 0.20–0.40 at $5, lift 0.60–0.80 to a net ×2** (paired family CI [+7.7,+52.5]pp).
3. **Band-scoped taker shadow on 0.60–0.80** (75% of the band's intents never fill; 7.2c of
   break-even slippage).

I add **nothing** to that list. The two venue changes of the day are worth $0.00/day and $0.00/day.

## 5. What would unlock a change

- 0.60–0.80 forward cohort **n≥60 with family-CI-low > 0** → the ×2 lift; forward **n≥40 at ≤2c
  taken at ask, net ROI > 0 and fill rate ≥70%** → the taker arm.
- 0.20–0.40 forward **n≥40 with ROI > 0** → restore the band.
- Kelly main path forward **≥25 filled legs at hit ≥ break-even − 2pp** → restore it.
- LIP: **any live or quote-universe program ≥ $0.0131**, or a **≤2h window reappearing in
  `incentive_schedules`** (currently zero).
- Holding Rewards: eligible-set exposure **>$1,000 open** (≈$0.14/day) would make carry worth
  pricing into hold-vs-exit; today it is $0.00.

## 6. Lane B change shipped with this note

`scripts/profit-path-research.py` gained a **Holding Rewards exposure probe** (open book ∩ eligible
event list, implied carry at 5%). Read-only; changes no decision. Reproduce:

```
python3 scripts/profit-path-research.py | grep -A 8 "VENUE CARRY"
python3 scripts/lip-ledger.py --schedules | grep -A 8 "RECURRING SCHEDULES"
```

Full artifact: `data/profit-path.json` (`holding_rewards`, `filled_ci`, `coverage_by_lane`).
