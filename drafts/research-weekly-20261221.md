# Weekly research deep-dive — 2026-12-21

http://192.168.1.10:3013/drafts/research-weekly-20261221

Fact sheet: `scripts/research-collect.py`, generated **2026-12-21T14:30:59Z (08:30 CST)** — 15 blocks,
**ok=15, no_results=0, rate_limited=0, gated_off=0, void=0**. No `SOURCE FAILED` line. Book numbers
below come from that sheet or repo files opened this run (`logs/cron/tuning-review.md` cycle #122,
`drafts/profit-recs-20261221.md`, `drafts/profit-research-20261221.md`, `drafts/band-relax-prereg-20261213.md`,
`data/approvals.json`, `data/research-asset-queue.json`, `data/edge-research-health.json`, the
12-14..12-20 audit drafts, roadmap card notes); external claims carry a URL + date.

**The week in one sentence: the only live Lane A change of the week — the v77 0.40–0.60 band relax —
failed its pre-registered stop at n=25 and a band-only revert is the top pending ask, while the
approved research reads were closed today under their own 12-14 decision rule after 20 days with zero
artifacts and the approvals queue grew to 21 pending with no clicks since 12-16.**

---

## 1. Landscape — what changed (2026-12-14 → 2026-12-21)

**Polymarket — quiet; one additive field, one maintenance window that passed, one ahead.**
`docs.polymarket.com/changelog.md` (fetched today) still ends **Dec 15**: every `/v2/positions` row
now carries a `metadata` object (`module`: `v1_ctf` or `binary`/`neg_risk`/`combo`/`directional` for
Protocol V2; `instrument.kind` = `bucket`/`void`/`threshold` on directional markets). We call that
endpoint from `src/lib/adapters/polymarket.ts` and read no metadata field — additive, inert.
The **Dec 18 15:00–16:00 UTC** window passed: book `hash` → `""` with `epoch`/`seq` added, crypto
taker delay 150→100 ms. Checked, not assumed: `scripts/record-l2.ts` (non-beta `/ws/market`) never
reads `hash` and we hold no crypto positions. **Dec 29** (maximum-only pUSD approvals) is ahead and
irrelevant to a paper book with nothing to sign. No fee, resolution or reward change.

**Kalshi — the 60→35-day lookback slide is live and measurable.** Dec 17 changelog: settled markets,
candlesticks, trades, fills and settled positions shorten from 60 to 35 days, "check
`GET /historical/cutoff`" (`docs.kalshi.com/changelog.md`, fetched today). Probed keyless today:
`GET api.elections.kalshi.com/trade-api/v2/historical/cutoff` → `market_settled_ts` **2026-10-30 =
52 days** (12-17: 10-18 = 60 d; 12-18: 58 d; 12-19: 56 d; 12-21: 52 d — ~2 d/day). At that pace it
reaches 35 d around **2026-12-29**, inside the 2027-01-17 gate of pending `rec-ac3909bc1abb` (mine).
The Dec 24 entries (409 `order_in_progress`, RFQ access, REST/FIX amendments) are **dated ahead of
today → `unverified`**. No maker-fee or incentive change.

