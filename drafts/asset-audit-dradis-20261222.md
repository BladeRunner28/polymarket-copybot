# Re-audit — `mbordash/DRADIS` (2026-12-22)

**Verdict: ⚪ NOTHING NEW WORTH CARDING.** The repo is very active (183 commits since the October
audit) and every one of its October keepers is either unchanged at source or already executed and closed
on our side. Two concepts are recorded here and deliberately **not** carded.

Standing audit: `drafts/asset-audit-dradis-20261015.md` (verdict `watch`, AGPL-3.0 ⇒ read-only concept
source, no clone at the time).
Why today: the 04:33Z scan surfaced `LeopardDetonate/iatbux`, which is this repo plus one file — tree
diff: **308 shared paths, clone-only = `SIGNALS.md`, upstream-only = the 3 `.github/workflows/*.yml` files
AND `src/vipers/convergence_shadow.rs`** (added upstream 2026-12-21T18:12Z), so the clone is a snapshot
from before that commit. Same seeding host as the 2026-12-21 pair: `https://194-242-56-10.sslip.io/m/gh`.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-dradis-20261222

---

## What moved on their side (2026-10-15 → 2026-12-22)

**183 commits** (Oct 48 / Nov 83 / Dec 52): strategies & engine 55, docs/packaging 42, risk/execution 24,
ML/GBoost 14, scouts/feeds 10–12, UI 11, misc 25. No new venue — still Polymarket International,
Polymarket US retail, Kalshi. The three substantive threads:

1. **"Build a Viper"** (11-06 → 11-12, 16 commits) — user-authored strategies as Rhai scripts with no
   rebuild, paper-by-default ledger, engine-owned limits, plus a signed community viper registry.
2. **"Build a Raptor"** (12-12) — user-authored *data feeds* with engine-owned egress (host+path
   allowlist, public addresses only, no redirects, per-host budget). Side effect worth recording against
   the October "not portable" list: the compiled Tennis Raptor and `LIVETENNIS_API_KEY` were **deleted
   from the engine** — one of the two third-party-keyed feeds the October audit flagged is gone.
3. **Multi-market / multi-venue viper baskets** (12-18 → 12-19) — vipers read peer markets and trade 2–4
   legs as one basket, sequential with leg repair.

**Strategy count corrected.** The metadata's "13 strategies" is not 10 → 13. `helm_impl.rs` first
committed 2026-10-02 and already a README row on 2026-10-15 — the October audit's 10-name list simply
omitted Helm. Genuinely new since October: **two**.

- **Anchor** (`src/vipers/anchor_impl.rs`, 10-21) — hourly crypto sideways-regime viper: index level from
  the market's own YES mid, move from the oracle, prices a gamma read, takes the cheap side when fair
  clears the ask net of fee, holds to settlement, off by default, ships with its own shadow ledger and a
  never-traded control lane.
- **Closing Sniper** (`src/vipers/sniper_impl.rs`, 12-17) — buys the near-certain side of the 15-minute
  market late (ask 0.97–0.98) after that side's bid has held ≥0.94 for a dwell; holds to settlement; on
  by default in ghost mode.

Checked the 13-row table at `docs/VIPERS.md` and the three `*_impl.rs` files at source today.

## The October keepers: unchanged, and one is already closed on our side

- **`required_edge(secs_left)` horizon-scaled margin — byte-identical to the 10-15 tree**
  (`fairvalue_impl.rs` ~845–860; constants `FAIRVALUE_EDGE_TAPER_SECS = 1800 s`,
  `FAIRVALUE_EDGE_HORIZON_CAP = 0.20/0.25` — both still there today). Bookline carries a second,
  independent taper (`bookline_impl.rs`), also unchanged and also predating the audit.
- **Our own card `ttr-scaled-margin-measurement` is DONE / DROP** — measured the same day it was proposed
  (2026-10-15, read-only replay, 662 settled C-200 legs): flip set n=62 across 23 wallets, mean
  −$0.3307/leg, **wallet-clustered 95% CI [−5.55, +3.71] includes 0, rule does not fire**, and the
  sensitivity grid's sign flips with the arbitrary anchor. Its re-open clause demands either a larger
  basis with a power calculation or an anchor built from our own realized-vol data. **DRADIS supplies
  neither** — and its new Anchor research is itself a *negative* result on that family (below). Do not
  re-open.
