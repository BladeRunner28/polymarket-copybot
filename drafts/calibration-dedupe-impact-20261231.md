# Calibration dedupe impact — does the published calibration sample count one bet N times? (2026-12-31)

**Card:** `calibration-dedupe-decision` (open question since v53). **Lane B, read-only measurement**
+ a **Lane A ask raised on the approvals page**; nothing applied, no published artifact rewritten.

## Basis (printed with every figure)

- **population:** `PaperTrade` botId=`BANKROLL_200`, status in (resolved, closed), `realizedPnl IS NOT NULL`,
  `isDemo=0`, `venue != 'Kalshi'`, `fillStatus IS NOT 'unfilled'` — the exact query
  `scripts/analyze-calibration.py` runs (so it is the sample behind `data/calibration-analysis.json`).
- **level:** one leg (RAW) / one (marketId, outcome) cell (dedupe A) / one (wallet, marketId, outcome) cell (dedupe B).
- **clock:** `openedAt` (UTC); read 2026-12-31 20:0x CST (2027-01-01T02:0xZ).
- **label:** EXIT basis — `realizedPnl > 0` (the book; the label the published ALL line prints).
  excess = win_rate − mean entry price, se = sqrt(wr(1−wr)/N), |z| ≥ 2 significant.

## Instrument

`scripts/calibration-dedupe-impact.py` (14 self-test arms, opens `prisma/dev.db` `mode=ro`, writes nothing).
`--selftest` proves each arm; sections A–F below are its live output.

## A. Three samples, three dedupe keys (EXIT basis, level = leg)

| sample | N | mean entry | win% (EXIT) | excess (EXIT) | z | PnL | ex-top-10 PnL |
|---|---|---|---|---|---|---|---|
| RAW legs (published today) | 2,527 | 0.4740 | 47.1% | −0.0027 | −0.27 | +$2,690.69 | −$3,288.17 |
| dedupe A: market\|outcome (what `--dedupe` does) | 1,760 | 0.4753 | 46.4% | −0.0116 | −0.98 | +$1,649.61 | −$2,816.44 |
| dedupe B: wallet\|market\|outcome | 1,906 | 0.4719 | 46.8% | −0.0039 | −0.34 | +$3,270.59 | −$2,699.69 |

## B. What the "duplicate" rows actually are (key = marketId\|outcome, the key `--dedupe` collapses)

319 duplicate groups / 1,086 duplicate rows = 43.0% of raw legs, and they are NOT one thing:

- **same-wallet groups (accumulation):** 191 groups / 663 rows, PnL **−$761.43**.
  Inside them: 186 groups / 652 rows are OVERLAPPING (a leg opened while the prior leg of the same
  wallet\|market\|outcome was still open), 5 groups / 11 rows are SEQUENTIAL (re-entry after the prior closed).
- **multi-wallet groups (distinct wallets, same outcome):** 128 groups / 423 rows, PnL **+$1,651.15**.

So `--dedupe` (key `marketId|outcome`) is not "decision level": it deletes 423 legs that are 128
other wallets' independent decisions on the same outcome — and those carry +$1,651.15. That is why
dedupe A's PnL (+$1,649.61) is $1,621 lower than dedupe B's (+$3,270.59) and $580 lower than raw.

## B2. Accumulation vs the v52 guard (2026-09-09T09:00Z) — the card's "pre-guard" premise is 98% true

- overlap legs (opened while an earlier same-key leg was still open): **604** all-time, PnL −$483.08.
  - pre-guard 592 legs, PnL −$559.67
  - **post-guard 12 legs**, PnL +$76.59, spanning 2026-09-09 13:57 UTC .. **2026-10-30 13:56 UTC**
    (the identity-key defect the guard comment names; 0 since 2026-10-30).

## C. Repeat legs by month (openedAt of a leg repeating an earlier wallet\|market\|outcome)

2026-07: 95 · 2026-08: 420 · 2026-09: 105 · 2026-10: 1 · 2026-11: 0 · 2026-12: 0 — accumulation is dead since October.

## F. Per-band z under RAW vs dedupe B (where a significance claim can move)

- 0.00–0.20: N 271 → 230, z **+5.10 → +3.35** (still significant)
- 0.20–0.40: 629 → 475, z +1.30 → +0.75
- 0.40–0.60: 914 → 632, z −0.93 → −0.85
- 0.60–0.80: 552 → 460, z **−3.08 → −1.98 — the only flip across |z| ≥ 2**
- 0.80–1.01: 161 → 109, z −1.93 → −1.16

## E. Disclosure — the structural guard on the open book (all bots; nothing changed)

271 open legs over 83 distinct keys; 17 duplicate open keys covering 205 legs / $1,978.80 stake,
**0 post-guard**; the partial unique index `PaperTrade_open_key_uniq` is **ABSENT**. Both facts are
the deliberate consequence of `dedupe-leak-1-open` (the legacy pre-v52 accumulation set is left
alone, and `dedupe-open-copies.ts --ensure-index` cannot build the index while any duplicate open
key exists). Not a new defect; printed so the state is on the record.

## Verdict

1. The card's headline thesis (published calibration runs on pseudo-replicated rows) holds, but the
   card's chosen fix key is wrong in the direction that matters: **dedupe A deletes 128 other
   wallets' decisions carrying +$1,651.15** — the decision-level sample is **dedupe B**.
2. Under the correct key the published headline barely moves (excess −0.0027 → −0.0039,
   z −0.27 → −0.34) and one band flips (0.60–0.80: −3.08 → −1.98).
3. Accumulation is 98% pre-guard (592 of 604 overlap legs); 12 post-guard legs, the last on 2026-10-30.

## Ask (Lane A — raised, NOT applied)

Make the published calibration sample decision-level (dedupe B) with the raw sample printed beside
it, or keep raw published and print dedupe B beside it — operator's pick; details in the inbox ask
`rec-fa357f02949c` (roadmap mirror `apr-calibration-dedupe-decision`).
