# Asset audit — `nadirblazesoar/vurghw` (2026-12-23)

**Revision note (2026-12-23, after building `scripts/pm-logic-arb-probe.py`):** two numbers in the
first version of this audit were wrong and are corrected in place — (1) the Polymarket VWAP-50 figure
(1.9607) was a defect in my probe, not book depth: the CLOB `/books` `asks` array arrives
most-expensive-first and my sorter walked it backwards, printing ~2.0 gross for every pair; sorted
correctly, VWAP at 5/10/25/50 shares bottoms at **1.0010**. (2) The fee bar I quoted (0.9091) came
from the retired archive-era `0.10·min(p,1−p)` law; the current law `rate·p·(1−p)` puts the net bar
at **0.965–0.980** for a balanced basket. **The verdict is unchanged** — the tightest gross observed
on either venue is 1.0005, and no bar in that range is cleared.

**Verdict: ❌ DROP — seeded mirror on a known promo farm; the body is a real 15.5 kLOC Windows
Polymarket+Kalshi bot, and its headline strategy claim is refuted on live books of both venues.**
No recommendation raised (pure DROP).

## What it is

| field | value |
|---|---|
| repo | `nadirblazesoar/vurghw` (Python, 0★) |
| created / pushed | **2026-12-23T13:51:23Z / 13:51:30Z — 7 s apart, one commit** |
| licence | **none** (`license: null`) → all rights reserved |
| size / files | 1,283 KB · 95 files · **15,493 LOC** Python · 30 test files |
| homepage + description tail | `https://194-242-56-10.sslip.io/m/gh` |
| body title | "SportsBet Pro — Dual-Panel Trading Bot (Polymarket + Kalshi)" v1.5.0 |

## Mirror proof (before anything else)

