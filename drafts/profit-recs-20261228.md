http://192.168.1.10:3013/drafts/profit-recs-20261228

# The wall on the lane is a fair-odds pump: the category blacklist, measured on venue truth — NO CHANGE

**Date:** 2026-12-28 07:4x CST · **RuleSet in force:** v83 (unchanged; no new version today) · **Instrument:** `scripts/profit-20261228.py` (committed with this file, **13/13 self-checks PASS**; reads `prisma/dev.db` mode=ro and the venue clob archive, cache in `data/blacklist-blocked-truth.json`)
**Basis:** OUTCOME = hit where the venue winner (`tokens[].winner`) or `OutcomeReview.finalOutcome` names the leg's own token; **px** = mean `entryPrice` (book) or `detectedPrice` on a would-admit leg (marked W); **excess** = hit% − px (pp); **hurdle** = mean `rate·p·(1−p)` in pp (a bet at p needs hit ≥ p + rate·p·(1−p)); **ex_net** = excess − hurdle. EXIT = `realizedPnl` gross of fee, NET = gross − fee, over `simulatedPositionSize` (**dollars at risk**). Dedupe: first leg/bet per market+outcome. CI = market-clustered bootstrap 2,000/seed 7.

---

## 0. The one paragraph

**I went looking for the money in the place the lane's flow actually goes, and found a wall with nothing behind it.** The lane opens 548 legs a month (18/day). In the same 30 days the **category blacklist alone** refuses **1,263 decisions (42/day)** — more than twice the opened volume — 1,044 of them `cs2`, 509 of them from the very wallet that supplies the live flow (9 of the last 24 h's 11 legs). That blacklist was set **2026-09-03 on a ~$0.8k book** and never re-measured. I resolved every distinct blocked bet against the venue's own archive: **200 resolved bets, hit 38.0% vs a 37.9% price → +0.11pp gross, −0.93pp after the taker fee, CI [−5.56,+6.00].** Sub-0.20 *inside* the blocked set is negative in both halves (−8.31pp n=9 at 0.00–0.10, −4.53pp n=26 at 0.10–0.20) and is the band the blacklist is holding shut. The flow the bot *does* take is the same coin: the live-era residual reads **40.8% hit vs 41.4% priced → ex_net −1.55pp CI [−5.09,+4.54]**, gross **+$6.44** against **$99.36 of fee** = **NET −$92.92**. The loss is not the flow selection; it is the fee on a fair-odds copy. **No change, nothing raised.**

*(Status only, not re-litigated: the two Lane A asks approved 2026-12-27 18:49Z — `rec-53cd6edd54b4` one leg per match family, `rec-ae8a4c1cf779` re-bar the sub-0.20 probe on a null — are still unapplied; RuleSet is v83 and there is no family field in `score-trades.ts`.)*

---

## 1. What the wall is

