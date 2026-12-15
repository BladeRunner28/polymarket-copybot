# Asset audit — `nextBillyonair/SwingState` (2026-12-14)

**Verdict: ❌ DROP — a well-built prospective LLM-forecasting benchmark, but nothing fits our book and there is no component to adopt.** Its only transferable content is evaluation hygiene we already follow, and its dataset is a single resolved 2026 U.S. election.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-swingstate-20261214

---

## What it is

Data + paper release for arXiv:2612.17741 (*SwingState: Benchmarking How AI Forecasters Search,
Revise and Commit to Decisions*; Watson, Cho, Huyen, Jabarian, Mireshghallah). Seven LLMs forecasted
all 506 U.S. House/Senate/governor races across five weekly waves (Oct 6 – Nov 3, 2026), with the
Polymarket price recorded at the moment of each forecast. Everything is prospective (forecasts
frozen before Election Day; all 506 races resolved 2026-12-13). Headline from the README table:
Polymarket's Brier loss (×100, lower better) is **3.51** on all races and **15.52** on the 57
preregistered competitive races (market price 20–80%); the best of the seven LLMs reads **4.37**
all-race and **20.15** competitive (worst: 5.03 / 23.26). Market price beats every LLM on
calibration; accuracy is roughly tied (Polymarket 94.9% vs best LLM 94.7%).

## Anatomy that drove the verdict

| Fact | Value |
|---|---|
| Licence | **CC BY 4.0** for the authors' work (code, docs, derived fields, figures) — `LICENSE` + `NOTICE.md`; **carve-outs**: search excerpts/titles (Exa), Polymarket prices/contract text/resolutions, Cook Political Report ratings, and model outputs keep their third-party/provider terms |
| Stars / forks / issues | ★7 (API today; weekly radar said 6) · 0 · 0 |
| Activity | created 2026-12-02, pushed 2026-12-14, 8 commits total (paper → data release PR → citation fixes) — release-style, not a library under development |
| Size | 26 files; `.parquet` 71.2 MB / 4 files (searches 59.6 MB, counterfactuals 7.0 MB, episodes 6.1 MB, polymarket 113 KB), `.csv` 732 KB, `.ipynb` 138 KB, `swingstate.py` **9,941 B**, PDF 2.46 MB |
| Declared scale | 506 races × 5 waves × 7 models = **17,710 episodes** (exact arithmetic check ✓), 121,236 forecasts (56,645 main path + 64,591 experiment), 23,465 executed searches + 1,050 unsent plans, 66,238 counterfactual replays |
| Tests / CI | **no tests**, **no CI**, no lockfile, no env example — the code is a 10 KB pandas loader plus a worked notebook |
| Keys / telemetry | none required, none described (the dataset is static) |

## Verified machinery

- **Scale consistency.** `506 × 5 × 7 = 17,710` matches the README's episode count exactly; the
  repo tree carries the four parquet tables, `elections.csv`, `experiments.yaml`, `prompts.yaml`
  and the loader the README describes. I read the loader (`swingstate.py`: `elections()`,
  `episodes()`, `counterfactuals()`, `polymarket()`, `searches()`, `trajectory()`, `results()`,
  `compare()` — plain pandas/parquet joins, no hidden pipeline).
- **Design claims are structural, not prose-only.** `polymarket.parquet` stores both `daily` closes
  and `at_forecast` quotes taken when models forecast; `episodes.parquet` carries `as_of_utc`
  information cutoffs and the four steps (`pre_search`, `price_only`, `post_search`, `post_price`);
  `experiments.yaml` enumerates 24 controlled-change experiments with arms/steps. This is a genuine
  look-ahead-free prospective record.
- **No execution.** Cron mode forbids cloning/installing/running candidate code; I did not run the
  loader or the notebook. The headline numbers are read from the repo's own README table and are
  not independently recomputed here (the underlying files are on GitHub; no release assets).

## Fit table against our stack

| Component | Fit | Card / gap |
|---|---|---|
| Prospective evaluation design (frozen `as_of_utc`, price-at-forecast recorded, preregistered competitive cohort, paired counterfactual arms) | ⚪ **concept only** — our ML/sentiment lanes already carry this doctrine (era splits, price baseline, bot-vs-blind matched bases); nothing to add | `ml-doctrine-time-and-era-splits` (In Progress), `phase-ml2` (Backlog) — no card asks for an external election benchmark |
| Dataset (506 U.S. races, 7 LLMs, 121,236 forecasts) | ❌ **not portable** — election domain, single resolved event; outcomes are public since 2026-12-13, so it is not a clean holdout for any future model, and it is not our markets (sports/esports/crypto/copy lane) | none |
| LLM search/forecast pipeline | ❌ **not portable** — our DeepSeek research bot and local-LLM sentiment lane are separate systems; this is a paper harness, not a reusable library | none |
| Loader / notebook | ❌ **not a component** — 10 KB pandas convenience wrapper; we would not vendor it | none |

## Integration proposal

**None.** No ask, no card, no dependency, no adoption path. The one useful sentence for our own
notes is corroboration: in the only clean prospective head-to-head here, **the market price beat
every frontier LLM on Brier** (3.51 vs 4.37–5.03), which supports keeping price as the baseline in
our ML/sentiment lanes rather than treating LLM forecasts as an alpha source.

## NOT-portable list

- Election-specific data (U.S. midterms 2026, all resolved) — wrong domain and no forward use.
- The paper's LLM/search harness (Anthropic/OpenAI/Google calls; third-party content carve-outs) —
  our stack does not call these and the model outputs are not CC BY.
- The loader and notebook — a read-only convenience shim over static parquet.

## Honest caveats

- **Not executed**; no tests/CI exist to run. The loader was read, not run.
- **Announced follow-ons are unverified.** The README says the release "will" also go to Hugging
  Face, Harbor and Prime Intellect, but the HF section is commented out in the README and no
  release assets exist today. Mark any future HF dataset `unverified` until it resolves.
- **Third-party terms.** CC BY 4.0 covers the authors' work; page excerpts, Polymarket data, Cook
  ratings and model outputs keep their own terms per `NOTICE.md`, so the dataset is not
  blanket-CC-BY.
- **Single-event design.** 506 races over 5 weeks is one domestic election cycle; results say
  nothing about sports/esports/crypto markets that carry our copy funnel.

---

Registry/card block applied to `data/roadmap.json` → `phase-ml2` (see that card's `note`):

```
AUDIT INPUT (2026-12-14, drop; drafts/asset-audit-swingstate-20261214.md):
external prospective LLM-forecasting benchmark (arXiv:2612.17741; CC-BY-4.0 with third-party
carve-outs; ★7; 26 files; 71 MB parquet; 9.9 KB pandas loader; no tests, no CI, 8 commits).
Seven LLMs forecasted 506 U.S. midterm races x 5 weekly waves with the Polymarket price recorded
at forecast time; all resolved 2026-12-13. Headline: Polymarket Brier 3.51 (competitive 15.52)
beats every LLM (4.37-5.03 all races; 20.15-23.26 competitive). Nothing adopted: election-only
data, no component, no fit with our markets; corroborates price-over-LLM baseline for this lane.
No ask raised.
```
