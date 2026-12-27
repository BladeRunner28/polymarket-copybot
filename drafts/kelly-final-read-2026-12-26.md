**Kelly Window Report — 2026-12-26** (regime day 112 — FINAL READ)
Rules v83: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6931 | open $14 | net worth $6945 | realized $5045 | exposure 14/$3523 | drawdown 13.0% (realized basis, peak $7987 vs NW $6945)

**Last 24h:** 8 copies opened (0 main-lane, 8 lane) | $52 booked | realized $-37.07 on the 8 of them already settled
**Settled in the last 24h (any open date):** realized $-31.68 across 10 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 75 | $80 | $100 | $1648 (75 res) | $0 open |
| 0.20-0.40 | 125 | $20 | $100 | $-357 (125 res) | $0 open |
| 0.40-0.60 | 17 | $2 | $2 | $3 (17 res) | $0 open |
| 0.60-0.80 | 17 | $12 | $18 | $31 (17 res) | $0 open |
| >=0.80 | 7 | $86 | $100 | $95 (7 res) | $0 open |

[basis FILL-AWARE: population = BANKROLL_200 isDemo=0 copies under journal v>=49, level = leg, clock = opened date; main-lane booked 417 settled legs -> 241 positions + 176 excluded fillStatus='unfilled' carrying $1007.50 booked PnL. fillStatus NULL is KEPT. Excluded legs are not counted in n, avg size, or realized.]
**Lane (short-TTR, Kelly-exempt):** 1061 copies (893 unfilled legs excluded, $1295.89 booked), realized $1188
**Target check (mid/high-band ≈0):** 41/241 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $1420 on 241 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-198 on n=5 vs $2,500 → ✗ short $2698 · all-time in regime $1648 on n=75 · same 30d by OPEN date (cohort opened in-window, 5/5 settled): $-198 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 200/241 copies in <0.40 ✗ (mid/high 41) | mid-band ≈0 41/241 ✗ ABOVE expected ≈0 — inspect | drawdown 13.0% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the biweekly refit (data/premium-calibration.json calibratedAt 2026-12-17T13:06:23.308492+00:00); mid-band skip is by zero-edge rule, not calibration sight.

---

## Pre-registered verdict (§6) — band λ̂ vs realized

| band | Sep-1 λ̂ | refit 12-17 λ̂ | realized (n) | verdict |
|---|---|---|---|---|
| <0.20 | −0.91 | −0.606 | +$1,648 (75) | sign aligned; absolute $2,500/30d target FAIL (30d: −$198, n=5) |
| 0.20–0.40 | −0.21 | −0.093 | −$357 (125) | UNRESOLVED through 2026-11-20 (sign flip at n=77 = noise) |
| 0.40–0.60 | +0.03 | +0.027 | +$3 (17 @ $2) | aligned-by-skip ✓ |
| 0.60–0.80 | +0.21 | +0.171 | +$31 (17 @ $12) | ≈0 expected — mild leakage |
| ≥0.80 | +0.37 | +0.255 | +$95 (7 @ $86) | ≈0 expected — mild leakage, largest avg size in window |

- Concentration: 200/241 (83%) in <0.40 ✓ against the <0.40 concentration expectation, but 41 mid/high copies ✗ vs the ≈0 expectation (script flags both fields ✗).
- Long-shot target (re-baselined 2026-10-21, absolute PnL): trailing 30d by settle −$198 on n=5 vs ≥$2,500 → FAIL. Caveat: kellyEnabled→0 at RuleSet v76 (2026-12-12), and kellyMaxSizeUsd cut $100→$25 at v75 (2026-12-03), so the trailing-30d window is largely post-Kelly — this is not a clean Kelly-sizing FAIL.
- Kelly was live v49 (2026-09-06) → v75 (2026-12-12); window ran well past the Oct-8 read date.
- Drawdown 13.0% vs 20% gate ✓; exposure 14/$3,523 — cap not binding.
- λ̂ refit signs unchanged vs Sep-1 (all five bands) → alignment check sign-consistent.

## Recommendation (proposal only — no rule change without user approval)

Do not re-enable Kelly as configured. Keep kellyEnabled=0 (current v83). The durable win was the zero-edge SKIP on ≥0.40 bands: pre-Kelly those bands booked −$400 on 979 copies (585 mid-band −$355), Kelly-window they booked +$129 on 41 copies. The <0.20 sizing did not demonstrate the $2,500/30d edge and its evidence is entangled with later cap cuts and the disable. Next RuleSet proposal: apply the edge-skip filter to ≥0.40 bands only, keep <0.20 on the legacy cap path, and re-test the absolute target on a clean kelly-on period before any re-enable.
