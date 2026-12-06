# Profit research — 2026-12-06

**Headline:** the approved path's largest item (taker→maker) fails its own pre-registered
refutation clause. On live C-200 dispatches since 11-15, a resting order at our booked level gets
hit by a seller within an hour on **9.4%** of tape-analysable legs — **12 fills in 21 days = 0.6
legs/day**, against the **6.7/day** needed to reach the card's 200-leg sample in 30 days. Even
extrapolating that rate over the tape-silent half of the dispatches it is 2.2/day → **89 days**.
And the fills it does get are concentrated in the verticals we have already blacklisted
(esports 32% sell-side, question 19%, sports **4.8%**).

Basis (all figures): cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); PnL =
`realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo=0`; dedupe = first leg
per (botId, wallet, market, outcome); clock = entry vintage (`openedAt`); CI = market-clustered
bootstrap. Instruments: `scripts/profit-path-research.py` (fills/vertical/clip/coverage),
`scripts/profit-maker-arm-read.py` (rested-level fill evidence, new today),
`scripts/lip-ledger.py` (Kalshi LIP). All read-only; no rule, size or gate changed.

---

## 1. Measure first — what moved since 12-05

| cell | 12-05 | 12-06 |
|---|---|---|
| filled ALL | −14.0% (n=374) | **−13.7% (n=377)** |
| filled ex-$100 | +0.4% (n=351) | **+0.9% (n=354)** |
| $100 clip | −$809.85 (n=23) | −$809.85 (n=23) |

Filled ALL: **377 legs, $5,701.73 at risk, −$779.54, −13.7%, CI [−41.8, +24.4]** — spans zero.
ex-$100: **+$30.31 on $3,401.73 (+0.9%), CI [−22.7, +29.4]**, ex-top-5 −22.3% — the sign is one
leg (`nba-atl-bos` +$268).

Vertical split, fill-confirmed only:

- **question −50.4%** (n=55, $1,539, CI [−73.3, −17.3]); newest verdict **14.2 days old**
- **sports +35.9%** (n=219, $2,461, CI [−25.3, +107.2]) — **ex-top3 −18.2%**; last-7d fills
  **22 legs, −$134.83** (ex-top3 −$189.77)
- esports −54.5% (n=74, CI [−77.2, −21.3]); other −40.9% (n=29)

The only positive filled cell is three legs, and its own last-7d fills lose. That is a variance
draw, not an edge with a sign — the same shape as the "+$6,382 question profit" that reads −50%
on the 55 legs we can prove.

**Adjudication coverage by lane:** C-200 1,264/3,311 = **38.2%** (100% every day of the last 15d);
STANDARD **0/10,201 = 0.0%** (0% every day). Unchanged; item 2 was closed 12-05 as unreachable by
construction (attainable coverage 29.3% / 6.2% vs the 60% gate).

**$100 clip:** 23 filled legs, −$809.85 (−35.2%, win 8.7% vs 14.4% break-even). No new $100 fill
since **2026-11-27**; since v75 (12-03 18:05) C-200's max clip is **$25.00** over 72 legs,
STANDARD's **$18.00** over 19. Cap live and binding.

## 2. Path progress — deltas only

1. **Maker shadow — refuted by fill rate (measured today, §3).** No forward writer exists, and the
   tape now says one could not accumulate a sample inside the card's own window.
2. **STANDARD / question adjudication — closed 12-05.** No change.
3. **$100 cap — shipped and binding** (v75 `kellyMaxSizeUsd=25`; zero entries ≥$60 since).
   Refutation clock: 6 filled settled of the 40-leg sample, all six −100%.
4. **ML re-point — no fill-probability artifact on disk.** Lane still runs the outcome model
   (observe log refreshed 08:16 today). Nothing moved.
5. **LIP — closed, re-read today:** live menu **6,953** programs (9,694 yesterday), **0 above the
   $0.0131 gate**, max live ceiling **0.010729** (KXAAAGASM-26DEC31, 24h). Quote universe 0/372
   above gate. CLOSE stands.

### 3. The measurement that decides item 1

`c200-printthrough` joins every dispatch to the venue print tape (`takerOnly=false`, i.e. maker
prints included) and to our L2 corpus. `profit-maker-arm-read.py` reduces it, deduped by intent:

- dispatches since 2026-11-15: **502** (24/day); tape-silent **373**, tape-analysable **128**
- a print at/below our booked level (`intent − 2¢`) within 1h: **34/128 = 26.6%**
- **a SELL-side print at/below our level within 1h — the maker-fill evidence: 12/128 = 9.4%**
- all-time robustness (since Aug): 69/680 = **10.1%** — the rate is stable, not a window artifact
- by vertical (recent): **esports 28.0%** (n=25), **question 37.5%** (n=8), **sports 2.1%** (n=95);
  all-time: 31.9% / 19.0% / 4.8%
