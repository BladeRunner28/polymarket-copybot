# The esports watch item fired and its own priced gate is refuted: the −$820 esports loss is an Oct–Nov vintage, the December flow the trigger fires on is −10.5% CI [−49.8, +35.9]

http://192.168.1.10:3013/drafts/profit-research-20261221

**Date:** 2026-12-21 08:10 CST · **RuleSet in force:** v78 (applied 2026-12-17 13:05 UTC) · **Entry:** 34
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:12 CST), `scripts/profit-research-20261221.py` (new today, 10/10 self-checks PASS), `scripts/profit-esports-gate-20261221.py` (new today, 6/6 PASS), `scripts/profit-maker-arm-read.py --since 2026-11-15`, `scripts/lip-ledger.py --fetch`, `scripts/cross-venue-tracker-extract.py` + `cross-venue-tracker-read.py` (new extract today, 5/5 PASS on both days)
**Basis (unchanged from 2026-12-20):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; label = `realizedPnl > 0` (PnL label, not market outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). No definition changed today.

---

## 0. The one paragraph

The **watch item unlocked on all four pre-registered conditions** (filled esports n=159 ≥ 150, CI [−61.1, −10.4] excluding zero, ex-top5 −20.5% < 0, B200 7d esports share **56.5%** ≥ 40%) and the gate it unlocks was priced the same day — and **the gate is refuted by its own pricing**. As written (skip esports legs on any UTC day whose trailing-7d B200 esports share ≥ 40%) it blocks **233 legs started / 50 filled at +$41.36**, moving the filled book from −14.3% to **−15.7%**, improving the CI low on **0 of 20 seeds**. The reason is a vintage split nobody had cut before: the esports filled cell's −$820.71 lives in **Oct+Nov (67 legs, −$795.79, −58.3% CI [−80.3, −27.7])**; **December esports is 86 legs, −$70.38, −10.5% CI [−49.8, +35.9]** — the burst the trigger fires on is the one esports vintage that isn't distinguishable from zero. No rule ships; the watch item closes.

---

## 1. The measurement

**Filled book: 499 legs / $6,716.30 / −$962.30 / −14.30%, CI [−39.9, +17.6]. Prev 484 / −$914.18 / −13.80%. Delta +15 legs, −$48.12.**

- **Δ identity:** **11 new verdicts, −$40.39 on $82.18** (10 esports + 1 NBA; clips $2.48–$20.00; verdicts 12-20 15:17Z → 12-21 12:57Z) **plus 4 legs settled after their verdict** (dota2 + 3 Greek/Hungarian football, −$7.73 on $19.92). −40.39 − 7.73 = −48.12. **0 $100-clip legs in the delta.**
- **Ex-$100:** 476 / $4,416.30 / −$152.45 / **−3.50%**, CI [−24.2, +20.5]; ex-top1 −9.6% · ex-top3 −16.6% · **ex-top5 −21.3%** · ex-top10 −28.3%. (Prev −2.4%: the ex-$100 book is drifting, not the clip.)
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **84.2% of the filled loss**; **0 open**; forward clock **6 filled settled of 40**; no fill since 11-27.

**Filled by band (no cell clears the standing bar; nothing changed in sign):**

- 0.00–0.10: n=24 / $1,099.73 / −72.1% CI [−99.9, −2.9] — 7 of its 24 legs are $100-clip (64% of cost); ex-$100 17 legs −23.6%; **11/20 seeds** (unchanged from yesterday)
- 0.10–0.20: n=50 −3.1% CI [−64.7, +79.4] · 0.20–0.40: n=209 −5.7% CI [−26.4, +17.6] · 0.40–0.60: n=104 **+2.3%** CI [−19.4, +25.3] (yesterday +6.4% on 100; the 4 new legs were negative) · 0.60–0.80: n=112 +2.8% CI [−10.8, +15.7]

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 legs / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged** (no verdict since 12-13)
- **sports:** 239 (was 238) / $2,647.24 / +$849.77 / **+32.1% CI [−25.1, +93.8]**, win 45.2% vs be 35.0%, **ex-top3 −18.2%** (tail-carried)
- **esports:** 159 (was 148) / $2,063.59 / **−$820.71 / −39.8% CI [−61.1, −10.4]**, win 38.4% vs be 55.6%, ex-top3 −48.0%, ex-top5 −20.5% — 158 of 159 legs are dota2, 149 distinct markets
- **other:** 44 (was 41) / $449.03 / −$206.97 / **−46.1% CI [−74.2, −1.8]** — *its CI now excludes zero, and it is not a vertical:* it is a 26-token residue (cwbb 9 legs −53.6%, one $100 bkcba clip at −$100, gre1/hun/fr2/ja2/dehl minor leagues). Do not read it as a finding.

