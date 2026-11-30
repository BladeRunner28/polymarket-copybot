# Weekly research deep-dive — 2026-11-30

Fact sheet: `scripts/research-collect.py`, generated **2026-11-30T14:30:10Z (08:30 CST)** — **18 blocks:
ok=15, `no_results`=0, `rate_limited`=0, `gated_off`=0, `void`=3**. The three voids are the same three
Reddit Atom feeds, now **313.2 / 313.2 / 337.2 h stale** behind HTTP 404 — 8th consecutive blocked day,
not a quiet one. Book numbers below come from that sheet or from repo files I opened this run
(`logs/cron/tuning-review.md` cycle #101, `data/roadmap.json`, `data/research-asset-queue.json`,
`scripts/record-l2.ts`); external claims carry a URL + date. Writes this run: this draft, two cards,
one queue addition, and one **Lane B instrument repair** (§1, last bullet).

---

## 1. Landscape — what changed

**Polymarket, 2026-11-30 — CLOB WebSocket v2 gets a 24-hour connection lifetime** (docs.polymarket.com/changelog.md,
read today). Applies to `wss://ws-subscriptions-clob.polymarket.com/beta/ws/market` and `/beta/ws/user`: the
server closes any connection at the 24-hour mark and asks clients to keep more than one open and stagger them.
**Against our stack:** `scripts/record-l2.ts` subscribes to the **non-beta** path `/ws/market` with one socket
per market and a 10 s `PING`; the recorder process has been up since **2026-09-26** and is writing as of 08:37
today (`ps` pid 56478, newest `data/l2/*.jsonl` 08:37) — **≈65 days on one connection set, so the cap does not
reach our path today**. If it ever reaches the stable path, note the shape of our risk: sockets are opened in
one burst per universe refresh, so a 24 h cap plus our flat 30 s retry would produce *one synchronized 30 s
blind window across the whole universe per day* — not a gradual one. No proposal (the precondition is a beta-path
change, and the reconnect already exists); recorded so the next run does not re-derive it.

**Polymarket, 2026-11-25 — `GET /market-clarifications`, keyless, and it is busy.** "Returns published
clarifications, the notes that resolve ambiguity in how a market settles", filterable by `market_id`
(repeatable), `event_id`, `question_id`, `tx_hash` (`docs.polymarket.com/api-reference/markets/list-market-clarifications.md`,
read today). **I measured the surface rather than quoting the doc** (gamma host, today 08:4x):
**1,200 clarification events between 2026-10-28 and 2026-11-30** on **1,054 distinct markets**, of which
**931 carry `clearBook: true`**; content is operational — a rescheduled Rayo Vallecano–Athletic fixture, and
boilerplate like "rules have been updated for clarity … the market may remain open for up to seven (7) calendar
days … in anticipation of a correction by the Resolution Source". Median payload 300–900 chars, `state` always
`success`. **Against our stack:** `grep -rn clarification src/ scripts/` returns **nothing** — our resolution
read is the archived CLOB winner plus gamma, so a market whose settlement rule changed *after* we copied into
it is indistinguishable from one that was never ambiguous. This is a genuine hole in what we measure, not a
hypothesis about price (§4 REC 1).

**Polymarket, data-api v1 is retired.** `https://data-api.polymarket.com/market-clarifications?market_id=…` answers
`{"error":"Data API v1 has been retired","migration":"…/v2/"}`. Our adapter still carries the non-v2 fallback
branch (`src/lib/adapters/polymarket.ts:349`); if the v2 flag ever flips off, the read dies loudly at the venue
rather than silently. Worth a one-line check that the flag is pinned — not a proposal, a note.

**Polymarket, 2026-11-16 — PolyBolt price subscriptions require an explicit provider and a Chainlink API key
from 2026-11-30 00:00 UTC.** We do not subscribe to PolyBolt price feeds, so this is a non-event for us; named
only so it is not re-raised.

