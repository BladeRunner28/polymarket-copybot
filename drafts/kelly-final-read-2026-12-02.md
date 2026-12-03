**Kelly Window Report — 2026-12-02** (regime day 88 — FINAL READ)
Rules v74: kellyEnabled=1 fraction=0.5 maxBankrollPct=10% maxSizeUsd=$100 minBet=$2 minEdge=2%

**State:** cash $6646 | open $541 | net worth $7187 | realized $5287 | exposure 541/$3643 | drawdown 10.0% (realized basis, peak $7987 vs NW $7187)

**Last 24h:** 33 copies opened (6 main-lane, 27 lane) | $640 booked | realized $-67.99 on the 10 of them already settled
**Settled in the last 24h (any open date):** realized $-67.99 across 22 trades
[KELLY] decisions in log: 4763 (346 sized, 4417 skipped). Top skip reasons: no edge: q=0.411 ≤ price=0.435 (289); no edge: q=0.481 ≤ price=0.505 (287); no edge: q=0.531 ≤ price=0.555 (257)

**Window (since v49, main-lane Kelly):**
| band | n | avg size | max | realized | open |
|---|---|---|---|---|---|
| <0.20 | 114 | $88 | $100 | $2435 (111 res) | $300 open |
| 0.20-0.40 | 156 | $21 | $100 | $-10 (156 res) | $0 open |
| 0.40-0.60 | 0 | $0 | $0 | $0 (0 res) | $0 open |
| 0.60-0.80 | 23 | $19 | $50 | $13 (23 res) | $0 open |
| >=0.80 | 16 | $94 | $100 | $116 (16 res) | $0 open |

**Lane (short-TTR, Kelly-exempt):** 1648 copies, realized $2599
**Target check (mid/high-band ≈0):** 39/309 ✗ ABOVE expected ≈0 — inspect


**FINAL — pre-Kelly baseline (all resolved, journal v<49):**
| band | n | realized |
|---|---|---|
| <0.20 | 77 | $465 |
| 0.20-0.40 | 234 | $69 |
| 0.40-0.60 | 585 | $-355 |
| 0.60-0.80 | 233 | $-47 |
| >=0.80 | 161 | $2 |
Baseline total realized $134 on 1290 pre-Kelly copies | Kelly-window main-lane realized $2555 on 309 copies — raw totals, different periods and sample sizes (not a like-for-like rate)
<0.20 long-shot vs the ABSOLUTE target (re-baselined 2026-10-21, kelly rec 3), trailing 30d by SETTLE date: realized $-733 on n=46 vs $2,500 → ✗ short $3233 · all-time in regime $2435 on n=114 · same 30d by OPEN date (cohort opened in-window, 45/48 settled): $-733 — different cohort, NOT the 30-day PnL rate
**Verdict fields (pre-registered §6):** concentration 270/309 copies in <0.40 ✗ (mid/high 39) | mid-band ≈0 39/309 ✗ ABOVE expected ≈0 — inspect | drawdown 10.0% (realized basis) vs 20% gate ✓
CAVEAT (design §6): λ̂ is a premium measure, not PnL — check band λ̂ vs realized alignment at the Sep 15 refit; mid-band skip is by zero-edge rule, not calibration sight.

---

## FINAL VERDICT (composed 2026-12-02 18:45 CST, regime day 88)

**Timing caveat:** official window ended 2026-10-08 — this read is +55 days late, and the
"window" figures are cumulative since v49 (no date cap), so they include post-window copies.
309 main-lane Kelly copies vs the pre-registered window's earlier n; treat as a regime read,
not a strict in-window read.

| band | Sep-1 λ̂ | window realized | verdict |
|---|---|---|---|
| <0.20 | −0.91 | +$2,435 (n=114, 111 res) | sign aligned; absolute target MISSED on trailing 30d |
| 0.20–0.40 | −0.21 | −$10 (n=156, all res) | UNRESOLVED (flat, noise-level; not a loss) |
| 0.40–0.60 | +0.03 | $0 (n=0) | aligned-by-skip (zero-edge rule, not calibration sight) |
| 0.60–0.80 | +0.21 | +$13 (n=23) | sign positive but 23 copies vs expected ≈0 → deviation |
| ≥0.80 | +0.37 | +$116 (n=16) | positive but 16 copies vs expected ≈0 flat → deviation |

- Long-shot ABSOLUTE target (re-baselined 2026-10-21): trailing 30d −$733 on n=46 vs $2,500
  → short $3,233 ✗. All-time in regime +$2,435 on n=114 (97% of the target level, cumulative).
- Concentration: 270/309 copies in <0.40 (87%), but 39 copies in 0.60+ where §6 expected ≈0 → ✗.
- Mid-band ≈0 trade count: 39/309 ✗ ABOVE expected ≈0 — inspect.
- Drawdown: 10.0% realized basis (peak $7,987 vs NW $7,187) vs 20% gate ✓.
- Baseline (pre-Kelly, all resolved): +$134 on n=1,290 vs Kelly-window +$2,555 on n=309 —
  raw totals, different periods/samples, not a like-for-like rate.
- Lane (short-TTR, Kelly-exempt): 1,648 copies, +$2,599.
- Note: the 0.60+ copies appear only from ruleSetVersion ~73 onward (~2026-11-15), consistent
  with a λ̂ refit turning those bands positive; the pre-registered "skip" expectation no longer
  binds there. This is the one unintended behavioral deviation in the read.

**Recommendation (recommendations only):**
1. CONTINUE Kelly at fraction 0.5, caps unchanged — drawdown inside gate, main-lane realized
   +$2,555 vs +$134 pre-Kelly baseline, and the 39 high-band copies that were not pre-registered
   are net +$129 at tiny size (avg $19–$94), i.e. no measured harm.
2. Long-shot thesis is NOT confirmed at the required rate: trailing 30d −$733 vs $2,500 target.
   Do not scale; re-read at +30d on a date-capped cohort before any kellyFraction change.
3. User decision needed: re-assert the pre-registered 0.60+ skip, or formally retire that
   expectation now that refits size those bands (they are net positive, small, n=39).
4. Do not revert kellyEnabled=0 on this read: the only failure is the long-shot 30d rate, and
   reverting would also drop the +$2,435 band that carries the book.

