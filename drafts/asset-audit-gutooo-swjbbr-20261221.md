# Asset audit — `LabelLevelTongs41/gutooo` + `Decicliraise/swjbbr` (2026-12-21)

**Verdict: 🔴 DROP both — they are not projects, they are mirrors.** Each is an existing repo's
tree (95 → 96 files; 30 → 31 files) plus **one added `SIGNALS.md`** and a promo comment line
prepended to every source file, published by two accounts whose whole purpose is that link. The
real assets are the two upstreams they copied: `leftamber/Polymarket-AI-Trading-Bot` (46★, **no
licence**) and `Synpath-ai/prediction-market-arbitrage-trading-bot` (45★, MIT, built on the
`Synpath-ai/synpath` SDK — **238★, MIT**, the one thing here worth a look).

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-gutooo-swjbbr-20261221

---

## Provenance — both are clones with an injected promo file

| | clone | upstream | delta |
|---|---|---|---|
| `LabelLevelTongs41/gutooo` | created 2026-12-21T20:26:59Z, 96 tree entries, TS, 0★, no licence | **`leftamber/Polymarket-AI-Trading-Bot`** — 46★, 31 forks, TS, created 2026-10-02, pushed 2026-10-21, **license: null** | **+ `SIGNALS.md`** |
| `Decicliraise/swjbbr` | created 2026-12-21T20:27:44Z, 31 tree entries, Python, 0★ | **`Synpath-ai/prediction-market-arbitrage-trading-bot`** — 45★, 15 forks, MIT, created 2026-09-27, pushed 2026-10-15 | **+ `SIGNALS.md`** |

- `SIGNALS.md` is the whole payload: `Daily trading signals & picks → https://194-242-56-10.sslip.io/m/gh`.
- Every file in both repos opens with the same comment — `// 📡 Signals → https://194-242-56-10.sslip.io/m/gh`
  in `dist/logger.js`, `dist/ai/AiAgent.js`, `dist/trading/ArbEngine.js` … and
  `# 📡 Trading signals: …` in `config.py`, `requirements.txt`, `tests/conftest.py`. Both repo
  `homepage` fields point at the same `194-242-56-10.sslip.io/m/gh` (a bare IP behind sslip.io).
- **The accounts are the tell.** `LabelLevelTongs41` — created 2026-08-09, **51 public repos, all
  0★**, several carrying the identical line (`aqkazu` "free trading signals — daily picks",
  `bcvqxc` "Cryptomator Crypto Library 📡 …", `azdqms`, `atqkgo`). `Decicliraise` — created
  2026-08-01, **46 public repos, all 0★**, and its **bio is the link**: "Crypto markets & bots ·
  free picks → https://194-242-56-10.sslip.io/m/gh".
- Commit author dates are older than the repos (2026-12-02 and 2026-12-20): the trees were built
  elsewhere and pushed at 20:26/20:27 UTC within 45 s of each other. **I did not fetch the promo
  host** — a bare IP that only exists to be clicked is not something to resolve from this box.

## Code scan — the bodies look faithful, the risk is the funnel

- No payload in either tree: grep for `eval(`, `child_process`, `atob`, `Buffer.from(…base64)`,
  `exec(`, `subprocess`, `curl | sh` finds **nothing**; the only occurrences of the sslip host are
  comments.
- Network targets are the public ones the upstreams use — gutooo: `gamma-api` / `data-api` /
  `clob.polymarket.com`, Binance/Coinbase/Deribit price feeds, `openrouter.ai` + `api.openai.com`
  (its "AI agent"); swjbbr: `api.synpath.dev` only.
- **The one dangerous ask is in the code, not the spam**: gutooo's `dist/polymarket/ClobTrading.js`
  builds an `ethers` `Wallet`/signer from a `privateKey` and then a CLOB `apiKey`/`apiSecret` —
  i.e. it wants a wallet key pasted into config. A spam-mirrored repo is the worst possible place to
  put one.

## What the upstreams actually are

**`Synpath-ai/prediction-market-arbitrage-trading-bot` (MIT)** — cleaner version of the same idea and
**fee-aware**: `per_contract_fee()` from synpath's `FeeSchedule` (per-venue taker fee, Kalshi's
rounding noted), `profit = 1.0 − cost − fees`, Kalshi and Polymarket taker schedules both passed
in, 14 tests, no orders placed. Its README states the premise plainly:
*"buying YES on one platform and NO on the other can cost less than the $1 the pair always pays out."*

**`leftamber/Polymarket-AI-Trading-Bot` (unlicensed)** — TypeScript, `@polymarket/clob-client` +
`ethers` + `express` + React dashboard; bundle arbitrage (YES+NO≠$1), market making, BTC-15m
signals, an "AI agent" over OpenRouter/OpenAI, `dist/` committed.

**`Synpath-ai/synpath` (MIT, 238★, Python, 0.12.0 on 2026-11-30, 17 releases)** — the interesting
object: one API for Kalshi, Polymarket, **Polymarket US** and **Opinion**; smart order routing across
venues at the lowest price *after fees*; cross-venue **market matching with settlement rules
compared**; advanced order types; and **tick-level Kalshi order-book history**. Deps:
httpx, pydantic, cryptography, eth-account, pyjwt[crypto], websockets.

## Fit vs our book — the premise is the one we already closed

| Claim | Our measurement |
|---|---|
| bundle arb `YES+NO < $1` | complete sets **0/77 at parity** (Fed Jan basket −2.20¢); NegRisk basket −2.20¢ |
| cross-venue YES/NO pair | `kalshi-pm-btc-pair-read-20261217` GATE FAIL — fatal-oracle 0.0139/0.0070, net medians −0.0227/−0.0237 |
| BTC 15m signals | `btc-noncopy-lanes-read`: **1,469/1,469 skipped**, counterfactual edge −0.0522/$1 CI [−0.0939,−0.0096] |
| "AI agent" picks | ML lane: JEV AUC **0.5109 vs price 0.6247**, gate `improves: false` |
| market making | our maker shadow lane; the desk's own spread-floor / maker-safeguard work is ahead of anything here |

The 12-19 `bgdnkor/poly-edge` audit already named the extra failure mode a naive `Σask < 1` trips on
(unfilled option slots). Nothing in either mirror changes that.

## Honest caveats

- I read the trees, the promo injection and the risk-relevant files; I did not execute either repo
  (both need `pip install`/`npm install`, and gutooo expects a wallet key).
- The bodies match the upstreams by tree-diff, not by a file-by-file hash comparison — the promo
  comment line was prepended to every file, so a byte-diff would be noise.
- Whether the promo host serves a real signals page, an affiliate funnel or something worse is
  **unknown and untested by design**.
