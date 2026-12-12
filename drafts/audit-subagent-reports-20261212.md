# Adversarial audit of two analytics reports — 2026-12-12

**Auditor:** independent model family (Gemini), auditing work produced by DeepSeek subagents.
**Targets:**
1. `drafts/ml-fill-toxicity-20261212.md` + `scripts/fill-toxicity-read.py`
2. `drafts/kelly-path-forensics-20261212.md` + `scripts/kelly-path-forensics-20261212.py`

**Method.** Both acceptance scripts were re-executed unmodified against
`file:/Users/xsnyde2/polymarket-copybot/prisma/dev.db?mode=ro`. Every headline number was then
recomputed independently in Python from the raw tables, not from the scripts' own output. Where a
script could not produce a number the report prints, I recomputed it from first principles and
said so. No DB writes, no commits, no edits to either report.

**Prior facts treated as ground truth:** active RuleSet **v76** (verified: `RuleSet.version=76,
active=1`, `kellyEnabled=0`, `c200BandClipCaps='0.20-0.40:5'`, `kellyMaxSizeUsd=25`); a
**filled-only** population is mandatory for outcome claims; **12,573** non-demo legs carry
`fillStatus NULL`; fee law `C·rate·p(1−p)`.

**Data drift caveat.** `dev.db` is live and grew between the reports and this audit. The
fill-toxicity population gained 3 labelled legs (404 → 407). Where a discrepancy is fully
explained by that drift I say so. Where it is not, I say that too.

---

## 1. Reproduction log

### 1.1 `scripts/kelly-path-forensics-20261212.py` — reproduced exactly

Ran clean, exit 0, 122 lines. **Every number in the report's two output blocks reproduces to the
cent:**

| figure | report | my run |
|---|---|---|
| Kelly main path (25 cut) | n=25 W=4 risk $959.42 pnl −$758.52 ROI −79.1% | identical |
| short-TTR lane | n=106 W=50 risk $1235.44 pnl +$304.40 | identical |
| whole C-200 filled modern | n=131 W=54 pnl −$454.12 | identical |
| main ROI CI | [−95.7%, −48.4%] clusters=25 | identical |
| `<0.20` band | n=8 W=0 risk $662.50 pnl −$653.04 | identical |
| `0.20–0.40` band | n=17 W=4 risk $296.92 pnl −$105.48 | identical |
| by-clip table | all five clip rows | identical |
| by-TTR table | all three rows | identical |
| by-wallet table | all ten rows | identical |
| filters (i)(ii)(iii)(iv) | all six printed rows | identical |
| collateral (lane) | all three rows | identical |
| 12-12 block (n=33 W=6 −$786.58; halt blocks 8 / −$28.06; (iv) 9 / −$678.04 / −$108.54) | | identical |

The load-bearing population SQL is honest: it filters `fillStatus='filled'`, so the report's
outcome claims are on a **filled-only** population. `fillStatus NULL` legs are excluded, not
silently counted as losers. Verified independently: dedupe by
`(botId, walletAddress, marketId, outcome)` removes 7,053 of 13,602 settled rows, but **all** of
the removed rows are `STANDARD` — re-running with `keep=first`, `keep=last` and `keep=none` all
return **main n=25, W=4, −$758.52**. The population is robust to the dedupe rule; that is not a
defect. No double-counting via the DecisionJournal join (1,393 distinct `decisionJournalId` for
1,393 legs).

### 1.2 `scripts/fill-toxicity-read.py` — reproduced within data drift, with three exceptions

Ran clean, exit 0, 138 lines, ~7 min. Population and label sections reproduce:

| figure | report | my run | verdict |
|---|---|---|---|
| fill-labelled legs | 1,393 | 1,393 | ✅ |
| filled / unfilled | 418 / 975 | 418 / 975 | ✅ |
| notional filled / unfilled | $6,253.22 / $15,064.64 | identical | ✅ |
| fill rate | 0.300 [0.277, 0.325] | identical | ✅ |
| usable label | 404 (96.7%) | 407 (97.4%) | drift |
| L1 adverse | 0.634 [0.586, 0.679] | 0.631 [0.584, 0.677] | drift |
| L2 / L3 | 0.438 / 0.594 | 0.437 / 0.595 | drift |
| unfilled control | n=970, 0.134, median +1.52% | identical | ✅ |
| 6–24h persistence | 0.574 vs 0.318; 31.0% recover | identical | ✅ |
| univariate AUC table | 20 rows | every row within ±0.004 | ✅ |
| notional Q1 cut | 0.385 vs ~0.65–0.73 | 0.388 vs 0.714 | ✅ |
| copy lag <5min | 0.672 vs 0.573 | 0.671 vs 0.570 | ✅ |
| M0 / M1 / M2 / M2b / M3 OOS | 0.3914 / 0.6016 / 0.5177 / 0.5618 / 0.6168 | **0.4085 / 0.6278 / 0.4741 / 0.5282 / 0.5699** | drift, up to ±0.047 |
| dAUC (M1−M0) | +0.2138 [0.004, 0.416] | +0.2241 [0.044, 0.400] | drift |
| permutation p | **0.148** | **0.066** | drift (sign of guard flips) |
| split-point dAUCs | **[−0.055, −0.079, +0.126, +0.078]** | **[−0.068, −0.102, +0.066, −0.016]** | see D4 |
| §3 band deltas | median −12.5/−4.0/−2.7/−0.7/−1.5% | medians match (−12.48/−3.99/−3.20/−0.65/−1.48%) | see D6 |
| §6 SE | ≈0.103 | formula gives 0.1023 | see D1 |

Three things the script cannot produce at all: the **§3 band table's L1 fill/unfill columns**, the
**§4 notional-quartile and per-band figures presented as medians** (the script computes *means*),
and **§6's power table**. Those are audited below.

---

## 2. Report 1 — `ml-fill-toxicity-20261212.md`

### D1 (FATAL) — the power analysis uses the wrong standard error and overstates required n by ~14×