**Fill-adjudication coverage by lane (settled legs):** B200 **1,547 / 3,594 = 43.0%** (prev 1,515/3,562 = 42.5%) · STANDARD **0 / 10,287 = 0.0% — day 34** · attainable ceiling B200 29.5%, STANDARD 6.4% (both < 60% gate) · question-class forward flow **1 leg/7d** (B200 **0**, STANDARD 1).

**v78 era (entry vintage ≥ 2026-12-17 13:05:28Z), fill-confirmed: 41 legs / $261.66 / −$95.30 / −36.4%** — 5 clips ≥ $10 carry **−$99.85** against 36 clips < $10 at **+$4.55**. Still no 100-leg read.

---

## 2. The watch item fired → priced → refuted (today's work)

Pre-registration (12-16, carried daily since): *"esports holding ≥40% of 7d B200 flow while the filled esports cell stays CI-negative at n≥150 with ex-top5 < 0 → a priced Lane A inflow gate. Refuted by: the filled esports cell turning CI-non-negative, or esports' 7d share falling back under 20%."*

**All four fired:** n=159 · CI [−61.1, −10.4] · ex-top5 −20.5% · 7d share 56.5% (artifact, rolling 7d: 74 of 131 legs; UTC-day bucket in the gate sim: 79 of 135 = 58.5% — the two differ only by window shape, both ≥40%).

**The rule as written, priced over 127 flow days (2026-07-22 → 12-21, B200 legs all statuses, entry vintage):** for each UTC day, if trailing-7d esports share ≥ T, skip every esports leg opened that day.

| T | bound days | legs blocked | filled blocked | filled book after | delta |
|---|---|---|---|---|---|
| 30% | 22 | 262 | 50 / +$41.36 | −15.7% CI [−41.2, +16.8] | −1.4pp |
| **40%** | **19** | **233** | **50 / +$41.36** | **−15.7% CI [−41.2, +16.8]** | **−1.4pp** |
| 50% | 16 | 224 | 43 / −$85.88 | −13.6% CI [−40.3, +20.2] | +0.7pp |

- At its own trigger (40%) the gate blocks **50 filled legs that made +$41.36**; the filled book worsens and the after-book CI low improves on **0 of 20 seeds**. T=50% "helping" is post-hoc threshold selection on 43 legs — not a rule.
- **Why: the vintage split.** Filled esports by entry month: Sep 6 legs +$45.46 · Oct 30 legs **−$171.88 (CI [−85.6, +27.5])** · Nov 37 legs **−$623.91 (CI [−85.5, −28.8])** · **Dec 86 legs −$70.38, −10.5% CI [−49.8, +35.9]**. Oct+Nov pooled: 67 legs, −$795.79, −58.3% CI [−80.3, −27.7]. The blocked filled set is 49 December legs (+$6.49) + 1 November leg (+$34.87) — **the trigger fires on the December burst, which is the one vintage that is not the loss**.
- **What it costs to hold the trigger open:** the gate binds on 19 days (2026-08-10, 11-19, 11-20, and 12-15 → 12-21 continuously); it would remove **11.3 esports legs/day** of current flow (79 of 135 over 7d) — 58.5% of B200 legs — to avoid a December cohort whose CI spans zero.
- **Hypothesis (now tested and rejected):** *"esports inflow concentration causes the filled esports loss."* **Measurement:** above. **Decision rule (pre-registered by the unlock):** gate ships only if the after-book improves with CI low improving on ≥18/20 seeds. **Refuted by:** 0/20 seeds, delta −1.4pp. **Verdict: no gate; watch item CLOSED** rather than carried. A re-open needs a *new* condition (the December-vintage esports cell itself CI-negative at n≥150), not the share trigger.

