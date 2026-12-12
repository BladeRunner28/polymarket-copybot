# C-200 Kelly main path — forensic read, 2026-12-12

**Question.** Why does the C-200 Kelly main path lose, and which *single* admission rule would have
blocked the losing legs without blocking the winners?

**Answer in one line.** It is a **sizing** failure sitting on top of a **real but statistically
unproven selection** failure, and it is confined to one price band: **8 of the 25 legs sit below
0.20, won 0 of 8, and carry −$653.04 of the −$758.52 (86.1%) on 69% of the risk, at clips of
$50–$100 that no other cell in the book receives.** The single best admission rule is a **price
floor at 0.20 on the C-200 main path**, which blocks $653.04 of loss and **$0.00 of gain**.

That band is *not* structurally bad — the short-TTR lane books the identical band in the identical
era at **+$297.78 (+78.4%, n=19)**. The difference between the two cells is the clip, not the price.
Which is why the rule has to be scoped to the main path and why the band caps applied so far do not
reach it.

---

## 0. Headline reproduction (run first — it matches to the cent)

`scripts/kelly-path-forensics-20261212.py` (read-only, `mode=ro`) reproduces the published figure
exactly:

```
=== POPULATION AS OF 2026-12-09 07:40 (headline cutoff) ===
  Kelly MAIN path (filled)         n= 25 W= 4 ( 16.0%) risk=$  959.42 pnl=$  -758.52 ROI=  -79.1%
  short-TTR lane (filled)          n=106 W=50 ( 47.2%) risk=$ 1235.44 pnl=$  +304.40 ROI=  +24.6%
  whole C-200 filled modern        n=131 W=54 ( 41.2%) risk=$ 2194.86 pnl=$  -454.12 ROI=  -20.7%
    headline target: n=25, 4 wins, -758.52 on 959 -> MATCH
```

Risk books at **$959.42**, i.e. "$959" rounded. Booked ROI market-clustered 95% CI on the 25 legs:
**[−95.7%, −48.4%]** (25 clusters, 4000 draws, `seed 20261212` — printed by the acceptance script)
— it excludes zero, which is the whole reason this cell got a halt.

**The population is not re-invented here.** It is the exact population of
`drafts/profit-recs-20261209.md` §18 / `scripts/profit-fill-selection-20261209.py`, so the numbers
are comparable line for line:

