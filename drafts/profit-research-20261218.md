# No change — filled book −$16.18 on 8 legs (all dota2); the maker arm's "improvement" is the 12-11 Data API cutover, not a fill gain; LIP 0 of 10,817 live programs

http://192.168.1.10:3013/drafts/profit-research-20261218

**Date:** 2026-12-18 08:10 CST · **RuleSet in force:** v78 (applied 2026-12-17 13:05 UTC) · **Entry:** 31
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:11 CST), `scripts/profit-research-20261218.py` (new today, 9/9 self-checks PASS), `scripts/profit-delta-daily.py --hours 24`, `scripts/profit-maker-arm-read.py --since 2026-11-15|2026-12-11|all`, `scripts/lip-ledger.py --fetch`
**Basis (unchanged from 12-17):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); pnl = `realizedPnl`, status IN (closed, resolved) (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome); label = `realizedPnl > 0` (PnL label, not market outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). No definition changed since yesterday.

---

## 1. The measurement

**Filled book: 464 legs / $6,496.11 / −$874.84 / −13.5%, CI [−39.3, +20.6]. Prev day 456 / −$858.66 / −13.3%. Delta +8 legs, −$16.18.**

- **Δ identity** (`profit-delta-daily.py --hours 24`): **8 new filled verdicts, −$16.18 on $51.42** — every one **dota2**, clips $2.25–$19.85, verdicts 12-17 15:03Z → 12-18 12:23Z. Zero legs left the deduped set. Worst is the v78 doubled clip (`dota2-modus-mnsp-2026-12-17-game2` @0.661, $19.85, **−$19.85**).
- **Ex-$100 clip:** 441 / $4,196.11 / −$64.99 / **−1.5%**, CI [−22.8, +23.1]; tail ex-top1 −8.0%, ex-top3 −15.3%, **ex-top5 −20.3%**, ex-top10 −27.6%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **92.6% of the filled loss**; **0 open**; forward clock **6 filled settled of 40** (all six losses, −$600). No fill since 11-27.
- **Filled by band (no cell has CI low > 0):** 0.60–0.80 n=111 +2.6% CI [−11.7, +16.2] ex-top3 +0.5% · 0.40–0.60 n=92 +5.3% CI [−17.8, +28.3] ex-top3 −2.0% · 0.20–0.40 n=191 −5.7% CI [−27.1, +19.5] · 0.10–0.20 n=47 −0.6% CI [−65.2, +87.2] · 0.00–0.10 n=23 −71.6% CI [−99.9, +4.0] (7 of the 23 are $100 clips; ex-$100 that cell is −$74.15 on 16 legs).

