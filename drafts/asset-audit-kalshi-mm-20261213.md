# Repo audit — `kel-reid/Kalshi-Trading-Bot`

**Audited:** 2026-12-13 · **Source:** `copybot-edge-scan` (job `69f32469caf4`), candidate [7]
**Verdict: ADOPT THE MATH, NOT THE CODE.** Three transferable formulas, zero transferable execution.

---

## Identity — this is not the almach situation

| dimension | this repo | `0xalmach/polymarket-arbitrage` |
|---|---|---|
| size | 118 files / 1,588 KB | 38 files / 11,600 KB |
| code | **97 `.py` / 34,944 lines** | 26 `.rs` / 79 KB |
| payload waste | none | `demo.mp4` = 10.4 MB of 11.2 MB |
| tests | 30+ files, largest 57 KB | none |
| commits | 197, PR-driven, CodeRabbit reviewed | — |
| CI | **green on all 5 most recent runs** | real, but tiny |
| license | MIT | MIT |
| stars | 0 | 0 |
| author | senior SWE, acct since 2014, 20 repos | Telegram funnel |
| homepage | none | `t.me/almachquant` |

CI: `2026-12-12T21:23 success · 19:34 success · 19:20 success · 19:16 success · 18:51 success`

This is a genuine engineering artifact. The README's framing is the tell: *"every design choice starts with
one question: what happens to open orders and positions when something goes wrong?"* — and the test suite
backs it (`test_startup_and_reconnect_resilience.py` 57 KB, `test_accounting_invariants.py` 31 KB,
`test_price_velocity.py` 36 KB). Production infra is real: Docker, Terraform on a DigitalOcean droplet,
Doppler secret injection, PostgreSQL, Prometheus → Grafana Cloud, GHCR deploys.

## What it actually is — and is not

**It executes on Kalshi only.** Despite the GitHub description ("Market maker for Kalshi **and
Polymarket**"), Polymarket appears in exactly four places — `data/polymarket_feed.py` (423 lines, real:
microprice, staleness, WS subscription), `utils/polymarket_discovery.py`, `strategy/fair_value.py`, and
`strategy/market_maker.py`. **Zero order-placement paths outside `execution/` reference Polymarket.**
Open issue **#77** confirms the intent: *"add Polymarket CLOB integration … in two staged phases"* —
stage 1 (data) is shipped, stage 2 (execution) is not.

So Polymarket here is a **price oracle for Kalshi**, not a venue.

**Scope:** in-season US sports (NCAAF filtered to Power 4 / Army-Navy / Notre Dame / CFP), expiring within
8 days, Avellaneda–Stoikov quoting with inventory skew `r = mid − q·γ`, `RISK_GAMMA` 0.7,
`MIN_SPREAD` 4¢.

**Scale is microscopic.** `ORDER_DOLLARS` default **$1.00**. `MAX_SESSION_LOSS_CENTS` **300** ($3.00) and
`MAX_SESSION_FEES_CENTS` **250** ($2.50), either of which triggers quiesce → liquidate → *rotate away from
the market*. That design is itself a finding: the author built a "cut and move on" loop, which is what you
build when you expect to bleed.

**There is no backtest.** Issue **#86** is explicit: *"Currently, the repository only persists its own
orders (`orders`), own executions (`kalshi_fills`), and 60s PnL snapshots"* — prospective only, no replay.
With issue #76 admitting `market_maker.py` is a 2,513-line class with a 623-line `_tick()`, there is **no
published evidence of edge and no machinery to produce it.** Same evidentiary status as our own Phase 1
proposal: a plausible mechanism, unmeasured.

## The three things worth taking

### 1. The breakeven spread floor — the missing precondition for our Phase 1

```
SpreadFloor = max( MIN_SPREAD,  ceil( 2 · ceil(Fee(S)) + TargetEdge ) )
```

The insight is the **ceil**: Kalshi rounds fees up to the integer cent *per fill leg*, so at 50¢ the fee is
`ceil(0.07 × 50 × 50/100) = ceil(1.75) = 2¢`, round trip 4¢. *"Quoting a 1¢ or 2¢ spread near 50¢
guarantees negative expected value, regardless of fill rates."* That is a floor derived from the fee law,
not a heuristic.

**But the ceil artifact is Kalshi-specific and does not apply to us.** Polymarket bills a percentage. I
recomputed the floor under our own law (`fee = C · rate · p · (1−p)`, taker pays, maker pays zero):

