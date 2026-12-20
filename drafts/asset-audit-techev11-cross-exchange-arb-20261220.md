# Asset audit — `techev11/Cross-Exchange-Prediction-Market-Arbitrage-Detection-Kalshi-and-Polymarket-` (2026-12-20)

**Verdict: 🔴 DROP the code (no licence, read-only), ⚪ TWO concepts worth stealing — and its own
README admits the gap that kills its edge.** A "Big Data Final Project" that is, for coursework, a
disciplined implementation: real WebSocket books, a top-of-book size gate, a freshness model, an
"Other"-bucket guard, and **136 passing tests**. It also ships **COST_BUFFER = 0.0** with the
comment *"Zero means gross results, not fee-adjusted profit"* — so every candidate it surfaces is
gross of fees, which is the one number this project has already measured away.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-techev11-cross-exchange-arb-20261220

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **none** (`license: null`) → all rights reserved, read-only |
| Provenance | created 2026-12-20T00:04:36Z, 2 commits, 9 min apart ("project commit" → "Update README.md") |
| Size | 133 files, 929 KB compressed / 2.1 MB on disk, **4,425 LOC Python** + React/TS dashboard |
| Stack | Kafka (`confluent-kafka`), Spark (`pyspark`), `sentence-transformers` embeddings, Parquet, WebSockets, Node/Vite |
| Shape | team coursework — `Backups/` holds five personal snapshots (`pratyush_backend`, `ayaan_dashboard`, `Cleanup`, `initial code`, `exploratory analysis`), squashed into one commit |
| CI | **no workflow** in the repo |
| Docs care | README is precise about what each stage does and what it does not verify |

## The pipeline (as implemented)

`events.py` discovers event pairs by title/subtitle similarity → `markets.py` picks the best
Polymarket match per Kalshi contract **above 0.9 cosine similarity** and writes the Kalshi ticker
next to separate Polymarket YES/NO token ids → `quotes.py` seeds prices **once** over REST and then
exits (no repeating REST timer, by design) → `market_tracker.py` subscribes WebSockets and publishes
`market-ticks` → `live_quotes.py` compares **both directions** (Kalshi YES × Polymarket NO and the
reverse) → `kafka.py` upserts Parquet → React board. Defaults: 2,000 events per exchange, 10 event
pairs.

## The arithmetic, in source

- `total_cost = ask_yes_A + ask_no_B` → `spread = 1.0 − total_cost`
- `size = min(ask_size_yes, ask_size_no)` — **top-of-book only**, and a candidate needs it > 0
- `adjusted = spread − COST_BUFFER`, **COST_BUFFER = 0.0** (`settings.py:33`) —
  "Optional combined fee/slippage allowance… Zero means gross results, not fee-adjusted profit."
- freshness: `MAX_PAIR_FETCH_GAP_SECONDS = 30`; a placeholder quote is stamped at epoch so it can
  never outrank a delayed valid snapshot; missing prices stay blank, not zero; a quiet streamed book
  stays valid while both connections confirm continuity (`stream_connected` + health age)
- `compatible_outcomes()` (`helpers/matching.py`) rejects a **named outcome paired against an
  exchange's "Other" bucket** — the one completeness guard in the repo

## Their own sample, measured

`Backups/initial code/contract-candidates.json` — 35 presidential pairs scored:

- **33 of 35 clear the 0.90 threshold**; every row is `status: "needs_review"`
- the top matches are genuinely the same question: Kalshi *"Who will win the next presidential
  election?"* / YES **Abdul El-Sayed** vs Polymarket *"Will Abdul El-Sayed win the 2028 US
  Presidential Election?"* — same candidate both sides (cos 0.9711)
- the **rules text is not the same contract**: Kalshi — *"If Abdul El-Sayed is the next person
  inaugurated as President for the term beginning in 2029"*; Polymarket — *"resolve to the person
  who wins the 2028 US Presidential Election… resolution source is the Associated Press, Fox News,
  and NBC… if all three sources haven't called the race for the same candidate by the inauguration
  date (January 20, 2029) this market will resolve based on who is inaugurated."* Median word
  Jaccard between the two rules texts across the 33 pairs: **0.077**. In the ordinary case they
  agree; the divergence lives in the contested/withdrawal branch — the tail where an arb holds the
  bag. The README says exactly this: *"Similarity does not verify settlement rules."*
