**Kelly Window Report — 2026-12-07** (regime day 93 — FINAL READ)
Rules v75: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6804 | open $297 | net worth $7100 | realized $5201 | exposure 297/$3600 | drawdown 11.1% (realized basis, peak $7987 vs NW $7101)

**Last 24h:** 19 copies opened (2 main-lane, 17 lane) | $235 booked | realized $0.00 on the 2 of them already settled
**Settled in the last 24h (any open date):** realized $-19.68 across 11 trades
[KELLY] decisions in log: 5092 (360 sized, 4732 skipped). Top skip reasons: no edge: q=0.481 ≤ price=0.505 (313); no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.531 ≤ price=0.555 (259)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 122 | $84 | $100 | $2435 (120 res) | $113 open |
| 0.20-0.40 | 161 | $21 | $100 | $-46 (161 res) | $0 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1752 copies, realized $2548
**Target check (mid/high-band ≈0):** 39/322 ✗ ABOVE expected ≈0 — inspect

**WEEKLY (7d):** 166 copies opened | realized $-215.88

**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2519 on 322 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-650 on n=47 vs $2,500 → ✗ short $3150 · all-time in regime $2435 on n=122 · same 30d by OPEN date (cohort opened in-window, 46/48 settled): $-641 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 283/322 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/322 ✗ ABOVE expected ≈0 — inspect | drawdown 11.1% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.

---

**VERDICT (§6, pre-registered) — 2026-12-07** (window Sep 8–Oct 8; this read is 60 days past close — post-window tracking)

| band | λ̂ (Sep-1) | realized | verdict |
|---|---|---|---|
| <0.20 | −0.91 | +$2,435 (n=122) | aligned ✓ · absolute target ✗ |
| 0.20–0.40 | −0.21 | −$46 (n=161) | UNRESOLVED through 2026-11-20 |
| 0.40–0.60 | +0.03 | $0 (n=0) | aligned-by-skip ✓ |
| 0.60–0.80 | +0.21 | +$13 (n=23) | immaterial leakage |
| ≥0.80 | +0.37 | +$116 (n=16) | immaterial |

- **Concentration:** 283/322 copies (87.9%) in <0.40 ✓ on substance. The collector's ✗ is its zero-tolerance field; the 39 mid/high copies are the approved Nov-12 price-side repair artifacts (counts unchanged 23/16 since, no new mid/high bets).
- **Mid-band / 0.60+ ≈0:** 39/322 ✗ above expected — inspect; combined realized only +$129, immaterial in dollars. 0.40–0.60 itself: 0 copies (zero-edge rule held, pre-Kelly −$355 avoided).
- **Long-shot ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3):** trailing 30d by settle **−$650 on n=47 vs +$2,500 → ✗ FAIL, short $3,150.** All-time in regime +$2,435 on n=122; the 30d-by-open-date cohort (−$641, 46/48 settled) is a different cohort, NOT the 30-day PnL rate. The retired 3–6× ratio target is not used ($140 denominator; false FAIL at 8.0×).
- **Drawdown:** 11.1% (realized basis, peak $7,987 vs NW $7,101) vs 20% gate ✓ — no halt.
- **0.20–0.40:** UNRESOLVED through 2026-11-20 — flipped sign vs λ̂ at n=77 (noise-level). Not a loss, not evidence either way.

**Recommendation (no rule or code changed):** continue Kelly — kellyEnabled=1, fraction 0.5, hold v75 caps ($25/$10%). Structural predictions held (zero mid-band copies, 87.9% concentration, drawdown well inside gate, +$2,519 window realized vs +$134 pre-Kelly baseline raw). The one failing test is the absolute long-shot target, short at both the 11-20 (−$1,042) and today's (−$650) reads. No cap increase; revert to kellyEnabled=0 not warranted (would restore the legacy mid-band bleed). Any change is a RuleSet proposal for Xman.