- L2 book: median spread **1¢** (0% zero-spread). Resting **at the bid** was touched on 20.7% of
  527 covered legs all-time but **0/31** in the recent window; resting at **bid+1¢ fills 64–77%**
  — but in a 1¢ book bid+1¢ *is* the ask, so that arm is the taker trade we already make.

**The 74% that is silent caps, not raises, this rate.** All 373 silent legs report "tape has no
post-dispatch prints" on a token resolved by outcome label — no print means no counterparty, so a
resting order there fills at most zero. The population rate is therefore **≤9.4%**, not an average
of a good half and a bad half. The open instrument question is whether those resolutions are the
*sibling* token on named-outcome markets (the complement-frame class); if they are, that quarter is
unmeasured rather than empty, and it is the next thing to check — not a reason to lift the verdict,
since it would need to be 3x better than the measured quarter to change it.

Arithmetic against the card's bar (200 legs / 30d = 6.7/day): observed **0.6 fills/day**
(12 in 21 days); extrapolating 9.4% across the tape-silent legs, **2.2/day**. The card refutes
itself in its own units.

Hypothesis → measurement → decision rule → **refutation:** the only surviving variant is a longer
rest horizon (24h, "rest until it trades"). Decision rule: raise `H60` in `c200-printthrough.py` to
a 24h window (instrument-only; needs a larger `fetch_tape` page cap and a re-fetch of ~500
markets) and re-read. **It must lift the sell-side hit rate ~3x (to ≥19%) to clear 6.7/day**;
anything less closes item 1 permanently. Refuted by: a 24h rate ≥19% that still fails to produce
200 legs in 30 days (the horizon was not the binding constraint).

## 4. Research (external — change detection only)

- **Polymarket** — no changelog entry since **Dec 4** (docs.polymarket.com/changelog.md, read
  2026-12-06): Data-API positions-snapshot / AVG_PRICE sort / UMA state, plus a 48h Deposit-Wallet
  withdrawal delay from Dec 7 (operational). The Nov 20 fee/rebate regime is already priced: the
  maker-rebate tiers carry a **$200k/30d volume floor = 27x our flow**, so maker conversion stays
  a spread story, not a subsidy story.
- **Kalshi** — Dec 3/10/15 entries: optional `price` on REST amend, RFQ **Quote Stats** + quote-
  burst relief, `value_dollars` on settlements; decimal order entry is **perps (Margin) only**.
  No fee change; maker fee 0 stands. None of it reaches a lane we run (Kalshi copy is impossible —
  no wallet attribution on any keyless surface).
- **Forums** — r/Polymarket, r/Kalshi, r/algotrading returned **HTTP block pages** today (www and
  old.reddit `.rss`). Forum change detection is **unavailable this run**; nothing is claimed from
  them.
- **arXiv q-fin.TR** (API, 15 newest, read 2026-12-06): the two prediction-market papers
  (2611.41626 AMM tail liquidity, 2611.41622 pairing bias) are already logged on 11-30 — not
  repeated. New: 2612.05866 (LLM crowding), 2612.02319 (crypto-ETF options flow, pre-specified
  null), 2612.02302 (pre-registered TA premises). None is prediction-market microstructure; the
  pre-registration pair is method, not evidence — no import.
- **GitHub** — `prediction-market-maker` repos (MIT: rizonmarkets, grissou), `kalshi-bot` (MIT),
  one AGPL repo excluded by licence. None carries a fill model we lack; nothing to read this week.

## 5. Ranking

1. **Close item 1 as refuted by fill rate** — 0.6 observed / 2.2 extrapolated fills per day against
   the 6.7/day the card needs, and the fills it does get sit in esports and question, not the
   sports book that is 74% of flow. The one branch worth a further measurement is a 24h rest
   horizon (§3), and it needs a ~3x lift to survive.
2. **Do nothing else.** No cell passes: ex-$100 +0.9% [−22.7, +29.4], sports ex-top3 −18.2%,
   question −50.4% [−73.3, −17.3]. A rule picked from these is a rule picked from noise.
3. **Item 3's clock** keeps running (6/40 filled, all losses); no action until 40.

**No change is justified today.** The measurement that would unlock one is the 24h-horizon re-read
in §3.

### Sources

- https://docs.polymarket.com/changelog.md (read 2026-12-06; newest entry Dec 4, 2026)
- https://docs.kalshi.com/changelog.md (read 2026-12-06; Dec 3/10/15, 2026 entries)
- https://docs.kalshi.com/margin/decimal-order-entry.md (perps-only rollout table)
- https://api.elections.kalshi.com/trade-api/v2/incentive_programs (`lip-ledger.py --fetch`,
  fetched_at 2026-12-06T14:16Z)
- http://export.arxiv.org/api/query?search_query=cat:q-fin.TR (15 newest, read 2026-12-06)
- https://api.github.com/search/repositories?q=prediction+market+maker+bot (read 2026-12-06)
