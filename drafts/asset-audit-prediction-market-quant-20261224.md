# Asset audit — StaRKCrypto/prediction-market-quant — 2026-12-24

**Verdict: KEEP ONE THING — the de-vig block (`overround` + proportional + Shin margin removal), which our repo
does not have. Everything else it does, we already do. MIT licence, real LICENSE file, tests green.**
Candidate from `copybot-edge-scan` 2026-12-24T08:49Z (0★, Python+JS, 35 KB, 16 files).

## What it is

Zero-dependency math for 1.00-payout prediction markets, written twice (a Python package
`prediction_market_quant` and a JS mirror) with a CLI and a read-only Polymarket scanner:

- **Fees** — `polymarket_taker_fee(shares, price, fee_rate, exponent=1)`, `effective_buy_price` (fee + slippage + flat pct)
- **Implied probability** — `implied_probabilities`, `overround`, `remove_margin_proportional`, `remove_margin_shin`
- **Kelly** — `kelly_binary` (full/fractional), `kelly_multi` (mutually exclusive outcomes, golden-section solve)
- **Arbitrage** — `binary_arbitrage`, `multi_outcome_arbitrage` (buy-all / sell-all dutch books, fee + slippage adjusted)
- **Certainty yield** — `certainty_yield`: holding return, simple APR, compounded APY, `losses_per_win`
- **EV / calibration** — `expected_value`, `break_even_win_rate`, `brier_score`, `log_loss`, `calibration_table`
- **Scanner** — `gamma-api.polymarket.com/events` paged on `volume24hr`, `Accept-Encoding: gzip`; read-only, no key

Metadata: created **2026-12-24T05:49:42Z**, pushed 7 s later (one-commit drop), 16 files, 2,777 LOC,
`license: MIT` **with a real `LICENSE` file** ("MIT License, Copyright (c) 2026 StaRK Systems").

## Verified machinery (my run, not the README)

| Check | Result |
|---|---|
| Node suite | `node --test tests/core.test.js` → **17 pass, 0 fail** (372 ms) |
| Python suite | `python3 -m unittest discover -s tests` → **Ran 38 tests, OK** (41 ms), Python 3.9.6 |
| README's own examples | `kelly_binary(0.5, 0.6, bankroll=1000, fraction=0.25)["stake"] == 50.0`; `binary_arbitrage(yesAsk 0.47, noAsk 0.50, stake 97).netProfit == 3` — consistent with the formulas in `core.py` |
| Fee law | `core.py:95` `fee = shares * fee_rate * (p*(1-p)) ** exponent` — **identical to `src/lib/fee.ts`** when `exponent = 1` (current markets), and it takes `rate`+`exponent` from the venue's `feeSchedule` |
| Makers | docstring: *"Makers pay no fee."* — the maker/taker class split, stated by an independent source |
| Break-even | `break_even_win_rate = effective_buy_price(...)` = **the all-in cost per share**, i.e. the identity holds for hold-to-resolution 0/1 payoffs only — agrees with the EOD population fix we shipped (`f3b02c65`) |
| Certainty yield | `r = (1−c)/c`, `APR = r*365/days`, `APY = (1+r)**(365/days) − 1`, `break_even_win_rate = c`, `losses_per_win = c/(1−c)` |

## Capability gap check in OUR repo (grep before crediting)

- `overround` → **0 hits**; `removeMargin` → **0 hits**; `\bshin\b` → **0 hits** in `src/` + `scripts/`. **Absent.**
- Already ours: `brier` (`ml1-bar.ts`, `isotonic.ts`), `logLoss` (`shadow-jev.ts`, `logistic.ts`),
  calibration (`premium.ts`, `report.ts`), near-certainty tail (`nearcertainty-tail.ts`),
  Kelly (`kelly.ts`: `kellyFraction`, `kellySizeForCopy` — **binary only**, no multi-outcome),
  fee law + rate resolution (`fee.ts`), APR/annualised reads (rules, paper, report).

So the only thing it can actually add is **de-vigging**: turning a multi-outcome booksum into probabilities
(Shin 1992, iterative; or proportional `p_i/Σp`). Nothing in our tree does that today.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `overround`, `remove_margin_proportional`, `remove_margin_shin` (`core.py:140-208`) | absent (0 grep hits) | ✅ **candidate keeper** — small tested helper, reimplemented from the published definition, checked value-by-value against their MIT implementation |
| Fee law incl. `exponent` + "makers pay no fee" | `src/lib/fee.ts` (same law, `exponent` not modelled — the venue's `feeSchedule.exponent` is 1 today) | ⚪ corroboration for `paper-ledger-fee-fidelity`; the `exponent` field is worth recording when reading `feeSchedule` |
| `break_even_win_rate` = all-in cost | our 2026-12-22 fix `f3b02c65` (resolved-only population) | ⚪ independent corroboration, no work |
| `certainty_yield` (APR/APY, `losses_per_win`) | near-certainty tail work + short-TTR premium bands | ⚪ concept — the APR framing of a hold-to-resolution premium is already our short-TTR lens |
| `kelly_multi` (multi-outcome, golden-section) | `kelly.ts` is binary-only | ⚪ concept, no ask (we have no multi-outcome sizing lane) |
| Brier / log loss / calibration table | `ml1-bar.ts`, `shadow-jev.ts`, `premium.ts` | ❌ already ours |
| Gamma scanner | our own probes + `scripts/pm-logic-arb-probe.py` | ❌ duplicates instruments, and its arb lens is the family we already measured dead |
| JS/Python twin + CLI | not our stack | ❌ not portable |

## Honest caveats

- **One-commit repo created 29 minutes before the scan**: `created` and `pushed` are 7 seconds apart. Provenance is
  thin — grade the code (read, tested, MIT) not the history. Nothing suggests a mirror: no promo file, no
  `sslip.io`, no `ref=`, and the account has no other visible signature in this batch.
- The README's example numbers are their own; I re-checked two by hand against the formulas, not the whole table.
- **The scanner's NO side is `1 − bestBid(YES)`** (`scanner.py` docstring) — optimistic on a two-book CLOB: it
  assumes a NO offer exists at the complement of the YES bid. Any *price* it prints is indicative, which the
  README does say ("Candidates are indicative: always check the order book depth").
- Its `binary_arbitrage` / `multi_outcome_arbitrage` are arithmetic checks, **not evidence the opportunity
  exists** — our own measurements (within-venue min `ask(YES)+ask(NO)` 1.0010 on Polymarket, 1.0005 on Kalshi,
  monotone ladder min 0.9990 gross) say it does not. Read them as a fee/slippage-adjusted formula source.
- Its tests are unit tests over pure functions (the cheapest honest signal); there is no live-API test.

## Keeper → one Lane R ask

`python3 scripts/recommend.py --source copybot-asset-audit --lane R --title "Add overround + Shin margin
removal as a tested de-vig helper" …` — see `data/approvals.json` (the ask is also recorded on the
`c200-exclusive-pair-hull-check` card, whose own gate is the natural consumer: sum-of-asks vs 1 over
multi-outcome events we hold).

## Sources

- Clone: `/tmp/audit_20261224/prediction-market-quant` (shallow, 2026-12-24)
- Read at source: `python/prediction_market_quant/core.py:82-208` (fee, effective price, overround, margin removal),
  `:531-597` (certainty yield, EV, break-even), `scanner.py:1-60` (Gamma scan + the NO-side derivation)
- Greps in `~/polymarket-copybot`: `overround`/`removeMargin`/`\bshin\b` → 0 hits; `brier|logLoss|calibration|kelly` → present
