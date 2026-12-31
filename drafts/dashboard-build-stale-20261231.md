# Dashboard build was 22 days behind the repo — served pages ran OLD code against LIVE data

**Date:** 2026-12-31 06:5x CST · **Lane:** B (instrument repair) · **Job:** self-audit

## What was wrong

`:3013` is a `next start` process serving a pre-built `.next`. `.next/BUILD_ID` was written
**2026-12-08 20:11** and the process started 20:11:54 the same night, while **29 commits since then**
touched `src/app`, `src/components` or `src/lib`. Nothing in the fleet checked the build against the
code, and the dashboard's data layer is `force-dynamic` — so every page rendered live rows through
old templates and nothing looked broken.

Measured on the served HTML before the fix (06:5x CST):

| page | served (old build) | repo (HEAD) |
| --- | --- | --- |
| `/analytics` scatter | "settled (closed\|resolved, realizedPnl not null, isDemo=0, n=14,007)" — 0 mentions of never-filled | "settled, fill-aware: fillStatus<>unfilled" + "1,089 never-filled leg(s) are NOT scored here" |
| `/analytics` wallet 0x8089… | n=95, 19% win rate | n=52, 31% (+12pp) |
| `/analytics` wallet 0x52b7… | n=217, 17% | n=166, 21% |
| `/analytics` Benchmark cumulative | +$15,964 / +$14,722 | +$13,899 / +$12,418 |
| `/analytics` tracked wallets | 14 plotted, "11 of 25 have no settled leg" | 12 plotted, "13 of 25 have no settled leg" |
| `/reports` | `Open positions 265` with no basis line, no restatement note | `Open positions 265 (positions only — never-filled legs excluded)` + the 2026-10-28..12-29 restatement note |

The old build also hid 28 other commits of label/instrument repairs (capital page raw-ledger basis,
decisionCounts demo rows, Best-trade lane label, etc.).

## Fix

1. Rebuilt and restarted the dashboard (`npm run build`; `kill <next-server pid>` — launchd
   `KeepAlive=true` respawned it, `com.xsnyde2.copybot-dashboard`, new PID 27506, HTTP 200).
   `.next/BUILD_ID` now 2026-12-31 06:52:04. Old build kept at
   `~/.hermes/cache/scratch/next_bak_1231` (rollback: restore `.next` and kill the process).
2. Durable guard: `src/lib/report.ts` now prints one line in the EOD report comparing
   `.next/BUILD_ID` mtime with the newest mtime under `src/app|src/components|src/lib` (24 h
   threshold, UNREADABLE when either side is missing — never "current").
   - before (BUILD_ID 12-08 20:11 vs src 12-30 20:05):
     `• ⚠️ Dashboard build is STALE: built 22.4d ago but src/lib/report.ts changed 22.4d after it — :3013 is serving OLD code against live data ...`
   - after: `• Dashboard build (...): built 2m ago, current with dashboard sources`
   Verified: `report-daily --dry-run` prints the new line; `tests/report-dashboard-build.test.ts`
   6/6; `tests/report*` 85/85; `npx tsc --noEmit` clean.
