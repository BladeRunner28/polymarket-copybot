# MarketSnapshot downsample — EXECUTED 2026-11-29: 8.17 GB → 1.63 GB, corpus intact

Card: `db-snapshot-downsample` · approval `apr-db-snapshot-downsample` (Lane B, decided 2026-11-29T19:22Z)
Instrument: `scripts/market-snapshot-downsample.py` (new, committed with this note)
Result: **12,810,666 rows deleted, 3,122,820 kept, file 14.92 GB → 7.92 GB (−7.12 GB)**
Live at `:3013/drafts/db-snapshot-downsample-20261129`

## What was done

For rows older than **48 h** (`isDemo = 0` only), keep

1. the **earliest** row of every `(marketId, 15-minute bucket)`,
2. **every** row at each market's **last** `collectedAt` (the label), and
3. **every** row at each market's **first extreme** `collectedAt` — the first snapshot with
   `yesPrice <= 0.10` or `>= 0.90` (the purge key),

and delete everything else in that window. Rows newer than 48 h were **not touched**, so no
live-path read (scorer, marks, shadow arms) changed resolution: what the bot sees today is
byte-identical to what it saw yesterday.

Why the *earliest* row of the bucket and not the latest: every consumer reads the snapshot
**at or before** a decision time, so the earliest row keeps the as-of age ≤ 15 min; the latest
row of the bucket would sit up to 30 min behind the read.

## Measured before → after

| | before | after |
|---|---|---|
| `dev.db` file | 14.92 GB | **7.92 GB** (−7.12 GB, −47.7%) |
| `MarketSnapshot` total | 8.17 GB | **1.63 GB** (−6.54 GB, −80.0%) |
| · data pages | 5.11 GB | 1.04 GB |
| · 3 indexes | 3.06 GB | 0.59 GB |
| rows (`isDemo=0`) | 15,935,883 | 3,125,242 |
| markets | 55,541 | 55,543 (only new ones) |
| avg rows per market-day | 140 | **27.5** |
| largest single market-day | 133,229 | **114** |
| free space on the data volume | 202 GB | 209 GB |

Delete: 12,810,666 rows in **81.7 s** (32 rowid chunks of 400k, WAL-checkpointed every 4).
VACUUM: **213.5 s**, `freelist` 0 afterwards, `quick_check ok`, WAL truncated to 0 B.

Pinned overhead **30,672 rows** (28,194 last-row + 2,478 first-extreme pins that were not
already bucket rows) — 0.19% of the table, well under the 110,974-row (2/market) bound.

## The card's four pre-registered gates — all PASS

| gate | threshold | measured |
|---|---|---|
| (a) rebuilt `markets.csv` differs | > 0 rows → refuted | 55,536 common markets: **0 differences caused by the migration.** 7 differ, all markets that kept trading after the pre-image copy was taken (their old label row is still in the live DB — `kept=1` — the live "last" row is simply newer: 20:32Z vs 19:48Z). +9 markets and +10 decisions exist only in live: activity created after the copy. |
| (b) any last / first-extreme snapshot moves | any → refuted | per-market `(last_at, last_yes, cross_at)` digest over **all 55,542 markets**: `EXCEPT` both ways = **0 / 0**. 200-market spot check against the pre-image copy: 0 mismatches. |
| (c) >5% of DecisionJournal rows lose an as-of snapshot or read one >15 min older | >5% → refuted | 91,309 common decisions: **0 lost** their as-of row (has_snapshot 1→0 = 0). 14,549 (15.93%) read a *different* snapshot row. Staleness added: median 0.00, p90 3.30, p99 7.92, **max 14.8 min**; rows reading **>15 min older = 0 (0.00%)**. |
| (d) VACUUM reclaims < 5.5 GB | <5.5 GB → refuted | **6.54 GB** off the snapshot table, **7.12 GB** off the file. |

Gate (a)-(c) were verified by rebuilding `data/ml/markets.csv` + `decisions.csv` twice with the
**unmodified** `build-ml-dataset.py` — once against the pre-migration copy, once against the live
DB — and diffing. (Rebuilt into scratch dirs; `data/ml/` was not overwritten.) Gate (d) after.

Method note: the first pass of the gate-(c) comparison compared a column named `s_at`, which does
not exist in `decisions.csv` (`snapshot_age_min` is the field). It printed "0 moved" — a missing
column reading as a measurement. The numbers above are from the corrected read.

## What actually changed for readers

- **Historical feature reads only.** The as-of snapshot for a pre-2026-11-27 decision is now the
  first snapshot of its 15-min bucket instead of the last one before it. Measured on 91k decisions:
  40.9% read an older row, 15.9% read a different row's *values*, never more than 14.8 min older.
- **Labels, universe and purge key are unchanged by construction** and verified identical.
- **Live paths are untouched** (48-h window at full density): the 14:32 monitor run after the
  VACUUM wrote its 6 rollup rows in 916 ms (2,581 ms before) and inserted 8 new snapshots — the
  first write after the rewrite, so the DB is accepting writes normally.

## Revert

The interior rows are **not** recoverable from the post-migration file (VACUUM rewrote it).

- pre-migration copy of the whole DB: `/Volumes/Storage/db-snapshots/dev.db.pre-snapshot-downsample-20261129-134351`
  (14 GB, taken 13:43-13:53, `quick_check` ok, 15,935,878 rows, covers the 15,933,486-row target set)
- the pinned id set: `/Volumes/Storage/db-snapshots/marketsnapshot-pins-20261129.txt.gz` (38 MB, 3,122,820 ids)
- older pre-image already on that volume: `dev.db.pre-c200-repair-20261115-072715` (13 GB, everything before 2026-11-15)

Restore = stop the dashboard + cron writers, `mv prisma/dev.db prisma/dev.db.post-downsample`,
delete `dev.db-wal` / `dev.db-shm`, copy the pre-image back, start the dashboard. The copy is a
normal SQLite file — the `-wal`/`-shm` beside it are the read-only leftovers of a verification
read and can be deleted first.

## Overridable flags

| flag | default | the number that changes | revert |
|---|---|---|---|
| `--keep-recent-hours` | **48** | the live window left at full density; `0` would also thin today's rows (the script's own `--apply` would then be a live-fidelity change) | re-collect (not recoverable) |
| bucket | **15 min** | re-running at 60 min on top of this keeps ~1.0M rows and takes the table to ~0.6 GB | as above |
| `--no-vacuum` | off | the delete frees the pages but not the file; VACUUM is the step that returns 7.12 GB | `VACUUM` is idempotent |
| `--backup-path` | new copy | reuses an already-verified pre-image instead of writing another 14 GB | — |

## Re-run / verify

```bash
python3 scripts/market-snapshot-downsample.py --dry-run      # counts only, no writes (~7 min)
python3 scripts/market-snapshot-downsample.py --apply        # backup -> keep -> delete -> verify -> VACUUM
python3 scripts/market-snapshot-downsample.py --vacuum-only   # phase B of a --no-vacuum apply
```

The `--apply` path is resumable (`_ds_progress` holds the last committed rowid) and refuses to
run without a verified pre-migration copy. Helper tables (`_ds_keep`, `_ds_pre_digest`, …) are
dropped before the VACUUM and again at the end; none remain in `sqlite_master`.
