# Asset audit — `islandcodestudios2026418/trading-bot` (2026-12-18)

**Verdict: ⚪ WATCH — an MIT, honestly-labelled asyncio market-making bot whose one Polymarket
component is the complete-set arbitrage we measured dead, and whose rest is OKX/Binance machinery for
a lane we do not run.** Nothing to adopt; the README's own disclaimer is unusually straight.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-islandcodestudios-trading-bot-20261218

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **MIT** ✓ (`LICENSE` present) |
| Provenance | created 2026-06-12, pushed 2026-12-18; last commit message: *"Add README with honest status; add missing requests dependency"* |
| Size | 36 files / ~327 KB; 30 flat `.py` modules in the root (`binance_paper.py` 54.7 KB, `arb_monitor.py` 24.2 KB, `okx_mm.py` 21.8 KB, `event_detector.py` 17.8 KB) |
| Tests / CI | **none** — README says so: "No automated tests yet; the modules are only exercised by running the bot" |
| Secrets in tree | `.env.example` only (1.9 KB) |

## What it runs

One supervised process (`main.py`) starting isolated tasks: Polymarket arbitrage monitor +
dashboard, Binance multi-pair **paper** market maker, OKX spot market maker (**demo** by default),
Binance↔OKX convergence trades (demo), funding-rate monitor (auto-execution off), tick/L2 recorder
(off by default). Every real-money switch is inverted — `POLY_EXEC_ENABLED=1`, `OKX_SIMULATED`,
`RECORD_TICKS=0` — which is the right default shape.

Risk/accounting modules exist as real files: `risk_manager.py`, `portfolio_risk.py` (portfolio VaR
gating), `anti_gaming.py` (layering / spoofing / momentum-ignition detection that **pulls quotes**),
`fee_model.py` (adaptive maker/taker fee tiers, OKX VIP ladder, rolling maker-rate per strategy),
`fill_analytics.py`, `signal_attrib.py`, `pnl_store.py`.

## The one Polymarket component — and why it is not ours

`polymarket_exec.py` (101 LOC) is a **Yes+No < $1.00** complete-set arb with half-Kelly sizing
(`f* = p − q/b`, clamped to `[5, POLY_MAX_SIZE]`, 2× confidence scaling on ≥2% arb). Against our own
measurement that premise is closed — card-level, 2026-12-11: **0 of 77 liquid markets at parity**, the
book floor 0.1c above parity, and "any fee at all (~0.5c at p=0.5) puts it firmly negative"; the naive
multi-outcome variant printed fake +21.6¢/+63.9¢/+97.8¢ edges on partial baskets. Its own fee model is
OKX/Binance perpetual tiers, i.e. it does not model Polymarket's taker fee on that leg at all.

So the Polymarket half is a paper arb against a spread we have already measured to zero — and it is
gated behind `POLY_EXEC_ENABLED=1`, off.

## What is genuinely worth a read (concept only)

1. **`anti_gaming.py`** — layering/spoofing/momentum-ignition detection that withdraws quotes. We have
   no equivalent: `layering|spoof` appears in exactly one of our scripts (`polycopy-oracle-read.py`)
   and there is no detection capability behind it. Low priority — we are taker-side; this only matters
   if a maker lane ever exists.
2. **`fee_model.py`** — tracks realised maker-vs-taker mix per strategy and adapts the paper P&L
   deduction, rather than assuming a static bps. That is a cleaner statement of the same problem our
   own ledger carries (`fillStatus` / `feeBasis` / `feeRate` columns all exist), and its "adapt the
   rate to the observed fill mix" idea is the one piece I would re-derive rather than copy.
3. **The status discipline** — the README's first paragraph refuses to publish performance "because
   none have been verified on untouched out-of-sample data with fees and slippage".

## NOT portable

- The Binance/OKX/funding machinery — we run neither venue nor a market-making lane.
- The tick/L2 recorder and its backtester (which the README itself says "only covers the regime and
  order-flow signals, not the arbitrage strategies").
- Any of it as a dependency: no tests, flat 30-file layout, and imports that need a live exchange
  connection to exercise.

## Honest caveats

- No code was run: there is no test suite, and the modules open exchange WebSockets at import/start.
  Everything above is read from source.
- The repo is six months old but its history is compressed: a depth-1 clone shows one commit and the
  last message is a README/dependency tidy-up, so I cannot say how much of the code predates today.
