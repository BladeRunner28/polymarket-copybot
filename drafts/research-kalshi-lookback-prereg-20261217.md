# Pre-registration — Kalshi 35-day historical lookback cutoff re-probe

**Status: PROPOSED, read-only. Nothing applied.**
**Date:** 2026-12-17 · **Lane:** R (research / measurement only) · **Source:** copybot-research-daily

Dashboard: http://192.168.1.10:3013/drafts/research-kalshi-lookback-prereg-20261217

---

## What the venue said

`docs.kalshi.com/changelog.md`, **December 17, 2026** entry (read today, 2026-12-17):

> The lookback for settled markets, candlesticks, trades, fills and settled positions will
> gradually shorten from 60 to 35 days. The order lookback is unchanged. Check
> `GET /historical/cutoff` for current timestamps.

## What the cutoff reads today (measured, not assumed)

`GET https://api.elections.kalshi.com/trade-api/v2/historical/cutoff` (keyless), 2026-12-17 ~07:2x CST:

```json
{"market_positions_last_updated_ts":"2026-10-18T00:00:00Z",
 "market_settled_ts":"2026-10-18T00:00:00Z",
 "orders_updated_ts":"2026-12-03T00:00:00Z",
 "trades_created_ts":"2026-10-18T00:00:00Z"}
```

`market_settled_ts` and `trades_created_ts` = **2026-10-18**, i.e. ~60 days back — the shortening
has **not** landed yet as of today. (`orders_updated_ts` is already 14 d.)

## Why it touches us

Two of our keyless Kalshi scripts request settled windows **longer than the new 35-day cutoff**:

- `scripts/kalshi-macro-shadow.py:224` — `--settle-lookback-days` default **45**
  ("how far back to resolve unsettled tickers we hold").
- `scripts/kalshi-team-aliases.py:123` — `walk(..., settle_days=90)` (the docstring says
  "walks 60 days of settled events"; the code default is 90 and the artifact `_meta.source`
  reads "settled 90d + open").

Both call the settled routes with `min_close_ts = now − N days`. If the venue shortens the
lookback to 35 days **silently** (short/empty pages, no error), the oldest 10–55 days of the
requested settled window just stop arriving — the same class of silent-zero we already treat as
a defect.

## Hypothesis

When Kalshi's `/historical/cutoff` moves from 60 to 35 days, the 45-day macro-shadow settle
lookback and the 90-day team-alias derived walk will silently lose the oldest part of their
settled window (rows older than the cutoff return 0, no error).

## Measurement (read-only, no writes)

- Poll keyless `GET /historical/cutoff` alongside the daily fact sheet; record
  `market_settled_ts` and `trades_created_ts` each day.
- The first day `market_settled_ts` > today − 45 d (i.e. cutoff ≤ 45 days), probe the two routes
  with `min_close_ts = now − 90d`: `GET /events?status=settled&min_close_ts=..&limit=200` and
  `GET /markets?status=settled&min_close_ts=..&limit=200`; count rows whose close_ts is older
  than the cutoff. Expected n = 2 route probes.

## Decision rule

If the cutoff reads **≤ 35 days** AND either route returns **0 rows** for the 35–45 d slice
(rows older than the cutoff) **by 2027-01-17** → trim `kalshi-macro-shadow.py`
`--settle-lookback-days` default 45 → 30 and `kalshi-team-aliases.py` `settle_days` 90 → 30,
and note the new cutoff in the artifact; **else drop**.

## Cost

Read-only, zero risk; ~10 minutes (2 curl probes + a one-line constant edit if fired).

## Reversibility

Two one-line default constants; revert = restore the old numbers. No live-lane, rule, size or
threshold touched.
