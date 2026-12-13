# Repo audit — `adityawirawan002/crossarb`

**Audited:** 2026-12-13 · **Source:** `copybot-edge-scan` (job `69f32469caf4`), candidate [7]
**Verdict: DO NOT USE, DO NOT PAY.** The matcher is real engineering and the flagship signal is
**worse than no signal** — the top "arb" is worth **−16.1%**, not the +34.59% it advertises.

---

## What it is

A Cloudflare Worker (`wrangler.toml`) that pulls Polymarket gamma markets, Kalshi
`trade-api/v2`, and Limitless; matches them; computes cross-venue Dutch-book cost; and
serves a free top-10 plus a paid feed ($7/7d, $19/30d in Base or Solana USDC) with
Discord/Telegram alerts and an MCP endpoint on `arb.monis.dpdns.org`.

- 14 files / 389 KB · `src/worker.mjs` 118 KB · `test/crossarb.test.mjs` 37 KB · MIT · JavaScript
- Created **2026-12-13T15:45Z**, pushed 16:34Z — 49 minutes later
- Owner account 2.5 months old, 43 repos, **0 followers**; homepage on `dpdns.org` (free dynamic DNS)
- Live and working: 474 Poly / 1,118 Kalshi / 23 Limitless markets, **215 matched pairs, 71 "pure arbs"**

Credit where due: this is not a stub or a landing page. There is a real matcher, a real test file,
real venue integration, and the fee law it uses — `ceil_cent(0.07 · p · (1−p))` on the Kalshi leg — is
the correct Kalshi formula.

## The fatal defect: no concept of a compound market

Its README opens by naming the exact problem worth solving:

> *"Naive fuzzy text matchers produce dangerous false positives (e.g., matching a January FOMC contract
> against a March FOMC contract …). CrossArb implements a strict, structured matcher with domain
> isolation and explicit confidence scoring."*

That is the right diagnosis. Then it commits a worse version of the same error.

**Live, rank 1, the highest-edge opportunity on the free feed:**

| | |
|---|---|
| Polymarket | *"Will the Democrats sweep the House and Senate **and** the US not enter a recession by the end of 2027?"* · slug `us-recession-by-end-of-2027-`**`dem-sweep-no`** · subTitle "Dem sweep; No recession" |
| Kalshi | *"Will there be a recession in 2027?"* · `KXRECSSNBER-27` |
| Claim | buy Kalshi YES @0.280 + Poly NO @0.443 → cost 0.743 → **+34.59% net edge** |
| Matcher | `exact_macro_recession`, confidence **92**, `isPureArb: true`, `isNetArb: true` |
| Match reason | `"US recession 2027"` |

One side is a **conjunction of two conditions**; the other is a **single condition**. They are different
events, so the basket does not always pay 1.00 — and the "arb" formula assumes it does.

**The real payoff, using each venue's own implied probabilities:**

```
P(recession 2027)                     0.2750   (Kalshi yesMid)
P(dem sweep AND no recession)         0.6515   (Poly yesMid)
P(no recession AND no dem sweep)      0.0735   (residual)

  recession              p=0.2750   Kalshi YES=1, Poly NO=1   payoff 2.00   +1.257
  no rec + dems sweep    p=0.6515   Kalshi YES=0, Poly NO=0   payoff 0.00   -0.743
  no rec + no sweep      p=0.0735   Kalshi YES=0, Poly NO=1   payoff 1.00   +0.257

EXPECTED PAYOFF 0.6235  vs  COST 0.7430   =>  EV -0.1195  =  -16.1% on capital
```

**The zero-payoff branch carries 65% probability.** A follow-the-signal trade loses ~16% in expectation.

And it is **systematic, not a bug in one pair**:

```
grep -c:  sweep=0   compound=0   conjunct=0   multiCondition=0     (in 118 KB of src/worker.mjs)
```

There is no compound/conjunction detection anywhere. The macro matcher aligns on year alone
(`reason: "US recession ${a.year}"`, `src/worker.mjs:1197`). Any Polymarket compound market mentioning
recession matches a pure Kalshi recession market by construction. The same gap can bite the crypto
(`direction` + `priceUsd` + close-date) and candidate matchers wherever a compound variant exists.

**The disclosure exists but does not gate anything.** Every record carries
`resolutionRisk: "Polymarket settles via UMA … Kalshi settles via CFTC rulebook. Verify identical
resolution criteria before sizing."` So the author knows the criteria may differ — and still stamps
`isPureArb: true, matchConfidence: 92`. A warning that does not affect the label is decoration.

## Where it *does* work

The low-edge entries are the honest ones: Fed 25bp January-2027 pairs at **0.00%**, named-candidate
2028 races at **0.10–0.40%**. Single-condition, well-structured series matched correctly, with edge
≈ 0 — which is what an efficient cross-venue market *should* show.

That is the shape of the product's real value and its real danger: **it is accurate where the edge is
zero and wrong where the edge is spectacular.** A consumer who sorts by edge and clicks the top row —
the only sensible way to use such a feed — is routed directly into the −16% trade.

## Verdict

**Do not pay, do not install the MCP, do not wire it into anything.**

1. The ranking is inverted with respect to correctness: the largest edges are matching artifacts, so the
   most attractive row is the most dangerous one. Measured: **+34.59% claimed → −16.1% actual**.
2. The defect is architectural — no conjunction handling — so it will not be fixed by more pairs, better
   data, or a paid tier.
3. $7/7d or $19/30d for a feed whose flagship signal is a false positive is a straight loss; the same
   money buys nothing we cannot compute.
4. Provenance is consistent with the other two spam-class repos in this batch (created same-day,
   throwaway domain, 0-follower account, large binary-ish single-file bundle). That is not proof of
   malice, but it is not a reason to hand it a tool surface either.

**Revisit only if** the source shows a structural guard against compound/conjunction markets — a check
that both sides are single-condition settlements with identical criteria — and the top-ranked edges
collapse to the ~0% range the correct matches show.

## The one idea worth keeping (and it is not code)

The **structured-signature approach** is right: parse each market into
`{domain, year, month, bucket, asset, direction, threshold, closeDate}` and require domain isolation
before comparing prices. That is strictly better than text similarity, and it is the reason its
correct matches are correct.

**Rule adopted from this audit:** never trust a cross-venue or complete-set edge until both legs are
confirmed to be **single-condition markets with identical settlement criteria**. A conjunction on either
side invalidates the basket arithmetic entirely, regardless of how confident the matcher is — and the
one field that flags the risk may not be the one that gates the label.

That rule applies directly to our own work: the earlier complete-set measurements
(`0/77 markets at parity`) and the NegRisk basket (`−2.20¢`) were both saved by checking basket
structure, and the naive 3-of-5 pass that falsely printed `+21.6c / +63.9c / +97.8c` was the same class
of error this repo ships as a product.
