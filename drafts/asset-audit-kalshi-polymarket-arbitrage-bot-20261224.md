# Asset audit — Ong-pogs/kalshi-polymarket-arbitrage-bot — 2026-12-24

**Verdict: DROP — a Predictefy funnel, and the one real implementation's own live scan is false pairs.**
MIT licence, 58 files, `homepage: https://predictefy.com/`. Audited at the user's direct request (not a scan candidate).

## What it is

"The code from the OngPredicts video **'How to Build a Kalshi & Polymarket Arbitrage Bot with ChatGPT 6.3 ASTRA'**" —
the same bot built three ways, one folder each:

| Folder | Data source | Who does the work | Tests |
|---|---|---|---|
| `1-venue-apis-only` | Kalshi `external-api-read.kalshi.com/trade-api/v2` + Polymarket `gamma`/`clob` | everything, yourself | **8 pass, 0 fail** |
| `2-predictefy-free-plan` | Predictefy *Free plan* (matched groups, books, fee inputs) | sort groups, read books | **19 pass, 0 fail** |
| `3-predictefy-arbitrage-endpoint` | Predictefy **Pro plan**, `client.router.fetchArbitrage(...)` | nothing — 20 lines | **6 pass, 0 fail** *after* `npm install` (`@predictefy/sdk@1.0.0-beta.20`) |

Metadata: created 2026-12-23T23:07:54Z, pushed 5 s later (one commit), 0★, `license: MIT` with a real LICENSE
file. README is a tutorial for the vendor's product: **how to sign up** (`portal.predictefy.com/keys`), the
**pricing page**, "15 credits" per scan, and `npx skills add https://docs.predictefy.com/ --skill …` to install
their agent skill. No `ref=`/`utm_` tracking params in the tree (checked) — a plain funnel, not a tracked one.

## The funnel shape (folder 3)

`arbitrage.js` (20 lines) is the whole "bot": `client.router.fetchArbitrage({contracts:100, venues:'kalshi,polymarket',
minEdge:0, limit:100})`, re-asked every 5 s while the vendor returns `meta.source === 'computed-fallback'`,
counting `credits: times.length * 15`. **All edge computation happens on Predictefy's box**, behind a paid plan and a
**beta** SDK. That is the metered-API class: nothing to audit, nothing to depend on.

## The one real implementation (folder 1, 507 LOC) — read, and it is decent

- **Matching** (`match.js`, `fuzzy.js`): exact normalised title, or fuzzy Dice score ≥ 0.80 with ≥ 3 shared words
  **and identical number tokens and identical limit words** (`not|never|no|before|after|above|below|over|under|by`).
  Good guards — **but no deadline check and no resolution-criteria/oracle check.**
- **Pricing** (`price.js`): `polyAsk` takes the **lowest** ask across the book (avoids the descending-ask trap that
  broke our own first probe); Kalshi ask from the book complement; NO ask on Polymarket derived as `1 − bestBid(YES)`.
- **Fees**: Kalshi `ceil(0.07 · C · p · (1−p) · multiplier)` using **`series.fee_multiplier`**; Polymarket
  `C · rate · p · (1−p)` with `rate` read from **`feeSchedule.rate`**, falling back to a flagged `{rate: 0.05, assumed: true}`.
  Both laws match ours; the per-series Kalshi multiplier and the `assumed` flag are the two details worth copying.
- **Pass condition**: bigint fixed-point, `left = (1 − k − p)·C − fees > 0`, size = min of both legs' top-of-book.

## Their own live scan, and why it does not hold

`1-venue-apis-only/scan-results.txt` (saved **2026-12-23T14:17Z**): Kalshi **146,191** open markets,
Polymarket **52,536** → **180 matched pairs** → checked the 60 lowest listed totals → **17 passed**.

I hand-verified the three largest "left" values against the venues live today (keyless):

