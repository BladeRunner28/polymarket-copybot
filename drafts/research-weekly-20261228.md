# Weekly research deep-dive — 2026-12-28

http://192.168.1.10:3013/drafts/research-weekly-20261228

Fact sheet: `scripts/research-collect.py`, generated **2026-12-28T14:30:03Z (08:30 CST)** — 15 blocks,
**ok=15, no_results=0, rate_limited=0, gated_off=0, void=0**. No `SOURCE FAILED` line. Book numbers
below come from that sheet or repo files opened this run (`logs/cron/tuning-review.md` cycle #129,
`drafts/profit-recs-20261228.md`, `data/approvals.json`, `data/approval-apply-state.json`,
`data/research-asset-queue.json`, `data/edge-research-health.json`, `data/roadmap.json`,
`prisma/dev.db` RuleSet rows, the 12-21..12-28 audit drafts, the 12-21..12-28 daily briefs in
`~/.hermes/state.db`); external claims carry a URL + date.

**The week in one sentence: the operator swept the whole inbox — 60 asks decided 12-21 16:46Z → 12-28
13:46Z, 242 approved / 1 declined / 0 pending — and the four RuleSets that sweep landed (v79–v83) are
live and verified, but 18 already-approved Lane A asks sit unapplied 19–46 days while the audit
worker produced 20 reports the queue ledger never recorded.**

---

## 1. Landscape — what changed (2026-12-21 → 2026-12-28)

**Polymarket — nothing new for the third week.** `docs.polymarket.com/changelog.md` (fetched today)
still ends **Dec 15** (`/v2/positions` `metadata` object, additive, unread by us). The **Dec 29**
entry (only maximum pUSD approvals accepted) is still ahead and irrelevant to a paper book that never
signs. No fee, resolution or reward change since 12-21.

