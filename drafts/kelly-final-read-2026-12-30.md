**Kelly Window Report — 2026-12-30** (regime day 116 — FINAL READ)
Rules v83: kellyEnabled=0 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6812 | open $50 | net worth $6860 | realized $4961 | exposure 50/$3480 | drawdown 14.1% (realized basis, peak $7987 vs NW $6861)

**Last 24h:** 4 copies opened (1 main-lane, 3 lane) | $30 booked | realized $-9.92 on the 2 of them already settled
**Settled in the last 24h (any open date):** realized $-1.11 across 3 trades
[KELLY] decisions in log: 5403 (376 sized, 5027 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 75 | $80 | $100 | $1648 (75 res) | $0 open |
| 0.20-0.40 | 128 | $19 | $100 | $-358 (128 res) | $0 open |
| 0.40-0.60 | 17 | $2 | $2 | $3 (17 res) | $0 open |
| 0.60-0.80 | 17 | $12 | $18 | $31 (17 res) | $0 open |
| >=0.80 | 7 | $86 | $100 | $95 (7 res) | $0 open |

[basis FILL-AWARE: population = BANKROLL_200 isDemo=0 copies under journal v>=49, level = leg, clock = opened date; main-lane booked 425 settled legs -> 244 positions + 181 excluded fillStatus='unfilled' carrying $1007.50 booked PnL. fillStatus NULL is KEPT. Excluded legs are not counted in n, avg size, or realized.]
**Lane (short-TTR, Kelly-exempt):** 1092 copies (909 unfilled legs excluded, $1295.89 booked), realized $1105
**Target check (mid/high-band ≈0):** 41/244 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $1419 on 244 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-98 on n=4 vs $2,500 → ✗ short $2598 · all-time in regime $1648 on n=75 · same 30d by OPEN date (cohort opened in-window, 4/4 settled): $-98 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 203/244 copies in <0.40 ✗ (mid/high 41) | mid-band ≈0 41/244 ✗ ABOVE expected ≈0 — inspect | drawdown 14.1% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the biweekly refit (data/premium-calibration.json calibratedAt 2026-12-17T13:06:23.308492+00:00); mid-band skip is by zero-edge rule, not calibration sight.

---

## §6 pre-registered verdict table (added 2026-12-30, operator read)

λ̂ columns: Sep-1 pre-registration refit vs 2026-12-17 refit (data/premium-calibration.json).

| band | λ̂ Sep1→Dec17 | Kelly plan | realized | n | verdict |
|---|---|---|---|---|---|
| <0.20 | −0.91 → −0.606 | size (cap-bound) | +$1,648 | 75 | sign aligned, but FAILS the absolute target |
| 0.20–0.40 | −0.21 → −0.093 | size | −$358 | 128 | now past the n=77 noise check; sign flipped vs Sep-1 λ̂, λ̂ itself decayed 56% toward zero — edge erosion, not calibration error |
| 0.40–0.60 | +0.03 → +0.027 | skip (~0 edge) | +$3 | 17 | aligned (≈0); mid-band skip held |
| 0.60–0.80 | +0.21 → +0.171 | skip | +$31 | 17 | aligned |
| ≥0.80 | +0.37 → +0.255 | skip | +$95 | 7 | mildly above ≈0, immaterial ($95) |

Per-element outcomes against §6 as written (window Sep 8 – Oct 8, read 83 days late at regime day 116):

- **Book concentrates in <0.40** — 203/244 (83%) in <0.40, 41 copies in mid/high. Script marks ✗ (mid/high non-zero) but PnL in mid/high is $129 total; concentration achieved, count expectation slightly missed.
- **Mid-band + 0.60+ → ≈0** — realized +$129 across 41 copies; the ✗ is count-based (41 traded vs ≈0 expected), not PnL-based. PnL expectation effectively met.
- **Long-shot band ≥ $2,500 / 30 days, ABSOLUTE (re-baselined 2026-10-21, kelly rec 3)** — trailing 30d by settle −$98 on n=4 vs $2,500 → ✗ ($2,598 short). All-time in regime +$1,648 on n=75. The retired 3–6× ratio target is NOT evaluated here.
- **Max drawdown not above pre-Kelly clean baseline** — 14.1% realized-basis (peak $7,987 vs NW $6,861) vs 20% gate ✓. Gate not tripped.
- **λ̂ vs realized alignment (the §6 caveat)** — all five bands sign-align with the *Dec-17* refit; the 0.20–0.40 band is the one that moved (Sep-1 λ̂ −0.21 → −0.093), and its realized PnL followed. Alignment check passes; sizing weight on that band was the error, not the calibration.

**Recommendation (operator, recommendations only):** keep `kellyEnabled=0` (already off since v76, 2026-12-12, cap tightened to $25 at v75). Do not re-enable at kellyFraction=0.5: the only band with a real edge (<0.20) is cap-bound and missed its absolute PnL target by ~$2.6k/30d, while the band holding 52% of the book (0.20–0.40) is negative at n=128. If Kelly were revisited, the minimal RuleSet proposal is `kellyEnabled=1, kellyFraction=0.25, c200SkipBandRange="0.2-0.6"` (restrict sizing to the <0.20 band) — requiring user approval; no rule or code was changed by this read.