| Their row | left | What the venues actually say |
|---|---|---|
| Putin/Zelenskyy next meet **in Turkey** — Poly YES 0.0250 + Kalshi NO 0.8800 = 0.9050 (size 22) | **0.0873** | **Different windows.** Kalshi `KXPUTINZELENSKYYLOCATION-28-TUR` closes **2028-12-31** (*"before Dec 31, 2028"*); Polymarket `5104731` resolves **"by December 31, 2027"**. A 2028 meeting resolves Polymarket NO **and** Kalshi YES → buying Poly-YES + Kalshi-NO **loses both legs** (`left` = **−0.905**). Their Kalshi `yes_ask` now reads **0.17**, not the 0.025 their table implies for that leg. |
| Will 2026 be the **hottest year on record** — Kalshi YES 0.968 + Poly NO 0.016 = 0.984 | **0.0135** | **Different criteria.** Kalshi: GISS LOTI *"above the 2025 value **and** 1.28 °C"*. Polymarket: *"the numerical rank … hottest = number 1"*. Not the same event. (Their Polymarket fee read is right: `feeSchedule {rate 0.01, exponent 1, takerOnly}`.) |
| Will **Ajax** win the 2026-27 Eredivisie — 0.130 + 0.850 = 0.980 (size 71) | **0.0056** | Kalshi `no_ask_dollars` = **1.0000** (no NO offer to lift), Polymarket spread **0.11** on $2.27k liquidity. The 0.02 "edge" sits inside the spread, and the 0.85 NO leg is `1 − bestBid`, not a quoted NO ask. |

**Conclusion: the top three of its 17 "passing" pairs are title matches, not equivalent contracts** — a
2028-vs-2027 window, a compound-vs-rank resolution rule, and a spread. This is exactly the cross-venue
false-pair class the `cross-venue-matching-guards` card already asks to guard against, and it is why a
title+numbers+limit matcher is a candidate generator, never a verdict.

None of this contradicts our own numbers: they are **within-venue** (Polymarket min `ask(YES)+ask(NO)` 1.0010,
Kalshi 1.0005, monotone ladder min 0.9990 gross). A cross-venue pair is a different inequality, and their scan
is not evidence for it.

## Fit table

| Donor component | Verdict |
|---|---|
| Predictefy free/paid paths (folders 2, 3) | ❌ **do not depend** — paid meter, beta SDK, computation off-box |
| Cross-venue title+numbers+limit matcher (folder 1) | ⚪ concept only — the two guards it lacks are already carded on `cross-venue-matching-guards`; this is independent evidence FOR them |
| Kalshi `series.fee_multiplier` + `feeSchedule.rate` with a flagged `{rate: 0.05, assumed}` fallback | ⚪ corroboration for `paper-ledger-fee-fidelity` (we model 0.07 flat and read `feeSchedule.rate` in `fee.ts`) |
| `polyAsk` = lowest ask across the book; bigint exact comparisons | ⚪ our probes already do this since the descending-ask fix |
| The read host `external-api-read.kalshi.com/trade-api/v2` | ⚪ note: the donor already moved to the read host our 2026-12-23 research brief flagged as the Dec-24 migration |
| Live-scan output | ❌ not evidence (see above) |

**No approval ask** (nothing adoptable). One AUDIT INPUT block appended to `cross-venue-matching-guards`.

## Honest caveats

- Created 5 seconds before its push: one squashed commit, no history to review.
- `npm test` in folder 3 fails on a fresh clone until `npm install` pulls `@predictefy/sdk@1.0.0-beta.20`
  (I hit that, then re-ran: 6 pass). Classified as a missing-dependency step, not a repo defect.
- Folder 2's passing-pair test moves **"capped IOC test orders"** — the free-plan path reaches an order-placement
  call. Do not run it against a funded key.
- I did not run any live Predictefy call (paid, and no key), and did not run their full scan (146k markets).
  The three hand-checks above are read-only venue API calls.

## Sources

- Clone `/tmp/audit_20261224/kalshi-polymarket-arbitrage-bot` (shallow, 2026-12-24)
- Read at source: `1-venue-apis-only/{fuzzy,match,price,venues}.js`, `scan-results.txt`, `3-predictefy-arbitrage-endpoint/arbitrage.js`
- Live probes: Kalshi `external-api-read.kalshi.com/trade-api/v2/markets/<ticker>`,
  Polymarket `gamma-api.polymarket.com/markets?id=<id>` (probe script `~/.hermes/cache/scratch/probe_20261224/pair_verify.py`)