---

## 3. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — flat.** 767 dispatches / 262 tape-analysable / 47 sell-side reach = **17.9%** (1.31 fills/day → 200 legs in 153 days). Post-12-11 cutover **33/117 = 28.2%** (yesterday 29/104 = 27.9%), **3.12 fills/day → 64 days**; pre-cutover 14/145 = 9.7%. By vertical post-cutover: esports 33/88, sports **0/21**, other 0/7, question 0/1. Still ~2× short of the 6.7/day bar and still esports-only. Item 1 stays closed on its own refutation clause.
2. **STANDARD fill adjudication: 0.0% (day 34)**, 0 of 10,287; ceiling 6.4% vs 60% gate; question flow 1 leg/7d. Unchanged.
3. **$100 clip cap:** 0 open, forward clock 6/40, no fill since 11-27. Dormant.
4. **ML objective re-point:** observe report rebuilt — **NOT ESTABLISHED**, **12,700 settled observations / 3,660 markets** (prev 12,574 / 3,635), 12,636 venue-settled, baseline net ROI **−5.763%**, **0 of 15 tests clear zero**.
5. **LIP:** live menu **7,199** programs (prev 7,401); **0 above gate**; max live ceiling **0.010729** (`KXAAAGASM-26DEC31-3.40`, 1.22× below); measured ledger **0.0000813 $/contract-hour** net of adverse drift over **82,381 counted hours** (615 programs; prev 0.0000834 / 78,229) = **161× below gate**; best measured program 0.001120 (11.7× below). **CLOSE** stands.

**Adjacent (not one of the five):** the 07:40 review (`drafts/profit-recs-20261221.md`) reported the **v77 0.40–0.60 relax failed its pre-registered stop** (n=27, −14.7%) and raised a band-only revert ask (`c200SkipBandRange` → "0.4-0.6", leaving the 0.20 main-path floor). RuleSet in force is still **v78**; no version spent today. I did not act on it — it is the inbox's, and one pending ask already exists.

---

## 4. Venue and external scan (change detection only)

- **Polymarket changelog** (curl 08:15 CST): newest entry still **Dec 15** (positions `metadata`). Dec 11 `/prices-history` 410, Dec 9 fee-field deprecation + Holding Rewards 5% (Dec 9) already read. **No fee or liquidity-program change.**
- **Kalshi changelog:** newest **Dec 24** forward entries (409 `order_in_progress`, RFQ access, REST/FIX amendments); Dec 17 batch unchanged (60→35d lookback, IOC Text 58, margin subaccounts). **Maker fee still 0, no incentive-program change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, 14:16Z): 237,327 rows / 235,142 usable, live **7,199**, **0 above gate**. Historic static ceiling 54,485/235,142 (23.2%) sits in the 15-minute families (`KXCRYPTOLEAD15M`, `KXTEMPMIAH`, …); **live above-gate families: none**. Nothing reopens.
- **Reddit:** still blocked — `www.reddit.com/r/{Polymarket,Kalshi}/new/.rss` → 403, `old.reddit.com` → 403; PullPush responds but the archive is still stale (~Oct 2026 posts at top). **Community change detection unavailable (4th day).** HN Algolia: one new chatter thread today ("Ask HN: What's the craziest thing you've seen on Polymarket?", 12-21 12:47Z), plus a 12-19 news story on an acquittal in the Polymarket insider-trading case — **no venue-mechanism claim**.
- **arXiv q-fin.TR:** two new submissions since the last read, both 12-18: **2612.31148** *Beyond DeepLOB: Novel Deep Learning Architectures for Mid-Price Prediction of Limit Order Book* (equity LOB, no prediction-market population, no fill model) and **2612.30973** *A Kyle-Back mean-field model with a large population of insiders* (theory). **Transfer fails on population for both; read-only, no import.**
- **GitHub** (created since 12-19): `total_count 0` — no new repos since the 12-19 tracker.
- **Cross-venue tracker, second independent snapshot** (`cobaltferntools/prediction-market-spreads`, 2026-12-21T12:40:26Z, 133 pairs, 23 net-positive, 6 > 2c): aggregate on-the-table capacity **$276.11** (yesterday $154.76 at 12:23Z) — but **$205.18 of it is 6 `thresholdMismatch` pairs**, led by `7881967-KXRT-AVE-40` at **89.77c net / $113.07** which is *"at least 40"* (Polymarket, inclusive) vs *"Above 40"* (Kalshi, strict) — a rules mismatch that has persisted 6 snapshots (30h) precisely because it is not the same event. The tracker's strictest class, `same_criteria_likely`: **14 pairs / $70.82 / max net 2.52c**. Two snapshots a day apart both < $300 total and all > 2c edges in non-matching classes → **cross-venue arb stays closed on outside measurement.**

