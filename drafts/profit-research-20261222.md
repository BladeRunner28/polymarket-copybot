# No change: the approved v81 sub-0.20 clamp prices as a bleed-stop (−$3,048 of exposure, −$843 of loss, band still −11.4%), and the day's 13 verdicts were all dota2

http://192.168.1.10:3013/drafts/profit-research-20261222

**Date:** 2026-12-22 08:11 CST · **RuleSet in force:** v81 (v79 10:06:34Z · v80 11:05:09Z · v81 11:05:27Z, all applied this morning) · **Entry:** 35
**Instruments (committed with this file):** `scripts/profit-path-research.py` (ran 08:14 CST), `scripts/profit-research-20261222.py` (new today, **15/15 self-checks PASS**, label-basis census PASS), `scripts/profit-maker-arm-read.py --since 2026-11-15`, `scripts/lip-ledger.py --fetch` (+ its JSON now carries the live menu), `scripts/cross-venue-tracker-extract.py` / `cross-venue-tracker-read.py` (third snapshot)
**Basis (unchanged):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not notional); pnl = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0`; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; label = `realizedPnl > 0` (PnL label, not market outcome); clock = entry vintage (`openedAt`); CI = market-clustered bootstrap (2,000 draws, seed 7). **One clock fix today:** era stamps now read `RuleSet.createdAt`, not `updatedAt` (v79's apply rewrote v78's `updatedAt` to 10:06:34Z — see §6).

---

## 0. The one paragraph

**No RuleSet change today.** The filled book moved **−$50.07 on 14 legs**: 13 new verdicts, **all 13 dota2**, −$45.08 on $67.59 (−66.7%), plus one late-settled Portugal BTTS leg (−$4.99). Book: **513 legs / $6,788.88 / −$1,012.37 / −14.90% CI [−40.1, +15.7]** (prev 499 / −$962.30 / −14.30%). The day's one new measurement is on the **clamp the user approved at 10:15Z (v81 `c200BandClipCaps` "0.0-0.2:5")**: priced on the fill-confirmed book it is a large **bleed-stop, not an edge** — the sub-0.20 filled cell is 75 legs / $3,422.53 / −$885.59 (**−25.9%** CI [−72.2, +35.4]); at ≤$5 per leg it becomes $374.96 / −$42.66 (**−11.4%** CI [−63.8, +51.4]), i.e. **−$3,047.57 of exposure and +$842.93 of loss removed**, whole filled book −14.9% → **−4.53%** CI [−19.2, +11.2]. Per-dollar the band is still negative and still the book's worst after question — the clamp buys dollars of bleeding, not edge. It also has **no binding leg yet**: 1 leg opened under v81 (11:50Z, px 0.2204, $4.96, filled, −$4.96), 0 sub-0.20 legs.

---

## 1. The measurement

**Filled book: 513 legs / $6,788.88 / −$1,012.37 / −14.90%, CI [−40.1, +15.7]. Prev 499 / −$962.30 / −14.30%. Δ +14 legs, +$72.58 cost, −$50.07.**

- **Δ identity:** **13 new verdicts, −$45.08 on $67.59** (verdicts 12-21 15:41Z → 12-22 13:42Z; 12 of 13 clips $1.12–$4.99, one $20.00) **plus 1 leg settled after its verdict** (por-fam-por BTTS NO, verdict 12-21 10:14, settled 12-21 23:39, −$4.99). −45.08 − 4.99 = −50.07. **By vertical: esports 13, sports 0, question 0, other 0. By lane: BANKROLL_200 13, STANDARD 0. 0 $100-clip legs.**
- **Ex-$100:** 490 / $4,488.88 / −$202.52 / **−4.50%**, CI [−24.7, +18.1]; ex-top1 −10.5% · ex-top3 −17.4% · **ex-top5 −22.1%** · ex-top10 −29.0%.
- **$100 clip:** 23 / $2,300 / **−$809.85 / −35.2%** = **80.0% of the filled loss** (was 84.2% — the denominator moved, not the clip); **0 open**; forward clock **6 settled of 40**; no fill since 11-27.

**Filled by band** (no cell clears the standing bar; nothing changed sign):

- 0.00–0.10: n=24 / $1,099.73 / −72.1% CI [−99.9, −2.9] — 7 of 24 legs are $100-clip; unchanged
- 0.10–0.20: n=51 −4.0% CI [−67.8, +80.1] · 0.20–0.40: n=216 −6.3% CI [−27.8, +16.9] · **0.40–0.60: n=110 −4.2% CI [−25.3, +17.6]** (yesterday n=104, +2.3% — the 6 new legs were negative) · 0.60–0.80: n=112 +2.8% CI [−10.8, +15.7]

**Question vs sports (fill-confirmed; win% vs break-even beside it):**

- **question:** 57 / $1,556.43 / **−$784.39 / −50.4% CI [−73.0, −18.0]**, win 22.8% vs be 50.2% — **unchanged**, no verdict since 12-13
- **sports:** 240 (was 239) / $2,652.23 / +$844.78 / **+31.9% CI [−25.9, +95.9]**, win 45.0% vs be 34.9%, **ex-top3 −18.4%** (tail-carried)
- **esports:** 172 (was 159) / $2,131.18 / **−$865.79 / −40.6% CI [−61.8, −13.5]**, win 36.6% vs be 54.2%, ex-top3 −48.6%
- **other:** 44 / $449.03 / −$206.97 / −46.1% CI [−74.2, −1.8] — a 26-token residue, not a vertical

**Esports by entry month — the closed watch item's re-open condition:** Sep 6 legs +$45.46 · Oct 30 −$171.88 CI [−84.8, +32.1] · Nov 37 **−$623.91 CI [−86.6, −27.5]** · **Dec 99 legs −$115.46, −15.6% CI [−49.8, +23.0], ex-top5 −1.7%**. Dec is CI-neutral, not CI-negative; **n=99, 51 short of the n≥150 re-open bar, and the filled esports inflow is 62 legs/7d = 8.9/day → that bar is ~5.8 days away.** No gate exists to re-open it (yesterday's share-trigger was refuted and the item closed); this is the only esports cell that could justify a new vintage-conditioned pre-registration.

**Fill-adjudication coverage by lane (settled legs):** B200 **1,568 / 3,615 = 43.4%** (prev 1,547/3,594 = 43.0%) · STANDARD **0 / 10,289 = 0.0% — day 35** · attainable ceilings 29.5% / 6.4% (both < 60% gate) · question-class forward flow **1 leg/7d** (B200 **0**, STANDARD 1).

**RuleSet eras (stamp = `createdAt`), filled legs only:** v78 (12-17 13:05 → 12-22 10:06) 113 decided / **53 filled / $309.28 / −$120.41 / −38.9%** · v79 1/1 −$20.00 · v80 0 · v81 1/1 −$4.96. Pooled v78+ **55 filled / $334.24 / −$145.37 / −43.5%**, still short of the 100-leg read.

---

## 2. Progress on the five approved items — deltas only

1. **Maker-vs-taker shadow — flat.** 787 dispatches / 274 tape-analysable / 50 sell-side reach = **18.2%** (1.35 fills/day → 200 legs in 148 d). Post-12-11 cutover **36/129 = 27.9%** (prev 33/117 = 28.2%), **3.11 fills/day → 64 d**; pre-cutover 14/145 = 9.7%. By vertical post-cutover: **esports 36/97, sports 0/24**, other 0/7, question 0/1. Still ~2× short of the 6.7/day bar and still esports-only → Item 1 stays closed on its own refutation clause.
2. **STANDARD fill adjudication: 0.0% (day 35)**, 0 of 10,289. Unchanged.
3. **$100 clip cap:** 0 open, forward clock 6/40, no fill since 11-27. Dormant.
4. **ML objective re-point:** observe rebuilt — **NOT ESTABLISHED**, **12,794 observations / 3,684 markets** (prev 12,700 / 3,660), 12,736 settled, baseline net ROI **−5.828%**, **0 of 15 tests clear zero**.
5. **LIP:** live menu **8,125** programs (prev 7,199); **0 above gate**; max live ceiling **0.010729** (`KXAAAGASM-26DEC31-3.40`, 24h, pool $515, 1.22× below); measured ledger **0.0000814 $/contract-hour** over **86,361 counted hours** (782 programs) = **161× below gate**; best measured program 0.001120. **CLOSE** stands.

**Adjacent (not mine to act on):** the 07:40 review (`drafts/profit-recs-20261222.md`) landed the swarm-counter finding (51/51 live-era "swarm" legs = 1 wallet, −13.97pp outcome excess) and two asks in the approvals inbox — re-key the +25 boost to ≥3 distinct wallets, and pause STANDARD new entries. Neither is acted on here.

---

## 3. v81 priced on the fill-confirmed book (today's new read)

| sub-0.20 filled | legs | cost | PnL | ROI |
|---|---|---|---|---|
| as booked | 75 | $3,422.53 | −$885.59 | −25.9% CI [−72.2, +35.4] |
| at ≤$5/leg (74 legs clamped) | 75 | $374.96 | −$42.66 | −11.4% CI [−63.8, +51.4] |

- Whole filled book after the clamp: **$3,741.31 / −$169.44 / −4.53% CI [−19.2, +11.2]** (from −$1,012.37 / −14.9%). Rescale is `min(5, size)/size` per leg (paper PnL is linear in size); it assumes the fill verdict is unchanged — a smaller clip could change fill probability, so this is an upper bound on the saved loss.
- **Read it as a bleed-stop.** The band's per-dollar rate only goes −25.9% → −11.4% and stays negative; the dollars move because the exposure does. That is the right shape for a band with no demonstrated edge (its CI is not distinguishable from zero and its ex-$100 legs are −23.6% on 17), but it is not evidence of anything: it removes 50.4% of the filled book's cost and 83% of its loss while turning no cell positive.
- **Not yet enforcing on a binding leg.** Reader confirmed (`src/lib/score-trades.ts:1130` → `applyBandClipCaps`, `src/lib/band-size.ts`). 1 leg opened since the 11:05:27Z stamp: 12-22 11:50Z, px 0.2204, **$4.96**, filled, −$4.96 — inside 0.20–0.40, whose $5 cap predates v81 (v76). The **new** 0.0–0.2 clamp has 0 legs. The last sub-0.20 leg before the stamp opened 10:11Z at **$20.00** (px 0.1033) and lost $20 — 54 minutes before v81; that leg is the illustration, not a sample.
- **First binding test:** a sub-0.20 C-200 leg booked ≤$5 that would have been >$5 uncapped.

---

## 4. Venue and external scan (change detection only)

- **Polymarket changelog** (curl 08:15 CST): newest still **Dec 15** (positions `metadata`). **New fact read from the Dec 9 entry: the Dec 29 maintenance window (15:00–16:00 UTC) accepts only MAXIMUM pUSD approvals** — "orders from wallets with a partial allowance will be rejected for insufficient allowance, even if the allowance covers the order." Same entry moved the WS `hash` → `""` change from Dec 29 to **Dec 18**. **Impact on us: none** — the lane is paper (no wallet, no pUSD allowance) and `scripts/record-l2.ts` never reads `hash` (grep: 0 hits). It would matter to any live-wallet rollout of the maker path.
- **Kalshi changelog:** newest forward entry **Jan 7 2027** (margin), then **Dec 24** batch (WS/FIX microsecond timestamps, 409 `order_in_progress`, RFQ detail permissions, REST amendments). **Maker fee still 0, no fee or incentive-program change.**
- **Kalshi LIP** (`lip-ledger.py --fetch`, 14:16Z): 238,337 rows / 236,150 usable, live **8,125**, **0 above gate**. Historic 53,794/236,150 (22.8%) sits in the 15-minute families; **live above-gate families: none**. Nothing reopens.
- **Community:** Reddit still unavailable (`www.reddit.com/r/Polymarket` 404, `old.reddit.com` → login redirect) — **5th day**. HN Algolia, 3 hits: **"Show HN: Read-only CLI to check Polymarket bots before Dec 29 NEX cutoff"** (12-22T13:01Z, `github.com/shumanskiigor59-crypto/polyaudit-nex-preflight`) — claims "NEX Wave 3" on Dec 29 carries the `hash` → `""` change *and* the max-pUSD approval; the venue changelog says the hash change **moved to Dec 18**, so the tool mis-dates that half (read-only, no licence, and transfer fails: we have no wallet to preflight). And **"Show HN: PolyCheck — Polymarket pre-trade fee, slippage, and UMA risk API"** (12-21T19:15Z, `polycheck.1yc.dev`) — a third-party API, no mechanism claim. Neither supports a rule.
- **arXiv q-fin.TR:** newest since yesterday **2612.31948** (12-19) *How Much Do You Earn as a Stock Trader?* — individual equity investors, no prediction-market population, no fill model; **transfer fails, read-only.**
- **GitHub:** 134 repos created since 12-19, none with a licence or stars; nothing with a fill model or a venue mechanism. No licence = read-only.
- **Cross-venue arb, third independent snapshot** (`cobaltferntools/prediction-market-spreads`, 2026-12-22T12:36:27Z, 110 pairs, 23 net>0, 5 >2c): aggregate **$208.60** (prev $276.11, then $154.76). Strictest class `same_criteria_likely`: **15 pairs / $53.24 / max net 0.73c**. Headline 12.15c sits on a **$10.06** Kalshi book → **$1.22** capacity. Three snapshots all < $300 → **arb stays closed on outside measurement.**

---

## 5. Ranking

1. **No RuleSet change today.** v81 ships as a bleed-stop with no binding leg yet; the measurement that would unlock something is **any filled band clearing the standing bar** (n≥50, ex-top5>0, CI low>0 on ≥18/20 seeds) — 0 of 5 do. **Refuted by:** a band clearing the bar.
2. **The nearest unlock is the December esports vintage cell** (n=99, −15.6% CI [−49.8, +23.0], ex-top5 −1.7%) — 51 legs short of its n≥150 re-open bar, **~5.8 days at the current 8.9 filled legs/day**. If it turns CI-negative there, the next item is a *new* vintage-conditioned pre-registration, not yesterday's refuted share-trigger. **Refuted by:** the cell staying CI-non-negative at n≥150.
3. **Item 5 (LIP) stays CLOSED** — 0 of 8,125 live above gate, measured net 161× below. **Unlock:** a live program with ceiling ≥ $0.0131 persisting into the live menu.
4. **Item 1 stays closed** — post-cutover 27.9% / 3.11 fills/day, fills esports-only (36/97 vs sports 0/24). **Unlock:** ≥6.7 sell-side fills/day.
5. **Item 2's 60% gate stays structurally unreachable** (ceiling 6.4% STANDARD / 29.5% B200; question flow 1 leg/7d).
6. **Carry-forward, no action:** $100 clip dormant (6/40, no fill since 11-27); v78+ 100-leg read at 55 filled legs; v81's sub-0.20 clamp untested; Kalshi 35-day lookback shrinking the tape; the two 07:40 asks sit in the approvals inbox.

---

## 6. Instrument notes (Lane B, committed with this file)

- **`scripts/profit-research-20261222.py`** (new) — today's derivations: delta identity incl. late-settled, RuleSet eras on **`createdAt`**, v81 enforcement count, the v81 sub-0.20 counterfactual (per-leg `min(5,size)/size` rescale + market-clustered CI), esports by entry month with the unlock ETA, bands/verticals, coverage, item-1 cutover split, LIP + ML blocks from their JSON. 15/15 self-checks. Read-only (`mode=ro`).
- **`scripts/lip-ledger.py`** — now writes a `live` block (menu / above_gate / max_ceiling / top3) into `data/lip-ledger.json`. It printed the live menu to stdout but never wrote it, so a JSON reader could only quote the **feed-wide** count (53,794 above gate, paid-out history included) and mis-state today's 0-of-8,125 as 53,794-of-236,150. Verified: feed `above_gate`=53,794 and `live.above_gate`=0 now separate fields; CLI output and verdict unchanged. **Revert:** `git revert <this commit>` or `git checkout <prev> -- scripts/lip-ledger.py`.
- **Clock fix (skill note, not code):** `RuleSet.updatedAt` is rewritten on later applies — v78's `updatedAt` now equals v79's `createdAt` (10:06:34Z), which makes a `updatedAt`-keyed era split read 2 legs for v78. Added to `references/ruleset-and-sizing-architecture.md`; today's script keys eras on `createdAt`.
- **`data/cross-venue-tracker-20261222.json`** — third snapshot, written by the existing extractor, 5/5 PASS on the reader.

---

## Reproduction

```
python3 scripts/profit-path-research.py                       # refreshes data/profit-path.json (mode=ro)
python3 scripts/profit-research-20261222.py                   # 15/15 self-checks PASS
python3 scripts/profit-maker-arm-read.py --since 2026-11-15   # 18.2% / 1.35 per day
python3 scripts/lip-ledger.py --fetch | grep -E "live menu|DECISION|net of adverse"
python3 scripts/cross-venue-tracker-extract.py /tmp/cv-20261222.json 20261222 && \
  python3 scripts/cross-venue-tracker-read.py data/cross-venue-tracker-20261222.json
.venv-ml/bin/python scripts/ml-observe-read.py                # NOT ESTABLISHED, 0/15
python3 scripts/label-basis-stdout-census.py                  # PASS
```
