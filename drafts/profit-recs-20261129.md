http://localhost:3013/drafts/profit-recs-20261129

# Profit review — 2026-11-29

**The live book's reported +$42 is a −$301 book.** `PaperTrade.realizedPnl` is not fill-aware: a leg stamped `unfilled` *after* it settled keeps the PnL it was given at settlement, so the live era reports +$42.48 (+0.3%) where `bookedPnl()` says **−$300.78 (−2.0%)**. On the capital that actually became a position it is **−4.6%**, and even if every leg the venue tape says could have filled had filled, it is **−1.3%**. All those CIs include zero; the only CI-clean cell carrying real volume is negative — **fills made at the market price, 608 legs / $11,641, −8.6% [−15.2, −1.4]** (the one positive CI-clean cell is 26 unstamped legs).

That is the day: the book has no edge to size, the number the queue has been right-sizing against is 808% phantom, and two load-bearing claims from yesterday's review (mine) do not reproduce. Instrument: **`scripts/profit-fill-basis.py`** (new, `--selftest` 13/13 PASS, `--tape` reads the venue series, `--era 0` for full history), committed with this file. Basis on every line: cost = `simulatedPositionSize` = **dollars at risk**; dedupe first leg per (bot|wallet|market|outcome); live era = `ruleSetVersion ≥ 68`; CIs market-clustered, 2,000 draws. **775 decided live legs, $14,689 committed, 2026-10-27 → 11-29.**

---

## 1. The ledger counts PnL on legs that were never positions

`bookedPnl()` (`src/lib/paper.ts:47`) zeroes a proven-unfilled leg — but it is applied **at settlement**. The fill resolver runs later and stamps `fillStatus` without rewriting `realizedPnl`. Whether a leg books PnL therefore depends on **when the resolver happened to run**:

| unfilled legs, live era | legs | realizedPnl | bookedPnl |
|---|---|---|---|
| stamped **before** settlement | 363 | $0.00 | $0.00 |
| stamped **after** settlement | 42 | **+$343.26** | $0.00 |

- 42 legs, $1,094 of risk, carry **+$343.26** that `bookedPnl()` says is zero — **808% of the live era's reported +$42.48**.
- All-time, the same class is 375 legs / $4,503 → **+$2,269.50 of a reported +$7,403.65 (30.7%)**.
- The reported number is what `src/lib/report.ts` sums everywhere (`t.realizedPnl`), so the EOD print, the ladder progress, the drawdown gate and the rules pass all read the optimistic column.

**This is not a new class** — the `c200-fill-scoreboard-caveat` card measured 68.6% phantom on C-200 in early November, and `profit-ledger-repair-preflight` prices a 233-row restatement. Two things today's read adds: it is **not C-200-specific** (it spans both lanes), and on the live era it **flips the sign**. A restatement is not cosmetic; it moves the book from "flat" to "losing".

## 2. Four bases — and the queue has been reading the first one

| basis | ROI | $ | CI |
|---|---|---|---|
| A realized / committed (what every report uses) | **+0.3%** | +42.48 | [−11.9, +14.2] |
| B booked / committed (what `bookedPnl` says) | **−2.0%** | −300.78 | [−12.6, +11.3] |
| C booked / deployed (only filled + unstamped legs, 370 legs / $6,513) | **−4.6%** | −300.78 | [−27.9, +26.7] |
| D tape-reachable, 100% fill at booked price (725 legs) | **−1.3%** | — | [−14.0, +12.9] |

Per band, booked basis, deployed legs:

- **0.0–0.2**: 72 legs / $2,526 → **−17.0%** [−69.1, +59.7]; ex-top-1 −40.4%, ex-top-3 −57.8%, ex-top-5 **−68.1%**. The loss *deepens* as winners are removed — this is a broad loss, not one bad leg.
- **0.2–0.4**: 147 / $1,767 → **+2.4%** [−23.6, +31.0]; ex-top-5 −11.8%.
- **0.4–0.6**: **2 legs, $6** in 34 days. The band that yesterday's review proposed blocking is already dead in flow (the 0.25× factor saw to it). Card is moot.
- **0.6–0.8**: 125 / $1,405 → **−3.5%** [−18.1, +9.4]; ex-top-5 −7.9%.
- **0.8–1.0**: 26 / $814 → +16.5% [+14.0, +18.8] — but every leg is `fillStatus = NULL` (assumed filled), and all-time the same band is **+0.1% on 1,170 legs**. Do not fund favourites on a 26-leg unstamped pocket.

