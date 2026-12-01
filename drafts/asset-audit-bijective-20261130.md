# Asset audit — `BijectiveLabs/bijective` (2026-11-30)

**Verdict: ⚪ WATCH — take the field notes and four design ideas, take no code.**
Apache-2.0, 11★, first public commit 2026-11-27 (55 commits, 3 contributors), 3.6 MB Rust in 40+
crates, CI green on every job, 154 markdown docs. Nothing here is vendorable into a TS+638-line
Rust-sidecar stack, and the part that would be interesting (live order placement) needs a wallet
key. But it is the most carefully *measured* Polymarket CLOB documentation I have read, and one of
its measurements reproduced exactly on our own venue connection today. One read-only replay is
worth running; it is carded below.

Dashboard: http://localhost:3013/drafts/asset-audit-bijective-20261130

---

## What it is

A self-hosted, multi-asset (Polymarket, Bybit, Hyperliquid, Alpaca) trading platform in Rust:
event-sourced store, control engine that is the only issuer of a clearance, a strategy engine that
never links venue or risk code, a risk desk that turns a proposal into an admitted order *or a named
refusal*, a paper/backtest mode that runs the real order path on a simulated venue, and a
paper-vs-live comparator over decisions. Python strategy SDK (`python/bijective-strategy`),
`bijective-strategy` on PyPI.

The README describes an "open core" release: the public tree is Apache-2.0, a private
`bijective-pro` exists, and the licence promises a released capability is never moved behind it.

## Anatomy that drove the verdict

| Fact | Value |
|---|---|
| Licence | Apache-2.0 (`LICENSE`, 202 lines, no directory carve-outs; `NOTICE` + `THIRD_PARTY_LICENSES.md` present) |
| Activity | created 2026-11-27, pushed 2026-11-29, v0.1.2/v0.1.3 same day; 55 commits, all inside 48 h |
| Contributors | nico-ryvan 27, olivia0x-dev 23, marcelmcl 5 |
| Size | 1,103 files, `.rs` 3,654 KB / 534 files, `.md` 487 KB / 154 files, `.py` 124 KB |
| Tests/CI | `tests/` per crate (~250 KB), 4 workflows (CI, CodeQL, Docs, Release), Codecov; latest CI runs on `dev` and `master` all `completed/success` |
| Keys | none for market data; **wallet key + CLOB API key required** for order signing/submission |
| 3-day repo? | No — first commit is `chore: the Bijective open core, first public commit`, i.e. a pre-existing private tree published at once |

## Verified machinery (what I actually checked)

**Their central stream claim, reproduced live today (2026-11-30 12:23 CST).** I subscribed one
asset on `wss://ws-subscriptions-clob.polymarket.com/ws/market` (keyless, one frame, disconnected).
Result: opening frame is an array; `bids` arrived ascending `0.001, 0.002, … 0.957`, `asks`
descending `0.999, 0.998, … 0.958` — "both sides arrive from the far end", exactly as their
`docs/integrations/polymarket.md` measured on 2026-11-15. The frame carried `tick_size=0.001`,
`last_trade_price`, and a `hash`. A best-first parser that assumes `bids[0]` is the best bid reads
the *worst* bid on this venue.

**Their book-maintenance rule, quantified on our own corpus.** Their rule: *a level a trade consumed
can vanish without a `price_change` of its own; the stated `best_bid`/`best_ask` is the authority, so
a held level better than the stated best is gone.* Our `scripts/record-l2.ts` applies only explicit
levels (`applyPriceChanges`), so it can hold phantom levels. I replayed 67,314 `price_change` events
across 60 assets from `data/l2-events`, seeded from the matching `data/l2` snapshot, using our
recorder's exact update rule: **2.3% of events (1,538) left the held book contradicting the venue's
stated best — 4,554 phantom levels, ~3.0 per contradicting event.** Phantom levels sit at the touch,
which is precisely where fill-reachability is judged. The direction of the bias: overstated
fillability, so our "never reached" share is, if anything, understated.

