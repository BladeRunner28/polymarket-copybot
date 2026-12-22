# Asset audit — ayan-goel/prediction-market-bot

**Verdict: WATCH — read-for-ideas only (no licence).** A serious, unusually honest C++20/Python paper-trading lab for
Kalshi + Polymarket market making and forecasting. It vendors nothing into our stack: `license: null` on the GitHub API
(tested 2026-12-21) = all-rights-reserved, copy NOTHING. Its transferable value is (a) one measured fee-schedule gap in
*our* `scripts/kalshi-maker-read.py` (raised as a Lane B repair) and (b) independent corroboration of three lanes we
already ran or carded (weather read, Kalshi maker read, L2 recorder / fill-model design).

- Repo: https://github.com/ayan-goel/prediction-market-bot
- Queue item claimed 2026-12-21 12:20 CST (discovered 2026-12-21 08:33 CST)
- Dashboard: http://192.168.1.10:3013/drafts/asset-audit-prediction-market-bot-20261221

---

## 1. What it is

A paper-only **order-book recorder + virtual market maker + replay engine** for Kalshi and Polymarket, plus a research
corpus of pre-registered failed strategies.

- `src/` (C++20, ~70 KB): recorder, order book, quote strategy, portfolio limits, replay simulator, wire/sign/socket,
  tape format. Same engine (`src/pilot.cpp`) runs live paper and replay — byte-for-byte parity is claimed and tested.
- `research/` (Python, ~78 files): market discovery (`universe.py`), reference pricing, analysis, parameter sweeps,
  `edge/` (calibration, cross-venue, logical consistency, in-game model, microprice/markout) and `weather/`
  (NWS-settled daily-high forecast study, May–July 2026).
- `reports/` (153 `.md` files, ~367 KB): the product. Final reports say **no demonstrated edge** on every arm.

## 2. Anatomy that drove the verdict

| Fact | Value | Read |
|---|---|---|
| Licence | **none** (`license: null` at 2026-12-21) | all-rights-reserved → read-for-ideas only, copy nothing |
| Stars / forks | 1 / 0 | community signal nil; substance is in the tree |
| Created / last push | 2025-06-17 / **2026-12-19** | alive, daily commits through the weather holdout release |
| Size / files | 2,055 KB / 333 files | `.py` 378 KB (78 f), `.cpp` 138 KB (34 f), `.tsv` 6.4 MB data, `.md` 367 KB |
| Tests | **yes** — ~30 pytest files beside code + 15 C++ `tests/*.cpp` | but **no CI** (`.github` 404s, zero releases, zero workflow runs) → the green claim is the author's alone |
| Build | CMake C++20 + `research/pyproject.toml` with `uv.lock` | Ubuntu deps (zlib, nlohmann-json, OpenSSL 3, libcurl 8.16+ WSS) |
| Keys | `KALSHI_API_KEY_ID` + `KALSHI_PRIVATE_KEY` (RSA-PSS WS market-data auth) | README: **no order client, never reads balance**. Our never-handle-keys rule still bars adoption as a dependency |
| Telemetry / hype | none / none | no return promises; every headline is a loss |

Claim-vs-substance: README is 2.3 KB against 516 KB of source and a 6 MB results corpus — the opposite of a scaffold.
The reports openly document their own losses and their own fixed bugs (see §4).

## 3. Verified machinery (read in source, not from the README)

- **Kalshi maker fee law** (`src/pilot.cpp` `maker_fee`, lines 18–28): `ceil(rate·p·(1−p)·q·1e6)/1e6` (fee rounds **up**
  to a microdollar), then the signed balance change is floored/aligned to **$0.0001** ("direct-member rules"); partial-fill
  refunds omitted conservatively; unknown fee schedule throws. Rate comes from the manifest, populated in
  `research/universe.py` from Kalshi's own **`GET /series` metadata**:
  `fee_type == "quadratic"` → maker **0**; `fee_type == "quadratic_with_maker_fees"` → maker **0.0175 × fee_multiplier**;
  anything else → excluded. Polymarket makers = 0 fee; taker rates metadata-only, strategy never crosses.
  - **Cross-check against the live venue (2026-12-21, keyless):** of our 13 allowlisted families in
    `scripts/kalshi-maker-read.py`, **7 are `quadratic_with_maker_fees`** (KXMLBGAME, KXNFLGAME, KXNBAGAME, KXCPI, KXFED,
    KXGDP, KXU3) and 6 are `quadratic` (KXBTCD, KXBTC15M, KXETH15M, KXHIGHNY, KXWTI, KXRECSSNBER). All three families our
    read has as **PROMOTE** (KXBTCD EV 0.228¢, KXBTC15M 0.276¢, KXETH15M 0.441¢ per contract) are on the **zero-maker-fee**
    schedule — the promote verdicts survive. The maker-fee families are all CLOSE/UNDERPOWERED in our artifact and could
    only get worse. **But our script hard-codes maker fee 0 for every family** (`TAKER_FEE_BASE` only; self-test #5 asserts
    "maker fee is zero") — see §6 keeper 1.
