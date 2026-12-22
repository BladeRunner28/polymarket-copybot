# ML lane — active-learning / self-inference loop (design)

**Date:** 2026-12-22 · **Author:** subagent · **Status:** design + read-only prototype (`scripts/ml-active-query.py`)
**Reads only.** No trade placed, no RuleSet written, no exchange API called, no `recommend.py` run.

---

## 0. TL;DR answer to the operator's question

> Does the ML bot need MORE DATA (label supply), or does it need to make its own inference calls to decide what to learn from?

**Neither is the binding constraint today.** Labels are *free and automatic* — they are market
resolutions, and they accrue at ~21 resolved legs/day with a median decision→label latency of
**1 day** (p90 21 days). The binding constraint is **model quality**: every non-price signal tried
so far loses to the entry price (fitted ridge C1–C3, copyScore AUC 0.56, JEV AUC 0.51, vs price
AUC 0.63–0.73). Active query selection only pays off *after* a model clears the price bar on the
labels that already arrive for free; running it on a worse-than-price model selects the model's
own wrong regions and amplifies the bias. The cheapest first experiment is therefore **not**
active learning — it is (a) refitting the 2-month-stale model on the labels that already accrued,
and (b) a price-anchor A/B to find whether *any* feature adds ranking information above price.

---

## 1. Where the labels come from, and their latency (real numbers)

**Source.** The label is `y_net_entry = 1[pnl_net_entry > 0]`, stamped the instant a `PaperTrade`
reaches `status IN ('closed','resolved')` (`scripts/export-training-data.ts`, joined
`PaperTrade ⋈ DecisionJournal ⋈ ObservedTrade`, fee-aware, ex-ante knowable cost). The daily chain
(`scripts/ml-daily.sh` → `backfill-copy-labels` → `export-training-data` → … → `ml1-gate-read`)
regenerates it nightly. **There is no human/manual labelling step** — the "label" is the market
resolving, and it arrives whether or not the bot does anything. That fact reframes the whole
"active learning" question: there is no label budget to buy.

**How many ML-1 labels exist.** `training_data.csv` = **6,818 rows, 100% labelled** (`terminal_at`
present on all 6,818; the export only emits closed/resolved positions).

**How fast they accrue.** ~**21 resolved legs/day** over the last week (export row count
6,696 → 6,802 across 2026-12-17→21). By resolution month the supply is *declining*: Jul 892 →
Aug 1,934 → Sep 1,634 → Oct 1,011 → Nov 825 → Dec 522. The tail of long-dated markets means the
*steady-state* accrual is lower than the summer peak and skews increasingly long.

**How long between a decision and its outcome label** (measured on all 6,818 rows,
`terminal_at − decision_at`):

| latency | days |
|---|---|
| median | **1.0** |
| p75 | 2.0 |
| p90 | **21** |
| p95 | **62** |
| max | 155 |
| mean | 8.2 |

Share of labels arriving after >30 days: **8.6%**; >60 days **5.2%**; >90 days **3.3%**.

