**Kelly Window Report — 2026-12-19** (regime day 105 — FINAL READ)
Rules v78: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6993 | open $50 | net worth $7045 | realized $5143 | exposure 50/$3572 | drawdown 11.8% (realized basis, peak $7987 vs NW $7043)

**Last 24h:** 12 copies opened (5 main-lane, 7 lane) | $99 booked | realized $-47.91 on the 8 of them already settled
**Settled in the last 24h (any open date):** realized $-60.11 across 11 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 75 | $80 | $100 | $1648 (75 res) | $0 open |
| 0.20-0.40 | 116 | $21 | $100 | $-346 (116 res) | $0 open |
| 0.40-0.60 | 13 | $2 | $2 | $6 (13 res) | $0 open |
| 0.60-0.80 | 17 | $12 | $18 | $31 (17 res) | $0 open |
| >=0.80 | 7 | $86 | $100 | $95 (7 res) | $0 open |

[basis FILL-AWARE: population = BANKROLL_200 isDemo=0 copies under journal v>=49, level = leg, clock = opened date; main-lane booked 390 settled legs -> 228 positions + 162 excluded fillStatus='unfilled' carrying $1007.50 booked PnL. fillStatus NULL is KEPT. Excluded legs are not counted in n, avg size, or realized.]
**Lane (short-TTR, Kelly-exempt):** 1017 copies (865 unfilled legs excluded, $1295.89 booked), realized $1271
**Target check (mid/high-band ≈0):** 37/228 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $1434 on 228 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-298 on n=6 vs $2,500 → ✗ short $2798 · all-time in regime $1648 on n=75 · same 30d by OPEN date (cohort opened in-window, 6/6 settled): $-298 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 191/228 copies in <0.40 ✗ (mid/high 37) | mid-band ≈0 37/228 ✗ ABOVE expected ≈0 — inspect | drawdown 11.8% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the biweekly refit (data/premium-calibration.json calibratedAt 2026-12-17T13:06:23.308492+00:00); mid-band skip is by zero-edge rule, not calibration sight.
