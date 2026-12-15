**Kelly Window Report — 2026-12-14** (regime day 100 — FINAL READ)
Rules v77: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6985 | open $24 | net worth $7005 | realized $5109 | exposure 24/$3553 | drawdown 12.2% (realized basis, peak $7987 vs NW $7009)

**Last 24h:** 15 copies opened (7 main-lane, 8 lane) | $70 booked | realized $-25.06 on the 9 of them already settled
**Settled in the last 24h (any open date):** realized $-20.29 across 13 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 124 | $83 | $100 | $2387 (124 res) | $0 open |
| 0.20-0.40 | 178 | $20 | $100 | $-110 (178 res) | $0 open |
| 0.40-0.60 | 7 | $2 | $2 | $-3 (5 res) | $4 open |
| 0.60-0.80 | 25 | $17 | $50 | $16 (24 res) | $4 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1833 copies, realized $2568
**Target check (mid/high-band ≈0):** 48/350 ✗ ABOVE expected ≈0 — inspect

**WEEKLY (7d):** 109 copies opened | realized $-91.49

**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2407 on 350 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-698 on n=34 vs $2,500 → ✗ short $3198 · all-time in regime $2387 on n=124 · same 30d by OPEN date (cohort opened in-window, 31/31 settled): $-698 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 302/350 copies in <0.40 ✗ (mid/high 48) | mid-band ≈0 48/350 ✗ ABOVE expected ≈0 — inspect | drawdown 12.2% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.