**Claim** (§6, and §8 recommendation 1):
> "Hanley–McNeil SE of an AUC at this n and imbalance: **≈0.103**. The pre-registered 0.02 effect
> is **0.19 SE**. It cannot be resolved at this sample size."
> "| **0.02** (needed to adjudicate the bar) | **~10,719** | **+10,315** | **~5.2 years** |"
> "Underpowered by a factor of ~26 on the SE that would be needed to adjudicate it."

**Why it is wrong.** The script computes `se = 1.2533 / sqrt(min(kpos, n-kpos))`. That expression is
the **null** SE of the Mann–Whitney AUC (a Noether-efficiency constant divided by √n₁), i.e. the SE
*at AUC = 0.5*. It is not the SE at the achieved AUC, and it is not a valid input to a power
calculation for a 0.02 improvement over a baseline.

Correct values, n₁=257 adverse / n₂=150 benign, n=407:

| quantity | formula | value |
|---|---|---|
| script's number | `1.2533/√min(n₁,n₂)` | **0.1023** |
| correct **null** SE of AUC | `√((n₁+n₂+1)/(12·n₁·n₂))` | **0.0297** |
| Hanley–McNeil SE at AUC 0.65 | full Q₁/Q₂ form | **0.0273** |

The script's *own* bootstrap contradicts its SE by 3.7×: `fill slippage 0.683 [0.631, 0.740]` is a
half-width of 0.055 on n=407, i.e. SE ≈ **0.028**. A report cannot simultaneously assert SE=0.103
and publish univariate CIs that imply SE=0.028.

**Corrected figure.** SE ≈ **0.028**, not 0.103. The 0.02 bar is **0.71 SE**, not 0.19 SE.
Required n for SE=0.02 ≈ **~800 labelled legs** (scale: `407 · (0.028/0.02)²`), not 10,719 —
i.e. **~+390 more fills ≈ 72 days ≈ 2.4 months** at the measured 5.43 fills/day, not 5.2 years.
The "factor of ~26" is an *n*-ratio (10,719/404); the SE ratio is 5.1×, and against the true SE it
is 1.4×.

**Query**
```python
se_null_script = 1.2533/math.sqrt(min(257,150))                 # 0.1023  <- reported
se_null_true   = math.sqrt((257+150+1)/(12*257*150))            # 0.0297
hm(A=0.65, n1=257, n2=150)                                      # 0.0273
n_required = 407*(0.0273/0.02)**2                               # ~757
```

### D2 (FATAL) — "underpowered / cannot be resolved" contradicts the report's own significant result

**Claim** (§0, §6, §8): the verdict is `OVERALL: UNDERPOWERED / NOT ESTABLISHED`, and "the
constraint is label volume, not modelling"; "Spending model effort here buys an unverifiable
number."

**Why it is wrong.** The observed effect is **+0.2138 to +0.2241 dAUC with a bootstrap CI that
excludes zero** — at the true SE of ~0.028 that is ~8 SE from zero, and ~10× the pre-registered
bar. The study is not underpowered *to detect an effect of the size it found*; the pre-registered
bar of 0.02 is simply a bar far below the observed effect size. Those are different statements and
the report runs them together. Concretely: a 0.02 effect is unresolvable at n=407, and a 0.21
effect is resolvable at n=407. The report's planning conclusion ("~5.2 years", "the constraint is
label volume, not modelling", hence "do not build a fill-toxicity ML model") does not follow.

The verdict `NOT ESTABLISHED` is still **defensible** — but on the grounds the report actually
establishes (permutation p=0.066–0.148, split instability, baseline OOS AUC below 0.5), **not** on
power. The sentence "the constraint is label volume, not modelling" should be struck.

### D3 (MATERIAL, largest single correction) — the "adverse selection" headline is ~80% a fill-anchor artefact

**Claim** (§3, described as "the strongest result in the read"):
> "fills are strongly adversely selected relative to non-fills"
> `AUC(filled vs unfilled | mark ROI) = 0.288` — filled legs did dramatically worse.
> "**Not pure touch mechanics.** … The filled/unfilled gap survives to 6–24h, so the label carries
> genuine selection signal, not just the fill mechanism."

**Why it is wrong.** The label anchors the mark at `entryPrice`. For a **filled** leg `entryPrice`
is the price the market *came down to*; for an **unfilled** leg it is a limit the market, by
construction of the `book-window` fill model, *never reached*. `mark/entry − 1 > 0` is therefore
near-mechanical for unfilled legs. `fillBasis` confirms this: 973/975 unfilled legs are
`'book-window'`. Anchoring at a price the market never traded is conditioning on the selection
event.

**Decisive test — re-anchor both groups at `intentPrice`**, which is constructed identically for
filled and unfilled legs and is known at decision time:

| anchor | filled L1 | unfilled L1 | gap |
|---|---|---|---|
| `entryPrice` (report) | 0.631 (n=407) | 0.134 (n=970) | **49.7pp** |
| `intentPrice` (common) | 0.823 | 0.722 | **10.1pp** |
| 6–24h mark, `entryPrice` | 0.574 (n=291) | 0.318 (n=840) | 25.6pp |
| 6–24h mark, `intentPrice` | 0.687 | 0.585 | **10.2pp** |

**Corrected figure.** On a common anchor the filled-vs-unfilled adverse gap is **~10pp, not
~50pp** — roughly 80% of the report's headline is the anchor, not adverse selection. The 6–24h
persistence test does not rescue it: it also shrinks from 25.6pp to 10.2pp when re-anchored. A
~10pp gap on n=407/970 (SE ≈ 0.024) is still ~4σ, so "fills are adversely selected" survives as a
*real but small* effect; "strongly" and "dramatically" do not. §3's header "The economics are real"
is supportable; "↑ and it holds up better than the prediction question" is not the number to hold
it up with.

Note also that the report's own caveat flags the wrong assumption ("that `PnlSnapshot.price` is the
held outcome token's price for *unfilled* legs"). The price series is fine. The **anchor** is the
problem, and it is not flagged anywhere.

