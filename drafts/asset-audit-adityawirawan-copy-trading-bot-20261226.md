# Asset audit — adityawirawan002/polymarket-copy-trading-bot — 2026-12-26

**Verdict: DROP as a dependency — it is a thin CLI over a `*.dpdns.org` host with a builder-fee monetization.
Its own guardrail code is readable but coarser than the ruleset we already run, and its Kelly sizes on an
ASSUMED edge. Nothing to adopt; nothing to take.** Candidate from `copybot-edge-scan` 2026-12-25T20:58Z
(0★, Python, 31 KB). MIT, real `LICENSE` file ("Copyright (c) 2026 adityawirawan002"), **zero dependencies**.

## What it is

`sharp_copybot/` — 1,619 LOC total (client 426, cli 429, risk 302, tests 416), 3 commits, created
2026-12-25T18:38Z. Claims: "Zero-dependency Python Polymarket Copy-Trading & Whale Mirror Bot with
deterministic risk guardrails, Quarter-Kelly sizing, UMA OracleWatch radar, and non-custodial CLOB V2 EIP-712
order builder".

**My run: `python3 -m unittest discover -s tests` → 8 tests, OK** (0.96 s, no third-party packages needed —
the zero-dependency claim holds for the read paths).

## The funnel: every data path is one host

`client.py:14` — `DEFAULT_BASE_URL = "https://sharp.monis.dpdns.org"`. Every command is a GET against it:
`/api/leaderboard/whales` (whale ranks), `/api/builder/config` (the builder code + fee disclosure), and the
mirror / UMA-dispute endpoints. **I called it: HTTP 200**, payload
`{"ok":true,"version":"2.4.0", ... "whales":[{"rank":1,"address":"0x0f6f76...d977","pnlUsd":1555301.74,...,
"mirrorUrl":"https://sharp.monis.dpdns.org/?tab=copy&wallet=0x0f6f76..."}]}` — i.e. the response links back to
their own site with a `tab=copy` funnel URL. `dpdns.org` is free dynamic DNS: the same class as the
`sslip.io` flag in the ruleset.

**Monetization is a builder fee, not a credit meter.** `client.py:330-336`: `takerFeeBps` default **15**,
`makerFeeBps` **5**, applied to the order's notional (`applied_fee_bps = taker_fee_bps if order_type in
{FAK, FOK} else maker_fee_bps`), and the order's EIP-712 `builder` field is set to a **bytes32 `builderCode`
fetched live from `/api/builder/config`** (validated against `^0x[0-9a-fA-F]{64}$`, refused otherwise). So a
user who signs through this CLI pays a builder fee to the author on every fill. It IS disclosed
(`"Sharp never holds private keys or funds. Transparent builder fee: 15 bps taker / 5 bps maker."`), and
signing is delegated to `eth-account` (not hand-rolled crypto) — the two things that make it a business
rather than a scam.

## The data is honest — I verified it against the venue

The whale leaderboard numbers are **Polymarket's own, faithfully proxied**: `data-api.polymarket.com/v2/leaderboard?timePeriod=week`
returns rank 1 `0x0f6f76ced62a911bccef92f50faaff143854d977`, `pnl 1555301.7405589996`, `volume 4713901.162136`,
`user_name totoro3miyazaki` — identical to the vendor's payload. No fabrication found.

**Incidentally confirmed while checking: Polymarket's Data API v1 is RETIRED** —
`https://data-api.polymarket.com/v1/leaderboard` → **HTTP 410 Gone**, `{"error":"Data API v1 has been
retired","migration":"https://data-api.polymarket.com/v2/"}`. Our tree is already on v2
(`src/lib/adapters/polymarket.ts:3` — "Leaderboard: …/v2/leaderboard (v1 is 410, retired)"), so no action, but
any instrument still pointed at `/v1` is dead.

## What its guardrails are worth (compared with the ruleset we run)

