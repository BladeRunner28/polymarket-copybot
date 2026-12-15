# Asset audit — `arifintahu/aapm` (2026-12-14)

**Verdict: ❌ DROP — a competent demo prediction-market dApp on a local chain; zero fit with a CLOB copy-trading stack, and it needs keys the bot may never hold.**

Seeded into the queue by this run's radar pass and claimed while reading the queue; recorded here
so the claim is closed. No ask raised.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-aapm-20261214

---

## What it is

**AAPM** (Account Abstraction for Prediction Markets): a pnpm/Turborepo monorepo — Solidity 0.8.39
Foundry contracts, a Fastify relayer API, and a React/Vite front end — that runs a **parimutuel**
yes/no prediction market on a local Anvil chain (or Sepolia/BNB testnet). Users sign in via Web3Auth
(Google) or a browser guest key, get a CREATE2 smart account, and a relayer submits owner-signed
batches gaslessly. Winners split the losing pool minus a 2% fee; market outcomes are **decided by
the market owner** (README: "not audited… the market owner still decides every outcome"). Labelled
`status: demo`.

## Anatomy that drove the verdict

| Fact | Value |
|---|---|
| Licence | **MIT** (ordinary text, `Copyright (c) 2026 AAPM contributors`) |
| Stars / forks / issues | ★7 · 0 · 0 |
| Activity | created 2025-10-28; **pushed today 2026-12-14**; commits today are README screenshot/UX/security PRs — actually maintained |
| Size | 117 files; 10 `.sol` (4 src, 5 test, 1 deploy script), 49 `.ts/.tsx`, 13 test files |
| Tests / CI | Foundry `forge test` + Vitest/Vitest tests; `ci.yml` runs `forge fmt --check`, `forge build --sizes`, `forge test`, ABI-drift check, plus `pnpm turbo lint typecheck test build`; **latest 3 runs reported `completed/success` (2026-12-14)** |
| Keys / telemetry | `RELAYER_PRIVATE_KEY`, `ETHERSCAN_API_KEY`, `VITE_WEB3AUTH_CLIENT_ID` for testnet; none of this belongs in our stack |

## Verified machinery (read-only)

- `PredictionMarket.sol` implements parimutuel yes/no betting, owner resolution/cancel, void after a
  missed 7-day resolution window, and a 2% fee on the losing pool; `SmartAccount` /
  `SmartAccountFactory` implement owner-signed batch execution with CREATE2 accounts.
- `SECURITY.md` records three of four known contract issues fixed, one open (owner-decided
  resolution), and the README lists four explicit before-mainnet gates. Honest self-grading.
- I did not clone or run anything (cron constraint); CI state is read off the Actions API.

## Fit table against our stack

| Component | Fit | Card |
|---|---|---|
| Parimutuel market contracts | ❌ **not portable** — Polymarket is a CLOB; our book consumes CLOB trades/prices and never settles pools | none |
| Relayer / smart-account / Google-login flow | ❌ **violates our ground rules** — requires wallet keys and a funded relayer; the bot never handles private keys | none |
| React dApp / explorer | ❌ **no fit** — our dashboard is Next.js over Prisma; this is a consumer wallet UI | none |
| Foundry test/fuzz patterns | ⚪ concept only — not needed, no Solidity in this repo | none |

## Integration proposal

None. No code, no dependency, no card. It is a different product category (consumer dApp on a
parimutuel demo market), not an instrument for the copy lane.

## Honest caveats

- Not executed; tests and CI are reported state (3/3 latest runs success), not my run.
- Demo status: owner-resolved outcomes, mock USDC, explicit "not audited" notice — nothing here is
  production venue logic.
- Carding: no existing roadmap card asks for anything this repo provides, so no `AUDIT INPUT` block
  was appended; the queue entry is the record.
