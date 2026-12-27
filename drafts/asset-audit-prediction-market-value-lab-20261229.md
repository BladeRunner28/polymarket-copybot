# Asset audit — bobaoxu2001/prediction-market-value-lab — 2026-12-29

**Verdict: DROP as a dependency — `license: null` and NO `LICENSE` file in the tree, so nothing is ours to take —
but this is the most methodologically serious project in the whole audit series, and three of its practices are
worth recording as concepts.** 567 files, **217 commits**, 365 MB (mostly data), created 2026-07-27, homepage
`pmvl-api.vercel.app`. Candidate from `copybot-edge-scan` 2026-12-27T05:07Z (0★).

## What it is

"Read-only research and paper-trading platform that scans Kalshi and Polymarket for executable value and
arbitrage, then publishes an **immutable, auditable track record** of what it recommended and how those calls
actually resolved." A real monorepo: `packages/shared` (decimal money, payload store, research archive),
`packages/market-normalization` (venue providers incl. a Cleveland Fed feed), `apps/extension` (a browser
extension), `apps/web`, `api/`, `services/`, `scripts/`, `tests/`, alembic migrations, `vercel.json`, Makefile,
ruff. Python + TypeScript.

IOC screen: **exit 4 (no HIGH)** — the two informational hits are its own settings loader
(`env_file=(REPO_ROOT / ".env")`, pydantic) and its browser extension's `content_scripts` manifest entry. No
harvesting.

**No licence.** `gh api` reports `license: null` and there is no LICENSE file among the 567 — so no code, no
bundled data, nothing vendored. Concepts only, and they are the value here.

## Three practices worth recording

**1. An independence gate that refuses to issue a probability.** The README states it plainly: *"Every analytical
page here except one is downstream of a probability estimate, and **the independence rule below refuses to
produce one for most markets**. That is correct, and it is why the ranked list is usually empty."* A model that
is not independent of the venue's price is not allowed to publish an estimate — so the "edge" cannot be the
market price talking to itself. That is the discipline our ML lane exists to keep (a model that reads the price
and calls the residual "edge" measures nothing).

**2. They shipped their own refutation.** `docs/adr-003-withdraw-the-pilot.md` (accepted 2026-08-07) withdraws
their paid pilot — zero of five seats sold — because: *"**1. The model does not beat the market.** `pmvl
retrodict` replays the models against already-settled markets and scores them against the venue's own price at
the same instant. On 92 crypto forecasts across four lead times: …"*. A written ADR that kills the product idea
on its own measurement is the same shape as our pre-registered bars — and a reminder that our own goal review
has the same obligation.

**3. Fee realism, including the rounding convention.** `packages/shared/src/pmvl_shared/money.py` works in
`Decimal` and *"Fees are **ceiled** here (the exchange rounds fees up)"*; the README explains the consequence
that nobody models: *"Kalshi ceils its fee to the whole cent **on the whole order**, so on a 1¢ contract the fee
alone is a full cent"*. So a $0.34 quote costs 37.2¢ to enter and needs a **37.2 %** win rate to break even, not
34 %. That is the same break-even-as-all-in-cost identity our 2026-12-22 fix (`f3b02c65`) settled, plus the
order-level ceiling that neither our `fee.ts` nor the two other donors implement — **and** it contradicts the
`math.ceil`-per-contract convention in `arbedge-mcp` (2026-12-28 audit) once size enters.

Also present: checksum-sealed snapshot manifests with an atomic publication gate (`tests/test_snapshot_manifest.py`,
`tests/test_atomic_publication.py` — the manifest+checksum gate exists so a byte changed after publication is
detected), a 40 MiB deployment-snapshot ceiling with a separate retention policy for the research archive, and a
`/cost` surface that answers without any probability estimate at all.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| Independence gate (no estimate when not independent of price) | ML-1 labels, price-edge, our gates | ⚪ **concept** — recorded, no ask |
| `retrodict`-style self-scoring + ADR that withdraws the idea | our pre-registered bars, goal review | ⚪ **concept** — the practice we already run; a written ADR form of it is worth a note |
| Decimal-exact money + **fee ceiled on the whole order** + break-even = all-in cost | `fee.ts` (no ceiling at order level), `payoff.ts` (`f3b02c65`) | ⚪ **concept**: the order-level ceiling is the one missing term; the break-even identity already matches |
| Checksum-sealed immutable track record | our ledger + git + drafts | ❌ we have the property by other means |
| Cleveland Fed / venue providers, browser extension, web app | out of our stack | ❌ |
| Code or data | **no LICENSE** | ❌ not ours to take |

**No approval ask** (unlicensed donor, nothing adoptable). Batch entry + the three concept notes go on
`research-asset-audit-pipeline`; the order-level fee ceiling and the independence gate are appended to
`bt-fee-maker-calibration` / the ML lane card as concepts only.

## Sources

- Clone `/tmp/audit_20261229/prediction-market-value-lab` (217 commits, 567 files, 365 MB)
- Read at source: `README.md:1-40`, `docs/adr-003-withdraw-the-pilot.md:1-26`, `docs/NEXT_STEPS.md:13`,
  `packages/shared/src/pmvl_shared/money.py`, `packages/shared/src/pmvl_shared/research_archive.py`
- IOC screen: exit 4, no HIGH (`scripts/audit-ioc-screen.py`)
- Tests **not run**: the monorepo needs its own lockfile/venv and a Postgres instance; I read its test files
  instead (manifest checksum gate, atomic publication, extension packaging)
