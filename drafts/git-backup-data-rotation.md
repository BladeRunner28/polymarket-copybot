# Git backup charges `data/` growth twice — executed 2026-11-29 (card `git-backup-data-rotation`)

Lane B. Instrument repairs + one exclusion, no decision path touched. Every figure below is
reproducible from a committed script; run ids in §7.

**Headline: gate (a) returned 159.3 MiB. Gate (c)'s premise was wrong about WHICH files —
the growth budget is paid in DISK bytes, and by that basis the three shadow tapes named on the
card are 1.7% of the growth, not the cause. The measured #1 disk offender was a Kalshi LIP
cache re-committed whole every night; excluded. Even so the 40 MB/day budget is NOT reachable
by Lane B: 43 MB/day is genuine Kalshi tape the user chose to track.**

## 1. The defect, restated in the unit the budget is measured in

`scripts/cron-scripts/copybot-git-backup.sh` runs `git add -A` nightly, so everything that
changed under `data/` is committed — growth is charged once on disk and again in the object
store. `scripts/repo-growth-budget.ts` measured that cost, but ranked the *contributors* by
**raw** bytes while the budget, the ceiling and the daily figure are all **disk** bytes
(loose zlib / delta-packed, `%(objectsize:disk)`). For append-only tapes the two orderings
disagree by up to 100×, because a plain-text file re-committed nightly deltas against its own
previous blob, while a re-compressed `.gz` cannot delta at all.

Measured, 7 complete UTC days 2026-11-22..28 (`npx tsx scripts/repo-growth-budget.ts --days 7`):

| basis | #1 | #2 | #3 | jev+drift+lowconf |
|---|---|---|---|---|
| raw (what the card named) | jev-shadow 582 MB | drift-shadow 202 MB | lowconf-shadow 174 MB | 958 MB (41% of raw) |
| **disk (what .git paid)** | **kalshi-lip-programs.jsonl.gz 81.3 MB** | 1c-queue snaps-11-23 22.4 MB | snaps-11-22 21.7 MB | **9.8 MB (2.4%)** |

Disk total for the window: **414.0 MB** = 59.1 MB/day median (alarm: budget 40 MB/day, ceiling
2048 MiB). By directory: `data/kalshi-tape` 166.1 MB (40.1%), `data/kalshi-1c-queue` 135.0 MB
(32.6%), `data/kalshi-lip-programs.jsonl.gz` 81.3 MB (19.6%) — i.e. **92% Kalshi**, 2.4% the
shadow tapes, 5% everything else (510 paths).

## 2. Gate (a) — `git gc` ran first and was measured

Prune half was proven empty BEFORE running it, read-only: `git fsck --unreachable --dangling`
→ 0 objects, `git prune -n --expire=now` → nothing, `git diff --cached` → clean (the shared
index is empty, so no staged-but-unreachable blob could be destroyed).

| | before | after |
|---|---|---|
| pack | 2,086.8 MiB | 2,356.1 MiB |
| loose | 431.2 MiB / 916 objects | 0 B / 0 objects |
| **.git on disk** | **2,516.8 MiB** | **2,357.5 MiB** |

**Reclaimed 159.3 MiB (6.3%) in 23 s**, no rewrite, no force push, no commit changed:
`git gc --prune=now --quiet`, then `git fsck --connectivity-only` clean and `git log` unchanged.
The loose store compressed 1.6× better once delta-packed (431.2 → 269.3 MiB of pack).

This does NOT clear the ceiling: .git is 2,357.5 MiB against 2,048 MiB, i.e. **309.5 MiB over**
(was 468.8 MiB over). Clearing it needs the `data/`-only history rewrite already measured at a
615.1 MiB upper bound — a Lane A decision with every sha rewritten, untouched here.

## 3. Gate (c) — rotation of the named tapes: measured and DECLINED

jev-shadow + drift-shadow + lowconf-shadow cost **9.8 MB of 414.0 MB over 7 days = 1.4 MB/day,
0.2% of the median day**. Rotation would buy ~2% of the overage at the price of new date-partitioned
writers plus every reader of those tapes (`jev-arm-read.py`, `drift-relaxation-read.py`,
`shadow-forward-read.ts`, `lowconf-dust-read.ts`, `gate-pricing-read.py`) moving in the same change.
Not worth it at the measured price; nothing was changed for these three.

## 4. Gate (c) — the one measured re-commit defect, excluded

`data/kalshi-lip-programs.jsonl.gz` is written by `scripts/lip-ledger.py --fetch`: a keyless,
cursor-paged snapshot of `GET /trade-api/v2/incentive_programs`, **gzip, rewritten whole every
night**. Git cannot delta a re-compressed `.gz`, so each night cost its full 12.2 MB.

Probe (`$TMPDIR/lipprobe-*`, 8 committed nightlies replayed into two throwaway repos):