All-time (`--era 0`, 6,244 legs, $74,559) the shape is the older one and it contradicts the live era: cheap **+28.0% booked (+43.7% deployed)**, 0.2–0.4 +8.0%, 0.4–0.6 **−4.9% [−10.8, +1.1]** on 1,819 legs, 0.6–0.8 +1.9%, 0.8–1.0 +0.1%. **Reported, not resolved:** cheap is the best band over 4 months and the worst band over the last 5 weeks. I am not choosing between them — 72 deployed legs cannot overturn 486, and 486 cannot excuse the last 34 days.

## 3. What the tape says the fills actually were

`prices-history` read as a midpoint (measured 2026-11-18, `profit-fill-tape.py` §1b), 768/775 legs covered:

- **dispatch gap** (mid at dispatch − booked entry): median **+0.17c**, mean +0.33c, only **6.8%** of legs ≥ +1c. We book ~half a tick inside a 1c spread. There is no 1-cent slippage in this data.
- **stamp agrees with tape**: `filled` → 99.4% touched within 24h. `unfilled` → 38.0% touched within **60m** but **91.0% within 24h**. The stamps are a statement about a 60-minute window, not about the leg.
- **tape-reachable book** (every leg the midpoint reached, filled at the booked price): **−1.3%**, and per band cheap −3.5%, 0.2–0.4 −1.6%, 0.6–0.8 −1.5%, 0.8–1.0 +8.6%.
- the `unfilled`-but-touched class specifically (364 legs / $7,250) is **+3.2% [−6.7, +15.4]**.

**Where the profit actually is**: the gap predicts the outcome, and it is not monotone.

| booked vs mid at dispatch | legs | risk | booked ROI |
|---|---|---|---|
| worse than mid (gap < 0) | 108 | $1,767 | −3.9% |
| at mid (0–0.5c) | 586 | $11,192 | **−7.8%** |
| 0.5–1c better | 22 | $449 | **−27.7%** (0 of 22 won) |
| 1–2c better | 30 | $631 | +41.2% |
| ≥2c better | 22 | $577 | +89.2% |

79% of the risk is priced at the mid and earns **−7.8%** (merged 0–1c: 608 legs, $11,641, **−8.6%**); the +$ numbers live in the 52 legs where the booking model gave us a price a cent or more better than the market (merged: **+64.1%**). That is a stale-price artifact of the maker model, and the 0.5–1c pocket (−27.7%, 0/22) sits inside the "deep is better" story and breaks it.

## 4. Three policies that do not work (measured, not argued)

1. **Delay the entry.** The instant-fill class looks terrible in isolation (≤15m: 390 legs / $7,999, **−5.6%**) and the 1–6h class looks great (+12.2%). But that is *selection*: it is the subset the price came back to, not something a delay buys. Actually delaying entry is measurable and worse — **+5m −2.2%, +30m −3.1%, +120m −0.8%** (S8, 768 legs). Withdraw.
2. **Bid deeper.** +89.2% on ≥2c-deep fills is 22 legs and the adjacent bucket is a 0/22 loss. No gradient, no proposal.
3. **Rest the order longer.** 91% of "unfilled" legs are reachable in 24h, but that is also selection — the legs that come back to us are the ones that recover, and we cannot choose to be filled only on those. Same test as (1) refutes it.

## 5. The edge itself decayed, on both sides of the fill

The 2026-11-03 read had filled legs at **+24.3%** and unfilled at **+25.7%**, and correctly concluded "not adverse selection". Today: filled **−17.4% [−49.5, +27.7]** (176 legs), unstamped **+12.7%** (192 legs), tape-reachable unfilled **+3.2%**. Both sides lost 20–40pp. That is not a fill problem, and it is not a band problem: it is the copy signal itself, over 34 days, earning nothing at fair value.

---

## Recommendations (ranked by expected value)

### R1 — LANE B, done in this commit + one restate proposed. Put the ledger on the fill-aware basis before anything else reads it.
- **Hypothesis:** the reported live-era PnL is phantom-inflated and sign-flipped: +$42.48 reported vs −$300.78 booked, because late `unfilled` stamps do not re-book the leg.
- **Measurement:** `scripts/profit-fill-basis.py` §S1–§S3 (this commit). 42 live legs / +$343.26; 375 all-time legs / +$2,269.50; the 2×2 by stamp timing.
- **Decision rule:** restate a leg when a **re-run of the resolver on its own 60m evidence** returns `unfilled`; leave it alone when the tape clears 60m. That gate is not optional — **14 of the 42 live phantom legs touched inside 60m** (36 of 42 within 24h), so a blanket zeroing would delete real PnL. The re-verification loop already exists in `scripts/c200-link-missing-impact.ts`; this is its input.
- **Refutation:** if ≥60% of the 42 (or 375) re-run to `filled`, the phantom class is smaller than measured and the restate is cancelled. My tape split (14/42 at 60m) is the boundary, so this is a live coin-flip on the exact size — the *direction* is not.
- **Expected effect:** the headline stops overstating by 30.7% all-time / 808% live and the ladder is re-derived at **−$301 over 34 days** instead of +$42. No PnL changes; the number every other decision multiplies by does. **Cost: 1h** (restate), 0h (instrument, shipped).