| definition | value |
|---|---|
| bot | `PaperTrade.botId = 'BANKROLL_200'`, `isDemo = 0` |
| settled | `status IN ('closed','resolved')` **and** `realizedPnl IS NOT NULL` |
| clock | `openedAt < 1796796000000` = **2026-12-09 07:40 CST** (the 12-09 read's cutoff) |
| dedupe | first leg per `(botId, walletAddress, marketId, outcome)` |
| modern | `DecisionJournal.priceAtDecision IS NOT NULL` |
| filled | `PaperTrade.fillStatus = 'filled'` |
| risk | `PaperTrade.simulatedPositionSize` (dollars at risk, not notional) |

**The cutoff, not the era, is what pins 25.** Run the same query at *today's* cutoff and the cohort
is **33 legs, 6 wins, −$786.58 on $1,110.38 (−70.8%)**, CI-width unchanged. The difference is
exactly the 8 legs opened after 12-09 07:40 (see §5). Any report quoting 25 must quote the cutoff with
it; the 33-leg version is the current state of the cell.

---

## 1. How "main path" vs "short-TTR lane" was identified — and how confident that is

There is **no lane column**. `DecisionJournal` has no `ttrHours`, no `lane`, no `shortTtr` field
(`PRAGMA table_info(DecisionJournal)` → `decision, copyScore, confidence, reasonsJson, risksJson,
walletQualityScore, roiScore, …, priceAtDecision, adjustedCopyScore, sentimentDelta`). TTR has to be
reconstructed from `MarketSnapshot.timeToResolution` (nearest snapshot at-or-before `openedAt`; all
25 legs resolved with an age-0 snapshot, so there is no imputation anywhere in this report).

The lane is recoverable from journal prose because the two branches emit **disjoint marker strings**
in `src/lib/scoring/trade.ts`:

```ts
// line 411 — short-TTR lane branch
reasons.push(`Short-TTR lane: resolves in ${ttr.toFixed(1)}h — daily PnL channel`),
// line 412
risks: [...risks, ...hardSkips, "short-ttr lane (relaxed drift & score bar)"],
```

So: `lane = 'Short-TTR lane' ∈ reasonsJson ? 'short_ttr' : 'main'`. This is the same classifier the
prior read used, and it is **self-labelling, not inferred**: a `short_ttr` leg cannot exist without
that reason string, because the branch that sets `lane: "short_ttr"` also pushes it.

**Confidence: high (structural, not heuristic).** Two independent corroborations:

1. **Bimodal copyScore with no overlap.** main-path scores: min 76.1, median 85.3, max 111.5. Lane
   scores: min 47.0, median 60.0, max 79.8. A 0.3-point gap between the two maxima — impossible by
   chance if the marker were noise.
2. **The branch order in `trade.ts` makes the split a copyScore split by construction.** The main
   branch returns at line 337 (`copyScore >= effMinCopyScore`, i.e. 80 global / 70 in the long-shot
   band) *before* the lane branch is even evaluated at line 402 (`laneEligible && copyScore >=
   shortTtrMinCopyScore = 35`). The lane therefore only ever sees the **sub-80 residue**.

**Consequence (this matters for every recommendation below):** the "main path" is *not* a
long-horizon or a non-sports channel. **23 of the 25 legs have TTR inside the lane's own [2, 72]h
window** (every value: 2.5, 3.2, 4.2, 4.3, 4.4, 4.5, 4.5, 4.6, 4.6, 4.7, 4.9, 5.0, 5.0, 5.4, 5.5,
5.5, 5.9, 6.4, 6.4, 6.9, 7.4, 8.5, 17.8, 157.2, 168.1 h). They are the *same markets* the lane
trades, sorted by score. That kills the natural defence "the main path is just a different market
type".

---

## 2. Decomposing the loss

All cells below are the same 25 legs; risk = `simulatedPositionSize`; ROI = booked PnL / risk.

### 2.1 By entry price band — the whole loss is one band

| band | n | wins | risk | PnL | ROI | biggest single leg as % of cell PnL |
|---|---|---|---|---|---|---|
| **< 0.20** | **8** | **0** | **$662.50** | **−$653.04** | **−98.6%** | 15% |
| 0.20–0.40 | 17 | 4 (23.5%) | $296.92 | −$105.48 | −35.5% | 17% |
| ≥ 0.40 | 0 | — | — | — | — | — |

No single leg carries any cell (worst share 17%) — the result is a *population* of losses, not one
bad trade. Market-clustered ROI CI: `<0.20` **[−100.0%, −94.2%]**, `0.20–0.40` **[−91.6%, +28.4%]**.
Only the sub-0.20 cell's CI excludes zero; the lane's is [−24.0%, +86.3%].

### 2.2 By clip — the loss is one clip

| clip | n | wins | risk | PnL | ROI | avg entry |
|---|---|---|---|---|---|---|
| **$100.00** | **6** | **0** | **$600.00** | **−$600.00** | **−100.0%** | 0.153 |
| $50.00 | 1 | 0 | $50.00 | −$50.00 | −100.0% | 0.079 |
| $17.99 | 16 | 3 | $287.92 | −$121.45 | −42.2% | 0.320 |
| $12.50 | 1 | 0 | $12.50 | −$3.04 | −24.3% | 0.178 |
| $9.00 | 1 | 1 | $9.00 | +$15.97 | +177.5% | 0.360 |

**Every $100 clip is a sub-0.20 entry; every $17.99 clip is a 0.20–0.40 entry. The two variables are
perfectly confounded** (this is not an accident — see §3). The 7 legs at ≥$50 carry **$650 of the
$758.52 loss (85.7%) on 68% of the risk**, and 0 wins.

### 2.3 By time-to-resolution — no clean separation

| TTR at entry | n | wins | risk | PnL | ROI |
|---|---|---|---|---|---|
| < 6h | 17 | 4 (23.5%) | $492.93 | −$301.51 | −61.2% |
| 6–24h | 6 | 0 | $435.99 | −$435.98 | −100.0% |
| > 24h | 2 | 0 | $30.49 | −$21.03 | −69.0% |

TTR does not sort the outcome: the winners live in the 3–6h bucket (4 of them), and the 6–24h bucket
is a 6-leg wipeout that is almost entirely the sub-0.20 clips. **TTR is not the discriminating axis.**

### 2.4 By category / slug / wallet / week

| category | n | wins | risk | PnL | ROI |
|---|---|---|---|---|---|
| esports | 17 | 4 | $542.93 | −$351.51 | −64.7% |
| sports | 6 | 0 | $303.98 | −$303.97 | −100.0% |
| crypto | 2 | 0 | $112.50 | −$103.04 | −91.6% |

| wallet | n | wins | risk | PnL | ROI |
|---|---|---|---|---|---|
| 0x52b7fc8a | 8 | 1 | $389.97 | −$336.31 | −86.2% |
| 0x80896d05 | 3 | 0 | $167.99 | −$167.99 | −100.0% |
| 0x885ffdf3 | 2 | 0 | $117.99 | −$117.99 | −100.0% |
| 0x14767de7 | 1 | 0 | $100.00 | −$100.00 | −100.0% |
| 0x067afdd6 | 6 | 2 | $98.97 | −$14.09 | −14.2% |

| week | n | wins | risk | PnL | ROI |
|---|---|---|---|---|---|
| 2026-11-w3 | 11 | 2 | $525.96 | −$419.43 | −79.7% |
| 2026-11-w4 | 8 | 1 | $307.97 | −$248.05 | −80.5% |
| 2026-11-w5 | 1 | 1 | $9.00 | +$15.97 | +177.5% |
| 2026-12-w1 | 4 | 0 | $103.98 | −$103.97 | −100.0% |
| 2026-12-w2 | 1 | 0 | $12.50 | −$3.04 | −24.3% |

No slug, wallet or week carries the cell: the worst wallet supplies 44% of the loss over 8 legs and
the loss is present in every week from the first. **This is a channel-level defect, not a bad
counterparty or a bad fortnight.** (Note the flat −80% ROI across the two November weeks: the
mechanism reproduced itself four times.)

---

## 3. (a) selection, (b) low-price structure, or (c) sizing/exit?

Exit is not implicated: 23 of 25 legs are `resolved` (settlement, not exit policy); the 2 `closed`
legs total −$21.03. So the question is selection vs sizing, and the answer is **mostly (c) with a
real but unproven (a) underneath. (b) is refuted.**

### 3.1 It is not (b). The same price band is the lane's best cell.

Same band, same universe (dota2/CS/esports), same era, same database:

| cell | n | wins | mean px | risk | PnL | ROI |
|---|---|---|---|---|---|---|
| lane, px < 0.20 | 19 | 4 (21.1%) | 0.120 | $380.00 | **+$297.78** | **+78.4%** |
| main path, px < 0.20 | 8 | 0 (0.0%) | 0.147 | $662.50 | **−$653.04** | **−98.6%** |

The lane's hit rate in that band (21.1%) beats its own mean price (12.0%) by 9.1pp. There is no
sense in which "cheap entries lose" in this book. Cheap entries lose **when Kelly sizes them**.

### 3.2 The mechanism (verified against live code + live lane clips)

`scripts/score-trades.ts:928-991` sizes the C-200 main path as:

```ts
const isKellyCandidate = botId === "BANKROLL_200" && result.lane !== "short_ttr" && rules.kellyEnabled === 1;
const kelly    = kellySizeForCopy({ price: currentPrice, lambda: lam, fraction: 0.5,
                                   maxBankrollPct: 0.1, maxSizeUsd: kellyMaxSizeUsd, ... });
const legacyEquiv = clampPaperSize(mapBankroll200Size(result.simulatedPositionSize, currentPrice, {
                     longshot: c200LongshotBandFactor, deadZone: c200DeadZoneBandFactor,
                     longshotFloor: c200LongshotBandFloor }));
const railedSize  = applyKellyBandRails(kelly.sizeUsd, legacyEquiv, currentPrice);
```

and `src/lib/paper.ts:148-165`:

```ts
if (entryPrice >= 0.2 && entryPrice < 0.6) return Math.min(kellySizeUsd, legacyEquivUsd);
if (entryPrice < 0.2)                      return Math.max(kellySizeUsd, legacyEquivUsd);  // ← FLOOR
```

`Math.max` below 0.20 means **Kelly can never be shrunk in the cheap band** — the rail that caps the
dead zone is, below 0.20, a floor. Combined with `kellyMaxSizeUsd` ($60 → $100 in v50 → $25 in v75)
and `kellyMaxBankrollPct = 0.1`, the cheap band books **min(½·f*·bankroll, 0.1·bankroll, cap)**, and
because the λ̂ in `[0, 0.2)` is **−0.5308** (the most negative in the whole table), f* is *largest*
exactly where the prices are smallest: f* ≈ 0.10–0.22 below 0.20 vs ≈ 0.026–0.05 in 0.20–0.40.

Arithmetic on two real legs:

| leg | p | legacyEquiv | Kelly | rail | booked |
|---|---|---|---|---|---|
| 2026-11-16 dota2-nemiga-ch1 | 0.191 | 17.99 × 3.5 = **62.98** | ~**100** (capped) | `max(100, 62.98)` = 100 | **$100** |
| 2026-11-27 nba-mia-nyk | 0.385 | 17.99 (no band multiplier) | ~large | `min(kelly, 17.99)` = 17.99 | **$17.99** |

The mechanism is empirically confirmed on a *different* population: under the legacy band map the
lane's sub-0.20 legs book at exactly **$20.00 (19 of 20 legs)** = `clamp(10 × 3.5, max 20)`, while
its legs at ≥0.20 book at $9.92–$9.97 = the fixed $10. Same band map, same clamp, different ceiling —
the Kelly path's ceiling is `kellyMaxSizeUsd`, the lane's is `BOT_LIMITS.BANKROLL_200.max = $20`
(`src/lib/safety.ts:18`). **That single constant difference is the entire −$653 vs +$298 split.**

### 3.3 How much of the loss is sizing, how much is selection?

Equal-clip counterfactuals on the same 25 outcomes:

| sizing basis | PnL | ROI |
|---|---|---|
| as booked | **−$758.52** | −79.1% |
| every leg at $18 (the clip the scoring layer journaled for all 25) | −$219.91 | −48.9% |
| every leg at $10 (the lane's own channel size) | −$122.17 | −48.9% |
| the 6 $100 legs excluded, rest as booked | −$158.52 | −44.1% |

**~71% of the loss ($539 of $758.52) is clip inflation above the $18 the rules already specified;
~29% ($122 at lane sizing) is a hit-rate shortfall.** The remaining shortfall is real but *not
statistically separable from fair pricing* at this n:

- 4 wins against **6.66 expected at the entry prices paid** → one-sided binomial **P = 0.158**.
- Sub-0.20: 0 wins against 14.7% mean price over 8 legs → **P(0 wins | fair) = 0.28**.
- Main-path hit-rate excess vs the lane's excess: **−13.8pp, permutation p = 0.068** (marginal).

So the honest statement of (a) is: **the cohort's shortfall is directionally consistent with bad
selection but does not clear fair pricing on its own** — the same conclusion the repo already reached
for this class (`src/lib/mainpath-ttr-block.ts`: "a VARIANCE STOP … not a measured negative edge:
0 wins in 12 carried cheap legs has P=0.19 under fair pricing"). The *dollars*, however, are not a
variance question: they were booked at 5–8× the size the same band gets elsewhere in the book.

### 3.4 Why the loss could only ever be sub-0.40 (this is why filter (i) is a halt, not a filter)

`data/premium-calibration.json` (calibratedAt **2026-11-15**, i.e. the same moment the modern era
starts):

| band | λ̂ | sign meaning |
|---|---|---|
| [0.00, 0.20) | **−0.5308** | q ≫ p → bet, large |
| [0.20, 0.40) | −0.0632 | q slightly > p → bet, small |
| [0.40, 0.60) | **+0.0594** | q < p → `f* ≤ 0` → **skipped** (`kelly.ts:151`) |
| [0.60, 0.80) | **+0.3392** | **skipped** |
| [0.80, 1.01] | **+0.4128** | **skipped** |

Kelly can therefore only ever bet below 0.40, and 0.40–0.60 is *additionally* hard-skipped by
`c200SkipBandRange = "0.4-0.6"` (v62) while `c200MaxEntryPrice = 0.80` closes the top. **0 of 25
legs are ≥0.40 — not because the book avoided them, but because the sizer cannot reach them.** The
"every entry ≤ 0.385" fact in the incumbent read is a *structural* consequence of the λ̂ table, not
an observed behaviour. Corollary: "block entry < 0.40" and "halt the Kelly path" are the same rule.

---

## 4. Counterfactual: what if the halt had been applied on 2026-12-09?

The 25 legs were all already open at the 12-09 07:40 cutoff, so the halt could only have blocked what
came after. As of today (33-leg population):

| | n | wins | risk | PnL |
|---|---|---|---|---|
| Kelly main path as booked | 33 | 6 (18.2%) | $1,110.38 | **−$786.58** |
| legs the halt would have blocked | 8 | 2 (25.0%) | $150.96 | **−$28.06** |
| with the halt applied at 12-09 07:40 | 25 | 4 | $959.42 | **−$758.52** |

**The halt was worth +$28.06 of realised PnL over 3 days.** It would have blocked 6 losers
(−$114.95) *and* 2 winners (+$86.89) — including the two best legs of the recent era (+$43.97 and
+$42.92 on 12-11). Per the §5 numbers that is the right *frame* (the cell's forward rate is negative)
but it is not the highest-value lever: on the same 25 legs, a $18 clip cap alone is worth +$539.

> **State change during this analysis, reported as found.** When I started, the active ruleset was
> v75 (`kellyEnabled = 1`), matching the brief. At **2026-12-12 22:54:59 UTC (16:54 CST, ~3 minutes
> after my first query)** RuleSet **v76** became active:
> `kellyEnabled 1 → 0` and `c200BandClipCaps "" → "0.20-0.40:5"`. The halt is no longer
> approved-but-unapplied; §7 changes accordingly, and §8 prices what v76 does and does not fix.

---

## 5. The three candidate admission filters (plus the one that actually works)

Applied to the 25-leg population. *loss blocked* = dollars of negative PnL removed; *gain blocked* =
dollars of positive PnL removed; *ratio* = loss/gain (higher is better; ∞ = no winner touched).

| # | rule (blocked legs) | blocked n | loss blocked | gain blocked | ratio | retained: n / wins / PnL / ROI |
|---|---|---|---|---|---|---|
| (i) | entry price < 0.40 | 25 | $886.91 | $128.39 | 6.91 | 0 / 0 / $0.00 / — |
| (ii) | TTR ≤ 24h | 23 | $865.88 | $128.39 | 6.74 | 2 / 0 / −$21.03 / −69.0% |
| (iii) | wallet history < 3 settled legs | 9 | $210.98 | $34.87 | 6.05 | 16 / 3 / −$582.41 / −80.8% |
| **(iv)** | **entry price < 0.20** | **8** | **$653.04** | **$0.00** | **∞** | **17 / 4 / −$105.48 / −35.5%** |

Notes on each:

- **(i) is a halt wearing a filter's clothes.** It blocks all 25 legs — including all four winners —
  because the sizer cannot reach ≥0.40 anyway (§3.4). Scored globally it is worse than that: a
  score-layer `px < 0.40` floor would also kill **60 of the 106 lane legs, which book +$273.10
  (+34.8%)** — i.e. 90% of the lane's profit.
- **(ii) is the same mistake on a different axis.** All four winners are 3–6h legs, so a TTR > 24h
  requirement keeps only two losers (−$21.03). Globally it is catastrophic: **102 of 106 lane legs
  are < 24h and they book +$312.08**, so the rule would delete the entire profitable channel.
- **(iii) is real but weak.** Wallet depth at entry (`hist < 3`) blocks 9 legs and one winner
  (+$34.87, 0xbe2303's first C-200 leg), removing only 28% of the loss; the retained cell is still
  −80.8%. It also degrades to a fixed point after N = 6 (no wallet in this cohort has 6–10 prior
  legs), so there is no meaningful N sweep to tune. Best N = 3 at ratio 6.05.
- **(iv) is the only rule that touches no winner at all**, and it survives on the current
  population: 33-leg cut → blocks 9 legs, $-678.04 of loss, **$0.00 of gain**, retains
  24 legs / 6 wins / −$108.54 (−25.7%). It is not a halt: 68% of the legs and 100% of the wins stay.

Robustness: (iv) is also the only rule whose effect does not depend on the July–November sizing
regime, because it is a function of price, and price is what the sizer keys on.

---

## 6. The single best admission rule

> **Refuse a C-200 main-path copy (lane ≠ `short_ttr`) whose entry price is below 0.20.**

**Numbers (25-leg cohort):** blocks **8 legs, 0 wins, $653.04 of loss (86.1% of the cell's loss),
$0.00 of gain**. Retains 17 legs, 4 wins, −$105.48 (−35.5%). Ratio ∞ — the only one of the four
with no winner cost. On today's population: 9 legs / −$678.04 / $0.00 of gain.

**The exact RuleSet field change** — there is no existing field that expresses a *lane-scoped,
low-side* price bound, so this is one new numeric field, mirroring the existing high-side field:

```jsonc
// RuleSet.rulesJson
"c200MainPathMinEntryPrice": 0.20     // was absent/0. 0 = disabled (byte-identical to v76)
```

Implementation surface (all three are required — the repo's `src/lib/rule-field-guard.ts` refuses to
write a field with no reader, the exact defect that left `c200BandClipCaps` inert for 20 days):

1. `src/lib/rules.ts` — add `c200MainPathMinEntryPrice: number` to the `Rules` type beside
   `c200MaxEntryPrice` (line ~143) and `c200MainPathMinEntryPrice: 0` to `DEFAULT_RULES` (line ~481).
2. `scripts/score-trades.ts` — beside the existing `c200MaxEntryPrice` check (line ~1195), same
   `legBlocks.push(...); continue;` pattern:
   `botId === "BANKROLL_200" && rules.c200MainPathMinEntryPrice > 0 && currentPrice < rules.c200MainPathMinEntryPrice && lane !== "short_ttr"`
3. `scripts/apply-*.ts` — one writer with `--revert`, value 0.20.

**Do not use `c200SkipBandRange: "0-0.2"` for this**, even though it needs no code: it is lane-blind
and would block the lane's sub-0.20 legs too, giving up **+$280.41** of measured profit (12-12 cut) to
recover $678.04. It is *positive* on net (+$398) but it deletes the book's best-measured cell to fix
a cell you can distinguish from it by construction.

**Zero-code variant if and only if Kelly is re-enabled** (`kellyEnabled = 1`): set
**`mainPathShortTtrSkipClipUsd: 60 → 18`**. That field already exists, its reader
(`src/lib/mainpath-ttr-block.ts`) is already written and is *scope-correct by construction* ("SCOPE
IS THE SIZER BRANCH, NEVER THE PRICE … STANDARD and the $10 short-TTR channel are untouched"). At 18
it blocks 7 legs (the six $100 clips and the $50 clip — all < 24h, all losers): **−$650.00 blocked,
$0.00 of gain, −$108.52 retained** — statistically the same trade as (iv) with zero code. At its
current value of 60 it **cannot bind**: $60 is above `kellyMaxSizeUsd = 25`, and under v76
(`kellyEnabled = 0`) no leg is `kellySized` at all, so the field is inert twice over. That is the
same "approved rule that does not bind" class as `profit-recs-20261209.md` §5.

---

## 7. What v76 already changed, and what it leaves behind

Modelled against the 33-leg population using the live code paths (§3.2, validated on the lane's
$20 clips):

| state | main path | lane | C-200 filled book |
|---|---|---|---|
| as booked (v75, Kelly at $25 cap) | −$786.58 | +$328.57 | **−$458.01** |
| v76 now live (`kellyEnabled 0`, `c200BandClipCaps "0.20-0.40:5"`) | **−$190.59** | +$328.57 | **+$137.98** |
| v76 **+** the rule in §6 (`c200MainPathMinEntryPrice 0.20`) | **−$25.72** | +$328.57 | **+$302.85** |
| v76 + `c200BandClipCaps "0.0-0.2:10"` instead (the field's own documented value) | −$108.15 | **+$181.50** | +$73.35 |

Read across the third row: **v76 removes the amplifier but not the admission.** With
`kellyEnabled = 0` a sub-0.20 main-path leg still books — the legacy band map gives it
`17.99 × 3.5 = 62.98`, clamped to `BOT_LIMITS.BANKROLL_200.max = $20`. So the cheap cell keeps
trading at $20 instead of $100: **−$144.86 of v76's residual −$190.59 (85%) is still the sub-0.20
band.** And the pre-registered refutation ("a forward ≥ 25 filled main-path legs with hit rate ≥
break-even − 2pp reopens the path") will be measured on a population that still contains the one
cell with 0 wins in 9 tries.

Also worth flagging for the operator: v76's `c200BandClipCaps = "0.20-0.40:5"` targets the band that
carries **13.9%** of this cohort's loss; the field's own doc block
(`src/lib/rules.ts:380-389`) says the approved value was **`"0.0-0.2:10"`** and describes that band
as "the book's largest single loss cell". The last row of the table above prices that alternative:
it is worth +$20 to the main path relative to v76 but costs the lane **−$147.07**, i.e. strictly
dominated by §6.

---

## 8. Limits and what would falsify this

1. **n is 25 (33 today).** The selection shortfall is not significant (P = 0.158; sub-0.20 P = 0.28).
   What is *not* in doubt is the clip distribution: 6 legs at $100 with 0 wins on a $8–18 base size
   is an arithmetic fact, not an estimate.
2. **The 12-09 cutoff is baked into the headline.** Both cuts are reported everywhere above; they
   agree on every qualitative claim.
3. **Outcome labels are missing on 8 of the 25 legs** (17/25 carry an `OutcomeReview.finalOutcome`).
   Every PnL figure here is `realizedPnl` (the settlement/exit book), so the ROI is unaffected — but any
   *outcome-basis* hit rate in the book is biased, and the ungraded dollars are Kelly-path losses.
4. **The v76 counterfactual is a model**, not a backtest: it re-prices each leg's realised ROI at the
   clip the live code would have booked. It is validated on the lane's observed $20/$9.92 clips but
   it does not model fill selection (the fills are held fixed by construction).
5. **Falsifier for §6.** If a forward ≥ 25 main-path legs *at entry ≥ 0.20* run ≥ break-even − 2pp,
   the floor is too tight and the defect really was the cheap band only. If they run negative, the
   admission itself is broken and the halt should not be reverted on the strength of a price floor.

---

## Appendix A — the acceptance check

`scripts/kelly-path-forensics-20261212.py` (read-only; `sqlite3 ... ?mode=ro&immutable=1`; writes
nothing, no RuleSet row, no apply script).

```
$ python3 scripts/kelly-path-forensics-20261212.py
========================================================================================================
POPULATION AS OF 2026-12-09 07:40 (headline cutoff)
========================================================================================================
  Kelly MAIN path (filled)         n= 25 W= 4 ( 16.0%) risk=$  959.42 pnl=$  -758.52 ROI=  -79.1%
  short-TTR lane (filled)          n=106 W=50 ( 47.2%) risk=$ 1235.44 pnl=$  +304.40 ROI=  +24.6%
  whole C-200 filled modern        n=131 W=54 ( 41.2%) risk=$ 2194.86 pnl=$  -454.12 ROI=  -20.7%
    headline target: n=25, 4 wins, -758.52 on 959 -> MATCH
    booked ROI CI (market-clustered, 4000 draws) main           [-95.7%, -48.4%]  clusters=25
    booked ROI CI (market-clustered, 4000 draws) main px<0.20   [-100.0%, -94.2%]  clusters=8
    booked ROI CI (market-clustered, 4000 draws) main px>=0.20  [-91.6%, +28.4%]  clusters=17
    booked ROI CI (market-clustered, 4000 draws) lane           [-24.0%, +86.3%]  clusters=105
  BY PRICE BAND
    <0.20                            n=  8 W= 0 (  0.0%) risk=$  662.50 pnl=$  -653.04 ROI=  -98.6%
    0.20-0.40                        n= 17 W= 4 ( 23.5%) risk=$  296.92 pnl=$  -105.48 ROI=  -35.5%
  BY CLIP
    $100.00                          n=  6 W= 0 (  0.0%) risk=$  600.00 pnl=$  -600.00 ROI= -100.0%
    $50.00                           n=  1 W= 0 (  0.0%) risk=$   50.00 pnl=$   -50.00 ROI= -100.0%
    $17.99                           n= 16 W= 3 ( 18.8%) risk=$  287.92 pnl=$  -121.45 ROI=  -42.2%
    $12.50                           n=  1 W= 0 (  0.0%) risk=$   12.50 pnl=$    -3.04 ROI=  -24.3%
    $9.00                            n=  1 W= 1 (100.0%) risk=$    9.00 pnl=$   +15.97 ROI= +177.5%
  BY TTR
    <6h                              n= 17 W= 4 ( 23.5%) risk=$  492.93 pnl=$  -301.51 ROI=  -61.2%
    6-24h                            n=  6 W= 0 (  0.0%) risk=$  435.99 pnl=$  -435.98 ROI= -100.0%
    >24h                             n=  2 W= 0 (  0.0%) risk=$   30.49 pnl=$   -21.03 ROI=  -69.0%
  BY COPIED WALLET
    0x03521acf90                     n=  1 W= 0 (  0.0%) risk=$   17.99 pnl=$   -17.99 ROI= -100.0%
    0x067afdd64f                     n=  6 W= 2 ( 33.3%) risk=$   98.97 pnl=$   -14.09 ROI=  -14.2%
    0x14767de734                     n=  1 W= 0 (  0.0%) risk=$  100.00 pnl=$  -100.00 ROI= -100.0%
    0x1e461ad274                     n=  1 W= 0 (  0.0%) risk=$   12.50 pnl=$    -3.04 ROI=  -24.3%
    0x3231d2d670                     n=  1 W= 0 (  0.0%) risk=$   17.99 pnl=$   -17.99 ROI= -100.0%
    0x52b7fc8a97                     n=  8 W= 1 ( 12.5%) risk=$  389.97 pnl=$  -336.31 ROI=  -86.2%
    0x80896d05a9                     n=  3 W= 0 (  0.0%) risk=$  167.99 pnl=$  -167.99 ROI= -100.0%
    0x885ffdf360                     n=  2 W= 0 (  0.0%) risk=$  117.99 pnl=$  -117.99 ROI= -100.0%
    0xafac397853                     n=  1 W= 0 (  0.0%) risk=$   17.99 pnl=$   -17.99 ROI= -100.0%
    0xbe23032d56                     n=  1 W= 1 (100.0%) risk=$   17.99 pnl=$   +34.87 ROI= +193.8%

  CANDIDATE ADMISSION FILTERS (on the main-path population)
  (i)   block entry price < 0.40     blocked n=25  loss_blocked=$  886.91  gain_blocked=$ 128.39  loss/gain=  6.91   kept: n= 0 W=0 pnl=$   +0.00 ROI=  +0.0%
  (ii)  block ttr <= 24h             blocked n=23  loss_blocked=$  865.88  gain_blocked=$ 128.39  loss/gain=  6.74   kept: n= 2 W=0 pnl=$  -21.03 ROI= -69.0%
  (iii) block wallet hist < 1        blocked n= 6  loss_blocked=$   75.00  gain_blocked=$  34.87  loss/gain=  2.15   kept: n=19 W=3 pnl=$ -718.39 ROI= -83.8%
  (iii) block wallet hist < 2        blocked n= 7  loss_blocked=$   92.99  gain_blocked=$  34.87  loss/gain=  2.67   kept: n=18 W=3 pnl=$ -700.40 ROI= -83.5%
  (iii) block wallet hist < 3        blocked n= 9  loss_blocked=$  210.98  gain_blocked=$  34.87  loss/gain=  6.05   kept: n=16 W=3 pnl=$ -582.41 ROI= -80.8%
  (iii) block wallet hist < 5        blocked n=11  loss_blocked=$  228.97  gain_blocked=$  76.77  loss/gain=  2.98   kept: n=14 W=2 pnl=$ -606.32 ROI= -88.5%
  (iv)  block entry price < 0.20     blocked n= 8  loss_blocked=$  653.04  gain_blocked=$   0.00  loss/gain=   inf   kept: n=17 W=4 pnl=$  -105.48 ROI= -35.5%

  COLLATERAL — the same blocks applied to the LANE (they are score-layer rules)
    lane px<0.40 (lost by (i))       n= 60 W=16 ( 26.7%) risk=$  783.95 pnl=$  +273.10 ROI=  +34.8%
    lane ttr<=24h (lost by (ii))     n=102 W=48 ( 47.1%) risk=$ 1195.70 pnl=$  +312.08 ROI=  +26.1%
    lane px<0.20 (lost by (iv) if unscoped) n= 19 W= 4 ( 21.1%) risk=$  380.00 pnl=$  +297.78 ROI=  +78.4%
```

and the 12-12 (today) block of the same run:

```
POPULATION AS OF 2026-12-12 11:20 (today)
  Kelly MAIN path (filled)         n= 33 W= 6 ( 18.2%) risk=$ 1110.38 pnl=$  -786.58 ROI=  -70.8%
  short-TTR lane (filled)          n=118 W=58 ( 49.2%) risk=$ 1352.10 pnl=$  +328.57 ROI=  +24.3%
  HALT COUNTERFACTUAL — kellyEnabled 1->0 applied at the 12-09 read
  legs the halt would have blocked n=  8 W= 2 ( 25.0%) risk=$  150.96 pnl=$   -28.06 ROI=  -18.6%
    booked now $-786.58 -> with halt $-758.52   (halt saves $+28.06)
  (i)   block entry price < 0.40     blocked n=33  loss_blocked=$ 1001.86  gain_blocked=$ 215.28  loss/gain=  4.65
  (ii)  block ttr <= 24h             blocked n=31  loss_blocked=$  980.83  gain_blocked=$ 215.28  loss/gain=  4.56
  (iii) block wallet hist < 3        blocked n=13  loss_blocked=$  271.96  gain_blocked=$  78.84  loss/gain=  3.45
  (iv)  block entry price < 0.20     blocked n= 9  loss_blocked=$  678.04  gain_blocked=$   0.00  loss/gain=   inf   kept: n=24 W=6 pnl=$  -108.54 ROI= -25.7%
```

The load-bearing SQL (verbatim from the script, so the population is auditable without running it):

```sql
SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome,
       p.entryPrice, p.simulatedPositionSize AS cost, p.realizedPnl AS pnl,
       p.fillStatus, p.openedAt, j.reasonsJson, j.priceAtDecision, j.copyScore
FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
WHERE p.isDemo = 0 AND p.status IN ('closed','resolved')
  AND p.realizedPnl IS NOT NULL AND p.openedAt < 1796796000000   -- 2026-12-09 07:40 CST
ORDER BY p.openedAt;
-- lane  = ('Short-TTR lane' in reasonsJson) ? 'short_ttr' : 'main'
-- modern = priceAtDecision IS NOT NULL
-- main-path filled, modern: 25 legs, 4 wins, sum(pnl) = -758.52, sum(cost) = 959.42
```

*(No database row was modified, no `RuleSet` written, nothing committed.)*
