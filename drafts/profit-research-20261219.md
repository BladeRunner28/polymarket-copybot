# No change — filled book +$9.31 on 9 legs (7 dota2 + 2 late-settled NBA); every live surface unchanged, item 1 flat at 28.4% post-cutover, LIP 0 of 11,474

http://192.168.1.10:3013/drafts/profit-research-20261219

**Date:** 2026-12-19 08:10 CST · **RuleSet in force:** v78 (applied 2026-12-17 13:05 UTC) · **Entry:** 32
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:1x CST), `scripts/profit-research-20261219.py` (new today, 9/9 self-checks PASS), `scripts/profit-maker-arm-read.py --since 2026-11-15`, `scripts/lip-ledger.py --fetch`
**Basis (unchanged):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); pnl = `realizedPnl`, status IN (closed, resolved) (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome); label = `realizedPnl > 0` (PnL label, not market outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). Read via `mode=ro` (not `immutable=1`) per yesterday's 07:40 repair. No definition changed since yesterday.

---

## 1. The measurement

**Filled book: 473 legs / $6,529.94 / −$865.53 / −13.3%, CI [−39.4, +20.4]. Prev day 464 / −$874.84 / −13.5%. Delta +9 legs, +$9.31.**

- **Δ identity** (`profit-research-20261219.py`): **7 new filled verdicts, +$16.52 on $26.62** — all dota2, clips $2.25–$4.99, verdicts 12-18 20:20Z → 12-19 12:25Z — **plus 2 NBA legs whose fill verdict was stamped 12-18 09:44Z but which only settled 12-19 04:33Z: −$7.21 on $7.21** (`nba-sac-nop total 230.5` UNDER −$2.25; `nba-hou-mem spread −5.5` GRIZZLIES −$4.96). 16.52 − 7.21 = +9.31. Zero legs left the deduped set.
- **Ex-$100 clip:** 450 / $4,229.94 / −$55.68 / **−1.3%**, CI [−21.8, +23.3]; tail ex-top1 −7.7%, ex-top3 −15.0%, **ex-top5 −19.9%** CI [−33.8, −5.5], ex-top10 −27.2%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **93.6% of the filled loss**; **0 open**; forward clock **6 filled settled of 40** (all six losses, −$600). No fill since 11-27.
- **Filled by band (no cell has CI low > 0):** 0.60–0.80 n=111 +2.6% CI [−11.7, +16.2] ex-top3 +0.5% · 0.40–0.60 n=97 (was 92) +10.7% CI [−12.3, +33.4] ex-top3 +3.0% · 0.20–0.40 n=195 −5.6% CI [−27.1, +19.7] · 0.10–0.20 n=47 −0.6% CI [−65.2, +87.2] · 0.00–0.10 n=23 −71.6% CI [−99.9, +4.0].