- **Single rate source for gate and accounting — unchanged in shape** (`fee_frac` still delegates to
  `venues::taker_fee_per_share` → `venues::taker_fee_rate()`, the same source that books P&L). The only
  new fee work is **Polymarket US retail volume tiering** (commit `932750c9`, 11-10: per-account taker
  tiers 0.095/0.085/0.075/0.0695, market priced at `min(published coefficient, account tier)`, plus
  floor guards) — a venue we do not trade, so the concept ("a venue-published rate can be an upper
  bound, not what the account pays") is already recorded in our `polyterm-p2` fee-capture note.

## Their new research, and why neither new strategy is a lead

- **Anchor's own study is a negative result**: on 307 settled Kalshi hourly markets (75 fully recorded)
  the ladder is calibrated within ~2 points at every price and every level-based structure nets zero or
  less after the taker fee; a fair-value model fed by an external feed is *anti-informative* late in the
  hour because the venue settles on an index the engine never sees. October realized vol ~31%
  annualized, 7 in 10 hours moving < 0.25%.
- **Closing Sniper lands on cells we have already measured and largely closed**:
  `profit-favourite-band-taker-read` (0.80–1.01 is the only cell where fill rate and edge move together:
  +14.0% taker EV, 26/26 legs positive — and it still fails its own binomial bar by 0.2 pp on 19 distinct
  markets) and `ml-near-certainty-does-not-survive` (0.95–1.00 clears at +0.62% and "dies on fill /
  realistic size"). **DRADIS says the same thing in its own docs**: treat it as a way to watch the engine
  work, not as an edge.
- GBoost, for the record: their own 1.9.9 release note says the Kalshi YES price at the money ran 3–8
  points rich over 1,750 recorded hours and that $122 of the $127 lost across six retrains was on YES.
  That is the same shape as our `ml-near-certainty-does-not-survive` finding, from the other side.

## Two concepts recorded, NOT carded

1. **Anchor's CONTROL LANE** — a pre-registered, never-traded complement recorded at the same instant as
   the traded lane, read as traded-minus-complement. That is a stricter shape than our decline-only
   shadow ledgers (`lowconf-shadow-lane`, `nearcertainty-tail-shadow`, `wallet-cap-shadow-lane`), which
   price a refusal we already made rather than a lane we deliberately run alongside. Note only.
2. **Entry DWELL** — requiring an admission gate to have held on consecutive ticks for 20–30 s before
   admitting (Time Decay 20 s, Closing Sniper 30 s, `anchor_entry_dwell_secs`). A gate pattern nothing in
   our repo expresses, and our snapshot density (~140 rows per market-day, unverified here) almost
   certainly cannot express it. Not cardable until someone checks our loop cadence against it. Note only.

Also noted, uncarded because it is a venue fact rather than a lead: **Polymarket US taker fee is now a
per-account volume tier** and the gateway's published `feeCoefficient` is only the Tier-1 upper bound
(0.095 = 238 bps vs 0.06 = 150 bps before 2026-11-06). Polymarket International and Kalshi are
explicitly unchanged, so our fee model is unaffected.

## Honest caveats

- AGPL-3.0 **with a commercial dual licence** ⇒ read-only. Nothing copied, vendored or adapted; every
  number in this draft is a quoted claim from their release notes or a file:line at source.
- All of their research figures (307 hours, 3–8 points rich, 12 Anchor trades, the 17-contract maker
  loss) are **their claims from their own logs**; their engine was not run and no dataset was inspected.
  The only item marked verified-in-code in the re-audit source is the convergence shadow ledger's
  pre-registered read rule (`src/vipers/convergence_shadow.rs`, 12-21) — itself a good example of the
  pre-registration discipline we already apply.
- No cargo build, no test run. Historical comparisons were made by fetching the same files at the
  October commit through the API and diffing the three relevant regions — so "unchanged" is asserted for
  those functions, not for whole files.
- Commit counts come from the API's committer-date filter; force-pushes or amended commits would not be
  visible.