**Query** — repeat the script's `attach_labels` mark, then compute
`mark/intentPrice − 1` and `mark/entryPrice − 1` for `filled` and `unfilled` and compare L1 rates.

### D4 (MATERIAL) — the "killer" split-stability guard tests a different model than the primary result, and its numbers do not reproduce

**Claim** (§0 verdict table, row 4; §0 prose):
> "dAUC positive at *every* split point | **[-0.055, -0.079, +0.126, +0.078]** | **no**"
> "The same model family swings from −0.079 to +0.126 depending only on where the train/test
> boundary falls, which means the +0.214 headline is a property of one lucky test slice."

**Two separate defects.**

(a) *Wrong model.* The primary guard (row 1) is `dAUC > +0.02` for **M1** (+0.2138). Row 4 is
`am − a0` computed inside the loop for **`spec_b` (= M2)**, hardcoded in the script. The script's
`same_sign` variable — which feeds `OVERALL` — is therefore a property of M2. The report presents it
as a guard on the M1 headline. M1's own split-point dAUCs are:

```
frac 0.5  train=203 test=204   M1 0.4480  M0 0.4565  dAUC -0.0086
frac 0.6  train=244 test=163   M1 0.5165  M0 0.5280  dAUC -0.0115
frac 0.7  train=284 test=123   M1 0.6278  M0 0.4085  dAUC +0.2194
frac 0.8  train=325 test= 82   M1 0.6007  M0 0.5391  dAUC +0.0616
```

So the **conclusion of the guard survives** (M1 is not positive at every split), but the *numbers
quoted are for a different model* and the narrative "swings from −0.079 to +0.126" is a
description of M2, not of the model whose +0.214 is being discounted.

(b) *Even the M2 numbers do not reproduce.* My run:

```
frac 0.5  dAUC -0.0679   (report -0.055)
frac 0.6  dAUC -0.1020   (report -0.079)
frac 0.7  dAUC +0.0656   (report +0.126)
frac 0.8  dAUC -0.0156   (report +0.078)   <- sign flipped
```

The 0.8 split has **changed sign** between the report and this audit. Three extra labelled legs
moved the sign of a guard the report calls "the killer". That is itself the strongest possible
evidence for the report's *conclusion*, but it also means the report's fourth guard was a
knife-edge statistic reported as settled.

**Corrected figure.** M1 split-point dAUCs = `[-0.009, -0.012, +0.219, +0.062]`; M2 =
`[-0.068, -0.102, +0.066, -0.016]`. Neither set is all-positive, so the guard fails for both — but
the report must label which model it is quoting.

### D5 (MATERIAL) — the permutation p-value is attributed to the wrong model, and the model was chosen on the test set

**Claim** (§5):
> "**Permutation null**: shuffling train labels 60×, mean null OOS AUC 0.500, p95 0.631, and
> **p = 0.148** — the observed **0.6168** is well inside the null's upper tail."

**Why it is wrong.** 0.6168 is **M3** (M2 + fill-time slippage). The script's permutation block runs
on `best["spec"]` where `best = max(scored, …)` over **decision-time models only** — i.e. **M1**,
whose OOS AUC is 0.6016 (0.6278 in my run). The p-value belongs to M1, not M3. My run prints
`BEST decision-time model = M1 … permutation null … p = 0.066`.

**Corrected figure.** `p = 0.148` (now 0.066 on the live DB) tests **M1 at 0.6016**, not M3 at
0.6168.

**Additional defect in the same guard.** "No feature selection on test data" (Appendix) is not
true of the reported statistic: `best` is `max(auc)` over M1/M2/M2b **evaluated on the test set**.
The reported dAUC, its bootstrap CI, and the permutation p all condition on that selection, so all
three are optimistically biased. With three models the bias is small, but the appendix sentence
should read "feature *sets* were fixed a priori; the reported best-of-three is selected on the
test set."

Also cosmetic-but-inconsistent: the report's §5 text claims slippage "barely raises the ceiling
(0.6168 vs 0.5177–0.6016)". In my run M3 (0.5699) is **below** M1 (0.6278) — slippage *lowers* the
ceiling once the other features are present. The two runs disagree on the sign of that statement.

### D6 (MATERIAL) — §3's band table substitutes medians for the statistic the script computes, hiding two positive bands

**Claim** (§3):
> "Median-based, band-matched deltas are negative in *every* price band"
> "And it is not an artefact of longshot extremes or of price composition."

**Why it is defective.** The script computes and prints **means**
(`delta = mean(f_) - mean(u_)`). Its own output is:

```
<0.20      filled n= 65 unfilled n=227  delta -0.2994
0.20-0.35  filled n=113 unfilled n=257  delta -0.0119
0.35-0.50  filled n=104 unfilled n=175  delta -0.0815
0.50-0.65  filled n= 59 unfilled n=129  delta +0.0185   <-- POSITIVE
>=0.65     filled n= 66 unfilled n=182  delta +0.0429   <-- POSITIVE
```