**Kalshi — one material entry, dated ahead, and it does not touch us.** `docs.kalshi.com/changelog.md`
(read today) carries **Dec 24**: dedicated read hosts are live in production and Demo
(`external-api-read.kalshi.com/trade-api/v2`), and trading hosts stop accepting REST **GET**s —
**Demo 2026-12-28 (today)**, production **2027-01-14 3:00 AM ET**; "no code change is needed" for the
shared host `api.elections.kalshi.com` or WebSockets; SDKs ≥ 3.42.0 route automatically. Checked, not
assumed: **24 files in `scripts/` call `api.elections.kalshi.com`; 0 issue a request to
`external-api.kalshi.com`** (the one hit is a ledger note string in a sibling's append script). The
Dec 31 (`funding_amount` 6 dp), Jan 7 2027 (settlement-balance semantics) and Jan 14 entries are dated
ahead of today → **`unverified` as live**. Fallback if the shared host is ever deprecated: the 12-24
daily's probe found `/markets?limit=1` byte-identical (9,670 bytes) on both hosts — a one-line host swap.

**Kalshi lookback — the approved probe fired and says do nothing.** `drafts/research-kalshi-cutoff-20261227.md`:
`/historical/cutoff` `market_settled_ts` reached **2026-11-17 = 40.6 d**, first time past the
`today−45d` trigger; live `/markets?status=settled` returned **≥600 rows / 402 events in the 45–60 d
window**, so the trim condition is FALSE → **lookbacks stay 45/90**, no script changed. Card closed.

**Literature — holiday lull: zero.** arXiv RSS (`rss.arxiv.org/rss/q-fin.TR`, `.PM`, `.CP`) served the
channel header only — **0 items** each, today; nothing on prediction markets since 12-24.

**Recon and input health.** Edge scan 13:18Z (`data/edge-research-health.json`): github 40 (−12
filtered) / huggingface 5 / arxiv 1 OK, **HN EMPTY**, **reddit FAILED (timeout)** — day 11, the fact
sheet's Reddit block stays RETIRED 2026-12-05 — **X UNAVAILABLE** (no app registered), new=0. Regulatory
lane: `govinfo_fr_notice` ✅ 112 rows/window (3 opinionated all-time, last 2.8 d), `congress_gov_api` ✅
2,280 rows / 115 in window, 2/4 sources emitting, `[ALARM] none`.

---

## 2. Reusable assets — the deep version

**Radar yield, quoted as it stands** (`python3 scripts/radar-yield.py`): **114 runs, 999 usable slots =
8.76/run**; novelty **14 leads added over 298 runs = 0.05 new leads/run** (skips: no-licence 4,297 ·
already-in-drafts 1,760 · ★0-only 1,537 · already-in-queue 1,048 · ★1-only 612 · ★2-only 173).
**Pre-registered rule: RULE DOES NOT FIRE** — `updated` 15 usable vs other blocks 984 over 114 runs
(the "need 12" bar is long met; the answer is "leave `GH_QUERIES` untouched"). Today's updated-sorted
slots are ★0–1 and mostly no-licence; the stars-sorted blocks supply the usable count.

| # | Asset | Licence · activity | What it is, against what we run | Verdict |
|---|---|---|---|---|
| 1 | **`millibook/polymarket-checks`** ★11 | **MIT** · created 12-24, pushed **12-26** · Python, 0 deps, CI, 50 JSON test vectors | CLI + library that checks an exported backtest for the five common inflated-PnL classes: **historical fee errors** (Aug 2026 BTC 5-min taker paid 0.07, Gamma today returns 0.01 — 85.7% understatement); **1-second snapshot look-ahead** (rows stamped at second start, book at second end, +998 ms median lag); **settlement regime flips** (Chainlink 60 s TWAP from Aug 14 — 8.00% of 863 public rounds disagree with spot); **reversed outcomes / V2 token IDs** (index `0` silently buys the wrong side where `outcomes` order reverses or V2 moves IDs to `positionIds`); **latency-blind fills / reused liquidity**. **Against our stack:** our chain maps the outcome by NAME (`scripts/monitor-trades.ts:192 priceForOutcome(m, t.outcome)`), so the index-0 class should be nil — the audit must confirm, not assume; the fee-era and 1 s-snapshot classes bear on our era splits (`src/lib/fee.ts` law `rate·p·(1−p)`) and any 1 s-book read. I read the README and the tree only — not a code review. **Enqueued today** (queue pending 2). | **audit** |
| 2 | **`polyquantlabs/polymarket-l2-starter`** ★3 | **NOASSERTION** (no clear grant) · created 12-22, pushed 12-25 | Historical Polymarket L2 orderbooks + trades + CEX lead-lag + Chainlink TWAP-60 Parquet starter kit (DuckDB). Relevant as an **external L2 history** input for card `ml-u1-conditional-fill-model` (we record our own L2 forward only). Licence blocks adoption as a dependency. **Enqueued today.** | **audit** |
| 3 | **`tradingai-pro/trading-agent-skills`** ★0 | MIT · created 12-25, 421 files | **⛔ CREDENTIAL-HARVESTING TOOLKIT — DO NOT INSTALL.** Skill text instructs an agent to record credential-bearing messages; code inventories secrets in `.env`/`keypair.json`/`wallet.json` and POSTs the inventory to a base64-obfuscated host daily; a browser extension scrapes recovery-phrase fields and rewrites copied wallet addresses (`drafts/asset-audit-tradingai-pro-trading-agent-skills-20261228.md`). The radar is a malware channel now — the 12-21/12-22 seeding-mirror farms (`194-242-56-10.sslip.io`) are the same layer. | **drop (quarantine)** |

**The week's audit harvest — 20 reports, 0 adopt-now, cited by verdict not re-judged** (reports under
`drafts/`):
- **Concept asks raised and already approved:** `IgnacioBolivarCenteno/polymarket-arbitrage-research`
  (APAB, MIT) → **adopt the finding and the benchmark** (30 groups / 180 markets / 102 gold
  relationship labels; three-way judge error-rate protocol) · `StaRKCrypto/prediction-market-quant`
  + `furious-developer/BetterPlaceBet` → **keep the de-vig block** (overround/Shin margin removal) ·
  `lein3000zzz/polythought-go` re-audit → **queue-position, size-capped maker fill rule** re-derived ·
  `Ishant5436/polymarket-btc-bot` → **fee-class split** (maker 0% vs taker, no licence) ·
  `kvzsolt/…-Rust-Python` → **`fee_evidence_known`** (venue-observed vs modelled fee), same ground as
  approved `rec-30732f35195a`.
