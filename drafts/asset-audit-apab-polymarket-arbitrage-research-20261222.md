# Asset audit — `IgnacioBolivarCenteno/polymarket-arbitrage-research` (APAB) (2026-12-22)

**Verdict: ⚪ ADOPT THE FINDING AND THE BENCHMARK, not the code.** MIT, 463 files, 221 test files,
real author (a physicist, 5 repos), commits co-authored by Opus 5.6 — and it is the strongest
external confirmation of what our own book already said: **logically-guaranteed baskets on Polymarket
are real and do not pay for a small operator.** It also ships the one thing we do not have — a
**labelled relationship-discovery benchmark (30 groups / 180 markets / 102 gold relationships)** and
a **three-way protocol for measuring a judge's own error rate**.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-apab-polymarket-arbitrage-research-20261222

*(The same 04:33Z scan's other two NEW repos are clones of other projects — `mergekhanconcentrate/vqyvvj`
= `lein3000zzz/polythought-go` + `SIGNALS.md`, already audited 2026-10-29; `LeopardDetonate/iatbux` =
`mbordash/DRADIS` + `SIGNALS.md`. All three carry `https://194-242-56-10.sslip.io/m/gh` in every file
and on the owner bio — the same clone+promo campaign as 2026-12-21, pending ask `rec-75c080bcfbe1`.)*

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **MIT** ✓ |
| Provenance | created 2026-12-18T03:05:30Z, pushed 2026-12-22T01:05:50Z (last commit: "README: lead with the question and the findings", `Co-Authored-By: Claude Opus 5.6`) |
| Size | 463 tree entries, ~3.2 MB: `src/apab/` 138 files, `tests/` 221 files, `docs/` 23, `benchmarks/` 33, `results/` 22, `rust/` 15 |
| Author | "Physicist. Computational research in physics and mathematics." — 5 public repos, 0★ |
| Mode | **paper only, by construction**: "a configuration that asks for live trading fails at load"; the README warns about Polymarket's geoblock |
| Claims style | every figure in `results/README.md` points at an unedited study output file in `results/observation-2026-12/` (20 files) — and it states its own refutation: three pre-set bars it missed |

## What it measured (5.5 days, 5–10 Dec 2026, one laptop, no restart)

- 52,673 relationships in the catalog, ~35,000 followed over ~236 WebSocket connections, 61 M feed
  records archived; **153,186 arbitrage windows on 1,331 relationships** (a window = a basket that
  costs less than the least it must pay, **after taker fees**).
- **88.7% of the opening profit sat on relationships a verifier model (Claude Opus, "the judge")
  rejects**; only 0.5% on relationships accepted without reservation. A wrong relationship looks
  exactly like free money.
- Acceptance falls monotonically with the size of the apparent gap: under 0.25% → **96.1%** accepted;
  0.5–1% → 82.1%; 1–2% → 49.7%; 2–5% → 14.1%; 5–10% → 5.9%; **over 10% → under 1%**.
- Judge reliability, three independent ways: 321/331 accepted on an unbiased stratified sample
  (97.0%, 95% CI 94.5–98.4); **343 accepted relationships resolved, none against the accepted logic**
  (upper 95% bound on error 0.87%); 404 simulated positions paid out 18,930 USDC on 18,837 USDC cost,
  none at a loss.
- **Speed**: half of the accepted windows last **under 0.24 s**, three quarters under 4.3 s; total
  opening profit over the whole period = **1,495 USDC** at ~1,000 USDC per basket. Reaction time
  only matters **below 0.2 s**: a 5 s reactor and a 0.2 s reactor earn the same (~2.2%/month on
  5,000 USDC ≈ 110 USDC, and it does *not* grow with capital). Best case — instant, every
  relationship judged beforehand: **8.6%/mo on 1,000 (86 USDC), 7.4% on 5,000 (369), 2.6% on 20,000
  (527), 0.7% on 100,000 (717)**.
- **Capital gets stuck**: the cheap offer vanishes, the sell side doesn't move; only 64% of simulated
  positions could be sold back at cost and then after a **median 3.8 hours** — the rest wait for
  resolution, weeks to months. Held-to-resolution cross-event windows: half return **under 1.5%/yr**,
  three quarters under 3.3% (less than a deposit).