### R2 — LANE A, verdict: **no band gets more clip.** Hold every sizing card in the queue.
- **Hypothesis:** adding clip to any band raises expected loss, because no band has a deployed-basis ROI whose CI excludes zero and the largest band is negative on every honest basis.
- **Measurement:** §S3/§S7 (four bases, per band), §S5 (tape-reachable book), and the all-time contradiction in §2.
- **Decision rule:** release clip to a band only when its **booked/deployed ROI has a market-clustered CI lower bound > 0 on ≥150 deployed legs**, or its tape-reachable ROI is ≥ +10% with a CI excluding zero. Today: cheap fails on 72 legs and −17.0%; 0.2–0.4 fails on 147 legs and a CI of [−23.6, +31.0]; 0.6–0.8 fails; favourites have 26 unstamped legs and a +0.1% all-time base rate.
- **Refutation:** any band clearing that bar → the hold is wrong and that band gets the clip. Also: 150 forward deployed legs in the cheap band at ≥0% with a CI excluding zero withdraws the specific objection to cheap, which is the band the book puts 46.8% of its risk into.
- **Expected effect:** it prevents ~$450/day of risk from being scaled into a −4.6% book. **Cost: 0h** (no field to build).

### R3 — LANE B, corrections to the 2026-11-28 review (mine), in this commit.
- **Correction 1 — "9.8% of resolved notional is void and booked as losses" is wrong.** All 319 zero-PnL resolved legs are `fillStatus='unfilled'`; **319 of 319**. There is no void/refund class in this book. The "refund escape" that was said to explain why favourite bands earn (7.4% loss share) does not exist: that was a **no-position share**. Every hit-rate table that split win/loss/void must be re-read as win/loss/**never a position** — 52–58% of legs in the 0.0–0.2, 0.2–0.4 and 0.6–0.8 bands.
- **Correction 2 — the "+1c cliff" is not a description of our fills.** Measured median dispatch gap is **0.17c**, mean 0.33c, 6.8% of legs ≥ +1c; repricing at the measured mid moves the live book from −2.0% to **−1.6%**, not to −42.9%. The 11-28 ladder applied a uniform 1c to a population in which half the capital was never deployed, including legs booked at 0.01–0.05 where a cent is a 20–100% price move. The instrument was right; the input was invented.
- **Correction 3 — the 0.8–1.0 "+16.5%" live result is 26 unstamped legs**; all-time the band is +0.1% on 1,170 legs. It is a pocket, not a band.
- **Cost: 0h.**

---

## IF YOU WEREN'T HERE:

I would restate the ledger to the fill-aware basis before the next `update:rules` pass, and re-derive the ladder from **−$301 over 34 days** instead of +$42 — because every sizing card in the queue, including the cheap-band 2× factor, was argued on a PnL column that is 808% phantom on the live era, and the honest book has no band that clears zero.

---

## What I could not measure, stated as negatives

- **No band clears zero on a basis I trust.** The strongest available cell is 0.2–0.4 at +2.4% (CI [−23.6, +31.0], 147 legs). That is not a fundable edge; it is the absence of a measurable one.
- **STANDARD still has no fill verdict** (every STANDARD leg is `fillStatus = NULL`, treated as filled). $2,915 of the $6,665 raw filled-or-unstamped risk is assumed, not measured.
- **The phantom class's true size is unresolved** — 14 of 42 legs touch inside 60m, so a restate will move the live book somewhere between −$300 and the reported +$42. I have priced the direction, not the final figure.
- **The 4-month → 5-week reversal (cheap +43.7% → −17.0%) is unexplained.** Either the wallet cohort decayed or v68 changed the composition. At 72 deployed legs I cannot separate them, and I did not want to pick the flattering story.
- **Not re-tested today:** exit policy (v70 retirement stands), gate tuning (closed NO-CHANGE), the λ̂ and tenor cards (unchanged). Nothing applied. No RuleSet read or write, DB `mode=ro`.
