# STANDARD re-entry stacking — measured 2026-12-04

Read-only DB replay (`prisma/dev.db`, `isDemo=0`, settled clock = `COALESCE(closedAt,resolvedAt)`,
level = leg). Nothing proposed; two candidate rules were refuted before they were written.

## 1. Today's loss is one legacy position settling

- STANDARD settled, last 24h: **42 legs / 4 positions / −$472.53**.
- One position — `will-ethereum-dip-to-1500-by-december-31-2026-865-787 | NO` — is **39 legs, −$473.00**,
  cost $473.00, mean size $12.13, entries 0.5420–0.5605, **one wallet**, opened **2026-07-15 (15 legs) and
  07-16 (24 legs)**.
- The other three positions net **+$0.47**.
- Blended 24h = STANDARD −472.53 + C-200 −15.21 = **−$487.74**, i.e. the headline is 97% this one
  five-month-old position, not current flow.

## 2. The 30d lane number is 5 positions, not 269 legs

STANDARD settled, last 30d: 269 legs / 177 `(marketId,outcome)` positions / −$529.75.

| bucket | positions | legs | PnL |
| --- | --- | --- | --- |
| 1 leg | 161 | 161 | −$19.36 |
| 2–4 legs | 11 | 26 | +$19.57 |
| 5–9 legs | 2 | 12 | −$115.20 |
| 10+ legs | 3 | 70 | −$414.76 |

Positions with ≥5 legs: **5 positions / 82 legs / −$529.96**; the other **172 positions / 187 legs /
+$0.21**. Constituents: ETH $1,500-dip 39/−473.00, Inter Miami MLS 17/−172.20, Nashville 7/−67.20,
Chicago Fire 5/−48.00, Senate balance-of-power 14/+230.44.

## 3. …and the class is closed in current flow

- Open STANDARD: **302 legs / 63 positions**; 12 positions with ≥5 legs hold **230 legs (76%)**, max **63
  legs** on Barcelona-UCL-YES ($640.40, 08-08→08-12, one wallet).
- Positions **opened in the last 45 days**: 239 positions / 249 legs / $3,056 — **0 positions with ≥5
  legs** (233 single-leg, 6 at 2–4 legs).

**Conclusion:** stacking is a pre-v63 legacy class. No per-position leg cap is proposed — the rule that
would bound it already exists and the class cannot re-form under current flow.

## 4. Refutation kept for the record: do not generalise v75's max-TTR to STANDARD

90d settled, bucketed by **hold duration** (`resolvedAt−openedAt`, so early exits are included):

| hold | legs | PnL | avg |
| --- | --- | --- | --- |
| <12h | 204 | +$81.79 | +$0.40 |
| 12–24h | 167 | −$797.35 | −$4.77 |
| 1–7d | 430 | −$799.19 | −$1.86 |
| 7–30d | 142 | +$934.47 | +$6.58 |
| 30d+ | 1,323 | +$617.72 | +$0.47 |

The long-dated bucket is **positive at n=1,323**; STANDARD's loss sits in the 12h–7d holds. A
STANDARD-side analogue of `c200MaxTimeToResolutionHours=168` would delete a measured-positive cohort and
is not supported by this read.

## Queries (all read-only)

```sql
-- 24h by position
SELECT marketId, outcome, COUNT(*) n, ROUND(SUM(realizedPnl),2) s
FROM PaperTrade WHERE botId='STANDARD' AND isDemo=0
AND status IN ('closed','resolved')
AND COALESCE(closedAt,resolvedAt) > (strftime('%s','now')-86400)*1000
GROUP BY marketId, outcome ORDER BY s;

-- 30d bucket split (CASE on COUNT(*) per market|outcome) and the 45d-open split: same shape, openedAt filter.

-- hold-duration buckets: (COALESCE(resolvedAt,closedAt)-openedAt)/86400000.0 over 90d settled.
```

Raw leg-level `fillStatus` on the 39-leg ETH position is `NULL` throughout — so it belongs to the
`c200-fill-scoreboard-caveat` class as far as venue confirmation goes (it is a STANDARD leg, realised,
not a paper mark).
