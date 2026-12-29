# Asset audit — Hiberius/polymarket-bot-graveyard — 2026-12-29

**Verdict: KEEP as a reference corpus (post-mortems of six bots in the lanes we trade, by someone who lost money
learning it); nothing vendorable and nothing I want copied — the value is the death certificates.** MIT with a
real `LICENSE` (plus `LICENSE-DOCS`), 48 files, 1.1 MB, 4 commits (2026-07-04 → 2026-12-29), 1★. IOC screen clean
(exit 0). Candidate from `copybot-edge-scan` 2026-12-29T17:25Z (highest score in that scan, 15).

"Between March and June 2026 I built six trading bots for Polymarket, one after another. None of them found an
edge." Real money lost: **<$60**, all in the first two weeks — after which **the wallet was banned** and everything
else was paper. `docs/AUTOPSY.md` (197 lines), `journey/` (7 chapters), plus the actual code of each bot under
`bots/`.

## The scoreboard, in their words

| v | Bot | What it tried | How it died |
|---|---|---|---|
| v0 | Apex Predator | Avellaneda–Stoikov market maker on binaries | spread params up to **129 %**, wrong USDC address (native instead of USDC.e), **56,000+ orders rejected by the CLOB → wallet flagged/banned** |
| v1 | Shadow Sniper | **copy-whale** + momentum + neg-risk arb + cross-venue | **bought 9 times, never sold** (no auto-exit) |
| v2 | Phantom | BTC 5-min UP/DOWN via 3-AI consensus | the "+profit" was **BTC beta, not alpha** (UP 87 % win rate riding an uptrend, DOWN 50 %); the 5-min book is fully arbitraged |
| v3 | Long-Tail Sniper | AI scanner over 480+ "slow" markets | funnel collapsed: **13,860 signals → 0 fills**; AI latency 2–11 s vs a <1 s window |
| v4 | Maker-Only BTC | Chainlink fair-price maker + maker rebate on BTC 5m/15m/1h | 55 days paper: raw pnl **−$58.34**, adjusted **−$277.09** — "the maker LOST"; a LUT calibrated in one regime used 55 days later |
| v5 | Oracle Gap | measure the edge forward on real outcomes before risking a cent | **proved the edge did not exist**: sports Brier **0.2377** (0.25 = coin flip), realized edge **−2.86pp** on 332 resolutions; BTC–Deribit WR **49 %** (n=35) |

## The three findings that bear on our book

**1. "The truth is in the database, not in the bot's reports."** Their v2/v4 reports printed raw `pnl` (+$2,491.86)
next to `adjusted_pnl` (+$649.11 / −$277.09) and the bot *"lied about its own P&L, confusing raw pnl, adjusted_pnl
and the difference"*. This is precisely today's self-audit finding on our side — the capital digest headlining the
raw ledger ($6,851.54) against the EOD's fill-aware net worth ($4,548.15), 1,076 never-filled legs carrying
+$2,303.39 — arriving as the #1 cause of death in an independent graveyard. Our `2d2ed916` disclosure is the
correct response; this is the corroboration, not a new ask.

**2. The order-spam ban is a real failure mode — and we are not exposed yet.** 56,000+ rejected orders got their
PolyMarket wallet flagged and then banned. `grep -E 'postOrder|createOrder|placeOrder|/order\b' src` finds **no
live order-submission path in our repo** (we are paper-only by construction), so there is nothing to guard today.
Recorded as a **precondition for any live executor**: a reject-storm circuit breaker (N rejects in M minutes → halt
and page) has to exist before a real order goes out. No ask raised — nothing is live to protect.

**3. Their coin-flip results agree with ours.** Sports Brier 0.2377 / realized edge −2.86pp over 332 resolutions and
BTC–Deribit WR 49 % over 35 are the same statement our own reads keep making: the flow is a coin at its price and
the fee is the loss. Their gate (`graduated=FALSE` on every category) is the shadow-first discipline we run.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| Six bots' code (`risk/cvar.py`, `kelly.py`, `vpin.py`, `calibration_gate.py`, …) | our RuleSet rails, gates, sizing | ❌ nothing to take — their own verdict is that each was wrong |
| Post-mortems (`docs/AUTOPSY.md`, `journey/`) | our cards, reviews, `research-asset-audit-pipeline` | ✅ **reference** — the v0 order-spam ban and the v4 raw-vs-adjusted lie are quotable evidence |
| `calibration_gate.py` (graduated=TRUE gate) | our pre-registered bars | ⚪ same shape, ours is stricter |
| Licence | MIT + LICENSE + LICENSE-DOCS | ⚪ ours to read, nothing to vendor |

**No approval ask.** Batch note on `research-asset-audit-pipeline`.

## Sources

- Clone `/tmp/audit_20261231/polymarket-bot-graveyard` (48 files, 4 commits, HEAD `ac2868c`); `README.md:1-110`,
  `docs/AUTOPSY.md` (grep of every numeric line), `journey/{04-maker-btc,05-oracle-gap,99-lessons}.md`
- IOC screen exit 0 · our own `grep` for a live order path: none in `src/`