- **Microprice / fair value** (`pilot.cpp` `microprice`): imbalance-weighted `(bid_size·ask + ask_size·bid)/(bid+ask)`,
  skew 0.2¢ per unit of inventory; reference price overrides when supplied.
- **Fill model** (`docs/methods.md`): 250 ms entry/cancel delay; displayed size ahead; opposing prints deplete FIFO queue,
  cancels get no priority, print through the limit clears it; prints **>2 s old on receipt** or **>1 s ahead of local
  clock** rejected. Honest limits stated (hidden size, market impact, forced liquidation omitted).
- **Markout convention**: fee-adjusted `future midpoint − fill price`, sign reversed for sells, at **1 / 10 / 60 s**;
  intervals crossing a feed gap omitted; each observation equally weighted. (Same instrument class as our STANDARD fill
  booth; theirs is fees-adjusted and gapped-interval-aware.)
- **Settlement accounting** (`docs/methods.md` §Settlement, `research/audit.py`): a keyless public verifier (finalized
  Kalshi binary result matching dollar payout, or resolved Polymarket event with matching condition + exact token id +
  complementary prices + consistent winner flags) writes `verified.tsv`; the recorder consumes lines at checkpoints and
  **credits signed inventory × payout, clears position, ignores later activity**; receipt timestamps preserved so
  corrections never inform past decisions. `audit.py` re-sums fills, charges and payouts in decimal arithmetic
  independently of the engine.

## 4. What it measured (their results — none re-run by me)

- **Six-hour paper market-making pilot** (`reports/2026-12-18`): engine showed **−$14.91**; reconciling 16 settled
  positions from stale worst-payout marks to verified payouts added **+$17.84** → **+$2.93** total on 38 markets, with the
  open tennis short dominating the swing. 905 M events / 8.9 GiB; 910 reconnects caused 487,710 market invalidations.
- **Independent replication run** (`reports/replication`): "selective" strategy **−$5.39** after fees and verified
  payouts; corrected baseline +$0.36; original +$0.52. Development/holdout split; the selective rule was frozen before
  its holdout and failed it.
- **Strategy sweep, 125 trials** (`reports/strategy-sweep`): no robust edge after a 125-way correction. Buying ≥90¢
  favourites led the holdout (+$5.66, 95.2% hit rate) and **lost $6.38** on the fresh recording; one extra cent per
  contract flips +$5.66 to −$19.34; selling longshots won 93.8% of 788 closures and still lost $65.23. Cross-venue: 1,011
  gross gaps → 3 matched after fees/depth/latency → conditional $0.0634 total → none survived 1 s. Logical consistency:
  209 fee-positive episodes → 9 after 250 ms → 8 distinct-leg → $0.20 combined; no strike-ladder trade survived.
- **Weather, May–July 2026** (`reports/weather`): 644 NWS daily-high markets, 7 cities. July holdout with frozen
  parameters: equal-weight forecast 5¢ rule **−$9.37** on 148 orders (taker fees $9.47 alone); every model Brier **worse
  than Kalshi's own midpoint** (.1535 vs .1338); 13 of 14 quote scenarios negative, the one positive row = +$0.0255 on two
  orders; 42 hypotheses in the trial ledger, all Bonferroni-adjusted p = 1. Also: **no accessible free archive of
  historical Kalshi order-book depth** (historical API = trades + candles only; PMXT 503; HF alpha feed only Jul-19 and
  no KXHIGH tickers) — trade prints support an activity proxy only.

## 5. Fit vs our roadmap (current `data/roadmap.json`)

