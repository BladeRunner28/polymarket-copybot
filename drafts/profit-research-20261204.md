# Profit research — 2026-12-04 (entry 17)

**Headline: the provable loss is now seven legs.** Seven $100 clips entered below 0.10 returned
**−99.9% with zero wins** and carry **$699 of the −$775** fill-confirmed loss (90%). The other 366
proven legs net **−$76**. Nothing in the residual clears a powered, tail-robust bar, so today is a
**no-change day on strategy** — and the one real defect is in the instrument, not the rules.

Instruments committed with this file: `scripts/profit-residual-read.py` (new),
`scripts/l2-spill-report.py` (new), `scripts/profit-path-research.py` (unchanged, re-run).

Basis (all figures): cost = `simulatedPositionSize` (dollars at risk), pnl = `realizedPnl`,
`status IN ('closed','resolved')`, `isDemo=0`, deduped to the **first leg per bot|wallet|market|outcome**,
clock = **entry vintage**, CI = **market-clustered** bootstrap (2,000 draws, seed 20261204).
**All ROI is GROSS of taker fees** — the book has never booked a fee (12-03 finding, `src/lib/fee.ts`
is not wired). Measured drag on the filled C-200 book is **2.87% of notional**; the sub-0.20 band
drags 4.4–4.9%. Net of fees, subtract ~3pp from every number below.

---

## 1. What moved since 12-03

- Filled class: **373 legs / $5,652 / −$774.79 (−13.7%)**, CI **[−42.9, +21.1]** — unchanged in
  substance from 12-03 (371 legs). **The −19.2% / n=278 quoted in the approved path is the 11-17
  vintage, not a trend**: 95 more fill verdicts landed since. Do not compare across those two numbers.
- The $100 cohort grew 20 → 23 legs (**−$510 → −$809.85**) because three verdicts landed.
- `RuleSet v75` (12-03 18:05) executed item 3 in two parts: `kellyMaxSizeUsd 100 → 25` **and**
  `c200MaxTimeToResolutionHours = 168`. Zero $100 legs opened after it.
- LIP re-read on a fresh feed (238,403 programs, 10,581 live): **0 above gate**, max ceiling
  $0.010729 = **0.82×** the $0.0131 gate. `DECISION: CLOSE` unchanged. Item 5 stays closed.

## 2. The loss is one clip, not one band

Yesterday's finding was "the print-selection gap lives in the sub-0.10 band". Decomposed today, the
band and the clip are the same fact measured twice:

- sub-0.10 filled: **21 legs / $1,035 / −$728** (−70.4%)
  - the **7 $100 clips**: $700 at risk, **−$699.06, 0 wins of 7, −99.9%**
  - the **14 others**: $335 at risk, **−$29.15** (−8.7%)
- $100 tier outside the band: 16 legs / $1,600 / **−$110.79** (−6.9%)
- Everything without the $100 clip: **350 legs / $3,352 / +$35.06 (+1.0%)**, CI [−23.5, +29.2]

So the clip is the decision and the band is where it happened. Seven binary losses of a full stake
were 90% of the fill-confirmed bleed; there is no other cell of comparable size.

## 3. Item 3 is settled, and its refutation clock never got a chance to run

Post-approval $100 legs: **6 filled, 6 total losses, 0 wins, −$600** (2-24h tenor: 14 legs, 6 filled,
all −100%). Refutation sample is **6 of 40**; no new $100 entry since 12-02, none at all since v75.
A cap that binds on a tier that stopped firing is not a lever — it is a closed book with the right
answer. Nothing further to do on it.

## 4. Ranking of what is left (fill-confirmed, ex-$100)

Bar: n ≥ 50 **and** ex-top-5 ROI > 0 **and** clustered-CI low > 0. **Passing: NONE.**

- sports **+11.3%** (n=210, $1,821) — but ex-top5 **−28.6%**, CI [−25.8, +58.8]. Five legs.
- question **+4.2%** (n=45, $539) — ex-top5 **−55.8%**, CI [−47.4, +66.6]. Not powered.
- 0.20–0.40 **−5.9%** (n=154, $1,789) — the largest residual cell by legs, negative.
- 0.40–0.60 **+19.1%** — on **$98** of risk. Trivial, not a lane.

