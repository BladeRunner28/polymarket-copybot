# The C-200 0.60–0.80 cell was never three populations — it was one population on two bases, plus 108 unlabelled legs

http://192.168.1.10:3013/drafts/c200-band-population-reconcile-20261214

**Date:** 2026-12-14 20:0x CST · **Card:** c200-band-population-reconcile (approved 2026-12-14T15:46Z)
**Instruments (committed with this file):** `scripts/lib/band_cell.py` (the canonical definition,
13 self-test arms), `scripts/c200-band-population-reconcile.py` (read-only, 7 self-checks PASS).
**Basis everywhere:** `prisma/dev.db` mode=ro immutable; `isDemo=0`, `botId='BANKROLL_200'`;
level = one deduped leg; clock = `openedAt`; excess = hit − mean entryPrice (pp); CI =
market-clustered bootstrap, 2,000 draws, seed 13.

---

## 0. The answer in one paragraph

All three quoted numbers are RIGHT for the definition each one used, and none of them came from a
different database or a label/dedupe bug. **453** was the 12-13 book-clock read on the EXIT sign
(`realizedPnl > 0`) over the all-lane C-200 0.60–0.80 cell with `fillStatus != 'unfilled'`
(**filter-then-dedupe**), life: today the same definition gives **458** — 453 plus 5 legs resolved
since 2026-12-13T13:40Z. **347** is the **OUTCOME-labelled subset of the same population**
(cov 347/455 = 76.3%): 106 main-path legs carry no venue label and 2 short-TTR legs likewise, so
`455 − 347 = 108` is label coverage, not a lane filter and not dedupe. **593** was the short-TTR
lane over ALL fill classes (dedupe-then-filter, life): today **595** = 102 filled + 246 unfilled +
247 NULL. The sign disagreement (12-13 −4.79pp vs 12-14 +2.09pp) is the **BASIS**: on the exact
same 455 legs the EXIT arm reads **−4.86pp [−9.45,−0.41]** and the OUTCOME arm reads
**+2.09pp [−2.77,+6.87]** (n=347).

## 1. The lattice (life, C-200, entryPrice ∈ [0.60,0.80))

| dedupe | lane | fill class | n | fs mix | EXIT excess | OUTCOME excess | cov |
|---|---|---|---|---|---|---|---|
| dedupe-then | all | all | 713 | 350 NULL / 105 filled / 258 unfilled | −22.78 [−26.45,−19.09] | +3.59 [−0.06,+7.25] n=593 | 593/713 |
| dedupe-then | all | position | 455 | 350 NULL / 105 filled | **−4.86 [−9.45,−0.41]** | **+2.09 [−2.77,+6.87] n=347** | 347/455 |
| dedupe-then | all | filled | 105 | 105 filled | +2.36 [−5.91,+10.86] | +5.91 [−2.82,+14.53] n=100 | 100/105 |
| dedupe-then | short-TTR | all | 595 | 247 NULL / 102 filled / 246 unfilled | −25.57 [−29.43,−21.52] | +3.59 [−0.06,+7.25] n=593 | 593/595 |
| dedupe-then | short-TTR | position | 349 | 247 NULL / 102 filled | −5.48 [−10.74,−0.23] | +2.09 [−2.77,+6.87] n=347 | 347/349 |
| dedupe-then | short-TTR | filled | 102 | 102 filled | +1.50 [−7.70,+10.60] | +5.91 [−2.82,+14.53] n=100 | 100/102 |
| filter-then | all | position | 458 | 353 NULL / 105 filled | −4.83 [−9.48,−0.48] | +2.19 [−2.78,+7.04] n=348 | 348/458 |

`position` = `fillStatus != 'unfilled'` (NULL kept). `filter-then` = the 2026-12-13 book-clock
order (band filter first, dedupe inside the cell).

## 2. Where each quoted number lives

- **453** (drafts/profit-recs-20261213.md §3: −4.79pp CI [−9.3,−0.5], life): filter-then × all-lane ×
  position × **EXIT** × life. Today 458; the 5 legs resolved since 2026-12-13T13:40Z are listed in
  the instrument (§2); removing them gives **453 → MATCH**. EXIT excess today −4.83 [−9.48,−0.48].
- **347** (drafts/profit-recs-20261214.md §4: +2.09pp CI [−2.77,+6.87]): the **venue-labelled**
  subset of the canonical 455 (dedupe-then × all-lane × position). By lane: main 106 legs / 0
  labelled; short-TTR 349 legs / 347 labelled. The brief's "residual gap I could not identify" is
  `455 − 347 = 108` unlabelled legs — label coverage, not a definition puzzle.
- **593** (drafts/profit-research-20261214.md §3: +3.59pp CI [−0.06,+7.25]): short-TTR × ALL fill
  classes × dedupe-then. Today 595 (102 filled / 246 unfilled / 247 NULL); OUTCOME n=593 reproduces
  exactly.
- **Dedupe order is a real 3-leg axis**: filter-then keeps 3 repeat copies whose book-first leg sits
  outside the band (entries 0.635 vs first 0.495; 0.7295 vs 0.382; 0.63 vs 0.555; all fillStatus
  NULL). Canonical is **dedupe-then-filter** (across the whole book), which is what
  profit-20261214.py already does; 458 − 455 = those 3 legs.
- **Window anchor slides**: `90d`/`30d` are anchored at `max(openedAt)`, which moves intraday. The
  approved x2 ask's `30d n=208 +8.72 [+2.77,+14.36]` reproduces exactly; its `90d n=439 +4.58
  [+0.31,+8.55]` now reads `426 +4.47 [−0.01,+8.67]` because 13 legs aged out of the 90-day window
  since 07:40. Not a population change.

## 3. What this means for the approved x2 ask (apr-rec-3dee3a9b4062)

The ask was approved 2026-12-14T15:46Z on the OUTCOME arm (30d +8.72pp, filled 30d ROI +8.46%).
The reconcile does not change any number it quoted; it names what each arm is: OUTCOME measures
selection on the 76%-labelled subset, EXIT measures the exit policy, and on the same life legs
the EXIT arm is negative while the OUTCOME arm's CI includes zero (the 30d OUTCOME arm is the
only CI-positive one). Nothing applied here: RuleSet v77 still carries
`shortTtrPremiumBandFactor: 2` (no v78), and applying is not this card's work.

## 4. Canonical definition published

`scripts/lib/band_cell.py` — population (isDemo=0, status != 'open', realizedPnl NOT NULL,
JOIN DecisionJournal) → **dedupe the whole book first** per (bot|wallet|market|outcome) by openedAt →
band `entryPrice ∈ [lo, hi)` → lane from journal text → fill class all|position|filled → basis
EXIT or OUTCOME with coverage printed and unlabelled legs excluded (never zeroed). `select()`,
`dedupe_book()`, `annotate_labels()`; 13/13 self-test arms.

## Reproduction

```
python3 scripts/lib/band_cell.py
python3 scripts/c200-band-population-reconcile.py
```
