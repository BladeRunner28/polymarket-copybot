# Kalshi lookback-cutoff probe — trigger fired 2026-12-27, slice is NOT empty (no trim)

**Ask:** `apr-rec-ac3909bc1abb` (Lane R, approved 2026-12-21) — run the 35-day lookback re-probe
**Instrument:** keyless `GET /historical/cutoff` + `GET /markets?status=settled` (windowed by `close_time`)
**Verdict:** trigger met for the first time today; **trim condition FALSE — lookbacks stay 45 / 90**

## 1. The trigger

| Read date | `market_settled_ts` | age | today−45d | trigger (`cutoff > today−45d`) |
| --- | --- | --- | --- | --- |
| 2026-12-23 | 2026-11-05 | 48 d | 2026-11-08 | no |
| 2026-12-24 | 2026-11-08 | 46 d | 2026-11-09 | no |
| **2026-12-27** | **2026-11-17** | **40.6 d** | **2026-11-12** | **YES** |

Read live at 2026-12-27T13:2xZ; the other three fields (`trades_created_ts` 11-17,
`orders_updated_ts` 12-13, `market_positions_last_updated_ts` 11-17) were read the same call.

## 2. What the probe measured (live, keyless, newest-first pages of 200)

`GET /markets?status=settled&min_close_ts=…&max_close_ts=…`, close_time windows counted from
2026-12-27 (3 pages = 600 rows max per window, so counts are page-bounded **lower bounds**):

| close_time window | rows returned | distinct event_tickers | close dates seen |
| --- | --- | --- | --- |
| 30–45 d | ≥600 | 385 | 2026-11-27 |
| **45–60 d** | **≥600** | **402** | 2026-11-12 |
| 60–90 d | 33 | 10 | 2026-10-01 … 10-26 |
| 90–120 d | 214 | 206 | 2026-09-12 … 09-26 |
| 120–200 d | ≥600 | 15 | 2026-08-12 … 08-25 |
| 200–400 d | 148 | 19 | 2025-12-05 … 2026-06-04 |

- The 45–60 d window is **not** a long-dated-series artifact: page 0 was 181 `KXMVE*` combo rows and
  **19 non-combo rows** (`KXATPSETWINNER-26NOV12MICTAB-1`, `KXESOCCERGAME-26NOV120804TRINGIGI`, …),
  i.e. ordinary daily sports markets, and `result` is populated on **200/200** rows on that page.
- `volume` is absent (`None`) on these settled live rows — a settlement read needs `result`, not volume.
- Depth is newest-first per window and stops at the window's newest edge; the counts above say
  "this window is non-empty", not "this is the population size".

## 3. Decision

The approved decision rule was: *if the 35–45 d slice is empty → trim
`kalshi-macro-shadow.py --settle-lookback-days 45→30` and `kalshi-team-aliases.py settle_days 90→30`*.

**The slice is populated (≥600 rows / 402 events at 45–60 d), so the condition is FALSE → no trim.**
Both lookbacks stay at 45 and 90 days. Nothing changed in either script.

## 4. Why the cutoff did not bite (docs, read 2026-12-27)

`docs.kalshi.com/api-reference/historical/get-historical-cutoff-timestamps.md`: *"Markets, trades,
fills, and orders are copied to the archive before they are removed from the live endpoints, so a
record older than its cutoff can be returned by both for a time. Deduplicate when combining live and
historical results."* So `market_settled_ts` is the **archive handoff horizon**, not a floor on the
live `/markets?status=settled` route — which is exactly what the probe measures (rows back to 387 d).

**Residual, recorded rather than acted on:** that grace is "for a time", so the live route's depth is
not guaranteed. If a future window returns 0 rows older than the cutoff, the fallback is
`GET /historical/markets` (shipped probe `scripts/kalshi-settled-history-probe.py`, measured ≥700 d),
**not** trimming the lookback. That is a change to the rule's premise, so it is written here and not
applied.

## Revert

Nothing to revert — read-only probe, no file in either shadow script touched.
