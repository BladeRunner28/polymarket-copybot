# Asset audit — `memikk/crypto-arb-scanner` (2026-12-23)

**Revision note (2026-12-23, after building `scripts/pm-logic-arb-probe.py`):** the fee bar quoted in
the first version (0.9091) came from the RETIRED archive-era law `0.10·min(p,1−p)`; the current venue
law is `rate·p·(1−p)` (`src/lib/fee.ts`, 0.07 crypto / 0.04 politics-finance / 0.05 default), which
puts the net bar for a balanced YES+NO basket at **gross < 1 − 0.5·rate = 0.965–0.980**. Also, a
VWAP-50 figure of 1.9607 in the first version was a sort defect in my own probe (CLOB `/books` `asks`
arrive most-expensive-first); correct VWAP bottoms at 1.0010. **The verdict is unchanged**, and the
ladder's best gross (0.9990) clears nothing in the 0.965–0.980 range.

**Verdict: ❌ DROP — off-lane (CEX/DEX crypto arbitrage, Turkish TRY venues), no licence, no tests,
single author, one push. Its one lane-relevant module (a Polymarket CLOB scanner) contains a
mathematically sound monotone-ladder trade, and that trade is refuted net of fees on live books.**
No recommendation raised (pure DROP).

## What it is

| field | value |
|---|---|
| repo | `memikk/crypto-arb-scanner` (Python, 0★) |
| created / pushed | **2026-12-23T14:02:35Z / 14:27:16Z** (one push, 25 min later) |
| licence | **none** (`license: null`) → all rights reserved |
| size | 52 KB · **10 files** · 3,187 LOC total · **no tests, no CI** |
| runtime | pure stdlib, Python 3.10+, **no API keys** |
| README language | Turkish ("Pro Quant Arbitraj Terminali", v2.0) |

Scope per README: **9 CEX** (Binance, Bybit, OKX, Gate, KuCoin, Bitget, MEXC + **BtcTurk USDT/TRY** +
**Paribu USDT/TL**) against **7 chains** (DexScreener pools: BSC, Solana, Base, Arbitrum, Polygon,
Avalanche, Ethereum), a 20-level order-book VWAP verifier, a "deposit/withdraw trap" filter fed by
contract/transfer status consensus across KuCoin/Gate/Bitget, a quality grade (A+/A/B/C/TUZAK), a
5-tab web HUD, CSV opportunity history and optional Telegram alerts.

Files: `cli.py` 154 · `hud.py` 1,013 · `src/cex_feeds.py` 684 · `src/dex_cex_engine.py` 651 ·
`src/polymarket_scanner.py` 420 · `src/orderbook_verifier.py` 166 · `src/alerts.py` 48.

## Fit table

| component | verdict | note |
|---|---|---|
| CEX↔DEX / TRY-venue arbitrage core | ❌ not portable | off-lane: we trade Polymarket, not cross-venue crypto; needs Turkish exchange accounts |
| deposit/withdraw transfer gate (3-source consensus) | ⚪ concept only | genuinely good design idea (an arb you cannot move funds into is not an arb) — **no card asks for it**, we have no cross-venue execution |
| 20-level VWAP verifier + thin-book filter | ⚪ concept only | we already model depth in our own fill logic (`src/lib/c200-fill-resolution.ts` names the queue-size gap) |
| Polkadot/Polymarket CLOB scanner tab | ❌ premise dead | see below |
| anything copied | ❌ | **no licence → all rights reserved**; 3.2 kLOC, no tests, no review chain |

## The Polymarket module — the only lane-relevant piece — verified live

`src/polymarket_scanner.py` (420 lines) implements three arbs off `clob.polymarket.com/books`, with
real L2 VWAP (`vwap_for_shares`, default 50 shares) rather than top-of-book only:

