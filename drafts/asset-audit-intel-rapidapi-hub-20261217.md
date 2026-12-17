# Asset audit — `ahguldas-byte/intel-rapidapi-hub` (2026-12-17)

**Verdict: 🔴 DROP — an unlicensed, day-old RapidAPI/MCP funnel whose headline product (Polymarket
vs Kalshi cross-venue arbitrage) is a gross number we measured to a gate-fail today.** One component
is worth reading: a genuine hard-guard taxonomy in its market matcher.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-intel-rapidapi-hub-20261217

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **none** — no `LICENSE` file in tree → all-rights-reserved, borrow nothing |
| Provenance | created 2026-12-16T13:33:27Z, **one commit** ("Bump free daily MCP/n8n evaluation limit from 5 to 15 calls/day per r/n8n feedback") — a marketing tweak as its only history |
| Size | 32 files, **4,298 Python LOC**; `app.py` 20.8 KB, `mcp_server.py` 19.5 KB |
| Tests | 2 files: `test_hub_e2e.py` is a live-E2E + OpenAPI exporter against `intel-rapidapi-hub.onrender.com`, not a unit suite; no CI |
| Deps | fastapi 0.115.12, uvicorn, httpx, beautifulsoup4 |
| Distribution | RapidAPI (`openapi-rapidapi.json`, `YAYINLA_RAPIDAPI.md` = "publish to RapidAPI"), Glama connector, `smithery.yaml`, Render deploy |
| Secrets in tree | none (AKIA / ghp_ / sk- / PEM / xox / AIza scan: clean) |

## What it actually is

A hosted MCP server + 6-in-1 REST API reselling free public data behind a paid quota:
`engines/{polymarket, shopify, chrome, steam, appstore, football}`. The Polymarket engine is
`engines/polymarket/arbitrage.py` (431 LOC / 18.0 KB) + `fetchers.py` (23.8 KB).

## The arbitrage number is gross, and that is the whole finding

```python
cost_poly_yes_kalshi_no = p_yes_ask + k_no_ask          # single ask per leg
best_cost = round(min(leg_a, leg_b), 4)
if 0 < best_cost < 1.0:
    gross_arb_roi_pct = round(((1.0 - best_cost) / best_cost) * 100.0, 2)
```

- **`fee` appears 0 times in the file.** No Polymarket taker fee, no Kalshi fee. It is labelled
  `gross_arb_roi_pct` honestly, but the product headline is "arbitrage".
- **No depth** — `depth`, `size`, `vwap`, `cumulative` appear 0 times. One ask price per leg, no size.
- **No staleness check** — no skew field, no quote-age comparison between venues.

## Premise: measured dead on our own data, twice over

Our pre-registered read on the cleanest cross-venue family (identical BTC 15-minute up/down windows,
the only pairing where both legs are single-condition with identical settlement) ran today:

```
kalshi-pm-btc-pair-read-20261217.json
  samples 120,481 · windows 5,614 · 66 sample files
  direction A: best net median -0.0227, EV after point fatal-oracle haircut -0.0606  CI [-0.0622,-0.0588] -> fail
  direction B: best net median -0.0237, EV after point fatal-oracle haircut -0.0557  CI [-0.0573,-0.0540] -> fail
  VERDICT: GATE FAIL — both venues price the same 15 minutes correctly, and nothing gets built.
```

This audit's own recomputation over the last 7 days of the raw sampler
(`kalshi-pm-btc-pair-2026121*.jsonl`, 21,567 complete observations): combined cost
**median 1.090**, net-of-fee **median −0.120**. Only 366 (1.7%) had gross cost < 1.00 and 327 net > 0,
and those cluster at prices that flag a stale leg — median cost among them 0.955, minimum **0.078**
(one venue near-certain, the other 6.8c from it).

And the same result on the single-venue side of its claim: our 12-11 measurement found
**0/77 markets at parity**, the book floor 0.1c above parity, "any fee at all … puts it firmly
negative", and the naive NegRisk basket printing fake **+21.6c / +63.9c / +97.8c** on partial baskets.

## ⚪ concept only — the one component worth a read

`_pair_similarity` carries a real hard-guard taxonomy, better than most repos of this shape:
conflicting years, resolution-horizon mismatch (>150 days), conflicting months, numeric-threshold
disjointness, range-vs-open-ended (`$46,000–46,249.99` must not match "above $46,000"), nomination-
vs-general-election, opposite-direction markets, and outcome-label overlap. **It has no
conjunction/compound guard** (`conjunction`/`compound` appear 0 times) — the exact trap that
fabricated our own +21.6c baskets.

Nothing may be copied (no licence). If the taxonomy is ever wanted, reimplement it behind our
matcher from the documented definitions, not from this file.

## NOT portable

- The MCP server as a tool-surface grant — a hosted third-party endpoint inside the agent, for a
  paid quota, over data we already fetch keyless.
- Any of the other five engines (Shopify/Chrome/Steam/App Store/football) — unrelated to our lanes.
- RapidAPI publishing shims (openapi export, Render/Smithery configs).

## Honest caveats

- Tests were not run: the only suites are a live-E2E exporter against a hosted endpoint, not a unit
  suite, and the repo has no CI.
- "Arbitrage" is not the only thing sold — the same hub advertises "market pulse" and intel feeds.
  Judged on the arbitrage engine, which is the Polymarket-relevant one.