- `needs_review` is **not in the live path**: `markets.py` publishes every pair above the 0.9
  similarity threshold, and the dashboard ranks `spread_after_buffer` over all of them.

## Test suites — I ran both

```
ETL Pipeline/tests   python3 -m unittest discover -s "ETL Pipeline/tests" -p 'test_*.py'   → 71 tests OK  (3.27 s)
dashboard            PYTHONPATH="$PWD/ETL Pipeline" python3 -m unittest discover -s dashboard -p 'test_server.py' → 65 tests OK (5.36 s)
```

**136 tests (71 + 65), 0 failures, 0 skips.** They are mocked (no Kafka, no Java, no network), so this
is evidence of code hygiene, not of a working live pipeline. **The dashboard command the README
prints fails from the repo root** with `ModuleNotFoundError: No module named 'helpers'` unless
`ETL Pipeline` is on `PYTHONPATH` — a doc/packaging defect, not a logic one.

## Fit table vs our roadmap

| Their component | Verdict | Why |
|---|---|---|
| ETL / Kafka / Spark / React stack | ❌ not portable | we already own a Kalshi tape (~195 MB) + keyless venue reads + Parquet snapshots; and the repo is unlicensed |
| WebSocket book capture | ❌ already ours | `kalshi-tape` lane; our `data/kalshi-tape` is the longer history |
| `spread = 1 − (ask_yes + ask_no)` | ⚪ we have it, at a higher standard | our scanners use cumulative VWAP depth, not top-of-book; theirs is `min(size)` at the touch |
| `compatible_outcomes()` — named-vs-"Other"-bucket guard | ⚪ **cheap idea** | our code has no "Other"-bucket guard in any cross-venue path (grepped `src/` + `scripts/`: the "other" hits are category buckets in `rules.ts`, not settlement buckets). One line of defence if we ever put a cross-venue scanner back |
| "Quiet price stays valid while connection health is confirmed" | ⚪ idea | a distinct, correct staleness model (heartbeat, not price-change) — worth remembering for any websocket-fed reader |
| The arbitrage premise itself | ❌ refuted here | see below |

## Why the premise does not survive contact with our book

They detect a cross-venue **YES on one venue + NO on the other** costing **< $1** — gross. We have
measured that trade four ways:

- complete-set parity: **0 of 77 markets at parity** (Fed Jan basket −2.20¢)
- `kalshi-pm-btc-pair-read-20261217.json`: GATE FAIL — fatal-oracle rates 0.0139 / 0.0070, venue
  touch skew median 98 ms, direction-A net median **−0.0227**, direction-B **−0.0237**
- `asset-audit-crossarb-20261213.md`: never trust a cross-venue edge until both legs are confirmed
  single-condition with identical settlement criteria — and their 0.9-similarity matcher has no
  compound-question gate at all beyond the "Other" bucket
- the fee wall: with `COST_BUFFER = 0.0` the printed spread is gross. At our proxy rates a
  Kalshi-taker + Polymarket-taker pair pays roughly 3–7¢ of fee on a $1 basket, against a top-of-
  book spread that is usually a fraction of that. The repo's own comment concedes it.

Its own design is a clean screener for a candidate class we have already falsified, which makes it
useful as *confirmation*, not as a lead.

## Honest caveats

- I ran the suites and read the comparison code; I did **not** run the live pipeline (needs Kafka +
  Java + Node + `sentence-transformers`/torch, and it would hit the same two public APIs we already
  poll — no new information).
- I did not verify their Spark event-similarity step against the venue APIs; the 35-pair sample is
  their own artifact, and 33/35 ≥ 0.9 may not extrapolate past the one event it covers.
- `wikipedia`-class noise: the repo name overstates the scope — it is a detection dashboard for one
  paired class (Kalshi ticker ↔ Polymarket YES/NO tokens), not a general arbitrage engine.