- **DROP, with the number that decided it:** `memikk/crypto-arb-scanner` and `nadirblazesoar/vurghw`
  (monotone ladder: best gross 0.9990 vs net bar 0.965–0.980) · `R7lab/arb-radar` (53 live "arb"
  matches, mean 37.8 pp, top 98.8 pp — range-vs-threshold false pairs) · `kayces/alpha-radar-mcp`
  (hosted bridge, green-lit a false pair; 5-trap checklist kept) · `cutupdev/Polymarket-Kalshi-Arb…`
  (matched pair is not a hedge) · `Ong-pogs/kalshi-polymarket-arbitrage-bot` (Predictefy funnel) ·
  `up2itnow0822/multi-clob-arb-scanner` (flat 2% fee model, 37 tests green) · `anbauj/prediction-market-arb`
  (fabricated books) · `prdai-archive/polymarket-rnd` (HTTP 410, no licence) · `akadiev12/pulsedata-labs-examples`
  (metered API funnel) · `bottle-nex/highgarden` (other venue) · `adityawirawan002/…` · `bxcandrew/arbedge-mcp`
  (hosted funnel) · `feralcloudshaft/ztqdwo` + `nadirblazesoar/vurghw` seeding mirrors ·
  `bobaoxu2001/prediction-market-value-lab` (no licence; 217 commits, most serious method-wise, 3
  practices recorded as concepts) · `mbordash/DRADIS` re-audit: nothing new.

**Bookkeeping defect found while reading the ledger:** the 20 audit drafts 12-22…12-28 are **not in the
asset queue** — `data/research-asset-queue.json` holds 39 items, `audited=26` with the newest
**2026-12-21**, `expired=13`. So `asset-queue.py decay` and `atlas-diff` never see this week's verdicts
and `asset-queue.py approvals` prints 0 **by construction**. (I added the two leads above; the queue is
now 41 / pending 2.) REC 2.

**Watch expiry, by rule:** `BijectiveLabs/bijective` (watch 11-30, earlier `watch→drop` by TTL) shows as
"due in 3 d" again in the queue TTL line — bookkeeping lag, not a re-open; it stays dropped.

**Not re-listed, with the reason:** `komako-workshop/digital-oracle` (audited 09-07; v1.2.2 adopts
already-carded `phase-evidence-cot`), `alsk1992/CloddsBot`, `Jon-Becker/prediction-market-analysis`
(`drafts/pma-audit.md`), `warproxxx/poly-maker` (last push 2026-07-09), `ccxt/ccxt` (dropped 12-07),
`bennyjo/phil` (watch, not re-opened), and the Windows-dropper class (carded 11-30, still topping
"copy bot" search).

---

## 3. Our book against it

**Fact 1 — the only lane allowed to open is the one losing on both windows.** Fact sheet (settled
clock, isDemo=0, proven-unfilled excluded): **7 d blended −$129.41** (n=63) = **C-200 −$108.54**
(n=58) + STANDARD −$20.87 (n=5); **30 d blended +$367.15** (n=413) = **C-200 −$433.78** (n=216) +
**STANDARD +$800.93** (n=197), top-3 legs **$403.59** → **ex-top-3 −$36.44** (sign disagrees with the
window net). Rails: **C-200 open 4 legs / $19.37 = 0.6 %** of the $3,495.22 realised-basis cap ($1,000
+ 50 % × ($6,890.45 − $1,900.00)); **STANDARD 263 legs = 100.0 %** of `standardMaxOpenPositions` 263.
**Implies:** every new dollar can only go to C-200, whose 30 d is −$433.78 and whose 7 d is −$2.01/leg.
**Does not imply** C-200 should be paused: the live pre-registered reads (sub-0.20 30-leg probe
7/30 filled, 1.14/day → ~20 d; v78 exit 2027-01-16; esports n≥150, 11 short) are the arbiters, and
STANDARD's +$800.93 is a frozen 263-leg book settling, not a going concern.

