**Kelly Window Report — 2026-12-17** (regime day 103 — FINAL READ)
Rules v78: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $7060 | open $25 | net worth $7087 | realized $5185 | exposure 25/$3593 | drawdown 11.3% (realized basis, peak $7987 vs NW $7085)

**Last 24h:** 10 copies opened (6 main-lane, 4 lane) | $59 booked | realized $-19.19 on the 10 of them already settled
**Settled in the last 24h (any open date):** realized $-18.13 across 12 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 75 | $80 | $100 | $1648 (75 res) | $0 open |
| 0.20-0.40 | 113 | $21 | $100 | $-331 (113 res) | $0 open |
| 0.40-0.60 | 9 | $2 | $2 | $1 (9 res) | $0 open |
| 0.60-0.80 | 16 | $12 | $18 | $29 (16 res) | $0 open |
| >=0.80 | 7 | $86 | $100 | $95 (7 res) | $0 open |

[basis FILL-AWARE: population = BANKROLL_200 isDemo=0 copies under journal v>=49, level = leg, clock = opened date; main-lane booked 370 settled legs -> 220 positions + 150 excluded fillStatus='unfilled' carrying $1007.50 booked PnL. fillStatus NULL is KEPT. Excluded legs are not counted in n, avg size, or realized.]
**Lane (short-TTR, Kelly-exempt):** 1004 copies (855 unfilled legs excluded, $1289.57 booked), realized $1312
**Target check (mid/high-band ≈0):** 32/220 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $1442 on 220 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-398 on n=7 vs $2,500 → ✗ short $2898 · all-time in regime $1648 on n=75 · same 30d by OPEN date (cohort opened in-window, 6/6 settled): $-298 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 188/220 copies in <0.40 ✗ (mid/high 32) | mid-band ≈0 32/220 ✗ ABOVE expected ≈0 — inspect | drawdown 11.3% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the biweekly refit (data/premium-calibration.json calibratedAt 2026-12-17T13:06:23.308492+00:00); mid-band skip is by zero-edge rule, not calibration sight.

---
## Verdict addendum (2026-12-17, composed report)
- Active ruleset is v78: **kellyEnabled=0** (0 since v76, 2026-12-12) — Kelly sizing is off; main path runs legacy sizing; v77 refuses main-path entry <0.20.
- Band sign check vs Sep-1 λ̂ (§6): <0.20 λ̂ −0.91 → realized +$1,648 (n=75) but trailing 30d by settle −$398 (n=7) vs $2,500 absolute target → FAIL (short $2,898). 0.20–0.40 UNRESOLVED (n=113, −$331) — noise-level, not evidence either way. 0.40–0.60 9 copies (avg $2, +$1); 0.60–0.80 16 copies (avg $12, +$29); ≥0.80 7 copies (avg $86, +$95) — mid/high counts 32/220 above expected ≈0, inspect.
- Drawdown 11.3% vs 20% gate ✓; exposure 25/$3,593 not binding.
- Recommendation (recommendations only): keep kellyEnabled=0 — retire the Kelly window; do not tune kellyFraction/caps off the unresolved 0.20–0.40 band; if long-shot band is revisited, address admission (<0.20) not sizing.