A book whose best powered cell is five legs of sports luck does not have a strategy to tune. The
honest read: **ex-$100 the book is break-even gross and negative net.** The rung-1 gap stays a flow
problem (35× notional, measured by today's sibling `profit-ceiling.py`), not a selection problem.

## 5. Lane B — the instrument was silently dropping tape (fixed, deployed)

- `logs/record-l2.log` holds **16,356** `append failed … EPERM` lines across **8 assets / 4
  long-dated markets** (Sindarov chess, Brighton EPL, LA Rams 2027, Shapiro 2028). Cause: the 11-24
  cold archive replaced **43,458** tape files in `data/l2` with symlinks onto `/Volumes/Storage`; the
  recorder could not append through them (a shell in the same user could, so this was process-level,
  not filesystem). The burst **ended 12-02 ~08:00Z** and has not recurred; a fresh node process
  appends fine today, so the trigger cleared itself.
- Why it mattered: a market with no book window cannot produce a fill verdict. `scripts/l2-spill-report.py`
  puts a number on the blast radius — **43,458 archived assets / 8,469 markets**, of which **4 legs /
  $236** were opened *after* the archive, including **two $100 legs stamped `unfilled`** (Rams 11-27,
  Shapiro 12-02). Those two verdicts are the weakest in the $100 cohort.
- Fix shipped: snapshots that cannot reach the primary tape now **spill to `data/l2-spill/`** with a
  one-shot log line (the old code wrote 16,356 identical lines in 10 days and nobody saw it, because
  an unbounded repeat is not an alert) and heartbeat counters `spill=N/Massets`. Deployed by restart
  14:27Z and verified live: `[l2] heartbeat … spill=0/0assets`, 13 markets / 26 assets subscribed.
  Revert: `git revert <sha>`.
- Not yet fired on a real asset: none of the four archived markets is in the current universe. The
  check that proves it did is `python3 scripts/l2-spill-report.py` (nonzero `spilledAssets`).

## 6. External — change detection only

- **Polymarket changelog** (docs.polymarket.com/changelog.md, fetched 12-04): newest entry still
  **Dec 1, 2026 — Protocol V2 rollout** (new crypto/finance/commodities/weather markets from 12-01
  14:00 ET, sports future-games from 12-02, V1 CTF markets keep their contracts). **Nothing in the
  repo mentions Protocol V2** (`grep -ri "protocol v2|ctf_exchange"` = 0 hits). Open risk, cheap
  falsifier: a post-12-01 crypto/finance-market order that dispatches and then never fills. Measured
  today: 59 intents dispatched and linked since 12-02, but **zero** crypto/finance legs opened — the
  only post-12-01 question legs are political. So the risk is **untested, not refuted**.
- **Kalshi changelog** (docs.kalshi.com/changelog.md, fetched 12-04): new **`GET /dlp_programs`**
  (dated Dec 10) — a second, **bid-based** Designated-LP surface (`bidding_periods`,
  `incentivized_series`). Not accessible to a $25-clip bot: DLP requires bidding and selection with
  quoting obligations. No fee change; maker fee remains 0 on standard series.
- **Reddit**: `.atom` returns **403** from this host (14th day). No forum-derived claim this run.
- **arXiv q-fin.TR** (12 submitted 11-30…12-03): one prediction-market paper —
  *A Portfolio Underwriting AMM for Tail Liquidity in Rare-Event Prediction Markets*
  (arXiv:2611.41626, 11-30). Its structural point is that selling rare claims locks nearly the full
  payout as collateral, so a price-bounded provider serves at most O(K) per reserve — that bounds
  **our mirror image** (as a *buyer* of rare claims the collateral problem is the counterparty's).
  Nothing transferable: it is a mechanism design for market makers, not a rule for a taker.
  *The Pairing Bias* (2611.41622) is on-chain AMM token pairing, not prediction markets.

## 7. What would justify a change next

1. A fill-confirmed cell reaching **n ≥ 50 with ex-top-5 > 0 and clustered-CI low > 0** (none
   exists; the instrument prints `survivors: NONE` every run).
2. Item 2 (STANDARD adjudication) is still **0 of 10,186, day 18**. The merge is the only path and
   has been Lane A waiting since 11-12. Until the class that carries the phantom profit is
   adjudicated, no new predictor is admissible — that constraint is unchanged and binding.
3. A post-12-01 crypto-market order that dispatches and never fills → Protocol V2 support is real
   work, not speculation.

Verdict: **no change is justified today**, and the measurement that would unlock one is #1 or #2.
