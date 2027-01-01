# Decision-level calibration sample — the approved switch, priced before apply (2027-01-01)

**Lane A — PROPOSAL, nothing applied.** `scripts/analyze-calibration.py` is untouched, `data/calibration-analysis.json`
still holds the RAW sample, no `apply-vNN` ran, nothing merged. This doc is the before/after diff and the exact patch
the operator runs.

**Approved:** `rec-fa357f02949c` option **(a)** — *"switch the published calibration sample to dedupe B and print RAW
beside it"* (clicked 2027-01-01T19:25:24Z), mirrored by roadmap card `calibration-dedupe-decision`
(`apr-calibration-dedupe-decision`, approved 19:26:16Z, task `t_ce68c396`).

## 0. Two corrections you should read before applying

1. **The card body's numbers are a 2026-09-13 snapshot on the RETRACTED dedupe key** (N 1,473 → 785, 08:00 z −2.69 →
   −1.77, 0.40–0.60 z −2.26 → −2.87, 24–72h exits −$1,215.72 → −$406.10). Those were computed with `--dedupe`'s key
   `marketId|outcome` (dedupe A), which was retracted in yesterday's measurement
   (`drafts/calibration-dedupe-impact-20261231.md`): that key deletes **128 other wallets' independent decisions worth
   +$1,651.15**. The approved option is dedupe **B** = first leg by `openedAt` per `walletAddress|marketId|outcome`.
   Re-measured today, the card body's 0.40–0.60 "significance gained" claim **does not reproduce on either key**
   (dedupe A 0.40–0.60 z = −1.344 today; RAW −0.932; dedupe B −0.847). Every figure below is measured
   2027-01-01 19:2x UTC on the live DB; treat the card-body figures as history.
2. **Scope is the published calibration read only — `calibrate-premium.py` is NOT in this switch** (the card note
   mentions it). The λ̂ refit feeds `kellyLongshotFactor` sizing, is a Lane A change of its own, and its population
   defect (void `unfilled` intents inside the refit sample) is the larger question. Separate card if wanted.

## 1. Proof the after-numbers are what the script will print

Instrument: `scripts/calibration-dedupe-switch-preview.py` (new, read-only, opens `prisma/dev.db` `mode=ro`, writes no
artifact). It re-implements `analyze-calibration.py`'s computation (same SQL, same `band_stats`, same
`OutcomeReview` latest-review settlement join, same bands) over one snapshot and computes both samples.

**Parity check:** the RAW arm recomputed at the published artifact's own snapshot (`analyzedAt`
2027-01-01T04:00:48Z, 2,527 rows) matches `data/calibration-analysis.json` **exactly** — total, all 5 bands and both
arms. 2 legs finished since that snapshot (2,529 now) are drift, not a mismatch. So the AFTER column is the script's
own output, not a parallel re-derivation.

## 2. Basis (prints with every number)

- population: `PaperTrade` botId=`BANKROLL_200`, status in (resolved, closed), `realizedPnl IS NOT NULL`, `isDemo=0`,
  `venue != 'Kalshi'`, `fillStatus IS NOT 'unfilled'` — the exact query `analyze-calibration.py` runs.
- level: one leg (RAW, published today) → one wallet-decision (DEC, first leg by `openedAt` per
  `walletAddress|marketId|outcome`).
- clock: `openedAt` (UTC), entry hour converted to America/New_York (unchanged).
- labels: EXIT = `realizedPnl > 0` (the book) and OUTCOME = `OutcomeReview.finalOutcome` vs the trade outcome, both
  arms computed on both samples, as today.

## 3. What the switch moves — totals

`N 2,529 legs → 1,908 decisions` (**621 rows dropped** = 604 legs opened while an earlier same-wallet leg was still
open, PnL −$483.08, plus 17 sequential re-entry legs, PnL −$96.82; accumulation is dead since 2026-10-30, so the
gap is legacy).

