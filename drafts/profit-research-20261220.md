# No change — filled book −$48.65 on 11 legs; the one new CI-excluding band is the dead $100 tier, LIP live menu shrank 35% with still 0 above gate

http://192.168.1.10:3013/drafts/profit-research-20261220

**Date:** 2026-12-20 08:10 CST · **RuleSet in force:** v78 (applied 2026-12-17 13:05 UTC) · **Entry:** 33
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:11 CST), `scripts/profit-research-20261220.py` (new today, 9/9 self-checks PASS), `scripts/profit-maker-arm-read.py --since 2026-11-15`, `scripts/lip-ledger.py --fetch`, `scripts/cross-venue-tracker-read.py` (new, 5/5 PASS)
**Basis (unchanged):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); pnl = `realizedPnl`, status IN (closed, resolved) (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome); label = `realizedPnl > 0` (PnL label, not market outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). No definition changed since yesterday. **Lane B fix today:** `profit-path-research.py` still read `mode=ro&immutable=1` despite the 12-19 note — switched to `mode=ro`; the artifact is byte-identical (0 diffs across all 40 top-level keys), so no published figure moved.

---

## 1. The measurement

**Filled book: 484 legs / $6,614.20 / −$914.18 / −13.80%, CI [−38.8, +17.7]. Prev 473 / −$865.53 / −13.30%. Delta +11 legs, −$48.65.**

- **Δ identity:** **10 new verdicts, −$43.66 on $79.27** (8 dota2, 2 NBA, clips $4.49–$20.00, verdicts 12-19 15:06Z → 12-20 12:35Z) **plus 1 leg settled after its verdict** (`dota2-mnsp-synaps`, verdict 12-18 17:41, settled 12-19 15:44, −$4.99). −43.66 − 4.99 = −48.65. Zero legs left the deduped set. **0 $100-clip legs in the delta.**
- **Ex-$100:** 461 / $4,314.20 / −$104.33 / **−2.40%**, CI [−22.5, +21.9]; ex-top1 −8.7% · ex-top3 −15.8% · **ex-top5 −20.7% CI [−34.2, −6.9]** · ex-top10 −27.8%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **88.6% of the filled loss**; **0 open**; forward clock **6 filled settled of 40**; no fill since 11-27.

**Filled by band — the 0.00–0.10 band's CI excluded zero for the first time, and it is the $100 tier in disguise:**

- 0.00–0.10: n=24 / $1,099.73 / **−72.1% CI [−99.9, −2.9]** ← *new exclusion, one $20 clip at px 0.0644 tipped it from +4.0*; **7 of its 24 legs are $100-clip = 64% of its cost at −99.9%**; **ex-$100: 17 legs, −23.6% CI [−100.0, +150.0]**; **CI high < 0 on only 11/20 seeds** → does not clear the seed-robustness bar.
- 0.10–0.20: n=48 −1.4% CI [−67.6, +79.1] · 0.20–0.40: n=200 −5.8% CI [−27.0, +17.4] · 0.40–0.60: n=100 +6.4% CI [−15.0, +29.2] · 0.60–0.80: n=112 +2.8% CI [−10.8, +15.7].