1. **Binary complement**: `ask(YES) + ask(NO) < $1.00`
2. **NegRisk complete set** (requires `negRisk` **and** ≥3 markets): `Σ ask(YES_i) < $1`, and
   `Σ bid(YES_i) > $1` for the split-and-sell leg. It flags when no "Other" option is present. This is
   the honest version of a test that other donation scanners get wrong (partial baskets).
3. **Logical price-threshold monotone ladder** (non-NegRisk, same direction + same end date):
   `ask(YES_easy) + ask(NO_hard) < $1`. The payoff is **≥$1 in every branch** ($2 in the middle band)
   **provided both markets resolve on the same metric and the same date** — so the trade is sound.

### Live probe (mine, not their code)

Polymarket, this session: 400 active binary order-book markets, 800 CLOB books.

| test | sample | best gross | clears gross < 1.00 | clears net |
|---|---|---|---|---|
| binary complement | 287 two-sided books | **1.0010** (median 1.0020) | **0** | 0 |
| monotone ladder (same asset) | **225 pairs** from 82 threshold markets | **0.9990** (median 1.0060); 3 pairs < 1.0000 | 3 | **0** |

The three sub-1.000 pairs are the **Chainlink** ladder at 0.9990 — one tenth of a cent, net 0.9999.

**Fee hurdle**: the current law is `fee/share = rate · p · (1−p)` (`src/lib/fee.ts`; 0.07 crypto /
0.04 politics-finance / 0.05 default), so a balanced YES+NO basket costs `0.5 · rate` and
net-positive needs **gross < 1 − 0.5·rate = 0.965 – 0.980** by slug. Nothing observed clears it — the
tightest gross found anywhere was 0.9990 (a tenth of a cent), and the forward probe now measures this
daily (`scripts/pm-logic-arb-probe.py`).

### The trap I walked into first (recorded, because it is the reusable lesson)

My first ladder pass grouped pairs by **(direction, end date)** only. Result: **3,230 pairs, 637 with
"gross < 1.00", min 0.9120** — and the five tightest were **cross-asset pairings** like
`YES(Hyperliquid dip to $12) + NO(XRP dip to $0.60)`. Those are not monotone — different underlyings —
so the "edge" was an artifact of the matcher, exactly the failure mode the audit rulebook warns about
(loose matcher ⇒ phantom edges that rank top). Adding asset extraction to the grouping key dropped the
sample to 225 real pairs and the best edge from 8.8 % to 0.1 %. **Any ladder/arb scan must key on the
underlying, not on the date.**

## NOT portable

- All of it, as code: no licence, no tests, no CI, one push, unverifiable provenance.
- The crypto/TRY venue coverage: irrelevant to our lanes and would need accounts, KYC and capital.
- The Polymarket strategies: refuted above, and the donor's own default `min_edge_pct = 0.20` with
  **no fee term** in `edge = (1.0 - cost)/cost` means every opportunity it prints is gross.

## Honest caveats

- The ladder is **sound when the resolution basis matches**, and the scanner groups by `endDate[:10]`
  plus parsed direction only — it does **not** verify the resolution source wording. My probe added the
  asset key and still did not verify resolution text, so a real (tiny) edge in a same-asset family could
  exist; the fee bar (0.909) is 10× away from anything observable, so it would not matter.
- Probes are single-instant snapshots. Box/ladder edges on illiquid books live seconds; that is not a
  strategy, as the "+1.1 % per cycle" claim in the sibling audit also found.
- The deposit/withdraw consensus gate is the one idea worth remembering if we ever price a
  cross-venue trade; today nothing in `data/roadmap.json` asks for it, so it lands here as a note only.

## Provenance / links

- Clone: `/tmp/ad_cryptoarb` (scratch)
- Probes: `~/.hermes/cache/scratch/probe_20261223/{box_probe,ladder_probe}.py`
- Companion audit this pass: `drafts/asset-audit-vurghw-20261223.md`
- Dashboard: http://192.168.1.10:3013/drafts/asset-audit-crypto-arb-scanner-20261223