**Kalshi — quiet on every surface we read.** The changelog's entries after 2026-11-19 are all **Margin-exchange**
(perps/equities): decimal order entry for the original 58 equities markets (2026-11-27), `sort_by=event_ticker`
on `/portfolio/positions` and corporate-action payment history (2026-11-26). One entry is dated **2026-12-03**,
ahead of today → `unverified`. Nothing on the keyless Predictions readers we use. The fact sheet's close-window
snapshot (200 markets closing within 48 h) reads **2,717 volume/OI on 8 of 200 nonzero rows**, and every nonzero
row is a Counter-Strike map/winner market resolving 12-02 — the pitfall case from the skill: headline volume that
our funnel could not reach at any price.

**Literature — q-fin.TR answered with two items** (`rss.arxiv.org/rss/q-fin.TR`, 2026-11-30). *Trading Before a
Committed Rebalance* (arXiv:2611.25762): a Bayesian quantity game where disclosure of a committed portfolio
adjustment changes both institutional cost and the inventory others supply; its most transferable line is a
caution, "equal forecast accuracy need not imply equal execution value". **Adjacent, not a copy-trading result**
— our mechanic is trading *after* an observed flow, not before a disclosed one — so it is context, marked
`unverified` as a claim about our lane. *RoleCast* (arXiv:2611.37390, ICAIF 2026 workshop) simulates investor
archetypes from 13F disclosures; US equities, sparse reward per disclosed decision. Drop for us.

---

## 2. Reusable assets — the deep version

**Radar yield, quoted as it stands** (`python3 scripts/radar-yield.py`): **79 runs**, **667 usable slots =
8.44/run**, and **11 leads added over 185 runs = 0.06 new leads/run** (skips: no-licence 2,579 ·
already-in-drafts 1,118 · ★0-only 945 · already-in-queue 627). Pre-registered rule: **RULE DOES NOT FIRE**
(`updated` blocks 11 usable vs 656 for the stars blocks) → `GH_QUERIES` stays untouched. Today's evidence for
*why* the usable number flatters: all five "newest Polymarket tooling" slots are ★0, four unlicensed.

| # | Asset | Licence · push | What it is, against what we run | Verdict |
|---|---|---|---|---|
| 1 | **`BijectiveLabs/bijective`** (dev) | Apache-2.0 · ★11 · pushed 2026-11-29 | Read end to end today. `crates/adapters/polymarket/` is a real Rust venue adapter: typed book frames at fixed-point scale, a **measured** ordering note ("the live stream sends both sides ascending from the far end, measured 2026-11-15"), `evidence.rs` reconciling venue orders/trades/positions against the order hashes the client signed and **refusing** a row it cannot judge with the failing field ("never dropped"), `MAX_PAGES = 50` refusal instead of a partial read, and `filter_amount=0` on `/v2/positions` to defeat a 0.1-share default floor. Against our stack: our recorder is TS and stores levels in a price-keyed map (no ordering assumption, so that quirk does not bite us); our evidence story is the intent-link/fill-stamp class that has gone unbooked for 27 windows. **What it does not do:** our funnel, journaling, or sizing. | **audit** (enqueued today) |
| 2 | **`parrish53/polymarket-mev-bot`** ★275 + **`interrupt53042/polymarket-clob-copy-trading-mev-bot`** ★183 | "MIT" · pushed 2026-11-30 | **Read the whole tree: it is a Windows dropper.** LICENSE + README + `assets/ui-banner.svg` + `config/settings.json` + `guides/install.md` + one **508-byte** `src/bot_runner.ts` that is a `StrategyConfig` interface carrying `priorityFeeMicroLamports` — a **Solana** field, on a venue that settles on Polygon. The only call to action is an off-GitHub binary: `labycare.com/assets-cdn.php?slug=polymarket-mev-bot` ("Setup & Download Portal, v3.7.5 x64"). Bought stars, MEV vocabulary borrowed from Solana. | **drop — never run** (carded) |
| 3 | **`JackMcKenna38/Sports-Contracts-Market-Making-Engine`** | no-licence · ★18 · pushed 2026-11-17 | Real structure for once — OCaml `dune` binary, CI + nightly workflows, `docs/DESIGN.md`, docker-compose — described as a sports-contract market-making engine used on Polymarket 2024–2026. But **no licence** (unusable as a dependency) and market-making is not our lane; the only idea worth a sentence (inventory/binstats statistics over sports contracts) does not survive a licence gate we cannot pass. | **drop** |
| 4 | **`ccxt/ccxt`** — prediction namespace | MIT · ★45,041 · pushed 2026-11-30 | Audited 2026-11-23 → **watch** (`drafts/ccxt-reaudit-20261123.md`). Nothing new to test this week: still the same `prediction/` namespace over CLOB + data-api, still actively pushed. No adoption trigger exists while our read path is narrow and healthy, and it would become a dependency of that path. | **watch (audit verdict stands)** |
| 5 | **`Ong-pogs/awesome-prediction-market-apis`** | CC0-1.0 · ★4 · pushed 2026-11-30 | A curated index (cross-venue APIs, historical order-book/tick data, venue SDKs, MCP servers, research). Read its section list: everything we already read is on it (gamma/data-api, ccxt, pmxt). Its only use is as a lookup when hunting one specific surface. | **watch** |

