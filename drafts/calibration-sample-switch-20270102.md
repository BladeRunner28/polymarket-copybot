# Calibration published sample: RAW legs -> decision-level dedupe B (applied 2027-01-02)

Approval: `apr-rec-fa357f02949c` option (a) and `apr-calibration-dedupe-decision`, both decided 2027-01-01T19:25-19:26Z.
Commit: `48e01787`. Rollback: `git revert 48e01787` (the artifact regenerates on the next EOD run).

## What changed

- `scripts/analyze-calibration.py`: published sample is decision-level dedupe B (first leg by `openedAt` per
  `walletAddress|marketId|outcome`). The RAW every-leg sample is computed, printed beside it and stored under the
  `raw` key of `data/calibration-analysis.json`. New `--sample decision|raw` (default `decision`; `--sample raw`
  writes `calibration-analysis-raw.json` and never the canonical file). `--dedupe` kept as a deprecated alias; the
  old `marketId|outcome` key stays retracted.
- `src/app/performance/page.tsx` + `src/app/analytics/page.tsx`: the basis notes said `Level=leg`; they now name the
  decision-level sample and print the RAW N beside it.
- `tests/calibration-sample-basis.test.ts` (4 tests): pins the sample name, the collapse arithmetic, the band/hour
  decomposition and the script default.
- Lane B same pass: `data/approval-apply-map.json` row for `calibration-dedupe-decision` (APPLIED, composite probe)
  -- the approval gate was RED on UNMAPPED before this; `calibration-dedupe-switch-preview.py` parity now reads the
  `raw` block of a decision-sample artifact.

## Measured at the switch

Population: PaperTrade botId=BANKROLL_200, status resolved|closed, realizedPnl not null, isDemo=0, venue != Kalshi,
fillStatus != unfilled (the analyzer own query). Level = one wallet-decision (published) or one leg (raw).
Clock = openedAt. Read 2027-01-02 02:04Z, EXIT basis unless noted.

| arm | N | win% | excess | z | PnL |
| --- | --- | --- | --- | --- | --- |
| RAW (before) | 2530 | 47.1 | -0.0026 | -0.26 | +2685.44 |
| DECISION dedupe B (published) | 1909 | 46.8 | -0.0038 | -0.33 | +3265.34 |

- 621 duplicate legs collapsed (same wallet on the same market+outcome).
- Bands EXIT z RAW -> DECISION: 0.00-0.20 +5.08 -> +3.33; 0.20-0.40 +1.30 -> +0.75 (PnL -314.67 -> +88.43);
  0.40-0.60 -0.93 -> -0.85; 0.60-0.80 -3.05 -> -1.95 (no longer |z|>=2); 0.80-1.01 -1.93 -> -1.16.
- OUTCOME arm: N 1436 -> 1336, coverage 56.8% -> 70.0%, unknown legs 1094 -> 573.

## Nothing else moved

No rule, size, gate, threshold, settlement, fee or ledger row. Reporting only.

## Verified

- `npx tsc --noEmit` clean
- `npx vitest run` 1520/1520 in 141 files
- `scripts/approval-apply-audit.py` RECONCILES 40/40 probed, exit 0
- `scripts/label-basis-stdout-census.py` PASS
