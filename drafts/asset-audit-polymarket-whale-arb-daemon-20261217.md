# Asset audit — `Radarbg/polymarket-whale-arb-daemon` (2026-12-17)

**Verdict: 🔴 DROP — not a bot. A 253-line alert forwarder for three paid vendor feeds, with
referral links on every purchase path and an EVM private key in its env.** The `[PAYWALL]` tag the
scanner put on it is the accurate summary.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polymarket-whale-arb-daemon-20261217

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **none** → all-rights-reserved |
| Provenance | created 2026-12-17T00:49:01Z, pushed **5 s later**, **one commit**: "Initial commit: 24/7 Polymarket whale + Kalshi arb + perp funding x402 daemon" |
| Size | 8 files; `daemon.mjs` 10.0 KB / **253 LOC**, `test.mjs` 2.4 KB; no CI |
| Deps | `@x402/fetch`, `@x402/evm`, `viem` (npm, installed at run time — no lockfile, no version pins in tree) |
| Homepage | `radarbg.com/x402` |
| Secrets in tree | none, but the README's quick-start asks for `EVM_PRIVATE_KEY=***` |

## What it is

It polls three **radarbg.com** endpoints and forwards the responses to Telegram/Discord:

```
/x402/polymarket-whale-tracker            $0.003/call
/x402/polymarket-kalshi-arb-scanner        $0.003/call
/x402/perp-funding-rate-arb-scanner        $0.003/call
```

`MAX_DAILY_USD` defaults to **$15/day** — the cap exists because the vendor is charging per call.
The only "logic" is threshold comparison on fields the vendor already computed:

```js
const spread = Number(o.arbSpreadPct || 0);
if (spread >= cfg.minSpreadPct) { ... `ARB ${spread}%: ${title} | YES=${o.buyYesVenue} / NO=${o.buyNoVenue} (cost=${o.combinedYesNoCost})` }
```

No fee model, no orderbook depth, no execution, no accounting, no positions — the numbers arrive
pre-computed and are compared against a constant.

## The commercial shape is the point

Every purchase link carries the repository as a referral:

- `https://radarbg.com/micropay?ref=github-polymarket-whale-arb-daemon` — the "$5 Prepaid Pass"
- `POST /x402/buy-api-pass-5` with `{"ref":"github-polymarket-whale-arb-daemon"}`
- `https://t.me/PolyHyperArbBot` — "3 free scans/day" funnel
- `POST /api/trial-key` — 100-call free trial key, wants an email

So the artifact exists to acquire x402 USDC customers, not to run a strategy. The scanner's
`[PAYWALL]` tag was correct.

## Premise: the same one we closed today

Its central feed is a Polymarket-vs-Kalshi arb scanner. Our pre-registered read
(`data/kalshi-pm-btc-pair-read-20261217.json`, 120,481 samples / 5,614 windows, the cleanest
identical-settlement family) returned **GATE FAIL**: best net median −0.0227 (direction A) and
−0.0237 (B), EV after fatal-oracle haircut −0.0606 / −0.0557, CIs excluding zero. Our 12-11
single-venue measurement found 0/77 markets at parity with the book floor 0.1c above parity.

If the vendor's scanner is selling a spread, it is a gross spread on a pair our own data says does
not pay after both venues' fees.

## NOT portable

Everything: it is a thin client with no strategy, no licence to copy, and a transient regional
vendor (`radarbg.com`) behind it. The `EVM_PRIVATE_KEY` requirement — a hot wallet for x402
auto-payment — is a standing custody risk in an unattended container for a feed we would not buy.

## Honest caveats

- No code run, no test executed: `test.mjs` covers payload shaping, and running the daemon means
  installing unpinned npm packages and supplying a wallet key.
- Whether radarbg.com's feeds are any good is untestable without paying; the audit does not claim
  they are fake, only that the repository we were asked to judge contains no strategy of its own.