**Signature/hash contract (read, not run).** Their `message.rs` maps `price_change` side `BUY` →
bid, `SELL` → ask — the same mapping our recorder uses, derived independently. Their fee model is a
*declaration* (venue, taker/maker bps, `source`, `read_at_ns`, refused with `NoSource` if unsourced),
not a fee law: `crates/serialization/src/signal/fees.rs` carries no `p(1-p)` formula.

**Their own limits, stated in-repo (high-signal).** Order signing and submission "built and tested
against a local server; **not verified live (no funded account)**". `tick_size_change` "parsed; not
yet recorded". Fees: "a trade states a rate (`fee_rate_bps`), not an amount … how a fee is charged on
a fill is to be read before execution is declared". Walk-forward validates fold structure but has
**no purge/embargo** — only `test.from >= learn.until`, in *positions*, so a market that resolves
weeks after entry leaks its outcome into the learning window (their `walk_forward.rs`).

**Venue check while I was there (not about them).** `docs.polymarket.com/trading/fees.md` (read
2026-11-30) publishes 0.01 for "crypto, all other" and 0.05 for BTC 5/15-minute; our per-market
capture (`data/fee-schedules.jsonl`, 4,428 slugs) holds venue-resolved rates of 0 (198), 0.03 (292),
0.04 (410), 0.05 (3,483), **0.07 (45)**. The per-market `feeSchedule` is the authority and our
`fee.ts` already stamps which basis it used; the docs table is coarser than the venue's own
per-market field. No action.

## Fit table (against `data/roadmap.json`, 338 cards)

| Component | Our state | Verdict | Card that asks for it |
|---|---|---|---|
| Polymarket stream field notes: far-end ordering, empty side `=0`, vanished-level rule, `NO NEW ASSETS` re-subscribe, `tick_size_change`, IPv6-first handshake | recorder sorts on write (safe), but holds phantom levels; ignores `tick_size_change` and `NO NEW ASSETS` | ⚪ **concept + checklist, apply to `scripts/record-l2.ts` analysis** | `profit-fill-never-reachable` (Scheduled), `ml-u1-conditional-fill-model` (In Progress), `bt-sim-replay` (Backlog) |
| Backtest runs the **order path** on a simulated venue; clock driven by recording; byte-identical replay parity gate (ADR 0015) | replays stop at proposals; fills come from a fixed maker assumption | ⚪ **concept — the strongest single idea here** | `bt-sim-replay` (Backlog), `c200-maker-fill-assumption` (Scheduled) |
| Paper-vs-live comparison keyed on **decisions**, with `NotComparable ≠ agreement` (`crates/paper_compare`) | shadow lanes compared on PnL/win rate; "no decisions" can read as agreement | ⚪ concept, cheap to apply to shadow lanes | no card asks; nearest lanes `jev-shadow-lane`, `phase-local1` |
| Pre-registration as a machine-checked record: rule + run digest + horizon in *positions*; `Unmeasured` ≠ rejection; unregistered measures carried, never dropped | REC format is prose in reports | ⚪ concept for the pre-registration discipline | no card asks |
| Risk admission: refuse-not-resize above a per-order cap, outcome-price bounds, price collar vs a **mark-age bound**, increment check before send | paper path has no increment/bounds gate; no live path | ⚪ concept, only at production unlock | `live-execution-reference` (Backlog) |
| Walk-forward validation | our `ml-doctrine-time-and-era-splits` demands time-ordered + ruleSetVersion eras | ❌ as implemented — no purge/embargo; concept already ours and stricter | `ml-doctrine-time-and-era-splits` |
| Fee handling (`fees.rs` declaration) | per-market venue rate capture + source stamp + 99.69% coverage report (12,849 legs) | ❌ not portable — we are ahead | `fee-booking-net-ledger` (Backlog) |
| Order signing / EIP-712 / Deposit Wallet / CLOB auth headers | paper only, `REAL_EXECUTION_ENABLED = false`, never handle keys | ❌ never adopt (key-bound, and the donor never ran it live) | `live-execution-reference` |
| The platform itself (40 crates, multi-venue, cgroup-bounded strategy sandbox, console) | TS pipeline + 638-line Rust sidecar | ❌ not portable — vendoring a 3.6 MB Rust workspace into this repo is not a trade, it is a rewrite | — |