| entry price | stake | fee @5% | fee/stake | edge needed |
|---|---|---|---|---|
| 0.05 | $0.05 | 0.238¢ | **4.75%** | 0.238pp |
| 0.10 | $0.10 | 0.450¢ | 4.50% | 0.450pp |
| 0.20 | $0.20 | 0.800¢ | 4.00% | 0.800pp |
| 0.35 | $0.35 | 1.137¢ | 3.25% | 1.137pp |
| 0.50 | $0.50 | 1.250¢ | 2.50% | 1.250pp |
| 0.80 | $0.80 | 0.800¢ | 1.00% | 0.800pp |
| 0.95 | $0.95 | 0.238¢ | 0.25% | 0.238pp |

At rate 1% (most non-sports markets) every figure divides by five. **As a maker the entire column is
zero** — Polymarket charges the taker.

Two consequences:

- **The fee is not what kills a low-price taker.** A 0.20 entry needs only **0.80pp** of edge. Our C-200
  problem is not fee arithmetic; it is that realised edge is **−14.1%/leg**. No spread floor rescues a
  negative-edge strategy. The floor stops a maker quoting *too tight*; it cannot fix bad selection.
- **Phase 1 (wide-book maker) gets its fee hurdle for free.** Maker pays 0, so the entire floor reduces to
  `MIN_SPREAD` plus target edge. That makes the wide-book-maker proposal *easier* than the note assumed.

Cross-check against our measured book: fee/notional of **2.50%** matches the model at an average entry
near 35–40¢, which is consistent with the realised mix. The model agrees with the data.

### 2. Post-fill quiescence & toxic order clustering — a toxicity proxy we lack

The reasoning (§300) is the same question our ML lane failed to answer, approached structurally instead of
statistically:

> *"If your Bid is filled, the probability of an immediate follow-up sell order is significantly higher
> than baseline."*

Their answer is not a model — it is `POST_FILL_PAUSE_SECONDS = 12.0`, a flat 12-second quoting pause after
any fill, "so the order book can settle". Plus a fast-market kill: a 6¢ mid move inside 20 seconds pulls
all quotes for 30 seconds.

Given that fill-toxicity came back **underpowered** (n=404, needs 800–6,200 labelled fills) while our fills
are measurably adverse, a deterministic pause is the only intervention available today. It is testable
now, without labels: does PnL per filled leg improve if the bot refuses to re-quote for N seconds?

### 3. Cross-venue fair-value anchor with age decay

`strategy/fair_value.py` blends the Kalshi mid with the Polymarket **microprice** at `base_weight = 0.35`,
decaying linearly with anchor age and collapsing to pure Kalshi mid (`weight = 0.0`) when the anchor is
missing, stale, wide-spread, or invalid — with a `reason` string for every fallback. Clean, honest
structure. Relevant to us only if we ever run a second venue; carded, not scheduled.

Also worth keeping as a parameter playbook — a form of hard-won knowledge we are currently re-deriving by
loss: price collar 10–90¢, pre-settlement liquidation 90 min before expiry, expiration blackout when mid
enters 15–85¢ near settlement, fast-market pull on 6¢/20 s.

## Verdict

**Do not vendor.** Reasons in order:
1. It cannot trade Polymarket. Our venue is Polymarket; its execution path is Kalshi + RSA signing, and we
   have no Kalshi trading credentials (market data only).
2. No backtest exists, so adopting it buys an unmeasured strategy — exactly what we already have.
3. Their own issue #76 says the strategy file needs decomposing before it can be extended; importing a
   2,513-line monolith to modify it is a net loss.
4. $1 quotes and a $3 loss cap are three orders of magnitude below our $1,500 lane.

**Do port, as arithmetic (≈40 lines total):**
- `calculate_spread_floor_cents()` logic → a `makerSpreadFloor(price, feeRate, targetEdge)` gate on the
  Phase 1 maker path, with the ceil removed (Polymarket doesn't round) and the fee term zeroed (maker
  pays nothing → floor = `MIN_SPREAD + targetEdge`).
- The post-fill pause as a **deterministic toxicity defence** — the only fill-toxicity intervention
  available while the label population is underpowered.

**Revisit if** the author ships #77 stage 2 (Polymarket execution), at which point this becomes the most
directly relevant repo we have found — it would be a working two-venue maker with safeguards we would
otherwise re-derive from losses.

---

### Process note
I made an arithmetic error in the first pass of the fee table — printed `fee_cents/price` as "as % of
price" without converting cents to dollars, which inflated every entry 100× (450% instead of 4.5%). Caught
and recomputed before writing this document. The corrected table cross-checks against our measured
fee/notional of 2.50%, which is why it is here.
