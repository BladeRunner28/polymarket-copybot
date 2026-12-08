# Asset audit — `swaphunt/pmfees` (2026-12-07)

**Verdict: ⚪ WATCH — take the time axis, take no code.**
MIT, ★1, created 2026-11-11, 32 commits, pushed today, CI reported green. It is a small, honest,
well-tested encoder of the Polymarket / Kalshi fee schedules — and the interesting part is not the
Python library (we must never ship a fourth copy of the fee law, `src/lib/fee.ts` header). It is
that its **effective-dated schedule** is the time axis our fee guard is missing. Applying it
refutes most of a number this week's brief published: of the 73 fee stamps that disagree with
today's venue rates, **68 were correct for their own fill time**; only **5** are stale, for
**$6.87**. The approved guard's 5% trigger trips at **7.0%** as written and reads **0.8%** with the
time axis.

Dashboard: http://localhost:3013/drafts/asset-audit-pmfees-20261207

---

## What it is

Pure-Python (stdlib only, `dependencies = []`) library + CLI that prices one order on three venues:
polymarket.com international, Polymarket US, and Kalshi. Rates, tiers, multipliers and rounding
rules live in `src/pmfees/data/prediction_market_fees.json` (9 KB) and nothing hardcodes a rate
(`rates.py`, 18 KB). `core.py` (36 KB) computes `fee = C × rate × p × (1 − p)` with `Decimal`,
per-venue rounding, a break-even helper, per-fill basket pricing, and — the part that matters here —
`period_at(when)` / `at=` so a fill is priced with the rates **in force at its own time**.
The owner also sells a paid x402 fee API and a calculator site off the same rates file.

## Anatomy that drove the verdict

| Fact | Value |
|---|---|
| Licence | MIT (`LICENSE`, 2026 SwapHunt, ordinary text, no carve-outs, no NonCommercial clause) |
| Activity | created 2026-11-11, pushed **2026-12-07**, 32 commits, release v0.5.0 |
| Org | `swaphunt`, created 2026-10-30, 0 followers, 4 public repos — a 5-week-old vendor org, not a community project |
| Size | 27 files, `.py` 149 KB / 15 files, `.md` 32 KB / 2, `.json` 37 KB / 3 |
| Tests / CI | `tests/` 63 KB in 6 files; CI matrix 3.10/3.12/3.13 running `pytest -q`, `ruff`, `mypy --strict`, plus a wheel-install smoke test |
| CI state (reported, not executed) | latest runs 2026-12-07T14:26Z `completed/success` (3 incl. the merge); one same-day 06:30Z run `failure`, fixed by 14:26Z — live development, no `action_required` |
| Keys / telemetry | none required, none described; anatomy reads `key=no`, `telemetry=no`, `stub=no` |
| Registry listing | "listed on Awesome Prediction Market Toolkit" badge — a self-serve directory, **not** vetting |

## Verified machinery (what I actually checked)

**The fee law matches the venue, not the README.** `docs.polymarket.com/trading/fees.md` (fetched
today) states `fee = C × feeRate × p × (1 − p)`, makers pay 0, and the current table. Their
`polymarket_global.schedule[0]` (effective 2026-11-20T23:59Z) reproduces that table **row for row**:
crypto BTC 5m/15m 0.05, other crypto 0.01, sports 0.05 (incl. NFL/CFB), finance 0.05, tech 0.05,
politics-elections 0.05, politics-other 0.01, economics/culture/weather/mentions 0.01, geopolitics 0,
combos 0.05, other 0.05. The **pre-reprice** base block (crypto 0.07, politics/finance/mentions/tech
0.04, econ/culture/weather 0.05, sports 0.05) matches, independently, both the
`programs/fee-and-rebate-changes-november-2026` page and **our own 2026-11-18 read** recorded in
`scripts/fee-schedule-delta.py`. That three-way agreement (their JSON ↔ venue docs ↔ our prior read)
is the only claim in this audit that rests on two independent sources.