| sample (EXIT basis) | N | meanP | win% | excess | z | p | PnL $ | \|z\|≥2 |
|---|---|---|---|---|---|---|---|---|
| RAW (published today) | 2,529 | 0.4739 | 47.1% | −0.0026 | −0.260 | 0.7945 | +2,690.40 | no |
| **DECISION dedupe B (after)** | **1,908** | **0.4718** | **46.8%** | **−0.0037** | **−0.328** | 0.7432 | **+3,270.30** | no |
| dedupe A (retracted key, not offered) | 1,762 | 0.4752 | 46.4% | −0.0115 | −0.966 | 0.3339 | +1,649.32 | no |

| sample (OUTCOME basis) | N | meanP | win% | excess | z | p | PnL $ | \|z\|≥2 |
|---|---|---|---|---|---|---|---|---|
| RAW | 1,436 | 0.4721 | 48.3% | +0.0112 | +0.849 | 0.3957 | +690.50 | no |
| **DECISION dedupe B** | **1,336** | **0.4724** | **48.9%** | **+0.0164** | **+1.199** | 0.2307 | **+692.11** | no |

Side effect worth naming: **OUTCOME-arm coverage rises 56.8% → 70.0%** (unknown legs 1,093 → 572). The dropped
duplicate legs carried only 16% settlement coverage, so de-duplicating leaves the settlement-knowable arm better
populated in share terms — the arm that actually measures calibration.

## 4. What the switch moves — price bands (EXIT, the published table)

| band | RAW N | DEC N | RAW win% | DEC win% | RAW excess | DEC excess | RAW z | DEC z | RAW PnL | DEC PnL | sig flip |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.00–0.20 | 272 | 231 | 24.6% | 20.3% | +0.1329 | +0.0884 | +5.085 | +3.337 | +3,056.09 | +2,961.43 | – |
| 0.20–0.40 | 629 | 475 | 32.9% | 32.4% | +0.0244 | +0.0160 | +1.300 | +0.746 | −314.67 | **+88.43** | – |
| 0.40–0.60 | 914 | 632 | 47.9% | 47.9% | −0.0154 | −0.0168 | −0.932 | −0.847 | −160.73 | **+25.52** | – |
| 0.60–0.80 | 553 | 461 | 62.7% | 64.6% | −0.0626 | −0.0434 | **−3.047** | −1.951 | +14.41 | +83.44 | **YES — loses \|z\|≥2** |
| 0.80–1.01 | 161 | 109 | 82.6% | 83.5% | −0.0576 | −0.0414 | −1.928 | −1.164 | +95.30 | +111.48 | – |

OUTCOME arm per band (nothing crosses |z|≥2 on either sample):

| band | RAW N | DEC N | RAW excess | DEC excess | RAW z | DEC z | RAW PnL | DEC PnL |
|---|---|---|---|---|---|---|---|---|
| 0.00–0.20 | 159 | 145 | +0.0255 | +0.0237 | +0.914 | +0.813 | +568.04 | +474.00 |
| 0.20–0.40 | 375 | 359 | +0.0127 | +0.0095 | +0.529 | +0.386 | +103.60 | +137.53 |
| 0.40–0.60 | 461 | 420 | −0.0033 | +0.0204 | −0.140 | +0.839 | −64.77 | +10.77 |
| 0.60–0.80 | 383 | 363 | +0.0225 | +0.0202 | +0.973 | +0.849 | +64.27 | +55.46 |
| 0.80–1.01 | 58 | 49 | +0.0025 | −0.0179 | +0.058 | −0.358 | +19.36 | +14.35 |

## 5. What the switch moves — hours (ET, openedAt)

