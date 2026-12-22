# Data-feed scout — 2026-12-21

Generated 2026-12-21T07:01:36 by `scripts/data-feed-scout.py`.

**This is a candidate list, not a recommendation set.** Per the research-agent rule, a
recommendation needs a decision rule; this script cannot write one. Reading order: the human
report interprets these candidates and carries at most four pre-registered proposals.

## Source health — 16/16 ok, 0 failed

| source | status | entries |
| --- | --- | --- |
| reddit:r/datasets new | ok STALE cache (840.0h old) after HTTP 404 | 25 |
| reddit:r/datasets top/week | ok STALE cache (1264.1h old) after HTTP 429 | 21 |
| reddit:r/datasets search: prediction | ok STALE cache (1008.0h old) after HTTP 429 | 25 |
| reddit:r/datasets search: sports | ok STALE cache (1176.0h old) after HTTP 429 | 16 |
| hf:sports results | ok HTTP 200 2B | 0 |
| hf:football fixtures | ok HTTP 200 1140B | 1 |
| hf:injury | ok HTTP 200 13979B | 12 |
| hf:betting odds | ok HTTP 200 11280B | 9 |
| hf:prediction market | ok HTTP 200 13993B | 12 |
| hf:news headlines | ok HTTP 200 10145B | 12 |
| hf:event dataset | ok HTTP 200 6539B | 12 |
| hf:polling | ok HTTP 200 5413B | 4 |
| hf:weather forecast | ok HTTP 200 12800B | 12 |
| hf:macro economic | ok HTTP 200 13088B | 12 |
| arxiv:arXiv q-fin.TR | ok HTTP 200 7303B | 3 |
| arxiv:arXiv stat.ML | ok HTTP 200 123448B | 58 |

## Candidates — 108 (17 eligible, 32 review, 59 ideas-only)

- **[eligible]** `rel=10` `lic=mit` — [Karmane/polymarket-prediction-markets-enriched](https://huggingface.co/datasets/Karmane/polymarket-prediction-markets-enriched) · 2026-12-18 · huggingface
  - matched: betting, event, sports
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=8` `lic=CC BY 4.0` — [[dataset] 1,309 viral events with 19,732 dated timeline events (CC BY 4.0)](https://www.reddit.com/r/datasets/comments/1xfammx/dataset_1309_viral_events_with_19732_dated/) · 2026-10-25 · reddit:r/datasets top/week
  - matched: event, odds, social
  - Reddit post — a LEAD only. Verify at the primary host before believing anything.
- **[eligible]** `rel=7` `lic=CC BY 4.0` — [[OC] Which sportsbooks 45 odds APIs carry: 135 books, Nov 2026 (CSV)](https://www.reddit.com/r/datasets/comments/1xm0d4a/oc_which_sportsbooks_45_odds_apis_carry_135_books/) · 2026-11-02 · reddit:r/datasets search: prediction
  - matched: odds, sports
  - Reddit post — a LEAD only. Verify at the primary host before believing anything.
- **[eligible]** `rel=7` `lic=CC BY 4.0` — [Free sample of UK and Irish bookmaker odds from OddsRelay, with outcomes matched across bookmakers (CSV, JSON)](https://www.reddit.com/r/datasets/comments/1xbu1fz/free_sample_of_uk_and_irish_bookmaker_odds_from/) · 2026-10-21 · reddit:r/datasets search: sports
  - matched: bookmaker, football
  - Reddit post — a LEAD only. Verify at the primary host before believing anything.
- **[eligible]** `rel=7` `lic=cc-by-4.0` — [aidancoit9203/tennis-betting-odds-closing-lines-dataset](https://huggingface.co/datasets/aidancoit9203/tennis-betting-odds-closing-lines-dataset) · 2026-12-21 · huggingface
  - matched: betting, tennis
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=7` `lic=cc-by-4.0` — [aidancoit9203/cs2-betting-odds-dataset](https://huggingface.co/datasets/aidancoit9203/cs2-betting-odds-dataset) · 2026-12-21 · huggingface
  - matched: betting, esports
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=7` `lic=cc-by-4.0` — [aidancoit9203/valorant-betting-odds-acs-dataset](https://huggingface.co/datasets/aidancoit9203/valorant-betting-odds-acs-dataset) · 2026-12-21 · huggingface
  - matched: betting, esports
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=7` `lic=cc-by-4.0` — [aidancoit9203/esports-betting-odds-dataset](https://huggingface.co/datasets/aidancoit9203/esports-betting-odds-dataset) · 2026-12-21 · huggingface
  - matched: betting, esports
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=7` `lic=cc-by-4.0` — [aidancoit9203/ufc-betting-odds-props-dataset](https://huggingface.co/datasets/aidancoit9203/ufc-betting-odds-props-dataset) · 2026-12-21 · huggingface
  - matched: betting, ufc
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=7` `lic=cc0-1.0` — [aidancoit9203/esports-betting-odds-cross-title](https://huggingface.co/datasets/aidancoit9203/esports-betting-odds-cross-title) · 2026-12-08 · huggingface
  - matched: betting, esports
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=7` `lic=cc0-1.0` — [aidancoit9203/mma-betting-odds-multi-promotion](https://huggingface.co/datasets/aidancoit9203/mma-betting-odds-multi-promotion) · 2026-12-08 · huggingface
  - matched: betting, ufc
  - licence read from the dataset card (never guessed)
- **[eligible]** `rel=5` `lic=cc-by-sa-4.0` — [electricsheepafrica/africa-mauritius-register-polling-stations-constituency-and-local-governmen-55a16058](https://huggingface.co/datasets/electricsheepafrica/africa-mauritius-register-polling-stations-constituency-and-local-governmen-55a16058) · 2026-08-11 · huggingface
  - matched: forecasting, polling
  - licence read from the dataset card (never guessed)
