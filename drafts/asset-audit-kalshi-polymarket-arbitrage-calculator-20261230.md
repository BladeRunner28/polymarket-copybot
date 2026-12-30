# Asset audit — Akbar-Anvarkhujaev/kalshi-polymarket-arbitrage-calculator — 2026-12-30

**Verdict: DROP as code (a single self-contained HTML calculator, `license: none`, nothing we need), KEEP as the
best-verified fee reference this series has produced — and it pointed at the one document that CORRECTS the
fee-rounding note I wrote on 12-29.** 5 files (`.gitignore`, `README.md`, `index.html` 259 lines,
`tests/model.test.js` 77 lines, `assets/screenshot.png`), 1 commit (2026-12-30T09:47Z, pushed 61 s later), 0★,
`license: none`. IOC screen clean (exit 0). **Its 7 tests pass** (`node --test tests/`).

"Calculates the price gap and profit for arbitrage between Kalshi and Polymarket, after fees and interest… the page
doesn't fetch live prices or place trades." You type both prices in; it solves for the break-even price against
three goals (break even / beat idle cash / hit a target return) and models slippage, deposit fees, rebates, fixed
costs, days to payout, **and the chance the two markets settle differently**.

## Its numbers agree with what we already model — and it verifies them against published tables

| Venue | fee when the order fills now | this repo's model |
|---|---|---|
| Kalshi | `0.07 × shares × price × (1 − price)` | ✅ identical to our `fee.ts`, rounded up to **$0.0001** |
| Polymarket (intl) | `0 to 0.05 × shares × price × (1 − price)` by market type | ✅ rate 0.05 matches our captured `sports_fees_v3` `feeSchedule.rate` |
| Polymarket US | `0.0695 to 0.11`, by 30-day volume | ✅ same figures the 12-28 arbedge audit found on docs.polymarket.us |

`tests/model.test.js` checks its fee function against the venues' **own published 100-share tables** — Polymarket
`[0.05→$0.24, 0.10→$0.45, 0.15→$0.64, 0.30→$1.05, 0.35→$1.14, 0.50→$1.25]` (all reproduce `rate·C·p·(1−p)` to the
cent: 100·0.05·0.15·0.85 = 0.6375 → $0.64), rate-0.01 markets (`0.10→$0.09`, `0.50→$0.25`), and Polymarket US
`0.0695` (`0.01→$0.07 … 0.50→$1.74`). It also asserts **`bank(0.025) = 0.02`, `bank(0.035) = 0.04`** — banker's
rounding, exactly as docs.polymarket.us states and as the 12-28 audit noted. Kalshi maker: `0.0175` rate for
resting orders in some series (`restfee` → $0.4375 on 100 @ 0.50) and **zero** for a plain resting order.

## The correction: Kalshi does NOT ceil to the cent for everyone

Yesterday's `bt-fee-maker-calibration` note recorded a four-donor convergence on "Kalshi ceils its fee to the whole
cent **on the whole order**" and priced our gap at +16 % on a 4×0.19 leg. This repo links
**`docs.kalshi.com/getting_started/fee_rounding`**, which I fetched today (HTTP 200) — and the actual mechanics are
a **balance-grid** artefact, not a cent ceiling:

- `trade_fee = ceil_6dp(model_fee)` — the model fee is rounded up to **$0.000001**, for everyone.
- The *balance* is aligned to the user's grid: **$0.0001 for direct members** (account opened on kalshi.com or the
  app — including API keys made while signed in there), **$0.01 for non-direct members**.
- `aligned_change = floor_precision(revenue − trade_fee)`; `rounding_fee = (revenue − trade_fee) − aligned_change`;
  net fee = trade fee + rounding fee − **rebate**, always ≥ $0.00.
- **A per-order fee accumulator** carries overpaid rounding across all the order's fills and rebates it in the
  user's precision increments (their worked example: three fills of $0.004 → the third rebates $0.010, $0.002
  carried). "Regardless of whether the fills are taker or maker."

So the cent ceiling is the **non-direct** case and is largely refunded; for a retail direct member the fee is the
raw model fee to within **$0.000001**. Our `fee.ts` (raw, no ceiling) is therefore right to a ten-thousandth of a
dollar, and the +16 % figure from yesterday applies only to a non-direct account. Correction appended to the card.

Remaining true half-cent exposure on our side: Polymarket rounds **to the nearest cent, banker's rounding** while our
`round2` is half-up — they differ exactly at `x.xx5` (their `bank(0.025)=0.02`, ours would give 0.03). Sub-cent,
but it is the convention the venue publishes.

## The term we do not model at all: interest on idle cash

Verified from both venues' own docs today:

- **Kalshi pays 3.65 % APY** on *"your cash and open positions, including the collateral behind your positions"* —
  "variable", accruing daily and paid monthly (`help.kalshi.com/en/articles/13823847-apy-on-kalshi`).
- **Polymarket international: 3.25 % a year on flagged markets only**; **Polymarket US: 3.5 % with ≥ $25,000
  open** (the repo's test asserts `calc(us, 1000, …) → 0` below the threshold).

Our book carries **$6,818.19 cash** and pays/earns none of this. At 3.65 % that cash is worth **≈ $248.86/yr,
$0.68/day** — the honest baseline against which "is trading worth it" has to be argued. That reframes the gate
arithmetic: C-200 currently loses $1.99/leg while the same capital would earn ~$0.68/day idle. Recorded as a
reference on the goals/capital card, not as a proposal.

## Fit table

| Component | Ours | Verdict |
|---|---|---|
| Verified fee table (3 venues, 2 rounding conventions, maker rates) | `fee.ts` + `data/fee-schedules.jsonl` | ✅ **reference** — confirms our law; corrects the ceiling note; names the banker's-rounding half-cent |
| Interest-on-idle-cash term | nothing (we model no yield) | ✅ **reference** — $248.86/yr on today's cash, the baseline the goal review should quote |
| "Settle differently" risk term | `cross-venue-matching-guards` (4-condition refusal) | ⚪ they price the probability as an input; we refuse the pair — ours is the stronger rule |
| Break-even solver against three goals | our ladder gate | ⚪ nice UX, no new math |
| Code (`index.html` model, 259 lines) | — | ❌ `license: none`, and it is a calculator for a pair you hand it |
| Tests | — | ⚪ 7 pass, and they are the reason its numbers can be trusted |

**No approval ask** (nothing adoptable, nothing licensed; the two facts are references).

## Sources

- Clone `/tmp/audit_20261233/kpac` (5 files, 1 commit); `README.md`, `tests/model.test.js` read in full
- `node --test tests/` → **7 passed**; IOC screen exit 0
- `https://docs.kalshi.com/getting_started/fee_rounding` (fetched 2026-12-30, HTTP 200) — direct member $0.0001 vs
  non-direct $0.01, `ceil_6dp`, fee accumulator, worked example
- `https://help.kalshi.com/en/articles/13823847-apy-on-kalshi` → 3.65 % APY; `https://docs.polymarket.us/fees` →
  banker's rounding FAQ, 70 % API taker rebate, interest-on-open-positions page