- `SIGNALS.md` present, 4 lines: two bullets of "free trading signals — daily picks" + the promo host.
- `grep -rl 194-242-56-10` hits **requirements.txt, README.md, and 10 files under tests/** — the same
  bare-IP host is prepended as a line-1 comment across the donor's own source and tests.
- The account is a farm, not a project: **100 public repos, every one ★0, every one with that same
  `homepage`, created 2026-12-20 → 2026-12-23** (e.g. `aawlsa`, `agiorb`, `aziolx`, `bdijca` …), the
  same seeding signature as the 2026-12-22/23 pairs (`feralcloudshaft/ztqdwo` → `AndreySchurko/garnet-polymarket`).
- **Upstream not locatable**: `gh search repos "SportsBetPro"` returns 5 unrelated 2021-2025 repos;
  `gh search code "SportsBetPro.spec"` and `gh search code "test_hedge_sentinel"` return **no hits**.
  So the audit grades the copied body and flags the provenance as unverifiable — no upstream verdict
  can be borrowed.

## What the body actually is

A Windows desktop app (PyQt, `run.bat` / `build.bat` / PyInstaller `SportsBetPro.spec`, `icon.ico`) with
two independent panels, each with its own START/STOP, balance, logs and SQLite:

- **Polymarket panel**: internal straddle / **box arbitrage** — places two resting CLOB **BUY** limits
  (YES + NO) below a combined $1.00, i.e. the binary-complement trade.
- **Kalshi panel**: the same box strategy on sports moneylines.
- Live mode needs a **Polymarket private key + funder address**, stored through `keyring` (Windows
  Credential Manager) — `src/ui/poly_settings.py`, `src/core/secrets.py`. UI strings are partly Tagalog;
  `reference/High-Yield Kalshi Trading Strategies - Google Gemini.pdf` is shipped as a strategy reference.

Fee model in `src/strategy/straddle.py:24-41`:

```
fee = ceil(coef * C * P * (1-P))  per order,  MAKER_FEE_COEF = 0.0175, TAKER_FEE_COEF = 0.07
```

That matches Kalshi's general taker schedule (0.07) and the maker coefficient is the donor's assertion
(not verified against Kalshi's docs here). **The fee arithmetic is not the problem — the opportunity is.**

## Premise verified live (both venues, this session)

The claim in `straddle.py:8` is *"~+1.1 % per cycle after fees"* from a YES+NO basket below $1.

**Kalshi** — `external-api.kalshi.com/trade-api/v2/markets?status=open`, 12 pages × 200 =
**2,400 open markets**, 112 with two-sided quotes (`0 < yes_ask_dollars < 1` and `0 < no_ask_dollars < 1`):

- `yes_ask + no_ask`: **min 1.0005**, p05 1.0013, **median 1.0170**
- gross < 1.0000: **0**
- net of the donor's own fee model: taker **0** / maker **0**

**Polymarket** — gamma active+open markets (1,600 rows paged), 400 binary order-book markets, 800 live
CLOB books from `clob.polymarket.com/books`, **287 with two-sided asks**:

- `ask(YES) + ask(NO)` at top of book: **min 1.0010**, median 1.0020, max 1.3520
- gross < 1.0000: **0** · net < 1.0000: **0**
- VWAP at 5 / 10 / 25 / 50 shares: **min 1.0010 at every size** — the touch is deep enough that
  even 50 shares price at the top of book (see the revision note: an earlier draft of this file
  quoted 1.9607 here, which was a sort defect in my probe, not depth)

A box arb priced at 1.0005 that needs `≈0.965` to clear Kalshi's own taker fee is not a thin edge,
it is no edge. Both strategies are dead on both venues today.

## Fit table

| component | verdict | note |
|---|---|---|
| box-arbitrage straddle (both panels) | ❌ not portable | premise dead on live books (above) |
| Kalshi fee helper `fee_cents()` | ⚪ concept only | our fee model already exists (`takerFeePerShare`); the Kalshi coefficient is venue-specific and irrelevant to our Polymarket lanes |
| PyQt dual-panel shell, keyring secrets, SQLite ledger | ❌ not portable | Windows-only desktop; our stack is a Next.js dashboard + headless scripts |
| hedge sentinel / resume / reconcile machinery | ⚪ concept only | no card asks for it; unverifiable provenance |
| anything copied | ❌ | **no licence → all rights reserved**, plus mirror lineage |

## NOT portable

- The code itself (no licence, unknown upstream, promo-host-modified files).
- The strategy (refuted above).
- The Windows packaging and the private-key-funding flow (we never hand a key to a bot from a GUI).

## Honest caveats

- The upstream may exist under a different name; searches came back empty, so this audit describes the
  copy. A faithful copy means the *body* is probably intact — the promo host in requirements/tests is
  the one edit, and it was not executed here.
- The Kalshi probe covers **2,400 of the open book at one instant**; the claim could hold on a thin
  illiquid market for seconds. That is not what "+1.1 % per cycle" markets, and it is not closer than
  the 0.9990 gross best case the ladder probe found on Polymarket the same minute.
- Fee schedules: the **current** law is `fee/share = rate · p · (1−p)` (`src/lib/fee.ts`, rates
  0.07 crypto / 0.04 politics-finance / 0.05 default), so a balanced YES+NO basket costs
  `0.5 · rate` and the net bar is **gross < 1 − 0.5·rate = 0.965 – 0.980** depending on the slug.
  (`0.10 · min(p,1−p)` in `src/lib/shadow-jev.ts:478` is the RETIRED archive-era schedule; an earlier
  draft of this file quoted its 0.9091 bar — corrected here.) **Nothing observed clears the looser
  bar either**: the tightest gross anywhere was 1.0005 on Kalshi.

## Provenance / links

- Clone: `/tmp/ad_vurghw` (scratch, not a source of truth)
- Probes: `~/.hermes/cache/scratch/probe_20261223/{box_probe,kalshi_probe,ladder_probe}.py`
- Sibling promo-farm audits: `drafts/asset-audit-ztqdwo-20261223.md`, `drafts/asset-audit-gutooo-swjbbr-20261221.md`
- Dashboard: http://192.168.1.10:3013/drafts/asset-audit-vurghw-20261223
