# Git reclaim: what a history rewrite is actually worth (2026-11-29)

**Answer: 2.1 to 8.1 days of ceiling.** The 615-678 MiB "reclaimable" number that has been sitting on
`git-backup-data-rotation` since this morning is real, but it is not a fix and it should not be bought
with a rewrite. This page is the arithmetic that settles it.

## Basis, stated once

- **Level** = one blob. **Bytes** = `size-in-pack` (compressed/delta), the unit the ceiling is paid in.
- **Population** = every blob in the repo's single pack: 16,270 blobs / 10,841 paths / 2,354.8 MiB,
  plus 12 HEAD blobs still loose (1.4 MiB).
- **Clock** = 2026-11-30T02:07Z (`data/git-store-composition.json`).
- **Rate** = median 59.1 MiB/day (trimmed mean 58.6) over the 7 complete UTC days 2026-11-22..28,
  disk basis, from `data/repo-growth-budget-read.json` (read 2026-11-29T16:26Z). This is the
  **pre-LIP-fix** rate: untracking the LIP feed removes ~11.6 MiB/day going forward, a projection,
  not a measurement.

## Store vs ceiling

- object store **2,362.0 MiB** against a **2,048 MiB** ceiling → **over by 314.0 MiB**
- composition: needed by HEAD 1,580.3 MiB (67.1%) · superseded versions 48.2 MiB (2.0%) ·
  **deleted paths 726.3 MiB (30.8%)** over 7,320 paths
- `git gc --prune=now` returns **0** (0 unreachable objects — it was run and measured this morning: −159.3 MiB, one-time, spent)

## What each reclaim buys

- history rewrite of `data/archive-analysis` only — 440.2 MiB (50 paths) → headroom 126.2 MiB → **2.1 days**
- history rewrite of all of `data/` — 678.2 MiB → headroom 364.2 MiB → **6.2 days**
- `data/` + `.venv-ml` — 769.7 MiB (the venv measures 91.5 MiB, 7,098 blobs, pip wheels delta-compress;
  the card's "337 MB" was a raw-content figure) → **8.1 days**

Every one of these rewrites every sha in the repo, breaks every clone and pinned sha, and requires a
force push. They buy single-digit days.

## Why: the growth is the constraint, not the past

The ceiling is a self-chosen 2 GiB operating wall, not a vendor limit. At 59.1 MiB/day the store adds
**~21 GiB/year**, so a threshold is only ever a date:

- 2,048 MiB ceiling → already exceeded
- 4,096 MiB → 29 days
- 8,192 MiB → 99 days
- 16,384 MiB → 237 days

Disk is not the binding constraint either: 205 GiB free on `/`, i.e. ~9.7 years at this rate.

## The two premises this run checked and did NOT re-do

1. **"Are the archive-analysis cells needed by a live read?"** — already answered 2026-10-23 on
   `git-backup-large-artifact-policy` ("read from disk and never from git"). Corroborated: 0 files under
   `data/archive-analysis` are tracked at HEAD, all 50 blob paths still exist on disk (716 MB), and no
   script or `src/` module reads this class out of git (the repo's only `git show` calls are the backup
   summary, a sampler equivalence replay, and a doc comment). So a scoped rewrite is *safe* — it is just
   not *worth it*.
2. **`git gc --prune=now`** — measured this morning, not re-run: 0 unreachable objects, −159.3 MiB spent.

## Verdict

Close the reclaim thread. The lever is the write rate: either accept a growing `.git` (raise the ceiling
and the budget to measured reality) or trim a capture cadence. That is queued on
`repo-growth-budget-vs-irreducible-tape` with the pricing above; nothing was changed tonight.

Instrument: `npx tsx scripts/git-store-composition.ts --prefix data/archive-analysis` prints the
durability section live. Rollback of this page and the instrument change: `git revert <this commit>`.
