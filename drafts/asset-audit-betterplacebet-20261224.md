# Asset audit — furious-developer/BetterPlaceBet — 2026-12-24

**Verdict: DROP as code (no LICENSE file — hard gate), KEEP the de-vig concept material: it is a THIRD method
plus a variant-disagreement finding for the pending `apr-rec-ad6d80024061` ask, and it makes that ask's
evidence stronger, not different.** Candidate from `copybot-edge-scan` 2026-12-24T20:52Z (0★, Kotlin, 243 KB).

## What it is

"Quantitative **+EV, Arbitrage, Matched Betting, CLV, Live Match Center, and Non-Custodial Web3 (Polymarket &
Azuro)** sports betting workbench" — an Android app (Kotlin 2.0, Jetpack Compose, Room, Koin, Retrofit;
`minSdk 26`, `targetSdk 35`). 75 tracked files, 1.4 MB, ~11.6k Kotlin LOC of which the pure-math package is
**1,895 lines** across nine engines:

| Engine | Lines | What it does |
|---|---|---|
| `DevigEngine` | 122 | **MULTIPLICATIVE / POWER / SHIN** de-vig, with `overroundPercent` and `vigPercent` |
| `SharpConsensusEngine` | 114 | de-vigs several books, weights them (Pinnacle 0.55, Betfair Ex 0.25, Matchbook 0.25, Cloudbet 0.20 …), returns a confidence score |
| `ClvEngine` | 90 | CLV% = `(takenNetEffectiveOdds / closingSharpFairOdds − 1)×100`, open exposure, ROI, per-book stats |
| `EvKellyEngine` | 136 | EV and Kelly (fractional) |
| `ArbitrageAndBonusEngine` | 191 | 2-way arb stake split + bonus-hedge conversion |
| `PoissonDerivedOddsEngine` | 211 | Dixon-Coles/Poisson derived secondary markets |
| `LiveHedgeAndParlayEngine` | 205 | live hedge, parlay pricing |
| `MonteCarloStatsEngine` | 149 | simulated drawdown/ruin stats |
| `CroatianTaxEngine` | 181 | progressive winnings tax, **ticket splitting to minimise it** |

Metadata: created 2026-12-24T19:10:48Z, last push 22:21:45Z (3 h of commits — not a one-commit drop),
`license: null`, 0★, no homepage.

## Gate: `license: null`

**No LICENSE file anywhere in the tree** (checked the file list: 0 files matching `licen*`). Under the ruleset
this is a hard gate: nothing gets vendored, imported or depended on. Concepts and published formulas are fair
game, and everything below is reimplementable from the definitions.

## Verified machinery (my run)

| Check | Result |
|---|---|
| Build + unit tests | `JAVA_HOME=/opt/homebrew/opt/openjdk@17 ANDROID_HOME=~/Library/Android/sdk ./gradlew testDebugUnitTest` → **BUILD SUCCESSFUL in 1m 5s**, 26 tasks executed (KSP + Room schemas compile) |
| Test results | **21 tests, 0 failures, 0 errors, 0 skipped** (`MathEnginesTest` 15 in 0.021 s, `SecurityAndParserTest` 6 in 0.053 s) |
| Their de-vig assertions | `devigEngine_allThreeMethods_sumToOne_andShinReducesLongshotBias`: odds `[1.25, 4.20]` → every method sums to 1 within 1e-6, and **power + Shin do NOT reproduce the multiplicative favourite** (`power.fair[0] > mult.fair[0]` and `shin.fair[0] > mult.fair[0]`) — the favourite-longshot correction, asserted, not claimed |
| My Python port of all three | `[1.25, 4.20]` (overround 3.810 %): MULT `[0.770642, 0.229358]`, POWER `[0.786533, 0.213467]`, SHIN `[0.780952, 0.219048]`, each summing to 1.0 within 1e-12 — ordering matches their test |

## The finding that matters: two "Shin" implementations disagree

I ran the same book through the donor's Shin and through yesterday's donor
(`StaRKCrypto/prediction-market-quant`, the one behind the pending ask):

| Book | multiplicative | power | **BetterPlaceBet Shin** (p²/S inside the sqrt) | **prediction-market-quant Shin** (no /S) |
|---|---|---|---|---|
| 1.25 / 4.20 (3.81 % overround) | 0.770642 | 0.786533 | **0.780952** (z = 0.0806) | **0.791655** (z = 0.0805) |
| 1.05 / 10.00 (5.24 %) | 0.904977 | 0.941591 | **0.926190** | **0.948515** |
| 1.90 / 2.05 (1.41 %) | 0.518987 | 0.519379 | **0.519255** | **0.519527** |

**1.1 pp apart on the favourite at a 3.8 % overround** — and 2.2 pp apart on the 1.05 leg. They are not the same
estimator: BetterPlaceBet normalises `p_i²` by `S = Σp` inside the square root (the Julliard–Shin n-way form,
`(√(z² + 4(1−z)p_i²/S) − z) / 2(1−z)`), the other omits `S`. The edge cases diverge too: on a book that sums
below 1 (`[3.4, 3.6, 3.1]`, Σ = 0.894) BetterPlaceBet renormalises and returns `[0.329, 0.311, 0.361]`, while
prediction-market-quant returns `z = 0` and an **unnormalised** vector summing to 0.894.

