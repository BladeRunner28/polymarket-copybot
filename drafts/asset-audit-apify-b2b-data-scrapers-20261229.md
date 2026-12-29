# Asset audit — meher20100/apify-b2b-data-scrapers-python — 2026-12-29

**Verdict: DROP — it is not a Polymarket project and it contains no Python.** 5 files, 1,264 lines, all of them
either a licence, a price list, a Google site-verification stub or two n8n workflow exports. MIT, 0★, created and
pushed 2026-12-29 (13:26Z / 17:00Z). IOC screen clean (exit 0) — nothing in it to screen. Candidate from
`copybot-edge-scan` 2026-12-29T17:25Z.

## What is actually in the repo

```
LICENSE                                                   (21 lines)
README.md                                                 (65 lines)
google57e6b2b01bae9d1a.html                               (1 line — site verification)
workflows/clinicaltrials_biotech_catalyst_monitor_v2.json (586 lines)
workflows/shopify_competitor_price_monitor_v2.json        (591 lines)
```

`README.md` is a **price table of 11 paid Apify Actors** ("pay-per-event", "$0.00005 Actor start fee"), each row a
link to `apify.com/mehdad-datalabs/...`: Shopify scraper, podcast-host email finder, **Polymarket Live Odds, Volume
& Arbitrage Scraper** (row 3), YC startups lead scraper, Greenhouse/Lever jobs scraper, ClinicalTrials, pharmacies,
CFPB complaints, biotech scientists, bug bounty, Civitai. `grep -i polymarket` matches **only that row's link**.

So: an SEO/lead-generation link farm. The Polymarket "product" is a paid Apify Actor hosted elsewhere (same family
as yesterday's `metafoxdev/apify-polymarket-arb-scanner`, which at least shipped a scanner).

## Why it surfaced — a scan-precision note

The candidate matched on the description phrase *"Polymarket odds/arbitrage"* (and the `polymarket` topic tag)
while shipping **zero** code on the topic. Nothing in the repo would have disproved the match without cloning,
which is the cheaper half of the audit — but the *description* itself advertises the spam: "B2B data scrapers",
lead generation, a list of scraper products.

**Filed as an instrument note, not fixed here:** a description-side negative filter for the obvious
lead-gen/scraper-farm shapes (b2b / lead gen / email finder / scraper api / apify actor / "Ready-to-run … examples")
would have dropped this before it reached the report. Not applied in this audit — the scanner's filter is the
scanner owner's instrument (see `research-asset-audit-pipeline`).

## Fit table

| Component | Verdict |
|---|---|
| 11 Apify Actor links | ❌ paid third-party products, none of them ours or free |
| `*.json` n8n workflow exports (Shopify price monitor, ClinicalTrials catalyst monitor) | ❌ unrelated domains, and an n8n export is a config dump |
| Polymarket odds/arbitrage Actor | ❌ a paid product page, no code in this repo |
| Licence MIT + LICENSE | ⚪ irrelevant — nothing to take |

**No approval ask.** Batch note on `research-asset-audit-pipeline`.

## Sources

- Clone `/tmp/audit_20261231/apify-b2b-data-scrapers-python` (5 files, HEAD `f2d5a53`); `git ls-files` + `wc -l`;
  `README.md:1-25`; `grep -rni polymarket` → 1 link row only
- IOC screen exit 0
