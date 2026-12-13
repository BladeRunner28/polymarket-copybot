# Four vintages, zero positive filled months — and the $100 tier's "profit" is 110% rows nobody adjudicated

**http://192.168.1.10:3013/drafts/profit-research-20261213**

**Date:** 2026-12-13 08:10 CST · **RuleSet:** v77 (applied 07:06:42 today) · **New instrument:**
`scripts/profit-clip100-vintage.py` (committed with this file)
Basis (identical to `scripts/profit-path-research.py`, so the two reconcile): cost =
`simulatedPositionSize` (**dollars at risk**), pnl = `realizedPnl` where `status IN
('closed','resolved')` (TR-15 OR), `isDemo=0`, dedupe = first leg per (bot, wallet, market,
outcome), clock = **entry vintage** (`openedAt`), CI = market-clustered bootstrap (2,000 draws,
markets resampled, seed 7). Settled deduped legs: 6,623.

---

## 0. The finding

**The filled book has not had one positive entry month.** Split the same 416 provable legs by entry
vintage and the sign is non-positive in all four:

```
2026-09   filled   35 legs   $  266   -$ 64.44   -24.3%
2026-10   filled  145 legs   $1,560   +$  1.33    +0.1%
2026-11   filled  181 legs   $3,646   -$616.73   -16.9%
2026-12   filled   55 legs   $  764   -$234.11   -30.7%
```

That is a stronger statement than the aggregate `-14.7% CI [-41.3,+19.0]`, because the aggregate
can always be blamed on an underpowered tail. Four independent month-cohorts, none positive, best
month +0.1%, is a *sign-consistency* result. **Every month's headline profit is in the rows that were
never adjudicated:**

```
clip        booked PnL    of which NULL-fill rows
<$18         +$2,465.73    +$2,121.90   (86.1%)
$18-39       +$1,807.23      +$597.88   (33.1%)
$100         +$2,641.09    +$2,905.24   (110.0%)
```

The $100 tier's all-time +$2,641 is **more than entirely** unadjudicated: 24 NULL legs book
+$2,905.24, 49 unfilled book +$545.70, and the 23 legs with a fill verdict book **−$809.85
(−35.2%)**. Its only provable non-negative month is October (+$50.67 on 6 legs, CI [−100.0,+212.5]).

---

## 1. Measurement deltas vs 12-12 (same instrument, same basis)

| figure | 12-12 | today | delta |
|---|---|---|---|
| filled ALL | 410 / −13.6% CI[−40.3,+21.1] | **416 / −14.7% CI[−41.3,+19.0]** | +6 legs, −$78.9 |
| filled ex-$100 | 387 / −0.7% CI[−22.4,+23.4] | **393 / −2.6% CI[−25.1,+22.4]** | −1.9pp |
| $100 tier (filled) | 23 / −$809.85 | 23 / −$809.85 / **88.6% of filled loss** | share 97.0→88.6% |
| question (filled) | 56 / −50.2% CI[−73.1,−18.5] | same | 0 |
| esports (filled) | 86 / −47.1% | **90 / −48.2% CI[−70.4,−15.2]** | +4 legs |
| sports (filled) | 229 / +34.3% ex-top3 −19.0% | **231 / +32.8% CI[−25.5,+98.5] ex-top3 −20.0%** | +2 legs |
| C-200 adjudicated | 1,360/3,407 (39.9%) | **1,393/3,440 (40.5%)** | +33 stamped |
| STANDARD adjudicated | 0/10,224 | **0/10,236 — day 26** | 0 |

**Which basis moved:** nothing but the population. `filled_all` cost $6,235.28 / pnl −$913.90 (the
clip-vintage script reconciles it month by month to −$913.95 — a one-cent rounding difference, no
basis change). The $100 share fell 97.0→88.6% *because the other legs got worse*, not because the
tier improved: −$25.24 → −$104.05 on ex-$100.

**The one positive provable cell, stated at its real size:** 0.40–0.60 filled is +19.1% (n=77, CI
[−1.3,+40.3], ex-top3 +13.6%) — on **$98.08 of cost, i.e. +$19.28**. 0.60–0.80 adds +$41.02 on
$806. Total provable profit across every cell that survives ex-top-N: **~$60 against −$810 of
provable $100-tier loss.** That is the honest answer to "where is the money": at the clips we
actually size, nowhere.

## 2. The approved path, deltas only

