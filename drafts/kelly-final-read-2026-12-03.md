**Kelly Window Report — 2026-12-03** (regime day 89 — FINAL READ)
Rules v75: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$25 minBet=$2 minEdge=2%

**State:** cash $6663 | open $532 | net worth $7177 | realized $5295 | exposure 532/$3639 | drawdown 9.9% (realized basis, peak $7987 vs NW $7195)

**Last 24h:** 21 copies opened (1 main-lane, 20 lane) | $262 booked | realized $0.00 on the 3 of them already settled
**Settled in the last 24h (any open date):** realized $8.25 across 24 trades
[KELLY] decisions in log: 4769 (347 sized, 4422 skipped). Top skip reasons: no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.481 ≤ price=0.505 (287); no edge: q=0.531 ≤ price=0.555 (257)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 114 | $88 | $100 | $2435 (111 res) | $300 open |
| 0.20-0.40 | 157 | $21 | $100 | $-10 (156 res) | $18 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1668 copies, realized $2607
**Target check (mid/high-band ≈0):** 39/310 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2555 on 310 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-956 on n=45 vs $2,500 → ✗ short $3456 · all-time in regime $2435 on n=114 · same 30d by OPEN date (cohort opened in-window, 42/45 settled): $-788 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 271/310 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/310 ✗ ABOVE expected ≈0 — inspect | drawdown 9.9% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.

---

## Composed final read (2026-12-03, post-window day 56)

**Band verdicts vs Sep-1 λ̂:**
- <0.20 (λ̂ −0.91, size): pre-Kelly +$93 → window +$2,435 on 114; sign aligned cumulatively, but the
  absolute target (≥$2,500 per 30d) FAILS — trailing 30d −$956 on n=45, short $3,456.
- 0.20–0.40 (λ̂ −0.21, size): −$10 on 157 — UNRESOLVED through 2026-11-20 (sign flip at n=77 was
  noise-level). Not a loss; not evidence either way.
- 0.40–0.60 (λ̂ +0.03, skip ≈0): 0 copies, $0 — aligned-by-skip (starves the −EV region).
- 0.60–0.80 (λ̂ +0.21, skip): +$13 on 23 — mild positive misalignment, immaterial.
- ≥0.80 (λ̂ +0.37, skip): +$116 on 16 — same, immaterial; avg size $94 implies legacy-cap copies.
- Concentration: 271/310 in <0.40 ✗ strict test (mid/high 39 vs tolerance ≤31) — 87% concentrated,
  but 39 high-band copies need inspection.
- Drawdown 9.9% vs 20% gate ✓. Lane (Kelly-exempt): 1,668 copies, +$2,607.

**Recommendation:** continue Kelly at fraction 0.5 / 10% cap / $25 max. Revert not indicated
(pre-Kelly baseline +$134 on 1,290 vs Kelly-era main-lane +$2,555 on 310 — raw totals, not a
like-for-like rate). Watch item: long-shot trailing-30d is negative; if still < $0 at the next
monthly read, propose (for explicit approval) cutting kellyMaxSizeUsd to $15 on <0.20.
No rule or code changes made.
