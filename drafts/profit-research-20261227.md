# No RuleSet change: the book lost $24.69 in 24 h on 12 esports verdicts, and the flow is now 4 legs in 5 into the one CI-negative vertical — the gate that would cap it was priced and refuted on 12-21, and the December vintage is still CI-spanning

http://192.168.1.10:3013/drafts/profit-research-20261227

**Date:** 2026-12-27 08:10 CST · **RuleSet in force:** v83 (created 12-26 02:04:43Z — unchanged 26 h, no new version) · **Entry:** 40
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 14:00Z), `scripts/profit-research-20261227.py` (new today, **21/21 self-checks PASS**), `scripts/lip-ledger.py --fetch`, `scripts/ml-observe-read.py`
**Basis (unchanged from the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net basis: `net = realizedPnl − feeUsd − feeExitUsd`, stamped 548/548.

---

## 0. The one paragraph

**No RuleSet change today.** The filled book is **548 legs / $6,979.95 / −$1,026.20 / −14.70% CI [−39.8, +17.5]** (prev 536 / −$1,001.51 / −14.50%) — the delta is **+12 legs, −$24.69**: 8 new verdicts (−$19.87, **all esports**, all $4.96) plus 4 late-settled (−$4.82). Net of the stamped fee ($271.13 = 3.88% of cost) the book is **−$1,297.33 / −18.59% CI [−43.7, +13.5]**; ex-$100 **−8.04%**. Nothing in the standing cells moved: `$100` clip **23 / −$809.85 / 6 of 40 forward / 0 open** (last tier leg **25.1 days** ago, 278 legs opened since 12-12 with max clip $20); question **−50.4% CI [−73.0, −18.0]** (unchanged 14 days, no verdict since 12-13); STANDARD adjudication **0.0%, day 40**. The day's one new measurement is **flow concentration**: BANKROLL_200's 7-day esports share is **75.3%** (73 of 97 legs) against **31.2% over 30 days**, and 14-day esports share **63.3%** — the only vertical whose filled CI excludes zero on the loss side (−39.1%, n=203) is now taking ~4 of every 5 legs. **I am not proposing a cap on it**: the pre-registered gate (trailing-7d esports share ≥40%) was priced and **REFUTED on 12-21** — as written it blocked 50 filled legs at +$41.36 and moved the filled book −14.3% → −15.7%, because the esports loss is the **Oct+Nov vintage** (−64.0% Nov, CI [−86.6, −27.5]) while **December is −16.4% CI [−47.9, +19.8], ex-top5 −5.4%**. That cell (n=130, **20 short of n≥150, ~2.5 days at 8.0/day**) is the only thing on the clock, and it is the discriminator the refutation named. Externally: no venue fee or incentive change, LIP 0 of 7,871 live, no new arXiv, Reddit blocked day 10, 52 new GitHub repos of which none transfers.

---

## 1. The measurement

**Filled book: 548 / $6,979.95 / −$1,026.20 / −14.70%, CI [−39.8, +17.5]. Δ +12 legs, +$59.55 cost, −$24.69 PnL.**

- **Δ identity:** 8 new verdicts (12-26 16:29Z → 12-27 12:45Z, −$19.87 on $39.70, all BANKROLL_200 short-TTR esports at $4.96): `dota2-z10-spirit1` (2 markets) −$9.92 · `dota2-legend1-yes` (+`-game1`) −$9.92 · `dota2-xtreme-tt2` game1 −$4.96, **game3 +$14.85** · `dota2-p-spirit1-game2` −$4.96. Plus 4 late-settled (12-26 14:28–16:30Z, verdict stamped 13:33Z, **−$4.82**): `dota2-yes-4p` ×2 −$9.92, `dota2-tr7-tt2` ×2 +$5.10.
- **Net basis:** fee $271.13 (3.88% of cost) → **net −$1,297.33 / −18.59% CI [−43.7, +13.5]**; ex-$100 gross −$216.35 → fee $159.74 → **net −$376.09 / −8.04%**.
- **Ex-$100:** 525 / $4,679.95 / −$216.35 / **−4.60% CI [−24.1, +17.5]**; ex-top1 −10.4% · ex-top3 −17.0% · **ex-top5 −21.5% CI [−34.2, −8.4]** · ex-top10 −28.0%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **78.9% of the gross filled loss** (was 80.9% — the denominator grew, the tier did not move); **0 open**; forward clock **6/40**.

**Filled by band (0 of 5 clear the standing bar):**

- 0.00–0.10: n=24 −72.1% **CI [−99.9, −2.9]** (7 are $100-clip legs; ex-$100: 17 legs, −23.5%)
- 0.10–0.20: n=57 −5.7% CI [−68.9, +78.8] · 0.20–0.40: n=243 −4.7% CI [−25.0, +17.3]
- 0.40–0.60: n=111 −4.3% CI [−25.6, +16.7] · 0.60–0.80: n=113 +2.5% CI [−11.2, +15.4]

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged 14 days**, no verdict since 12-13
- **sports:** 242 / $2,667.12 / +$850.17 / **+31.9% CI [−23.7, +94.9]**, win 45.0% vs be 34.9%, **ex-top3 −19.7% CI [−41.5, +9.6]** — tail-carried
- **esports:** 203 (+12) / $2,297.41 / **−$898.60 / −39.1% CI [−58.3, −13.1]**, win 35.0% vs be 51.5%
- **other:** 46 / $458.98 / −$193.38 / −42.1% CI [−71.5, +4.2] — 26-token residue

**Fill-adjudication coverage by lane (settled legs):** B200 **1,622 / 3,669 = 44.2%** (prev 43.9%) · STANDARD **0 / 10,291 = 0.0% — day 40** · attainable ceilings 29.5% / 6.4% (both < 60% gate) · question forward flow **0 legs/7d**.

**RuleSet eras (`createdAt` stamp), filled legs:** v78 54 / −$120.91 · v79 1 / −$20.00 · v81 2 / +$5.10 · v82 20 / +$6.26 · **v83 13 / $64.51 / −$29.65 / −46.0%**. Pooled v78+ **90 / $525.30 / −$159.20 / −30.31%**; v81+ **35 / $191.04 / −$18.29**.

**Lane split (filled):** main 135 / $3,742.89 / −$1,176.22 / **−31.4% CI [−68.7, +21.1]** (net −35.88%) · short_ttr 413 / $3,237.05 / **+$150.02 / +4.6% CI [−20.5, +33.7]** (net +1.41%).

### 1a. The day's new read — flow concentration into the one CI-negative vertical

**BANKROLL_200 7d esports share 75.3% (73/97 legs) vs 30d 31.2% (180/576) vs 14d 63.3% (159/251).** By entry day (all statuses, UTC): 12-23 83.3% · 12-24 83.3% · 12-25 85.7% · 12-26 64.3% · 12-27 91.7%. Filled esports inflow 56 legs/7d = 8.0/day.

- **Why this is not a new card:** the esports gate was pre-registered, priced and refuted on **12-21** (ledger entry 34). As written (skip esports legs on any UTC day whose trailing-7d B200 esports share ≥40%) it blocked 233 legs started / **50 filled at +$41.36** and moved the filled book −14.3% → −15.7% with the CI low improving on **0 of 20 seeds**. The reason still holds today: the esports loss is **Oct −44.0% (30) / Nov −64.0% CI [−86.6, −27.5] (37)**, while **Dec is −16.4% CI [−47.9, +19.8] (130)**, ex-top5 −5.4%.
- **What changed since 12-21 is the input, not the conclusion:** share was 56.5% the day the gate was priced, it is 75.3% now; the blocker cohort would be larger and the December vintage (the part the gate wrongly kills) is now the majority of the filled book — 130 of 203.
- **The rule that WOULD be testable** is vintage-conditioned and it is already the clock: Dec esports at **n≥150**, 20 legs out, **~2.5 days**. **Refuted by:** CI low ≤ 0 at n≥150 → the cell is noise and no pre-registration is written; CI excluding zero on the loss side → a new vintage-conditioned pre-registration, not the 12-21 gate.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — closed on its own refutation clause, no change.** 844 dispatches / 310 analysable / 56 sell-side. Post-12-11 cutover **42/165 = 25.5%** (prev 38/154 = 24.7%), **2.53 fills/day → 79 days** to 200. Post-cutover by vertical: **esports 42/129, sports 0/26, other 0/9, question 0/1**. Still esports-only, ~2.6× short of the 6.7/day bar.
2. **STANDARD fill adjudication — 0.0% day 40**, frozen by v82's `standardMaxOpenPositions` 263. Question-class flow 0/7d.
3. **$100 clip cap — implemented and provably dormant; the close ask from yesterday is unanswered, no new data.** Tier dispatch (all statuses): 103 legs ≥$90 all-time, 20 since the 11-11 approval (6 filled / 14 unfilled), **last leg 12-02 12:29Z (25.1 d)**; 278 legs opened since 12-12 with **max clip $20**. Static evidence unchanged: 23 / −$809.85 / −35.2% = 78.9% of the gross filled loss. **Unlock named:** one leg booked ≥$90 re-opens the clock.
4. **ML objective re-point:** observe **13,250 obs / 3,806 markets** (prev 13,132 / 3,773), 13,166 settled, baseline net ROI **−5.757%**, **0 of 15** tests clear zero, NOT ESTABLISHED.
5. **LIP:** live menu **7,871** (prev 9,644); **0 above gate**; max live ceiling **0.010729** (`KXAAAGASM-26DEC31-3.40`, 24h, pool $515, 1.22× below); measured ledger **0.0000727 $/contract-hour** over **106,735 counted hours** (793 programs) = **180× below gate**. **CLOSE** stands.

**Approvals state:** 2 live pending Lane A items, both from today's 07:48 review (`apr-rec-ae8a4c1cf779` — hold the sub-0.20 cap on a null rather than reverting it at the 30-leg bar; `apr-rec-53cd6edd54b4` — cap C-200 sub-0.20 at one leg per match family) plus 5 retired pending entries. `apr-rec-2b422f2634b5` was approved 12-26 22:17Z and shipped as the v45 category-token fallback (`7df15cfd`).

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (`docs.polymarket.com/changelog.md`, read 08:15 CST): newest still **Dec 15** (positions `metadata`). No fee, incentive or endpoint change since the 12-11 price-history removal.
- **Kalshi changelog** (`docs.kalshi.com/changelog.md`, read 08:15 CST): newest entries are the forward-dated **Dec 31 2026** (`funding_amount` 6dp — margin) and **Jan 7 2027** (settlement-balance definition), both reported on prior days; the 12-24 batch (dedicated read host `external-api-read.kalshi.com`, SBE v2 micros) unchanged. **Maker fee 0 on standard series; no incentive-program or fee change.**
- **Kalshi lookback (carried from today's 07:19 research, `6069f190`):** the lookback-cutoff trigger **fired** (40.6 days) and the 45–60d slice was probed live and is **not empty** (≥600 rows / 402 events, result 200/200 on a 200-row sample, rows back to 387d) → **no trim**, lookbacks stay 45/90.
- **Kalshi LIP** (`lip-ledger.py --fetch`, today): 241,382 rows / 239,191 usable; live menu **7,871**, **0 above gate**; the 51,281 feed-wide above-gate programs are still the short-window families absent from the live menu. **DECISION: CLOSE.** Nothing reopens.
- **arXiv q-fin.TR** (read 08:20 CST): newest submission is **2026-12-24** — the two already carried (2612.40434 auto-deleveraging, 2612.40535 "The Price of Being Right"); **no new paper since yesterday**. Nothing transfers.
- **GitHub** (search `polymarket OR kalshi` created >2026-12-26, **52 repos** in 24 h, mostly x402/odds-site spam). Sampled the substantive ones — `AlexKurinets/kalshi-news-alert-engine` (n8n news→Kalshi alerts, must quote settlement rules), `timlemon028-maker/polymarket-football-edge-scanner` (Dixon-Coles 1X2 fair-odds CLI), `YuriNachos/polymarket-hedge` (BTC/ETH 15-min paper sim, Rust), `TheMoonlightLabs/calibra-quant`, `notKeallen/polymarketback` — **all without a licence file (read-only)** and none transfers: they are forecasting or alerting (a predictor, which the approved path says to defer) or short-dated crypto books that are not our population. No import.
- **Community:** Reddit Atom feeds blocked again (`r/Polymarket` 404, `r/Kalshi` / `r/algotrading` 429 — **day 10**). No forum claim to transfer-review.
- **Carried, unchanged:** Polymarket Holding Rewards carry $0.00 (0.0% of open notional eligible); rebate tier 0% (needs 38.2× current 30d weighted volume for Gold); cross-venue arb aggregate < $300 bar.

---

## 4. The clocks

**Sub-0.20 read clock (pre-registered: 30 filled sub-0.20 legs since v81) — 7/30, 1.37 filled/day → ~16.8 days.** Since v81 (5.1 d): 15 sub-0.20 legs, **7 filled** (6 settled, 1 open), settled $42.18 / **−$42.17**. v83 era: 25 legs opened, **10 sub-0.20, all at or below $4.9620** (plus two non-sub-0.20 clips at $4.205/$4.486), **6 filled**, 0 over the $5 cap; the over-cap population stays closed at **4 legs at $17.37** (3 unfilled, 1 filled −$17.37, all pre-v83). **Refuted by:** any post-v83 sub-0.20 leg booking > $5.05 (none).

**December esports vintage (fill-confirmed, deduped): n=130 / $905.04 / −$148.27 / −16.4% CI [−47.9, +19.8], ex-top5 −5.4%** (prev n=118, ex-top5 −2.5%). **20 legs short of the n≥150 bar → ~2.5 days** at 8.0 filled legs/day. This is the one cell that decides whether a vintage-conditioned pre-registration is written.

**v83 era: 13 filled legs / $64.51 / −$29.65 / −46.0%** (all sub-0.20 or $4.2–4.5 clips).

---

## 5. Ranking

1. **No RuleSet change today.** 0 of 5 filled bands has CI low > 0; the one positive vertical is tail-carried (sports ex-top3 −19.7%, CI spans); the fee sits on top (net −18.59%). **Refuted by:** any filled band n≥50 with ex-top5 > 0 and CI low > 0 on ≥18/20 seeds.
2. **Do not re-propose an esports gate.** Flow is now 75.3% esports over 7 days, but the pre-registered gate was priced and refuted on 12-21 (blocked 50 filled legs at +$41.36; Dec vintage is the paying one). **Re-opens only on** a vintage-conditioned read: Dec esports **n≥150 (in ~2.5 days)** with CI low > 0 on the loss side. **Refuted by:** CI low ≤ 0 at n≥150 → the cell is noise, write nothing.
3. **Item 3's close stands, unanswered — no new data.** 23 filled / −$809.85 / −35.2%, 0 open, 6/40, last tier leg **25.1 days** ago, max clip $20 across 278 legs since 12-12. **Unlock:** one leg booked ≥$90.
4. **v83 verified binding, clock at 7/30 (~16.8 d).** 0 over-cap in the v83 era; over-cap population closed at 4 legs. **Refuted by:** a post-v83 sub-0.20 leg booking > $5.05.
5. **Nearest scheduled read — Dec esports n=130 → n≥150 in ~2.5 days** (§4). **Refuted by:** CI low ≤ 0 at n≥150.
6. **Item 1 stays closed** — 25.5% post-cutover, 2.53 fills/day → 79 d, esports-only. **Unlock:** ≥6.7 sell-side fills/day.
7. **Item 5 (LIP) stays closed** — 0 of 7,871 live above gate, measured 180× below. **Unlock:** a live program with ceiling ≥ $0.0131.
8. **Item 2 frozen by v82** — 0.0% day 40; ceilings 6.4% / 29.5% were always below its 60% gate. Reopens only if STANDARD is unpaused.
9. **Item 4 — 0/15**, baseline −5.757%. No change.
10. **Watch, no action:** v78+ pooled 90 legs −30.31%; v83 era 13 legs −46.0% (n too small to read — 6 settled sub-0.20); two Lane A proposals from the 07:48 review await a decision (sub-0.20 null-rule, one-leg-per-family).

---

## 6. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-research-20261227.py`** (new) — yesterday's instrument advanced one day (cut 12-26T14:00Z, END 12-27T14:05Z), plus the **14-day flow-concentration panel** (esports share by entry day, all statuses, with the 7d/30d artifact shares printed beside it). **21/21 self-checks PASS**, read-only (`mode=ro`). One naming collision fixed during the build: the printthrough loop rebinds `rec`, so the panel's row list is `flow14` — the self-check caught it (the bucket sum compared against a json record and failed loudly) rather than printing a silent zero.
- **`scripts/profit-research-ledger-append-20261227.py`** (new) — idempotent ledger write, entry 40.
- No production code touched; nothing to revert.

---

## Reproduction

```
python3 scripts/profit-path-research.py                       # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261227.py                   # 21/21 self-checks PASS
python3 scripts/lip-ledger.py --fetch | tail -20
.venv-ml/bin/python scripts/ml-observe-read.py                # NOT ESTABLISHED, 0/15
python3 scripts/profit-research-ledger-append-20261227.py     # entry 40
```