1. **Maker-vs-taker shadow** — 7-day print-through, 116 legs / 113 tape-analysable: a print at or
   below (intent − $0.02) within **1h on 19/113 (17%)**, our own L2 min-best-ask at/below the level
   within 1h on **21/116 (18%)**, against the pre-registered archive bars of 74.3% / 81.1%. Adverse
   drift on the reached legs −2.71c (n=15) vs +0.28c (n=84) on the rest. **The item's own refutation
   clause is now docketed:** at ~18% reach and ~116 intents/week the shadow arm produces ~21
   fills/week ≈ 90 by the 30-day clock (≈2026-01-05) against the 200 legs it needs. No change.
2. **STANDARD fill adjudication** — stamp artifact now **502 union legs** (488 on 12-11, +14), 1,138
   snapshot rows; `PaperTrade.fillStatus` still **0 of 10,236**. The union refutation reads
   `fired=false`: mean(mid − booked) = **−1.25c over 502 legs**, 54.6% inside the ±0.3c band — i.e.
   the booked price sits materially off the mid, so "book at mid" is not the free fix. Day 26 at 0%.
3. **$100 clip cap** — **no $100 leg has opened since 2026-12-02** (the 2 December entries are
   unfilled, $0). v73's $5 cap on 0.20–0.40 and v77's 0.20 floor removed the only producer of the
   tier. Since v77 (07:06) C-200 has opened **1 leg: 0.40–0.60 at $2.25** — the band re-admitted
   today is getting the lane's *smallest* clip, not its largest. Forward refutation sample unchanged
   at 6 filled of 40.
4. **ML objective re-point** — no artifact moved today (phase-ml1 still In Progress). See §4 for the
   one external input that constrains the design.
5. **LIP** — live menu **6,723** programs (9,365 on 12-12), **0 above the $0.0131 gate**; max live
   ceiling **0.010729** = `KXAAAGASM-26DEC31-3.40`, a 24h window with a **$515 pool** — 82% of the
   gate, and even a 100% share pays $515 once. Decision unchanged: CLOSE.

## 3. Venue change detection (all read today)

