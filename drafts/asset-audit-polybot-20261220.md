# Asset audit — cryptuon/polybot (2026-12-20)

**Verdict: DROP for adoption.** MIT, active, green CI and real code — but it is a
full alternative Python stack whose flagship strategy premise our book has already
refuted, whose copy-trade module is below our baseline, and whose live trading path
is broken on an archived SDK. Nothing to adopt; no approval ask raised.

- Repo: https://github.com/cryptuon/polybot
- Slug: `polybot` · Audit date: 2026-12-20 CST · Queue source: radar-seed
- Served at: http://192.168.1.10:3013/drafts/asset-audit-polybot-20261220

---

## 1. What it is

PolyBot is an agent-driven, Python trading framework for prediction markets:
a FastAPI service + Vue dashboard + SQLite/DuckDB stores + NNG-style service
split + a guarded MCP server, with 10 built-in strategies (arbitrage, copy
trading, spread farming, statistical arb, calendar spread, resolution arb,
momentum, poll divergence, volume spike, AI model). It is a complete platform,
not a library — everything it does, our Rust sidecar + TS pipeline + Prisma book
already does in our own stack.

The README is honest and unusually well-behaved for this radar:

> **Project status (December 2026).** PolyBot is alpha software.
> - **Live Polymarket trading does not work right now.** Order placement uses
>   `py-clob-client`, which Polymarket archived after the CLOB V2 cutover on
>   28 April 2026 … Market data and shadow (paper) trading still run.
> - **Kalshi and Opinion venues are stubs**, and the multi-venue `BaseVenue`
>   layer is not yet wired into the scanner/executor.
> - **MCP paper/live order tools are in progress**: … `shadow_*`,
>   `submit_order`, `cancel_order` and `close_position` call client methods
>   that do not exist yet.

"No returns are promised or implied"; "the repo does not yet include backtests
or published results for any strategy". No telemetry markers, no token, no paid
tier — this is not a funnel.

## 2. Anatomy facts that drove the verdict

| Fact | Value |
| --- | --- |
| Licence | **MIT** (`LICENSE` present, © 2024–2026 Dipankar Sarkar) |
| Activity | created 2025-12-25, last push **2026-12-20**, 32 commits in last 30 d |
| Community | ★39 · forks 22 · 37 open issues · 0 releases/tags via API |
| Size | 654 KB · 266 files · ~1.21 MB Python (157 files) · 95 KB Vue · 56 `.md` |
| Tests / CI | 44 files under `tests/` · `.github/workflows/ci.yml` — last 5 `main` runs all `success` (2026-12-19/20) |
| Packaging | `pyproject.toml` (hatchling, `requires-python >=3.11`), `dev` extra, ruff + mypy strict, Dockerfile, lockfile |
| Key/secret requirement | `POLYMARKET_PRIVATE_KEY` only for the live executor (`services/executor.py` gates on `has_private_key`); paper/shadow needs none |

**Suite not executed by this audit** (worker constraint: never clone, install or
run candidate code). CI state above is the repo's *own* reported state from the
Actions API, not a run I verified. A green 5-run streak with 44 test files is
still a real quality signal in a space where most candidates have no tests at all.

## 3. Verified machinery (read in source)

- **Fee model — `src/polybot/strategies/fees.py` (54 LOC).** `FeeSchedule` built
  from Gamma `feeSchedule.rate` / `exponent`, `feesEnabled == false` → rate 0;
  per-share taker fee `rate * (p(1-p))^exponent`. This is the same law our
  `src/lib/fee.ts` / `fee-capture.ts` implements, and ours goes further (per-market
  capture, `feeType` discriminator, venue-vs-proxy pricing verified within 0.5%,
  `data/fee-schedules.jsonl`). **Not a gap.**
- **Depth-walked pair fill — `src/polybot/strategies/depth.py` (114 LOC).**
  `fill_pair` walks both ask ladders chunk-wise, stops the moment
  `(1 − pair_price − pair_fee)/pair_price < min_profit_pct`, budgets pre-fee
  cost + fee, returns shares/cost/fee/worst-price limits. Correct, careful
  implementation; the strategy `arbitrage.py` fails closed without a book
  fetcher, pre-filters on top of book, skips fills < 5 shares (Polymarket minimum
  order size), cooldown 300 s, max 5 concurrent. **The premise is the complete-set
  YES+NO < $1 arb — already measured dead in our book** (0/77 complete sets at
  parity, floor 0.1¢ above parity; any taker fee makes it negative; Phase C card
  records the closure). Good arithmetic on a closed opportunity.