| encoding | 8 nightly versions, packed | per night |
|---|---|---|
| `.jsonl.gz` (today) | **93.03 MiB** | 12.2 MB |
| plain `.jsonl` | 13.54 MiB | 1.7 MB |

Re-encoding is not available as a repair: the plain file is 101 MB, over the backup script's own
95 MB per-file guard, so it would be unstaged nightly and the log would read INCOMPLETE forever.

Exclusion is safe because the feed is a **cache, not captured tape** — measured, not assumed: the
oldest program `start_date` is `2026-03-12T19:00:00Z` in both the newest nightly snapshot and the
snapshot 8 nights earlier, so nothing ages out (contrast the trade tape, whose window is ~8 weeks
and rolling, which is why it stays tracked). One `python3 scripts/lip-ledger.py --fetch`
re-materialises the whole 237,679-row feed. The file stays on disk; only the commit stops.

`git rm --cached` + a `.gitignore` rule (with the measurement in its comment) → **−11.6 MB/day,
−20% of the median day**, projected median **47.5 MB/day**.

Deliberately NOT excluded: `data/kalshi-1c-queue/state.json` (4.2 MB/7d, 0.6 MB/day). It is a
dedupe ledger (`seen_trade_ids`) guarding an irreplaceable tape; a stale/lost copy duplicates
rows into the tape, which is a worse trade than 1% of the budget.

## 5. Gate (d) — unchanged, and it is not Lane B

The three permanently excluded artifacts (wallet-sells 631.5 MiB, c200-printthrough 305.6 MiB,
kalshi-macro-quotes 130.4 MiB) remain **single-copy on this disk**: no Time Machine destination,
no rsync/rclone/restic/tar job, no copy under /Volumes/Storage. The .gitignore comment was already
corrected to say so (2026-11-29, same card). Where they should live is parked on
`git-backup-large-artifact-policy` — the user's call, deliberately not re-asked here.

## 6. Why the 40 MB/day bar is still missed, and by what

Projected 47.5 MB/day after the exclusion. The residual is not a defect:

- `data/kalshi-tape` 23.7 MB/day — per-hour gzipped prints, written once, already time-rotated;
- `data/kalshi-1c-queue` 19.3 MB/day — per-day gzipped snapshots, written once;
- everything else ~4.5 MB/day.

Both are **new irreducible capture** under the 2026-10-12 user override ("the only irreversible
asset"). Getting under 40 MB/day therefore needs a Lane A decision — reduce a capture cadence, or
raise the budget to match what the override actually costs. Stated as one line, not a proposal.

## 7. Verification and revert

- `npx vitest run tests/repo-growth-budget.test.ts` → 21 passed (3 new arms for `attributeByPath`,
  including the one that would have caught the raw-vs-disk misranking).
- `npx tsx scripts/repo-growth-budget.ts --days 7` writes `data/repo-growth-budget-read.json`
  (now carries `topContributorsDisk` + full `byPathDisk`); the cron/Discord `--quiet` line now names
  contributors **by disk** — before this pass it read `top contributors: jev-shadow 582 MB/7d (24%),
  drift-shadow 202 MB (9%), lowconf-shadow 174 MB (7%)`, i.e. the three cheapest files in the list,
  and never named the #1. Its verdict, thresholds and exit code are unchanged (still `rc 1`, still
  ALARM — the ceiling is 311.6 MB over and the historical median is 59.1 MB/day).
- `git fsck --connectivity-only` clean after gc; `git log -1` unchanged; working tree's 95
  uncommitted sibling changes untouched.
- **ROLLBACK:** `mv data/kalshi-lip-programs.jsonl.gz "$TMPDIR"/ && git revert 334220f9` — restores
  the index entry, drops the `.gitignore` rule and reverts the additive instrument. The `mv` is
  only needed because the worktree copy has since been rewritten by the nightly `--fetch` and
  differs from the committed blob (`git revert` refuses with "already exists in working
  directory"); the next fetch repopulates it, so nothing is lost either way — verified in a
  throwaway repo. The gc needs no revert: it moved no byte out of the repo, only repacked them.
  Revert of the roadmap commit `ec8253e6` is covered by `e8dd7ef8` (see §8).
- 3-consecutive-night bar on the budget: **unmet, pending** (needs the next three 22:30 runs).

## 8. A sibling's uncommitted edit rode into one commit, and was put back

`git add data/roadmap.json` staged a concurrent session's unstaged closure edit on
`profit-band-clip-rebalance` (column `Scheduled` -> `Done` plus two tags). Commit `ec8253e6` carried
it; commit `e8dd7ef8` restores that one line, built from HEAD's blob rather than the worktree, so the
fix carries nothing else. The sibling's edit is still uncommitted in the worktree and will land on
its own. Lesson for the next card: build roadmap commits from the HEAD blob + your own hunks, never
`git add <path>` in this tree.
