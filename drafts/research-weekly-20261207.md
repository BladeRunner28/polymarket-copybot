# Weekly research deep-dive — 2026-12-07

Fact sheet: `scripts/research-collect.py`, generated **2026-12-07T14:30:58Z (08:30 CST)** — 15 blocks,
**ok=15, no_results=0, rate_limited=0, gated_off=0, void=0**. Every venue block answered; there is no
`SOURCE FAILED` line to report. Book numbers below come from that sheet or from repo files I opened
this run (`logs/cron/tuning-review.md` cycle #108, `data/roadmap.json`,
`data/research-asset-queue.json`, `src/lib/fee.ts`, `src/lib/scoring/price-edge.ts`,
`scripts/profit-clarification-read.py`); external claims carry a URL + date.

**Two measurements were run this week, both read-only: the clarification read (which turned out to be
already answered — §6) and a fee-rate cross-check against the venue's own per-market schedule (§3
fact 5). One of them refuted my own prior recommendation. That is the honest summary of the week.**

---

## 1. Landscape — what changed

**Polymarket, 2026-12-01 14:00 EST — Protocol V2 starts taking new markets. This is the week's event,
and it is in our lane.** New **crypto, finance, commodities and weather** markets are now created on
Protocol V2; **sports futures from 12-02** (created two weeks before the games). Existing CTF markets
keep their contracts; integrations must handle both, and "existing CTF holdings are not converted"
(`docs.polymarket.com/changelog.md`, Dec 1 entry; `docs.polymarket.com/migrate/polymarket-v2/overview.md`,
read today). Phase 1 (11-23) was the 5-/15-minute crypto up/down series plus three temperature markets.

**Measured against our stack, not quoted from the doc** (local DB, read-only, today 08:35 CST):

| Population | V2 | Share |
|---|---|---|
| MarketSnapshot, 7 d | 199 snaps / 62 markets | 4.6 % of snaps |
| MarketSnapshot, daily | 7.3 % (12-03) → 10.2 % (12-07) | climbing |
| Opened legs, 8 d | 9 C-200 legs / $143.91 | 3.9 % of 228 |
| … of which | 4 filled / 5 unfilled, PnL −$28.25 | n=9, no verdict |

**The resolution path still works, verified rather than assumed.** gamma returns a `conditionId` for V2
rows and the archived CLOB still names the winner: `cs2-mouz-ts7-2026-12-06`
(`0x01a463ff…000000000000`) → `tokens[].winner` true on "Spirit", false on "MOUZ" — the same read our
`update-pnl` depends on. V2 token ids equal position ids, so the L2 recorder's `clobTokenIds` key is
unchanged. **What could still bite later:** V2 conditionIds carry a different shape (`0x01…0000`) and
any join written for CTF silently misses them. That is what §4 REC 2 pre-registers.

**Polymarket, 2026-12-04 — Data API adds end-of-day position snapshots and UMA state on resolutions.**
`GET /v2/positions/snapshot` returns every position a wallet held at the end of a closed UTC day, with
the mark's source (`settlement` / `mark` / `basis`); `/v2/positions` gains `event_title` and
`group_item_title` plus `sort_by=AVG_PRICE`; `/v2/resolutions` now returns a `uma` object (state
`requested`/`proposed`/`disputed`/`settled`, `was_disputed`, `settled_price`) for Protocol V2 markets
resolved through UMA (`docs.polymarket.com/changelog.md`, Dec 4). **Against our stack:** we read none of
it. The UMA `disputed` state is the only new field that names a resolution dispute *before* settlement —
but see §3 fact 4: the clarification arm of the same question measured 2.26 % exposure, so I am not
proposing a dispute read this week; it is a watch item.

**Polymarket, 2026-12-07 — Deposit Wallet direct withdrawals go to a 48-hour delay** (saved-address
withdrawals unchanged) (`changelog.md`, Dec 4 entry, effective today). **Non-event for us:** paper
trading, no wallet, nothing to withdraw.