So "use Shin" is not a specification. Any implementation we adopt has to **name the variant** or its numbers are
not reproducible.

## Capability gap check in OUR repo

`src/` + `scripts/` greps: **`overround` 0 hits, `devig|de-vig` 0 hits, `power ?method` 0 hits, `\bclv\b` 0 hits,
`closing.?line` 0 hits.** We have Brier/log-loss/calibration/Kelly(binary), but no de-vig and no CLV.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `DevigEngine` POWER method (solve `Σp_i^k = 1`, bisect on `k∈[1,20]`, doubling the bound) | absent | ✅ **amends the pending de-vig ask**: three methods, not two |
| `DevigEngine` SHIN with the `p_i²/S` normalisation | absent | ✅ **pin the variant** — the two donors differ by 1.1 pp; also pin the Σ<1 edge case |
| `DevigEngine` MULTIPLICATIVE + `overround`/`vig` reads | absent | ✅ already in the pending ask |
| Their test's qualitative assertion (favourite-longshot direction, sum-to-1 at 1e-6) | — | ✅ port it as our test, plus pin the three numeric outputs |
| `ClvEngine.calculateClvPercent` = taken odds vs closing sharp fair odds | absent (0 hits) | ⚪ **concept**: a CLV proxy is a low-variance read on edge that our 0/1 settlement PnL cannot give — worth recording, no ask raised |
| `SharpConsensusEngine` (sharp-book weights + confidence → uncertainty-adjusted Kelly) | no multi-book set (Polymarket is the venue) | ⚪ concept only — there is no sharp book to weight |
| `EvKellyEngine`, `ArbitrageAndBonusEngine`, `PoissonDerivedOddsEngine`, `MonteCarloStatsEngine`, `LiveHedgeAndParlayEngine` | `kelly.ts`, our arb probes, ML models | ❌ already ours or out of scope (sportsbook parlay/bonus mechanics) |
| `CroatianTaxEngine` ticket splitting | — | ❌ jurisdiction-specific and it exists to *minimise* a tax by splitting tickets — not something to port |
| The app itself (Compose UI, Room, Koin, Retrofit, Web3 connectors) | Node/TS dashboard | ❌ out of stack |

## Honest security / quality notes (if anyone is tempted to run it)

- Seed-phrase and private-key handling is **guarded, not hidden**: `SecurePreferencesManager` refuses keys/seed
  phrases (`"SECURITY BLOCK: …"`), `Web3WalletConnector` says it never asks for them, `PhantomCryptoBox` uses
  only an ephemeral dApp transport keypair. That reads as an honest non-custodial posture.
- But `res/xml/network_security_config.xml` sets **`cleartextTrafficPermitted="true"` globally** — plain HTTP is
  allowed to any host. A hygiene defect in an app that takes API keys (it ships BYOK providers for OpenAI/Gemini/
  Anthropic/OpenRouter/DeepSeek, so keys do live on the device, in `EncryptedSharedPreferences`).
- Free-text AI providers and a "Bet Slip" that talks to Azuro mean this thing can *place* bets; do not run it
  against a funded key without reading it. I only compiled and unit-tested it — no network calls, no wallet.
- The Android SDK on this machine has `android-34` and `android-36`, no `android-35`; the build resolved anyway
  (compileSdk picked an installed platform), so the green build is real but on a slightly different platform than
  "target 35" implies.

## Raised / updated

- **`apr-rec-ad6d80024061` (R, still pending)** — its text was refreshed (same id, no second item): THREE de-vig
  methods (multiplicative, power, Shin), the Shin variant **pinned to the Julliard–Shin n-way form with `p_i²/S`**,
  the Σ<1 edge case pinned to renormalisation, and a unit test that asserts sum-to-1 at 1e-6, the
  favourite-longshot direction, and the three exact numeric outputs on `[1.25, 4.20]`. The pre-registered
  measurement is unchanged: score de-vigged probabilities against resolved multi-outcome rows on Brier/log loss
  versus price-only, adopt only on a win.
- Concept note only (no ask): CLV proxy, appended to `bt-fee-maker-calibration`.
- No other rec.

## Sources

- Clone `/tmp/audit_20261224/BetterPlaceBet` (shallow, 2026-12-24)
- Read at source: `domain/math/DevigEngine.kt` (all 122 lines), `ClvEngine.kt:14-24`, `SharpConsensusEngine.kt:20-40`,
  `data/local/SecurePreferencesManager.kt` + `Web3WalletConnector.kt` (security claims), `res/xml/network_security_config.xml`
- Test run: `./gradlew testDebugUnitTest` → `app/build/test-results/testDebugUnitTest/*.xml` (21 tests, 0 failures)
- Numeric cross-check: Python port of MULT/POWER/SHIN vs `prediction-market-quant` Shin, four books (table above)
