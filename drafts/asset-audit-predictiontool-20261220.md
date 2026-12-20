# Asset audit — `nikgemini9-lab/predictiontool` (2026-12-20)

**Verdict: 🔴 DROP — it is not a repo, it is a landing page.** Two files, 3,183 bytes, one commit:
`index.html` (2,856 B) and a 327-byte `README.md`. No code, no licence (all rights reserved), no
tests. It advertises a paid SaaS at predictiontool.ai, and the product's own data is a paid API
behind an MCP endpoint that ships **no code here either**.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-predictiontool-20261220

---

## What the tree contains

| File | Bytes | What it is |
|---|---|---|
| `index.html` | 2,856 | marketing page: `<h1>Prediction Tool</h1>`, CTA button to predictiontool.ai |
| `README.md` | 327 | "AI picks, whale alerts, smart money maps and copy trading… Free plan: 1 AI analysis a day. Pro: unlimited analyses" |

- created 2026-12-20T00:39:41Z, pushed 6 s later, 0★, 0 forks, `license: null`, `lang: HTML`, topics `ai, kalshi, polymarket, prediction-markets`
- homepage set to `https://predictiontool.ai/`; links X `@predictiontool_` + Telegram `t.me/predictiontoolai`
- the sibling it points at, **`nikgemini9-lab/predictiontool-mcp`** (created 2026-12-19T18:08Z), is 4
  files too — `README.md`, `LICENSE` (MIT), `server.json`, `gemini-extension.json` — and its README
  says it plainly: *"This repository holds the listing. The server itself is hosted at
  predictiontool.ai."*

Same account also publishes `Awesome-Polymarket-Tools` and `Awesome-Prediction-Market-Tools`
(curated lists), plus a dozen unrelated X/pump.fun scanners. The pattern is a funnel: list repos →
site → paid plan. We audited a directory of this class on 2026-10-24
(`drafts/asset-audit-awesome-polymarket-20261024.md`).

## The product it sells, checked

- Site copy: **"90% win rate"**, "$1 for 3 days", "Get My Winning Edge". There is no published
  track record, no contract, no sample size — an unfalsifiable claim of exactly the kind this
  project has spent the year refuting.
- The MCP surface (per its README) is three **read-only** tools over public data:
  `search_markets`, `get_market`, `top_markets` — "Yes price, 24h volume, closing date", no auth,
  30 calls/min per IP. Its differentiator is the **"AI probability estimate"** with a date.
- We already measured that differentiator and it does not clear the bar: our ML lane's JEV AUC
  **0.5109 vs price 0.6247** — the model is worse than the market price, gate `improves: false`
  (`data/jev-shadow-summary.json`). A "90% win rate" AI pick service over the same public prices is
  selling the thing our own measurement puts below the baseline.

## Fit table

| Component | Verdict | Why |
|---|---|---|
| Any code | ❌ | there is none (2 files, 0 `.py/.ts/.js/.sol`) |
| "AI probability estimate" | ❌ | measured worse than price here (AUC 0.5109 vs 0.6247) |
| Remote MCP (3 read-only tools) | ❌ not installed | same public endpoints we already pull keyless (gamma, CLOB, data-api); no depth, no fee, no size in its tool output; and a paywalled thin client on someone else's domain is a tool-surface grant we do not need |
| Whale alerts / smart-money maps | ⚪ already ours | we hold `PaperTrade`/`DecisionJournal` wallet history and the orcalayer taxonomy (2026-12-18 audit) at a quality this cannot match |
| Copy trading / "daily signals" | ❌ | Lane A; no pre-registration, no measurement, no falsifier |

## Honest caveats

- I did not sign up or pay: the $1 trial is a card charge on a same-day site and the claims are
  unfalsifiable, so there is nothing to buy that would produce evidence.
- The MCP endpoint (`https://predictiontool.ai/mcp`) is live per its README; I did not call it. That
  is deliberate — adding an MCP server is a tool-surface grant, and this one has no code to inspect.
- The three "whale/smart-money" features might be real products; nothing in the repo lets me check.