**Kalshi — quiet where we read, and two entries are dated ahead of today.** The Dec 3 entry is real and
live (`/portfolio/settlements` now carries `value_dollars` and `revenue_dollars`); the entries dated
**December 10 and December 15** (quote bursts, `allowed_leg_misses`, FIX tag 58, decimal order-entry
slip) are **`unverified` — dated in the future relative to this run**, so I am not reporting them as
live (`docs.kalshi.com/changelog.md`, fetched today). Routing is retired by decision; nothing here
reaches us.

**The fee schedule is now explicit per market, and that is why §3 fact 5 exists.** `docs.polymarket.com/
trading/fees.md` publishes the full table: crypto BTC 5-/15-minute up/down **0.05**, other crypto
**0.01**, sports/finance/tech/election-politics **0.05**, non-election politics/economics/culture/
weather/mentions **0.01**, **geopolitics 0**, combos 0.05, other 0.05 — on `fee = C × rate × p × (1−p)`,
which is exactly our law. gamma also exposes the per-market `feeSchedule.rate` (sports reads 0.05,
`feeType: sports_fees_v3`), so the venue's own rate is readable keylessly for every market we touch.

**Literature is quiet.** `rss.arxiv.org/rss/q-fin.TR` served **one** item today and it is a *replacement*
(v4) of "On the hidden costs of passive investing" (arXiv:2506.21775) — index-reconstitution costs, not
prediction markets. `q-fin.PM` served **zero** items. Nothing to cite as a mechanism.

---

## 2. Reusable assets — the deep version

**Radar yield, quoted as it stands** (`python3 scripts/radar-yield.py`): **90 runs, 762 usable slots =
8.47/run**, and **12 leads added over 213 runs = 0.06 new leads/run** (skips: no-licence 3,013 ·
already-in-drafts 1,238 · ★0-only 1,017 · already-in-queue 735). Pre-registered rule: **RULE DOES NOT
FIRE**. One number the summary hides and worth saying: **610 of the 762 usable slots come from the two
stars-sorted blocks** (`datasets` 308 + `established` 302) — i.e. the same established repos re-counted
every run. The `updated`-sorted blocks, which is where new code actually appears, contribute 8 + 3 + 26
+ 39 + 76. Today's "newest Polymarket tooling" page is five ★0 repos.

