# Weekly research deep-dive — 2026-12-14

Fact sheet: `scripts/research-collect.py`, generated **2026-12-14T14:30:55Z (08:30 CST)** — 15 blocks,
**ok=15, no_results=0, rate_limited=0, gated_off=0, void=0**. Every venue block answered; there is no
`SOURCE FAILED` line. Book numbers below come from that sheet or repo files opened this run
(`logs/cron/tuning-review.md` cycle #115, `drafts/profit-research-20261214.md`,
`drafts/profit-recs-20261214.md`, `data/approvals.json`, `data/research-asset-queue.json`,
`data/edge-research-health.json`, `drafts/audit-subagent-reports-20261212.md`, the 12-11/12-13 audit
drafts); external claims carry a URL + date.

**The week in one sentence: two venue API changes landed (one a breaking removal we had already
migrated), v77's 0.40–0.60 band relax made first contact with 9 legs, and the pending ×2 sizing ask
was refuted on the filled-confirmed basis eight hours after it was raised — while five approved
research reads remain unrun for 7–13 days.**

---

## 1. Landscape — what changed (2026-12-07 → 2026-12-14)

**Polymarket, 2026-12-11 — CLOB price-history endpoints removed; they now return `410 Gone`.**
`GET /prices-history` and `POST /batch-prices-history` are gone; read price history from the Data
API's `GET /v2/prices-history` (`docs.polymarket.com/changelog.md`, Dec 11 entry, fetched today).
**Against our stack — already migrated, verified by grep:** `src/lib/clob-horizon.ts` and the
profit/weather scripts point at `data-api.polymarket.com/v2/prices-history` (commits `5536e712`,
`b9c06a48`, `09710eb5` on 12-11; the only remaining `clob.polymarket.com/prices-history` strings
are docstring history notes, no live call). This is the second venue removal in a month that our
read path had already stopped using.

**Polymarket, 2026-12-09 — CLOB API updates (four dated changes, three of them forward-dated).**
- **NEX market feed with `epoch`/`seq` goes live 2026-12-14** (today, 15:00–16:00 UTC maintenance
  window per the profit-research read of the changelog): the sequencing fields replace the order-book
  `hash` for detecting missed updates.
- **2026-12-29 — order book `hash` becomes `""`** on market-channel `book` messages and
  `price_changes[]` (field kept, computation removed); **only maximum pUSD approvals accepted** from the
  same window.
- **2026-12-18 — crypto taker delay drops 150 ms → 100 ms** (crypto markets only).
- **Legacy fee fields deprecated in docs only**: `GET /fee-rate`'s `base_fee` is a flag (1000/0),
  `fee_rate_bps` is `0`/empty, base-fee fields are the same flag; read the rate from gamma's
  `feeSchedule` (or `fd` on `GET /clob-markets/{condition_id}`) — the source last week's fee
  cross-check already used. **Holding Rewards** rose 3.25% → 5% at 00:00 UTC Dec 9 (paper book, no
  token positions — non-event).
  Against our stack: `scripts/record-l2.ts` has **no `book.hash`/`epoch`/`seq` consumer** (grep: only a
  `retryAt` map), so the NEX cutover and the Dec 29 `hash` removal need no prep; re-check the L2 log
  after 16:00 UTC is a watch item, not a task. (`docs.polymarket.com/changelog.md`, Dec 9 entry.)

**Kalshi — quiet where we read; the newest entries are dated ahead of today.** The four newest
entries are dated **December 17, 2026** (margin order `subaccount`, `strike_period` omission,
deprecation flags, error-model spec change, `limit` clamping, order-group multipliers) and are
**`unverified` — dated in the future relative to this run**. The **Dec 10** entries are real
(`reporting_contract_size` on margin markets; OpenAPI specs now declare already-returned `429`/error
bodies). No fee or incentive change; Kalshi routing is retired by decision anyway
(`docs.kalshi.com/changelog.md`, fetched today).