---

## 5. Ranking

1. **No RuleSet change today; the esports watch item CLOSES with a priced refutation.** The gate's own trigger (40% share) blocks 50 filled legs at +$41.36 and worsens the filled book to −15.7% (0/20 seeds improve). **Unlock:** the December-vintage esports filled cell itself CI-negative at n≥150 with ex-top5 < 0 (now 86 legs, −10.5% CI [−49.8, +35.9]) → a *vintage-conditioned* gate, which is a new pre-registration, not this one. **Refuted by:** that cell staying CI-non-negative.
2. **No filled band clears the standing bar** (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds): 0 of 5 bands has CI low > 0; the only CI-negative cells are 0.00–0.10 (11/20 seeds, $100-tier) and the "other" residue. **Unlock:** any filled band clearing the bar at its own n.
3. **Item 5 (LIP) stays CLOSED** — 0 of 7,199 live above gate, measured net 161× below. **Unlock:** a live program with ceiling ≥ $0.0131 persisting into the live menu (the 15-minute families returning).
4. **Item 1 stays closed** — post-cutover 28.2% / 3.12 fills/day, 2× short of the bar, fills esports-only (33/88 vs sports 0/21). **Unlock:** a post-12-11-only arm reaching ≥6.7 sell-side fills/day, or the same reach on a wide-book population.
5. **Item 2's 60% gate stays structurally unreachable** (ceiling 6.4% STANDARD / 29.5% B200; question flow 1 leg/7d; B200 question flow 0/7d).
6. **Carry-forward, no action:** $100 clip dormant (6/40 forward clock, no fill since 11-27); v78 100-leg bar accruing (41 filled legs); Kalshi 35-day lookback shortens tape studies daily (pre-registered); v77 band-only revert ask sits in the inbox.

---

## 6. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-esports-gate-20261221.py`** (new) — prices a share-triggered inflow gate by UTC-day buckets on entry vintage: before/after filled book, blocked filled legs by month, esports filled cell by month, 20-seed robustness, 6 self-checks. Read-only, `mode=ro`.
- **`scripts/profit-research-20261221.py`** (new) — today's derivations (delta identity incl. late-settled, v78 era, bands, verticals with market-clustered CIs, the esports watch-item block, coverage, forward flow, item-1 cutover split), 10/10 self-checks.
- **`scripts/cross-venue-tracker-extract.py`** (new) + `data/cross-venue-tracker-20261221.json` — normalises the raw tracker JSON (key is `crossVenuePairs`) into the shape `cross-venue-tracker-read.py` reads, so the daily snapshot is a diff rather than a hand conversion. `cross-venue-tracker-read.py` gained a capacity split by resolution-match class and `threshold_mismatch` (read-only; existing lines unchanged; both days 5/5 PASS).
- **`scripts/profit-path-research.py`** — unchanged, re-ran clean.

---

## Reproduction

```
python3 scripts/profit-path-research.py                       # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261221.py                   # 10/10 self-checks PASS
python3 scripts/profit-esports-gate-20261221.py               # 6/6 PASS; T=40% gate refuted
python3 scripts/profit-maker-arm-read.py --since 2026-11-15   # 17.9% / 1.31 per day
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
python3 scripts/cross-venue-tracker-extract.py <raw data.json> 20261221 && python3 scripts/cross-venue-tracker-read.py data/cross-venue-tracker-20261221.json
.venv-ml/bin/python scripts/ml-observe-read.py                # NOT ESTABLISHED, 0/15
```
