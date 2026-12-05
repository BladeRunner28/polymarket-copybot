# Pre-registration — the three Reddit collector slots (READ 2026-12-05)

Status: **PENDING_DATE gate 2026-12-05**. Owner: `copybot-research-daily`.
Artifact created 2026-12-03 07:2x CST because the recommendation had lived only in daily briefs
(2026-11-29 → 12-02) and had no home a reader script could find. This file is that home.

## Why this exists

`scripts/research-collect.py` spends 3 of its 18 blocks — and ~75 s of `REDDIT_PAUSE_S` pacing —
on Reddit Atom feeds (`REDDIT_FIXED` + one rotating `REDDIT_ROTATION` slot). Since at least
2026-10-15 none of them has returned an entry. Every run since has recorded them as
`state: void` in `data/cache/research-recon/factsheet-status.jsonl` with n>0 pointing at a
**stale cache**, so the block prints 14–25 entries whose newest item is weeks old.
The question is not whether Reddit is interesting; it is whether these three slots can ever
produce a measurement again from this host.

## Measured today (2026-12-03, this host, curl -sL, UA `Mozilla/5.0 (compatible; copybot-research/1.0)`)

| URL shape | HTTP | Body |
| --- | --- | --- |
| `https://www.reddit.com/r/Polymarket/top/.rss?t=day` | **404** | 266 B error page (the collector's `<?xml` note is this HTML) |
| `https://www.reddit.com/r/PredictionMarkets/top/.rss?t=week` | **429** | 0 B |
| `https://www.reddit.com/search.rss?q=kalshi+bot&sort=new` | **429** | 0 B |
| `https://www.reddit.com/r/Polymarket/.rss` and `/new/.rss` | **429** | 0 B |
| `https://old.reddit.com/r/Polymarket/top/.rss?t=day` | 200 | **302 → `/login/?reason=lor2&dest=…`**, 342,844 B "Welcome to Reddit", **0 `<entry>`** |
| `https://rsshub.app/reddit/r/Polymarket/top?t=day` | **403** | 386 B |
| `https://news.google.com/rss/search?q=site:reddit.com+polymarket` | 200 | 1,147 B, **0 `<item>`** |

Cache ages at the 12-03 run: `search: kalshi bot` **1,174.8 h (49.0 d)**, `r/Polymarket top/day`
and `r/predictionmarkets top/week` **384.0 h (16.0 d)**.

**Run-level record since 2026-11-20** (`factsheet-status.jsonl`, 18 runs 11-20T13:15 → 12-03T13:15):
**17 runs recorded every Reddit block `void`; the 18th (2026-12-01T13:19Z) recorded them
`gated_off`** — i.e. **18 of 18 runs produced no Reddit measurement at all**. Five distinct block
slugs appear (the rotation changes one per weekday): `reddit.r-polymarket-top-day` 17 void + 1
gated_off, `reddit.r-predictionmarkets-top-week` 17 + 1, `reddit.r-kalshi-top-week` 7 void,
`reddit.r-algotrading-top-week` 4, `reddit.search-polymarket-api` 4 + 1, `reddit.search-kalshi-bot` 2.

The `old.reddit.com` row is the one that matters: it returns HTTP **200 with 342 KB**, which a
status-code-only probe would score as a recovery. It is a login wall — zero entries. Any future
"fix" must be validated on **parsed entry count**, never on HTTP status.

## Hypothesis (falsifiable)

By 2026-12-05 the three slots have produced **zero** findings that changed a recommendation or a
measurement since 2026-11-20, and no cookie-less URL shape on this host returns parseable entries.

## Measure

1. `python3 -c` free path: `grep '"state": "void"' data/cache/research-recon/factsheet-status.jsonl | tail -60`
   — count `reddit.*` void rows per run since 2026-11-20 and the cache ages they carry.
2. Entry-yield: any `drafts/`, `data/roadmap.json` or brief line between 2026-11-20 and 12-05 whose
   basis is a Reddit block. Expected **0** — mark `unverified` if a thread was ever the sole basis.
3. Re-probe the seven URL shapes above; count **parsed entries**, not HTTP codes.

## READ 2026-12-05 — RETIRED (applied)

All three clauses held on the gate date:

1. **Runs since 2026-11-20**: every `reddit.*` row is `void` or `gated_off` — 18/18 runs at the
   12-03 read, unchanged through the 12-05 07:15 run (`factsheet-status.jsonl`).
2. **Entry-yield**: 0 — no `drafts/`, `data/roadmap.json` or brief line in the window rests on a
   Reddit block (the four threads the stale caches carried are dated 2026-11-09..11-16, i.e. they
   predate the window and were never the sole basis of anything).
3. **Re-probe 2026-12-05 07:2x CST** (parsed entry count, `curl -sL`, UA `copybot-research/1.0`):
   `www.reddit.com/r/Polymarket/top/.rss?t=day` **429, 0 B** · `/r/PredictionMarkets/top/.rss?t=week`
   **429, 0 B** · `search.rss?q=polymarket+api` **429, 0 B** · `/r/Polymarket/new/.rss` **429, 0 B**
   · `old.reddit.com/…top/.rss?t=day` **200, 338,358 B, 0 `<entry>`** (login wall — a status-code
   probe scores this a recovery; it is not one).

Applied: `REDDIT_FIXED` and `REDDIT_ROTATION` emptied in `scripts/research-collect.py` (code path
kept, so a repoint is a one-line list edit plus a parsed-entry assertion); the sheet now prints
`## Practitioner signal — Reddit: RETIRED 2026-12-05` instead of an empty header, and `Input health`
reads **15 blocks** (13 ok + 2 `--skip-venues` gated_off on a manual run; 15/15 ok on a full run).
`scripts/test-factsheet-status.py` pins one synthetic feed so the retained parse/backoff path stays
covered — 54/54 assertions pass.

Manual full-run check 2026-12-05T13:19Z: `15 blocks — ok=13, gated_off=2, void=0`.

## Decision rule

If (1) shows `reddit.*` void on every run since 2026-11-20 AND (2) yields 0 attributable findings
AND (3) yields 0 non-empty feeds → **retire the three slots**: drop `REDDIT_FIXED` +
`REDDIT_ROTATION` from `scripts/research-collect.py`, delete the `reddit.*` status rows, and let
`Input health` read 15/15. Else **repoint** the surviving shape with a parsed-entry assertion, or
keep the slots unchanged if a feed returned entries.

Retirement does **not** touch the carded `reddit-intel-digest` roadmap card (human-intel weekly
digest, post-Oct-8 gate) — that is a separate, human-facing channel.

## Cost / reversibility

Cost: ~10 min collector edit, zero risk to the live lane (the collector writes only the fact sheet).
Reversibility: one commit revert — the URL list is static and the caches are on disk, so a revert
restores today's behaviour exactly.

## What would change the verdict

A cookie-less shape that returns ≥1 parseable entry on two consecutive days; or a Reddit block that
carries the *only* record of a venue change (fee/API) before the primary docs do.
