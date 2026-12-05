**Kelly Window Report — 2026-12-04** (regime day 90 — FINAL READ)
Rules v75: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6806 | open $375 | net worth $7177 | realized $5280 | exposure 375/$3638 | drawdown 10.1% (realized basis, peak $7987 vs NW $7180)

**Last 24h:** 16 copies opened (2 main-lane, 14 lane) | $197 booked | realized $0.00 on the 4 of them already settled
**Settled in the last 24h (any open date):** realized $-15.21 across 21 trades
[KELLY] decisions in log: 4824 (350 sized, 4474 skipped). Top skip reasons: no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.481 ≤ price=0.505 (287); no edge: q=0.531 ≤ price=0.555 (257)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 116 | $87 | $100 | $2435 (113 res) | $225 open |
| 0.20-0.40 | 157 | $21 | $100 | $-28 (157 res) | $0 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1682 copies, realized $2610
**Target check (mid/high-band ≈0):** 39/312 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2537 on 312 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-864 on n=45 vs $2,500 → ✗ short $3364 · all-time in regime $2435 on n=116 · same 30d by OPEN date (cohort opened in-window, 43/46 settled): $-788 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 273/312 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/312 ✗ ABOVE expected ≈0 — inspect | drawdown 10.1% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.
