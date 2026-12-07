# Profit research — 2026-12-07

**Basis (identical every day):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not
notional); PnL = `realizedPnl`, status IN (`closed`,`resolved`) (TR-15 OR), `isDemo=0`; dedupe = first
leg per (bot|wallet|market|outcome); clock = entry vintage; CI = market-clustered bootstrap.
Instruments committed with this file: `scripts/profit-path-research.py` (daily),
`scripts/profit-fee-category.py` (new), `scripts/profit-exit-forward.py` (new),
`scripts/profit-exit-counterfactual.py` (repaired). Nothing in this doc is applied to a rule.

---

## 1. The finding: the exit is a real leak, and it is a policy question, not a fill problem

The book closes legs at a mark when they are 24h stale and ≥15% under entry. On the legs that hold a
position (fill-confirmed) and whose market has since **resolved**, `profit-exit-forward.py` reads
`data/exit-recovery.jsonl` — a ledger that has been recording every exit's post-exit marks and final
outcome — as a counterfactual for the first time:

| filled exits, market resolved | value |
|---|---|
| legs / markets / at risk | **40 / 39 / $547** |
| actual exit | **−$330.54 (−60.4%)**, 3 wins of 40 |
| held to resolution | **+$446.10 (+81.6%)**, 13 wins of 40 |
| delta (hold − exit) | **+$776.64**, clustered CI **[−5.9, +323.1] % of risk**, ex-top-3 **+$813** |
| exit price vs entry | **−7.43c/contract** |
| resolution payout vs entry | **+10.03c/contract** (mean price 37.6%, resolved YES 32.5%) |

The mechanism is convex recovery: 13 of 40 legs the exit sold at ~15c went on to pay $1. Excluding
the three best legs makes the gap *larger*, so it is not one tail event.

**It is not an execution defect.** For the 26 exits with a tape point at `closedAt`, the realized exit
price equals the venue print: mean **+0.46c**, median **0.00c** (slippage −$0.53 total). We are selling
at the mark; the mark is simply the bottom.

**But the lane replay disagrees, and that disagreement is why this is not a recommendation yet.**
Applying the 24h/−15% trigger to the venue tape on the 230 fill-confirmed C-200 legs gives
delta **+$5.96, CI [+0.0,+0.3]** — neutral. Different population: the replay prices the trigger at
entry+24h on legs that mostly never reached resolution inside the window. Two instruments, two signs.

**What would settle it:** 40 *new* filled exits (post-2026-12-07) with resolved markets. At the current
rate (18 filled exits per 30 days) that is ~9 weeks, and it lands before the 2027-01-02 anchor.
Refutation: forward delta ≤ 0 with a clustered CI excluding zero → keep the exit unchanged.

---

## 2. Lane B shipped: the "the rule costs us $607" line was 101% legs we never bought

`profit-exit-counterfactual.py` §S7 replayed the exit across 799 C-200 legs and printed
**delta −$606.91, CI [−6.5,−1.8]** — a $607 policy cost. It was pricing exits on legs the fill chain
proves were **never bought**: 30 of the 47 fired legs were `unfilled`, and those carried
**−$612.87 of the −$606.91** (the 17 filled legs netted **+$5.96**). The same defect ran through §S1
(35 of 86 "exits" were unfilled) and §S5.

Fixed: both loaders now carry `fillStatus`; §S0 names the excluded population and its dollars; every
arm (§S1–§S5, §S7) runs on held legs only; §S7 prints how many never-bought legs it dropped (569 of
799). After the fix, §S1 reads 27 filled exits at **−52.5% vs hold-to-resolution +1.5%** — same sign as
§1 above, independently derived.

Revert: `git revert <this commit>`.

---

## 3. The fee is category-specific, and nobody was charging it that way

`docs.polymarket.com/trading/fees.md` (read 2026-12-07): taker coefficient **0.05** for Sports,
Finance, Tech, elections and Other; **0.01** for non-election Politics, Economics, Culture, Weather,
Mentions; **0** for Geopolitics. Every net figure in the queue used a flat 0.05 proxy.
`profit-fee-category.py`, fill-confirmed, fee = `cost × rate × (1−p)` (entry only):

