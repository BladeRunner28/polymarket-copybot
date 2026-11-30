http://localhost:3013/drafts/profit-research-20261130

# Profit research — 2026-11-30 (entry 13)

**The filled loss is a closed cohort.** Question and esports together are 128 legs / $2,931 at risk
(54% of the provable book) and carry **−$1,527 = 239% of the −$638 net filled loss** — and they
produced **6 new fill verdicts in seven days**. Question's newest filled verdict is **2026-11-22
(8.0 days)**; esports' is 1.5 days. The only vertical with live provable flow is sports: 39 legs in
7 days, **+$144.66** — but **ex-top-3 −$242.32**. So "the book is losing" describes an aging sample,
and "the live class is positive" describes three legs. Neither is a trend, and today's numbers
cannot support a new rule on either.

Basis (unchanged): cost = `simulatedPositionSize` (**dollars at risk**); PnL = `realizedPnl`,
`status IN ('closed','resolved')` (TR-15 OR), `isDemo=0`; dedupe = first leg per
(bot|wallet|market|outcome); clock = entry vintage; CI = market-clustered bootstrap, 2,000 draws.
Instrument: `scripts/profit-path-research.py` (extended today with §FILL FRESHNESS).

## 1. Measurement

- **Fill-confirmed book:** n=356, $5,421.66 at risk, **−$638.34 → −11.8%**, CI **[−42.2, 26.8]**.
  Delta vs 11-29: +5 legs (+$44.76 risk, −$1.33 PnL) — all five are $5–10 sports clips.
- **ex-$100:** n=333, $3,122, **+$172 (+5.5%)**, CI [−19.4, 34.8]; ex-top-1 −3.1%, ex-top-3 −13.0%,
  ex-top-5 **−19.7%** CI [−35.5, −2.6], ex-top-10 −28.2%. Still tail-carried.
- **$100 clip:** n=23, $2,300, **−$809.85 (−35.2%)**, win 8.7% vs breakeven 14.4%, ex-top-3 −$1,857
  (−80.7%) — **127% of the filled loss**. No new $100 fill in 72h (6 filled + settled since
  2026-11-11 approval, all six full losses; forward clock 6 of 40).
- **Penny band 0.00–0.10** (where the clips live): 19 legs, $964.73, **−$658.21 (−68.2%)**,
  ex-top-3 −$906.43 — 103% of the filled loss.
- **Verticals, fill-confirmed:**

| vertical | legs | at risk | PnL | ROI | newest verdict |
|---|---|---|---|---|---|
| sports | 202 | $2,224 | +$1,018 | +45.8% | 11-30 (0.1d) |
| esports | 73 | $1,392 | −$750 | −53.9% | 11-28 (1.5d) |
| question | 55 | $1,539 | −$776 | −50.4% | 11-22 (8.0d) |
| other | 26 | $267 | −$129 | −48.5% | 11-27 (2.4d) |

  CIs: question [−73.3, −17.3] (win 23.6% vs breakeven 51.2% — the widest win-gap in the book),
  esports [−76.7, −21.5], sports [−23.1, 128.3] with ex-top-3 −14.2% (CI [−41.8, 20.4]).
- **Basis change declared:** the sports bucket is now the canonical UNION token set (folded in
  11-29). Sports reads 131 legs / +91.9% in yesterday's entry and 202 / +45.8% today **for that
  reason**, not because of trading. Question/esports/other are unaffected.
- **Adjudication coverage:** BANKROLL_200 1,132/3,179 = **35.6%** (359 filled);
  STANDARD **0/10,116 = 0.0%, 14th consecutive day**.
- **Where forward flow actually is** (settled, last 7d): B-200 filled 50 legs / $715 / +$70.74;
  B-200 unfilled 150 / $2,547 / $0; STANDARD 71 legs / $709.87 / −$153.87 / **100% NULL**.
  Every unprovable dollar being booked forward is STANDARD's.

## 2. Approved path — deltas only

1. **Maker shadow (item 1): no writer in `src/`, day 13 of the 30-day refutation clock.** The one
   transfer test we ran is negative: STANDARD legs booked at the mid were reachable 0 times in 32
   attempts (11-24). The approved "rest at mid" implementation is therefore likely to fail its own
   200-leg bar by construction — re-scope it to rest-at-ask−1c, or let the clock expire on 12-17.
2. **STANDARD fill adjudication (item 2): 0/10,116, day 14.** New today: STANDARD is now the *only*
   source of unprovable forward legs (71 in 7d), so this is no longer a legacy-cohort problem.
3. **$100 clip / short-TTR block (item 3): moved.** The 07:51 commit today shipped the missing
   reader (`src/lib/mainpath-ttr-block.ts`, call site in `scripts/score-trades.ts`) so
   `apply-mainpath-short-ttr-block.ts` prints a plan instead of refusing. RuleSet still v73, field
   still 0, nothing applied — the apply is now one operator command. Class: 37 legs / $3,700 /
   −$953.06 fill-aware.
4. **ML re-point (item 4): unchanged.** `scripts/fit-fill-model.py` (Kalshi archive, ml-u1) exists
   but its forward gate is tape-anchored C-200 legs — the same 0%-STANDARD hole blocks it.
