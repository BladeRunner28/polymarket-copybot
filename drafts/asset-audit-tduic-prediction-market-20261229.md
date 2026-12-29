# Asset audit — tduic/prediction-market — 2026-12-29

**Verdict: DROP as a dependency (`license: none`, no LICENSE file in 191 files → nothing vendorable) — but of all
the cross-venue systems audited in this series this is the most complete, and its fee module is the cleanest
statement of the venue fee law I have read.** 191 files (113 Python, 19 SQL, 12 TSX), 2.5 MB, **332 unit tests
pass in 1.82 s**, 1★, created 2026-03-10, pushed 2026-12-28. Surfaced by `copybot-edge-scan` 2026-12-28T01:13Z,
never reviewed until now.

## What it is

"Async Python system that detects and trades cross-platform arbitrage between Polymarket and Kalshi, with Kelly
sizing, risk-managed execution, and an embedded analytics dashboard." The layout is a real system, not a demo:
`core/{matching,engine,ingestor,signals,strategies,storage,snapshots,analytics,alerting,invariants,live_gate,
secrets,task_supervisor}.py`, `execution/`, `dashboard/` (FastAPI + TSX), `tests/` with **57 test files**.
Dependencies are pinned (`aiosqlite 0.20.0`, `httpx 0.27.0`, `websockets`, `APScheduler`, `pydantic 2`).

**My run:** venv + `pytest tests/unit -q` → **332 passed in 1.82 s** (test_fees.py alone: 22 tests).
**IOC screen: exit 4, no HIGH** — the single LOW hit is a `.env` name in its own settings loader.

## Its `core/engine/fees.py` — the general law, with the ceiling, and the float trap

```python
"""
    fee = ceil_to_precision(quantity * rate * (p * (1 - p)) ** exponent)
- Kalshi: rate = 0.07 * series fee_multiplier, exponent 1, rounded UP to the cent.
- Polymarket CLOB V2: rate ``fd.r`` and exponent ``fd.e`` from /clob-markets/{condition_id},
  rounded up at 5 decimals. A market with no ``fd`` is fee-free (rate 0), matching the official SDK.
"""
def taker_fee(params, quantity, price):
    raw = quantity * _price_term(params, price)   # rate * (p*(1-p))**exponent
    return math.ceil(round(raw * 10**params.decimals, 9)) / 10**params.decimals
```

Three things our `src/lib/fee.ts` does not carry, in one 60-line module:

1. **The exponent** — `rate·(p(1−p))^e`, read from the venue's own descriptor. Ours is fixed at e = 1 (which is
   what our captured `feeSchedule` shows for the sports/crypto markets we trade: `{"exponent":1,"rate":0.05,
   "takerOnly":true,"rebateRate":0.15}`), so this is a generalisation, not a correction — but it is the right
   shape if a market ever publishes e ≠ 1.
2. **Per-venue rounding precision + the ceiling**: Kalshi rounds UP at **2** decimals *on the whole order*;
   Polymarket at **5** decimals. Ours rounds at neither, and has no ceiling — now stated correctly by **four
   independent donors in two days** (value-lab, dissonance-mcp, event-contract-arbitrage, this one). Measured
   consequence on our clip: at 4 contracts / p = 0.19 our stamp is $0.0431 against a venue-true $0.05 (+16 % on
   the fee, ≈ 0.14 % of a $4.96 clip); at 1 contract / p = 0.10 it is $0.0063 vs $0.01 (+59 %, $0.0037). It cannot
   move a band — but it is systematic in the cheap band, which is where our book has been buying.
3. **The float trap, pre-empted**: `round(raw * scale, 9)` before the `ceil`, with a test comment — *"0.07 * 100 *
   0.5 * 0.5 = 1.75 exactly — float noise must not bump a cent"*. Same class of bug we hit in our own fee tests.

`rebateRate` is captured by us already; the donor does not model it (it is a maker rebate and we are taker).

## Where it is weaker than us: the matching

`core/matching/engine.py` is an inverted index over normalised title tokens (blocking with a ≥ 2 shared-token
candidate gate, synonym expansion, `SequenceMatcher` scoring, 1:1 best match above a threshold) with "semantic
guard patterns" for O/U style terms. **`grep -i 'rule|resolution|deadline|strike' core/matching/*.py` finds only
sport-term vocabulary** — no resolution-rule equivalence check. That is exactly the gate our own four cross-venue
attempts failed (2028-vs-2027 deadline, 15-min CF BRTI average vs 5-min Chainlink TWAP, Kalshi range bucket vs
Polymarket threshold), and a title-similarity score cannot detect any of them.

Its `core/live_gate.py` (sentinel file + **daily confirmation code** + stricter risk config for live mode) and
`core/invariants.py` are the kind of discipline we would recognise — worth a read by anyone building a live gate,
not ours to copy under this licence.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `fees.py` — general `rate·(p(1−p))^e`, per-venue precision (2 dp / 5 dp), **order-level ceil**, float guard | `fee.ts` (e = 1, no ceiling, no precision step) | ⚪ **reference only, no code** (licence). Recorded on `bt-fee-maker-calibration`; the concrete part is already inside approved-but-unapplied `rec-30732f35195a` |
| `core/matching/engine.py` title-similarity matcher | `cross-venue-matching-guards` (four-condition refusal) | ❌ strictly weaker than our refusal rule — no resolution-rule check |
| Kelly sizing, risk-managed execution, `live_gate` sentinel + daily code, `invariants` | RuleSet rails, band map, exposure cap | ❌ comparable in kind; nothing to take |
| 332 passing unit tests, 57 test files | our vitest suite | ⚪ credit due |
| Licence | `license: none`, no LICENSE file | ❌ not ours to take — nothing copied |

**No approval ask** (unlicensed, nothing adoptable). Card notes on `research-asset-audit-pipeline` and
`bt-fee-maker-calibration`.

## Sources

- Clone `/tmp/audit_20261230b/prediction-market` (191 files, HEAD `dfc74bb`)
- `core/engine/fees.py` read in full; `core/matching/engine.py:1-30`; `core/engine/resolution.py`; `core/live_gate.py:1-18`
- `/tmp/venv_pm` (python 3.14, pytest 8.x) → `pytest tests/unit -q` → **332 passed**
- IOC screen: exit 4 (LOW: `credential_name_only`)
