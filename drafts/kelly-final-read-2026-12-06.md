**Kelly Window Report — 2026-12-06** (regime day 92 — FINAL READ)
Rules v75: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6881 | open $240 | net worth $7101 | realized $5220 | exposure 240/$3600 | drawdown 10.9% (realized basis, peak $7987 vs NW $7120)

**Last 24h:** 29 copies opened (3 main-lane, 26 lane) | $382 booked | realized $-35.10 on the 20 of them already settled
**Settled in the last 24h (any open date):** realized $-45.80 across 43 trades
[KELLY] decisions in log: 4996 (358 sized, 4638 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (297); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 121 | $84 | $100 | $2435 (119 res) | $125 open |
| 0.20-0.40 | 160 | $21 | $100 | $-46 (160 res) | $0 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1735 copies, realized $2568
**Target check (mid/high-band ≈0):** 39/320 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2519 on 320 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-650 on n=46 vs $2,500 → ✗ short $3150 · all-time in regime $2435 on n=121 · same 30d by OPEN date (cohort opened in-window, 45/47 settled): $-641 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 281/320 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/320 ✗ ABOVE expected ≈0 — inspect | drawdown 10.9% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.