**Question vs sports vertical split (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 legs / $1,556.43 / **−$784.39 / −50.4%**, CI [−73.0, −18.0], win 22.8% vs be 50.2%, ex-top3 −63.9% — **unchanged from yesterday** (no verdict since 12-13)
- **sports:** 234 / $2,627.58 / +$860.39 / **+32.7%**, CI [−25.2, +100.4], win 45.7% vs be 35.4%, **ex-top3 −18.0%** (tail-carried) — unchanged
- **esports:** **132** (was 124) / $1,878.03 / −$748.25 / **−39.8%**, CI [−64.3, −8.4], win 38.6% vs be 55.9%, ex-top3 −48.9% — all 8 new legs landed here
- **other:** 41 / $434.07 / −$202.59 / −46.7%, win 51.2% vs be 76.4%

**Fill-adjudication coverage by lane (settled legs):**

- BANKROLL_200 **1,474 / 3,521 = 41.9%** (prev 1,459/3,506 = 41.6%), 467 filled
- STANDARD **0 / 10,251 = 0.0% — day 31**
- Attainable ceiling (post-L2 legs on a mapped market): B200 **29.5%**, STANDARD **6.4%** — both under the 60% item-2 gate.
- Forward question-class flow: **2 legs in 7d** (B200 1, STANDARD 1) → 20.2 years to 300 legs.

**v78 era (entry vintage ≥ 2026-12-17 13:05:28Z), fill-confirmed legs:** **7 legs / $46.43 / −$11.19 / −24.1%**. One leg is the doubled clip ($19.85, −$19.85); the other six are $2.25–$4.96. Too early for the 100-leg bar — what matters is that the first contact is a full-clip loss on a $2.5/day cell.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow: the fill-rate read moved, and the move is an instrument change, not an improvement.**
   `profit-maker-arm-read.py --since 2026-11-15` on today's tape: **702 dispatches, 226 tape-analysable, 37 sell-side reach at our booked level within 1h = 16.4%** (12-06 read: 12/128 = **9.4%**), **1.12 fills/day → 200 legs in 178 days** vs the card's 30-day bar (6.7/day).
   Split at the **2026-12-11 Data API v1→v2 cutover** (commit `09710eb5`): **pre-cutover 14/145 = 9.7% · post-cutover 23/81 = 28.4%** (3.29/day → 61 days). The doubling is entirely on the post-cutover leg of an instrument that was returning 410 on every v1 route before 12-11, so **it is a basis change, not a trend** — the rate is only measurable now.
   Even the post-cutover figure **misses the bar by 2×** (needs 6.7/day; 3.29/day), and **the fills sit in the losing vertical**: sell-side reach esports **37.1%** (23/62), question 0/1, sports-etc **0.0%** (0/18); since 11-15 esports is 32 of 37. Filled esports is −39.8% CI [−64.3, −8.4]. So item 1 stays closed on its own refutation clause, and the only arm that could reopen it is a *wide-book* restriction (the 1¢ books only fill at the ask — 12-06 book arm).
2. **STANDARD fill adjudication:** **0.0% (day 31)**, 0 of 10,251. Ceiling 6.4% vs the 60% gate; question flow 2 legs/7d. Unchanged.
3. **$100 clip cap:** **0 open $100 legs**, forward clock stalled at 6/40, no entry since 11-27. Dormant — v73/v77 caps bind at $25/$18.
4. **ML objective re-point:** observe report rebuilt 08:16 UTC today — `NOT_ESTABLISHED`, **12,196 settled observations** (3,525 markets; prev 12,056), **0 hits of 15 nominal tests**. No movement.
5. **LIP:** live menu **10,661 → 10,817** programs; **0 above the $0.0131 gate**; max live ceiling **0.010729** unchanged (`KXAAAGASM-26DEC31-3.40`, 24h window, $515 pool — 1.22× below the gate). Measured ledger **0.0000811 $/contract-hour** net of adverse drift over **70,092 counted hours** (604 programs, was 0.0000803) = **161× below the gate**; best measured program ceiling 0.001120 = 11.7× below. **DECISION: CLOSE** stands.

---

## 3. Venue and external scan (change detection only)

- **Polymarket changelog** (read 2026-12-18, newest **Dec 15** — no new entry). **One schedule change**: the `book.hash → ""` change and sequence fields were **moved from Dec 29 to today, Dec 18, 15:00–16:00 UTC**, together with the crypto taker delay 150→100 ms. Checked: **no hash verification anywhere in `src/` or `rust-sidecar/src`** (only a tx-hash log line), so the change is a non-event for us; the delay change is crypto-only and 1 of 117 7d B200 legs is a crypto market. No fee or liquidity-program change.
- **Kalshi changelog** (read 2026-12-18, newest Dec 24 forward entries): Dec 17 batch unchanged from yesterday — **settled/trades/fills lookback 60 → 35 days**, IOC `Text 58`, margin subaccounts, order-group multipliers, limit clamping. **No fee change (maker fee still 0), no incentive-program change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, re-read today): feed 240,695 unique programs (was 240,473), live 10,817, **0 above gate**, measured 161× below. Nothing reopens.
- **Reddit:** still blocked from this host — `www.reddit.com/r/Polymarket/.rss` 404, `old.reddit.com/r/{Polymarket,Kalshi,algotrading}/new/.rss` returns the 200 "Welcome to Reddit" interstitial, `www.reddit.com/r/*/new/.rss` empty. Community change detection unavailable today.
- **arXiv q-fin.TR** (read 2026-12-18): **no new submission since 12-16** (top still `2612.25661`). The fill/adverse-selection items (`2612.12087` competing-risks fill timing; SSRN `6615739` Kalshi adverse selection) are already recorded in the ledger — nothing new to re-read.
- **GitHub** (repos created since 2026-12-15): 15 hits, all shells/noise except **`Pustak-007/queuesim`** (MIT, created 2026-12-18): re-solves Feil & Nendel's optimal prediction-market quoting in a C++ queue/latency/fee engine (taker fee `r·p·(1−p)`, optional maker rebate, three queue assumptions). Its own verdict on one evening of captured books: **quoted at the paper's parameters the policies sit several ticks behind the best prices and hardly trade** — the same fill wall our 9.4–16% reach read hits. A **read-only candidate for item 4's fill model**; no import, no rule. `chen-7824/prediction-calibration` (no licence) is calibration on a closed front — skip.

