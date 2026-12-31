# Capital report — daily deposits into Total Capital (2026-12-30)

**Definitions.** *Total Capital (live)* = principal $1900.00 + realized $4961.16 + open mark-to-market -$1.46 = **$6859.70** — the Overview's own stat, so it moves with marks and can fall without a trade closing. *Daily deposit* = the capital added on a local calendar day = that day's **booked** PnL (finished trades, booked at `closedAt ?? resolvedAt`) + any **ledger injection**. This report and the chart on `/capital` are the same `src/lib/capital.ts` series.
**Fill basis (RAW ledger).** 1,087 settled leg(s) the fill resolver stamped never-filled carry +$2303.39 inside the realized figure (not positions, not outcomes), and 3 open unfilled leg(s) carry +$0.00 in the open mark → fill-aware Total Capital $4556.31 (the EOD's Current Net Worth). Ledger correction approved 2026-12-09, not applied (apr-rec-3970691777e7).

## Window

- Window: **2026-12-01 → 2026-12-30** (30 local days)
- Opening booked capital: **$7275.13** (`opening` ledger entry $1900.00 dated 2026-07-22)
- Deposits in window: **-$413.97** = booked -$413.97 + injected +$0.00
- Closing booked capital: **$6861.16** · peak close $7255.13 on 2026-12-01
- Up days 11 · down days 19 · flat 0 · longest up-run 3 (current 0)
- Open positions excluded from every row: notional $49.62, unrealized -$1.46

## Daily deposits (same numbers as the /capital chart)

| day | deposit | booked | closing |
|---|---|---|---|
| 2026-12-30 | -$9.92 | -$9.92 | $6861.16 |
| 2026-12-29 | +$18.68 | +$18.68 | $6871.08 |
| 2026-12-28 | -$47.97 | -$47.97 | $6852.40 |
| 2026-12-27 | -$44.67 | -$44.67 | $6900.37 |
| 2026-12-26 | -$37.07 | -$37.07 | $6945.04 |
| 2026-12-25 | +$10.26 | +$10.26 | $6982.11 |
| 2026-12-24 | +$7.55 | +$7.55 | $6971.85 |
| 2026-12-23 | +$5.32 | +$5.32 | $6964.30 |
| 2026-12-22 | -$29.81 | -$29.81 | $6958.98 |
| 2026-12-21 | -$20.12 | -$20.12 | $6988.79 |
| 2026-12-20 | -$32.86 | -$32.86 | $7008.91 |
| 2026-12-19 | -$53.83 | -$53.83 | $7041.77 |
| 2026-12-18 | +$10.51 | +$10.51 | $7095.60 |
| 2026-12-17 | -$19.19 | -$19.19 | $7085.09 |
| 2026-12-16 | +$6.80 | +$6.80 | $7104.28 |
| 2026-12-15 | +$92.37 | +$92.37 | $7097.48 |
| 2026-12-14 | -$29.21 | -$29.21 | $7005.11 |
| 2026-12-13 | -$26.70 | -$26.70 | $7034.32 |
| 2026-12-12 | -$58.86 | -$58.86 | $7061.02 |
| 2026-12-11 | +$32.55 | +$32.55 | $7119.88 |
| 2026-12-10 | -$11.77 | -$11.77 | $7087.33 |
| 2026-12-09 | +$11.81 | +$11.81 | $7099.10 |
| 2026-12-08 | -$17.49 | -$17.49 | $7087.29 |
| 2026-12-07 | +$4.03 | +$4.03 | $7104.78 |
| 2026-12-06 | -$69.13 | -$69.13 | $7100.75 |
| 2026-12-05 | +$9.70 | +$9.70 | $7169.88 |
| 2026-12-04 | -$17.22 | -$17.22 | $7160.18 |
| 2026-12-03 | -$17.99 | -$17.99 | $7177.40 |
| 2026-12-02 | -$59.74 | -$59.74 | $7195.39 |
| 2026-12-01 | -$20.00 | -$20.00 | $7255.13 |
| **total** | **-$413.97** | **-$413.97** | **$6861.16** |

## Best / worst days

- Best: 2026-12-15 +$92.37 · 2026-12-11 +$32.55 · 2026-12-29 +$18.68 · 2026-12-09 +$11.81 · 2026-12-18 +$10.51
- Worst: 2026-12-06 -$69.13 · 2026-12-02 -$59.74 · 2026-12-12 -$58.86 · 2026-12-19 -$53.83 · 2026-12-28 -$47.97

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
npx tsx scripts/capital-deposits-report.ts --days=30 --write  # + drafts/capital-deposits-2026-12-30.md
npx vitest run tests/capital.test.ts
```
