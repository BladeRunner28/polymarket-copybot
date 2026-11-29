# dev.db retention — measured 2026-11-29: **NO CUT**, and why an age cut can never be the answer

Card: `db-retention-policy` · approval `apr-db-retention-policy` (Lane B, branchless approve 2026-11-29T16:17Z)
Instrument: `scripts/db-retention-read.py` (read-only) · **nothing was deleted, VACUUMed or scheduled**

## The answer in one line

The 14.9 GB is **density, not age**. `MarketSnapshot` carries **140 rows per market-day** (max
133,229), so every age cutoff that reclaims real space also deletes the ML training corpus — and
none is needed: **217 GB free, 80.8 MB/day growth = 7 years of headroom.**

## What was actually blocking the card

The card was parked on one coupling: the ML lane derives its **market universe, its labels and its
decision-time features** from the snapshot table, so retention is a training-data decision. The
2026-11-24 note priced the universe only (*"a 60-day cut deletes 76% of markets"*). This re-measures
the same question with the **labels and the features priced on the same rows** — and adds the lever
that note never looked at: how many rows share one market-day.

## Table 1 — every age horizon, priced on the corpus (`db-retention-read.py`)

```
  cut   rows del    reclaim   markets   labelled   shift  dec rows  dec feat
  30d 15,899,194     8.15GB     84.0%      90.9%    0.5%     84.9%     90.2%
  60d 15,735,474     8.06GB     76.6%      89.3%    0.8%     74.8%     80.5%
  90d  4,099,172     2.10GB     34.8%      40.3%    5.2%     36.3%     45.9%
 120d  1,504,083     0.77GB      6.0%       6.4%    0.6%     16.7%     19.1%
 180d          0     0.00GB      0.0%       0.0%    0.0%      0.0%      0.0%
```

- `markets` / `labelled` = share of the ML universe's markets, and of its **labelled** markets, that
  disappear entirely (a market with no snapshot does not exist for `build-ml-dataset.py`).
- `shift` = markets whose `resolved_at` — the **purge key** every train/test split is cut on — would
  move forward, silently re-dating the boundary.
- `dec rows` / `dec feat` = DecisionJournal rows whose market vanishes / whose as-of feature snapshot
  (the latest snapshot at-or-before the decision) is deleted, i.e. scored on NULLs.

**Read the 60d row against its cost:** 8.06 GB for **89.3% of the labelled training universe** and
80.5% of the decision feature vectors. The 90d row is the tempting one (2.10 GB) and it still takes
40.3% of the labels. The 180d row is the only corpus-safe one and it reclaims **zero**, because the
table begins 2026-07-14 — 138 days ago.

## Table 2 — where the bytes actually are

| month | rows | markets |
|---|---|---|
| 2026-07 | 1,476,128 | 3,691 |
| 2026-08 | 2,732,809 | 20,256 |
| **2026-09** | **11,574,294** | **23,400** |
| 2026-10 | 117,305 | 4,193 |
| 2026-11 | 34,935 | 8,731 |

73% of the table is one September mass, and it is **not** a backfill — nothing in the repo writes this
table except `scripts/monitor-trades.ts` (and the whale-signal webhook), so those 11.57M rows were
collected **live at a far denser polling cadence than today's ~1,200 snapshots/day**. The pathological
end of that regime is visible in a single market-day: `ucl-liv-atm-2026-09-09-liv` holds **133,229
snapshots on 2026-09-09** — one every 0.65 s for a full day. The density is partly a polling artefact,
which is the strongest argument for the downsample lever below. And within that mass:

- 113,578 market-days hold 15,935,477 rows — **140 rows per market-day on average**.
- **61,774 of those market-days hold 31+ rows = 15,394,880 rows, 96.6% of the table.**
- Largest single market-day: **133,229 rows**.

That is why no age cutoff works: the September mass is one month wide, so any boundary that cuts it
cuts most of the corpus with it.

## Table 3 — the age-free lever: downsample the interior (`--downsample`)

Policy: keep **one snapshot per bucket**, and **pin** each market's last row (the label) and its
first extreme row (the purge key). Universe, labels and `resolved_at` survive **by construction**;
what changes is the as-of resolution of old feature snapshots.

```
  bucket    rows kept   % kept    reclaim  max as-of staleness
  15 min    3,092,958   19.41%     6.58GB               15 min
  1 hour    1,016,099    6.38%     7.65GB               1 hour
  4 hour      328,438    2.06%     8.00GB               4 hour
   1 day      113,587    0.71%     8.11GB                1 day
  + at most 110,974 pinned rows (2 per market, 0.3% of any bucket)
```

The 15-minute rung keeps the corpus at **≤15 min as-of staleness** and still reclaims **6.58 GB of
the 8.17 GB snapshot footprint** — 80% of the table's bytes are between-bucket duplicates.

## Table 4 — the growth table, for the record (`ObservedTrade`)

5.74 GB / 8,359,422 rows, and it is the only table that is actually growing: **80.15 MB/day
(2.4 GB/month)** vs the snapshot table's 0.62 MB/day.

- **95.4% of it (7,972,089 rows) has no `DecisionJournal` child** — observed, never decided.
- But those orphans are all young: **4.51M older than 30d, 576k older than 60d, 0 older than 90d**.
  An orphan prune with a 30-day floor would reclaim ~2.9 GB — and delete the last 30–60 days of the
  observation-only record that the sell-side direction read, the wallet-universe scan and the
  label-orphan reads use. Recent, not cold.

## Reality checks

