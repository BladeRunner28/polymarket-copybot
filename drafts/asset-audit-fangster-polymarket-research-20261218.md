# Asset audit — `fangnster/Polymarket-Research` (2026-12-18)

**Verdict: ⚪ WATCH, citable only — a docs-only research collection (no code, source private) that asks
one question our lane does not answer out loud: how many of these fills are actually independent
bets?** Its answer is small and honest — one fill per game cut simulated fills **36 → 28 (−22.2%)**.
Arithmetic verifies; nothing to adopt as code.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-fangster-polymarket-research-20261218

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **none** — no `LICENSE` file → all-rights-reserved; cite, don't copy |
| Author | Ning Fang (named, with an about page and a research homepage) |
| Provenance | created 2026-12-18T05:16:39Z, pushed 14:46Z, authored commit "docs: standardize Simplified Chinese link labels" |
| Size | 25 files / ~956 KB: READMEs in English + Simplified Chinese, 3 study folders, 4 PNG charts, `CITATION.cff`, `references.bib` |
| **Code / data** | **none shipped** — "Source code, trading strategies, parameters and wallet records remain private". Only 3 small CSVs of counts |

## Study 1 — event overlap (the one worth reading)

Historical replay 1–14 December 2026: a baseline of **36 distinct markets** contains **12 simulated
fills that depend on just four games** (clusters of 4, 3, 3 and 2). Forcing **one fill per game**
removes 8 fills → **28**, a **22.2%** reduction. Calendar cross-check: Beijing totals 36→28, UTC
35→27; the −8 difference holds under both day boundaries; the other 24 fills are unchanged and their
independence is explicitly **not** established.

**Verified here:** `group-counts.csv` sums to 12 baseline / 4 comparison = 8 removed, with 24 constant
→ 36/28 ✓; `replay-counts.csv` differences are both exactly 8 ✓; 8/36 = 22.22% ✓.

**Why it matters to us:** this is the same measurement shape as our own
`scripts/event-family-concentration.ts`. Our self-audit today moved that read to a **fill-aware** basis
(4 positions / $17.16 / 4 families, top-3 86.9% after excluding 6 unfilled legs) — i.e. we have already
made the correction their paper argues for in the abstract (fake diversification from correlated
fills), and we have it on the open book, not a simulated replay. Their contribution is the **event-level
grouping rule**: count positions by underlying *game*, not by market, before calling a book
diversified.

## Study 2 — data quality (14 daily checks)

5–18 December 2026: **100% of eligible maker and taker records** mapped to a market and carried an
event-group ID, in every one of 14 checks, across **265,876 → 1,093,323** eligible role-rows per
window. Their own limits are stated: a game split across two event groups still passes; windows
overlap; counts are not unique trades.

Check: `coverage.csv` reproduces the range exactly (min 265,876 on 12-13, max 1,093,323 on 12-06; all
14 rows 100%, 0 missing keys) ✓. This is a completeness claim about *their* pipeline, not a signal for
us — no action.

## Study 3 — execution feasibility (a worked example)

100 contracts wanted; the book shows **20 at 47¢** then **50 at 49¢** → **70 contracts for $33.90**,
and the remaining 30 have no visible price. **The table is explicitly fictional** ("Every row is
invented") — it is a teaching example of why the displayed probability is not your fill, not a
measurement. Arithmetic checks: 20×0.47 + 50×0.49 = 9.40 + 24.50 = **33.90** over 70 contracts ✓.

We already carry the real version of this: `up_cum_1c` / `up_cum_2c` cumulative depth per snapshot in
our BTC pair sampler, and the print-through card.

## NOT portable

- Code: none exists in the repo.
- The three CSVs: counts only, no sizes or returns — the author says the files "do not contain the
  inputs needed to reconstruct individual trades or rerun the underlying study".
- The event-overlap measurement itself: 36 fills over 14 days is a simulation, not a book.

## Honest caveats

- The public artifact is a **summary away from the work**: the real study lives on the blog, the inputs
  are private, and the one execution table is invented. I verified the arithmetic of what shipped; I
  cannot verify the replay.
- Reports no live performance and says so; their own line is the fairest summary — "The public results
  do not establish live profitability or a repeatable wallet ranking."
- Their README states the study is independent of Polymarket; nothing in the tree contradicts it.
