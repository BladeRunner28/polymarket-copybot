# Asset audit — sorrowlovey1/alpharadar-bot — 2026-12-29

**Verdict: DROP. No licence, and the "arbitrage scanner" has no fee term anywhere in 2,424 lines — it flags
`YES + NO < 0.985`, i.e. edges up to 1.5 % gross that the taker fee alone eats.** 15 files, 2,424 LOC, pure stdlib
Python 3.10+, 0★, created **2026-12-29T07:54Z** and pushed three minutes later (one commit), homepage
`sorrowlovey1.github.io/alpharadar-bot`. Candidate from `copybot-edge-scan` 2026-12-29T09:23Z.

## What it is

"Zero-dependency Python 3 real-time Polymarket arbitrage, Hyperliquid funding & Solana alert bot + dark quant web
terminal": `alpharadar/{engine,scanners,notifier,storage,dashboard,config}.py`, `main.py`, two static HTML
dashboards, a Telegram/Discord/webhook notifier, and — telling — a **`sales/verify_payment.py`**: a zero-dependency
on-chain EVM USDC/USDT payment verifier with a hard-coded `MERCHANT_WALLET =
0x98d7dfcbed61285cd127b35c0960d101df17b87f` and token decimals for Base, Arbitrum and Polygon. The README sells it
as *"White-Label Ready"* with an *"Instant Offline Demo Mode (Great for Client Previews)"*. This is a product being
sold to traders, not research.

**IOC screen: clean (exit 0)** — no exfil, no credential walk. **Tests: 5 pass** (`python3 -m unittest discover -s
tests`). No `LICENSE` file and `gh api` reports `license: none` → nothing vendorable regardless.

## The defect

```python
# alpharadar/scanners.py:89,127-129
arb_thresh = float(self.cfg.get("arb_sum_threshold", 0.985))
# 1. Cross-outcome arbitrage check (e.g. YES + NO < 0.985)
if 0.50 < price_sum < arb_thresh:
    edge_pct = (1.0 - price_sum) * 100.0
```

`grep -rni fee alpharadar/*.py` → **zero hits**. The fee is not modelled at all, so the alert fires on exactly the
band the fee eats: at p = 0.5 the Polymarket taker fee is ~1.75 % of notional, so a 0.985 sum is a *negative* edge
after fees. This is the within-venue two-leg family our own measurements closed (Polymarket min
`ask(YES)+ask(NO)` 1.0010, Kalshi 1.0005, fee-aware logic-arb probe 0 instants ≥ 1 % net over 576 markets / 1,760
books) — arriving as an alert the user would trade on.

The other two scanners are out of our lane entirely: Hyperliquid perp funding-rate extremes and DexScreener Solana
token momentum ("anti-rug minimum liquidity"), the second of which is a token-screening heuristic with no
resolution-truth anywhere.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| `YES + NO < 0.985` alert, no fee term | `fee.ts` + closed two-leg probes | ❌ strictly worse than our closed version |
| Hyperliquid funding / Solana momentum scanners | — | ❌ out of lane (perp funding, DEX tokens) |
| Telegram/Discord/webhook notifier, sqlite storage, cooldowns | our notifier + alerts → Discord | ❌ nothing new |
| White-label sales apparatus (`sales/verify_payment.py`, merchant wallet) | — | ❌ a sales funnel, and a reason to read the vendor's claims sceptically |
| Licence | `license: none`, no LICENSE file | ❌ not ours to take |

**No approval ask.** Batch note on `research-asset-audit-pipeline`.

## Sources

- Clone `/tmp/audit_20261230b/alpharadar-bot` (15 files, HEAD `3d2e42a`); `scanners.py` lines 86-135 read; README
- `grep -rni fee alpharadar/*.py` → 0 hits · `grep -n -E 'wallet|address|USDC' sales/verify_payment.py` → merchant wallet
- `python3 -m unittest discover -s tests -q` → Ran 5 tests … OK
- IOC screen: exit 0
