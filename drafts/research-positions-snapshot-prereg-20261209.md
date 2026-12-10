# Pre-registration — EOD positions snapshot as the observation lane's holdings reader

**Registered:** 2026-12-09 (daily research brief) · **Lane R** (read-only research) · **Gate date:** 2026-12-12
**Owner of the decision:** operator (approval page / Discord thread). Nothing is wired by this document.

## What changed on the venue

Polymarket Data API changelog, **Dec 4, 2026** — https://docs.polymarket.com/changelog.md

- **New endpoint** `GET /v2/positions/snapshot` — every position one wallet held at the end of a closed
  UTC day (size, cost basis, price at the cut with its source `settlement|mark|basis`, value), with
  day totals on the first page. Days are servable from 2025-12-31 through yesterday; **a served day
  never changes**. Positions ≤ 0.1 share are excluded. Rate limit: **one first-page walk per client
  per 30 s** (`429` + `Retry-After` otherwise); cursor pages are not counted; the request must send
  `Accept-Encoding: gzip` or it answers `406`.
- **`/v2/resolutions`** now returns UMA state (`state`, `proposal`, `dispute`, `settled_price`,
  `was_disputed`). Note the parameter is `condition=` — a `condition_ids=` batch answers **400**.

Verified live from this host on 2026-12-09 (read-only probes, no credentials):

- `positions/snapshot?user=0x2cff41636fe21fad120fed603d54d4fdd96259db&date=2026-12-08` → **HTTP 200**,
  `summary.positions = 28`, `cost_basis = $3,055,563.99`, `value = $388,680.99`, **one page, no cursor**.
  So for a tracked whale the whole book is one call — against the 4 × 500 `/activity` page budget.
- `resolutions?condition=0xe50234c8…` → **HTTP 200**, `status="posed"`, `was_disputed=false`.

## Why it matters here

Tuning review cycle #110 (2026-12-09) measured the page cap on the observation lane: **53 alarm lines
across 25 distinct wallets, all `observationOnly = 1`, 0 copy-set wallets**, i.e. 25 of the 40 rotation
slots are truncated by a 4 × 500 activity budget while the copy funnel is provably uncapped. The open
ask is to *price a raise of the page budget* (`apr-rec-edca9c3909a0`). The snapshot makes a different
question answerable first: **is paging the right source for the holdings side at all?** The snapshot is
O(1) per wallet per day with no paging and no 429 exposure, but it is **day-granular only** — it cannot
replace `/activity` for trade detection (our copy signal is a fill print, not a holding).

## Hypothesis

The EOD snapshot surfaces materially more of a capped wallet's open book than the capped `/activity`
read does, so it can carry the *holdings* side for observation-only slots and the page-budget raise
becomes unnecessary for that purpose.

## Measurement

Read-only script (new, ~45 min), one pass over the wallets that fired the page-cap alarm in the last
7 days (expect n = 25; use the 25 distinct addresses already joined in #110):

1. Snapshot read: for each wallet, fetch `date=2026-12-08` (or the most recent servable day), following
   `next_cursor`. Record `summary.positions`, `cost_basis`, `value`, **pages used**, wall-clock.
2. Activity read: for the same wallet and the same 24 h window, replay the monitor's 4 × 500 paging and
   record the distinct `(conditionId, outcome)` open set actually captured (not rows fetched — distinct
   positions held at the cut).
3. Coverage delta per wallet = `snapshot.positions / activity_distinct_open`; also report the count of
   snapshot positions the activity read never saw.
4. 429s and request counts for both paths; nothing is written to the DB.

## Decision rule

If **median coverage delta ≥ 1.20 across n ≥ 10 capped wallets** (i.e. the snapshot shows at least 20%
more of the book than the capped activity read), then adopt the snapshot as the holdings reader for
`observationOnly` slots — a Lane A proposal, separate click — and drop the page-budget raise for that
purpose. **Else drop this read**, and `apr-rec-edca9c3909a0` (page-budget pricing) proceeds alone.

Not power-limited: this is a census of coverage, not an estimate of a PnL effect, so it can be decided at
n = 25 — unlike a return-difference test at this book's throughput.

## Cost / reversibility

~45 min engineering, read-only, zero risk to the live lane (no rule, size, threshold, cap or config is
touched; 25 snapshot walks at 1-per-30 s ≈ 13 min of pacing). If later adopted, the change is one reader
in the observe path and reverts with a single commit; served days are immutable, so nothing has to be
re-fetched to roll back.

## Rollback of this document

Nothing in it is applied. Deleting the file after the gate leaves no residue beyond the approvals row.
