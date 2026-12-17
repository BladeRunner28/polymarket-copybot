# Asset audit — `dovafy-labs/polyedge-extension` (2026-12-17)

**Verdict: 🔴 DROP on fit — but ⚪ note for provenance: it is the only one of today's three that is
properly licensed (MIT) and whose release artifact verifies (SHA-256 matched byte for byte).**
The repo itself ships **no extension source**, and the analytics it sells — orderbook VWAP
slippage, NegRisk complete-set arbitrage, cross-venue spread — are a re-dress of depth we already
capture plus an edge we measured to a gate-fail today.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-polyedge-extension-20261217

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **MIT** ✓ (real `LICENSE` file, 1,068 B) |
| Provenance | created 2026-12-17T06:34:27Z, one commit: "feat: release PolyEdge Browser Side Panel v1.0.0 & X-Ray Userscript" |
| Repo contents | 9 files: README 9.0 KB, LICENSE, `.gitignore`, 4 PNG screenshots (≈0.9 MB), **1 userscript 5.6 KB / 152 LOC** |
| **Extension source in repo** | **none** — no `manifest.json`, no background/sidepanel JS in the tree |
| Release | `v1.0.0` → `polyedge-extension-v1.0.0.zip`, **122,234 B** |
| SHA-256 | `e2157e18a89e341c9d5eed86f7c40f3b73de56251ec72641dbfa9b860781bf24` — **matches the README's published hash exactly** ✓ |
| Distribution | GitHub Releases only; README claims the Chrome Web Store banned prediction-market extensions (Aug 2026 "Regulated Goods and Services", codename *Grey Copper*) — **unverified** |

## What verified, and what did not

**Verified** (downloaded the release and parsed it): the zip is a real Manifest V3 extension —
16 files, `manifest_version: 3`, `version 1.0.0`, permissions `sidePanel, storage, alarms`,
`host_permissions` limited to `polyedge.dovafy.com`, `polymarket.com`, `kalshi.com`, background
service worker declared. The published integrity hash is correct, which is more than most repos in
this shape manage.

**Not verified**: the Chrome Web Store claim (no primary source), and the marketing screenshots.

**The gap that decides it**: the extension's logic is not in the repository at all — it is a
minified bundle inside the release asset (`assets/sidepanel.js` **289 KB on 63 lines**,
`background.js` 10 KB on one line → 66 "LOC" of JS total). So the repo is documentation and a
userscript; nothing auditable ships in source.

## What it does with the browser

The side panel calls a paid RapidAPI endpoint and a first-party MCP host:

```
https://polyedge-polymarket-kalshi-arbitrage-orderbook1.p.rapidapi.com/v1/market/depth
https://polyedge-polymarket-kalshi-arbitrage-orderbook1.p.rapidapi.com/v1/markets/compare
https://polyedge.dovafy.com/mcp
https://polyedge.dovafy.com/live?ref=ext_share        ← referral
```

That is the same shape as the other two candidates today: a free browser shell around a metered
API, with referral links in the shipping bundle.

## The premise, against our own numbers

The README's pitch is that the displayed probability is the midpoint rather than the fill, and that
the profitable responses are NegRisk complete-set baskets and cross-venue spreads.

- **Complete-set / NegRisk — measured dead in our own project** (12-11): `0/77` markets at parity,
  the book floor **0.1c above parity**, "any fee at all (0.01-rate two-leg at p=0.5 ≈ 0.5c) puts it
  firmly negative"; 23 further markets had empty asks. The naive multi-outcome form printed fake
  edges of **+21.6¢ / +63.9¢ / +97.8¢** on partial baskets and one complete basket summing to
  **1.0220** — an overround against the buyer.
- **Cross-venue — GATE FAIL as of today** (`data/kalshi-pm-btc-pair-read-20261217.json`, 120,481
  samples / 5,614 windows on the identical-settlement BTC 15-minute family): best net median −0.0227
  and −0.0237, EV after fatal-oracle haircut −0.0606 / −0.0557, CIs excluding zero.
- **Slippage-depth — we already capture it.** Our own sampler stores `up_cum_1c` / `up_cum_2c` /
  `down_cum_1c` / `down_cum_2c` and per-level depth per snapshot, i.e. the executable price at size,
  which is the one thing this panel claims to add. No gap to fill.

## NOT portable

The bundle (unusable — minified, and we cannot verify what the 289 KB contains), the side panel UX,
the RapidAPI dependency, the MCP host. The userscript is MIT and readable — it renders an isolated
Shadow-DOM pill showing book depth at $500/$2K/$5K. It is a display widget for a browser; we have no
browser-facing lane.

## Honest caveats

- The extension bundle was inspected for structure and endpoints only. I did not attempt to
  de-minify or audit 289 KB of shipped JS, and I would not load it into a browser.
- The Chrome-policy claim is worth a separate check if browser distribution ever matters to us — it
  would explain why prediction-market tooling has moved to GitHub Releases, and it is the only
  genuinely new piece of market context in the three repos.
