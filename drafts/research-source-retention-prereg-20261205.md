# Pre-registration — source-wallet day-end retention of copied legs (gate 2026-12-12)

Owner: `copybot-research-daily`. Created 2026-12-05 because the read was raised the same day and a
recommendation that lives only in a brief has no artifact a gate can be evaluated on.

## Why this exists

Every lane in this book copies a wallet's fill and then exits on **our** rules — 168 h structural
exit, TTR ceilings, stale-exit rails. Nothing in the record measures whether the wallet we copied
still held the position an hour later, let alone a day later. If the copied population is
intraday, our hold model is measuring a different trade than the one that made the wallet's
record — and no amount of exit-parameter tuning can fix a mis-specified holding period.

Until 2026-12-04 this was unmeasurable without our own recorder. Polymarket's Data API now serves
`GET /v2/positions/snapshot` (changelog **Dec 4, 2026**,
https://docs.polymarket.com/changelog.md): every position of one wallet at the end of a closed UTC
day — `size` (on-chain balance at the cut), `cost_basis`, `price`, and `price_source`
(`settlement` / `mark` / `basis`) — immutable once served, keyless, one page-walk per client per 30 s,
`--compressed` required.

**Verified live from this host on 2026-12-05** (not taken from the docs): wallet
`0x885ffdf360e5b0b6e6acb963fb3f8ba2344c8ed9`, dates 2026-12-03 and 2026-12-04, HTTP 200, 100 rows,
rows carry `slug` (`nba-dal-min-2026-11-12-total-227pt5`), `outcome` (`Over`), `size` (13.0),
`price_source` (`settlement`). Our `PaperTrade.marketId` **is** the venue slug — `gamma-api
/markets?slug=elc-por-wba-2026-12-05-draw` returned that market under that exact slug — so the join
is `(walletAddress, marketId, outcome)` with no condition-id mapping step.

## Hypothesis (falsifiable)

Copied C-200 legs are held by their source wallet at least one UTC day later in **≥60%** of cases,
i.e. our hold-to-exit model is not copying a materially different holding period.

## Measure

- Population: every `PaperTrade` row (`isDemo=0`, `botId='BANKROLL_200'`) opened 2026-11-28..12-04.
  n≈156 over 7 d across 5 wallets (largest 88); the read reports its own n and per-wallet n.
- For each (wallet, UTC day) in the window: one snapshot walk; look up the leg's `(slug, outcome)`
  case-insensitively and record `size` at the copy day's cut (**T+0**, after the trade) and at the
  next day's cut (**T+1**).
- Retention = share of legs whose matched `size ≥ booked shares × 0.5` (a source that halves its
  position has exited in substance, not trimmed dust; the ratio is reported, not assumed).
- Output: `data/source-retention-read.jsonl`, one row per leg, plus a per-wallet and per-horizon
  rollup. Read-only; no writes outside that file.
- Rate limit: 5 wallets × 8 days = 40 walks at 1/30 s ≈ 20 min wall clock.

## Decision rule

If **T+1 retention < 60%** of copied C-200 legs → the copied population is intraday and our exit
model is mis-specified: pre-register a **shadow source-exit replay** (close the paper leg at the
source wallet's first observed reducing trade, marked at the day-cut price) on the same cohorts and
compare its net to the booked exit; do **not** touch the live exit rules from this read.
If **≥ 60%** → drop the read and record that our hold model is not the divergence.

Either way the result is a single line in the weekly and the card, not a rule change.

## Power

n≈156 legs, so a 60% bar is resolvable at ±8 pp (95%). The read is not powered to separate 55% from
65% — if it lands inside that band the honest verdict is "underpowered, keep the current exit model".

## Cost / reversibility

Cost: ~45 min for the script, 20 min of rate-limited walks, zero risk (read-only, no keys, no
live-lane write). Reversibility: delete `data/source-retention-read.jsonl`; nothing is wired.

## What would change the verdict

A snapshot day that fails its own promise of immutability for a wallet we join, or fewer than 60
matched legs (then the read is a non-result, not a negative).