| filled book | n | cost | gross | fee % of risk | net |
|---|---|---|---|---|---|
| question | 55 | $1,539 | −50.4% | **+0.82%** | −51.3% |
| sports | 221 | $2,491 | +34.3% | **+3.47%** | +30.8% |
| esports | 76 | $1,438 | −53.4% | +3.83% | −57.3% |
| other | 34 | $361 | −45.3% | +3.25% | −48.5% |
| **ALL** | **386** | **$5,829** | **−14.7%** | **+2.85%** | **−17.5%** |

Two consequences: (a) the question class's −50% is **not** a fee problem — its fee drag is 0.82%, so
no fee repair can rescue it; (b) sports pays the highest fee (3.47%) *and* is the only positive cell,
so the fee question is a sports question. The only band with n≥50 that stays positive net is
0.60–0.80: **+3.1% gross → +1.7% net** (n=89), and +0.4% gross ex-top-3 — inside fee noise.

---

## 4. Today's measurement (fresh, with deltas)

- Fill-confirmed ALL: **n=386, $5,829 at risk, −$854.22, −14.7%, CI [−44.2,+20.2]**.
  Yesterday: n=377, −$779.54, −13.7%. Δ = **+9 legs, +$127.72 risk, −$74.68 PnL** — a basis-identical
  accrual, not a trend.
- Ex-$100: **n=363, −1.3% CI [−24.7,+25.3]**, and the tail ladder: ex-top-1 −8.9%, ex-top-3 −17.7%
  CI [−33.5,−0.0], ex-top-5 −23.7%, ex-top-10 −31.2%. The ex-$100 cell still does not survive its top 3.
- $100 clip: 23 legs, $2,300, **−$809.85 (−35.2%)**, 2 wins, **no fill in 10 days** (last 2026-11-27),
  0 new entries since v75 (12-02). Max clip since v75: $25 (C-200) / $18 (STANDARD).
- Verticals (filled): sports +$854.37 (+34.3%, CI [−26.7,+103.5], **ex-top-3 −19.2%**);
  question −$776.39 (−50.4%, CI [−73.3,−17.3]); esports −$768.61 (−53.4%, CI [−76.0,−20.5]);
  other −$163.59 (−45.3%).
- **Sports' live flow is negative**: last 7 days 19 legs **−$163.42**, ex-top-3 −$198.07. The only
  positive vertical has no positive forward cohort.
- Exits still firing: 51 filled exits all-time **−$487.05 (−52.0%)**; last 30 days **18 legs,
  −$245.65 (−57.6%)** ≈ −$8.2/day.
- Coverage: C-200 **1,297/3,344 = 38.8%** adjudicated; STANDARD **0/10,205 = 0.0%** (20th day).
  Question-class attainable ceiling unchanged: 29.3% (C-200) / 6.2% (STANDARD); forward question flow
  7 legs/week → 5.8 years to the booth's 300-leg gate.
- No cell passes n≥50 + ex-top-5 > 0 + clustered-CI-low > 0. **No rule change is justified today.**

---

## 5. Approved path — deltas only

1. **Maker-vs-taker shadow** — refuted 12-06 on fill rate (0.6–2.2 fills/day vs 6.7/day needed). No
   writer built; nothing to move. Stays refuted.
2. **STANDARD fill adjudication** — closed 12-05 as answered NO (attainable coverage 6.2% vs a 60%
   gate). Merge into `fillStatus` remains a Lane A ask waiting since 11-12; **0/10,205 again today**
   (20th day). Not re-litigated.
3. **$100 clip cap** — v75 live and binding: 0 new $100 entries in 5 days, no fill in 10. Forward
   refutation clock 6/40 fills, ETA past go-live (already recorded as unfalsifiable on its own terms).
4. **ML objective re-point** — no shipped change; no fill model on disk. Nothing new.
5. **LIP** — see §6.

---

## 6. External (every claim dated)

- **Polymarket changelog** (fetched 2026-12-07): newest entry **Dec 4** — Deposit-Wallet withdrawal
  delay 48h from Dec 7, and Data API additions (`/v2/positions/snapshot`, `event_title`, `AVG_PRICE`
  sort, UMA state on resolutions). No fee, rebate or liquidity-program change after Nov 20.
- **Polymarket fees** (read 2026-12-07): category table as in §3. Maker fee 0 in every category;
  maker rebates are volume-tiered from a $200k/30d floor (unchanged since Nov 20).
