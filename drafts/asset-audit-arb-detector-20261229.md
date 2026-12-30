# Asset audit — buzzzed/arb-detector — 2026-12-29

**Verdict: DROP. I ran its own code against live venues: it matched 6 pairs, flagged all 6 as arbitrage, and every
one is two different questions — the top "arb" claims 82.62 % profit where the true net under the venue fee law is
−$0.91 per contract.** 9 files (one 353-line `main.py`), no `LICENSE` (`license: none`), **no tests**, 5 commits
(2026-05-21 → 2026-12-29), 0★. Candidate from `copybot-edge-scan` 2026-12-29T21:26Z. IOC screen clean (exit 0).

"Real-time Kalshi × Polymarket arbitrage detector: matches contracts across both prediction markets and flags
fee-adjusted arbitrage on a live FastAPI + SSE dashboard." It only reads public endpoints (Kalshi
`api.elections.kalshi.com/trade-api/v2`, Polymarket `gamma-api`), so it was safe to execute.

## The live measurement (its own functions, 2026-12-29)

```
kalshi markets fetched 90  → normalized 24   (66 dropped: volume < 10)
polymarket markets 500 raw → normalized 469  (binary-only filter)
matched_pairs 6            → flagged_arbs 6   (MATCH_THRESHOLD 0.28)
```

| sim | claimed profit | true net per contract | Kalshi side | Polymarket side |
|---|---|---|---|---|
| 0.369 | **82.62 %** | **−$0.91** | "Will Elon Musk visit Mars in his lifetime?" | "Will Elon Musk be richest person on December…" |
| 0.305 | 59.27 % | −$0.85 | "Vermont House Essex-Caledonia winner? (2028)" | "Will Byron Donalds win the 2028 Republican pr…" |
| 0.318 | 51.90 % | −$0.79 | "Wisconsin Assembly District 94 winner? (2028)" | "Will Kamala Harris win the 2028 Democratic pr…" |
| 0.288 | 29.11 % | −$0.35 | "8.0 magnitude earthquake in Japan before 2030?" | "U.S. agrees to a new trade deal with Japan before 2027?" |
| 0.300 | 9.04 % | −$0.13 | "Will the US have universal health care? Before Jan 1, 2029" | "Will the US recognize Palestine before 2027?" |
| 0.335 | 0.32 % | −$0.02 | "Who will be the world's second trillionaire?: Changpeng Zhao" | "Will Trump meet with Changpeng Zhao in 2026?" |

**0 of 6 survive** a 0.3 % bar under `ceil(0.07·C·p·(1−p))` (Kalshi) + `rate·C·p·(1−p)` (Polymarket). This is the
**fifth** cross-venue donor in seven days to emit non-equivalent pairs (after Ong-pogs, cutupdev, R7lab, arbedge).

## Why it produces them — the mechanism, named

1. **The stopword list deletes the words that decide the question.** `_STOP` removes `reach, exceed, fall, rise,
   before, after, during, end, year, month, week, day, win, lose` — i.e. every threshold and every deadline. Two
   contracts with different strikes or different cut-off years normalize to the same token set. `MATCH_THRESHOLD
   = 0.28` on `0.60·jaccard + 0.40·SequenceMatcher` then pairs them.
2. **The profit formula assumes a $1 payout for holding two legs of different questions.** `profit_b = min(1 −
   cost_b, 1 − 0.07·(1 − K_N) − cost_b)` is only meaningful if the two contracts resolve on the same event. Any two
   cheap unrelated contracts sum below $1, so the "arb" is manufactured by arithmetic. That is where 82.62 % comes
   from: a 2¢ Kalshi leg plus a ~15¢ Polymarket leg.
3. **Both fee models are the wrong shape.** `KALSHI_WIN_FEE = 0.07  # 7 % of net profit, deducted at settlement`
   → their charge is `0.07·(1−p)` against a true `0.07·p·(1−p)`: **over-charges by 1/p** (2× at p=0.5, 10× at
   p=0.1) and books it at settlement when the venue charges it at entry and ceils per order.
   `POLY_TAKER_FEE = 0.02  # 2 % taker fee on trade value` → flat 2 % of price against `rate·(1−p)`, which is
   3.5 % of price at p=0.5 with rate 0.07 and 0.7 % at p=0.9 — wrong in both directions depending on price.
4. **The Polymarket leg is not a quote.** `_norm_poly` sets `yes_ask = yes_bid = outcomePrices[yes]` from **gamma**
   — a cached price used as both sides, never a CLOB book read. Even a true pair would not be executable at the
   printed number, and there is no depth/size term anywhere.
5. **`MIN_ARB_PROFIT = 0.003`** flags at 0.3 % guaranteed profit — inside tick and fee noise (our probes: min
   `ask(YES)+ask(NO)` 1.0010 Polymarket, 1.0005 Kalshi; the fee-aware logic-arb probe found 0 instants ≥ 1 % net over
   576 markets / 1,760 books).

## The silent-failure shape (same class as our own 12-24 defect)

Both fetchers do `except Exception: break` and return a short list; `_poll` stores `_state["error"]` but **`/health`
always answers `{"status": "ok"}`** and `/api/pairs` never exposes the error, `kalshi_n: 0` included. An outage
renders on the dashboard as *"0 pairs, no arb"* — indistinguishable from a quiet market. That is exactly the defect
our own self-audit found and fixed in `scripts/pm-logic-arb-probe.py` on 12-24 (`void`/`void_reason`, exit 2).

## Fit table

| Component | Ours | Verdict |
|---|---|---|
| Title-similarity cross-venue matcher (0.28 threshold, date/level stopwords) | `cross-venue-matching-guards` | ❌ worse than our refusal rule; **5th measured source of false pairs** |
| Kalshi/Polymarket fee math | `fee.ts` | ❌ both shapes wrong (1/p inflation on Kalshi; flat 2 % on Polymarket) |
| FastAPI + SSE dashboard, `/api/pairs` | our dashboard `:3013` | ❌ no capability we lack |
| Silent empty-fetch fallback | fixed on our side 12-24 | ⚪ a textbook example to cite |
| Licence | none, no LICENSE file, no tests | ❌ nothing vendorable |

**No approval ask** (nothing adoptable). Batch note on `research-asset-audit-pipeline`; the fifth-pair evidence and
the stopword mechanism go on `cross-venue-matching-guards`.

## Sources

- Clone `/tmp/audit_20261232/arb-detector` (9 files, 5 commits, HEAD) ; `main.py` read in full (353 lines)
- Live run of its own code: `~/.hermes/cache/scratch/probe_20261232_arbdetector.py` → results
  `/tmp/arbdetector_live.json`; counts re-checked for Kalshi (90 raw / 24 normalized / 66 vol<10)
- IOC screen exit 0 · no tests in repo