**Question vs sports vertical split (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 legs / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged** (no verdict since 12-13)
- **sports:** 238 (was 236) / $2,644.76 / +$852.25 / **+32.2% CI [−24.3, +95.4]**, win 45.4% vs be 35.2%, **ex-top3 −18.2%** (tail-carried)
- **esports:** 148 (was 139) / $1,978.94 / **−$779.45 / −39.4% CI [−61.2, −7.4]**, win 39.2% vs be 56.2%, ex-top3 −48.0% — all 9 new legs landed here or in the 2 NBA legs
- **other:** 41 / $434.07 / −$202.59 / −46.7% CI [−75.2, +1.5], win 51.2% vs be 76.4%

**Fill-adjudication coverage by lane (settled legs):** B200 **1,515 / 3,562 = 42.5%** (prev 1,500/3,547 = 42.3%), 487 filled · STANDARD **0 / 10,282 = 0.0% — day 33** · attainable ceiling B200 **29.5%**, STANDARD **6.4%** (both < 60% gate) · question-class forward flow **1 leg/7d** (B200 0, STANDARD 1).

**v78 era (entry vintage ≥ 2026-12-17 13:05:28Z), fill-confirmed: 27 legs / $164.52 / −$50.53 / −30.7%** — and the whole loss is 3 clips ≥ $10 (**−$59.85**) against 24 small clips (**+$9.32**). Yesterday's one doubled clip now has two $20 stablemates (12-19 12:31 px 0.1933, 12:53 px 0.0644), both full losses. Still too early for the 100-leg bar.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — flat.** `profit-maker-arm-read.py --since 2026-11-15`: **748 dispatches, 249 tape-analysable, 43 sell-side reach = 17.3%**, **1.23 fills/day → 200 legs in 163 days** vs 30-day bar. Post-12-11 cutover **29/104 = 27.9%** (yesterday 27/95 = 28.4%), **3.38 fills/day → 59 days**; pre-cutover 14/145 = 9.7%. Still ~2× short of 6.7/day; fills stay in the CI-negative esports cell (34.9% sell-side reach vs sports-etc 1.5%). Item 1 stays closed on its own refutation clause.
2. **STANDARD fill adjudication:** **0.0% (day 33)**, 0 of 10,282; ceiling 6.4% vs 60% gate; question flow 1 leg/7d. Unchanged.
3. **$100 clip cap:** 0 open, forward clock 6/40, no fill since 11-27. Dormant.
4. **ML objective re-point:** observe report rebuilt today — **NOT ESTABLISHED**, **12,574 settled observations / 3,635 markets** (prev 12,352 / 3,567), 12,470 venue-settled, baseline net ROI **−5.764%**, **0 of 15 decile tests clear zero**. ML nightly gate run clean (6,762 export rows, 0 steps failed, prev 6,745). No movement toward a promotable arm.
5. **LIP:** **live menu FELL 11,474 → 7,401 programs (−35%)** in one day; **0 above the gate**; max live ceiling **0.010729** unchanged (`KXAAAGASM-26DEC31-3.40`, 1.22× below). Measured ledger **0.0000834 $/contract-hour** net of adverse drift over **78,229 counted hours** (615 programs; prev 0.0000827 / 74,077) = **157× below gate**; best measured program 0.001120 = 11.7× below. **DECISION: CLOSE** stands.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (read 2026-12-20): newest entry still **Dec 15** (positions `metadata`); the Dec 11 `/prices-history` 410 and the Dec 18 book-hash/taker-delay change are already read. **No fee or liquidity-program change.**
- **Kalshi changelog** (read 2026-12-20): newest **Dec 24** forward entries (409 `order_in_progress`, RFQ access, REST/FIX amendments); Dec 17 batch unchanged (60→35d lookback, IOC Text 58, margin subaccounts). **Maker fee still 0, no incentive-program change.**
- **Kalshi LIP** (`lip-ledger.py --fetch` 14:22Z): **237,463 rows / 235,278 usable**, live **7,401**, **0 above gate**, measured **157× below**. Nothing reopens; the only change is the menu contracting, not the economics.
- **Reddit:** still blocked from this host — `www.reddit.com/r/Polymarket/new/.rss` returns "Not Found", `old.reddit.com` "blocked by network security", `r/Kalshi` HTTP 429. Community change detection unavailable (3rd day).
- **arXiv q-fin.TR** (read 2026-12-20): **no new submission since 12-17** (Fri 18 Dec: no updates; top still `2612.25661 Oligopolistic Kyle Models`). One listing not previously in the ledger, recorded read-only: **`2612.23048` PEG-Bench: Auditing Predictive Rankings Against Post-Cost Performance** (Wang & Liang, submitted 2026-10-13) — 90 days of crypto LOB, LightGBM, 60/15/15 split: the top-scoring method changes when scored post-cost at 3 bps in 4 of 6 settings, all three positive leads have day-level CIs spanning zero. **Transfer review: population is crypto limit-order-book at 1s, not prediction markets; no fill model; it is a protocol, not an import.** It empirically echoes our own finding that a ranking is rewritten by cost.
- **GitHub** (repos created since 2026-12-19): the one substantive new repo is **`cobaltferntools/prediction-market-spreads`** (MIT, created 2026-12-19) — a free 6-hourly snapshot of top-50 Polymarket/Kalshi markets with 150 title-matched cross-venue pairs and gross/net spreads. I read its snapshot (`data.json`, 12:23:19Z today) and saved it as `data/cross-venue-tracker-20261220.json`; `scripts/cross-venue-tracker-read.py` measures it:

  - **150 pairs · 26 net-positive · 3 above 2c net** — but **the whole pool is $154.76 of on-the-table capacity** (Σ net × min(Kalshi top-of-book, Poly liquidity)), and the three headline pairs (KXRT-AVE 39/40/41, net **12.98c / 21.04c / 52.44c**) carry **$17.72 combined** because Kalshi top-of-book is **$15.77 / $1.47 / $29.30**. The bigger dollars sit at 0.1–1.2c spreads (2 `KXPRESNOMD-28`, `KXRT-AVE-42`: $34–37 each).
  - The tracker's own top-level flag is `executable: false`; persistence is 2 runs (12h); resolution match is "same_criteria_likely" with `rulesKeywordOverlap` ~0.2 and a 9–14h date gap on the big pairs. **Transfer review: our own cross-venue sampler found 0.2–0.3% too thin; this independent snapshot confirms capacity is ~$150/population, not a lane.**
  - Also new and noise for this book: `Naton1/printer` (LLM trading agents), `LogRyan/Prediction-Lab` (Windows paper-trading lab), `wenlanbo/42space-binance-skill`, `mythdao-gh/markets`, `mini-zoro/mindbet-prediction-market-vyper`.

---

## 4. Ranking

1. **No RuleSet change today.** No filled band clears the standing bar (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds) and the one new CI exclusion is the dead $100 tier at 11/20 seeds. **Unlock:** any filled band clearing that bar at its own n, or filled book ex-$100 moving outside ±3% for 7 days (still −2.4%).
2. **Watch item, 1 day out: filled esports n=148** (was 139) at **−39.4% CI [−61.2, −7.4]**, while B200 7d flow is **60.6% esports (80/132)** vs 16.4% over 30d. The 12-16 read fires at **n≥150, ex-top5<0**; at +9 legs/day that is tomorrow. **Unlock:** esports ≥40% of 7d flow with filled esports CI-negative at n≥150 → a priced Lane A inflow gate; **refuted by** the cell turning CI-non-negative or 7d share < 20%.
3. **Cross-venue arb stays closed on an outside measurement, not an assertion.** $154.76 total capacity at one snapshot, $17.72 in the three >2c pairs, Kalshi depth the binding constraint. **Unlock:** a repeatable snapshot showing one family with net ≥ 5c *and* total Kalshi top-of-book ≥ $1,000 persisting ≥ 7 days; then it becomes a read, not a build. **Refuted by:** capacity staying under $1k across ≥ 3 independent snapshots.
4. **Item 1 stays closed** — post-cutover 27.9% / 3.38 fills/day, 2× short of the bar, fills in esports. **Unlock:** a post-12-11-only arm reaching ≥6.7 sell-side fills/day, or the same reach on a wide-book population.
5. **Item 2's 60% gate stays structurally unreachable** (ceiling 6.4% STANDARD / 29.5% B200; question flow 1 leg/7d). Two inbox asks pending on that class already — do not stack a third.
6. **Carry-forward, no action:** LIP closed (`lip-ledger.py` re-reads daily; menu contraction needs no response); v78 bar unit now pinned via `rec-d54d3a999383`; Kalshi 35-day lookback shortens tape studies daily (pre-registered).

---

## 5. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-path-research.py`** — 8 connections read `mode=ro&immutable=1`, which ignores the -wal and can silently lag a settlement (the 12-19 note said the repair was done; it was done only in the daily derivations script). Switched to `mode=ro`; re-run produced a **byte-identical `data/profit-path.json`** (0 diffs across every key). No figure changed; the latent-lag class is gone. Revert: `git revert <this commit>`.
- **`scripts/profit-research-20261220.py`** — adds market-clustered CI by vertical (reproduces the artifact's seed-7 CIs exactly), the 0.00–0.10 band composition split and its 20-seed robustness, and the v78 clip split.
- **`scripts/cross-venue-tracker-read.py`** + **`data/cross-venue-tracker-20261220.json`** — the external snapshot, frozen so tomorrow's read is a diff.

---

## Reproduction

```
python3 scripts/profit-path-research.py                     # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261220.py                 # 9/9 self-checks PASS
python3 scripts/profit-maker-arm-read.py --since 2026-11-15 # 17.3% / 1.23 per day
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
python3 scripts/cross-venue-tracker-read.py                 # 5/5 PASS, $154.76
.venv-ml/bin/python scripts/ml-observe-read.py              # NOT ESTABLISHED, 0/15
```