- **Kalshi changelog** (fetched 2026-12-07): newest entries are dated **December 10** (pre-published) —
  `event_finalized` on `market_lifecycle_v2`, **quote burst** (confirmation threshold drops for 3 min,
  max 1/hour) and **get-quote-stats**, `allowed_leg_misses` on multivariate collections, FIX
  cancellation reasons. All RFQ/perps plumbing; **no incentive_programs or fee change**. The
  `incentive_programs` schema and the DLP-rewards listing endpoint are unchanged.
- **Kalshi LIP** (`scripts/lip-ledger.py --fetch`, feed fetched 2026-12-07T14:16:56Z): **233,517 usable
  programs, 64,738 above the $0.0131/contract-hour gate on their published ceiling — but 63,884 of those
  are ≤2h windows and 0 of the 73,709 >48h programs clear.** In our own quote universe (372 programs,
  373 tickers): **0 above gate**. Measured net over 259 programs / 28,919 contract-hours is
  **$0.0000821/contract-hour, 160× below the gate**; the best measured program's ceiling is
  $0.001120 (11.7× below). Decisions: **CLOSE (9th reading)**. The paying families are 15-minute crypto
  and same-day sports windows we do not quote; nothing is buildable.
- **Forums**: r/Polymarket and r/Kalshi Atom/RSS return the Reddit interstitial ("Welcome to Reddit")
  rather than a feed — change detection unavailable (8th consecutive day). No forum claim is used.
- **arXiv q-fin.TR** (API, newest submission 2026-12-03): nothing newer than 12-03. The two nearest
  papers are venue-design, not strategies — `2611.41626` (portfolio-underwriting AMM for rare events;
  a market-design proposal for venues) and `2611.41622` (pairing bias in graph-structured on-chain AMM
  markets — not prediction markets). **No transfer.**
- **GitHub** (search sorted by push, 2026-12-07): the active repos are star-0 dashboards, a *private*
  crypto-barrier arb scanner, and a Kalshi sports scanner (`abudnick8/prop-edge`, 6★). One is worth
  reading as a data source, not as code: `coreyjoshuamiller/prediction-market-public-metrics` — a
  daily-updating Polymarket/Kalshi/Predict.fun metrics site that publishes **actual Polymarket
  liquidity-reward payouts by category** and Kalshi reward-pool sizes. That is the public series our
  Polymarket Liquidity Rewards read (11-30: pool $97,859/day, 1.2% of our markets listed, 3.1% of 30d
  risk, median ceiling $0.00833/share-hour) has never been checked against. Reading it is a tomorrow
  task, not a today claim.

---

## 7. Ranking

**1. Exit policy — pre-register, do not ship (Lane A).** Highest measured dollar sign left: +$777 on
$547 of exited risk (40 filled exits, resolved), exit price −7.43c vs fair +10.03c, 13/40 recovered.
CI spans zero and the lane replay disagrees (+$5.96), so the decision rule is: **40 new filled exits,
hold-vs-exit delta > 0 with a clustered CI excluding zero → disable the 24h adverse exit by default.**
Refutation: forward delta ≤ 0 → keep the exit and stop re-measuring it. Cost to run: 0h (ledger already
records it; `profit-exit-forward.py` reads it).

**2. Fee basis by category (Lane A, affects every published net figure).** Publish net figures at the
category coefficient (0.05 sports/esports/other, 0.01 question), not a 0.05 proxy: it moves question
from −54.5% to −51.3% and leaves the ALL line at −17.5%. Refuted by: a fee statement from the venue
showing a single flat coefficient. Cost: 1h.

**3. Nothing else.** The $100 clip is closed, the maker lane is refuted on fills, STANDARD is 0% and
unreachable, LIP is 0 above gate in all 372 programs we quote, and no filled cell clears its own
ex-top-N. Proposing a new predictor today would be manufacturing work.

---

## 8. Reproduce

```
python3 scripts/profit-path-research.py            # daily: filled book, verticals, coverage
python3 scripts/profit-fee-category.py --selftest  # fee identity
python3 scripts/profit-fee-category.py             # net by category + band
python3 scripts/profit-exit-forward.py             # 40 resolved exits: exit vs hold
python3 scripts/profit-exit-counterfactual.py      # S0..S8, held-only, tape arms
```

Read-only throughout (`mode=ro` / `immutable=1`). No RuleSet row, no PnL mutation, no apply-v*.