**Two of five bands are positive on the script's own statistic.** The report's medians do
reproduce when I compute them by hand (−12.48 / −3.99 / −3.20 / −0.65 / −1.48%, matching the
report's −12.5 / −4.0 / −2.7 / −0.7 / −1.5%), so the numbers are not fabricated — but the columns
are labelled from a statistic the acceptance script never prints, and the "every band" claim is
false for the mean. The honest sentence is: "median deltas are negative in every band; mean deltas
are negative in 3 of 5 and positive in the two most expensive bands, because the `<0.20` band's
−29.9% mean dominates."

Also unscripted in the same table: the **L1 fill / unfill per-band columns** (0.723/0.093 etc.).
I reproduce them (0.723/0.093, 0.699/0.109, 0.500/0.063, 0.525/0.194, 0.727/0.247), so they are
correct — but they are not acceptance-script output.

### D7 (MATERIAL) — `fill slippage`, the report's "strongest single feature", is a 7-atom categorical regime marker

**Claim** (§4): "The strongest single feature is not usable to gate a quote… It is a legitimate
**post-fill** signal (a useful exit/monitor trigger)".

**Why it is overclaimed.** `entryPrice − intentPrice` is not a continuous slippage measure. It takes
**seven distinct values** across 407 filled legs:

| value | n | L1 rate |
|---|---|---|
| −0.0200 | 126 | **0.373** |
| −0.0046 | 135 | 0.733 |
| −0.0038 | 6 | 0.833 |
| −0.0037 | 85 | 0.729 |
| −0.0017 | 36 | 0.750 |
| −0.0006 | 18 | 0.889 |
| +0.3546 | 1 | 1.000 |

The AUC of 0.683 is almost entirely the single split "value == −0.02" vs "anything else". That is a
marker for **which fill regime the leg was in**, not a graded price-improvement measure. The
report's "toxic fills got less price improvement (−0.0052 mean) than benign ones (−0.0124)" is
arithmetically true but describes a two-level mixture as if it were a continuum. Recommending it as
a live exit trigger is not licensed: a binary regime flag makes a poor continuous monitor. The
outlier at +0.3546 (1 leg) is also unexamined.

### D8 (MATERIAL) — the untagged population is understated: 12,573 legs, not 10,526

**Claim** (§1, §7 item 1):
> "Fills are instrumented **only for `BANKROLL_200`**. `STANDARD` carries `fillStatus = NULL` on all
> 10,526 of its non-demo legs."
> "**`fillStatus` on the `STANDARD` bot (10,526 non-demo legs, 75% of the book).** This is the
> single biggest gap."

**Why it is wrong.** `BANKROLL_200` itself carries `fillStatus NULL` on **2,047** of its 3,440
non-demo legs (59.5% of its own book), spanning **2026-07-22 → 2026-11-09** — the entire
pre-instrumentation era, all 2,047 with a non-null `realizedPnl`. Total non-demo NULL legs =
**12,573**, not 10,526.

Consequences:
- "fill rate **0.300**" is 418/1,393 = 30.0% of the *instrumented subset*, not of the book. The
  bot's fill rate across its whole non-demo book is **418/3,440 = 12.2%**.
- The labelled population is **40.5%** of `BANKROLL_200`'s book, and the labelled window is
  2026-09-26 → 2026-12-12 only.
- §7's ranking ("STANDARD is the single biggest gap") undercounts the gap by 2,047 legs, and
  omits that `BANKROLL_200`'s own 2.5 months of history are unrecoverable from the DB as-is.

Mitigating: within the labelled window only **19** `BANKROLL_200` legs are untagged, so the
*within-period* selection contamination is negligible. The defect is one of disclosure and of the
§7 remediation ranking, not of the estimate.

**Query**
```sql
select case when fillStatus is null then 'NULL' else fillStatus end fs, count(*),
       min(datetime(openedAt/1000,'unixepoch')), max(datetime(openedAt/1000,'unixepoch'))
from PaperTrade where isDemo=0 and botId='BANKROLL_200' group by 1;
-- NULL  2047  2026-07-22 22:48:01 .. 2026-11-09 05:05:03
-- filled 418  2026-09-26 05:02:44 ..
-- unfilled 975 2026-09-26 04:51:45 ..
```

### D9 (COSMETIC) — the "Notional Q1 (median $1.25)" is wrong by 8×

**Claim** (§4): "Notional Q1 (**median $1.25**) L1 = **0.385** [0.284, 0.496] vs Q2–Q4 ≈ 0.65–0.73."

The L1 rates reproduce (I get Q1 0.388 [0.300, 0.485] vs Q2–Q4 0.714). The parenthetical does not:
the actual 25th percentile of notional is **$2.481**, and the median is **$9.975**. $1.25 is neither
a quartile nor a median. Since this feeds recommendation 2(a) ("smallest-size legs are markedly
cleaner"), the operational threshold quoted to the operator is wrong by ~2× on the cut and 8× on
the median.

### D10 (COSMETIC) — assorted

- **Duplicate leg.** 418 filled rows collapse to **417** unique `(walletAddress, marketId, outcome)`;
  one leg (`0x80896d05…` / `atp-rune-vachero-2026-10-30` / `HOLGER RUNE`) is counted twice. 0.24% of n.
- §7 item 2: "`PnlSnapshot` is sparse (**median 3 marks** within [0.5h, 3h])" → actual median is
  **2** (n=408 legs with ≥1 mark).
- §7 item 2: "`MarketSnapshot` … **~1 row per leg near entry**" → 23.9 snapshots per filled leg at
  or before `openedAt` (the script correctly takes only the latest). The operative fact is 1.68
  snapshots per leg in the post-entry 3-hour window, which is the number that matters. Wording only.
- §1: "418 filled legs are 3.0% of the 13,984 total `PaperTrade` rows" — `isDemo=0` gives 13,966;
  418/13,984 = 2.99% and 418/13,966 = 2.99%, so the figure is fine, but the denominator mixes demo
  and non-demo rows while the numerator excludes demo.
- "224/418 filled legs are non-binary-labelled" → I count **223/418**.
- §4 table omits `entryTimingScore` (0.528), which §4 prose cites.
- §6's "underpowered by a factor of ~26 **on the SE**" — 26 is the n-ratio; the SE ratio is 5.1×.
  With D1's correction it is 1.4×.

### D11 (COSMETIC) — leakage present but immaterial, and correctly disclosed

`price_band_spec()` derives the 20/40/60/80 price quantiles used by the M0 **baseline** from the
*full* sample including the test slice, and `design()` derives `cat` levels for M2b from the full
sample. Both leak test information into the baseline/model. Both make the **baseline stronger** and
M2b noisier, so they work *against* the report's conclusion — no correction needed, but the
Appendix's "Imputation and standardisation fit on train only, so no leakage" is true only of
imputation and standardisation, not of the design matrix.

---

## 3. Report 2 — `drafts/kelly-path-forensics-20261212.md`

Population definition is sound (filled-only, NULL excluded not treated as a loss, no
double-counting, dedupe proven to be a no-op for this cell). The decomposition tables, the filter
table, the collateral table and the two headline populations all reproduce exactly. The problems
are in the **inference**, not the arithmetic.

### D12 (FATAL) — §4 and §7 price the *same intervention* at +$28 and at +$596

**§4 claim and table:**
> "| with the halt applied at 12-09 07:40 | 25 | 4 | $959.42 | **−$758.52** |"
> "**The halt was worth +$28.06 of realised PnL over 3 days.**"
> "it is not the highest-value lever: on the same 25 legs, a $18 clip cap alone is worth +$539."

**§7 claim and table:**
> "| as booked (v75, Kelly at $25 cap) | −$786.58 | … |"
> "| v76 now live (`kellyEnabled 0`, `c200BandClipCaps "0.20-0.40:5"`) | **−$190.59** | … |"

**Why it is wrong.** Both sections describe `kellyEnabled 1 → 0` on the same 33-leg population.
§4 treats it as **blocking every leg that arrived after the cutoff** (removing their PnL entirely →
−$758.52, "worth +$28.06"). §7 treats it as **falling back to legacy sizing** (re-pricing the same
legs → −$190.59, worth **+$595.99**). The two are incompatible and are never reconciled.

The script confirms which one is real: `blocked = [x for x in main if x["openedAt"] >= CUT_1209]` —
it simply selects the post-cutoff legs and subtracts them. That is not what `kellyEnabled=0` does.
I verified the live code: in `scripts/score-trades.ts`, `isKellyCandidate` is guarded by
`rules.kellyEnabled === 1`; when the flag is 0 the leg falls through to the legacy
`mapBankroll200Size` + `clampPaperSize` path. Nothing is blocked. **A Kelly skip blocks
(`legBlocks.push(...); continue;`); a disabled Kelly does not.**

I replicated §7's model exactly and it is right:

```
v76 sizing (sub-0.20 → clamp(17.99×3.5, $20) = $20 ; 0.20–0.40 → cap $5):
  risk $300.00  pnl −$190.59          (report: −$190.59  ✅)
v76 + c200MainPathMinEntryPrice 0.20:
  risk $120.00  pnl −$25.72           (report: −$25.72   ✅)
```

**Corrected figure.** The halt's value is **+$595.99** (−$786.58 → −$190.59), not +$28.06.
§4's entire framing — including the comparison "a $18 clip cap alone is worth +$539" that makes the
halt look like the *lesser* lever — inverts once the two sections are made consistent: as a
re-sizing lever the halt is worth **more** than the $18 clip cap. §4's table row "the halt would
have blocked 8 legs" should be deleted or relabelled "legs opened after the cutoff", and the
"+$28.06" headline withdrawn.

**Query** — `scripts/kelly-path-forensics-20261212.py` line 161:
`blocked = [x for x in main if x["openedAt"] >= CUT_1209]`.

### D13 (MATERIAL) — "It is not (b)" rests on a 19-leg cell that is indistinguishable from fair pricing

**Claim** (§0, §3.1 — the load-bearing refutation):
> "That band is *not* structurally bad — the short-TTR lane books the identical band in the
> identical era at **+$297.78 (+78.4%, n=19)**."
> "**It is not (b).** The same price band is the lane's best cell. … The lane's hit rate in that
> band (21.1%) beats its own mean price (12.0%) by 9.1pp. There is no sense in which 'cheap entries
> lose' in this book. Cheap entries lose **when Kelly sizes them**."

**Why it is overclaimed.** The report applies a strict significance standard to the main-path cell
("0 wins … **P = 0.28**", "does not clear fair pricing on its own", "the selection shortfall is not
significant") and no significance standard at all to the lane cell it uses to refute hypothesis
(b). Computed:

```
lane px<0.20: n=19, wins=4, Σp = 2.274 (mean 0.1197)
P(X ≥ 4 | fair pricing, Poisson-binomial) = 0.1843
```

**Corrected figure.** The lane's `+78.4% / +$297.78` is a **p = 0.18** result — it is not evidence
that the cheap band is profitable, and it cannot refute (b). The two cells are also not
statistically separable from each other: main excess −10.7pp vs lane excess +3.2pp, difference
−13.8pp, **permutation p = 0.069** (I reproduce 0.0690 with 20,000 relabellings) — which the report
itself calls "marginal".

Consequence for the recommendation: §0's "The difference between the two cells is the clip, not the
price" and §6's "it deletes the book's best-measured cell" are not licensed. The defensible
statement is: *the clip difference is real and arithmetic; the price/selection difference is not
separable from fair pricing on either side at n=8 and n=19; therefore the rule should be justified
on the sizing arithmetic (§3.3), not on a claim that the band is fine elsewhere.*

### D14 (MATERIAL) — the §3.3 decomposition does not sum to the loss it decomposes

**Claim** (§3.3):
> "**~71% of the loss ($539 of $758.52) is clip inflation above the $18** the rules already
> specified; **~29% ($122 at lane sizing)** is a hit-rate shortfall."

$539 + $122 = **$661**, against a stated total of **$758.52** — a $97 gap, while the percentages
sum to 100%. The two components are computed against *different* sizing bases ($18/leg → −$219.91;
$10/leg → −$122.17), so they are not additive. Corrected: at the $18 clip the split is
**−$538.61 clip inflation (71.0%) + −$219.91 hit-rate shortfall (29.0%) = −$758.52**. If the intent
is the $10 (lane) counterfactual, say so and do not also claim the remainder is the hit-rate term.

The "$18 the rules already specified" is verified — `DecisionJournal.simulatedPositionSize = 18.0`
for **all 25** legs. That claim is sound.

### D15 (MATERIAL) — §7's third row is unreproducible and contradicts its own prose

**Claim** (§7 table, last row):
> "| v76 **+** `c200BandClipCaps "0.0-0.2:10"` instead | **−$108.15** | **+$181.50** | +$73.35 |"
and, three sentences later:
> "it is worth **+$20** to the main path relative to v76 but costs the lane **−$147.07**"

Rows 1 and 2 of that table reproduce exactly (see D12). Row 3 does not, on either column:

| | report | my replication of the stated mechanism |
|---|---|---|
| main path, sub-0.20 capped at $10, 0.20–0.40 uncapped (17.99) | **−$108.15** | **−$174.98** |
| implied gain vs v76 (−$190.59) | **+$82.44** (table) / **+$20** (prose) | +$15.61 |

The table's own row implies +$82.44 relative to v76; the prose says +$20. Both cannot be right, and
neither matches the mechanism as described. Row 3 should be withdrawn or the computation shown.

### D16 (MATERIAL) — §7's sub-0.20 residual is a digit transposition, and the percentage is wrong even for the transposed number

**Claim** (§7):
> "**−$144.86 of v76's residual −$190.59 (85%) is still the sub-0.20 band.**"

My replication of the same model: sub-0.20 legs book 9 × $20 = $180 risk and contribute
**−$164.86** of the −$190.59.

**Corrected figure.** −**$164.86**, which is **86.5%** of −$190.59. The report's own number does
not support its own percentage either: 144.86/190.59 = **76.0%**, not 85%. The qualitative claim
survives; the figure and its percentage do not.

### D17 (MATERIAL) — both cutoff timestamps in the report are mislabelled

**Claim** (§0, §4, Appendix):
> "`openedAt < 1796796000000` = **2026-12-09 07:40 CST** (the 12-09 read's cutoff)"
> "Any report quoting 25 must quote the cutoff with it."
> "POPULATION AS OF **2026-12-12 11:20** (today)"

**Verified values:**

```
1796796000000 ms = 2026-12-09T06:00:00Z = 2026-12-09 00:00:00 CST     (reported as 07:40 CST — 7h40m off)
1797156000000 ms = 2026-12-13T10:00:00Z = 2026-12-13 04:00:00 CST     (reported as 12-12 11:20 — ~16.7h off, and in the FUTURE)
```

**Corrected figure.** The 25-leg headline uses a **2026-12-09 00:00 CST** cutoff, not 07:40 CST.
The "today" block uses a cutoff ~11 hours in the future, so it is "everything to date" rather than a
pinned timestamp — the 33-leg population will silently drift and cannot be reproduced later.

Mitigating: I checked the interval between the two 12-09 readings — **0** main-path legs were opened
in 12-09 00:00–07:40 CST, so the 25 count is unaffected. This is a documentation error, but it is
in a sentence the report itself declares load-bearing.

### D18 (COSMETIC) — assorted

- §0: "33 legs, 6 wins, −$786.58 on $1,110.38 (−70.8%), **CI-width unchanged**." The 12-09 CI is
  [−95.7%, −48.4%] (width 47.3pp); the 12-12 CI is [−90.7%, −37.5%] (width **53.2pp**). The width
  widened by 5.9pp. Unsupportable as stated.
- §7 row 1 is labelled "as booked (**v75**, Kelly at $25 cap)", but six legs book at exactly
  **$100.00**, which requires `kellyMaxSizeUsd = 100` — that is **v74 or earlier** (v74=100,
  v75=25, v76=25). Under v75 those legs would have booked `max(25, 20) = $25`, not $100. The
  as-booked population is not a v75 population.
- §3.2: "the lane's sub-0.20 legs book at exactly $20.00 (**19 of 20 legs**)" → I count **19 of
  19** (`Counter({20.0: 19})`). Also, the lane's ≥0.20 clips are not uniformly "$9.92–$9.97": five
  legs book at $4.91/$4.96/$19.95 and are not mentioned.
- §2.3: "**TTR is not the discriminating axis.**" TTR, clip and price are near-collinear in the
  losing cell — the six-leg 6–24h bucket is 4 × $100 clips + 2 × $17.99 clips, and all six lose
  100%. The report cannot conclude TTR is non-discriminating from a population where it is
  confounded with the clip.
- §5 note: "(iii) … degrades to a fixed point after N = 6" — the script sweeps N ∈ {1,2,3,5} only;
  the N=6 claim is not in the acceptance script.
- §1 copyScore figures verified exactly (main 76.1/85.3/111.5, lane 47.0/59.9/79.8 — report says
  60.0, rounding).
- `mode=ro&immutable=1` in the script ignores the WAL. The DB currently has a 28 MB hot WAL; the
  immutable read returned 3,748,649 `PnlSnapshot` rows vs 3,748,708 via `mode=ro`. No effect on any
  Kelly number (all `PaperTrade` counts identical), but it is unsafe for a live DB and could
  silently stale a future run.

---

## 4. Ranked defect list (most severe first)

| # | Report | Severity | Claim | Why wrong / unsupported | Corrected figure |
|---|---|---|---|---|---|
| **1** | toxicity | **FATAL** | "Hanley–McNeil SE … **≈0.103**… the pre-registered 0.02 effect is 0.19 SE. It cannot be resolved at this sample size." + "**~10,719** legs … **~5.2 years**" + "underpowered by a factor of ~26" | `1.2533/√min(n₁,n₂)` is the **null** SE of the AUC, not the SE at the achieved AUC. Used as the input to a power table. The script's own bootstrap CIs imply SE≈0.028. | SE ≈ **0.028**; 0.02 bar = **0.71 SE** (not 0.19); n for SE=0.02 ≈ **~800 legs**, **~2.4 months**, not 5.2 years. `√((n₁+n₂+1)/(12n₁n₂))=0.0297`; `HM(A=0.65)=0.0273` |
| **2** | kelly | **FATAL** | §4: "The halt was worth **+$28.06**"; §7: "v76 now live (`kellyEnabled 0`) → main **−$190.59**" | The same flag (`kellyEnabled 1→0`) is modelled as *blocking* legs in §4 and *re-sizing* them in §7. The script's "halt" is literally `openedAt >= CUT_1209`. Live code: `isKellyCandidate` gated on `kellyEnabled===1`; flag=0 falls back to legacy sizing, it does not block. | Halt value = **+$595.99** (−$786.58 → −$190.59). §4's "+$28.06" and its "the halt is not the highest-value lever" comparison are withdrawn. |
| **3** | toxicity | **MATERIAL→FATAL for the §3 headline** | "fills are **strongly** adversely selected relative to non-fills"; `AUC=0.288 — filled legs did dramatically worse`; "the filled/unfilled gap survives to 6–24h, so … not just the fill mechanism" | Labels anchor the mark at `entryPrice`. For unfilled legs (`fillBasis='book-window'`, 973/975) that is a limit the market **never reached**, so `mark>entry` is near-mechanical. Re-anchoring at `intentPrice` — identical construction for both groups — collapses the gap. | 0.5–3h gap: **49.7pp → 10.1pp** (filled 0.823 vs unfilled 0.722). 6–24h gap: **25.6pp → 10.2pp**. Effect real, small; "strongly"/"dramatically" unsupported. |
| **4** | toxicity | MATERIAL | "dAUC positive at every split point **[-0.055, -0.079, +0.126, +0.078]**" presented as a guard on the +0.214 headline | Guard is computed for **M2**, not M1; and the M2 numbers do not reproduce — the 0.8 split **flips sign** | M1: `[-0.009, -0.012, +0.219, +0.062]`. M2: `[-0.068, -0.102, +0.066, **-0.016**]`. Guard still fails for both, but the stated numbers and the narrative ("swings −0.079→+0.126") are for the wrong model. |
| **5** | kelly | MATERIAL | "**It is not (b).** … the lane books the identical band … at **+$297.78 (+78.4%, n=19)** … There is no sense in which 'cheap entries lose'" | A 19-leg cell is used as *proof* while the report applies P=0.28 significance to the 8-leg main cell. The two cells are not separable from each other either. | lane px<0.20: **P(X≥4 \| fair) = 0.1843**. main-vs-lane excess difference −13.8pp, permutation **p=0.069** — "marginal" by the report's own word. (b) is **not refuted**; only the clip arithmetic (§3.3) is solid. |
| **6** | toxicity | MATERIAL | "**Median-based, band-matched deltas are negative in *every* price band**" / "not an artefact of longshot extremes or of price composition" | The script computes **means**; 2 of 5 are **positive**. The medians are correct but are not acceptance-script output. | script means: −0.2994 / −0.0119 / −0.0815 / **+0.0185** / **+0.0429**. Report's medians verified: −12.48 / −3.99 / −3.20 / −0.65 / −1.48%. |
| **7** | toxicity | MATERIAL | "Permutation null … **p = 0.148** — the observed **0.6168** is well inside the null's upper tail" | 0.6168 is **M3**; the permutation runs on `best` = **M1** (0.6016). Also `best = max(auc)` is selected **on the test set**, contradicting the Appendix's "No feature selection on test data". | p=0.148 (now 0.066) tests **M1 @ 0.6016**. dAUC, its CI and the p-value are all optimistically biased by the best-of-three test-set selection. |
| **8** | kelly | MATERIAL | §7 row 3: "v76 + `c200BandClipCaps "0.0-0.2:10"` … **−$108.15** / lane +$181.50", prose "worth **+$20** relative to v76" | Unreproducible on both columns; table implies +$82.44 vs prose's +$20. | my replication of the stated mechanism: main **−$174.98**, i.e. **+$15.61** vs v76. Rows 1–2 of the same table *do* reproduce exactly. |
| **9** | kelly | MATERIAL | "**−$144.86** of v76's residual −$190.59 (**85%**) is still the sub-0.20 band" | Digit transposition, and the % doesn't fit even the transposed number. | **−$164.86 = 86.5%** of −$190.59. (144.86/190.59 = 76.0%.) |
| **10** | kelly | MATERIAL | §0/Appendix: cutoff = "**1796796000000** = 2026-12-09 **07:40 CST**"; "today" = "2026-12-12 **11:20**" | Both timestamps mislabelled; the second is ~11h in the **future**, so the 33-leg block is not pinned. | 1796796000000 = **2026-12-09 00:00 CST**; 1797156000000 = **2026-12-13 04:00 CST**. 25-count unaffected (0 legs opened in the 12-09 00:00–07:40 window). |
| **11** | kelly | MATERIAL | "~71% of the loss ($539) is clip inflation … ~29% ($122 at lane sizing) is a hit-rate shortfall" | The two components use different sizing bases and do not sum to the loss they decompose. | −$538.61 (71.0%) clip inflation + **−$219.91 (29.0%)** hit-rate shortfall = −$758.52. |
| **12** | toxicity | MATERIAL | "untagged gap = `STANDARD` 10,526 legs"; "Fills are instrumented only for `BANKROLL_200`" | `BANKROLL_200` itself has **2,047** untagged non-demo legs (2026-07-22 → 2026-11-09, all with realised PnL). Labelled population = 40.5% of that bot's book. | Total non-demo NULL = **12,573**. Bot fill rate = **418/3,440 = 12.2%**, not 30.0% (30.0% is over the instrumented subset). Within-window contamination only 19 legs. |
| **13** | toxicity | MATERIAL | "`fill slippage` … strongest single feature … a legitimate post-fill signal (a useful exit/monitor trigger)" | The feature is a **7-atom** categorical: `{−0.02, −0.0046, −0.0038, −0.0037, −0.0017, −0.0006, +0.3546}`. The 0.683 AUC is essentially `value==−0.02` (L1 0.373) vs everything else (L1 0.73–0.89). | A regime marker, not graded price improvement. M3 (with slippage) = 0.5699 **below** M1 0.6278 in my run, so it adds no independent signal once notional/band are present. |
| **14** | toxicity | COSMETIC | "Notional Q1 (**median $1.25**)" | Neither the quartile nor the median. | p25 = **$2.481**; median = **$9.975**. Q1 L1 0.388 reproduces. |
| **15** | kelly | COSMETIC | "33 legs … **CI-width unchanged**" | 12-09 CI [−95.7,−48.4] = 47.3pp; 12-12 CI [−90.7,−37.5] = 53.2pp. | Width **widened 5.9pp**. |
| **16** | kelly | COSMETIC | §7 row 1 labelled "as booked (**v75**, Kelly at $25 cap)" | Six legs book at exactly $100; that requires `kellyMaxSizeUsd=100`, i.e. **v74 or earlier** (v74=100, v75=25). Under v75 they would book $25. | Label → "as booked (≤v74, Kelly at $100 cap)". |
| **17** | toxicity | COSMETIC | "median **3** marks within [0.5h, 3h]"; "`MarketSnapshot` ~1 row per leg near entry"; "**224**/418 non-binary"; "418 filled of **13,984** rows" | measured 2 marks/leg; 23.9 snapshots/leg cumulative (1.68 in the post-entry 3h window); 223/418; 418/13,966 non-demo | as stated |
| **18** | kelly | COSMETIC | "the lane's sub-0.20 legs book at exactly $20.00 (**19 of 20 legs**)" | It is 19 of **19**; the lane's ≥0.20 clips are not uniformly $9.92–$9.97 (five legs at $4.91/$4.96/$19.95). | `Counter({20.0: 19})` |
| **19** | kelly | COSMETIC | "§5 note: (iii) degrades to a fixed point after **N = 6**" | The script sweeps N ∈ {1,2,3,5} only. | not in acceptance script |
| **20** | both | COSMETIC | toxicity: 418 filled rows = 418 legs; kelly script uses `mode=ro&immutable=1` on a live DB | 418 rows → **417** unique `(wallet,market,outcome)`; `immutable=1` ignores the 28 MB hot WAL (3,748,649 vs 3,748,708 `PnlSnapshot` rows) | as stated |

---

## 5. Verdicts

### `drafts/ml-fill-toxicity-20261212.md` — **TRUST WITH CORRECTIONS**

The **verdict** (`UNDERPOWERED / NOT ESTABLISHED`) is correct, and the population discipline is
better than average: filled-only for outcome labels, `fillStatus NULL` explicitly excluded rather
than counted as losses, time-based splits only, no double-counting. The univariate table, the
`copyScore`-is-dead finding, the `OutcomeReview` coverage counts (194/161/40) and the `FillIntent`
count all reproduce.

But it is not trustworthy as written, for three reasons: (i) its **central planning conclusion** —
label volume is the binding constraint, ~5.2 years, underpowered by 26× — is built on a standard
error that is wrong by 3.7× and would be corrected to ~2.4 months; (ii) its **self-described
strongest result** ("fills are strongly adversely selected") is ~80% a fill-anchor artefact once
both groups are anchored at the same decision-time price; (iii) its **"killer" guard** is computed
on a different model than the primary result, and one of its four split points has since flipped
sign. All three are fixable without new data. The ML verdict stands; the power story does not.

### `drafts/kelly-path-forensics-20261212.md` — **TRUST WITH CORRECTIONS**

Arithmetically the cleanest of the two, and the one I would act on. The population is filled-only and
correctly deduped, `fillStatus NULL` legs are excluded rather than treated as losses, and every
decomposition table, every filter row and both headline populations reproduce to the cent. The code
claims I could check are accurate: `applyKellyBandRails` really does return `Math.max` below 0.20
(a floor, not a cap); `kelly.skip` really does `continue`; `BOT_LIMITS.BANKROLL_200.max = 20`;
`premium-calibration.json` λ̂ values match §3.4 exactly; `DecisionJournal.simulatedPositionSize = 18.0`
for all 25 legs, so "$18 the rules already specified" is true; `copyScore` bimodality is exact; 17/25
`finalOutcome` coverage is exact; and §7's first two scenarios replicate to the cent.

What must be fixed before anyone acts on it: §4 and §7 assign **+$28** and **+$596** to the same
intervention, and §4's version is the one that is wrong; the "**it is not (b)**" refutation rests on
a 19-leg cell at **p = 0.18** while the report demands P=0.28-level rigour of the main cell; and the
§3.3 decomposition does not add to the loss it decomposes. The **recommendation survives** — the
cheap-band clip inflation (6 legs at $100 with 0 wins on an $8–18 base) is an arithmetic fact, and
(iv) is the only rule in the set that removes $653 of realised loss while touching no winner — but
it must be justified on the sizing arithmetic (§3.3) and the clip distribution (§2.2), not on the
claim that the price band is fine elsewhere.

### Top three defects across both reports

1. **FATAL — toxicity §6 power analysis.** `1.2533/√min(n₁,n₂) = 0.103` is the **null** SE, used as
   the SE at the achieved AUC. Correct value ≈ **0.028**; the "~10,719 legs / ~5.2 years /
   factor of ~26" planning table is off by ~14× on n (correct: **~800 legs, ~2.4 months**), and it
   is the sole basis for recommendation 1 and for "do not build a fill-toxicity model."
2. **FATAL — kelly §4 vs §7.** The same rule change (`kellyEnabled 1→0`) is priced at **+$28.06**
   (as a leg-blocker, §4) and at **+$595.99** (as a re-sizer, §7). Live code proves it re-sizes and
   does not block. §4's table row and the "+$28.06" headline must be withdrawn — and with them the
   claim that a $18 clip cap is the better lever.
3. **MATERIAL — toxicity §3 adverse selection.** The headline 49.7pp filled-vs-unfilled gap is
   ~80% an artefact of anchoring the mark at a limit price the unfilled legs never reached.
   Re-anchored at `intentPrice` the gap is **10.1pp** (0.5–3h) and **10.2pp** (6–24h). The effect is
   real and ~4σ, but "strongly adversely selected" and `AUC 0.288 — dramatically worse` do not
   describe it.

*(Read-only throughout. No database row modified, no RuleSet written, no commit, no edit to either
audited report or script.)*