| hr ET | RAW N | DEC N | RAW win% | DEC win% | RAW excess | DEC excess | RAW z | DEC z | RAW PnL | DEC PnL | sig flip |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 00:00 | 101 | 71 | 46.5% | 45.1% | +0.0131 | −0.0082 | +0.263 | −0.140 | +56.23 | +159.63 | – |
| 01:00 | 91 | 74 | 46.2% | 47.3% | +0.0140 | +0.0207 | +0.267 | +0.357 | −18.87 | +361.89 | – |
| 02:00 | 73 | 50 | 42.5% | 42.0% | −0.0924 | −0.0725 | −1.597 | −1.038 | −171.58 | −158.57 | – |
| 03:00 | 79 | 49 | 46.8% | 44.9% | +0.0157 | +0.0354 | +0.280 | +0.498 | −4.08 | +13.48 | – |
| 04:00 | 73 | 57 | 52.0% | 45.6% | +0.0515 | +0.0272 | +0.880 | +0.413 | −189.23 | −195.37 | – |
| 05:00 | 91 | 68 | 40.7% | 35.3% | −0.0556 | −0.0775 | −1.081 | −1.337 | −276.47 | −265.78 | – |
| 06:00 | 90 | 81 | 47.8% | 45.7% | +0.0403 | +0.0278 | +0.765 | +0.502 | +1,049.54 | +787.22 | – |
| 07:00 | 93 | 84 | 49.5% | 51.2% | +0.0665 | +0.0749 | +1.282 | +1.373 | +2,017.65 | +2,040.01 | – |
| 08:00 | 34 | 20 | 32.4% | 45.0% | −0.1812 | −0.1087 | **−2.258** | −0.978 | −71.12 | −5.66 | **YES — loses** |
| 09:00 | 154 | 125 | 51.3% | 47.2% | +0.0418 | −0.0003 | +1.037 | −0.006 | −253.54 | −217.68 | – |
| 10:00 | 180 | 130 | 41.1% | 46.2% | −0.0121 | +0.0115 | −0.330 | +0.263 | −287.25 | −143.40 | – |
| 11:00 | 234 | 163 | 50.0% | 48.5% | −0.0004 | −0.0265 | −0.012 | −0.677 | −66.43 | −92.63 | – |
| 12:00 | 197 | 151 | 48.2% | 47.7% | +0.0127 | +0.0080 | +0.358 | +0.196 | +447.36 | +480.52 | – |
| 13:00 | 147 | 120 | 41.5% | 41.7% | −0.0557 | −0.0388 | −1.371 | −0.861 | −572.19 | −528.09 | – |
| 14:00 | 135 | 90 | 48.1% | 44.4% | +0.0342 | −0.0223 | +0.796 | −0.426 | +672.82 | +603.86 | – |
| 15:00 | 117 | 71 | 53.8% | 52.1% | +0.0085 | +0.0286 | +0.185 | +0.482 | −117.45 | −112.21 | – |
| 16:00 | 91 | 79 | 50.5% | 51.9% | +0.0259 | +0.0519 | +0.494 | +0.923 | −72.95 | −55.31 | – |
| 17:00 | 68 | 55 | 42.6% | 40.0% | −0.0519 | −0.0625 | −0.865 | −0.946 | +24.54 | −55.12 | – |
| 18:00 | 112 | 93 | 46.4% | 48.4% | −0.0464 | −0.0312 | −0.985 | −0.603 | +4.33 | +33.17 | – |
| 19:00 | 109 | 77 | 45.0% | 48.0% | −0.0772 | −0.0594 | −1.620 | −1.043 | −129.08 | −110.82 | – |
| 20:00 | 31 | 15 | 32.3% | 46.7% | −0.2365 | −0.1425 | **−2.817** | −1.107 | −80.43 | −23.51 | **YES — loses** |
| 21:00 | 84 | 61 | 56.0% | 54.1% | +0.1080 | +0.0824 | +1.994 | +1.291 | +732.17 | +726.34 | – |
| 22:00 | 57 | 47 | 59.7% | 57.5% | +0.1377 | +0.1039 | **+2.120** | +1.441 | +308.70 | +306.97 | **YES — loses** |
| 23:00 | 88 | 77 | 44.3% | 45.5% | −0.0554 | −0.0456 | −1.046 | −0.803 | −312.27 | −278.64 | – |

### The headline set the 18:00 report quotes

- **significant price bands:** RAW `[0.00–0.20, 0.60–0.80]` → DECISION `[0.00–0.20]` (the **0.60–0.80 "premium drag"
  loses |z|≥2**; the cheap band stays, weaker in magnitude: z +5.085 → +3.337).
- **significant hours:** RAW `[08:00, 20:00, 22:00]` → DECISION **`[]` — no hour is significant** (08:00 and 20:00
  lose |z|≥2, and 22:00 — a *positive* hour, +2.120 — loses it too).
