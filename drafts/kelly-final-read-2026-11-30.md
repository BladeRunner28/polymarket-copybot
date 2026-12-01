**Kelly Window Report — 2026-11-30** (regime day 86 — FINAL READ)
Rules v74: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$100 minBet=$2 minEdge=2%

**State:** cash $7049 | open $267 | net worth $7303 | realized $5417 | exposure 267/$3701 | drawdown 8.4% (realized basis, peak $7987 vs NW $7317)

**Last 24h:** 17 copies opened (2 main-lane, 15 lane) | $205 booked | realized $0.00 on the 3 of them already settled
**Settled in the last 24h (any open date):** realized $8.64 across 20 trades
[KELLY] decisions in log: 4590 (339 sized, 4251 skipped). Top skip reasons: no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.481 ≤ price=0.505 (283); no edge: q=0.491 ≤ price=0.515 (247)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 111 | $88 | $100 | $2485 (110 res) | $100 open |
| 0.20-0.40 | 153 | $21 | $100 | $8 (152 res) | $18 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1605 copies, realized $2660
**Target check (mid/high-band ≈0):** 39/303 ✗ ABOVE expected ≈0 — inspect

**WEEKLY (7d):** 192 copies opened | realized $70.74

**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2623 on 303 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-831 on n=47 vs $2,500 → ✗ short $3331 · all-time in regime $2485 on n=111 · same 30d by OPEN date (cohort opened in-window, 47/48 settled): $-831 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 264/303 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/303 ✗ ABOVE expected ≈0 — inspect | drawdown 8.4% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.