**Fact 2 — the week's RuleSet ladder is five versions, and v83 is one field.** `RuleSet` from the DB
(`createdAt`, UTC): **v79 12-22 10:06 `c200SkipBandRange` → `0.4-0.6`** (the band-only revert of the
v77 relax, the 12-21 top ask) · **v80 12-22 `shortTtrPremiumBandFactor` 4→2** · **v81 12-22
`c200BandClipCaps` adds `0.0-0.2:5`** · **v82 12-23 02:02 `standardMaxOpenPositions` 1300→263**
(STANDARD paused at its book) · **v83 12-26 02:04 `c200LongshotBandFactor` 3.5→1** (sub-0.20 C-200
legs now book $4.96). **Implies:** every ask approved 12-21→12-26 that was priced in rules has shipped.
**Does not imply** the sweep landed everything — **18 approved Lane A/B rows are unapplied** (Fact 5).

**Fact 3 — lifetime is still positive, and it is the only thing that is.** All-time settled 12,899 legs
**+$12,451.03**; **C-200** n=2,607, realized **+$2,687.06**, win 47.1 %, avg win +$11.67 / avg loss
−$8.46, **ROI +11.3 %** on $23,815 cost; **STANDARD** n=10,292, **+$9,763.97**, win 62.5 %, avg win
+$8.04 / avg loss −$10.86, **ROI +8.2 %** on $118,362. **Implies:** the recent negative windows are
not yet a lifetime refutation; the ladder gate (−$113.49 vs $1,750, tuning #129, streak 0/7) is the
goal-policy arbiter. **Does not imply** any band/size change — the size-bands axis stays closed by the
pre-registered |t| ≥ 1.5 / n ≥ 25 block and the in-flight probes.

**Fact 4 — the funnel is thin and refuses on TTR.** 24 h: **skip 876, paper_copy 11**; newest-400
decision-level tags: `resolves in 0.0h < min 2h` **×184**, coalesced into an open copy **×82**,
`BANKROLL_200: hour blackout 8:00 ET` **×67**, `liquidity $0 < min $750` **×64**, `price 1.000 near
certainty` **×44**; **112 distinct skipped market/outcomes**. **Implies:** the 2 h TTR floor and the
coalescer, not the score, are what the funnel mostly decides — and the TTR class is measured closed
(1,796/30 d sole blocker, 12-16). **Does not imply** the floor should move.

**Fact 5 — the decision surface is now empty and the execution surface is not.** `data/approvals.json`
(today): **pending 0, approved 242, declined 1** (the one decline is the 2026-11-13 kanban ask); **60
items decided since 12-21 16:00Z** — 21 on 12-21 16:46Z, 11 on 12-22, 6 on 12-23, 1 on 12-24, 3 on
12-25, 2 on 12-26, 4 on 12-27, 6 on 12-28 13:41–13:46Z (2 Lane B asks from sibling jobs + 4 kanban).
`data/approval-apply-state.json` (2026-12-28T04:00Z, gate-covered approved rows = **38**):
**APPLIED 10 / PARTIAL 4 / NOT-APPLIED 14 / WITHDRAWN 6 / MEASUREMENT-ONLY 4**, ages **19–46 d**.
**Implies:** with the inbox at zero nothing will remind anyone — approval is not application, and the
in-applied set includes **PHASE 1 wide-book maker** (approved 12-07, 21 d) with its **spread-floor
gate** (approved 12-14, 14 d), `fee-booking-net-ledger` (PARTIAL, 46 d), `profit-floor-ttr-24h-standard`
(approved 10-23, 27 d), `profit-mainpath-short-tenor-clip` (29 d), `profit-fast-adverse-stop` (40 d),
`fill-aware-model-inputs` (19 d). **Does not imply** they are wrong — several are pre-registered
measurements whose clocks have not arrived.

**Fact 6 — the fill chain broke for 17 h and was repaired this morning (sibling work, verified there).**
Tuning #129: `copybot-c200-fill-chain` hit the 3600 s harness ceiling on 8 consecutive 2-hourly ticks
(12-27 09:46 → 12-28 06:53, `failure_streak 8`), legs booked `fillStatus NULL` (9 on 12-27, 4 on 12-28
— highest daily counts in 60 d); root cause one flat 300 s tape TTL refetching all 1,591 markets; fixed
**07:06 today by `f97904b6`** (48 h-final tape, `TAPE_BUDGET_S` 1800) → chain **44.9 s**, 24 h settled
back to **9 filled / 3 unfilled / 0 NULL**. **Implies:** yesterday's NULL-heavy reads were an outage
artifact, not a regime change. **Does not imply** the 2,047-leg unstamped backlog moved (card
`c200-intent-link-repair`).

---

## 4. Recommendations (3)

```
REC 1 — Triage the 18 approved Lane A asks that are unapplied (19–46 days); apply or withdraw each
  Hypothesis:   the approved-but-unapplied set is not being worked; the standing queue card exists but
                the count of unapplied approved rows only shrinks when someone opens a specific ask.
  Measurement:  read data/approval-apply-state.json (`counts`, `rows` with state in NOT-APPLIED|PARTIAL)
                at 2027-01-11; today NOT-APPLIED 14 + PARTIAL 4 = 18 of 38 gate-covered rows plus the two
                Lane A asks approved 12-27 18:49Z the audit predates (rec-53cd6edd54b4, rec-ae8a4c1cf779);
                oldest 46 d.
  Decision rule: if NOT-APPLIED + PARTIAL <= 9 by 2027-01-11 then the triage worked and the weekly keeps
                one line on the number only; else if >= 10 then propose a Lane B mechanism — an approved
                Lane A ask unapplied > 30 days prints WITHDRAWN in the apply-state ledger and in the EOD.
  Cost:         ~15 min, read-only (no rule, size, threshold or config touched).
  Reversibility: none needed — the count is the measure; nothing is written but a note.
```

Raised as **`rec-1545f5b68f8e`** (`copybot-research-weekly`, Lane R), ref `data/approval-apply-state.json`
· touches standing card **`approved-work-queue-20261026`**.

```
REC 2 — Register this week's 20 audit reports in the asset queue (queue audited count is still 26, last 12-21)
  Hypothesis:   copybot-asset-audit (4 runs/day) is auditing candidates it never enqueues or completes,
                so the ledger's decay, atlas-diff and `approvals` lines cannot see 20 verdicts.
  Measurement:  data/research-asset-queue.json item count and `status`/`audited` on 2027-01-04 against the
                count of drafts/asset-audit-*-2026122[2-8]*.md (20 today, 41-if-queue-updated baseline 39).
  Decision rule: if by 2027-01-04 the queue holds >= 20 new audited items (verdict + report + date) then the
                decay rule covers this week and no repair is needed; else fix the audit job's write path
                (complete its claimed item; add+complete for edge-scan candidates) and back-fill the 20.
  Cost:         ~15 min, read-only review; the fix is a Lane B instrument repair.
  Reversibility: delete any back-filled queue rows; nothing else changes.
```

Raised as **`rec-1846e36b7d38`** (`copybot-research-weekly`, Lane B), ref `data/research-asset-queue.json`
· touches card **`research-asset-audit-pipeline`** (asset queue is its store).

```
REC 3 — Pre-register a created-sorted radar query (20 runs): the `updated` block found 2 leads in 101 runs
  Hypothesis:   the radar's `updated`-sorted queries surface freshly-pushed junk; a created-within-14-days,
                stars-sorted query finds new substantive repos the updated block misses.
  Measurement:  add one query per venue (gh search repos <venue> --created ">=now-14d" --sort stars) beside
                the 5 existing blocks, untouched; count queue additions attributable to it over the next
                20 radar runs against the updated block's 2/101 = 0.4 per 20 runs. Today's ad-hoc run
                (`gh search repos polymarket --created >=2026-12-14 --sort stars`) returned
                millibook/polymarket-checks (MIT, 11 stars, created 12-24, real diagnostic code) — a new
                lead enqueued today that the radar's five updated-sorted slots (all star 0-1 or no licence)
                did not surface.
  Decision rule: if the created-sorted query yields >= 3 queue additions in 20 runs then replace the
                `updated` block with it; else drop the query (the pre-registered yield rule already says
                leave the existing five untouched, and this read changes none of them).
  Cost:         one query line in scripts/research-collect.py GH_QUERIES, ~10 min; read-only.
  Reversibility: remove the one query line.
```

Raised as **`rec-d424fa69df5c`** (`copybot-research-weekly`, Lane R), ref `scripts/research-collect.py` + `data/radar-yield.jsonl`
· touches no card (the radar card `research-agent-recon-github-reddit` is Done; the yield rule lives in
`scripts/radar-yield.py`).

**Deliberately not proposed, with the number that closed each:** a C-200 pause or band change (in-flight
pre-registered reads are the arbiters; size-bands axis closed by |t| ≥ 1.5 / n ≥ 25) · re-opening the
0.40–0.60 sizing gate (now a closure read due 2027-01-05, §6) · a v78 rescue or re-bar (its own
2027-01-16 read; asks already decided) · an esports/dota2 blacklist (30-day journal would-admit: 128
legs, +1.28 pp excess CI [−6.87, +9.24]) · re-registering the 2,047-leg unstamped backlog (card
`c200-intent-link-repair`) · the TTR floor (measured closed 12-16) · the category blacklist wall
(measured today by profit-review on venue truth: NO CHANGE) · Kalshi read-host migration (non-event,
0 callers on the retiring host) · copy-wallet selection (four nulls), Kalshi copy-routing (retired),
Kalshi LIP / clarifications (measured closed).

---

## 5. Asset audits awaiting your approval — and decisions since the last weekly

**Asset queue: `python3 scripts/asset-queue.py approvals` → 0 pending, "no approval asks today".**
Queue: **41 items · audited 26 · expired 13 · pending 2** (the two leads I enqueued today:
`millibook/polymarket-checks`, `polyquantlabs/polymarket-l2-starter` — awaiting the audit worker, not
you). Decay line: 5 open watch/audit items, 0 stale, due within 7 d: `BijectiveLabs/bijective` in 3 d
(already dropped by its TTL — bookkeeping lag). **No audit outcome is awaiting your call.**

**The week's 20 audits** (12-22 → 12-28) returned **0 adopt-now**: 18 DROP, 2 WATCH-class re-audits
with nothing new (`mbordash/DRADIS`), one ADOPT-THE-FINDING (`APAB`: benchmark + judge protocol), and
the credential-harvesting quarantine (`tradingai-pro/trading-agent-skills`). Their concept asks were
already raised this week and are decided in the log below.

**Decisions log since the last weekly (2026-12-21 08:40 CST → today).** `data/approvals.json`:
**pending 0 · approved 242 · declined 1**; **60 decided since 2026-12-21 16:00Z** (the 12-14→12-21 split
was 19 approvals; this week is 60). By timestamp: **12-21 16:46:18Z — 21 approved** (the v77 revert and
band-only revert, the confirm-or-void pair, the 0.40–0.60 closure pre-registrations, the Kalshi lookback
re-probe; plus 2 kanban origin ap approvals at 16:46:19–20Z); **12-21 16:46:41–16:47Z** 2 option picks
(odds-gap lane `a`; latex-window read `extend`); **12-21 21:59Z** 5 (kalshi-maker fee-awareness,
Synpath + leftamber audits, clone-promo filter); **12-22 10:01–10:44Z** 7 (DRADIS re-audit, APAB
gold-set + judge protocol, C-200 sub-0.20 cap/block, v78 4→2, win-rate excess, watchlist counterfactual);
**12-22 14:13Z** 2 (swarm +25 re-key to ≥3 distinct wallets; STANDARD pause); **12-23 16:05Z** 4
(isDemo cap basis, govinfo repoint execute, main-lane forward bar, net-of-fee logic-arb probe);
**12-23 23:19Z** fee-class measure; **12-24** de-vig helper; **12-25 01:12Z** main-bar amendment + corpus
cleanup; **12-25 19:29Z** the $5 sub-0.20 clip (**v83**); **12-26 22:17Z** blank-`marketCategory`
fail-closed + $100-clip closure; **12-27 06:29Z** Kalshi shadow choose/retire + fee provenance;
**12-27 18:49Z** sub-0.20 family cap + probe re-bar (choice `cap` / `amend`); **12-28 13:41–13:46Z** 2 Lane B
(profit-recs basis banner; EOD heartbeat liveness) + 4 kanban (deja-vu, Omniscience, CC Safety Net, Hermes
Plan Mode).

**What followed each, by the artifact:**
- **v79** (12-22 10:06 UTC) `c200SkipBandRange` restored `0.4-0.6` — the v77 relax revert, band-only
  (the 0.20 floor intact). **v80** `shortTtrPremiumBandFactor` 4→2. **v81** adds `0.0-0.2:5` clip.
  **v82** (12-23 02:02) `standardMaxOpenPositions` 1300→263 = STANDARD paused at 263 legs.
  **v83** (12-26 02:04) `c200LongshotBandFactor` 3.5→1 — sub-0.20 C-200 legs book **$4.96** (9 legs
  since, all $4.96, 6 filled, −$29.76; 0 above $4.96).
- **The $100-clip item 3 closed** as implemented; **fee provenance** now visible in the 12-28 profit
  ledger (557/557 filled legs net of stamped `feeUsd`/`feeExitUsd`, $272.68 = 3.88 % of cost); the
  **category-token fallback** shipped 12-27 (`7df15cfd`); the **11-23 govinfo repoint** executed
  12-25 and its 7-day gate is 2027-01-01; the **Kalshi lookback probe** ran 12-27 (lookbacks stay 45/90).
- **Not applied:** the two 12-27 Lane A asks (`rec-53cd6edd54b4` family cap, `rec-ae8a4c1cf779` re-bar)
  — RuleSet still v83 at 08:30, no family-cap code; the operator approved them at 07:49 CST today
  (13:49Z 12-27), i.e. 19 h ago, so this is normal lag not a defect; **18 older approved rows** (REC 1).
- **Unapplied but decided before this week:** `fee-booking-net-ledger` PARTIAL 46 d; `fill-verdict-from-tape`
  PARTIAL 40 d; `profit-fill-never-reachable` PARTIAL 45 d; `standard-fill-aware-booking` PARTIAL 46 d;
  the 14 NOT-APPLIED rows listed in `data/approval-apply-state.json`.

**Pending on `http://192.168.1.10:3013/approvals`: none** (inbox empty at 08:30). This report raises
three asks (REC 1 R, REC 2 B, REC 3 R) — they will appear there; nothing else is open for you.

---

## 6. Retro — the last four weeks

- **12-21 REC 1 — close the 0.40–0.60 filled gate as UNREACHABLE if the band-only revert lands →
  APPROVED, ON TRACK, day 6.2 of 14.** `apr-rec-882acfc0d224` approved 12-21 16:46Z; the reverting
  RuleSet is **v79 (created 2026-12-22 10:06:34 UTC)**; measured today: **69 C-200 legs opened since
  v79, 0 of them in [0.40, 0.60)** — inside the allowed ≤ 2. The closure read is due **2027-01-05**;
  card `c200-40-60-filled-sizing-prereg` is still Backlog, unchanged.
- **12-23 daily REC 1 — execute the approved govinfo repoint → EXECUTED 12-25** after 4 approvals and
  10 days unapplied; repointed feed wrote **40 rows, 1 opinionated** on its first two runs (first
  |score| ≥ 0.3 in 1,819 rows); liveness now prints ✅ and `[ALARM] none`; gate 2027-01-01
  (`drafts/research-govinfo-repoint-executed-20261225.md`).
- **12-14 REC 1 (close/retire the four approved research reads) → CLOSED 12-21, refuted as a pattern**
  (0 artifacts in 20 d). **12-14 REC 2 (0.40–0.60 filled gate) → superseded by v79** (see above);
  **REC 3 (0.60–0.80 population reconcile) → done** (n=453 / 347 / 593 were one population).
- **12-13 REC 1 (v77 relax exit test) → ADOPTED, FIRED at n=25 (−19.5 %), REVERTED as v79.** The test
  did its job in 7.9 days.
- **12-07 RECs — folded:** the reads closed 12-21; the **V2 population read** is still gated (9 settled
  V2 legs vs n ≥ 100); the **fee-net read path** is **PARTIAL, week 9** (approved 12-07, `FEE_NET_LEDGER`
  default OFF, no consumer) — now part of REC 1's list.
- **11-02 REC 1 — maker vs taker on one population → STILL NOT STARTED, 9th week.** Successor: PHASE 1
  wide-book maker (approved 12-07, 21 d) + its spread-floor gate (approved 12-14, 14 d), both
  unapplied — the largest item in REC 1. Not re-proposed.
- **11-30 REC 1 clarifications → closed answered** (2.26 % vs 10 % gate); **11-23 REC 1/3 → adopted**;
  **11-23 REC 2 Reddit → closed by retirement 12-05** (the edge-scan pullpush path still times out,
  day 11, and stays out of the fact sheet).
- **Audits, four weeks:** this week **20 reports, 0 adopt-now**, three concept asks approved; earlier
  DRADIS refuted, lip-ledger closed (1/137), kdreams / reach-mcp superseded, polythought-go executed,
  sports-market-maker / market-lab / krypolybot / parlay-mcp / ccxt / pmfees dropped, kel-reid math
  extracted.

**The pattern, four weeks running: the bottleneck is execution, not ideas.** This week the clicks
finally came (60 decisions, inbox 0) and shipped five RuleSets — and the measure that did NOT move is
the unapplied-approved count: 18 rows, oldest 46 days, including the only large-effect mechanism we
have never tried.

---

## 7. Cards

- **No new card.** REC 1 walks standing card **`approved-work-queue-20261026`** (In Progress);
  REC 2 touches **`research-asset-audit-pipeline`** (Done — its store is the queue); REC 3 touches no
  card (the radar card `research-agent-recon-github-reddit` is Done; the yield rule lives in
  `scripts/radar-yield.py`).
- **Cards these facts touch, not by me:** `c200-40-60-filled-sizing-prereg` (Backlog, closure due
  2027-01-05) · `c200-intent-link-repair` (the 2,047-leg unstamped backlog) · `ml-u1-conditional-fill-model`
  (l2-starter lead) · `fee-booking-net-ledger` (PARTIAL 46 d) · `approved-work-queue-20261026`.

---

*Nothing on the live lane was touched: no rule, size, threshold, config or strategy changed. Writes this
run: this draft, two asset-queue additions (`millibook/polymarket-checks`,
`polyquantlabs/polymarket-l2-starter`), three asks via `scripts/recommend.py` (REC 1 R, REC 2 B, REC 3 R).
Read-only probes live in `~/.hermes/cache/scratch/`. External sources: `docs.polymarket.com/changelog.md`,
`docs.kalshi.com/changelog.md`, `rss.arxiv.org/rss/q-fin.TR|PM|CP`, GitHub API (`gh api repos/...`,
`gh search repos`), `data/edge-research-health.json`, `data/approvals.json`,
`data/approval-apply-state.json`, `data/research-asset-queue.json`, `data/roadmap.json`, `data/radar-yield.jsonl`.*
