# govinfo_fr_notice repoint — EXECUTED 2026-12-25 (operator choice b)

**Status:** executed + verified · **7-day decision gate: 2027-01-01** · card `govinfo-repoint-7d-gate`

## What was approved and when

| Date | Ask | Decision |
| --- | --- | --- |
| 2026-12-07 | `apr-rec-2b37a2cc094f` — INERT, retire or fix polarity | approved (no option) |
| 2026-12-09 | `apr-rec-ecbbefe65095` — retire or repoint | approved (no option) |
| 2026-12-14 | `apr-rec-73db07790e82` — pick (a) or (b) | **approved, choice = b** (signed extraction: docClass/agency → polarity) |
| 2026-12-23 | `apr-rec-7cdfb440e7c1` — EXECUTE the repoint | approved 16:05Z, unapplied for 10 days |

## What changed

`~/political-research-bot/src/govinfo_api.py` (backup: `src/govinfo_api.py.bak-20261225`; the sibling repo has no VCS).

- **Before:** `api.govinfo.gov/published/<date>?collection=FR&pageSize=5` → daily FR **issue packages**.
  Every row was `docClass=FR` with the package title; the agency heuristic never matched and the keyword
  fallback returned `(Macro/Politics, 0.0)` at a constant confidence 0.80. Result: **1,779 rows all-time,
  MIN = MAX = 0.0, 0 opinionated** → a single-polarity source the `|sentimentScore| >= 0.3` aggregation
  filter (`src/lib/forecasting/sentiment.ts:115-119`) can never read → INERT on every liveness read.
- **Now:** keyless per-**document** feed, `https://www.federalregister.gov/api/v1/documents.json`,
  `type` ∈ {RULE, PRORULE} only (NOTICE is 477 docs/wk of procedural agency notices and is skipped),
  `publication_date >= today-2` (weekend slack), up to 20 posts per 6-hourly run, dedupe by
  `document_number` in `~/political-research-bot/data/govinfo-seen.json` (last 2,000).
  - polarity = docClass magnitude × narrow directional keyword sign
    — **RULE 0.6 / PRORULE 0.4**; negative on enforcement, penalty, ban, prohibit, restrict, revoke,
    rescind, terminate, sanction, delist, tighten, moratorium, deny, suspend; positive on exempt,
    exemption, safe harbor, streamline, simplify, deregulate, clarify, flexibility, waiver, burden
    reduction; **0.0 otherwise** (still written — a neutral document is honest).
  - confidence = RULE 0.85 / PRORULE 0.75.
  - category = agency map to the seven `RegulatorySignal` categories (SEC/CFTC → Crypto, Fed/Treasury
    → Finance, EPA/DOE/DOI → Energy/Climate, FDA/HHS/CMS → Healthcare, NSF/Commerce/FTC → Tech/AI,
    DoD/State/DHS → Defense/Geopolitics, default Macro/Politics).
  - source key unchanged (`govinfo_fr_notice`); local-LLM shadow scoring kept.
- Direction vocabulary was deliberately narrowed after a first dry run: the looser list
  (approval / approval / authorization / permit / allow …) false-positived on routine EPA state-plan
  approvals and FCC equipment-authorization procedure — 12/55 docs scored — and reads 3/55 with the
  narrow list.

## Verification (live, 2026-12-25 07:2x CST)

- Dry run: 55 documents (RULE + PRORULE, published ≥ 2026-12-23); 3 nonzero, newest-first cap 20/run.
- Live: two runs (07:18–07:19, 20 posts each) wrote **40 rows** (`RegulatorySignal`, webhook 201 each),
  **1 opinionated**: `2026-26200`, `Energy/Climate`, **−0.40**, confidence 0.75 — EPA *Proposed Rule*
  "Rescinding the 2024 Rule Regarding Tribal Reserved Rights Under the Clean Water Act". That is the
  source's **first row with |sentimentScore| ≥ 0.3 in 1,819 rows**; all-time `MIN` 0.0 → −0.4, `MAX` 0.0.
  (The 6h poller's last old-code run at 06:19 wrote 3 rows, all 0.0.)
- `SELECT COUNT(*), SUM(ABS(sentimentScore)>=0.3), MIN, MAX FROM RegulatorySignal WHERE
  source='govinfo_fr_notice'` → `1819|1|-0.4|0.0`; 43 rows in the last hour (40 new + 3 old code).
- The `[ALARM] govinfo_fr_notice: INERT` line in today's 07:15 fact sheet was printed **before** this
  run; the next liveness read should classify the source OK (window now carries an opinionated row).

## Decision rule (from `apr-rec-7cdfb440e7c1`)

If 7 days after the repoint (by **2027-01-01**) the source has written ≥ 1 row with
`|sentimentScore| >= 0.3`, keep it and the INERT page stops. Otherwise **delete the poller line**
`run_research_bot.sh:59` so the gap is a missing line, not a zero.

## Revert

Restore `~/political-research-bot/src/govinfo_api.py.bak-20261225` (or re-point line 59 back); no schema
change, existing rows stay in `RegulatorySignal` at their recorded weight.

## Caveats recorded for the next read

- The sign is a **keyword convention**, not a validated forecast: "rescind" scores −0.4 for
  Energy/Climate although rescinding a water rule is deregulatory. The 7-day gate tests **supply**
  (does the source ever produce an opinionated row), not sign accuracy. Do not let a live sentiment
  agreement boost price these rows until sign quality is measured over more than a handful of rows.
- Volume: ≤ 20 rows/run, 4 runs/day → steady state ≈ 19 new RULE/PRORULE documents/day (the old feeder
  wrote ≈ 16/day).
