**Kelly Window Report — 2026-12-11** (regime day 97 — FINAL READ)
Rules v75: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6829 | open $251 | net worth $7135 | realized $5180 | exposure 251/$3618 | drawdown 11.4% (realized basis, peak $7987 vs NW $7080)

**Last 24h:** 23 copies opened (7 main-lane, 16 lane) | $350 booked | realized $-8.94 on the 7 of them already settled
**Settled in the last 24h (any open date):** realized $-4.03 across 16 trades
[KELLY] decisions in log: 5290 (372 sized, 4918 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 123 | $83 | $100 | $2407 (123 res) | $0 open |
| 0.20-0.40 | 169 | $21 | $100 | $-56 (166 res) | $54 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1810 copies, realized $2566
**Target check (mid/high-band ≈0):** 39/331 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2481 on 331 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-823 on n=37 vs $2,500 → ✗ short $3323 · all-time in regime $2407 on n=123 · same 30d by OPEN date (cohort opened in-window, 30/30 settled): $-678 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 292/331 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/331 ✗ ABOVE expected ≈0 — inspect | drawdown 11.4% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.

## Composed verdict — 2026-12-11 (regime day 97; official window ended Oct 8, +64d re-read)

- **Band vs Sep-1 λ̂ / §6:** <0.20 ✓ aligned at all-time ($2,407 / 123) but FAILS the absolute
  target on the trailing 30d: −$823 on n=37 vs +$2,500 → short $3,323; regime pace $744/30d.
  0.20–0.40 −$56 on 166 resolved — UNRESOLVED (sign flip at n=77 was noise-level), not a loss.
  0.40–0.60: 0 copies — skip delivered exactly as pre-registered. 0.60–0.80 (+$13/23) and
  ≥0.80 (+$116/16) were expected ≈0; 39 copies got through, 16 at avg $94 cap-bound sizing
  despite expected-skip λ̂ (+0.21/+0.37). Inspect band mapping / Kalshi offset on that path.
- **Drawdown:** 11.4% vs 20% gate ✓. Exposure $251 / $3,618 cap (6.9%) — not binding.
- **Baseline:** pre-Kelly $134 / 1,290 copies; Kelly window $2,480 / 331 (97% from <0.20).
  Raw totals, different periods/samples — not a like-for-like rate.
- **Cap change caveat:** kellyMaxSizeUsd was $100 for v50–v74 and cut to $25 at v75 (2026-12-03).
  The window's long-shot PnL was earned at ~$83 avg size; the $2,500/30d absolute target is
  not arithmetically reachable at $25/position on ~12 settled long-shots/30d.

## Recommendation (proposal only — no rule change made)
Continue Kelly, no revert, hold current v75 caps. Kelly is the only main-lane profit engine
($2,480 vs $134) and both risk gates are green, but the long-shot band's trailing 30d is
negative at the old $100 size — raising caps now would scale a losing stretch, and the
absolute target was written for a $100-cap regime. Propose: (1) inspect the 39 high-band
sizing leaks; (2) restate the absolute target vs current cap at the next forward read
(~30d); (3) no change to kellyFraction before 0.20–0.40 resolves.
