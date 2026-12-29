# Asset-queue back-fill and write-path repair — 2026-12-29 (rec-1846e36b7d38, Lane B)

**Verdict: the audit job's write path was broken in two places and is now closed on both. 49 audited
repos had a draft and no queue row; all 49 back-filled at the draft's own clock. `complete` now adds an
unqueued id instead of exiting 1. `status` discloses any future unregistered draft.**

Basis (level = one repo): population = `drafts/asset-audit-*.md` (81 files) vs
`data/research-asset-queue.json` (41 items: 28 audited, 13 expired, newest audit 2026-12-28 12:23 CST),
clock = each draft file's own mtime, read 2026-12-29 09:0x CST.

## What was wrong

`~/.hermes/cron/jobs.json` job `f5de35db70a3` (copybot-asset-audit, `20 8,12,16,20 * * *`) tells the
worker to call `python3 scripts/asset-queue.py complete <owner/repo> --verdict ... --report ...`.

1. **Edge-scan candidates were never in the queue.** `complete` did `by_id(...)` and, when the row was
   missing, printed `{id} not in queue` to stderr and returned 1. The worker had already written its
   draft, so the audit existed on disk and nowhere the queue reads. Every 12-29 report (8 repos, one
   triage file covering 6) landed this way.
2. **Nothing compared the two sets.** `decay`, `atlas-diff`, the approvals line and `status` all read
   the queue only, so the gap was invisible while it grew from 2026-12-11 to 2026-12-29.

## Measured before

- 49 repos with a draft and no queue row: **20** from before 2026-12-22 (12-11..12-21), **18** in the
  rec's week (12-22..12-28), **11** from 2026-12-29.
- Verdict class read off each draft's own headline word: **39 drop, 10 watch** (2 of the 39 were
  unclassified by the headline rule — `CodeX2124/Polymarket-Copy-Trading-bot` "zero code files" and
  `FeraTerra/polymarket-hyperliquid-whale-copy-alpha` "does not exist" — and were set to `drop` by hand
  against the batch file's own Verdict line "none of the three is usable").
- 2 of the 81 drafts were re-audits of repos already in the queue (`mbordash/DRADIS`,
  `lein3000zzz/polythought-go`) and were correctly NOT re-added.

## What changed (Lane B — instrument only; no rule, size, threshold, gate or settlement call site)

`scripts/asset-queue.py`:

- **new `audit-drafts [--since YYYYMMDD] [--apply] [--verdict ID=class] [--self-test]`** — parses every
  audit draft (H1 `owner/repo`, plus `## N. \`owner/repo\` — VERDICT` section headings for a triage
  batch file), prints each repo with a draft and no queue row as UNREGISTERED, and `--apply` back-fills.
  The row's clock is the draft file's own mtime (never `now()`), the verdict is the draft's own
  headline word, `source=backfill:<draft>`, and the note says all of that.
- **`complete` now auto-adds** an id that is not in the queue (prints `ADDED to the queue (was not
  queued)`, `source=complete:auto-add`) — the job's existing prompt works unchanged from here. The
  positional `id` / `--verdict` / `--report` are validated inside the command when missing.
- **`status` gains one disclosure line** when any audit draft has no queue row (a disclosure, not a
  FAIL, so the gate cannot go red on a sibling job's output).
- self-tests: `audit-drafts --self-test` 13/13 arms, `complete --self-test` 3/3 arms.

## Applied

- 49 rows appended to `data/research-asset-queue.json`: queue **41 → 90 items**, audited **28 → 77**,
  expired 13 unchanged. Newest audit clock 2026-12-29 04:15 CST.
- `audit-drafts` now reads `unregistered 0`; `decay` dry run keeps 16 open watch/audit rows (10 new,
  all `no-ask`, due in 13..25d), `approvals` still 0 pending asks.
- Verified: `npx tsc --noEmit` clean; `npx vitest run` 1493/1493 in 137 files;
  `scripts/approval-apply-audit.py` RECONCILES 248 vs 248; `scripts/label-basis-stdout-census.py` PASS;
  `py_compile` OK.

## Rollback

`git revert 9999f962` restores the script; the data rows are removed by deleting every queue item whose
`source` starts with `backfill:`. No rule, config or code path reads these rows.

## Still open on this class (not done here)

The audit job's PROMPT still says only `complete`; it is correct now that `complete` adds, so no prompt
edit is needed. `skip` still requires a queued row (never observed to fail in this window).