1. **Is the corpus even being consumed?** Partly, and this is worth its own card: `build-ml-dataset.py`
   is **not in the nightly chain** (`ml-daily.sh` runs labels→sentiment→export→fit→gate, where
   "labels" is `backfill-copy-labels.ts`), so `data/ml/markets.csv` and `decisions.parquet` are
   **41 days stale** (2026-10-19) — while `market-candidates.parquet` *is* rebuilt nightly and reads
   **both** the live snapshot table **and** that stale `markets.csv`. So a retention cut today would
   corrupt the nightly band-economics rebuild on the `/ml` page, which is a published figure.
2. **VACUUM cannot help first.** `freelist_count = 0`: nothing is free, so VACUUM reclaims zero
   until rows are deleted, and afterwards it needs roughly the file's own size in free space to
   rewrite. Any execute path is delete → VACUUM → `wal_checkpoint(TRUNCATE)`, out of cron hours.
3. **The rollback copy of record** for anything pre-2026-11-15 is
   `/Volumes/Storage/db-snapshots/dev.db.pre-c200-repair-20261115-072715` (13.7 GB) — so an
   age-prune's irreversibility is bounded to the last two weeks, and the downsample policy's is
   bounded to nothing (it deletes only interior duplicates).
4. **The premise of the original plan is refuted.** `rawMarketJson` is `'{}'` on 100% of rows
   (payload blanking reclaims nothing — already known) **and** age-based row deletion cannot reclaim
   space without deleting the corpus. The card's binary ("prune active markets' interiors, or accept
   the cut") was right about the mechanism and wrong about the axis: it is bucket *density*, not
   market *activity*, that decides the bytes.

## Verdict

1. **No age cut. Not at 60d, not at 90d, not ever on this table.** At the only horizons that reclaim
   bytes it deletes 40–89% of the labelled training universe; at the horizons that are safe
   (≥180d) it reclaims nothing. Closed on that measurement, not on caution.
2. **Nothing is urgent.** 217 GB free, 80.8 MB/day = **7 years** before the volume binds, and the
   snapshot table contributes 0.62 MB/day of that.
3. **If space ever does matter, the mechanism is downsample + pin** (Table 3): 15-minute rung,
   ~6.6 GB, ≤15 min as-of staleness, universe/labels/purge key intact. That is a **fidelity change
   to a measurement**, so it needs an explicit yes — carded, not done.
4. **ObservedTrade orphans** are the second lever (~2.9 GB at a 30d floor) and are also gated: they
   delete the observation-only record, and none of it is cold.

## Overridable flags — each carries its number and its revert

| flag | default | the number that changes | revert |
|---|---|---|---|
| `HORIZON` | **none** | a 60d cut = 8.06 GB for 89.3% of labelled markets; 90d = 2.10 GB for 40.3% | nothing to revert — no rows deleted |
| `MECHANISM` | **none** | downsample @15 min = 6.58 GB, ≤15 min staleness | pinned rows are the same rows, so a re-densify = re-collect (not recoverable) |
| `DOWN_SAMPLE_FLOOR` | **off** | 1-hour rung = 7.65 GB at ≤1h staleness | as above |
| `OT_ORPHAN_FLOOR` | **off** | 30d floor = 4.51M rows ≈ 2.9 GB | as above |
| `VACUUM` | **not run** | needs ~15 GB free for a full rewrite | n/a |

## How to re-run (both read-only; the DB is WAL so the crons are not blocked)

```bash
python3 scripts/db-retention-read.py            # Tables 1–2 + growth + orphans  (~9 min)
python3 scripts/db-retention-read.py --downsample   # Table 3                    (~11 min)
python3 scripts/db-retention-read.py --render-from ~/.hermes/cache/db-retention-read.json
```

## Appendix — raw instrument output (2026-11-29T17:00Z run)

```
file                    14.91 GB   /Users/xsnyde2/polymarket-copybot/prisma/dev.db
  MarketSnapshot          8.17 GB   data     5.11 GB  index     3.05 GB
  ObservedTrade           5.74 GB   data     3.06 GB  index     2.68 GB

MarketSnapshot  15,935,477 rows  2026-07-14T20:12:17Z -> 2026-11-29T16:52:13Z
ObservedTrade  8,359,422 rows  2026-07-13T20:13:14Z -> 2026-11-29T16:51:52Z
  of which any decision reads: 387,333 (4.6%)
ML universe: 55,480 markets = 7,861 YES + 32,620 NO + 14,999 open/abstain  (40,481 labelled)
Decision book: 389,055 journal rows, 372,414 with an as-of snapshot (95.7%)
Growth: 36,283 snapshot rows/30d (0.62 MB/day) · 3,502,973 observed rows/30d (80.15 MB/day)
ObservedTrade orphans: 7,972,089 rows (95.4%) have no DecisionJournal child, 0 older than 90d
Headroom: 217 GB free; at 80.8 MB/day that is 7 years

VERDICT: horizons that keep the corpus whole (<=1% label loss): [180, 365] days
         largest of them reclaims 0.00 GB at 180d
         that is under 5% of the file: the prune is not worth its blast radius
```

Appendix B — `--downsample` output (2026-11-29T17:30Z):

```
table     8.17 GB / 15,935,506 rows
  bucket    rows kept   % kept    reclaim  max as-of staleness
  15 min    3,092,958   19.41%     6.58GB               15 min
  1 hour    1,016,099    6.38%     7.65GB               1 hour
  4 hour      328,438    2.06%     8.00GB                4 hour
   1 day      113,587    0.71%     8.11GB                1 day
  + at most 110,974 pinned rows (2 per market, 0.3% of any bucket)
```