---

## 4. Ranking

1. **No RuleSet change today.** The filled book has no cell clearing the standing bar (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds): 0 of 5 bands has CI low > 0 and ex-top5 is negative everywhere ex-$100; the only two positive bands span zero (0.40–0.60 +5.3% [−17.8, +28.3]; 0.60–0.80 +2.6% [−11.7, +16.2]). The day's −$16.18 is one dota2 match-night's worth of verdicts on a 464-leg book, not a signal. **Unlock:** any filled band clearing that bar at its own n; a 7-day move larger than ±$40 on the filled book would be the first thing to inspect since 12-16.
2. **Watch item, worsened again: forward flow is concentrating in the worst filled vertical.** BANKROLL_200 7d flow is **62.4% esports** (73 of 117 legs) vs **13.8% over 30d** (91 of 660) — 12-16: 50.0%, 12-17: 55.2%, today 62.4%. Filled esports **n=132** (12-16 bar n≥150 not met) at **−39.8% CI [−64.3, −8.4]**. The esports cut itself is closed (`standard-esports-bleed`, trigger retired) and is not re-proposed. **Unlock:** esports holding ≥40% of 7d B200 flow while filled esports stays CI-negative at n≥150 with ex-top5 < 0 → a priced Lane A inflow gate. **Refuted by:** esports' filled cell turning CI-non-negative, or 7d share falling under 20%.
3. **Item 1 stays closed; its fill-rate figure is now measurable only from 12-11.** The post-cutover 28.4% / 3.29 fills/day is 7 days of one basis and still 2× short of the bar. **Unlock:** a post-12-11-only arm (≥30 days, no basis change) reaching **≥6.7 sell-side fills/day**, or the same reach on a **wide-book** population (the 12-06 conclusion: 1¢ books fill only at the ask). **Refuted by:** the post-cutover rate collapsing back toward the pre-cutover 9.7% as more days arrive.
4. **Item 2's 60% gate stays structurally unreachable** (ceiling 6.4% STANDARD / 29.5% B200 vs 60%; question flow 2 legs/7d). Two inbox asks already pending on that class — do not stack a third.
5. **Carry-forward, no action:** Kalshi's 35-day lookback (live since 12-17) shortens every Kalshi tape study's window daily; already pre-registered. LIP stays closed; `lip-ledger.py` re-reads it automatically.

---

## Reproduction

```
python3 scripts/profit-path-research.py                                  # refreshes data/profit-path.json
python3 scripts/profit-research-20261218.py                              # today's derivations, 9/9 self-checks
python3 scripts/profit-delta-daily.py --hours 24                         # the 8 new verdicts
python3 scripts/profit-maker-arm-read.py --since 2026-11-15              # 16.4% / 1.12 per day
python3 scripts/profit-maker-arm-read.py --since 2026-12-11              # 28.4% / 3.29 per day (post-cutover)
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
```
