**Kelly Window Report — 2026-12-31** (regime day 117 — FINAL READ)
Rules v84: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6833 | open $24 | net worth $6881 | realized $4958 | exposure 24/$3490 | drawdown 14.1% (realized basis, peak $7987 vs NW $6858)

**Last 24h:** 1 copies opened (0 main-lane, 1 lane) | $5 booked | realized $0.00 on the 0 of them already settled
**Settled in the last 24h (any open date):** realized $-3.34 across 2 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 75 | $80 | $100 | $1648 (75 res) | $0 open |
| 0.20-0.40 | 128 | $19 | $100 | $-358 (128 res) | $0 open |
| 0.40-0.60 | 17 | $2 | $2 | $3 (17 res) | $0 open |
| 0.60-0.80 | 17 | $12 | $18 | $31 (17 res) | $0 open |
| >=0.80 | 7 | $86 | $100 | $95 (7 res) | $0 open |

[basis FILL-AWARE: population = BANKROLL_200 isDemo=0 copies under journal v>=49, level = leg, clock = opened date; main-lane booked 425 settled legs -> 244 positions + 181 excluded fillStatus='unfilled' carrying $1007.50 booked PnL. fillStatus NULL is KEPT. Excluded legs are not counted in n, avg size, or realized.]
**Lane (short-TTR, Kelly-exempt):** 1093 copies (910 unfilled legs excluded, $1295.89 booked), realized $1101
**Target check (mid/high-band ≈0):** 41/244 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $1419 on 244 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-98 on n=4 vs $2,500 → ✗ short $2598 · all-time in regime $1648 on n=75 · same 30d by OPEN date (cohort opened in-window, 4/4 settled): $-98 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 203/244 copies in <0.40 ✗ (mid/high 41) | mid-band ≈0 41/244 ✗ ABOVE expected ≈0 — inspect | drawdown 14.1% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the biweekly refit (data/premium-calibration.json calibratedAt 2026-12-17T13:06:23.308492+00:00); mid-band skip is by zero-edge rule, not calibration sight.