**Per-fill time semantics are real and tested, not decorative.**
`PolymarketGlobal.period_at(when)` walks the dated schedule and returns the last period whose
`effective <= when`; `fee(..., at=...)` stamps `details["fill_time"]` and `rate_period`. The tests pin
the boundary inclusively (`2026-11-20T23:59:00Z` → 0.01, `23:58:59Z` → 0.07), pin a `+01:00`-offset
input to the same instant, and pin the pre-change subcategory fallback (`Politics (elections)` →
`Politics` 0.04 before the change, its own 0.05 after). `tests/test_polymarket_nov_2026.py` also
asserts the same fills priced on both sides of the change sum correctly (`1.31250 + 0.18750`).

**Rounding.** Polymarket's doc confirms 5-decimal precision ("the smallest fee charged is 0.00001
USDC"); the JSON's `decimals: 5` matches. The **mode** (`half_up`) is their choice — the doc says
only "rounded" — and is unconfirmed. It is worth ≤ $0.000005 per leg; immaterial at our sizes, stated
as a convention rather than a verified fact.

**Kalshi.** `Rounding.apply` implements `trade_fee = ceil_6dp(model_fee)` then
`aligned_change = floor_precision(revenue − trade_fee)`, which is steps 1–3 of
`docs.kalshi.com/getting_started/fee_rounding.md` (fetched today) almost verbatim, including the
direct-member $0.0001 vs FCM $0.01 distinction. Correct as far as I checked — and irrelevant to us:
Kalshi copy-routing is retired, and `grep` finds no `0.07·C·p·(1−p)` anywhere in `src/lib` (the only
fee formula in the tree is the Polymarket curve). It is a concept, not a gap.

**Not modelled: per-series rates.** Their category table cannot price a series override — their own
notes admit "NBA and college football markets at 0.03… each market's `feeSchedule` is authoritative".
Our book has **33 legs at 0.03** in the 60-day window, so pmfees would misprice exactly those. It is a
*temporal* oracle, never a per-market rate source; our gamma capture is.

**I did not run their suite.** Cron approval layers block script execution via flags and this job
never executes candidate code; the CI verdict above is read off `actions/workflows/ci.yml/runs`.

## What the audit measured on our book (read-only, no candidate code)

Prompted by their schedule, I classified our own fee stamps against the reprice — the question this
week's brief said could not be answered "without a time-stamped schedule". Population: `PaperTrade`
`isDemo=0`, settled, `botId='BANKROLL_200'`, last 60 days, joined to gamma's own `feeSchedule.rate`
via `data/fee-rate-crosscheck-20261207.json`. Level: one leg. Clock: `openedAt`.

| Window | Priced legs | Disagree with **today's** rate | Opened **before** 2026-11-20T23:59Z (correct for their time) | Stale (opened after, pre-reprice rate) | Excess fee |
|---|---|---|---|---|---|
| 60 d | 984 | 73 (7.4%) | 68 | **5** | **$6.87** |
| 30 d | 639 | 45 (7.0%) | 40 | **5** | **$6.87** |
| 14 d | 338 | 1 (0.3%) | 0 | **1** | $0.42 |

The 68 pre-cutoff rows carry 0.07 (crypto), 0.04 (finance/tech — a rate the reprice *raised* to 0.05,
so those understate) and 0.05 (econ/culture/weather, since cut to 0.01). They are not defects.

**The 5 stale rows are all `feeBasis='proxy'`, all opened after the reprice, all crypto at 0.07 where
the venue now charges 0.01** — four on 2026-11-21, one on 2026-12-06 (`btc-updown-1d-1796490000`).
Cause is visible in the file: `data/fee-schedules.jsonl` has **4,428 rows / 4,420 slugs** and an mtime
of **2026-11-20T15:18Z — 8 h 41 m before the reprice**. Every market that vanished from the capture
falls back to the keyword map, whose crypto 0.07 / politics 0.04 are pre-reprice values. In the last
30 days the basis split is **proxy 545 / venue 233** (70% proxy), so the gap is load-bearing, not a
tail: it is masked only because 74% of the book is sports, where 0.05 is 0.05 in both regimes.

