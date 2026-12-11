# Capital report — daily deposits into Total Capital (2026-12-10)

**Definitions.** *Total Capital (live)* = principal $1900.00 + realized $5184.22 + open mark-to-market $0.23 = **$7084.45** — the Overview's own stat, so it moves with marks and can fall without a trade closing. *Daily deposit* = the capital added on a local calendar day = that day's **booked** PnL (finished trades, booked at `closedAt ?? resolvedAt`) + any **ledger injection**. This report and the chart on `/capital` are the same `src/lib/capital.ts` series.

## Window

- Window: **2026-11-11 → 2026-12-10** (30 local days)
- Opening booked capital: **$6909.57** (`opening` ledger entry $1900.00 dated 2026-07-22)
- Deposits in window: **+$174.65** = booked +$174.65 + injected +$0.00
- Closing booked capital: **$7084.22** · peak close $7573.66 on 2026-11-12
- Up days 9 · down days 21 · flat 0 · longest up-run 2 (current 0)
- Open positions excluded from every row: notional $129.67, unrealized +$0.23

## Daily deposits (same numbers as the /capital chart)

| day | deposit | booked | closing |
|---|---|---|---|
| 2026-12-10 | -$14.88 | -$14.88 | $7084.22 |
| 2026-12-09 | +$11.81 | +$11.81 | $7099.10 |
| 2026-12-08 | -$17.49 | -$17.49 | $7087.29 |
| 2026-12-07 | +$4.03 | +$4.03 | $7104.78 |
| 2026-12-06 | -$69.13 | -$69.13 | $7100.75 |
| 2026-12-05 | +$9.70 | +$9.70 | $7169.88 |
| 2026-12-04 | -$17.22 | -$17.22 | $7160.18 |
| 2026-12-03 | -$17.99 | -$17.99 | $7177.40 |
| 2026-12-02 | -$59.74 | -$59.74 | $7195.39 |
| 2026-12-01 | -$20.00 | -$20.00 | $7255.13 |
| 2026-11-30 | -$41.50 | -$41.50 | $7275.13 |
| 2026-11-29 | -$1.33 | -$1.33 | $7316.63 |
| 2026-11-28 | -$9.92 | -$9.92 | $7317.96 |
| 2026-11-27 | +$127.20 | +$127.20 | $7327.88 |
| 2026-11-26 | +$104.28 | +$104.28 | $7200.68 |
| 2026-11-25 | -$49.80 | -$49.80 | $7096.40 |
| 2026-11-24 | -$59.69 | -$59.69 | $7146.20 |
| 2026-11-23 | -$40.00 | -$40.00 | $7205.89 |
| 2026-11-22 | +$156.04 | +$156.04 | $7245.89 |
| 2026-11-21 | -$87.79 | -$87.79 | $7089.85 |
| 2026-11-20 | +$173.70 | +$173.70 | $7177.64 |
| 2026-11-19 | -$20.00 | -$20.00 | $7003.94 |
| 2026-11-18 | -$123.92 | -$123.92 | $7023.94 |
| 2026-11-17 | -$217.86 | -$217.86 | $7147.86 |
| 2026-11-16 | -$176.19 | -$176.19 | $7365.72 |
| 2026-11-15 | -$17.99 | -$17.99 | $7541.91 |
| 2026-11-14 | -$11.05 | -$11.05 | $7559.90 |
| 2026-11-13 | -$2.71 | -$2.71 | $7570.95 |
| 2026-11-12 | +$150.66 | +$150.66 | $7573.66 |
| 2026-11-11 | +$513.43 | +$513.43 | $7423.00 |
| **total** | **+$174.65** | **+$174.65** | **$7084.22** |

## Best / worst days

- Best: 2026-11-11 +$513.43 · 2026-11-20 +$173.70 · 2026-11-22 +$156.04 · 2026-11-12 +$150.66 · 2026-11-27 +$127.20
- Worst: 2026-11-17 -$217.86 · 2026-11-16 -$176.19 · 2026-11-18 -$123.92 · 2026-11-21 -$87.79 · 2026-12-06 -$69.13

## Capital ledger (injections)

- `opening` 2026-07-22 **$1900.00** — Standing principal as of the ledger opening (bot's first C-200 trade 2026-07-22). Date is the bot's start, not a documented funding date — the real funding dates predate any recording and are unrecoverable.

- Ledger reconciliation: principal $1900.00 − (seed $1900.00 + net flows $0.00) = **$0.00** ✓

## Caveats

- **Pre-ledger funding is unrecoverable.** `BotBankroll.principal` has no history (`prisma/dev.db` is gitignored, nothing logs a principal change). The ledger seeds the standing principal once as an `opening` entry dated to the bot's first trade — that date is the bot's start, NOT a documented funding date. Real injections are recorded from 2026-09-20 forward; an unlogged principal move surfaces as the ledger gap above.
- **Booked, not marked.** The rows use booked PnL only (paper trades pay out at 1/0 on resolution; early exits book at `closedAt`). The live Total Capital figure includes open mark-to-market, so it will differ from the closing column — by design, and both are labelled on `/capital`.
- **Local-day boundary.** Days are local (America/Chicago) calendar days, the same boundary the Overview's startOfDay and the EOD report use. A finished trade is immutable once booked, so past rows never change.
- Fees/slippage are not modelled in the paper ledger (see the paper-ledger fee-fidelity card), so a deposit is gross of execution costs.

## Reproduce

```bash
npx tsx scripts/capital-deposits-report.ts --days=30          # print, writes nothing
npx tsx scripts/capital-deposits-report.ts --days=30 --write  # + drafts/capital-deposits-2026-12-10.md
npx vitest run tests/capital.test.ts
```