| Its `RiskConfig` | Ours |
|---|---|
| `max_usd_per_trade 25`, `max_total_exposure_usd 100` | exposure cap base $1,000 + 50% × max(0, netWorth − principal) (RuleSet v50) |
| `min_price 0.02`, `max_price 0.98` | `c200MainPathMinEntryPrice` 0.20 + the v77 0.20 floor + the v81 $5 sub-0.20 clamp — the band their floor allows is exactly the one that produced our last week's entire loss |
| `min_whale_pnl_usd 10_000` | our wallet scoring (copyScore, drift gate, swarm detection) |
| `kelly_fraction 0.25`, **`default_edge_bps 250`** | `kelly.ts` sizes off a measured λ, never an assumed edge |
| `max_slippage_bps 150` | our slippage/fill-vs-intent instruments |
| **no venue fee law** | `fee.ts` — `C·rate·p·(1−p)` |

The two real defects, both in `risk.py`:

1. **`quarter_kelly_usd` assumes the edge it sizes on.** When `win_prob` is omitted it sets
   `p_win = min(0.995, price + edge_bps/10_000)` with `edge_bps` default **250** — i.e. every candidate is
   treated as having a 2.5pp edge, and the Kelly formula `f* = (p_win − price)/(1 − price)` turns that
   assumption straight into size. Our own book says the measured excess on the marginal bands is negative,
   so this is the anti-pattern our ruleset exists to forbid.
2. **The venue fee does not exist in the sizing path** — the only fee terms are the *builder* fee (15/5 bps).
   On a 0.40-priced crypto leg the venue's own taker fee is `0.07·p(1−p)` ≈ **4.2 % of notional**, i.e. ~28× the
   builder fee they do model. Sizing and PnL math that omits it is wrong in the same direction our C-200 fee
   audit found (−$21 net on +$70 gross).

Everything else it does, we already do: `PositionDiffTracker` (NEW_OPEN / SIZE_INCREASE whale deltas) is our
holder-diff/watchlist path, `simulate_orderbook_slippage_bps` (VWAP + slippage bps + `fully_filled`) is our
fill-vs-intent, and the **UMA OracleWatch radar is not a gap** — our tree already reads
`umaResolutionStatus` (`src/lib/dead-market-resolution.ts:74`, `src/lib/adapters/polymarket.ts:760`) and keeps
a dispute-rate proxy (`src/lib/market-hygiene.ts:347`).

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| Whale leaderboard / mirror candidates / UMA radar | all served by `sharp.monis.dpdns.org` | ❌ do not depend — one personal host is the whole product |
| Builder-fee order path (15/5 bps, bytes32 builder code) | nothing — and we do not want it | ❌ paying a third party per fill |
| `quarter_kelly_usd` with an assumed 250 bps edge | `kelly.ts` (measured λ) | ❌ anti-pattern |
| `simulate_orderbook_slippage_bps`, `PositionDiffTracker` | fill-vs-intent, holder-diff | ❌ already ours |
| `sign_typed_data_local` (optional `eth-account`) | not our stack | ❌ |
| Zero-dependency read client + 8 passing tests | — | ⚪ the one credit due; MIT and it does build and run |

**No approval ask** (nothing adoptable). Batch ledger entry on `research-asset-audit-pipeline`.

## Sources

- Clone `/tmp/audit_20261226/polymarket-copy-trading-bot` (3 commits); `python3 -m unittest discover -s tests` → 8 OK
- Read at source: `sharp_copybot/client.py:14,177-179,205-399`, `sharp_copybot/risk.py` (all 302 lines),
  `sharp_copybot/cli.py:107-131,175-176,224`
- Live: `GET https://sharp.monis.dpdns.org/api/leaderboard/whales?limit=2` → 200;
  `GET https://data-api.polymarket.com/v2/leaderboard?timePeriod=week` for the cross-check;
  `GET https://data-api.polymarket.com/v1/leaderboard` → 410 retired