| Donor component | Our card / state | Verdict |
|---|---|---|
| Kalshi maker-fee schedule + $0.0001 rounding (`universe.py`, `pilot.cpp`) | `kalshi-maker-read-prereg` (read delivered 2026-11-11, 3 PROMOTE families); `paper-ledger-fee-fidelity` (Backlog, maker/taker capture unexercised) | ⚪ **one repair**: our read assumes maker $0 for all 13 families; 7 are `quadratic_with_maker_fees` — not the PROMOTE three, so verdict holds, but the instrument must key on `fee_type` |
| Queue/FIFO virtual fill model (250 ms, stale-print bounds, 1/10/60 s markout) | `ml-u1-conditional-fill-model` (In Progress), `kalshi-maker-read-prereg` | ⚪ concept only — design corroboration for the fill model; no code copy (no licence) |
| Recorder coverage accounting (per-subscription sequences, reconnect → invalidation, gaps ≠ silence, lost trades unreconstructable, 2 s staleness) | L2 recorder cards (In Review) + `backtest-engine-design` (Backlog) | ⚪ concept only — the reconnect-invalidation arithmetic is a useful test to put beside our recorder's coverage report |
| Verified-payout settlement ledger with receipt times + independent decimal audit | `FINDING — venue token RENAME` (fixed), phantom-PnL cards, `ml observe lane` settles from venue truth | ❌ already ours — same bug class (stale/phantom marks) already found and fixed here; no new gap |
| Weather forecast-vs-market study + liquidity negative | `wx2-nowcast-vs-price-calibration` (**Done, closed 2026-11-18**: market beats the 31-member ensemble on 35–36 days), `wx3`/`wx4` Scheduled behind wx2, `ml-feed-openmeteo-previous-runs` Backlog | ❌ not portable as an edge — independent replication of our own closed result; the "no free historical Kalshi weather depth" finding supports the perishable-history argument already on `wx1`/`wx3` |
| Calibration curve / favourite–longshot / band results | C-200 band policy v49+, closed band work | ❌ settled terrain, not re-litigated |
| C++ recorder / replay engine code itself | `record-l2.ts`, `backtest-engine-design` | ❌ cannot copy (no licence); no dependency adoption (needs Kalshi private key, Ubuntu toolchain) |
| LLM / agent layer | — | none exists in the repo |

## 6. What we could reuse — keepers

1. **Lane B repair (raised): make `scripts/kalshi-maker-read.py` fee-aware.** Read each allowlisted family's
   `fee_type` / `fee_multiplier` from `GET https://api.elections.kalshi.com/trade-api/v2/series/<ticker>` (keyless, response
   shape observed 2026-12-21) and charge `0.0175·mult·p·(1−p)` per contract — with the donor's microdollar ceiling and
   $0.0001 debit alignment — on `quadratic_with_maker_fees` families; keep 0 on `quadratic`; exclude unknown. Impact on
   the current artifact: **none on the three PROMOTE families** (all `quadratic`); the seven fee-carrying families are
   CLOSE/UNDERPOWERED, and the fee (up to **0.44¢/contract** at p = 0.5, vs the smallest PROMOTE EV **0.228¢** on KXBTCD)
   would only widen their negative or non-significant result. Prevents a future re-run / family extension from overstating
   maker EV. Revert = single-file revert of the script.
2. **Record note only** (no ask): their weather holdout and their Kalshi depth-archive negative as corroboration on
   `wx2`/`wx3`; their reconnection-invalidation arithmetic as a design note for the recorder cards.

## 7. Cost if we did more

Nothing to install. The repo is not a dependency candidate: no licence (copy prohibited), Kalshi WS auth needs a private
key (our hard rule), Ubuntu C++20 toolchain, no CI. Porting any single component means reimplementing from the published
venue rules / their prose — the fee-schedule fix above is a ~20-line change in our own script, not a port.

## 8. Risks

- **Licence: all-rights-reserved** — do not copy `pilot.cpp`, `universe.py`, or any report text into our tree.
- **Key handling** — repo requires `KALSHI_PRIVATE_KEY` for market-data WS; not adoptable for the live lane regardless of
  licence. Paper only, no telemetry, no order client (README + `src/` has no order placement).
- **Unverified by us** — their test suites were **not run** (audit-worker constraint: no clone, no execution) and the
  repo has **no CI**, so "tests pass" is the author's claim alone. Their headline P&L numbers are presented as theirs and
  were not re-derived.
- **Small n** — 6 h + 135 min + 3 h recordings on one Friday; they say so themselves at every opportunity.

## 9. Recommendation

**WATCH.** Do not vendor, do not adopt, do not spend engineering time porting. Take the one fee-schedule repair (Lane B,
raised in the approvals inbox) and record the weather corroboration in the `wx2` card note. The repo is worth a re-look
only if we ever revisit Kalshi market making or want an example of a pre-registered negative-results ledger to point at.