**The two populations are very different:**
- **Short-TTR sports** (the model's in-distribution population, TTR 3–30h): resolves in ~1 day.
  `observe-log.jsonl` has 12,788 scored observations of which **12,722 (99.5%) are already
  settled** after ~2 months — median decision→label ~1 day.
- **Long-dated book** (politics/weather/macro): **270 `PaperTrade` rows are still `open` with a
  median age of 136 days** (p75 159d). The JEV shadow shows the same: 71,480 candidates, only
  42,270 (59%) resolved. This is the weeks-to-months latency the operator is feeling.

**The crux, stated precisely:** latency is *bimodal*. ~90% of decisions get a label within ~21
days; a long tail (and the currently-open 270 legs) takes 1–5 months. Active-learning machinery
does not change this — it only chooses *which* unresolved examples deserve attention during the
wait.

---

## 2. The selection rule — what to query, when

Pre-registered scoring function (implemented in `scripts/ml-active-query.py`). For an unresolved
candidate scored by the model with win-probability `p` and a price-implied probability `q` for the
*same side* (`q = yesPrice` for YES, `1 − yesPrice` for NO):

```
U(p)  = −p·ln p − (1−p)·ln(1−p)          # uncertainty (entropy; max ln 2 at p = 0.5)
D(p,q)= |p − q|                          # disagreement with the price
S     = U(p) · D(p,q)                    # composite: expected-information-gain proxy
```

**Why not pure uncertainty.** Max-entropy sampling (query where `p ≈ 0.5`) has no price reference:
on a market where the model *agrees* with the price, the label teaches the model nothing it cannot
already get for free by reading the price. It also concentrates budget on the model's most confused
regions, which is exactly where a biased model is least trustworthy.

**Why not pure disagreement.** Max-`D` sampling is just "where the model is most confident it
beats the market" — that is the *trade* signal, not an *acquisition* signal, and on a model worse
than price it selects the model's own errors.

**Why the product.** A label is worth acquiring iff the model is **uncertain** (so it will move)
**and** disagrees with the cheap prior (so the move has somewhere to go). `S = U·D` is the
single-model proxy for expected information gain (true BALD/EIG requires an ensemble the lane does
not have). Uncertainty-only (`S=U`) and disagreement-only (`S=D`) are emitted *beside* the
composite as ablation arms so a future read cannot cherry-pick the winner — the rule is fixed
before any result is inspected.

**Expected model change (alternative, kept in reserve).** The honest EIG analogue would refit on
the candidate's own label under both outcomes and score the parameter displacement
(`EMC = ‖θ(+label) − θ(−label)‖`). This is not in the v1 selector because it costs a refit per
candidate; it is listed here so the lane does not re-derive it later. It is strictly more
expensive than `S = U·D` and only warranted if the free version shows promise.

---

## 3. Budget — how many candidates/day, what it costs

- **Inference is free.** The model (`model-market.pkl`, logistic/LightGBM in `.venv-ml`) is **local
  CPU inference — $0/call**. `ml-observe-record.py` already scores *every* in-distribution
  candidate each cycle; there is no marginal cost to scoring more.
- **JEV (the self-inference arm) is also ~free or negligible:** local Ollama `qwen3.5:9b` answers
  all three questions in 1.1 s / 44 tokens ($0); via OpenRouter the Decisions API is $0.042 / 1M
  input tokens (≈$0.0002–0.001 per leg at a few hundred input tokens).
- **The real budget is operator attention and refit cycles, not dollars.** The selector therefore
  ranks the unresolved set and the operator decides the `K` per day; a sane default is
  **top-5–10 by `S`** for the daily watch digest, and **top-K by `S`** (default K=20) for the next
  model refit's *preferred* examples. `K` is a dial, not a cost.
- **Query cap = 0 while the model is worse than price.** If the pre-registered gate
  (`AUC(model) < AUC(price)` on the same rows — currently true for JEV 0.51 vs 0.63, and true for
  fitted C1–C3 vs C0) the selector **refuses to spend anything on the model's own signal** and
  falls back to uniform/price-anchored sampling. See §6.

**Expected gain per queried label.** There is no unit cost per label (labels are free), so "gain
per label" reduces to: *does fitting on `S`-selected examples beat fitting on a random same-size
sample on a forward holdout?* That is measured by the shadow in §4, not asserted here. The honest
prior is **low**: with 6,818 labels already available and the model losing to price, the marginal
label is worth near zero until a feature set is found that adds information above price.

---

## 4. Cheap, honest evaluation — the pre-registered shadow (fastest read)

**Which ledger.** The existing **observe-only recorder** (`data/ml/observe-log.jsonl`, 12,722
settled scored observations) is already the shadow: it records the model's full ranking on
candidates it has never trained on, with market-clustered bootstrap CIs. It is the natural host for
the query experiment — **no new ledger is needed**; the selector writes
`data/ml-active-query-20261222.json` and a nightly cron reads the query-selected subset's decile
economics off the same settlement join.

**What `n`.** Pre-register **n ≥ 50 newly-resolved legs per arm** (matching the ML gate's minimum),
with a market-clustered 95% CI on the difference. At the short-TTR accrual (~21 resolved legs/day,
median latency 1 day) that is reachable in **2–4 weeks** of fresh accumulation — the fastest honest
read the book allows.

**The decision rule (pre-registered, before any result).** Two arms, same holdout, same fee
accounting as `scripts/ml-ev.py`:

- **Arm A (query):** refit the model on the `S`-selected examples (top-K by `S` per day) plus the
  price anchor.
- **Arm B (random):** refit on a random same-size sample plus the price anchor.
- **Bar (price-only):** the incumbent; the model must beat *it*, not just beat Arm B.

**What refutes it.** Active selection is worthless iff **Arm A's out-of-sample AUC/Brier does not
beat Arm B's** on the same forward time-ordered holdout with a market-clustered CI excluding zero,
*or* Arm A does not beat the price anchor. Pre-registered verdict: if `AUC(A) ≤ AUC(B) + 0` (CI
overlaps 0) or `AUC(A) ≤ AUC(price)`, stop querying — the selector adds nothing.

**Why this is the fastest honest read.** Use the **short-TTR sports population** (median
decision→label = 1 day). Do **not** wait for the long-dated book: a decision made today on a
politics market is unreadable for weeks-months by construction, and no shadow can shorten that.
For the long-dated book the only fast signal is a *proxy label* (e.g. price drift over a fixed
24h horizon), which is itself a biased surrogate and must be named as such, never folded into
`y_net_entry`.

---

## 5. More data vs self-inference — the explicit answer

**The model does not have a data-supply problem. It has a signal problem.**

- Label supply is adequate and free: 6,818 labels, ~21/day, median latency 1 day. The model is
  **already training on all of them** and still loses to price.
- The trained model is **2 months stale** (`trained_through = 2026-10-19`), and the daily chain
  fits the *gate candidates* (C0–C3) but does **not** refresh the observe-only `model-market.pkl`
  — a cheaper, higher-leverage fix than any active-learning loop.
- Spending inference to *decide what to learn from* presumes the model has a learnable edge to
  allocate. It does not yet: JEV AUC 0.51, copyScore 0.56, fitted ridge C1–C3 all ≤ C0=price.

**Cheapest first experiment (3 lines):**
1. **Refit `model-market.pkl` on the 6,818 labels that already accrued** (close the 10-19 staleness gap) and re-run `ml-ev.py` / the observe read.
2. **Run the price-anchor A/B** (C0 = price vs any added feature) on the time-ordered holdout to find whether *any* feature — including sentiment — adds AUC above price; if none does, stop adding data.
3. **Defer the active-query loop** (already prototyped, read-only) until a refit clears the price bar; it then runs as the §4 shadow on the short-TTR population.

---

## 6. Risks — and how they are controlled

**Risk 1 — bias amplification.** Querying by disagreement (`D`) on a model *worse* than price
(AUC 0.51 vs 0.63) selects the model's most-wrong regions and reifies its errors; the training set
then concentrates on exactly the examples the model mishandles, and the model gets *more* confident
in its own bias. **Control:** the **query cap = 0** rule (§3) — the selector refuses to spend
anything on the model's own signal while `AUC(model) < AUC(price)`, and falls back to uniform or
price-anchored sampling, which is provably neutral.

**Risk 2 — selection bias in evaluation.** Query-selected examples are a non-random subset, so a
naive "did the model improve on its own queried set" read is self-confirming. **Control:** evaluate
only on a *fixed forward time-ordered holdout* the selection rule never sees (§4), and require the
selected-trained model to beat a *random* same-size sample — the difference is the entire point.

**Risk 3 — label latency invalidating the read.** If the shadow is run on the long-dated book, the
"honest read" takes months and drifts. **Control:** run the shadow on the short-TTR population
(median latency 1 day); for long-dated markets, use only a named proxy label (price drift), never
`y_net_entry`.

**Risk 4 — the model is already overfit to a stale era.** `trained_through 10-19` while base rate
moved 0.57 → 0.27. **Control:** refit before any query experiment; a query loop on a stale model
measures staleness, not selection value.

**Risk 5 — silent-failure parity.** The daily chain once returned `exit 0` regardless of step
failures. **Control:** the selector is a *pure read* that writes one JSON file and prints its
verdict; it does not gate, promote, or trade, so a failure is a missing file, not a wrong position.

---

## Appendix — prototype output (real, 2026-12-22)

`scripts/ml-active-query.py` → `data/ml-active-query-20261222.json`:

- Unresolved model-scored candidates: **40** (all short-TTR; the model does not score the
  270 long-dated open legs).
- Open (unlabelled) long-dated book: **270 legs, median age 136.4 days** — named, not scored.
- Top-5 by `S = U·D` are esports/sports legs with `p` (0.30) ≈ 0.07–0.12 below price `q` (0.41) —
  i.e. the model is *mildly* uncertain and *mildly* bearish vs price. That is exactly the set the
  bias-amplification guard would refuse to fund today.