| # | Asset | Licence · push | What it is, against what we run | Verdict |
|---|---|---|---|---|
| 1 | **`swaphunt/pmfees`** | MIT · ★1 · created 11-11, pushed **today** | Read the source, not the description: `rates.py` loads every rate, tier, multiplier and rounding rule from `data/prediction_market_fees.json` ("nothing hardcodes a rate"), and `core.py` (36 KB) implements the Nov-2026 Polymarket schedule and Kalshi's `ceil-6dp` + balance-change rounding against the docs. Tests are ~60 KB including `test_polymarket_nov_2026.py`, `test_polymarket_us_nov_2026.py` and a README-parity test; CI present. **Against our stack:** same law as `fee.ts` (`C × rate × p × (1−p)`), but ours resolves the rate from a keyword map while this encodes the venue's published schedule. It is a **cross-check for the fee model**, not a dependency of the live lane — and §3 fact 5 is exactly the check it would have caught. | **audit** (enqueued 2026-12-07) |
| 2 | **`BijectiveLabs/bijective`** | Apache-2.0 · ★11 · pushed 2026-11-29 | Audited 11-30 → **watch** (`drafts/asset-audit-bijective-20261130.md`). Unchanged in 8 days; no new commit, no new question. Its one transferable idea (refuse-don't-drop evidence reconciling venue orders against signed order hashes) is already recorded. | **watch — must show progress by 12-21 or drop** |
| 3 | **`ccxt/ccxt`** prediction namespace | MIT · ★45,041 · pushed today | Audited 11-23 → watch. Two weeks on, nothing has changed except the push date: still the same `prediction/` namespace over CLOB + data-api, still would become a dependency of the read path it wraps. **No adoption trigger exists and none is coming.** Per the standing rule (a `watch` that shows no progress is dropped), this one goes. | **drop** |
| 4 | **`YichengYang-Ethan/oracle3-prediction-market-agent`** | Apache-2.0 · ★575 | Not re-listed as an asset: it is **approved work, not a candidate** — its read was approved 12-01 and has not run (§5). Listed here only so it is not mistaken for a new find. | **approved, unrun** |
| 5 | — | — | Nothing else in this week's radar survives reading. The five "newest Polymarket tooling" hits are ★0 with no licence (three are dashboards or fee tables with no code); the Kalshi page is paper-trading scoreboard repos. | — |

**Not re-listed, with the reason:** `darup67/market-lab` (dropped 11-26, re-appears in the radar weekly —
dropped again by rule, not re-read), `lori1635/krypolybot`, `parlay-run/parlay-mcp` (dropped 12-02),
`pmxt-dev/pmxt` (hosted SaaS), `mbordash/DRADIS` (AGPL + private key; its one idea is a pre-registered
replay), `poly-maker` (★1,548 but last push 2026-07-09 — five months dead), and the two star-farmed
Windows droppers named in the 11-30 draft (they still top the "copy bot" search).

---

## 3. Our book against it

**Fact 1 — both lanes are now negative at both horizons, and the 7-day C-200 sign flipped since last
week.** Fact sheet, settled clock, isDemo=0: **7 d C-200 n=165 −$215.88** vs **STANDARD n=89 −$582.55**;
**30 d C-200 n=680 −$254.77** vs **STANDARD n=245 −$774.60**. Last week's weekly quoted 7 d C-200
**+$70.74** — that number is gone because **11-30's +$127.20 rolled out of the window**, not because
anything improved or broke. **Implies:** a weekly "the bot made X" sentence is still false in one lane or
the other, and the C-200 7-day line is a *window artefact* at n=165. **Does not imply** decay: lifetime
C-200 is still **+$5,200.75 on 3,344 legs (+14.2 %)** against 30 d **−1.2 %**.

**Fact 2 — the ladder is at −9.6 % of its Phase-1 bar with 0/7 days.** Tuning #108: settled rolling-7 d
gate **−$167.70 vs $1,750**, T+0 **−$174.38**, streak **0/7**; the same window net of the $13.63 of
`filled`-leg fees reads **−$181.33 (−10.4 %)**. **Implies:** the advance rule (settled 7 d SUM ≥ target ×
7) cannot fire on any visible path, and the fee adjustment is worth **$13.63** in this window, not the
hundreds the gross-vs-net framing might suggest. **Does not imply** the fee model is the gate's problem —
§3 fact 5 measures it at 3.0–3.4 % of cost.

**Fact 3 — the book is tiny and unconcentrated by capacity, still concentrated by wallet.** Open **310
legs / $3,498.22**; C-200 **9 / $207.62 = 5.8 %** of the **$3,600.37** realised-basis cap; STANDARD
**301 = 23.2 %** of the 1,300-leg cap. **Implies:** exposure rails bind nothing, so any 2× size change
this month would be a decision about *edge*, not about capacity. **Does not imply** the rails are
mis-sized — the grader's open-MTM term is not in the $3,600 figure, which is why I quote it as a floor.

**Fact 4 — the clarification channel is measured, thin, and closed — and I nearly published a wrong
number for it.** `python3 scripts/profit-clarification-read.py` (shipped 11-25, re-run today, cached
venue side): **141 of 6,237 joined settled legs = 2.26 %** carry a post-entry clarification, against a
gate of ≥10 % **→ GATE NOT MET**; the cohort does carry a sign (mean **−$1.14/leg vs +$1.19**, difference
−$2.33, 95 % CI **[−4.43, −0.07]**, market-clustered 2,000 draws) but **110 of 141 legs (78 %) are the
'highest'-temperature weather family** and **134 of 141 are pre-v49**; in the live era (v58+) it is **6
legs / $84 / −$12**. My own first pass today reported 0/996 legs — that was a **fetch artifact**
(batching `market_id` repeat-params on `/market-clarifications` silently returns a subset: a 40-id batch
gave 3 notes where the per-market reader finds 176 clarified markets). The shipped instrument is right;
my ad-hoc one was wrong, and I discarded it. **Implies:** resolution ambiguity is not a live loss channel
for this book and does not need a gate. **Does not imply** the venue's 931 `clearBook` clarifications/32 d
are irrelevant to anyone — they are simply not aimed at sports/esports/long-dated weather as we trade them.

**Fact 5 — the fee model would overstate fees by 13.2 % *if it were used on the whole book*, and the
ledger is already better than that.** Cross-check against gamma's own `feeSchedule.rate` (keyless) on
**996 C-200 settled legs in 60 d, 969 markets resolved**: the keyword map in
`src/lib/scoring/price-edge.ts` (`0.07` crypto / `0.04` politics+finance / `0.05` default) would charge
**$590.76** of entry fees where the venue's schedule charges **$521.67** → **+13.2 %**, driven by crypto
(**14 legs: $35.46 vs $5.07 — 7×**, the map says 0.07 where the venue says 0.01) and mixed politics
($19.08 vs $13.43). But the **ledger stamps venue rates already**: 790 of 1,352 rows are `feeBasis=venue`
(58 %, not the 1.5 % coverage `fee.ts`'s header still claims), and only **88 rows (6.5 %) carry a stamp
that disagrees with today's schedule, for $56.65 of excess fee**. Venue rate histogram on our markets:
0.05 ×861, 0.01 ×62, **0.03 ×33**, 0 ×13. **Implies:** the approved-but-unapplied net-PnL read must read
each row's stamp, never recompute from the keyword map — otherwise the published net number moves by
more than the fee line itself. **Does not imply** the 88 disagreeing rows are a coding error: 0.07/0.04
stamps on markets now rated 0.01 are exactly what the **2026-11-20 repricing** would leave behind, and I
cannot separate "stale stamp" from "wrong capture" without a time-stamped schedule.

---

## 4. Recommendations (2 proposals + 1 execution ask)

Two, not four. The week produced **one** new venue surface (Protocol V2) and **one** measurement that
refuted a prior recommendation; manufacturing two more to fill the cap is how the backlog of unrun recs
happened.

```
REC 1 — Run (or retire) the four research reads approved on 2026-12-01
  Hypothesis:   an approval is not information. Four read-only measurements were bulk-approved 6 days
                ago, each with a pre-registered decision rule already written in its audit, and none
                has run — so the approval has produced zero bits about whether any of them is true.
  Measurement:  run the four per their audits, one batch, ~6 h total, artifacts only:
                polyrank/PolyRank-MCP (Spearman of our shrunk-arm wallet ordering vs PolyRank free tier,
                market-clustered CI), oracle3 (isotonic vs raw price on the frozen 2026-08-21 ML-1
                boundary, Brier delta), linedrift (odds-gap scorecard vs settlement, fee-adjusted net
                on >=30 rows), polymarket-algos (late-window favourite arm vs our BTC quotes, CI lower
                bound vs 95.33 %/97.20 % break-even). Expected n given in each audit.
  Decision rule: if >=2 of the 4 return an adopt-able change by 2027-01-04, keep the batch pattern for
                bulk approvals; if >=2 return null, record the nulls and stop re-listing them.
  Cost:         ~6 h, read-only, zero risk (no lane input, no dependency, no config).
  Reversibility: delete the four artifacts; nothing reads them.
```
Touches the four queue items' `result` field · card **`research-approved-reads-execution`** (added today).

```
REC 2 — Pre-register the Protocol V2 population read (SQL-only, n>=100 gate)
  Hypothesis:   the venue's V2 markets (new crypto/finance/commodities/weather from 12-01, sports
                futures from 12-02) reach our book through admission rules tuned entirely on CTF
                markets, so V2 legs may differ in fill rate, hold time or realised PnL for reasons
                that are property of the market version rather than of the signal.
  Measurement:  read-only SQL over MarketSnapshot + PaperTrade, 90 d, V2 classified by the measured
                conditionId shape (0x01…0000; 199 V2 snapshots / 62 markets confirmed 7 d), comparing
                V2 vs CTF on fill rate, hold hours, early-exit share and mean PnL per leg,
                market-clustered. Expected n: 9 settled V2 C-200 legs today -> >=100 around 2027-01-10
                at the current 3.9 % share; a 2-month window at this throughput resolves only a ~7 pp
                effect, so the gate must be a large-effect gate.
  Decision rule: at n>=100, if V2 legs differ from CTF by more than 1 market-clustered SE on fill rate
                or mean PnL, propose a V2-aware admission/TTR margin (Lane A, separate approval);
                else record parity, close, and note V2 as a non-difference.
  Cost:         ~1 h, read-only, no code change.
  Reversibility: delete data/v2-version-read-*.json; nothing reads it.
```
Touches `scripts/` only · card **`v2-market-population-read`** (added today).

```
REC 3 — Guard the fee-net read against the keyword map before it is switched on
  Hypothesis:   the approved net-PnL read path will publish a fee derived at read time from the keyword
                map (0.07 crypto / 0.04 politics / 0.05 default), which overstates the venue's own
                schedule by 13.2 % in aggregate and 7x on crypto, so the first published net number
                would move by more than the fee line itself and would read as a lane deterioration.
  Measurement:  re-run the cross-check script on the ladder's 7-day gate window and on any window the
                net read names: count rows whose stamped feeRate disagrees with a freshly fetched gamma
                feeSchedule.rate, and report fee at stamp vs fee at schedule. Baseline today: 996 legs,
                88 disagreeing rows (6.5 %), $56.65 excess in 60 d, $13.63 of fee in the gate window.
  Decision rule: if >5 % of rows in the read window carry a disagreeing rate, the net read publishes
                from stamps and prints the disagreement count as a caveat (ship the guard); if <=5 %,
                publish net and keep the check as a monitoring line. Either way, never recompute the
                rate from the keyword map.
  Cost:         ~30 min, read-only; one condition in the read path, no model change.
  Reversibility: delete the guard; every row keeps its stamp and nothing else changes.
```
Touches `fee-booking-net-ledger` (already approved, PARTIAL) — no new card.

**Deliberately not proposed, with the number that closed each:** the clarification read (2.26 %, gate NOT
MET — §3 fact 4) · a UMA-dispute read (same channel, no evidence it reaches us; watch item) · the
keyword fee map as a *rate fix* (the ledger already stamps venue rates on 58 % of rows — the guard in
REC 3 is the cheap version) · the radar usable-slot filter (**withdrawn this week**, §6) · clip tier /
bands / λ̂ (tuning owns them; |t|=0.93, n=23) · Kalshi routing (retired) · copy-wallet selection (closed
on four nulls — the new V2 population is a *market-version* question, not a wallet-ranking one).

---

## 5. Asset audits — awaiting your approval

`python3 scripts/asset-queue.py approvals` → **awaiting approval: 0**. The **asset** queue is empty for
the first time in six weeks — but that is not the same as "nothing to decide". **It emptied because the
decay rule retired the asks, not because you answered them.** The *decision* surface is
`http://192.168.1.10:3013/approvals`, and `scripts/recommend.py --list --state pending` today reports
**32 pending items** from every producer. Five intersect this report:

| # | Ask | Source · age | Why it is here |
|---|---|---|---|
| 1 | **`rec-515798868fc3` (R)** Run or retire the four approved research reads | this report · new | §4 REC 1 — 4 reads approved 12-01, unrun |
| 2 | **`rec-5064a942d078` (R)** Run the V2 market-version read (~1 h, read-only) | this report · new | §4 REC 2 — Protocol V2 population |
| 3 | **`rec-b7a9b4320205` (A)** Publish net PnL from stamped venue fee rates, never the keyword map | this report · new | §4 REC 3 — 13.2 % overstatement measured |
| 4 | `rec-12a7a7199592` (A) PICK one fee basis (maker or taker) before `FEE_NET_LEDGER=1` | profit-review-daily · today 07:51 | **sibling of #3, not a duplicate:** they ask *which basis*, I ask *which rate source*. Both must be answered before the net read ships |
| 5 | `rec-fd57d3bd94e8` (B) APPLY the void-unfilled fee restatement (523 legs, $381.89) | profit-review-daily · today 07:51 | **larger sibling** of my $56.65 finding: the phantom sits on never-filled legs, which my 60-day cross-check did not price |

Also pending and worth a glance, all pre-existing: `rec-aed49ac8b4bc` (A, reduce C-200 exposure while
the wallet source is rebuilt) · `rec-9355fc27cee3` (A, rebuild the wallet-selection metric at ρ=+0.048) ·
`rec-08212f631767` / `rec-a0934f6be9bb` (A/R, test-then-decline the favourite band) ·
`rec-937e7b9629ca` / `rec-d0e9a5421267` (A, **decide who applies the 6 approved asks** — fee+ladder at an
18th→20th window, fee capture 19 days stale, i.e. the same execution debt as my REC 1) ·
`rec-7a3846747c31` (B, L2 retention prune) · `rec-2b37a2cc094f` (R, `govinfo_fr_notice` is INERT — it is
the one alarm in today's fact sheet). The remaining 27 are other producers' asks; I am not re-ranking
them here, but nothing is being dropped: they are all on the page.

**Decisions log since the last weekly (2026-11-30 → today).** One event: **eight asset asks were approved
in a single bulk submit on 2026-12-01 at 10:21 CST** (`data/research-asset-queue.json`: every item carries
`approval.state=approved`, `decided` 2026-12-01T16:21:11.81xZ — the whole set lands inside **3 ms**,
which is the bulk-POST signature in `src/app/approvals/decide/route.ts`, not eight separate clicks).
Nothing has been decided since; nothing was declined.

- **4 live reads, approved and unrun for 6 days** — `polyrank/PolyRank-MCP` (ρ vs our wallet ordering),
  `YichengYang-Ethan/oracle3-prediction-market-agent` (isotonic price arm), `jman563412/linedrift`
  (odds-gap scorecard), `govinterset-dotcom/polymarket-algos` (late-window favourite arm). REC 1 asks
  you to run them or retire them.
- **4 dead-premise asks were approved rather than declined** — `lein3000zzz/polythought-go` (executed
  unapproved 268/381 on 10-29), `mirabilis-agent/lip-ledger` ($0.000096 vs $0.0131 gate = 1/137),
  `kmasterfleek/kdreams` (its registry shipped by another route), `xyonium/reach-mcp` (its typed input
  health **is** today's fact-sheet header). **Three of the four have since been marked `expired` by
  `asset-queue-decay-v1` under the `abandoned-approved` clause** ("user said yes, no result ever
  landed"), and `kdreams` is the one stale item the decay line still flags. **No action is needed on
  them** — the queue closed them itself, which is the honest description of what a bulk approve of
  dead premises produces.
- **Audits completed since the last weekly:** `parlay-run/parlay-mcp` → **drop** (2026-12-02,
  `drafts/asset-audit-parlay-mcp-20261202.md`). No other audit ran.
- **Queue state:** 32 items · 23 audited · 9 expired · **0 pending · 0 auditing** (no claimed row is
  stuck this week) · 1 stale item flagged (`kmasterfleek/kdreams`).

**This week's addition:** `swaphunt/pmfees` (MIT, ★1, pushed today) enqueued for audit — it is a
fee-formula cross-check, not a dependency (§2 #1).

---

## 6. Retro — the last four weeks

- **11-30 REC 1 (clarifications) — ALREADY ANSWERED BEFORE IT WAS PROPOSED, and that is a defect in my
  own output.** The 11-25 profit-research run shipped `scripts/profit-clarification-read.py` and its
  result (commit `a10501fb`); my 11-30 weekly then proposed the same read as new and opened card
  `c200-resolution-clarification-read`, which a backlog worker closed the same day as a **duplicate**.
  Re-run today it reads **2.26 %** exposure (was 2.36 % on 5,985 legs), gate NOT MET. The number that
  decided it: **141/6,237 legs, 78 % of them one weather family**. Lesson applied: this run grepped
  `scripts/` and `drafts/` before measuring, which is how I caught that my own ad-hoc 0/996 was a
  fetch artifact rather than a finding.
- **11-30 REC 2 (radar usable-slot filter) — WITHDRAWN this week, with the number that killed it.**
  Two weeks, no adoption, and today's radar-yield read shows **610 of 762 usable slots come from the two
  stars-sorted blocks** — the filter would clean up a counter nobody acts on while the actual dropper
  problem is solved in five minutes of reading the tree (§2). Re-raise only if a dropper is ever
  enqueued.
- **11-23 REC 2 (Reddit: `gate off` or `oauth`) — CLOSED, not answered.** The lane was **retired
  2026-12-05** (`data/cache/research-recon` status now reads `RETIRED 2026-12-05`; gate read in
  `drafts/research-reddit-slots-prereg-20261203.md`; 18/18 runs void since 11-20). The fact sheet now
  carries a typed `RETIRED` line instead of a void block, which is the outcome the rec asked for by its
  cheaper branch. This ask has cost its last report line.
- **11-23 REC 1 (gate block prints the registry) — ADOPTED AND VERIFIED.** Today's fact sheet carries
  `entry-floor-a FROZEN … n can never arrive · price-side-inversion UNGRADEABLE · c200-ladder-window-1025
  REFUTED` beside the live `INSUFFICIENT_N` arm.
- **11-23 REC 3 (approval command could drop an ask) — ADOPTED 11-30 (`0af9b79c`), verified today:**
  `approvals` printed its true count (**0**) and `status` printed all 32 items with no silent cut.
- **11-16 REC 1 / 11-16 REC 2 — folded into the two rows above** (REC 1 adopted; REC 2 withdrawn).
- **11-02 REC 1 (maker vs taker on one population) — STILL NOT STARTED, 6th week.** Its taker half is
  measured (268/381 ≤ 2 ¢); the comparison has never been opened. Nothing in this week's work changes
  that, and I am not re-proposing it: it is a card, not a hypothesis I can cheaply settle.
- **10-26 / 10-27 recs (locate the <0.20 flow loss gate by gate; burst× band with wallet-clustered CIs;
  v65 paired read on the closed 11-15 window) — unchanged, not re-verified this run.** Carried rather
  than claimed: the v65 window is now **22 days closed**.
- **Audits, four weeks:** DRADIS refuted (n=62, −$0.33/leg) · lip-ledger measured CLOSE (1/137) ·
  kdreams superseded · reach-mcp superseded · polythought-go executed · sports-market-maker /
  market-lab / krypolybot dropped · parlay-mcp **dropped today** · PolyRank + oracle3 + linedrift +
  polymarket-algos **approved and still unrun**.

**The pattern, one week on: the only research that moved this week was a measurement I ran in this job
(both times read-only, both times against existing data). Everything still waiting is waiting on a
click or a run, not on an idea.**

---

## 7. Cards

- **`v2-market-population-read`** (Backlog, ~1 h, read-only) — REC 2's tracker; gate n≥100 settled V2
  legs, ~2027-01-10.
- **`research-approved-reads-execution`** (Backlog, ~6 h, read-only) — REC 1's tracker; closes when each
  of the four has a result or an explicit retire note.
- **`c200-resolution-clarification-read` — no new card, no re-open.** It is already **Done (2026-11-30)**
  and today's re-run reproduces its verdict (2.26 % vs the 2.36 % recorded). Creating a second card for
  it would repeat the mistake the card documents.
- **Not carded:** REC 3 (tracked by `fee-booking-net-ledger`, already approved/PARTIAL) and the
  `pmfees` audit (the queue item is its tracker).
- **Cards these facts touch, not by me:** `fee-booking-net-ledger` + `ladder-credit-positions-only`
  (§3 fact 5 and tuning #108 Rec 1 — both approved, neither applied) · `profit-c200-clip-cap-25` ·
  `git-backup-large-artifact-policy` (backup INCOMPLETE a 5th night, `.git` 1,019 MB over) ·
  `reddit-intel-digest` (its Reddit half is now retired; the HF/arXiv half is unaffected).

---

*Nothing on the live lane was touched: no rule, size, threshold, config or strategy changed. Writes this
run: this draft, two cards, one queue addition (`swaphunt/pmfees`), one read-only artifact
(`data/fee-rate-crosscheck-20261207.json`), and three asks raised through `scripts/recommend.py`. Read-only
probes and the discarded clarification script live in `~/.hermes/cache/scratch/`.*