**Not re-listed, with the reason:** `mbordash/DRADIS` (AGPL + private key, refuted 10-15 — its one idea is a
pre-registered replay already), `pmxt-dev/pmxt` (hosted SaaS, dropped 11-23), `sports-market-maker` (audited and
dropped 11-23), `market-lab` / `krypolybot` / `last30days-skill` (dropped 11-24/25/26), `dennisyang1986/polymarket-proxy`
(★164 MIT, "live trading when the official site is unavailable" — wants a deposit address; nothing we can run).
**Why #2 matters beyond the repo itself:** the two highest-starred "Polymarket copy-trading bot" repos created
this month are droppers, and the radar's usable rule (licence ≠ none, ★ ≥ 5, push ≤ 90 d) would have counted
*both* as usable. That is the 11-16 REC 2 filter's case, now with a name and a number (§4 REC 2).

---

## 3. Our book against it

**Fact 1 — the blended 7-day number is the one thing this week that is definitely not the flow: the two lanes
have opposite signs at *both* horizons.** Fact sheet, settled clock, isDemo=0: **7 d C-200 n=195 +$70.74** vs
**STANDARD n=68 −$228.19** (blended −$157.45, n=263); **30 d C-200 n=618 −$111.28** vs **STANDARD n=300
+$384.56** (blended +$273.28, n=918). **Implies:** any sentence of the form "the bot made/lost X this week" is
false in one lane or the other; the ladder's own read is C-200-only and I quote it that way below. **Does not
imply** either lane has an edge at 7 d — n=68 on STANDARD is a sample, not a verdict (the skill's own rule:
check n before the sign).

