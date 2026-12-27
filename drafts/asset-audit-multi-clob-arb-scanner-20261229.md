# Asset audit — up2itnow0822/multi-clob-arb-scanner — 2026-12-29

**Verdict: DROP. Honest framing and 37 passing tests, but its fee model is a flat 2 % of price, not the venue's
`rate·p·(1−p)` law, and the arbitrage path carries no depth or size term. MIT, real `LICENSE`, 14 files,
742 LOC, 19 commits, created 2026-02-20.** Candidate from `copybot-edge-scan` 2026-12-27T05:07Z (0★).

## What it is

`arb_scanner.py` (639 lines) + `arbpulse_feed.py` (103) + two test files + a CI workflow + `config.example.yml`.
Its own section header is refreshingly plain: *"Arb Detector (**Honest Two-Leg Cost + Fee-Adjusted Net Profit**)"*.
It reads Kalshi with an RSA-PSS signed request when a `.pem` key is configured and falls back to the public
read-only markets API otherwise (`arb_scanner.py:258`); Polymarket side uses the public endpoints.

**My run:** `pytest tests -q` → **37 passed** in 0.48 s (venv with `requests`, `pyyaml`, `pytest`). Tests include
a `redteam` file — credit for that. IOC screen: **clean (exit 0)**.

## The defect: a flat fee percentage instead of the venue law

```python
# arb_scanner.py:383-434
poly_fee_pct: float = 2.0, kalshi_fee_pct: float = 2.0,
fee = pm_price * poly_fee_rate + kl_price * kalshi_fee_rate
fee_inclusive_cost = quoted_cost + fee
net_profit_pct = (1.0 - fee_inclusive_cost) / fee_inclusive_cost * 100.0
```

- The fee is **2 % of the price**, applied to each leg. Both venues charge `rate · p · (1 − p)` per share, so the
  real taker fee is ~2.4 % of the *price* at p = 0.50 (`0.07·0.5·0.5 = 0.0175` on a 0.50 price) but ~4.2 % at
  p = 0.10 (`0.07·0.1·0.9 = 0.0063` on a 0.10 price). A flat 2 % therefore **understates the fee on the
  long-shot legs** — which is exactly the band where our own book's losses came from.
- Kalshi also **ceils the fee to the whole cent on the whole order**, which a percentage cannot express.
- No depth, size or VWAP term in the arb path (`grep -i 'depth|vwap|size'` finds them only in the header
  comment and the config), so a 99-cent spread on a one-contract book reads the same as a liquid one.
- It is a within-venue two-leg detector (Polymarket YES+NO and Kalshi YES+NO), i.e. the family our own
  measurements already closed: Polymarket min `ask(YES)+ask(NO)` 1.0010, Kalshi 1.0005, ladder min 0.9990 gross,
  and the fee-aware logic-arb probe found 0 instants ≥ 1 % net over 576 markets / 1,760 books.

Its README's "built after Polymarket acquired Dome" is an unverified corporate claim; it changes nothing here.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| Two-leg detector with a flat 2 % fee | `fee.ts` law + fee-aware probes | ❌ wrong fee shape, no depth |
| RSA-PSS signed Kalshi client with a public fallback | our keyless `api.elections.kalshi.com` reads | ❌ we do not need signed reads for research |
| `arbpulse_feed.py` (103 lines) | — | ⚪ a small feed shim; no capability we lack |
| 37 tests incl. a redteam file, CI workflow | vitest suite | ⚪ credit due |

**No approval ask** (nothing adoptable). Batch entry on `research-asset-audit-pipeline`.

## Sources

- Clone `/tmp/audit_20261229/multi-clob-arb-scanner` (14 files); `arb_scanner.py:1-60,130-145,364-440`
- `pytest tests -q` → 37 passed (0.48 s); IOC screen exit 0
- Our own numbers: `data/pm-logic-arb-probe.json`, fee law in `src/lib/fee.ts`
