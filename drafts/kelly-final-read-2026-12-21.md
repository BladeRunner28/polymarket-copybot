**Kelly Window Report — 2026-12-21** (regime day 107 — FINAL READ)
Rules v78: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6972 | open $17 | net worth $6988 | realized $5089 | exposure 17/$3544 | drawdown 12.5% (realized basis, peak $7987 vs NW $6989)

**Last 24h:** 11 copies opened (6 main-lane, 5 lane) | $43 booked | realized $-20.12 on the 11 of them already settled
**Settled in the last 24h (any open date):** realized $-47.56 across 14 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 75 | $80 | $100 | $1648 (75 res) | $0 open |
| 0.20-0.40 | 120 | $20 | $100 | $-366 (120 res) | $0 open |
| 0.40-0.60 | 17 | $2 | $2 | $3 (17 res) | $0 open |
| 0.60-0.80 | 17 | $12 | $18 | $31 (17 res) | $0 open |
| >=0.80 | 7 | $86 | $100 | $95 (7 res) | $0 open |

[basis FILL-AWARE: population = BANKROLL_200 isDemo=0 copies under journal v>=49, level = leg, clock = opened date; main-lane booked 406 settled legs -> 236 positions + 170 excluded fillStatus='unfilled' carrying $1007.50 booked PnL. fillStatus NULL is KEPT. Excluded legs are not counted in n, avg size, or realized.]
**Lane (short-TTR, Kelly-exempt):** 1033 copies (879 unfilled legs excluded, $1295.89 booked), realized $1241
**Target check (mid/high-band ≈0):** 41/236 ✗ ABOVE expected ≈0 — inspect

**WEEKLY (7d):** 70 copies opened | realized $-26.79

**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $1411 on 236 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-198 on n=5 vs $2,500 → ✗ short $2698 · all-time in regime $1648 on n=75 · same 30d by OPEN date (cohort opened in-window, 5/5 settled): $-198 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 195/236 copies in <0.40 ✗ (mid/high 41) | mid-band ≈0 41/236 ✗ ABOVE expected ≈0 — inspect | drawdown 12.5% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the biweekly refit (data/premium-calibration.json calibratedAt 2026-12-17T13:06:23.308492+00:00); mid-band skip is by zero-edge rule, not calibration sight.

---

## Pre-registered verdict (§6) — appended by reporter 2026-12-21

Window Sep 8 – Oct 8 closed 74 days ago; this is the final read. Kelly live v49–v75, disabled at v76 (2026-12-12); current v78 has kellyEnabled=0.

| band | λ̂ (Sep-1) | realized | verdict |
|---|---|---|---|
| <0.20 | −0.91 | +$1,648 (n=75) | carried the window, but 30d trailing (by settle) −$198 on n=5 |
| 0.20–0.40 | −0.21 | −$366 (n=120) | UNRESOLVED through 2026-11-20 (sign flip at n=77 is noise-level) |
| 0.40–0.60 | +0.03 | +$3 (n=17) | ≈0 as expected ✓ |
| 0.60–0.80 | +0.21 | +$31 (n=17) | ≈0, mildly positive |
| ≥0.80 | +0.37 | +$95 (n=7) | positive, count above ≈0 expectation, immaterial $ |

Expectations:
- Concentration in <0.40: 195/236 = 82.6% ✓ MET.
- Mid/high-band counts → ≈0: 41/236 ✗ — 41 copies (+$129 total, ~$3.15/copy).
- Mid-band realized ≈0: met in PnL (+$3/$31/$95); fails on count.
- Long-shot absolute target ≥$2,500/30d: ✗ FAIL — trailing 30d −$198 vs $2,500 (short $2,698); all-time regime +$1,648 on n=75.
- Drawdown: 12.5% vs 20% gate ✓ (no halt flag).

Raw comparison (not like-for-like rates): pre-Kelly baseline +$134 on 1,290 resolved; Kelly-window main-lane +$1,411 on 236.
0.20–0.40 note: report as UNRESOLVED through 2026-11-20 — not a loss, not evidence either way.

**Recommendation (recommendations only — no rules or code changed):** Kelly is already OFF (v76, 2026-12-12) and should stay off at current parameters — do not re-enable. Two of four §6 gates failed (long-shot absolute target, mid/high count). If the long-shot edge is revisited at scale, it needs a fresh RuleSet proposal (e.g., main-path price floor ≥0.20 per the 2026-12-12 forensics, explicit long-shot clip cap) rather than a silent re-enable; 0.20–0.40 stays unresolved until n grows.
