# Asset audit — mahdidaemon/polymarket-updown-lab — 2026-12-29

**Verdict: KEEP as a measurement donor (nothing vendored — the LICENSE forbids it) — it is the fifth independent
confirmation of the venue fee law, this time read off chain receipts, and it documents its own wrong "no fee"
conclusion in a way that is worth quoting.** 192 files (98 py, 27 go), 3.8 MB, 16 commits (2026-07-24 → 2026-12-29),
0★. Candidate from `copybot-edge-scan` 2026-12-29T17:25Z. IOC screen clean (exit 0).

## Licence: the badge says MIT, the LICENSE says the opposite

`README.md` carries `[![License: MIT]](LICENSE)` — and `LICENSE` reads:

> *"Copyright (c) 2026 El Mahdi Moubarak. All rights reserved. This repository (source code, data, journals, research
> notes, backtests and results) is published for reference only. You may view it on GitHub and fork it there, as
> GitHub's Terms of Service require … **No other right is granted.**"*

So `gh api` reports `NOASSERTION` and the badge is wrong. **Reference only: no code, no data, nothing vendored.**
This is the mirror image of the cutupdev case (metadata claims MIT, no LICENSE file) — the ruleset's licence gate
holds both ways: the file wins, not the badge.

## Its findings (archived research snapshot, 2026-11-24)

- **Directional strategies:** 6 strategies in live paper trading → losses or measurement artefacts. The backtest
  harness's apparent edge was **lookahead**: *"settlement follows the Chainlink oracle, not Binance"* — i.e. the
  label came from a different price source than the settlement itself.
- **`zlead`** (extreme favourite + volatility-normalised price lead z ≥ 1 + vetoes): survives out of sample across
  months and coins, **net edge after fees near zero**.
- **Favourite–longshot** (buy 0.85–0.95 late in the window, hold to settlement): *"present but thin; the naive
  version fails out of sample"*.
- **Market making:** analysed a profitable wallet's on-chain activity, replicated it in Python, rewrote in Go —
  *"its income is mostly liquidity rewards; delta-neutral quoting needs …"*.
- Paper numbers: **75 runners that traded, 11,924 trades → +$55 net across the 36 fifteen-minute runners, −$520
  across the 39 five-minute runners.** CI runs `go test -race ./...`, a node format test and `python3 -m
  compileall` (a compile check, not a test run); `go` is not installed here so I could not run the Go tests;
  `pmlab` imports cleanly and `fee_for(100, 0.5, 0.07)` returns **1.7500000000000002**.

## The keeper: the fee law, confirmed on-chain, with the entry-only mechanics

```python
# pmlab/feeds.py:177-184
# FEE: the 0.07 crypto taker fee IS charged on-chain — re-verified 2026-06-27 from raw tx receipts
# (NEW pUSD relayer 0xe111…). At ENTRY the trader wallet debits exactly `usdcSize` = size×price + fee
# in ONE pUSD transfer; the relayer then forwards the fee (= 0.07×p×(1−p)×shares) in pUSD to collector
# 0x115f48dc — on BOTH 5m AND 15m, never at settlement (redeem returns the full shares×$1).
taker_rate = 0.07
# pmlab/paper.py:22 — "Makers never pay; settlement never pays."
```

Four things land on cards we already own:

1. **Fifth independent statement of `0.07·p·(1−p)`** (after StaRKCrypto, BetterPlaceBet, arbedge/value-lab,
   tduic) — and the first one verified against **transaction receipts**, with the fee routed to a collector
   address. Our `fee.ts` rate is confirmed.
2. **"settlement never pays" / "makers never pay"** confirms our `bookedFee` basis: `two` charges an exit fee only
   on a real sell and a resolved leg *"was held to settlement and pays nothing on the way out"*. Independent
   on-chain confirmation that our basis choice is right.
3. **The wrong "no fee" read, and why:** *"The 2026-06-26 '4/4 zero fee' read was WRONG: it tracked USDC.e
   transfers and missed the pUSD fee leg (the fee was always there; the fee transfer doesn't touch the wallet
   address so it's invisible in its tx list)."* A measurement that missed a whole token leg. Worth quoting against
   any future "the fee isn't actually charged" claim — including our own `taker_fee_rate: float = 0.0` default in
   the same file, which is how the error survived.
4. **The float trap is real in their code:** `fee_for(100, 0.5, 0.07)` = `1.7500000000000002`, so a naive
   `ceil(x*100)/100` yields **$1.76 instead of $1.75**. tduic's `math.ceil(round(raw*scale, 9))/scale` guard exists
   for exactly this. If our fee stamp ever gets the order-level ceiling (four donors now), it needs that guard and a
   test on `0.07·100·0.5·0.5`.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| Fee law + entry-only settlement-free mechanics, read from on-chain receipts | `fee.ts`, `bookedFee(basis:"two")` | ✅ **corroboration** — recorded, no code, no rule change |
| `tools/refee_paper.py` (recompute paper ledgers after the fee correction) | our fee backfill (`scripts/backfill-fee-usd.ts`) + live stamp | ⚪ same practice, ours is in-place |
| `zlead`, favourite–longshot, Go market maker, copy-mirror runners | our ML-1 / C-200 / STANDARD lanes | ❌ all their OOS results are ≈ zero after fees — consistent with ours |
| Licence | **all rights reserved, reference only** (badge wrongly says MIT) | ❌ nothing vendored |

**No approval ask** (no code may be taken; the fee facts are already on `bt-fee-maker-calibration`, whose live ask
`rec-30732f35195a` covers the provenance bit).

## Sources

- Clone `/tmp/audit_20261231/polymarket-updown-lab` (192 files, 16 commits, HEAD `ec3c57f`); `LICENSE:1-8`,
  `README.md:1-45`, `pmlab/feeds.py:140-195`, `pmlab/paper.py:19-22,125`
- `env -u PYTHONPATH python3 -c "import pmlab.paper …"` → imports; `fee_for(100,0.5,0.07)` = 1.7500000000000002
- Go tests **not run** (no `go` toolchain on this box); CI runs `go test -race ./...`, a node test, `compileall`
- IOC screen exit 0