**Why this changes an approved ask.** `rec-b7a9b4320205` (approved today) refuses to publish net
while **>5%** of rows in the read window disagree with a freshly fetched rate. As written that guard
trips at 7.0–7.4% on 30/60-day windows and would block the net publish it was meant to protect — the
6.5% it quoted was a **window artefact of comparing historical stamps to a current schedule**. On the
fill-time axis the same population reads 0.5–0.8% and passes as a monitoring line. The "never
recompute from the keyword map" half of that ask stands unchanged.

## Fit table vs roadmap

| Component | Verdict | Where it lands |
|---|---|---|
| Effective-dated rate table (both regimes, sourced) | ✅ **adopt as a cross-check**, not a dependency | `fee-booking-net-ledger` (PARTIAL, approved) — the guard's missing time axis |
| Per-fill `at=` semantics (`period_at`) | ✅ **concept** — copy the shape, not the file | same card, one condition in the publish path |
| Kalshi taker/maker + `ceil-6dp` + fee accumulator | ⚪ concept only | **no card asks for it** (routing retired; Kalshi legs price quotes, not fills) |
| Polymarket US tiers / Θ / deposit fees | ❌ not portable | different venue, we trade none of it; unverified by me |
| Python lib, CLI, break-even helper | ❌ not portable | no fourth copy of the fee law (`fee.ts` header is explicit); a CLI is a tool, not a capability |
| Their test suite as an oracle | ⚪ reference only | read it when a fee change lands; do not vendor it |

## Integration proposal

1. **Refresh the capture** — `npx tsx scripts/capture-fee-schedules.ts` (Lane B; ~5 min, no read path
   changes). It is 17 days stale and predates the biggest reprice of the book's life.
2. **Put the guard on the fill-time axis** — resolve each row's expected rate from the schedule in
   force at its `openedAt` (the table already exists in `scripts/fee-schedule-delta.py`; pmfees is the
   check that it is right), then the >5% trigger measures real disagreement. One condition, no model
   change, gated behind `FEE_NET_LEDGER`.
3. **Re-stamp the 5 stale legs** ($6.87) — or let the refreshed capture do it on the next pass.

**Effort:** ~1 h. **Risk:** low — read-path condition + a capture write; nothing on the decision side.
**Reversibility:** delete the condition; stamps are additive and re-derivable from the law.

## NOT portable

- The library itself: Python, and it would be a fourth implementation of a law our own header forbids
  copying again.
- Polymarket US (`Θ` tiers, banker's rounding, deposit fees) — we trade polymarket.com only.
- Their paid x402 endpoint and calculator: a vendor funnel around the same free table.
- Their Kalshi series list (195 series) — a maintenance load with no lane to spend it on.

## Honest caveats

- **Vendor-adjacent, 26 days old, ★1.** The project is a content funnel for swaphunt.dev's paid API.
  That does not make it wrong — it checks out against the venue docs, and its 11-18 table matches our
  own read — but it means the repo's value is the *table and the tests*, not a maintainer relationship.
  Re-consult it at the next fee change; drop it at decay if it stops tracking.
- **Category-level, not market-level.** Series overrides (our 33 legs at 0.03) cannot be priced from
  it. Gamma's per-market `feeSchedule` remains source of record; pmfees is the second opinion.
- **CI read, not run.** Green at 14:26Z today; I did not execute it (cron constraint + never run
  candidate code). One same-day red run that was fixed is normal development, not instability.
- **My own numbers have a basis.** "Disagree with today" is not "wrong": 93% of the disagreement is
  historical correctness. Anyone quoting the $56.65 / 13.2% figures without the time axis is quoting
  a window artefact — including this week's brief.
- **Their disclaimer is right where it matters:** "each market's own `feeSchedule` is authoritative".

## Recommendation

**Watch — no adoption.** Take the time axis into the fee guard (raised as one ask, lane A) and refresh
the capture; treat the repo as the standing third-party check on the schedule at the next reprice.
Nothing about it is worth a dependency, and nothing in it is a rate source we should trust over gamma.

*Nothing on the live lane was touched: no rule, size, threshold, config or source file changed. Writes
this run: this draft, the queue record, one inbox ask. Probes live in
`~/.hermes/cache/scratch/pmfees-audit/`.*