**Literature — one strong paper, directly on the Phase 1 maker lane.** arXiv **2612.18365**
"Market Making and Informed Trading: Leakage of Information and Adverse Selection" (q-fin.TR, new,
submitted **11 Dec 2026**, https://arxiv.org/abs/2612.18365). A continuous-time monopolist-maker
model: a maker who conditions quotes on a private toxicity signal leaks that signal through prices
and can *raise* adverse-selection cost. It is theory — no data, no prediction-market population —
so it is a **design constraint** on the Phase 1 wide-book maker (approved 12-06,
`apr-rec-fb5400fc2df7`) and on item 4 (a fill-toxicity signal in quoting), not an import.
Also on today's q-fin.PM/TR feed: 2612.17396 "Measuring Trading Loss with Policy-Selected
Transaction Data" (submitted 17 Sep 2026, cross-listed today) — not yet read, noted only.

**Practitioner / community:** HN carried a Show HN **ProbPing** (12-10) — fee-adjusted
Polymarket–Kalshi spreads — and an FT story on Polymarket's raise; neither changes a tradeable
number. Reddit is **RETIRED (2026-12-05)** in the fact sheet and `EMPTY (host-blocked)` in the
4-hourly edge scan; X is **UNAVAILABLE (no app registered)**; the edge scan's arXiv source
**FAILED** this tick (TimeoutError + HTTP 429, 0 items) while GitHub (46 items, 3 filtered),
HuggingFace (9) and HN (1) were OK, new=0 (`data/edge-research-health.json`, 11:41 UTC).
**Research-source liveness still pages one INERT source:** `govinfo_fr_notice` — 1,611 rows
all-time, 111 in the window, **0 with |polarity| ≥ 0.3**, so it can never move the aggregated
delta; the retire-or-repoint ask `rec-73db07790e82` is pending since 12-13.

---

## 2. Reusable assets — the deep version

**Radar yield, quoted as it stands** (`python3 scripts/radar-yield.py`): **98 runs, 837 usable slots
= 8.54/run**; **12 leads added over 241 runs = 0.05 new leads/run** (skips: no-licence 3,457 ·
already-in-drafts 1,395 · ★0-only 1,163 · already-in-queue 834 · ★1-only 481 · ★2-only 165).
Pre-registered rule: **RULE DOES NOT FIRE** (`updated` 12 usable vs other blocks 825). Today's
"newest tooling" pages are again ★0/no-licence repos — nothing there survived reading.

| # | Asset | Licence · activity | What it is, against what we run | Verdict |
|---|---|---|---|---|
| 1 | **`silviuburz/polymarket-copy-trading-audit`** | MIT code (data archive licensed separately) · ★0 · created 11-30, pushed **12-14** | Read the README, not the description: a Finance Research Letters replication package ("Realistic Entry Prices Turn Apparent Polymarket Copy-Trading Profits into Losses"). Two frozen ~1 GB data archives, an offline run that re-checks every input against a manifest and stops on the first differing value (~75 min + ~12 min), tests on its API clients, order-book rebuild at price time from archived rows, oracle-timing, and v1-vs-v2 Data API comparison. **Against our stack:** it is the copy-cost / entry-price realism question we already hold (cards `standard-book-at-ask`, `profit-fill-never-reachable`; measured mid-vs-buyable on our own book 12-11) — but as a *frozen, re-runnable* benchmark with a published method. It is a computation to compare against, never a dependency of the live lane. | **audit** (enqueued 2026-12-14) |
| 2 | **`nextBillyonair/SwingState`** | CC-BY-4.0 · ★6 · created 12-02, pushed **12-14** | Paper arXiv:2612.17741 + dataset: 7 LLMs forecast all 506 U.S. midterm races over 5 weekly waves (Oct 6–Nov 3), 121,236 forecasts, 23,465 search records, saved agent states, **Polymarket price recorded at forecast time**, all 506 resolved 12-13. Headline: models trail Polymarket on Brier (3.51 vs 4.37–5.03; competitive races 15.52 vs 20.15+). **Against our stack:** a look-ahead-free, prospective LLM-calibration benchmark — relevant to the local-sentiment/ML evaluation hygiene, *not* to the copy lane; election domain, not sports/esports. Worth an audit as an evaluation input, nothing more. | **audit** (enqueued 2026-12-14) |
| 3 | **`kel-reid/Kalshi-Trading-Bot`** | MIT · ★0 · active **12-14** (PR #101 market-data recorder; 97 `.py` / 34,944 lines, CI green) | Audited 2026-12-13 → **adopt the math, not the code** (`drafts/asset-audit-kalshi-mm-20261213.md`). Execution is Kalshi-only (Polymarket is a price oracle; issue #77 says stage 2 is not shipped), so it cannot become a dependency. Its spread-floor formula is already extracted: `SpreadFloor = max(MIN_SPREAD, 2·Fee + TargetEdge)`, collapsing to `MIN_SPREAD + target edge` for a Polymarket maker (maker fee 0, no cent rounding) — carried in pending **`apr-rec-04115cb4435b`**. | **watch (math captured; code dropped)** |
| 4 | **`swaphunt/pmfees`** | MIT · ★1 · pushed 12-13 | Audited 2026-12-07 → watch (`drafts/asset-audit-pmfees-20261207.md`). The transferable idea — an **effective-dated fee schedule** — was extracted and refuted the 5% guard trigger: 68 of 73 "disagreeing" stamps are correct for their own fill time; only 5 stale, $6.87, 0.8% with the time axis (approved as `apr-rec-484672019f45`). Since 12-07 the repo's only commits are dependabot bumps and README links (12-13). We must never ship a fourth copy of the fee law (`src/lib/fee.ts` header), and there is no remaining question it answers. | **drop** |
| 5 | **`BijectiveLabs/bijective`** | Apache-2.0 · ★13 · release 0.1.4 on 12-12, docs-only commits 12-14 | Audited 2026-11-30 → watch (`drafts/asset-audit-bijective-20261130.md`); its one transferable idea (refuse-don't-drop evidence reconciling venue orders) was recorded then. This week brings a **release 0.1.4** (12-12) and docs/banner cleanup — activity, not a change to the reconciler question. **Per the standing rule, a watch that shows no progress on its own question by 12-21 drops.** | **watch — expires 2026-12-21** |

**Audits completed since the last weekly (by the audit workers, cited not re-judged):**
`kel-reid/Kalshi-Trading-Bot` → adopt-the-math (12-13) · `0xalmach/polymarket-arbitrage-trading-strategy`
→ **watch**, no adoption; MIT Rust, fee law correct, but 10.4 MB of 11.2 MB is a `demo.mp4` and the
homepage is a Telegram funnel (12-11) · `adityawirawan002/crossarb` → **drop / do not pay**: real
matcher, flagship rank-1 "arb" is worth **−16.1%**, not +34.59% (compound-market false match)
(12-13) · edge-scan batch → **drop**: `420358249q-hub/axiomdesk-mcp` is a 15.6 KB thin client to a
`trycloudflare.com` tunnel exposing an **on-chain payment tool** — do not install; one repo empty,
one nonexistent (12-13) · `qizwiz/juice-board` → no licence, read-only idea only (12-14).

**Not re-listed, with the reason:** `darup67/market-lab` (dropped 11-26), `parlay-run/parlay-mcp`
(dropped 12-02), `ccxt/ccxt` (dropped 12-07), `pmxt-dev/pmxt` (SaaS; last push 2026-09-30),
`pm-hftbacktest` / `poly-maker` (dead or unlicensed), `Jon-Becker/prediction-market-analysis`
(audited 2026-08-31, `drafts/pma-audit.md`), `digital-oracle` / `CloddsBot` (audited 09-07 /
`drafts/clodds-audit.md`), the star-farmed Windows droppers (carded 11-30).

---

## 3. Our book against it

**Fact 1 — the 7-day headline is a blend that neither lane's sign matches.** Fact sheet, settled
clock, isDemo=0, proven-unfilled excluded: **7 d n=80 +$24.80**, but per lane **BANKROLL_200 n=43
−$66.43** vs **STANDARD n=37 +$91.23** (the sheet flags the sign disagreement itself). Top-3 legs
are 25% of sum(|leg|) and **ex-top-3 is −$285.82 — sign disagrees**. **30 d n=406 −$1,352.74**
(top-3 10%, ex-top-3 −$1,972.78, sign agrees); per lane 30 d C-200 **n=169 −$525.58**, STANDARD
**n=237 −$827.16**. Last 1 d: n=18 +$141.30, top-3 50%, ex-top-3 −$42.70. **Implies:** the weekly
number must be quoted per lane and ex-top-3 or it says the opposite things. **Does not imply** a
verdict at n=43/37 — at this throughput a 2-month window resolves only a ~7 pp effect.

**Fact 2 — lifetime is positive in both lanes while the last 30 days are negative in both.**
Fact sheet lifetime: C-200 **n=2,479 / +$2,837.25 / win 47.9% / ROI +12.3% on $23,089 cost**
(avg win +$11.78, avg loss −$8.63); STANDARD **n=10,242 / +$8,461.05 / win 62.5% / ROI +7.2% on
$117,786 cost**. All-time settled total **12,721 / +$11,298.30**. Open book **298 legs / $3,168.37**
(C-200 9 / $51.49 = **1.4%** of the $3,567.16 realized-basis cap; STANDARD 289 = 22.2% of the 1,300
leg-cap). **Implies:** the recent window is the regime in force (v49+/v77) and it is below water;
capacity rails bind nothing. **Does not imply** the rails are mis-sized — the cap omits open MTM by
design, so $3,567.16 is a floor.

**Fact 3 — v77's band relax made first contact: 9 C-200 legs in 0.40–0.60 in 24 h, all at token
size; the 0.20 main-path floor has not been exercised.** Tuning #115: 24 h opened **19 C-200 legs /
$100.70** (7 main + 12 short-TTR) + 1 STANDARD / $18.00; band mix `0.20–0.40` 6/$29.77 (max $4.96),
**`0.40–0.60` 9/$36.67 (max $4.99: 3 main @ $2.25 dead-zone, 6 short-TTR @ $4.99 — was ZERO last
window)**, `0.60–0.80` 4/$34.26 (max $9.92), `<0.20` 1/$18 (STANDARD only). **0.20 floor: 0 journal
rows, min C-200 entry 0.21**; the last sub-0.20 C-200 leg (`atp-fitriad-kamput` 0.123 / $20) was
opened 12-13 02:34, 4.5 h pre-v77, and settled **−$20.00** — the day's −$26.70 on 17 legs. **Implies:**
the relax is reaching the book; the floor needs a candidate within 7 days or is unreachable
(watch). **Does not imply** the relax pays: the exit test (`apr-rec-6897b1c880fc`) is pending, and
the relax was priced at −1.56% ROI on n=553 lane legs, CI [−9.9%, +6.5%].

**Fact 4 — the pending ×2 sizing ask was refuted on the filled-confirmed basis eight hours after
it was raised.** Pending `apr-rec-3dee3a9b4062` (profit-review 07:50) asks to restore net ×2 on
C-200 short-TTR 0.60–0.80 from the *outcome-basis* excess (+8.72 pp, CI [+2.77,+14.36], n=208).
The same day's 08:10 research (`drafts/profit-research-20261214.md`) prices the cell on
`fillStatus='filled'`: **n=100, $807.35, +$42.06, +5.2% ROI, CI [−9.2%, +18.3%]**, ex-top3 +2.8%
→ needs **~699 filled legs** to exclude zero. Across the filled class: **429 legs / $6,299.35 /
−$920.65 = −14.6%**, CI [−41.5%, +19.5%]; ex-$100 clip 406 legs −2.8%; the **$100 clip is 23 legs
/ $2,300 / −$809.85 = 88.0% of the filled loss**; STANDARD has **0 of 10,242** settled legs
carrying any fill label (day 27). The one filled cell grazing the bar (0.40–0.60, n=78, +22.8%
CI [+0.9,+45.0], ex-top5 +11.3%) is seed-fragile (14/20 seeds), one-vintage (61/78 October), and
worth $0.30/leg at $1.32/clip. **Implies:** decline the ×2 ask on this basis; judge any band
increase on filled-confirmed legs. **Does not imply** the outcome-basis read is worthless for the
advance gate or the NULL/unfilled cohorts — it is just not a sizing basis.

**Fact 5 — the ledger/net-worth contradiction is unchanged and the ladder cannot advance.** EOD
22:01: **Available Cash $7,009.36 | Current Net Worth $4,737.25 — a $2,272.11 gap** (cash still
carries the +$2,297.07 on 977 proved-unfilled legs); the approved pair `apr-rec-3970691777e7` +
`apr-rec-4fb2b355343a` remains unapplied (alone the first puts drawdown at ~39.8% and halts).
Ladder gate **−$40.30 vs $1,750 (−2.3%), window 12-05…12-11, T+0 −$70.46, streak 0/7; next read
−$108.86** as 12-05 rolls out. λ̂ sizing table **STALE 29 d**; refit due 12-15 06:00. **Implies:**
the advance rule cannot fire on any visible path and the Kelly-refit population must be decided
before tomorrow's fit (`apr-rec-78aa76dd216f`, pending). **Does not imply** applying the ledger
pair alone — it is one two-part decision.

**Pre-registered reads block:** entry-floor prereg still prints **INSUFFICIENT_N** (gate 2026-10-24
= 51 d ago, read 0.1 d ago; gate A n=32/60 ROI −0.5173; gate B net −$33.33 on 25 resolved) beside
a registry that has had it **FROZEN since 2026-10-17** (population stopped moving before the gate
date; hand-read −0.5518 at n=31). The approved close (`apr-rec-9c8ae58ab9a2`, 12-10) is unapplied.
Registry also carries `price-side-inversion UNGRADEABLE` and `c200-ladder-window-1025 REFUTED`.

---

## 4. Recommendations (3 — ranked by expected value per unit of engineering effort)

```
REC 1 — Execute or retire the approved research reads before the queue decays them
  Hypothesis:   running the five approved read-only measurements produces decision bits; leaving
                them unrun produces none and the queue is already decaying them (PolyRank-MCP TTL
                expires in 2 days).
  Measurement:  run the three remaining asset reads per their audit decision rules — polyrank/
                PolyRank-MCP (Spearman of our shrunk wallet ordering vs PolyRank free tier, market-
                clustered CI, n>=200 forward bets), jman563412/linedrift (median net after both
                venues' fees on >=30 settled odds-gap rows), govinterset-dotcom/polymarket-algos
                (would-be-CI lower bound vs band break-even, 95.33%/97.20%) — plus the approved V2
                population read (SQL replay, n>=100 settled V2 C-200 legs; today 9, gate ~2027-01-10;
                a first count-of-V2-legs snapshot today costs 5 min). ~7 h total, artifacts only.
                oracle3 was already closed by decay (abandoned-approved).
  Decision rule: if >=2 of the 5 return an adopt-able change by 2026-12-21, keep the bulk-approval
                pattern and schedule the remaining; if >=2 return null, record the nulls and retire
                the rest. If nothing runs by 2026-12-21, close all five as expired and stop asking.
  Cost:         ~7 h, read-only, zero risk (no lane input, no dependency, no config).
  Reversibility: delete artifacts; retiring records only a decision.
```
Touches card **`research-approved-reads-execution`** (pending today as `apr-research-weekly` rec id
same name) · card **`v2-market-population-read`** · `result` fields on the three queue items.

```
REC 2 — Pre-register the short-TTR C-200 0.40–0.60 filled-confirmed sizing gate
  Hypothesis:   the only filled-confirmed cell that grazes the standing bar (n>=50, ex-top5>0,
                clustered CI low>0) — short-TTR C-200 0.40–0.60, today n=78 filled, +$23.48 on
                $102.80 (+22.8%, CI [+0.9,+45.0]), ex-top5 +11.3% — is a real edge and earns a
                larger clip; today it is seed-fragile (14/20 seeds), one-vintage (61/78 Oct) and
                worth $0.30/leg at $1.32/clip.
  Measurement:  weekly read-only re-read of the same cell (prisma/dev.db mode=ro, fillStatus='filled',
                dedupe first leg per bot/wallet/market/outcome, market-clustered bootstrap 2,000
                draws, seeds 1..20) via scripts/profit-research-20261214.py; expected n=78 today,
                +~5-9/day under v77's relax -> n>=150 ~ late December.
  Decision rule: at n>=150 filled legs, if clustered CI low > 0 on >=18/20 seeds AND ex-top-5 > 0
                AND >=2 entry months represented -> propose a Lane A clip increase for the band;
                else drop. Refuted if it flips negative on any seed above n=100.
  Cost:         ~30 min to register; weekly read-only; zero risk.
  Reversibility: delete the artifact; no rule touched.
```
Touches `scripts/profit-research-20261214.py` · card **`c200-40-60-filled-sizing-prereg`** (added
today) · sibling of pending `apr-rec-6897b1c880fc` (keep-or-revert, not size-up).

```
REC 3 — Reconcile the C-200 0.60–0.80 population definitions that disagreed 12-13 vs 12-14
  Hypothesis:   three different populations of the same cell in 24 h (12-13: n=453, −4.79pp CI
                [−9.3,−0.5]; 12-14: n=347, +2.09pp CI [−2.77,+6.87] for fs!='unfilled' and n=593,
                +3.59pp with NULLs) come from one dedupe/label definition difference, not sampling
                noise, and that difference is feeding a Lane A ask (apr-rec-3dee3a9b4062).
  Measurement:  one read-only hour to reproduce all three counts from prisma/dev.db (isDemo=0,
                C-200, band 0.60–0.80, short-TTR, settled, openedAt clock), locate the 106-leg gap
                between the 12-13 and 12-14 definitions, and write the canonical definition as a
                shared helper for the profit-*.py scripts.
  Decision rule: if one documented definition reproduces the numbers (or locates the 106 legs),
                publish it and re-read apr-rec-3dee3a9b4062 on it before any decision; if it cannot
                be reconciled, open a fillStatus-NULL label defect and stop quoting band risk until
                it is fixed.
  Cost:         ~1 h, read-only, no DB or RuleSet write.
  Reversibility: delete the helper/artifact.
```
Touches `scripts/profit-*.py` · card **`c200-band-population-reconcile`** (added today) · pending
`apr-profit-book-clock-hit-basis`.

**Deliberately not proposed, with the number that closed each:** no new lever on any tuning axis
(tuning #115 proposes none; v77 is inside its first read) · re-proposing the ×2 ask on 0.60–0.80
(refuted at CI [−9.2,+18.3] on n=100 filled) · a 0.20-floor change (unexercised day 1; watch) ·
re-opening copy-wallet selection (closed on four nulls) · Kalshi routing (retired) · the fee-rate
keyword-map guard (already approved 12-07 as `apr-rec-484672019f45`; the pmfees audit supplied the
time-axis numbers — it is an implementation ask, not a new hypothesis) · a UMA-dispute read (the
clarification channel measured 2.26%, gate NOT MET).

---

## 5. Asset audits awaiting your approval — and decisions since the last weekly

**Asset queue approvals: 0 pending at run start** (`python3 scripts/asset-queue.py approvals` →
`awaiting approval: 0`). There is no audit outcome awaiting your call. Queue state: **33 items ·
audited 22 · expired 11 · 0 pending · 0 auditing** before today's two enqueues (now 35 items,
2 pending: `silviuburz/polymarket-copy-trading-audit`, `nextBillyonair/SwingState`). Decay flag:
`polyrank/PolyRank-MCP` due in **2 days**.

**Decisions log since the last weekly (2026-12-07 08:40 CST → today):**
- **Asset queue:** one asset ask was decided — `swaphunt/pmfees` (`apr-research-swaphunt-pmfees`,
  requested 12-07) is recorded **approved 2026-12-09T15:24:06.717Z with choice null** (part of the
  12-09 bulk click). Its audit verdict is **watch**, and its one idea is already carried by the
  approved fill-time-axis guard (`apr-rec-484672019f45`, approved 12-07 12:24 CST). Nothing followed
  because nothing was implemented.
- **Audits completed since the last weekly:** `0xalmach/polymarket-arbitrage-trading-strategy` →
  watch (12-11) · `kel-reid/Kalshi-Trading-Bot` → adopt-the-math (12-13) ·
  `adityawirawan002/crossarb` → drop (12-13) · edge-scan batch (3) → drop/don't-install (12-13) ·
  `qizwiz/juice-board` → no-licence, idea only (12-14).
- **Approvals inbox (`data/approvals.json`): 72 asks approved and 0 declined since the last weekly**
  (37 on 12-07, 17 on 12-09, 8 on 12-10, 4 on 12-11, 6 on 12-13; the 12-07 15:54 cluster is a bulk
  submit — 28 of 37 within 1 s, 35 in 26 ms per the `apr-rec-da19e3f32844` title, later put to
  "confirm or void" and not voided; 12-09 has 16 of 17 within 1 s of 15:24:06Z). `approval-apply-audit` reconciles
  **163 approved = 163 gate-covered + card-outside + no-card** (last run 12-14 04:01Z).
- **What actually shipped from those approvals:** v76 applied 12-12 16:54 CT (`kellyEnabled 0`,
  `0.20-0.40` clip $5) and corrected the next day (it re-sizes, it does not halt — `97fc10e4`);
  v77 applied 12-13 07:06 CT by the tuning job (`c200MainPathMinEntryPrice 0.20`,
  `c200SkipBandRange ""`, `paper.ts` sub-0.20 `Math.max→Math.min`); `approval-apply-audit` got its
  daily caller (12-12). **Not shipped:** the four approved research reads / V2 read (REC 1),
  the fee-net read path + time-axis guard, the ledger pair (`apr-rec-3970691777e7` +
  `apr-rec-4fb2b355343a`), the entry-floor prereg close, the ML never-filled export filter.

**Pending on `http://192.168.1.10:3013/approvals` — 11 items at run start, none decided since
12-13 08:33Z (14 effective after this run's three Lane R asks; `recommend.py --reconcile` clean).**
Ranked by expected value; my read in brackets (the first three are time-sensitive):
1. **`apr-rec-78aa76dd216f`** (A) — decide the 12-15 λ̂ refit population (fill-aware vs all 3,440):
   0.20–0.40 λ flips +0.1547 → −0.1000 on the 974 never-filled legs; refit runs **12-15 06:00**,
   table stale 29 d. [Approve the fill-aware population.]
2. **`apr-rec-6897b1c880fc`** (R) — register the v77 0.40–0.60 relax exit test (throughput ≥6
   filled/day, settled ROI ≥ −10% at n≥25, by 12-27); the relax is already live and booking legs
   (9 in first 24 h) without a registered gate. [Approve.]
3. **`apr-rec-73db07790e82`** (R) — pick (a) retire or (b) repoint `govinfo_fr_notice`; approved
   12-09 with no option chosen, still polling, still INERT (1,611 rows, 0 polarity). [Pick (a).]
4. **`apr-rec-3dee3a9b4062`** (A) — restore net ×2 on C-200 short-TTR 0.60–0.80. **Premise refuted
   the same morning on the filled-confirmed basis: +5.2% CI [−9.2,+18.3], n=100, needs ~699 legs
   (§3 fact 4).** [Decline; see REC 2 for the cell that does clear the bar.]
5. **`apr-rec-04115cb4435b`** (A) — Phase 1 maker spread-floor gate (`MIN_SPREAD + target edge`,
   fee zero for maker); protects a path not yet live. [Approve.]
6. **`apr-rec-6500cb0a38fe`** (A) — re-base the ladder on positions (unfilled +$2,297.07 on 974
   legs vs filled −$945.23 on 419); card `ladder-credit-positions-only`. [Approve — but it is one
   decision with the ledger pair the tuning job keeps flagging.]
7. **`apr-rec-4db86f2b58ba`** (A) — `mainPathShortTtrSkipClipUsd: 60` is dead under v76/v77
   (gate nested in the disabled Kelly branch); re-key or retire. [Pick retire or re-key to booked clip.]
8. **`apr-rec-56c66eb1afcd`** (A) — pick the page-budget condition for the approved-but-unimplemented
   `ff564f6153e1` (54 alarm lines / 24 wallets in-window, all observation-only). [Pick (a) track-only
   extension.]
9. **`apr-rec-c897897a2c76`** (R) — run the STANDARD reachable-basis reconciliation at n≥300
   (STANDARD has 0 of 10,242 fill-labelled legs, 98.3% of the open book). [Approve.]
10. **`apr-profit-book-clock-hit-basis`** (R) — re-read the queued band/clip asks on the OUTCOME
    basis (5 exit-significant cells → 0). [Approve; overlaps REC 3.]
11. **`apr-rec-ac5f6e412765`** (B) — retention for `data/c200-printthrough.jsonl` (540 MB, ~+20
    MB/day, crossed V8's 512 MB string limit today). [Pick (a) gzip-rotate older than 7 days.]

Three new asks were raised through `scripts/recommend.py` this run (REC 1–3): card ids
`research-approved-reads-execution`, `c200-40-60-filled-sizing-prereg`,
`c200-band-population-reconcile` — all Lane R, read-only.

---

## 6. Retro — the last four weeks

- **12-07 REC 1 — run or retire the four approved reads → APPROVED 12-07 15:54Z (bulk), UNEXECUTED
  7 days.** Queue `result: null` for `polyrank/PolyRank-MCP`, `jman563412/linedrift`,
  `govinterset-dotcom/polymarket-algos`; `oracle3` **expired by decay** (abandoned-approved);
  PolyRank watch TTL expires in 2 days. **0 of 5 reads produced an artifact in 13 days.** Re-raised
  as REC 1 this week.
- **12-07 REC 2 — pre-register/run the V2 population read → APPROVED 12-07 15:54Z
  (`apr-rec-5064a942d078`), UNEXECUTED.** No artifact; card `v2-market-population-read` still
  Backlog; population unchanged at 9 settled V2 C-200 legs (gate n≥100).
- **12-07 REC 3 — guard the fee-net read against the keyword map → APPROVED 12-07 (`apr-rec-b7a9b4320205`),
  with the stronger fill-time-axis variant approved the same day (`apr-rec-484672019f45`);
  UNEXECUTED.** `src/lib/fee.ts` has `FEE_NET_LEDGER` default OFF and `netPnl()` has no consumer
  outside `scripts/v65-paired-read.ts`; no fill-time guard in the tree; tuning #115 calls
  `fee-booking-net-ledger` **PARTIAL** (read path not wired). Deciding numbers from the 12-07
  audit: 68 of 73 disagreeing stamps are correct for their own fill time, 5 stale ($6.87); the 5%
  trigger trips at 7.0% as written vs 0.8% with the time axis.
- **12-07 asset `swaphunt/pmfees` → audit watch (12-07), approval recorded 12-09 bulk with choice
  null.** Idea approved via `apr-rec-484672019f45`; repo dropped this week (dependabot only since).
- **11-30 REC 1 — clarifications read → CLOSED as already-answered.** Shipped 11-25
  (`scripts/profit-clarification-read.py`); re-run 12-07 reads **141/6,237 legs = 2.26%**, gate
  NOT MET; duplicate card closed same day. Lesson re-verified this week: grep `scripts/` before
  proposing a read.
- **11-30 REC 2 — radar usable-slot filter → WITHDRAWN 12-07, still withdrawn.** Radar yield today:
  98 runs, 837 usable slots (8.54/run) but **12 leads added over 241 runs = 0.05/run**; the
  pre-registered rule does not fire (updated 12 vs others 825). 610 of the slots are the same
  stars-sorted repos re-counted.
- **11-23 REC 1 / 11-16 REC 1 — fact-sheet gate block prints the registry → ADOPTED 11-30.**
  Verified today: registry line prints `entry-floor-a FROZEN (20 reads, n=31, −55.18%) ·
  price-side-inversion UNGRADEABLE · c200-ladder-window-1025 REFUTED`. Caveat: the headline line
  above it still reads `INSUFFICIENT_N — gate 2026-10-24 = 51d ago`; the approved close
  (`apr-rec-9c8ae58ab9a2`, 12-10) is unapplied — 4th day.
- **11-23 REC 2 — Reddit: gate off or oauth → CLOSED by retirement 2026-12-05.** Fact sheet carries
  `RETIRED 2026-12-05`; edge scan shows `EMPTY (host-blocked)`. The cheaper branch won.
- **11-23 REC 3 — approval command cannot drop an ask → ADOPTED 11-30 (`0af9b79c`), verified.**
  `asset-queue approvals` prints 0 and `recommend.py --list` reconciles 11 pending / 11 asks with
  no silent cut.
- **11-02 REC 1 — maker vs taker on one population → STILL NOT STARTED, 7th week.** No
  `drafts/c200-maker-vs-taker-*`; the live successor is the approved Phase 1 wide-book maker
  (`apr-rec-fb5400fc2df7`; spread-floor gates committed 12-13 `413c4299`, preflight in
  `drafts/phase1-preflight-20261213.md`, pending `apr-rec-04115cb4435b`). Not re-proposed.
- **10-26 REC 1 / 10-27 REC 1 / 10-22 REC 1 (v65 paired read) — unchanged, not re-verified.** The
  v65 window closed 11-15; instrument exists, read never run. Carried, not claimed.
- **Audits, four weeks:** DRADIS refuted (n=62, −$0.33/leg) · lip-ledger closed (1/137) · kdreams
  and reach-mcp superseded · polythought-go executed · sports-market-maker / market-lab /
  krypolybot / parlay-mcp / ccxt dropped · pmfees watch→drop · PolyRank + linedrift +
  polymarket-algos approved 12-01, unrun; oracle3 expired · kel-reid math extracted · 0xalmach
  watch · crossarb / axiomdesk-mcp dropped.

**The pattern, two weeks running: everything waiting is waiting on a click or a run, not on an
idea.** This week produced one substantive new finding (the filled-confirmed refutation, by a
sibling job), and it arrived eight hours *after* a Lane A ask built on the outcome basis.

---

## 7. Cards

- **`c200-40-60-filled-sizing-prereg`** (Backlog, ~30 min + weekly read-only) — REC 2's tracker.
- **`c200-band-population-reconcile`** (Backlog, ~1 h read-only) — REC 3's tracker.
- **`research-approved-reads-execution`** — no new card; REC 1 re-uses it (still Backlog).
- **`v2-market-population-read`** — no new card; the read is covered by REC 1.
- **Not carded:** the `silviuburz` and `SwingState` enqueues (their queue items are the trackers);
  the ×2-ask refutation (it is a decision on an existing pending ask, §5).
- **Cards these facts touch:** `fee-booking-net-ledger` (PARTIAL, read path unwired) ·
  `ladder-credit-positions-only` (pending) · `git-backup-large-artifact-policy` (`.git` 1,577.7 MB
  over; 12th incomplete backup) · `reddit-intel-digest` (Reddit half retired).

---

*Nothing on the live lane was touched: no rule, size, threshold, config or strategy changed. Writes
this run: this draft, two roadmap cards, two asset-queue additions, three asks via
`scripts/recommend.py` (all Lane R). Read-only probes live in `~/.hermes/cache/scratch/`. External
sources: `docs.polymarket.com/changelog.md`, `docs.kalshi.com/changelog.md`,
`rss.arxiv.org/rss/q-fin.TR|PM|CP`, `arxiv.org/abs/2612.18365`, GitHub API, `data/edge-research-health.json`.*
