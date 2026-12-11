**Kelly Window Report — 2026-12-10** (regime day 96 — FINAL READ)
Rules v75: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6955 | open $130 | net worth $7084 | realized $5184 | exposure 130/$3592 | drawdown 11.3% (realized basis, peak $7987 vs NW $7084)

**Last 24h:** 14 copies opened (0 main-lane, 14 lane) | $185 booked | realized $-14.88 on the 4 of them already settled
**Settled in the last 24h (any open date):** realized $22.10 across 12 trades
[KELLY] decisions in log: 5275 (365 sized, 4910 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 122 | $84 | $100 | $2432 (122 res) | $0 open |
| 0.20-0.40 | 163 | $21 | $100 | $-82 (163 res) | $0 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1794 copies, realized $2571
**Target check (mid/high-band ≈0):** 39/324 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2480 on 324 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-345 on n=40 vs $2,500 → ✗ short $2845 · all-time in regime $2432 on n=122 · same 30d by OPEN date (cohort opened in-window, 31/31 settled): $-201 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 285/324 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/324 ✗ ABOVE expected ≈0 — inspect | drawdown 11.3% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.
