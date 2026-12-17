# Asset audit — `MohfezRahman/kalshi-trading-bot` (2026-12-16)

**Verdict: ⚪ WATCH — read the post-mortem, adopt no code.** Real, substantial, production-shaped
(24,813 Python LOC, real Kalshi RSA-PSS signing, real `py_clob_client`), and its incident write-up is
worth reading — but it is **unlicensed**, its core bet (multi-LLM consensus) is the hypothesis our ML
lane already took to null, and the only Kalshi thing we retired was the **copy-routing leg**
(user decision, option A, 2026-09-13) — Kalshi research is live and was never closed.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-kalshi-trading-bot-20261216

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **none** — no `LICENSE` file; 0★ · 1 follower; owner account since 2019-01-01, 19 public repos |
| Provenance | created 2026-12-16T22:37:44Z, pushed **5 s later**, **one commit**: "Initial commit … (v4.9)". `CHANGELOG.md` runs back to 2026-03 and `POST_MORTEM.md` describes a Mar-2026 live incident → a private repo dumped public with history squashed |
| Size | 108 files / 1.2 MB; 75 `.py` / **24,813 LOC** (all compile); 25 test files; **no CI** |
| Deps | `requirements.txt`: requests, httpx, `cryptography`, anthropic, google-genai, groq, openai, python-dotenv, psutil, aiohttp, websockets, discord.py, pydantic |
| Secrets in tree | none (AKIA / ghp_ / sk- / PEM / xox / AIza scan: clean); `.env.example` is template-only with a placeholder guard that refuses to start on template-shaped keys |

## It is the real thing, technically

- **Kalshi auth is genuine**: `kalshi_api.py` (44.7 KB) does RSA-PSS signing with
  `KALSHI-ACCESS-KEY` / `KALSHI-ACCESS-SIGNATURE`, private-key loading from PEM, base64 of the PSS
  signature — that is the real Kalshi write-auth path, not a mock.
- **Polymarket side uses the real signer**: `polymarket_api.py` imports `py_clob_client`, with
  `eth_account` — the opposite of the stub we found in the Jev repo today.
- **Scale is real**: `bot.py` 4,794 lines / 87 funcs (`KalshiBot`, `RiskGuard`); `agents.py` 2,583
  lines / 14 classes (multi-LLM: Anthropic, Gemini, Groq, DeepSeek, OpenAI); `model_router.py` 408
  lines; `arb_agent.py` 624 lines (cross-venue "lock-in" opportunities); 61 WebSocket references;
  `MAX_SPREAD_CENTS = 8`; `VERSION = 4.9.0-MASTER-AUTO`.
- Docs are unusually complete: README 37 KB, CHANGELOG 24 KB, POST_MORTEM, RUNBOOK,
  DEPLOYMENT_GUIDE, DESIGN_GOALS, SKILL.md, `.cursor/rules`. Root also carries ~20 `debug_*.py`
  scripts and deploy unit files — an unpolished dump, not a curated release.

## Why it is not our tool

1. **Unlicensed** → the code is all-rights-reserved by default; we cannot lift a line of it.
2. **Kalshi order entry is not open to us keyless** — what the user retired on 2026-09-13 (option A,
   `retire-kalshi-copy-routing`) is the **copy-routing leg only**: the venue gate
   (`scripts/score-trades.ts:579-586`) tested `copyScore >= 80 && confidence >= 0.75` where
   `confidence = (pre-boost composite − 35)/65`, i.e. two stages of the same score that rules could
   no longer both clear; 0 Kalshi trades as of that review (the leg has since fired four times on
   2026-12-13/14, and the blocker was the −$50 venue breaker at −$50.44 — see
   `drafts/kalshi-copy-routing-reopen-20261216.md`). The rest
   of the Kalshi programme is NOT closed and never was: 7 Kalshi crons green (`kalshi-shadow`,
   `kalshi-shadow-report`, `kalshi-venue-shadow`, `kalshi-tape`, `kalshi-macro`, `kalshi-pm-pair`,
   `kalshi-1c-queue`) plus `kalshi-repo-watch`. A live Kalshi order path would still need a key.
3. **Its edge thesis is the one we falsified.** Five parallel LLM agents → weighted consensus → Kelly
   is exactly the "LLM has edge on prediction markets" hypothesis; our own measurement is ~coin-flip
   discrimination (JEV AUC 0.5109 vs 0.6247 price-only, gate `improves: false`).
4. **No copy-trading** (wallet-following) anywhere in the tree — nothing for C-200.

## What is worth reading (ideas, not code)

- **`POST_MORTEM.md` — the Mar-14 incident.** A single $42.91 loss (−58.5% of a $73.38 balance) from a
  news-confirmation false positive on a *price* market. Their five aligned failure modes map cleanly
  onto rules we already hold, stated better than we state them: hard-block news confirmation on price
  markets; strip date/year/timezone tokens from subject matching; **cap** a score boost
  (`min(0.90, old + 0.10)`) instead of overwriting the consensus; and a hard contract cap below 10¢
  that no "aggression" path may bypass. "Bypass mechanisms are the most dangerous code" is the line
  worth keeping.
- **`RiskGuard`** — portfolio-level flash-crash flatten: if total portfolio value drops >15% within
  one hour, cancel every order and market-exit every position (the "ghost trigger" is gated so it
  only fires on a live WSS, never on the REST fallback). We have a realized-DD cap; a *rate* trip
  (loss per unit time) is a different trip and is not in our RuleSet today.
- **Placeholder-key guard** — refuse to start when an API key still looks like a template value.
  Cheap, and it is the same class of lie our scanners already try to avoid by reporting UNAVAILABLE.

## Verdict

**WATCH, docs only.** Nothing adopted, nothing raised. If the DD-rate trip or the
placeholder guard looks worth pricing, that is a separate Lane A proposal with its own falsifier —
not something to port from an unlicensed repo.