- **significant OUTCOME bands/hours:** none, either sample.
- Sign flips in realized PnL: 0.20–0.40 −$314.67 → **+$88.43**, 0.40–0.60 −$160.73 → **+$25.52** (the "positive
  excess yet negative realized" contradiction in those bands was duplicate carried by dropped legs; neither band's
  z is significant either way).

## 6. What does NOT move

- **No rule, gate, sizing, RuleSet row or DB row.** The 20:00/08:00 ET hour gates stand exactly as they are: a
  calibration z losing significance is not a decision to un-gate anything, and that would be its own Lane A ask.
- The RAW sample stays reachable (`--level raw`) and is written beside the decision sample in the same run.

## 7. Proposed change (exact, unapplied) — 3 code files + 1 cron prompt

### 7.1 `scripts/analyze-calibration.py`

```python
# 1) SELECT gains walletAddress (dedupe key input):
sql = """SELECT id, walletAddress, entryPrice, realizedPnl, openedAt, marketId, outcome FROM PaperTrade ..."""

# 2) level flag: default decision-level (dedupe B); --level raw reproduces today's published file.
ap.add_argument("--level", choices=["decision", "raw"], default="decision",
                help="decision = one leg per walletAddress|marketId|outcome (first by openedAt); "
                     "raw = one leg per row (the pre-2027-01-02 published sample). Both arms are "
                     "always computed; the other sample is printed and written beside.")
# `--dedupe` stays accepted as a deprecated no-op alias for `--level decision` (no caller in the repo uses it;
#  keep the flag so old shell history does not fail).

# 3) dedupe B, keep-first by openedAt (same keep rule the old --dedupe used), applied AFTER the --since filter:
if args.level == "decision":
    seen = {}
    for r in sorted(rows, key=lambda x: finish_time_ms(r[3])):
        seen.setdefault(f"{r[1]}|{r[4]}|{r[5]}", r)     # wallet|market|outcome
    deduped_from = len(rows)
    rows = list(seen.values())

# 4) compute() runs twice: decision rows and raw rows (same settlement dict), so both arms exist in one run.
# 5) JSON: `total`/`totalOutcome`/`bands`/`hours` stay the PUBLISHED (decision) sample so the dashboard's
#    two readers need no shape change; beside them add:
#      "level": args.level, "dedupeKey": "walletAddress|marketId|outcome",
#      "rowsBeforeDedupe": 2529, "dedupedFromRows": 2529, "droppedRows": 621,
#      "rawSample": { "total": ..., "totalOutcome": ..., "bands": ..., "hours": ... }
#    labelBasis.level -> "one wallet-decision (first leg by openedAt per walletAddress|marketId|outcome); RAW legs printed beside"
# 6) filename: canonical data/calibration-analysis.json is now the DECISION sample;
#    `--level raw` with default bot/no-since writes data/calibration-analysis-raw.json (old sample kept on disk);
#    `--since` still writes calibration-analysis-since-<date>.json (both arms inside).
# 7) printed label + reconciliation (the "report line"):
#      Calibration analysis (BANKROLL_200, Polymarket-only, all-time, DECISION-LEVEL N=1,908 decisions from 2,529 legs)
#      RAW beside: N=2,529 win%=47.1 excess=-0.0026 z=-0.26 PnL=+$2690.40
#      ... each band/hour row keeps its decision columns and appends  | RAW N=.. z=..
#      reconciliation: N finished = N Kalshi + N unfilled + 2,529 scored (1,908 decisions after dedupe; 621 dropped)
```

