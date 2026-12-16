**Kelly Window Report — 2026-12-15** (regime day 101 — FINAL READ)
Rules v77: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $7070 | open $27 | net worth $7098 | realized $5197 | exposure 27/$3599 | drawdown 11.1% (realized basis, peak $7987 vs NW $7097)

**Last 24h:** 7 copies opened (4 main-lane, 3 lane) | $61 booked | realized $92.37 on the 6 of them already settled
**Settled in the last 24h (any open date):** realized $88.22 across 10 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 75 | $80 | $100 | $1648 (75 res) | $0 open |
| 0.20-0.40 | 109 | $22 | $100 | $-353 (109 res) | $0 open |
| 0.40-0.60 | 6 | $2 | $2 | $-1 (6 res) | $0 open |
| 0.60-0.80 | 14 | $13 | $18 | $26 (14 res) | $0 open |
| >=0.80 | 7 | $86 | $100 | $95 (7 res) | $0 open |

[basis FILL-AWARE: population = BANKROLL_200 isDemo=0 copies under journal v>=49, level = leg, clock = opened date; main-lane booked 354 settled legs -> 211 positions + 143 excluded fillStatus='unfilled' carrying $1007.50 booked PnL. fillStatus NULL is KEPT. Excluded legs are not counted in n, avg size, or realized.]
**Lane (short-TTR, Kelly-exempt):** 995 copies (844 unfilled legs excluded, $1289.57 booked), realized $1352
**Target check (mid/high-band ≈0):** 27/211 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $1414 on 211 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-698 on n=10 vs $2,500 → ✗ short $3198 · all-time in regime $1648 on n=75 · same 30d by OPEN date (cohort opened in-window, 10/10 settled): $-698 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 184/211 copies in <0.40 ✗ (mid/high 27) | mid-band ≈0 27/211 ✗ ABOVE expected ≈0 — inspect | drawdown 11.1% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the biweekly refit (data/premium-calibration.json calibratedAt 2026-12-15T12:00:57.008925+00:00); mid-band skip is by zero-edge rule, not calibration sight.