- **Why it stopped**: three bars set before the final study, all missed — 500 USDC/mo bar vs 109–172
  measured; cross-event 94–151; fast-colocated-trader bar 5,000 at 20k capital vs 527. Also: ~2,000
  new relationships appear per day and a judge call costs ~$0.067 → ~$4,000/mo to judge them all.
  "One wrong verdict on a relationship costs about a month of the profit shown."
- **Left unmeasured by the author**: posting resting orders at the basket's prices (maker) instead of
  taking offers.

## Fit against our own book — same answer, 153k windows instead of 77 markets

| Our measurement | Their measurement |
|---|---|
| complete sets **0/77 at parity**; NegRisk basket −2.20¢ | 153,186 windows, 88.7% of the profit on relationships the judge rejects |
| "the list is not the outcome space" (unfilled option slots, 12-19 audit) | acceptance 96% at <0.25% gap → <1% above 10% |
| kalshi-pm-btc pair read GATE FAIL (net −0.0227/−0.0237) | reaction-time floor 0.2 s; total profit 1,495 USDC over 5.5 d |
| our ML lane: JEV AUC 0.5109 vs price 0.6247 | a judge is needed because a wrong relationship looks like free money; and its own error rate has to be measured |

## What is worth keeping

1. **`benchmarks/discovery/gold_v1.json` + `gold_v2.json` (479 KB / 471 KB)** — labelled ground truth
   for "are these markets logically tied?": gold_v2 = 30 groups / 180 markets / **102 gold
   relationships** (no sports), sampled with a fixed seed, minimised for redundancy, plus traps;
   `replies.tar.xz` lets the scorer be reproduced **with no model call**. Headline: the code layer
   alone finds 72% of gold items; +2 Haiku runs 95% with no mistake; one Sonnet run 98%; one Opus run
   100%. That is an outside grader for the matcher work already sitting on our approvals page
   (`rec-d2bcbf2dffc8` guard taxonomy, `rec-e1d9fde156e5` unfilled-slot mode, `rec-98929c4cffa8`
   structured-signature matcher) — and for any LLM proposer we ever point at markets.
2. **The judge error-rate protocol**: (a) acceptance on an *unbiased stratified* sample with a CI,
   (b) resolved-outcome refutations with a binomial upper bound, (c) payout simulation on accepted
   relationships. Three independent ways, all reported. This is the template our ML-lane gates lack —
   our AUC/Brier bars say the model is not better than price, but we have no published protocol for
   "how wrong is the judge".
3. **The gap → acceptance prior**: the bigger the apparent gap, the likelier the relationship is
   simply broken (2–5% gap → 14% accepted; >10% → <1%). Cheap, testable filter for any future
   cross-venue or complete-set candidate.
4. Their unmeasured maker variant is the one door left open — and it is the lane we have shadowed
   (maker safeguards, spread floor), not the taker lane.

## Honest caveats

**Revision note (2026-12-22, later the same day): the suite was attempted and could NOT be completed —
recorded here rather than left as "did not run".** Cloned `--depth 1`, installed with
`uv sync --extra dev` (pyproject has `[project.optional-dependencies] dev`), **197 test files / 4,584
collected tests**, and **no `.github/workflows` — this repo has no community CI**, so a green run would
have been mine alone and the author's suite is unverified upstream. Three runs (plain; `--timeout=45`;
`--timeout=30 -k "not discovery and not observe and not ws"`) each **stalled at 28–30 % on an asyncio
test and aborted the session** (`pytest-timeout` thread method takes the session with it). So there is
**no pass/fail pair** — the suite does not complete in this environment and nothing here should be read
as a green suite.
One real environment trap found and fixed while trying, worth recording because it fakes a broken repo:
a Hermes-pinned `PYTHONPATH` (a **python3.14** site-packages) shadows the project's numpy on a 3.12 venv,
giving `No module named 'numpy._core._multiarray_umath'` — a pure path collision. `env -u PYTHONPATH`
fixes it; the failure is the environment's, not the donor's.

- I read the README, `results/README.md`, the benchmark files and the tree; I did **not** run the code
  (221 test files, unknown dependency weight; the numbers above are the author's, each traced to a
  file in `results/observation-2026-12/`).
- Their judge is a Claude model grading model proposals; its 97.0% acceptance is measured on 331
  sampled relationships, not on the whole catalog.
- One run, one laptop, 5.5 days, December 2026 — no competitor modelled, paper prices, and the
  author says so.
- Their profit figures are for Polymarket-only complete sets/negrisk baskets; the cross-venue
  Kalshi leg is out of their scope (we have measured that separately: GATE FAIL).