- **Polymarket changelog** — newest entry still **Dec 11** (`/prices-history` → 410). Nothing new
  since yesterday's read. Forward items, already in our code: NEX sequencing goes live **Dec 14**;
  crypto taker delay 150→100 ms **Dec 18**; order-book `hash` becomes `""` **Dec 29**.
  *Verified no-impact:* `grep` finds no consumer of the market-channel `book.hash` in `src/` or
  `rust-sidecar/src/`, and `/prices-history` was already migrated to Data API `v2/prices-history`.
  (https://docs.polymarket.com/changelog.md, read 2026-12-13)
- **Kalshi changelog** — newest entries still **Dec 17** (margin subaccounts, `strike_period`,
  deprecation flags). **No fee, rebate or incentive change.** (https://docs.kalshi.com/changelog.md,
  read 2026-12-13)
- **Kalshi `incentive_programs` feed** — re-fetched, not assumed: 200k-row cap on `status=all`,
  active 5,606 + upcoming 1,117 exhausted, **0 of 6,723 above gate**. (read 2026-12-13 via
  `scripts/lip-ledger.py --fetch`)
- **Community** — Reddit still unavailable from this host (`www.reddit.com/r/Polymarket/.rss` → 404,
  `old.reddit.com/r/Kalshi/.rss` → login wall), so no r/Polymarket or r/Kalshi read today. HN is the
  substitute and its newest Polymarket item is still **2026-12-10** (ProbPing, already reviewed).
  Nothing new to transfer-review. (https://hn.algolia.com/api/v1/search_by_date?query=polymarket)
- **GitHub** — a `polymarket maker` repo search sorted by recency returns only spam/zero-star
  scaffolds; nothing readable. No new licence-bearing tooling. (api.github.com, read 2026-12-13)
- **arXiv q-fin.TR** — 25 newest listings. One is directly on item 4's objective:
  *"Adverse Selection and Fill Timing in Limit Orders: A Dynamic Competing-Risks Framework"*
  (2612.12087, submitted 2026-12-07). Its transferable structural claim: joint fill/toxicity models
  improve fill discrimination broadly, but **toxicity detection is horizon-dependent — gains are
  large at short markout horizons and vanish where a long horizon meets a scarce toxic class.**
  Transfer review **fails on population** (the abstract names no venue; it is a passive-order
  backtest, not prediction markets) so this is a design constraint, not an import.
  (https://arxiv.org/abs/2612.12087)
- Also read, rejected: *Bounds on Trading Exposure in Event Contracts* (2612.10349) — argues event-
  contract exposure should be limited in dollars at risk rather than contract count (we already cap
  in dollars at risk); *The Pairing Bias* (2611.41622) — on-chain AMM token pairing, wrong
  population; *puAMM* (2611.41626) — a market-design paper, no executable edge for us.

## 4. Ranking

### R1 — Close item 3: the $100 tier needs no cap, it needs a card that says done (Lane A close-out)

- **Hypothesis.** The $100 tier's measured loss is a closed population: its "profit" is unadjudicated
  rows and it has produced no new legs in 11 days.
- **Measurement.** 96 deduped settled $100 legs: 23 filled (−35.2%), 49 unfilled (+11.1%), 24 NULL
  (+$2,905.24 = 110% of booked). Last $100 open: 2026-12-02. Forward sample 6/40 filled, all −$600.
- **Decision rule.** Retire `$100 clip cap` as satisfied-by-band-caps if a lane-wide $25 cap would
  bind on ≤1 leg/week — it would cap the 0.40–0.60 band we re-admitted this morning, whose only new
  leg is $2.25.
- **Refuted by:** any $100 leg opening under v77 (it would mean a sizing path we have not capped), or
  the forward 40-leg sample landing ≥ the sub-$40 tiers.
- **Before/after:** rules unchanged; one backlog card closed. Zero PnL effect today.

### R2 — STANDARD reachable basis is still the only unlock, and the prior just got worse (Lane A, already carded as REC 2 at 07:40)

- **Hypothesis.** STANDARD's +2.60% per-bet edge [−2.26,+7.93] is a half-spread the lane books as
  edge; a 24h reachability test prices it.
- **Measurement.** `profit-fill-tape.py --since=2026-10-29` restricted to STANDARD, joined to
  `realizedPnl`, market-clustered CI (264 legs in scope, +5/day).
- **Decision rule.** At n≥300: ROI ≥ +5% CI excluding 0 → propose a STANDARD clip increase; ROI ≤ 0 →
  void unreachable STANDARD legs from every published figure and from the ladder.
- **Refuted by:** a reachable ROI within ±2pp of +2.60% (fills do not matter to this lane).
- **Why it stays #1 today:** the same vintage split that damns C-200 will apply to STANDARD, and
  STANDARD holds 98% of the open book ($3,209 of $3,264). Nothing else on the board changes a
  dollar of risk.

### R3 — Price item 4's objective before building it: the toxic-class base rate by markout horizon (Lane A design)

- **Hypothesis.** A fill/adverse-selection model is trainable on our tape only if toxic fills are
  frequent at the horizon we would mark out at. 2612.12087 says toxicity gains vanish when a long
  horizon meets a scarce toxic class — our 416 filled legs are a scarce class by construction.
- **Measurement.** On the 416 fill-confirmed legs, the share whose mid moves adversely by >2c within
  5m / 15m / 60m (existing L2 corpus + v2 tape), by band. Cheap, read-only, ~1h.
- **Decision rule.** If toxic-fill base rate at ≤15m is <5%, retire item 4 (no model can be fitted at
  that event count) rather than re-point it; if ≥15%, build the competing-risks arm with a 15m
  markout, not 60m.
- **Refuted by:** a base rate that is flat across horizons — that would mean the markout choice is
  irrelevant and the paper's structural claim does not transfer.

**No fourth recommendation.** Explicitly not recommended today: any band or gate change (v77 is one
hour old and has 1 leg of evidence), a lane-wide $25 clip cap (§R1 refutes it), the ×2 on 0.6–0.80
(sign contested on population choice, unchanged), lifting the STANDARD 0.4–0.6 skip, and any LIP
work (0 of 6,723, max pool $515).

---

## Reproduction

```
python3 scripts/profit-path-research.py          # 416 filled legs, CIs, coverage, verticals
python3 scripts/profit-clip100-vintage.py        # vintage x fill-class, NULL share by clip
python3 scripts/c200-printthrough.py --since-ms $(date -u -v-7d +%s)000   # item 1, 7d
python3 scripts/lip-ledger.py --fetch && python3 scripts/lip-ledger.py    # item 5
```