**Question vs sports vertical split (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 legs / $1,556.43 / **−$784.39 / −50.4%**, CI [−73.0, −18.0], win 22.8% vs be 50.2%, ex-top3 −63.9% — **unchanged** (no verdict since 12-13)
- **sports:** 236 (was 234) / $2,634.79 / +$853.18 / **+32.4%**, CI [−24.5, +94.6], win 45.3% vs be 35.1%, **ex-top3 −18.2%** (tail-carried)
- **esports:** **139** (was 132) / $1,904.65 / −$731.73 / **−38.4%**, CI [−60.7, −7.8], win 40.3% vs be 56.9%, ex-top3 −47.4% — all 7 new dota2 legs landed here
- **other:** 41 / $434.07 / −$202.59 / −46.7%, win 51.2% vs be 76.4%

**Fill-adjudication coverage by lane (settled legs):**

- BANKROLL_200 **1,500 / 3,547 = 42.3%** (prev 1,474 / 3,521 = 41.9%), 476 filled
- STANDARD **0 / 10,279 = 0.0% — day 32**
- Attainable ceiling (post-L2 legs on a mapped market): B200 **29.5%**, STANDARD **6.4%** — both under the 60% item-2 gate.
- Forward question-class flow: **2 legs in 7d** (B200 1, STANDARD 1) → 20.2 years to 300 legs.

**v78 era (entry vintage ≥ 2026-12-17 13:05:28Z), fill-confirmed legs:** **16 legs / $80.26 / −$1.88 / −2.3%** (prev 7 / −$11.19 / −24.1%). The only ≥$15 clip is still yesterday's doubled one ($19.85, −$19.85); the other 15 are $2.25–$4.99. Too early for the 100-leg bar.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — rate flat, no improvement.** `profit-maker-arm-read.py --since 2026-11-15` on today's tape: **726 dispatches, 240 tape-analysable, 41 sell-side reach = 17.1%**, **1.21 fills/day → 200 legs in 166 days** vs the 30-day bar (6.7/day). Split at the **12-11 Data API v1→v2 cutover**: **pre 14/145 = 9.7% · post 27/95 = 28.4%** (yesterday post 23/81 = 28.4% — the rate did not move; +14 analysable, +4 sell-side), **3.15 fills/day → 64 days**, still ~2.1× short. Fills stay in the losing vertical: sell-side reach esports **34.6%** (36/104), question 3/9, sports-etc **1.6%** (2/127). Item 1 stays closed on its own refutation clause; the only reopen path is a wide-book population.
2. **STANDARD fill adjudication:** **0.0% (day 32)**, 0 of 10,279. Ceiling 6.4% vs the 60% gate; question flow 2 legs/7d. Unchanged.
3. **$100 clip cap:** **0 open $100 legs**, forward clock stalled at 6/40, no fill since 11-27. Dormant.
4. **ML objective re-point:** observe report rebuilt 14:16 UTC — `NOT_ESTABLISHED`, **12,352 settled observations** (3,567 markets; prev 12,196), **0 hits of 15 nominal tests**, baseline net ROI −5.70%. No movement.
5. **LIP:** live menu **10,817 → 11,474** programs; **0 above the $0.0131 gate**; max live ceiling **0.010729** unchanged (`KXAAAGASM-26DEC31-3.40`, 24h, $515 pool — 1.22× below). Measured ledger **0.0000827 $/contract-hour** net of adverse drift over **74,077 counted hours** (615 programs, was 0.0000811) = **158× below the gate**; best measured program 0.001120 = 11.7× below. **DECISION: CLOSE** stands.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (read 2026-12-19, newest **Dec 15** — no new entry). No fee or liquidity-program change. The Dec 9 `book.hash → ""` change (moved to Dec 18 15:00–16:00 UTC) landed yesterday; checked then as a non-event for us (no hash verification in `src/` or `rust-sidecar/src`).
- **Kalshi changelog** (read 2026-12-19, newest **Dec 24** forward entries; Dec 17 batch unchanged): settled/trades/fills lookback 60→35d, IOC `Text 58`, margin subaccounts, order-group multipliers. **No fee change (maker fee still 0), no incentive-program change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, re-read today): feed **241,417 rows / 239,233 usable**, live **11,474**, **0 above gate**, measured **158× below**. Nothing reopens.
- **Reddit:** still blocked from this host — `www.reddit.com/r/Polymarket/new/.rss` 404, `old.reddit.com/r/Polymarket/new/.rss` returns the 200 "Welcome to Reddit" interstitial, `r/Kalshi` / `r/algotrading` empty. Community change detection unavailable today.
- **arXiv q-fin.TR** (read 2026-12-19): **no new submission since 12-16** (top still `2612.25661 Oligopolistic Kyle Models`). The fill/adverse-selection items (`2612.12087`, SSRN 6615739) are already in the ledger.
- **GitHub** (repos created since 2026-12-18): the one substantive new repo is **`jlam000/polymarket-digital-options`** (MIT, created 2026-12-19) — replication package for a working paper: *Do Prediction Markets Price Digital Options Efficiently? Evidence from Polymarket, Deribit, and CME Fed Funds Futures* (Tsz Leung Lam). Claims: skew-adjusted Deribit parity MAE 0.575% on 55 BTC/ETH digitals; favourite-longshot bias +0.49% longshots / −0.52% favourites; Deribit Granger-causes Polymarket in 10/15; **median crypto top-of-book depth $96 vs $940 FOMC**, only 1/55 crypto contracts clears half-spread by >2¢. **Transfer review: population is BTC/ETH/Fed digitals, not our sports/esports flow; no fill model; a hypothesis, not an import** — read-only candidate, recorded. Other new repos (NFL vs Vegas closing lines `odevarata-eng/oddsbook-lake`; Rotten-Tomatoes distributional forecaster `yuvipaloozie/RT-pred-market-trading`; SIG Predictions Cup bot `lauradouglass/sigbot`) are noise for this book.

---

## 4. Ranking

1. **No RuleSet change today.** No filled band clears the standing bar (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds): 0 of 5 bands has CI low > 0, ex-top5 is negative ex-$100, and both positive bands span zero. The +$9.31 day is dota2 verdict noise on a 473-leg book. **Unlock:** any filled band clearing that bar at its own n; a 7-day move > ±$40 on the filled book would be the first thing to inspect since 12-16.
2. **Watch item, still climbing: forward flow concentrating in the worst filled vertical.** B200 7d flow **64.7% esports** (77 of 119) vs **15.2% over 30d** (103 of 679) — 12-16 50.0% → 12-17 55.2% → 12-18 62.4% → today 64.7%. Filled esports **n=139** at **−38.4% CI [−60.7, −7.8]**; the 12-16 bar (n≥150, ex-top5<0) is ~11 legs away at +7 filled/day — **read it in ~2 days**. **Unlock:** esports ≥40% of 7d B200 flow while filled esports stays CI-negative at n≥150 → a priced Lane A inflow gate. **Refuted by:** esports' filled cell turning CI-non-negative, or 7d share falling under 20%.
3. **Item 1 stays closed** — post-cutover 28.4% / 3.15 fills/day is 9 days of one basis, 2.1× short of 6.7/day, fills in esports. **Unlock:** a post-12-11-only arm (≥30 days, no basis change) reaching ≥6.7 sell-side fills/day, or the same reach on a wide-book population.
4. **Item 2's 60% gate stays structurally unreachable** (ceiling 6.4% STANDARD / 29.5% B200 vs 60%; question flow 2 legs/7d). Two inbox asks already pending on that class — do not stack a third.
5. **Carry-forward, no action:** Kalshi 35-day lookback shortens every tape study daily (already pre-registered); LIP closed, `lip-ledger.py` re-reads it automatically.

---

## Reproduction

```
python3 scripts/profit-path-research.py                              # refreshes data/profit-path.json
python3 scripts/profit-research-20261219.py                          # today's derivations, 9/9 self-checks PASS
python3 scripts/profit-research-20261219.py --maker                  # item-1 pre/post-cutover split (slow: 620 MB tape)
python3 scripts/profit-maker-arm-read.py --since 2026-11-15          # 17.1% / 1.21 per day
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
```