**Fact 2 — the ladder gate's positive print is now four days old and it is still arithmetic.** Tuning #101:
settled rolling-7 d gate **$150.24 vs $1,750 = 8.6 %**, streak **0/7**, T+0 **$110.74**, forward **12-01
$228.11 (13.0 %)**. Seven days ago the same gate read **−$393.31 (−22.5 %)** (11-23 weekly, cycle #94). The
swing is the window rolling, not a change in the lane's per-leg economics — **30 d ex-bulk-close is $0.03/leg
(n=814)** while lifetime is **+15.8 % ROI on $34,261 cost (n=3,179)**. **Implies:** the ladder is running at
about a tenth of its Phase-1 bar and the advance rule (settled 7 d SUM ≥ target × 7) is not close at any visible
forward path. **Does not imply** the design failed — this is the same regime read the tuning file has carried
for three weeks, and the gate cannot be read as recovery while 12-02…12-06 are unknown.

**Fact 3 — the fill-class split is finally clean in every *current* window, and still dirty in the lifetime
quote.** Fact sheet/tuning: trailing 7 d **`filled` 50 / +$70.74 · `unfilled` 146 / $0.00 · `NULL` 0** — **ninth
consecutive zero-unstamped week**. Lifetime: **`NULL` 2,047 / +$3,789.18** of the **+$5,416.63**, `filled` 359 /
**−$669.62**, `unfilled` 773 / +$2,297.07. **Implies:** every number I can quote about the *current* lane is
venue-confirmed, so the fill-scoreboard caveat now applies only to the lifetime ROI headline (70 % of it sits on
unstamped legs). **Does not imply** the `filled` class is healthy — its lifetime sign is negative and the
realized-by-fill-status EOD line is still absent (27th window, tuning's card).

**Fact 4 — the label series keeps its era gradient, and that gradient is already doctrine, not news.**
ML-1 labels **13,397 (+116)**, **50.9 % good**; per-era **pre-kelly-v1-48 n=3,770 (59.7 %) · kelly-window-v49-57
n=844 (46.3 %) · exposure-v58plus n=1,668 (32.5 %)**. **Implies:** any pooled model-selection read across eras
would average a 59.7 % population with a 32.5 % one, which is exactly why `eraOf()` splits and a ban on random
folds are enforced in the export helper (`ml1a-skip-set-labeling-probe` card, measured 2026-09-20). **Does not
imply** the live policy got worse by 27 points — the eras differ in market mix *and* in policy, so the gap is a
reason to stratify, not a decay estimate. I am not proposing a decomposition of this: it is carded, measured, and
the stratification it implies is already in force. Saying so is the point.

**Fact 5 — the exposure rail is not binding anywhere, and the clip tier still has no licence to move.** Open
**362 legs / $4,178.96**: C-200 **9 legs / $295.79 = 8.0 %** of the **$3,708.31** rail (which itself omits the
open-MTM term the scorer adds), STANDARD **353 = 27.2 %** of the 1,300-leg cap. Clip cohort (size ≥ $90,
`filled`, settled, lifetime) **n=23, mean −$35.21/leg, |t| = 0.93** against the pre-registered **n ≥ 25 AND
|t| ≥ 1.5** bar. **Implies:** the binding constraint on C-200 is admission quality and clip sizing, not capacity —
and neither the clip cap nor the bands may be touched on this sample. **Does not imply** the rail formula is
wrong; it is simply 12× larger than the book.

---

## 4. Recommendations (2)

Two, not four. The week's venue news produced **one** genuinely new surface (§1, clarifications) and the radar
produced **one** instrument repair with a body count (§2 #2). Manufacturing two more to fill the cap is how the
10-26/10-27 backlog of unstarted recs happened.

```
REC 1 — Price the venue's market clarifications against settled C-200 legs (resolution risk, not entry risk)
  Hypothesis:   Polymarket publishes ~37 settlement clarifications/day (1,200 events / 32 d on 1,054 markets,
                931 with clearBook=true, measured today), and our stack reads none of them, so a C-200 leg on a
                market whose settlement rule was clarified AFTER our entry is indistinguishable in our books
                from one that was never ambiguous — the one resolution-risk channel we do not measure.
  Measurement:  read-only replay, ~2 h. Map our marketId -> MarketSnapshot.conditionId -> gamma market.id
                (PaperTrade carries no conditionId/tokenId today, which is why the naive join returns 0/814 —
                that is a key-mapping result, not an overlap result). For each C-200 leg settled in the last
                90 d, GET /market-clarifications?market_id=<id> (repeatable param), keep notes with
                createdAt > that leg's openedAt, and report: (a) share of legs carrying a post-entry
                clarification, (b) mean/median realized PnL of that cohort vs the rest, (c) the same split
                inside the <0.20 band where resolution surprises concentrate, per era (v49 / v58+).
                Artifact: data/clarification-read-YYYYMMDD.json. Expected n: 608 C-200 markets in 30 d,
                ~1,800 in 90 d against ~1,050 clarified markets/32 d.
  Decision rule: if >=10 % of joined settled legs (n >= 100) carry a post-entry clarification AND that cohort's
                mean realized PnL differs from the rest by more than 1 SE, propose a clarification-aware
                admission/exit read (Lane A, separate approval); else record clarifications as not predictive
                of our losses, keep the loader as a monitoring line, and close the question.
  Cost:         ~2 h, read-only; keyless endpoint, no new dependency, no lane path touched.
  Reversibility: delete data/clarification-read-*.json and the loader script; nothing reads them.
```
Touches `scripts/` only · card **`c200-resolution-clarification-read`** (added today, Backlog).

```
REC 2 — Stop counting droppers as "usable": post-filter the radar's usable slot on commit shape and tree (11-16 REC 2, 3rd week)
  Hypothesis:   the radar's usable rule (licence != none AND ★ >= 5 AND push <= 90 d) counts a repo whose entire
                tree is README + config + one 508-byte interface stub as usable, so the yield line (8.44/run)
                measures licence paperwork rather than reusable code. Evidence today: parrish53/polymarket-mev-bot
                (★275, "MIT", pushed today, tree = 6 files incl. an off-GitHub .exe portal) and
                interrupt53042/polymarket-clob-copy-trading-mev-bot (★183) both satisfy every clause.
  Measurement:  post-filter in scripts/research-collect.py's GitHub block ONLY (query untouched — the
                pre-registered yield rule forbids touching GH_QUERIES): drop a slot when (a) every one of its
                last 20 commits is `Auto commit`-class automation, or (b) it tracks a binary blob > 1 MB
                outside a release, or (c) its tree is < 100 files with no tests and no source dir. Print
                filtered-beside-raw. Expected ~5 slots/run over 14 runs.
  Decision rule: if over 14 runs the filter removes >= 14 slots (>= 1/run) AND a monthly hand-sample of the
                removed set finds 0 repos we would have enqueued, keep it and quote both numbers; if it removes
                < 1/run, or drops a repo we subsequently enqueue, revert the predicate.
  Cost:         ~45 min, read-only; no query change, no queue change, nothing on the live path.
  Reversibility: delete the predicate; the raw block text is unchanged underneath.
```
Touches `scripts/research-collect.py` (GitHub block) · tracked by card **`asset-queue-decay-and-atlas-diff`** —
not a new card.

**Deliberately not proposed, with the number that closed each:** the WS 24 h cap (recorder is on the non-beta path,
65 d uptime — §1) · `filter_amount=0` dust floor (**probed and refuted today**: 3 tracked wallets, open rows
386 / 128 / 792 with and without the flag, **0 delta**) · the ML-1 per-era gradient (§3 fact 4, carded and
stratified) · the clip tier / bands (§3 fact 5, |t|=0.93 < 1.5, n=23 < 25) · the C-200 30 d decay and the gate
(tuning #101 Rec 1–5 own them) · the Reddit lane (an ask, §5) · fee booking, git ceiling, TTR floor (tuning's,
approved-and-carried).

---

## 5. Asset audits — awaiting your approval

**8 pending — all 8 listed, and the two that used to be invisible are marked.** `asset-queue.py approvals`
defaulted to `--limit 5` (header printed the true count) and `status` cut at 6 with no marker, so this list was
**5 of 8** an hour ago. I fixed both (Lane B, commit `0af9b79c`): default now prints every pending item and a
capped run says `(showing N of M)`. Verified: both commands name 8/8. Ranked by expected value; my read in
brackets.

1. **`polyrank/PolyRank-MCP`** · watch · audited 2026-11-16 · `drafts/asset-audit-polyrank-mcp-20261116.md` · MIT · **pending 14 d — the one live ask, and the one truncation hid first.**
   Rec: one keyless Spearman cross-check of our shrunk-arm wallet ordering vs Polyrank's free-tier rank, as a footnote. Rule: *ρ ≥ 0.5 with market-clustered bootstrap 95 % CI excluding 0 ⇒ keep as corroboration; ρ < 0.5 or CI straddles 0 ⇒ "no external agreement", drop.* ~1–2 h read-only. **[approve]** → `approve polyrank/PolyRank-MCP`
2. **`YichengYang-Ethan/oracle3-prediction-market-agent`** · watch · audited 2026-11-13 · `drafts/oracle3-reaudit-20261113.md` · **pending 17 d.**
   Rec: isotonic-price arm beside raw price on the frozen 2026-08-21 ML-1 boundary, artifact only. Rule: *isotonic beats raw by ≥ 0.002 Brier ⇒ propose restating BAR; else record raw price as defended.* ~1 h read-only. **[approve]** → `approve YichengYang-Ethan/oracle3-prediction-market-agent`
3. **`jman563412/linedrift`** · watch · audited 2026-11-24 · `drafts/asset-audit-linedrift-20261124.md` · **pending 6 d — was invisible in every prior listing.**
   Rec: `scripts/odds-gaps-scorecard.py` judges each logged odds gap against settlement (Brier + fee-adjusted net + 95 % range) so the phase-data1 sports leg is scored, not counted. Rule: *median net ≤ 0 after both venues' fees on ≥ 30 settled rows ⇒ close the sports leg as recording-only; > 0 with a 95 % range excluding 0 ⇒ open a promotion measurement.* ~2 h read-only. **[approve]** → `approve jman563412/linedrift`
4. **`govinterset-dotcom/polymarket-algos`** · watch · audited 2026-11-26 · `drafts/asset-audit-polymarket-algos-20261126.md` · **pending 4 d — was invisible.**
   Rec: measure the late-window-favourite arm (leader ≥ 25 % of window, ask ≥ 0.95) against our captured BTC-up/down quotes as a third arm of card `btx2`. Rule: *market-clustered 95 % CI lower bound on realized WR exceeds break-even (95.33 % at 0.95, 97.20 % at 0.97) on n ≥ 300 by 2026-12-31 ⇒ propose a size-capped C-200 arm; else drop with the number recorded.* ~2 h read-only. **[approve]** → `approve govinterset-dotcom/polymarket-algos`
5. **`lein3000zzz/polythought-go`** · watch · audited 2026-10-29 · **pending 32 d; executed-unapproved since 10-29** (268/381 = 70 % land ≤ 2 ¢, rule fired PASS). Nothing left to buy. **[either]** → `approve lein3000zzz/polythought-go` accepts the artifact, `decline …` closes it.
6. **`mirabilis-agent/lip-ledger`** · watch · audited 2026-11-03 · **its own decision date (2026-11-24) has passed.** Answered better on 11-09 by `scripts/lip-ledger.py`: **$0.000096/contract-hour vs the $0.0131 gate over 17,405 counted hours = 1/137**. **[decline]** → `decline mirabilis-agent/lip-ledger`
7. **`kmasterfleek/kdreams`** · watch · audited 2026-11-07 · **decision date 2026-11-22 passed.** Its registry + grader shipped by another route (`data/prereg-registry.jsonl`, 3 specs). **[decline]** → `decline kmasterfleek/kdreams`
8. **`xyonium/reach-mcp`** · watch · audited 2026-10-23 · **oldest, 38 d, `stalled` by the queue's own TTL.** Its typed per-block input health shipped — today's `## Input health` header **is** that output. **[decline]** → `decline xyonium/reach-mcp`

**Shortest path:** approve 1–4 (4 live reads, ~6 h total, all read-only), then `decline` 5–8 with one line each
— that clears the queue to zero and the next report starts clean. Every one of 6–8 has a premise that later work
already answered; leaving them pending costs a line in every report forever.

**Decisions log.** `data/research-asset-queue.json`: **30 items, 5 decided — all `approved`, newest 2026-10-26**.
Nothing decided since. Of those five, the authorised work is **still unexecuted five weeks on** for three:
`mnemox-ai/tradememory-protocol` (deflated-Sharpe p on rule-selection trials v40–v64, report line only — no
artifact on disk), `vike-io/vike-data-cli` (**blocked on you** for the 37-day L2 pre-recorder window; no agent
installs a client or stores a key), `crowdintel-xyz/polymarket-agent-kit` (q-gated wallet ranking with
event-clustered n + BH-FDR). Two were done: `agent-next/polymarket-paper-trader` (applied same day, `dcb53a5`) and
`mbordash/DRADIS` (measured, refuted, n=62 −$0.33/leg). **Audits completed since the last weekly:** `linedrift`
(watch, 11-24), `krypolybot` (drop, 11-25), `market-lab` (drop, 11-26), `polymarket-algos` (watch, 11-26),
`ccxt` re-audit (watch, 11-23), `sports-market-maker` (drop, 11-23).

---

## 6. Retro — the last four weeks

- **11-23 REC 1 — fact-sheet gate block prints the registry state → ADOPTED AND VERIFIED.** Card
  `fact-sheet-gate-block-registry-state` is **Done (2026-11-23 09:00, Lane B)**, and this week's sheet carries the
  payoff: `Gate registry … entry-floor-a FROZEN - 20 read(s), frozen 2026-10-17 … n can never arrive ·
  price-side-inversion UNGRADEABLE · c200-ladder-window-1025 REFUTED`, printed **beside** the live
  `INSUFFICIENT_N` arm. The number that decided it: n moved 31 → 32 in 37 days.
- **11-23 REC 3 — approval command cannot drop an ask → ADOPTED TODAY (Lane B, `0af9b79c`), 8 of 8 verified.**
  It recurred before it was fixed: today's `approvals` printed 8 in the header and listed 5, and `status` named
  6. Two of the four live asks (`linedrift`, `polymarket-algos`) had never appeared in a report.
- **11-23 REC 2 — Reddit lane: gate it off or move to OAuth → STILL PENDING, 2nd week, and the lane is now 8 days
  dark** (313–337 h caches). Card `research-recon-reddit-host-block` (Backlog) holds both dispositions and the five
  probed surfaces. **This is the ask I most want answered**, because it is the only one where doing nothing costs
  a line in every report: reply **`gate off`** (honest `gated_off` + one notice line, ~30 min) or **`oauth`**
  (~2–3 h, the same credential `reddit-intel-digest` needs).
- **11-16 REC 1 — gate block reads the registry → ADOPTED** (same change as 11-23 REC 1; the recommendation was
  right and took two weeklies to run).
- **11-16 REC 2 — radar usable-slot filter → RE-ISSUED as REC 2 above, 3rd week.** With today's body count
  (★275 and ★183 droppers that satisfy every clause of the usable rule) it is no longer a hypothesis about
  flattering arithmetic.
- **11-02 REC 1 — maker vs taker on one population → STILL NOT STARTED, 5th week.** Its taker half is measured
  (268/381 ≤ 2 ¢); the live comparison has never been opened.
- **10-26 / 10-27 / 10-22 recs (locate the <0.20 flow loss gate by gate; burst× band with wallet-clustered CIs;
  v65 paired read on the closed 11-15 window) → still unrun, 4th–5th week past their own decision dates.** The
  v65 window is now **15 days closed**; its instrument exists and was never executed. Three dates have elapsed
  inside reports that said "pending".
- **11-09 weekly → VOID** (`HTTP 402`), not quiet. Named so the record stays honest.
- **Audits, four weeks:** DRADIS **refuted** (n=62, −$0.33/leg) · lip-ledger **measured CLOSE** (1/137) ·
  kdreams **superseded** · reach-mcp **superseded** · polythought-go **executed** (268/381) ·
  sports-market-maker **dropped** · PolyRank **pending 14 d** · oracle3 **pending 17 d**.

**The pattern, unchanged and worth saying plainly: every research item that has moved in four weeks was moved by
a measurement someone ran; the six items that have not are paragraphs with dates.** This run moved two (the
truncation fix, and the refutation of the `filter_amount=0` idea before it became a proposal).

---

## 7. Cards

- **`c200-resolution-clarification-read`** (Backlog, ~1–2 h, read-only) — REC 1's tracker; gate: ≥ 10 % of joined
  settled legs (n ≥ 100) carry a post-entry clarification AND a > 1 SE PnL gap, else close with the null recorded.
- **`radar-star-farmed-binary-droppers`** (**Done**, 2026-11-30) — the read of parrish53/interrupt53042 with the
  file tree, the labycare.com payload host, and the `priorityFeeMicroLamports` tell, so a future run does not
  clone or run them; names the standing rule (the tree decides, not the stars). Also makes the weekly's draft
  mention de-dupe them out of next week's radar.
- **Not carded:** REC 2 (tracked by `asset-queue-decay-and-atlas-diff`), and the `BijectiveLabs/bijective` audit
  (the queue item is its tracker — `pending`, enqueued today).
- **Cards these facts touch, not by me:** `c200-fill-scoreboard-caveat` (§3 fact 3, 27th window) ·
  `fee-booking-net-ledger` + `ladder-credit-positions-only` (§1: `data/fee-schedules.jsonl` still mtime
  **2026-11-20 09:18**, 10 d past the 23:59 UTC reprice) · `profit-c200-clip-cap-25` (§3 fact 5) ·
  `git-backup-large-artifact-policy` (`.git` 2,441.3 MiB vs 2,048) · `reddit-intel-digest` (§5 ask, OAuth route).

---

*Nothing on the live lane was touched. No rule, size, threshold, config or strategy changed. Writes: this draft,
two cards, one queue addition (`BijectiveLabs/bijective`), and the `scripts/asset-queue.py` ask-list repair
(`0af9b79c`, Lane B — instrument only, no queue record written by listing). Read-only probes in
`~/.hermes/cache/scratch/`.*