**Literature — thin on prediction markets; one paper lands directly on our maker shadow's known gap.**
arXiv q-fin.TR (announced **2026-12-21**): **2612.29770 "The Verified Limit Order Book: Formal Proofs,
New-Zero Extraction Tax, and Asynchronous Shells for Market Simulation"** — a formally verified
(Rocq → OCaml) LOB reconstruction engine that tracks the queue position of every resting order from
order-by-order data; motivation is explicit that *"stale queue positions or incorrect cached volumes
can distort simulated fills"*; 5.58 M-message AAPL trace, bit-for-bit identical books, 0.98× the CPU
of a hand-written OCaml engine. Theory/engineering, no prediction-market data — it is a **design
constraint** on any queued fill model (ours ignores the queue; see §2 #1), not an import. Also on today's
TR feed: 2612.30973 (Kyle-Back mean-field with many insiders) and 2612.31148 (Beyond DeepLOB,
mid-price prediction) — neither on prediction markets. q-fin.PM served 3 items (2612.29469
risk-budgeted mean-variance, 2612.30728 nonstationary AI agents, 2612.30892 internal ES) — none in
scope. A quiet literature week.

**Input health — the one alarm is the regulatory lane's inert source.** `govinfo_fr_notice`: 1,722 rows
all-time, 111 in the window, **0 with |polarity| ≥ 0.3** — it can never move the aggregated delta
(`data/research-source-liveness.json`). Its repoint was approved **2026-12-14 15:46:33Z (choice b)**
and is still unapplied — day 7. `congress_gov_api` is OK (2,165 rows, 100 % opinionated).
Edge scan (`data/edge-research-health.json`, 12:28Z): github 47 (−4 filtered) / HF 11 / arxiv 4 OK,
**HN EMPTY, reddit EMPTY (host-blocked), X UNAVAILABLE (no app registered)**, new=1
(`FighterImagine/qcxzhf`, ★0, an Oracle3-named clone — drop).

---

## 2. Reusable assets — the deep version

**Radar yield, quoted as it stands** (`python3 scripts/radar-yield.py`): **106 runs, 922 usable slots
= 8.70/run**; novelty **14 leads added over 269 runs = 0.05 new leads/run** (skips: no-licence 3,864 ·
already-in-drafts 1,573 · ★0-only 1,362 · already-in-queue 947 · ★1-only 527 · ★2-only 168).
Pre-registered rule: **RULE DOES NOT FIRE** (`updated` 15 usable vs others 907). The stars-sorted
blocks supply most of the "usable" count; the updated-sorted pages in today's sheet are ★0–1 or
no-licence. (The tool's "Reddit feeds" line is legacy: the fact sheet's Reddit block is RETIRED
2026-12-05.)

| # | Asset | Licence · activity | What it is, against what we run | Verdict |
|---|---|---|---|---|
| 1 | **`ayan-goel/prediction-market-bot`** | **no licence** · ★1 · created 2025-06-17, pushed **2026-12-19** | Read the README, docs and `reports/2026-12-18/README.md`: a C++20/CMake **order-book recorder + virtual market maker + replay engine** with Python analysis (tests under `tests/`, `docs/methods.md`, `docs/references.md`). **Paper only** — the Kalshi key signs the data socket, "no exchange order client". Its own pilot is honest: **+$2.93** after modeled fees on 38 markets, one open position, "**the results do not establish an edge**"; live marks read −$14.91 because a missing exit was marked at the worst payout — reconciling to public payouts added **+$17.84**; 144 measurable fills, midpoint moved **against** the simulated maker **2.96¢** at 60 s while the fill beat the future midpoint by **3.40¢** after fees, with the caveat that the midpoint "was not necessarily an executable exit". 1,080 of 1,834 screened contracts had a positive score; none of the top three filled. **Against our stack:** our maker arm (`scripts/profit-maker-arm-read.py`) measures **reach** (767 dispatches / 262 tape-analysable / 47 sell-side reach = 17.9 %; post-12-11 cutover 33/117 = 28.2 %, 3.12 fills/day) and its docstring says it books the taker PnL — repricing needs a size-aware fill model. The donor names the missing measurement (**60 s net markout after fees**) and one hygiene rule (reconcile stale marks to public payouts). Queue model still ignored — the VMS paper above is the constraint. | **audit (enqueued today)** — ideas only, no licence |
| 2 | **`Stayfinmatch/polymarket-kalshi-arbitrage-bot-template`** | MIT · ★1 · created 12-15, pushed **12-21** | SKArbitra marketing template: 8.6 KB README of pricing links/companion repos, 45 KB avatar, builder-code attribution, pump.fun/9-chain swap utilities, `src/local_signer.mjs` (24 KB, key handling), sniper/guard daemons. Its CLOB V2 pUSD NegRisk fee math (`Σ(p_i + fee·p_i·(1−p_i))`) matches our fee law, but the "arb" it sells is the family we measured dead (0/77 complete sets at parity; NegRisk −2.20¢, §12-17 audits). | **drop** — funnel + key/execution surface; paper book never signs |
| 3 | **`CrossProductionSense/oihfvi`** | MIT · ★0 · created + pushed **2026-12-21** (hours old) | Renamed fork of `ryanfrigo/kalshi-ai-trading-bot` (CI badge still points there); README top line is a "free trading signals" `sslip.io` link, Kalshi/Railway referral buttons, `curl … install.sh`. Kalshi-only, no Polymarket lane. | **drop** — affiliate/signal funnel; nothing for our read paths |
| 4 | **`inputoutput9/prediction-market-agent-atlas`** | MIT · ★1 · created 07-23, pushed 12-21 | Weekly-rescanned directory/ranking of Kalshi & Polymarket agent repos with `skillspector` safety baselines. A directory, not an instrument; it overlaps the radar it would feed. | **drop** — directory; no measurement |
| 5 | **`predgeAI/whale-data-mcp`** | MIT · ★1 · pushed 12-21 | Thin MCP client to a paid x402 API ("bring a funded wallet key"): whale trades/smart-money signals, paid per call in USDC. No free tier, wallet key required; our whale/leaderboard data is keyless. | **drop** — paid + key required |

**Watch expiry, by rule:** `BijectiveLabs/bijective` was `watch` from 11-30 with a 12-21 expiry; last
push 2026-12-14 is docs/banner only and its reconciler question has not moved → **drop**, not re-listed.
`ccxt/ccxt` (dropped 12-07) still shows as due in 3 d in the queue's TTL line — queue bookkeeping lag,
not a re-open.

**Audits completed since the last weekly — 13, cited not re-judged** (all reports under `drafts/`):
- 12-14 `arifintahu/aapm` → **drop** · `nextBillyonair/SwingState` → **drop** (election LLM benchmark, not copyable here) · `silviuburz/polymarket-copy-trading-audit` → **watch** (frozen replication package)
- 12-15 `skraptt/oddly` → **watch** (`drafts/asset-audit-oddly-20261215.md`; Poisson-binomial tail ask)
- 12-16 `kalshi-trading-bot` → **drop** (unlicensed, 24.8k LOC; its −15 %/h RiskGuard raised the drawdown-rate prereg ask)
- 12-17 `intel-rapidapi-hub` → **drop** + matcher hard-guard ask · `polymarket-whale-arb-daemon` → **drop** (PAYWALL, private key in env) · `polyedge-extension` → **drop** (no extension source, SHA-256 verified binary)
- 12-18 `fangster/polymarket-research` → **drop** (one-fill-per-game cut simulated fills 36→28, −22.2 %) · `islandcodestudios/trading-bot` → **drop** · `yashsolanki/kalshi-bot` → **drop** (own finding: 42/42 configs lose on 1,110 BTC 5-min markets) · `orcalayer/polymarket-updown-participants` → **watch** (persistence design ask)
- 12-19 `bgdnkor/poly-edge` → **drop** + third fake-arb mode ask (61 active legs of 128 slots)
- 12-20 `cryptuon/polybot` → **drop** · `techev11/Cross-Exchange-…` → **drop** + 2 asks · `nikgemini9-lab/predictiontool` → **drop** (3 KB landing page)

**Not re-listed, with the reason:** `komako-workshop/digital-oracle` (audited 09-07; v1.2.2 pushed
12-17, adopts already carded `phase-evidence-cot`), `alsk1992/CloddsBot`, `Jon-Becker/prediction-market-analysis`
(`drafts/pma-audit.md`), `warproxxx/poly-maker` (last push 2026-07-09), `denniswon/…`-class Windows
droppers (carded 11-30, still topping "copy bot" search).

---

## 3. Our book against it

**Fact 1 — the v77 0.40–0.60 relax failed its own pre-registered stop, and the revert is band-only.**
`drafts/profit-recs-20261221.md` §B (`scripts/profit-20261221.py`, 18/18 self-checks PASS, DB
`mode=ro`): cohort = C-200, entry 0.40–0.60, opened ≥ 2026-12-13 13:06 UTC, deduped — **77 intents →
29 filled → 27 settled-filled, cost $96.56, PnL −$14.24, ROI −14.7 %, CI [−51.8, +26.0]**; the stop
(−10 % at n ≥ 25) fired at **n=25 on 12-20 19:11 UTC at −19.5 %**. Pending `rec-c9b6bdf38d7b` asks
for the one-field revert; `rec-66af948ffd79` asks that the revert path stop also clearing the 0.20
main-path floor. **Implies:** reverting removes 3.40 filled legs/day (34.2 % of post-v77 settled-filled
legs, 20.9 % of its dollars) and moves the post-v77 book from −6.2 % to −3.9 % (n=52) — a throughput
cost paid for a pre-registered rule. **Does not imply** the 0.20 floor should move (the 25-leg Kelly
cohort's loss was 100 % in px < 0.20), nor that the main (+20.7 %, n=13) vs short-TTR (−30.1 %, n=14)
split is a finding.

**Fact 2 — v78's keep basis crossed zero the same morning, and its gate is likely to fire on arrival.**
Same file §C: the 30 d all-intent outcome excess that funded `shortTtrPremiumBandFactor` 4 is
**+6.24 pp, CI [−0.32, +12.51] (n=176)** — down from +8.72 (12-14) → +7.35 (12-18) → +6.60 (12-20);
the owned filled cell is n=104, +$8.42 (+1.0 %, CI [−12.6, +14.5]), ex-top-5 −2.7 %. Post-v78 filled:
**3 raw rows (−$16.43) / 1 deduped (−$19.85)**; at 0.63 filled/day the 30-day reach is ~18.9 legs
against a floor of 30 → the **30-day reach clause likely reverts v78 on 2027-01-16 regardless of P&L**
(pending `rec-e577522420cb`, `rec-d54d3a999383`). **Implies:** the only live band increase is
underpowered to keep itself alive. **Does not imply** pre-empting the 01-16 read.

**Fact 3 — the fact sheet's lanes disagree in sign at both horizons, and the ladder is at 0 % of rung 1.**
Fact sheet (settled clock, isDemo=0, proven-unfilled excluded): 7 d blended **+$1,282.14** (n=115) =
**C-200 −$41.65** (n=70) + **STANDARD +$1,323.79** (n=45); 30 d **+$413.25** (n=462) = C-200 −$187.43
(n=211) + STANDARD +$600.68 (n=251), with top-3 legs **$620.04** → **ex-top-3 −$206.79**. The 12-19
daily report (`STANDARD +$1,519.37`) is one July market (Vancouver, fillStatus NULL). Ladder gate
(tuning #122) **−$30.60 vs $1,750 positions-only, streak 0/7**. **Implies:** quote lane and ex-top-3
or the weekly sentence inverts. **Does not imply** decay: lifetime C-200 **n=2,549 / +$2,795.60 /
+11.9 % on $23,506**, STANDARD **n=10,287 / +$9,784.84 / +8.3 % on $118,304**; all-time 12,836 /
+$12,580.44.

**Fact 4 — capacity is not the constraint; flow is.** Open **268 legs / $2,875.90**; C-200 **3 legs /
$12.22 = 0.3 %** of the **$3,549.49** realised-basis cap ($1,000 + 50 % × ($6,998.99 NW − $1,900
principal)); STANDARD **265 legs = 20.4 %** of its 1,300-leg cap. **Implies:** the band revert's
~3.4 filled legs/day cost is the real price, not risk. **Does not imply** the rails are mis-sized —
the cap omits open MTM by design.

**Fact 5 — the decision surface, not the hypothesis surface, is the bottleneck.** Since the last
weekly: **19 approvals, 0 declines** (14 on 12-14 15:46Z, 2 on 12-15 21:39Z, 3 on 12-16 19:37Z), then
**no clicks for 4.6 days**; pending asks stood at 19 this morning, **20** after the profit review's
revert ask and **21** after this report's (plus 2 kanban-origin approvals).
The four approved research reads from 12-01 produced **0 artifacts in 20 days**: `polyrank/PolyRank-MCP`
and `oracle3` were expired by decay; `linedrift` and `polymarket-algos` were **closed today** under
my own 12-14 decision rule; the V2 population read remains gated (9 settled V2 legs vs n ≥ 100,
card `v2-market-population-read`). **Implies:** the pattern of bulk-approving read-only reads has
been retired by its own test (§6). **Does not imply** the approvals were wrong — the 12-14 sweep's
6-item Lane A bundle shipped as **v78 on 12-17 07:08 CT (`2bd03ecb`)**, verified diff: one rule field
(`shortTtrPremiumBandFactor` 2→4) plus ladder positions-only, fill-aware λ̂ refit and the page-budget
condition.

**Pre-registered reads block:** entry-floor prereg still prints **INSUFFICIENT_N** (gate 2026-10-24
= 58 d, gate A n=32/60, ROI −0.5173) beside a registry that has had it **FROZEN** since 2026-10-17
(population stopped moving; hand-read −0.5518 at n=31); `price-side-inversion UNGRADEABLE`;
`c200-ladder-window-1025 REFUTED`. The approved close of that prereg is unapplied.

---

## 4. Recommendations (1)

``` 
REC 1 — Close the 0.40–0.60 filled sizing gate as UNREACHABLE if the band-only revert lands
  Hypothesis:   the only population that can feed card c200-40-60-filled-sizing-prereg is C-200
                admissions in 0.40–0.60; a RuleSet restoring c200SkipBandRange = "0.4-0.6" blocks new
                admissions, so the re-based n>=345 gate (approved 12-16) can never be met and the
                card would repeat entry-floor-a FROZEN (population stopped before its gate date).
  Measurement:  read-only SQL at day 14 after the reverting RuleSet's created_at: count C-200 deduped
                legs with entryPrice in [0.40, 0.60) opened after it. Baseline today: post-v77 cohort
                77 intents / 29 filled / 27 settled-filled over 7.93 d (9.71 intents/d), stop −19.5 %
                at n=25 and −14.7 % at n=27; all-history filled cell n=104, +2.3 %, CI [−19.4, +25.3].
  Decision rule: if a RuleSet restoring c200SkipBandRange="0.4-0.6" exists and <=2 new C-200 0.40–0.60
                legs were opened in the 14 days after its created_at, close c200-40-60-filled-sizing-prereg
                and apr-rec-fdbfbedff681 as UNREACHABLE and record the 104-leg cell as the final read;
                else leave the gate live.
  Cost:         ~10 min one day-14 count, read-only, zero risk.
  Reversibility: reopen the card and delete the closure note; no rule, code or DB write.
```

Raised as **`rec-882acfc0d224`** (Lane R) · touches card **`c200-40-60-filled-sizing-prereg`** ·
pending `rec-82935fa2ee43` (the choice-null n≥345 rebase) · `drafts/band-relax-prereg-20261213.md`.

**Deliberately not proposed, with the number that closed each:** re-raising the v77 revert (already
pending `rec-c9b6bdf38d7b`; and `rec-66af948ffd79` for the band-only path) · a v78 rescue (its own
2027-01-16 read exists; `rec-e577522420cb` / `rec-d54d3a999383` already ask to fix the bar) · a
sub-0.20 short-TTR clip (t = −0.86 on 14 d n=36 vs the pre-registered |t| ≥ 1.5 bar) · an esports
inflow gate (watch item closed today by its own pricing: blocks 50 filled legs worth +$41.36, 0/20
seeds improve) · a maker markout read as a new ask (the convention belongs to existing card
`ml-u1-conditional-fill-model`; the donor repo goes to the audit queue) · re-opening copy-wallet
selection (four nulls), Kalshi copy-routing (retired), or the Kalshi LIP / clarification reads
(measured closed).

---

## 5. Asset audits awaiting your approval — and decisions since the last weekly

**Asset queue: `approvals` → 0 pending.** `status`: 39 items · audited 26 · expired 12 · **pending 1**
(`ayan-goel/prediction-market-bot`, enqueued today) · 0 auditing · stale 0 · TTL due in 7 d:
`ccxt/ccxt` in 3 d (already dropped 12-07). **No audit outcome is awaiting your call.**

**Decisions log since the last weekly (2026-12-14 08:40 CST → today).** **19 approvals, 0 declines**
(`data/approvals.json`, re-synced by `approvals-intake.py` after today's raise: pending **23** =
21 asks + 2 kanban-origin, approved 182, declined 1; `recommend.py --list` reconciles 21 pending asks).
- **12-14 15:46Z — 14 asks approved in a 17 ms sweep** (6 Lane A, 8 Lane R/B), plus option picks
  `govinfo_fr_notice` → **(b) repoint** (15:46:33Z) and the page-budget condition → **(b)**
  (15:46:55Z). **What followed:** the 12-15 21:39Z confirm/void ask was approved; on **12-16 19:37:00Z**
  you picked (a) "VOID OR APPLY the 6 Lane A items", which shipped as **RuleSet v78 on 12-17 07:08 CT
  (`2bd03ecb`)** — `shortTtrPremiumBandFactor` 2→4, ladder positions-only, fill-aware λ̂ refit, the
  page-budget condition — and re-enabled Kalshi copy-routing (sibling `c27c1b75`). **Not shipped:**
  the `govinfo` repoint (still INERT, day 7), the Phase 1 spread-floor gate (`rec-04115cb4435b`,
  approved, unapplied), the STANDARD reachable-basis read, the outcome-basis re-read, the
  `c200-printthrough` retention pick, the fee-net read path (PARTIAL).
- **12-16 19:37:09Z — two approvals landed with `choice: null` nine seconds after your click**
  (`apr-rec-afc0db64dd60`, `apr-rec-fdbfbedff681`); the confirm-or-void ask is `rec-82935fa2ee43`
  below. **12-17..12-21: no clicks.**
- **12-21 (this run, Lane B/R instrument work, no rule touched):** closed `jman563412/linedrift` and
  `govinterset-dotcom/polymarket-algos` as `closed-no-result` under the approved 12-14 REC 1 decision
  rule; enqueued `ayan-goel/prediction-market-bot` for audit.

**Pending on `http://192.168.1.10:3013/approvals` — 21 asks** (ranked by expected value; none is an
asset-audit outcome, so each is an approval-inbox item, not a repo verdict):
1. **`rec-c9b6bdf38d7b` (A)** — execute the **v77 0.4–0.6 relax revert, band only**: stop fired at
   n=25 (−19.5 %), n=27 −14.7 %; ~0.2 h. [`drafts/band-relax-prereg-20261213.md`]
2. **`rec-66af948ffd79` (A)** — make the revert path **band-only** first (`--revert` also clears the
   0.20 floor); ~0.2 h. [mechanics for #1]
3. **`rec-82935fa2ee43` (A)** — confirm or void the two 19:37:09Z `choice:null` approvals (one voids
   the STANDARD-union ask, one re-bases the 0.40–0.60 gate to n≥345); ~0.1 h. [`data/approvals.json`]
4. **`rec-124f41454207` (A)** — fill-aware seed for C-200 admission caps (6 of 10 open rows are
   proven-unfilled); latent, changes admission only when a cap binds; ~0.5 h. [`score-trades.ts`]
5. **`rec-b03a65d83d4e` (A)** — adopt the 15 %/hour **drawdown-rate trip** prereg only (dies if <10
   fires in our own history); ~0.1 h. [`drafts/dd-rate-trip-prereg-20261216.md`]
6. **`rec-e577522420cb` (R)** — fix the **v78 exit test** before 2027-01-16 (100-leg bar 97 d out;
   30-day reach is a 42 % coin flip; today's basis +6.24 pp CI [−0.32,+12.51]); pre-reg edit, ~0.25 h.
7. **`rec-d54d3a999383` (R)** — pin the v78 100-leg bar to **RAW** rows (3 raw vs 1 deduped; bar lands
   2027-03-23 vs 2027-10-01); ~0.2 h.
8. **`rec-6d8f14a29276` (R)** — drop the v77 throughput arm (5/day trigger above its own 3.9/day
   rate); moot if #1 reverts; ~0.1 h.
9. **`rec-ac3909bc1abb` (R, mine)** — Kalshi 35-day lookback re-probe; cutoff today **52 d (10-30)**,
   reached 60→52 in 4 days; gate 2027-01-17; ~10 min. [`drafts/research-kalshi-lookback-prereg-20261217.md`]
10. **`rec-dd647cd06d79` (R)** — **keep or retire** the odds-gap sports shadow lane (only read n=41
    INCONCLUSIVE, MLB out to March); pick (a) keep or (b) retire; ~0.1 h. [`data/odds-gaps-scorecard.json`]
11. **`rec-882acfc0d224` (R, mine, today)** — close the 0.40–0.60 filled gate as unreachable if the
    revert lands; day-14 read-only count; ~10 min. [§4 REC 1]
12. **`rec-167cbaf17ea9` (R)** — recompute the rewards pilot's 27 markets under 0xalmach's scoring
    rule to test the 0.70× assumption; ~1 h read-only. [`drafts/asset-audit-almach-20261211.md`]
13. **`rec-41a8d0d540df` (R)** — 'Other'-bucket guard in cross-venue matching + test; ~0.5 h, no live
    consumer (Phase C dormant). [`drafts/asset-audit-techev11-cross-exchange-arb-20261220.md`]
14. **`rec-42940a9c8233` (R)** — stream-health staleness helper + test; ~0.5 h, no live consumer.
15. **`rec-aa03ea541194` (R)** — Poisson-binomial tail + complete-history gate for Phase D; ~0.5 h.
    [`drafts/asset-audit-oddly-20261215.md`]
16. **`rec-939951b3e320` (R)** — persistence design + wallet-type taxonomy for wallet reads; ~1 h.
    [`drafts/asset-audit-polymarket-updown-participants-20261218.md`]
17. **`rec-e1d9fde156e5` (R)** — third fake-arb failure mode (unfilled option slots) in the rule and
    scanner test; ~0.5 h. [`drafts/asset-audit-bgdnkor-poly-edge-20261219.md`]
18. **`rec-d2bcbf2dffc8` (R)** — 8-guard pair-matching taxonomy + conjunction guard; ~1 h.
    [`drafts/asset-audit-intel-rapidapi-hub-20261217.md`]
19. **`rec-98929c4cffa8` (R)** — structured-signature matcher design for cross-venue pairing; ~1 h.
    [`drafts/asset-audit-crossarb-20261213.md`]
20. **`rec-7a7dbbbe44f1` (B)** — placeholder-shaped API key prints UNAVAILABLE (measure first); ~0.5 h.
21. **`rec-073c0c5620cb` (B)** — tighten radar seed gate (>80 % .html/.png bytes; bot message-shuffles);
    ~0.5 h. [`drafts/asset-audit-krypolybot-20261125.md`]

Also pending in the store, from other producers (not this job): `apr-t_7d02a68b` (ColdMemory memory
provider) and `apr-t_3e48b04e` (Spellwarden local skill/config scanner), both requested 07:46 today.
Items 13–19 are the eight read-only matcher/measurement conventions from the 12-13..12-20 audits —
cheap and none touches the live lane; deferred, not dropped.

---

## 6. Retro — the last four weeks

- **12-14 REC 1 — execute or retire the approved research reads → CLOSED TODAY, REFUTED AS A PATTERN.**
  Approved 12-14 15:46Z; **0 of 5 reads produced an artifact in 20 days** (7 since approval). PolyRank
  and oracle3 expired by decay; `linedrift` and `polymarket-algos` closed `closed-no-result` today;
  the V2 read is still gated (9 settled V2 legs vs n ≥ 100). The rule it was given fired exactly as
  written: nothing ran by 12-21 → close and stop asking.
- **12-14 REC 2 — pre-register the 0.40–0.60 filled sizing gate → SUPERSEDED BY ITS OWN BAND'S STOP.**
  Approved 12-14 and carded; re-based n≥150 → **n≥345 or drop** on 12-16 (pending #3 above). Today the
  band's relax failed at **n=27, −14.7 %** and the revert is pending; closure is pre-registered as
  REC 1 today. All-history filled cell n=104, +2.3 %, CI [−19.4, +25.3].
- **12-14 REC 3 — reconcile the 0.60–0.80 population definitions → DONE 2026-12-14 20:00.** The three
  quoted numbers were one population on three unstated axes: 453 = today's 458 less 5 resolved since
  12-13; 347 = the outcome-labelled subset (76.3 % coverage, 108 unlabelled); 593 = short-TTR × all
  fill classes. No residual; adopted.
- **12-13 REC 1 (daily) — pre-register the v77 relax exit test → ADOPTED, THEN FIRED AND PASSED.**
  Registered (approved 12-14 15:46Z); the cohort stop fired at n=25 (−19.5 %) on 12-20 19:11 UTC and
  reads −14.7 % at n=27. The throughput arm is ambiguous (pending `rec-6d8f14a29276`). The test did
  its job: it caught a −1.56 % priced band in 7.9 days.
- **12-07 REC 1 / REC 2 / REC 3 — folded:** the reads closed today (above); the V2 population read is
  unrun and gated; the fee-net read path is still **PARTIAL** (approved 12-07, `FEE_NET_LEDGER` default
  OFF, no consumer — 8th week).
- **11-30 REC 1 clarifications → closed answered** (2.26 % vs 10 % gate); **11-30 REC 2 radar filter
  → withdrawn**; **11-23 REC 1/3 → adopted** (registry block prints FROZEN/UNGRADEABLE/REFUTED;
  approval command no longer cuts the list); **11-23 REC 2 Reddit → closed by retirement 12-05**.
- **11-02 REC 1 — maker vs taker on one population → STILL NOT STARTED, 8th week.** Successor: Phase 1
  wide-book maker (approved 12-06) with a spread-floor gate (approved 12-14, unapplied). Not re-proposed.
- **Audits, four weeks:** 13 completed this week, all **drop** or **watch** (no adopt-now); the
  transferable asks are #12–#19 above. Earlier: DRADIS refuted, lip-ledger closed (1/137), kdreams /
  reach-mcp superseded, polythought-go executed, sports-market-maker / market-lab / krypolybot /
  parlay-mcp / ccxt dropped, pmfees watch→drop, kel-reid math extracted.

**The pattern, three weeks running: the queue's bottleneck is execution and clicks, not ideas. This
week produced one substantive new measurement — the v77 stop firing — and it came from the profit
review, not from research; this job's contribution was closing the reads its own rule said to close
and pre-registering one closure so the next unfillable gate does not sit open for weeks.**

---

## 7. Cards

- **No new card.** REC 1 uses existing **`c200-40-60-filled-sizing-prereg`** (Backlog); the markout
  idea from `ayan-goel/prediction-market-bot` belongs to existing **`ml-u1-conditional-fill-model`**
  (In Progress — "conditional maker-fill model + adverse-selection markout") and the queue item is the
  asset's tracker. `v2-market-population-read` and `research-approved-reads-execution` are unchanged
  (the latter's four reads are now closed; the V2 gate stays).
- **Cards these facts touch, not by me:** `fee-booking-net-ledger` (PARTIAL, read path unwired) ·
  `git-backup-large-artifact-policy` (`.git` 4,206 MiB, 18th consecutive INCOMPLETE backup) ·
  `l2-retention-cron` (13.31 GiB over) · `ml-u1-conditional-fill-model` (markout convention) ·
  `phase1` spread-floor gate (approved, unapplied).

---

*Nothing on the live lane was touched: no rule, size, threshold, config or strategy changed. Writes
this run: this draft, two asset-queue result records (both `closed-no-result`), one asset-queue
addition (`ayan-goel/prediction-market-bot`), one Lane R ask via `scripts/recommend.py`
(`rec-882acfc0d224`). Read-only probes live in `~/.hermes/cache/scratch/`. External sources:
`docs.polymarket.com/changelog.md`, `docs.kalshi.com/changelog.md`,
`api.elections.kalshi.com/trade-api/v2/historical/cutoff`, `rss.arxiv.org/rss/q-fin.TR|PM`,
`arxiv.org/abs/2612.29770`, GitHub API, `data/edge-research-health.json`.*
