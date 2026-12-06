**Kelly Window Report — 2026-12-05** (regime day 91 — FINAL READ)
Rules v75: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6744 | open $422 | net worth $7163 | realized $5266 | exposure 422/$3631 | drawdown 10.3% (realized basis, peak $7987 vs NW $7166)

**Last 24h:** 32 copies opened (5 main-lane, 27 lane) | $458 booked | realized $6.05 on the 10 of them already settled
**Settled in the last 24h (any open date):** realized $-13.95 across 24 trades
[KELLY] decisions in log: 4965 (355 sized, 4610 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (297); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (258)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 119 | $85 | $100 | $2435 (117 res) | $125 open |
| 0.20-0.40 | 159 | $21 | $100 | $-28 (158 res) | $18 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1709 copies, realized $2596
**Target check (mid/high-band ≈0):** 39/317 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2537 on 317 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-770 on n=46 vs $2,500 → ✗ short $3270 · all-time in regime $2435 on n=119 · same 30d by OPEN date (cohort opened in-window, 45/47 settled): $-750 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 278/317 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/317 ✗ ABOVE expected ≈0 — inspect | drawdown 10.3% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.