5. **Kalshi LIP (item 5): still CLOSE, but the ceiling moved.** Live menu 8,748 programs,
   **0 above the $0.0131/contract-hour gate**; max live ceiling **0.010729** (11-17 read: 0.00446 —
   2.4× closer, still 18% short). Our quote universe tops out at 0.001120. Not a lane.

## 3. Research (external)

- **Polymarket changelog, 2026-11-30** — CLOB WebSocket v2 connections capped at 24h lifetime
  (`.../beta/ws/market`, `.../beta/ws/user`). No action: our recorder uses the non-beta
  `/ws/market` and reconnects on close (`scripts/record-l2.ts:322`). If the cap ever reaches the
  non-beta path, the reconnect path already survives it.
  https://docs.polymarket.com/changelog.md (fetched 2026-11-30)
- **Polymarket changelog, 2026-11-20** — DeFi fee/rebate schedule (taker coefficients 0.01/0.05,
  maker volume tiers). Already booked in the 11-20 entry; **no change since**.
- **Kalshi changelog** — newest entries 2026-12-03 (intra-exchange transfer `status: failed`),
  11-27 (perps decimal entry, margin stock confirmations), 11-26 (positions `sort_by=event_ticker`,
  concert-market resolution, on-request creation limits, `GET /historical/fills`). **No fee, rebate,
  incentive or deprecation change touching prediction markets.**
  https://docs.kalshi.com/changelog (fetched 2026-11-30)
- **Kalshi `incentive_programs` via `scripts/lip-ledger.py --fetch`** — 234,435 usable programs
  (30.2% clear the gate historically, all ≤2h windows); live 0/8,748; measured quote-universe
  reward **$0.000178/contract-hour** gross, **$0.0000869** net of adverse drift, ceiling 0.001120 →
  **11.7× below gate**. Decision: CLOSE.
- **Polymarket liquidity rewards** (`scripts/profit-pm-liq-rewards.py`, keyless) — pool
  **$97,858.76/day** across 8,524 listed markets (**−26% vs $131,739 on 11-23**). Our overlap fell
  too: 55 of 4,715 traded markets (1.2%), 30-day risk in eligible markets **$446 of $14,202 (3.1%,
  was 5.1%)**. Median ceiling 0.00833 $/share/hour. Ceilings are pre-share (100% of pool to one
  quoter) — they are not evidence of capturable yield without a share model.
- **Forums: unavailable, and now provably so.** `scripts/forum-change-detect.py` fails loudly:
  reddit Atom 404/429; the pullpush mirror answers HTTP 200 with 100 posts whose newest is
  **2026-10-13 (1,150h stale)**. No forum claim is admissible today. This is why the check is a
  committed script with a staleness gate — the mirror is shaped exactly like success.
- **arXiv q-fin.TR** (fetched 2026-11-30) — read and rejected as importable:
  `2611.29576` (2026-11-22) Polymarket network study, 1.14B transactions, 1% of wallets = 79.2% of
  participation — describes the population our wallet-rank read already covers (rho −0.045, n=17);
  `2611.13616v2` (2026-11-10) block-speed vs active liquidity providers — perps/AMM result, no
  transfer to an off-chain CLOB; `2611.18934` (2026-11-13) audit of 91 LLM-trading papers (51%
  deduct no costs) — an epistemics check we already apply.
- **GitHub** — top of "polymarket|kalshi" sorted by updated is zero-star repos pushed minutes
  earlier (spam). Nothing to read.

## 4. Negative result

**No change is justified today.** No new predictor (the standing rule: fill adjudication must cover
the class that carries the profit first), no venue change (Kalshi clean, LIP closed, PM rewards
overlap falling), no lane change not already approved.

The two measurements that would unlock one:

- **Item 2 at ≥60% STANDARD coverage** — 71 legs / $710 of forward flow is currently unprovable;
  at 60% we can finally price the question vertical forward instead of arguing about a cohort that
  stopped producing verdicts on 11-22.
- **Item 3's shadow at 25 forward rows** — the writer now emits a counterfactual before each skip.

## 5. Ranking — where money can actually be made, in order

1. **Apply item 3 (one command).** Removes a class that is −25.8% fill-aware (37 legs / $3,700 /
   −$953; CI [−1,553, −456]) at −$28.67/day on the 33-day clock. Approved, reader shipped, zero new
   analysis needed. Refuted if the shadow's would-block cohort earns ≥0 over 25 forward rows.
2. **Fund item 2 (STANDARD adjudication).** Highest information value per hour anywhere in the
   stack: it is the only thing that can convert the +$6,169 question-vertical claim (0% provable)
   into a measurement, and it gates items 1 and 4.
3. **PM liquidity rewards: measure, don't build.** $97.9k/day pool, but 1.2% market overlap and a
  falling pool. Before any lane, one number: share-weighted yield on the 7 markets we traded in 30d
  (requires competitor depth = our L2 recorder). Refuted if modelled share-weighted yield < 0.0131
  $/share/hour on our own flow.
4. **Maker entry (item 1): re-scope or expire.** Mid-rest is refuted at n=32 (0 reachable); keeping
   it as written burns the remaining clock days for a test that cannot reach 200 legs.
5. **Kalshi LIP: closed.** 0 of 8,748 live, ceiling 18% short of gate even at 100% share.