- **Copy trading — `src/polybot/strategies/copy_trade.py` (729 LOC).** Ranks
  "whales" by 30-day PnL and win rate, mirrors proportionally (1%, $500 cap),
  confidence from whale history. This is exactly the copy-wallet selection
  approach our book closed on four independent nulls (own Spearman +0.048;
  external split-half 0.011, p=0.39, best past decile −4.7% OOS). **Behind our
  baseline**, not a donor.
- **Resolution arb — `resolution_arb.py` (315 LOC).** Needs a Perplexity API call
  at ≥0.85 confidence to judge whether a market resolved, min edge 0.10, ≤168 h
  to resolution. LLM-judged resolution duplicates our research bot and our
  venue-truth clarification reads (`c200-resolution-clarification-read`,
  `jev-resolution-lag-alert`); we settle from the venue, not a model opinion.
- **Calendar spread — `calendar_spread.py` (388 LOC).** Pairs markets by
  "similar question" LLM match at ≥0.75 confidence and trades a ≥3¢ divergence.
  No compound-question or equivalence guard in the pairing path; our
  cross-venue matching-guard work (`cross-venue-matching-guards`, Phase C) is the
  considered version of this problem.
- **Platform layer — `risk/manager.py` (555 LOC), `mcp/approval.py` (292 LOC),
  `core/shadow_tracker.py`, `services/scanner.py` / `executor.py`.** Position /
  daily-loss / exposure caps, paper-by-default with per-strategy promotion, an
  approval queue only a human CLI can clear, MCP tools that cannot self-approve.
  Same roles as our RuleSet caps + approvals page + Prisma paper ledger, in a
  different language. Concept only; nothing we lack.

## 4. Fit table vs our roadmap

| Component | Fit | Card / reason |
| --- | --- | --- |
| Complete-set YES+NO arb + depth walker | ❌ not portable | Premise closed in our book (0/77 at parity; fee-negative). Phase C owns the arb lane and records the closure — an open card asking for it would be a wrong verdict; none does. |
| Fee schedule parsing (Gamma) | ❌ already ours | `src/lib/fee.ts`, `fee-capture.ts`, `data/fee-schedules.jsonl` — ours is per-market captured and venue-verified. |
| Copy-trade whale mirroring | ❌ behind baseline | Copy-wallet selection closed on four nulls (settled decision, do not re-litigate). |
| Resolution arb (Perplexity-judged) | ⚪ concept only | Duplicates research bot + venue clarification reads; no card asks for LLM resolution confidence. |
| Calendar spread (LLM question-match) | ⚪ concept only | `cross-venue-matching-guards` covers the equivalence-guard problem more carefully; no card asks for a calendar-spread strategy. |
| Guarded MCP server + approval queue | ⚪ concept only | Our approvals page + agent tooling already fill this role; no card asks for an MCP server. |
| Risk caps / shadow runner / dashboard | ❌ duplicate stack | RuleSet exposure caps, paper ledger, Next dashboard. |

## 5. Cost / risk if adopted (why not)

- **Stack duplication:** Python FastAPI + Vue + SQLite/DuckDB + NNG services vs our
  Rust sidecar + TS pipeline. Adopting it as a dependency would mean running a
  second full trading platform beside the live lane.
- **Broken live path:** order placement depends on `py-clob-client`, archived
  after the CLOB V2 cutover; migration to `polymarket-client` is an open issue.
  Even as a reference implementation its execution layer is stale.
- **Private-key requirement** for the live executor; our never-handle-keys rule
  keeps it read-only regardless.
- **Alpha/stub surface:** Kalshi/Opinion venues are stubs; MCP order tools call
  methods that do not exist; 0 releases; 37 open issues.
- **LLM dependency** in two strategies (Perplexity) — untrusted-code hygiene plus
  a paid metered API.

## 6. Honest caveats / what is genuinely good

- Clean MIT licence, active development (32 commits/30 d), green CI on `main`,
  44 test files, strict mypy/ruff config, and a README that openly states alpha
  status and broken live trading. This is one of the better-built candidates the
  radar has surfaced — it is dropped on **fit**, not on quality.
- No loss disclosures (it publishes no results at all, and says so).
- The test suite was not run here; CI claims are the repo's own. If a future pass
  needs the depth-walk arithmetic as a reference, `depth.py` / `fees.py` are ~170
  LOC MIT and can be reimplemented from the definitions in an afternoon — but no
  card asks for it and the complete-set premise stays closed.

## 7. Recommendation

**DROP** — do not install, do not vendor, do not raise an approval ask. Record
the finding on the `phase-c` card note as an audit input. Re-open only if a
future Phase C design needs a fee-aware two-leg ladder walker *and* the
complete-set premise is re-measured open (it is not today).
