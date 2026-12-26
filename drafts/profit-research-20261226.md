# No RuleSet change: v83 landed and the approved $5 sub-0.20 cap is now the size that books (3/3 legs at $4.9620) — and item 3's refutation bar turns out to be unreachable, because the $100 tier has not dispatched a leg in 24 days

http://192.168.1.10:3013/drafts/profit-research-20261226

**Date:** 2026-12-26 08:10 CST · **RuleSet in force:** v83 (created 12-26 02:04:43Z — one field vs v82, `c200LongshotBandFactor` 3.5 → 1.0) · **Entry:** 39
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:10 CST), `scripts/profit-research-20261226.py` (new today, **19/19 self-checks PASS**), `scripts/lip-ledger.py --fetch` (13:5xZ), `scripts/ml-observe-read.py`
**Basis (unchanged for the series):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0` — **GROSS of fee**; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = entry vintage; CI = market-clustered bootstrap (2,000 draws, seed 7). Net basis: `net = realizedPnl − feeUsd − feeExitUsd`, stamped 536/536.

---

## 0. The one paragraph

**No RuleSet change today; one item should be closed.** The filled book is **536 legs / $6,920.40 / −$1,001.51 / −14.50% CI [−39.3, +15.8]** (prev 530 / −$989.44 / −14.40%) — the delta is 4 new verdicts (−$17.46, all esports, including the **last pre-v83 over-cap leg** `cs2-lvg-mornin` at $17.37 which **filled and lost its full clip**) plus 2 late-settled NBA legs (+$5.39). Net of the stamped fee ($268.82) the book is **−$1,270.33 / −18.36% CI [−43.2, +11.9]**; ex-$100 **−7.56%**. **v83 landed at 02:04:43Z** (one field, `c200LongshotBandFactor` 3.5 → 1.0) and **binds on the rows**: the 3 sub-0.20 legs opened since all book **$4.9620**, zero above the $5 cap — the over-cap population is now closed at 4 legs (3 unfilled, **1 filled −$17.37**, booked 4 minutes before the rule landed — exactly the exposure yesterday's brief flagged). The day's one actionable finding is about the **refutation clock on item 3**: the bar is 40 forward filled $100-tier legs (now **6/40**), but **all 23 filled $100-tier legs are sub-0.20** — the band the v81/v83 $5 cap removed — and the tier has booked **nothing since 12-02 12:29Z (24.1 days)**; 261 legs opened since 12-12 with a max clip of **$20**. The tier no longer exists in flow, so the bar cannot accrue: **recommend closing item 3 as implemented on the static evidence (23 legs, −$809.85, −35.2% = 80.9% of the gross filled loss)**, unlock named below. Externally: no venue fee/incentive change, Reddit blocked again, two new arXiv papers neither of which transfers, and 104 new GitHub repos in 48h of which two are worth reading (both read-only).

---

## 1. The measurement

**Filled book: 536 / $6,920.40 / −$1,001.51 / −14.50%, CI [−39.3, +15.8]. Δ +6 legs, +$47.14 cost, −$12.07 PnL.**

- **Δ identity:** 4 new verdicts (12-25 20:27Z → 12-26 10:43Z, −$17.46 on $32.25, all BANKROLL_200 short-TTR esports): `dota2-frogli-ch1` $4.96 **+$9.83** · `dota2-yes-4p` $4.96 −$4.96 · **`cs2-lvg-mornin` $17.37 −$17.37** · `dota2-legend1-mnsp` $4.96 −$4.96. Plus 2 late-settled NBA legs (settled 12-26 04:18Z, **+$5.39** on $14.89).
- **Net basis:** fee $268.82 (3.88% of cost) → **net −$1,270.33 / −18.36% CI [−43.2, +11.9]**; ex-$100 gross −$191.66 → fee $157.43 → **net −$349.09 / −7.56%**.
- **Ex-$100:** 513 / $4,620.40 / −$191.66 / **−4.10% CI [−23.9, +17.7]**; ex-top1 −10.0% · ex-top3 −16.7% · **ex-top5 −21.2% CI [−33.9, −7.9]** · ex-top10 −27.9%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **80.9% of the gross filled loss**; **0 open**; forward clock **6/40**; no fill since 11-27, no dispatch since 12-02.

**Filled by band (0 of 5 clear the standing bar):**

- 0.00–0.10: n=24 −72.1% **CI [−99.9, −2.9]** (7 of them $100-clip legs; ex-$100: 17 legs, $400, −$94.15 = −23.5%)
- 0.10–0.20: n=53 −4.9% CI [−68.6, +75.4] · 0.20–0.40: n=235 −4.5% CI [−24.6, +18.8]
- 0.40–0.60: n=111 −4.3% CI [−25.6, +16.7] · 0.60–0.80: n=113 +2.5% CI [−11.2, +15.4]

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged 13 days**, no verdict since 12-13
- **sports:** 242 (+2) / $2,667.12 / +$850.17 / **+31.9% CI [−23.7, +94.9]**, win 45.0% vs be 34.9%, **ex-top3 −19.7% (CI [−41.5, +9.6])** — tail-carried
- **esports:** 191 (+4) / $2,237.87 / **−$873.91 / −39.1% CI [−59.4, −13.4]**, win 36.1% vs be 52.8%
- **other:** 46 / $458.98 / −$193.38 / −42.1% CI [−71.5, +4.2] — 26-token residue

**Fill-adjudication coverage by lane (settled legs):** B200 **1,604 / 3,651 = 43.9%** · STANDARD **0 / 10,290 = 0.0% — day 39** · attainable ceilings 29.5% / 6.4% (both < 60% gate) · question forward flow **0 legs/7d**.

**RuleSet eras (`createdAt` stamp), filled legs:** v78 54 / −$120.91 · v79 1 / −$20.00 · v81 2 / +$5.10 · **v82 20 / $116.61 / +$6.26** · **v83 1 / $4.96 / −$4.96**. Pooled v78+ **78 / $465.76 / −$134.51 / −28.88%**; v81+ **23 / $131.49 / +$6.40**.

**Lane split (filled):** main 135 / $3,742.89 / −$1,176.22 / **−31.4% CI [−68.7, +21.1]** (net −35.88%) · short_ttr 401 / $3,177.51 / **+$174.71 / +5.5% CI [−18.0, +35.4]** (net +2.29%). Main-lane filled legs opened since 12-09: 57.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — closed on its own refutation clause, no change.** 828 dispatches / 299 analysable / 52 sell-side = 17.4%. Post-12-11 cutover **38/154 = 24.7%** (prev 37/148 = 25.0%), **2.44 fills/day → 82 d** to 200; pre-cutover 9.7%. Post-cutover by vertical: **esports 38/118, sports 0/26, other 0/9, question 0/1**. Still esports-only, ~2.7× short of the 6.7/day bar.
2. **STANDARD fill adjudication — 0.0% day 39**, frozen by v82's `standardMaxOpenPositions` 263. Question-class flow 0/7d.
3. **$100 clip cap — implemented and now provably dormant; recommend closing the item (§5.2).** Tier dispatch census (all statuses): 103 legs ≥$90 all-time (Sep 29 · Oct 17 · Nov 55 · **Dec 2**), 20 since the 11-11 approval (6 filled / 14 unfilled), **last leg 12-02 12:29Z**; 261 legs opened since 12-12 with **max clip $20** (39 at ≥$10). All 23 filled tier legs sit in **sub-0.20**, the band v83 just capped.
4. **ML objective re-point:** observe **13,132 obs / 3,773 markets** (prev 13,042 / 3,745), 13,040 settled, baseline net ROI **−5.774%**, **0 of 15** tests clear zero, NOT ESTABLISHED.
5. **LIP:** live menu **9,644** (prev 8,923); **0 above gate**; max live ceiling **0.010729** (`KXAAAGASM-26DEC31-3.40`, 24h, pool $515, 1.22× below); measured ledger **0.0000748 $/contract-hour** over **102,797 counted hours** (793 programs) = **175× below gate** (reward-only +0.0001141, incl. capture +0.0000987). **CLOSE** stands.

**Approvals state:** 1 live pending Lane A item (`apr-rec-2b422f2634b5`, "fail the v45 category blacklist CLOSED when the activity row omits eventSlug", created 07:03 CST) plus 5 retired pending entries. `apr-rec-51b9d2983c5c` is executed as v83.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (`docs.polymarket.com/changelog.md`, read 08:15 CST): newest still **Dec 15** (positions `metadata`). No fee, incentive or endpoint change since the 12-11 price-history removal.
- **Kalshi changelog** (`docs.kalshi.com/changelog`, read 08:15 CST): newest entries are the forward-dated **Dec 31 2026** (`funding_amount` 6dp — margin; post-only `CreateQuote` rejection) and **Jan 7 2027** (settlement-balance definition), both reported on prior days. The 12-24 batch (dedicated read host `external-api-read.kalshi.com`, SBE v2 micros) is unchanged. **Maker fee 0 on standard series; no incentive-program or fee change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, today): 240,177 rows / 237,986 usable; live menu **9,644**, **0 above gate**; the 51,300 feed-wide above-gate programs are still all short-window families absent from the live menu. **DECISION: CLOSE.** Nothing reopens.
- **arXiv q-fin.TR / q-fin.MF** (new since 12-24, both hypotheses only):
  - **2612.36065** (12-22, q-fin.TR) *Online Queue-Position Estimation from L2 Order Books Using L3 Supervision* — DAgger over 71 US equities + CME ES, median queue-position error 6.57% (best fixed rule) → 2.98%, and the paper documents that snapshot coalescing (1–100 ms) degrades size-matching accuracy. **Transfer fails**: it needs L3 ground-truth labels we do not hold (our recorder is book-only, no prints), the population is equities/futures, and our maker arm is a *shadow* with no queue model. It does bound the thing we rely on — a fixed queue-fraction heuristic (what our 60s tape-reach proxy effectively is) is off by ~6–7% of queue, and our snapshot cadence is inside the coalescing range it says degrades accuracy. No import.
  - **2612.39489** (12-23, q-fin.TR) *LVR for Proprietary AMMs* — no transfer (AMM market making, no prediction market).
  - Carried: 2612.40434 / 2612.40535 from 12-24, neither transfers.
- **GitHub** (search `polymarket OR kalshi` created >2026-12-24: **104 repos** in 48h, mostly x402/MCP pay-per-call vendor spam and thin bots). Two read-only, MIT, worth reading for ideas only:
  - **flyingkaktus/polymarket-backtest-starter** (12-26, MIT) — DuckDB L2 backtester, but primarily a funnel for a paid archive (umbre.trading) with an HF sample of BTC 5m markets. Its one quotable claim: naive mid-price backtests overstate gross PnL on `btc-updown-5m/15m` books by **18–35%** after dynamic taker fees. **Not our population** (short-dated crypto, 100-share signals) — it corroborates the direction of our own spread/fee finding (net −4pp over gross) without transferring.
  - **zaxiaa/kalshi-orderbook-replay** (12-26, MIT) — C++20 Kalshi WS replay engine; the useful idea is **clearing the book on a sequence gap or `reset` marker** and converting `no` bids to `yes` asks at `1 − p`. Read-only idea for our L2 recorder; no action needed while LIP is closed and a Kalshi copy lane is permanently impossible (no wallet attribution).
- **Community:** Reddit Atom feeds blocked again (`r/Polymarket` 404, `r/Kalshi` / `r/algotrading` 429 — day 9). No forum claim to transfer-review today.
- **Carried, unchanged:** Kalshi 35-day lookback; cross-venue arb $208.60 aggregate (12-22) < $300 bar; Polymarket Holding Rewards carry $0.00 (0.0% of open notional eligible); rebate tier 0% (needs 35.6× current 30d volume for Gold).

---

## 4. The clocks

**Sub-0.20 cap (v83) — landed and closed the over-cap population.** Pre-v83 post-v81 over-cap legs: **4 of 8** sub-0.20 legs booked **$17.37** (3 unfilled → $0 booked PnL; **1 filled → −$17.37**, `cs2-lvg-mornin`, booked 12-26 02:00Z, four minutes before v83). v83 era: 8 legs opened, **3 sub-0.20, all $4.9620, all filled** (1 settled −$4.96, 2 open). The pre-registered **sub-0.20 read clock** (30 filled sub-0.20 legs since v81) reads **4/30 filled** (2 settled, −$22.33) = **0.97 filled/day → ~26.8 days**. Post-v83 alone is 3 filled in ~12h (a burst, not a rate — 3 legs). **Refuted by:** any post-v83 sub-0.20 leg booking > $5.05 (none so far).

**December esports vintage (fill-confirmed, deduped): n=118 / $845.49 / −$123.58 / −14.6% CI [−47.2, +23.3], ex-top5 −2.5%** (prev n=114, ex-top5 −0.2%). 32 legs short of its pre-registered n≥150 re-open bar; inflow 53 legs/7d = **7.6/day → ~4.2 days**. If it turns CI-negative at n≥150 it earns a *new* vintage-conditioned pre-registration, nothing more. **Refuted by:** CI spanning zero at n≥150 — then the cell is noise and no pre-registration is written.

**Item 3's forward clock (6/40) — unreachable; see §5.2.**

---

## 5. Ranking

1. **No RuleSet change today.** 0 of 5 bands has CI low > 0; the one positive vertical is tail-carried (sports ex-top3 −19.7%); the fee sits on top (net −18.36%). **Refuted by:** any filled band n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds.
2. **Close item 3 (the $100 clip cap) as implemented-and-dormant — no rule change; this is the day's decision ask.** The tier's refutation bar (40 forward filled $100-tier legs) cannot accrue: all 23 filled tier legs are sub-0.20 (the band v81/v83 capped at $5), the tier has booked **nothing since 12-02 12:29Z (24.1 days)**, and 261 legs opened since 12-12 carry a **max clip of $20**. Static evidence: 23 filled legs, **−$809.85, −35.2%**, 80.9% of the gross filled loss, 6/40 forward with 0 open. **Unlock / refutation of the close:** one leg booked ≥$90 re-opens the clock — if the $100 tier ever returns, restore it as an open item with a fresh forward sample.
3. **v83 verified binding — keep the read, change nothing.** 3/3 post-v83 sub-0.20 legs at $4.9620; the over-cap population closed with one realized −$17.37. The clock that decides the band is the 30-filled-leg one: **4/30, ~26.8 days**. **Refuted by:** a post-v83 sub-0.20 leg booking > $5.05.
4. **Nearest scheduled read — Dec esports n=118 → n≥150 in ~4.2 days** (§4). **Refuted by:** CI low ≤ 0 at n≥150.
5. **Item 1 stays closed** — 24.7% post-cutover, 2.44 fills/day → 82 d, esports-only. **Unlock:** ≥6.7 sell-side fills/day.
6. **Item 5 (LIP) stays closed** — 0 of 9,644 live above gate, measured 175× below. **Unlock:** a live program with ceiling ≥ $0.0131.
7. **Item 2 frozen by v82** — 0.0% day 39; ceilings 6.4% / 29.5% were always below its 60% gate. Reopens only if STANDARD is unpaused.
8. **Item 4 — 0/15**, baseline −5.774%. No change.
9. **Watch items, no action:** v78+ pooled 78 legs −28.88%; the 0.00–0.10 band's CI [−99.9, −2.9] is carried by 7 $100-clip legs (64% of that band's cost, now capped at $5); queue-position error bound ~6–7% of queue (arXiv 2612.36065) is a caution for any future maker fill model, not a signal.

---

## 6. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-research-20261226.py`** (new) — yesterday's instrument advanced one day (cut 12-25T14:11Z, END 12-26T14:00Z), plus: the **v83 era block** (legs opened after v83, sub-0.20 clip check at $4.9620), the **sub-0.20 read clock** (filled all-statuses vs settled, rate and days-to-30), and the **item-3 dispatch census** (`simulatedPositionSize >= 90`, all statuses, by month, last leg, max clip since 12-12). **19/19 self-checks PASS**, read-only (`mode=ro`).
- **`scripts/profit-research-ledger-append-20261226.py`** (new) — idempotent ledger write, entry 39.
- No production code touched; nothing to revert.

---

## Reproduction

```
python3 scripts/profit-path-research.py                       # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261226.py                   # 19/19 self-checks PASS
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
.venv-ml/bin/python scripts/ml-observe-read.py                # NOT ESTABLISHED, 0/15
python3 scripts/profit-research-ledger-append-20261226.py     # entry 39
```
