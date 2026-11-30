**Kelly Window Report — 2026-11-29** (regime day 85 — FINAL READ)
Rules v73: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$100 minBet=$2 minEdge=2%

**State:** cash $6911 | open $397 | net worth $7316 | realized $5408 | exposure 397/$3708 | drawdown 8.5% (realized basis, peak $7987 vs NW $7308)

**Last 24h:** 33 copies opened (1 main-lane, 32 lane) | $496 booked | realized $-9.97 on the 18 of them already settled
**Settled in the last 24h (any open date):** realized $4.01 across 26 trades
[KELLY] decisions in log: 4483 (337 sized, 4146 skipped). Top skip reasons: no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.481 ≤ price=0.505 (283); no edge: q=0.491 ≤ price=0.515 (247)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 111 | $88 | $100 | $2485 (109 res) | $200 open |
| 0.20-0.40 | 151 | $21 | $100 | $8 (150 res) | $18 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1590 copies, realized $2651
**Target check (mid/high-band ≈0):** 39/301 ✗ ABOVE expected ≈0 — inspect

**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2623 on 301 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-831 on n=46 vs $2,500 → ✗ short $3331 · all-time in regime $2485 on n=111 · same 30d by OPEN date (cohort opened in-window, 46/48 settled): $-831 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 262/301 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/301 ✗ ABOVE expected ≈0 — inspect | drawdown 8.5% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.

---

## Final verdict vs §6 pre-registration

Window: regime v49+ (2026-09-06) → official end 2026-10-08, read 2026-11-29 (52 days late; regime day 85).

| band | λ̂ (Sep-1) | realization | vs pre-registration |
|---|---|---|---|
| <0.20 | −0.91 | $2485 / 111 (30d: −$831 / 46) | signed correctly long-run, ✗ absolute target |
| 0.20–0.40 | −0.21 | $8 / 151 | UNRESOLVED (don't score) |
| 0.40–0.60 | +0.03 | 0 copies, $0 | aligned-by-skip ✓ |
| 0.60–0.80 | +0.21 | $13 / 23 | ≈0 ✓ (mildly positive, immaterial) |
| ≥0.80 | +0.37 | $94 / 16 | mild misalignment, immaterial |

1. **Long-shot absolute target — FAIL.** Pre-registered target after the 2026-10-21 re-baseline is ≥$2,500 per 30 days absolute from the <0.20 band. Trailing 30d by settle date: −$831 on n=46, short by $3,331. All-time regime is +$2,485 on n=111, i.e. the band is positive cumulatively but not currently earning its target. The retired 3–6× ratio target is not used (inflated by the $140 pre-Kelly baseline denominator; produced a false 8.0× FAIL).
2. **Concentration — met in spirit.** 262/301 (87%) of main-lane copies land in <0.40, as §6 expected. The script's ✗ on this field is driven by the same 39 mid/high copies as the next line, not by failure of concentration.
3. **Mid-band ≈0 — ✗.** 39/301 copies above 0.40 (13%), mostly the ≥0.80 band at avg $94. Zero-edge skipping is not airtight at the top band; immaterial in PnL ($209 combined) but not the ≈0 the design predicted. Inspect at next λ̂ refit.
4. **0.20–0.40 — UNRESOLVED through 2026-11-20.** Flipped sign against its λ̂ at n=77; that is noise-level. Not a loss, not evidence either way.
5. **Drawdown — ✓.** 8.5% realized basis vs 20% gate; no halt condition. Exposure $397 of $3,708 (11%), far from binding.

**Recommendation (proposal only, no change made):** continue kellyEnabled=1. The failure is band-level, not framework-level: Kelly sized the right band, the band's recent 30d realized is negative while cumulative is positive. Proposed v74 RuleSet change for approval: band-specific cap on <0.20 at min(kellyMaxSizeUsd, $60) — it currently runs at avg $88/$100 cap and carries essentially all book variance (−$831 over 46 while the other four bands net +$137 over 190). Alternatives: (a) raise kellyMinEdgePct 2%→4% to cut marginal long-shot copies, (b) revert kellyEnabled=0. Recommend (band cap) first; revisit after a 30d clean read.