Keep `band_stats` / `finish_time_ms` / `dnorm` names and signatures — `scripts/analyze-change2-gates.py` imports the
module and calls them (grep'd: it uses only those three).

**Dry-run already done:** `python3 scripts/calibration-dedupe-switch-preview.py` prints the full before/after above
and its RAW-arm parity is exact (§1). It is read-only and safe to re-run after any patch.

### 7.2 18:00 report prompt — `~/.hermes/cron/jobs.json`, job `copybot-c200-daily-report` id `84e37616f39a`, step 4

One occurrence in the file (counted: `Calibration significance` = 1). Replace the parenthetical examples, which are
now stale under the published sample, and name the basis:

> 4. **Calibration significance (data/calibration-analysis.json — DECISION-LEVEL sample):** run
> `python3 scripts/analyze-calibration.py` and summarize the significant findings — price bands and hours (ET) where
> |z| ≥ 2. The published sample is decision-level (first leg per wallet|market|outcome, N=decisions) with the RAW leg
> sample printed beside; quote the decision-level N and z first and the RAW z beside any claim. As of 2027-01-02 the
> only |z| ≥ 2 band is the sub-0.20 long-shot and NO hour is significant, so do not cite an hour as a significant
> drain (the 20:00/08:00 ET gates stand for their own reasons). Re-read the decision-level table each run rather than
> assuming the sub-0.20 finding still holds.

Edit hygiene (per the standing rule): prove `indent=2, ensure_ascii=False, no trailing newline` round-trip, hash every
OTHER job before/after, and confirm only id `84e37616f39a` changed. Not git-tracked → save a copy
`jobs.json.bak-calibration-dedupe` first (that copy + `git revert` is the whole rollback).

### 7.3 Dashboard footnotes (labels only; both read the same JSON and keep working)

- `src/app/performance/page.tsx` line ~285: `Level=leg` → `Level=decision (first leg by openedAt per
  wallet|market|outcome; RAW legs printed beside as rawSample)`, and fix the false line beside it: this file IS also
  refreshed by the EOD job (`scripts/cron-scripts/copybot-eod.sh` line 133 runs `analyze-calibration.py` at 22:00,
  the 18:00 job runs it too).
- `src/app/analytics/page.tsx` line ~503 (calibration scatter): add `Level=decision (dedupe B); the 5 points are
  band win-rate vs mean entry on the decision sample, RAW beside in the same JSON`.

## 8. Apply (operator) and revert

Apply, in order — 4 commands:
1. apply the §7.1 patch to `scripts/analyze-calibration.py`
2. `python3 scripts/analyze-calibration.py` (writes the decision-level canonical JSON + prints RAW beside; exit 0)
3. apply the §7.2 `jobs.json` edit (backup copy first) + the two §7.3 footnotes, rebuild the dashboard if you want
   the labels live
4. commit: `scripts/analyze-calibration.py`, `src/app/performance/page.tsx`, `src/app/analytics/page.tsx`,
   `data/calibration-analysis.json`, `drafts/calibration-dedupe-switch-20270101.md`,
   `scripts/calibration-dedupe-switch-preview.py`

**Revert (one commit):** `git revert <switch commit>` → the default returns to RAW; restore the 18:00 prompt line from
`jobs.json.bak-calibration-dedupe`; the next `python3 scripts/analyze-calibration.py` restores the RAW canonical
artifact (verified reachable: the RAW arm recomputed today equals the published file exactly at its snapshot, §1).
`git revert` does not touch `~/.hermes/cron/jobs.json`, hence the backup copy.

**Refutation / what would mean the switch is wrong:**
- the EOD run exits non-zero, or the reconciliation line fails (`finished = Kalshi + unfilled + scored`), or
- `data/calibration-analysis.json` `total.n` ≠ the counted decisions (1,908 today) or the RAW arm disagrees with
  yesterday's published file at its snapshot, or
- the dashboard pages lose their calibration section (missing/corrupt JSON).

## 9. Disclosures / residual, not acted on

- **17 sequential re-entry legs are collapsed by the approved key** (−$96.82; a wallet re-buying after its prior leg
  closed is arguably a separate decision). 2.7% of the 621 dropped rows. An "overlap-only" key would be a different
  decision; nothing proposed.
- Accumulation is 98% pre-guard (604 overlap legs = 592 pre-v52-guard + 12 post-guard, last opened 2026-10-30); the
  duplicate rows are legacy, the forward book is clean.
- `calibrate-premium.py`'s λ̂ refit and its unfilled-intent population are out of scope (§0.2).
- The inbox rec's stale figures (and the card note they came from) are superseded by §3–§5; any figure not in this
  doc needs re-measurement before it is quoted.