## Recommendation (one, read-only)

**REC — re-derive the C-200 fill-reachability count from the venue's stated best prices.**

- Hypothesis: our L2 touch measurement overstates fillability on a non-trivial share of legs,
  because the recorder keeps levels the venue has already consumed (phantom levels measured above at
  2.3% of events, ~3 per event, at the touch).
- Measurement: replay the 236 "never reached" legs of `profit-fill-never-reachable` against
  `data/l2` + `data/l2-events`, applying the stated-best rule — drop any held bid above the stated
  `bestBid` (ask below `bestAsk`) before deciding a touch — and print legs touched before vs after.
- Decision rule: if ≥5% of those legs (≥12) flip to touched, adopt the stated-best correction in the
  fill instrument and restate the never-reachable share; else drop the correction and record the
  2.3% phantom rate as immaterial.
- Cost: ~2 h, read-only replay, no live path.
- Reversibility: measurement-only — delete the replay script; no booked number changes.

## NOT portable

- Any file under `crates/adapters/*/src/{signing,order,session,rest}.rs` (wallet key, CLOB API key,
  Deposit-Wallet wrapping). Our rule is never to handle keys, and their execution path has never met
  the venue.
- The strategy sandbox / cgroup / agent environment model: assumes Linux + systemd 250, strategies in
  Python, and a supervisor process tree we do not have.
- The multi-venue abstraction (venue profiles, capability declarations, precision rules): our venues
  are Polymarket (tape + CLOB reads) and Kalshi (keyless market data). The abstraction costs more
  than the two adapters it would replace.
- Their walk-forward and promotion stages: the structure is sound, the split hygiene is weaker than
  the card we already hold.

## Honest caveats

- **Three days old, no users.** 11★, 0 issues, 1 fork, no external PRs; "green CI" is the two
  authors' own gate suite. Nothing here is evidence of maintenance or of behaviour in anyone else's
  hands — including the donor's own claim of 4,623 frames parsed with "none refused".
- **Execution is unverified by the author**, by their own admission ("no funded account"). Treat the
  order path as untested code, not as a reference implementation.
- **The prose is very polished** (uniform voice, decision records, refusal taxonomies). Volume of
  documentation is not evidence; I graded the two claims I could test against the venue and our own
  corpus, and both held. Everything else in `docs/` is their claim, dated.
- **Their CI is not my green run.** This job does not clone or execute candidate code; CI state is
  read from `actions/workflows/*/runs` (all `completed/success` on `dev` and `master`).
  Contract-level confidence therefore comes from reading source, not from running their suite.
- **A phantom-level correction is measurement hygiene, not alpha.** If the replay says the count
  moves, the never-reachable share gets restated — the C-200 policy itself is not re-opened.

---

## Registry / card block

Applied 2026-11-30 to `profit-fill-never-reachable` (measurement) and `bt-sim-replay` (concepts) in
`data/roadmap.json`, atomically, backup `data/roadmap.json.bak-2026-11-30`. Text as written:

```
AUDIT INPUT (2026-11-30, watch; drafts/asset-audit-bijective-20261130.md): BijectiveLabs/bijective
(Apache-2.0) — take the field notes, not the code. Verified live 11-30: CLOB book frames arrive
far-end first (bids ascending, asks descending), tick_size in-frame, 0.001-tick market observed.
Measured on our corpus: replaying 67,314 price_change events over 60 assets, our recorder's
apply-only rule leaves 2.3% of events with phantom levels vs the venue's stated best (4,554 levels,
~3/event, at the touch) = overstated fillability. REC: re-derive the 236 never-reachable legs with
the stated-best rule; adopt if >=5% flip, else drop. Also: ADR 0015's backtest-through-the-order-path
+ replay-parity gate is the design `bt-sim-replay` should copy; their walk-forward has no
purge/embargo (ours is stricter); their execution layer needs a wallet key and was never run live.
```