`RuleSet` v83, `c200Blacklist = ['cs2','lol','nfl','val','swe2','clacton','bitcoin','sea','itf','mls','clf','nevada']`; `standardBlacklist` adds `dota2`. From the 2026-09-03 rule: *"structural −EV slug set — every category where C-200's own realized PnL is deeply negative and STANDARD loses too"* — priced then at **cs2 −$183, lol −$312, nfl −$70, val −$64** (C-200's own resolved trades, Sept 3).

**The sole-blocker census (30d, journal):** 17,427 decisions → 617 copies. Of the 16,779 skips, the blocker classes that stand alone:

| sole blocker | decisions / 30d |
|---|---|
| (no block recorded) | 2,905 |
| ttr floor (structural, measured closed 12-16) | 1,796 |
| **category blacklist** | **1,263** |
| near certainty | 209 |
| confidence floor | 185 |
| hour blackout | 104 |
| spread | 45 |
| band skip | 35 |
| liquidity | 9 |
| multi-blocker | 10,224 |

The blacklist is the largest **addressable** gate on the lane. Its composition: `esports-cs2` 1,044 · `crypto-btc` 94 · `football-nfl` 90 · `esports-lol` 8 · `esports-val` 4 (and the rest). Top wallets: `0x52b7fc8a` **509**, `0xda3407be` 232, `0x067afdd6` 85, `0x1e461ad2` 81. By would-be price: 0.20–0.40 (557), 0.40–0.60 (322), 0.10–0.20 (219), 0.00–0.10 (109), 0.60–0.80 (56).

**Why this mattered enough to measure.** Wallet `0x52b7fc8a` ("SimpleTony", globalScore 85.7, roi30d 1.43, winRate30d 0.50, 399 trades/30d) trades **esports-dota 1,241 / esports-cs2 757 / esports-valorant 299** in the 30-day journal stream (54% / 33% / 13%); the bot copies **dota2 only** (live-era copies of that wallet: dota2 163 legs, $1,765.47 at risk, gross −$721.57 · val 13, −$126.00 · cs2 3, −$22.33) because cs2/lol/val are blacklisted for C-200. Its own subcategory record is `esports-lol` 86 trades 30.2% win · `esports-cs2` 64 trades 29.7% · `esports-dota` 30 trades **13.3%**. If the blacklist were hiding the paying half of the only wallet the lane can copy, that was the largest pot of money on the table.

---

## 2. The measurement: resolve the blocked bets on venue truth

Population: every 30-day `skip` whose **only** blocker class is the category blacklist (any bot), one bet = first observation per (marketId, outcome) → **202 distinct bets**, resolved 200 (99%) against `clob.polymarket.com/markets/<conditionId>` `tokens[].winner`.

| window | bets | hit | mean px (W) | excess | fee hurdle | **ex_net** | CI95 |
|---|---|---|---|---|---|---|---|
| **30d** | **200** | **38.0%** | **37.9%** | **+0.11pp** | 1.04pp | **−0.93pp** | **[−5.56, +6.00]** |
| 14d | 88 | 31.8% | 30.3% | +1.48pp | 0.97pp | +0.51pp | [−7.32, +10.66] |

By band (30d, n≥5) — and this is the part that kills the idea outright:

| band (W) | n | hit | px | excess | ex_net | status if the blacklist lifted |
|---|---|---|---|---|---|---|
| 0.00–0.10 | 9 | 0.0% | 7.9% | −7.94pp | −8.31pp | main-path still blocked by min-entry floor 0.20 |
| 0.10–0.20 | 26 | 11.5% | 15.4% | −3.88pp | −4.53pp | short-TTR only |
| 0.20–0.40 | 66 | 28.8% | 30.0% | −1.25pp | −2.28pp | **would admit at $4.96** |
| 0.40–0.60 | 82 | 51.2% | 48.6% | +2.57pp | +1.34pp | **still band-skipped** (v79 `c200SkipBandRange`) |
| 0.60–0.80 | 17 | 70.6% | 66.7% | +3.85pp | +2.76pp | would admit |

**The only positive cells inside the wall are already closed by another gate.** Lifting the blacklist would add the 0.00–0.40 part — the part that loses — at $4.96 a leg. `cs2` alone (n=155): +37.4% hit vs 37.6% px, **−1.22pp ex_net CI [−6.85, +6.61]**. 23 distinct wallets contribute; the top three are `0x52b7fc8a`, `0xaa6c296a`, `0x885ffdf3`.

**Fillability (unmodelled, and it points the wrong way for a lift).** These are priced at `detectedPrice` (W), not a fill. A maker bid at this lane fills on ~30% of legs and the live-era filled-vs-unfilled outcome gap is **−1.8pp vs +2.2pp** (n=362/638) — a filled-only read of this cohort would be *worse* than the +0.11pp shown, not better.

---

## 3. The control: the flow we do take is the same coin

| population (live era v68+, BANKROLL_200, filled, deduped, non-swarm) | n | hit | px | excess | ex_net | CI95 |
|---|---|---|---|---|---|---|
| residual book | 311 | 40.8% | 41.4% | −0.55pp | **−1.55pp** | [−5.09, +4.54] |
| dota2 | 128 | 37.5% | 36.2% | +1.28pp | +0.26pp | [−6.87, +9.24] |
| nba | 50 | 44.0% | 47.0% | −3.03pp | −4.06pp | [−15.78, +9.59] |

So it is not a wall problem. **Both sides of the wall are a coin at their price**, and the lane's arithmetic is: gross **+$6.44** (+0.21% of cost) − fee **$99.36** (3.30% of cost) = **NET −$92.92** (−3.1%), ex-top-1 gross −$261.58. On the 30d residual the fee is 3.30% of cost while the gross is +0.21% — **the live-era loss is the fee, not the selection.** The base instrument agrees on the same cost basis: `env -u PYTHONPATH python3 scripts/profit-band-report.py` → 90d all lanes 1,977 legs $28,020 **+1.26%**, ex-top-1 −0.85%, ex-top-3 −4.70%, ex-top-10 −10.89% (BANKROLL_200 +2.06%, STANDARD −2.17%).

Post-v83 status (for the record, not a finding): 21 settled legs, hit 9.5% vs px 25.5, **NET −$73.22**, excess −16.03pp CI on excess [−26.75, −1.12] — 2 wins in 21; the sub-0.20 probe stands at **7/30 filled, 0/7 settled**.

---

## 4. What I tested and rejected today

- **Lift the C-200 blacklist (the flow lever).** Measured above: 200 resolved bets at fair odds, −0.93pp net; the only positive cells inside it are band-skipped anyway. *This was the one big unmeasured gate left, and it is now measured and closed.*
- **"The copy is stale" (latency).** Lag from the wallet's print to our `openedAt`: **median 0.12h (7 min), p90 0.36h**. There *is* a lag gap in the older era (v68–77: 6–30m bucket −39.9% vs <6m −5.5%, n=143/312), but it **vanishes after v78** (v78–82: −26.2% vs −33.8%; v83+: −65.9% vs −73.0%) — a period feature, not a lever. A lag filter would buy nothing now.
- **The 0.80–1.01 band (CI excludes zero: 19 legs, 100% hit at 86.1% px, ex_net +13.38pp CI [+12.24,+15.58]).** It is the 3-wallet streak already carded and closed on 2026-11-20 (`profit-entry-ceiling-censored-pool`: 19/19 at an 0.86 average has a 5.7% chance under fair pricing). Not credited, not reopened.
- **The maker-fill / taker-fee inconsistency.** The sidecar models a resting maker bid (entry at intent − 2¢) while the ledger charges the *taker* fee. Noted, not proposed: removing the fee entirely leaves the residual at **−0.55pp** (ex-net would go −1.55 → −0.55pp) and no band changes sign, so it is not decision-relevant today.
- **Cell-hunting for something to upsize.** No band in the live era has a CI excluding zero in the positive direction except the 19-leg favourite streak above.

---

## 5. Verdict and the recommendation

**No change is justified today — the measurement that would unlock one is not there yet.** I am not raising a Lane A ask: there is no measured edge behind the biggest remaining gate, and no band whose live record pays its own fee.

**The measurement that would unlock a change** (unchanged, now with a second runner-up):
1. **The pre-registered sub-0.20 probe** — 7/30 filled (2.4 filled/day → ~10 days to the bar), 0/7 settled at −$49.11 on $47.14. The rule it fires under is the one approved to be amended (R1, unapplied); the re-bar at 60 distinct match families is ~25 days.
2. **The live-size cohort** (v78+, clip ≤ $5.10): n=73, NET −$37.96, ex_net −1.65pp CI [−10.85,+10.35] — needs n ≥ 150 (~14 days at 6 settled legs/day).
3. **The blacklist** should not be re-opened on any sample smaller than **n ≥ 400 distinct blocked bets** with a market-clustered ex_net CI-low > 0 (today: 200 bets, −0.93pp, CI spans zero). That is the refutation bar if anyone wants the flow lever back.

---

## 6. IF YOU WERE NOT HERE

**Leave the blacklist alone and let the pre-registered probe run** — the wall is the lane's largest flow gate, and it took 200 venue-resolved bets to show there is nothing behind it; the only thing a lift would add today is a fee-paying coin at $4.96 a leg. The one action with real expected value is already approved and unapplied: **apply `rec-53cd6edd54b4` + `rec-ae8a4c1cf779`** (one leg per match family; re-bar the probe on a null at 60 families), which costs ~15 min of rule application and is sitting on the bookshelf.

---

## 7. Instrument and one Lane B note

- `scripts/profit-20261228.py` — sections A–G, `--selftest 13/13`, `--fetch` refreshes `data/blacklist-blocked-truth.json` (202 condition-id → winner, keyless clob archive). Reproduces yesterday's residual exactly (n=313, $3,012.01, gross +$6.44, fee $99.36, NET −$92.92), so the two days' numbers are comparable line by line.
- **Lane B, done in this commit:** the mandated base instrument **does run here** — the 2026-12-27 note that `scripts/profit-band-report.py` was broken ("numpy `_core._multiarray_umath`") was an environment artefact, not a repo defect: the Hermes runtime puts a **python3.14 numpy** on `PYTHONPATH` while the repo's `python3` is 3.9. `env -u PYTHONPATH python3 scripts/profit-band-report.py` runs clean (output quoted in §3). Documented in the script's USAGE header. No code change to that instrument.
