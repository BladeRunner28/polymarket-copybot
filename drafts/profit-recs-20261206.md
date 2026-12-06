# Profit review — 2026-12-06

**Both rules the daily report put on the table yesterday are aimed at a book that no longer
exists. 83% of the dota2 loss and 79% of the 13:00-ET loss are legs in the ≥$60 clip class that
v74/v75 already block, and the wallet that produced the rest of the dota2 hole has not opened a
leg since 18 November. The residual — 11 dota2 legs at −4.7% — is not a lane, it is a rounding
error. Meanwhile the whole 11-03→12-05 window is −$127.83 (−0.9%, CI [−11.7, +11.9]) on 731
legs: no edge, and no longer a catastrophe either.**

Cost basis on every ROI line: `PaperTrade.simulatedPositionSize` = **dollars at risk**, never
× `entryPrice`. Level = one trade leg; CIs are **market-clustered** bootstrap (4,000 draws,
seed 20261205), the resample unit being `marketId` because legs inside one market are not
independent. Window = legs whose close/resolve date is ≥ 2026-11-03 (ENTRY hour is taken from
`openedAt`). Instruments: `scripts/vertical-bootstrap.py` and `scripts/profit-capital-day.py`,
both committed with this file; both open the DB read-only; no RuleSet read or write.

---

## 1. The two proposals, and the two numbers that kill them

The 2026-12-05 daily report proposed (a) blacklisting the **dota2** vertical for C-200 and
(b) gating an **overnight 01–05 ET + 13:00 ET** entry block. Both were proposed off a per-leg
ROI with no interval. Here is the same population with intervals, plus the split that decides
whether either is a rule at all.

dota2, C-200, 11-03→now: **53 legs, 52 distinct markets, $1,171 cost, −$600.83 (−51.3%),
CI [−74.5, −19.6]**, ex-top-3 **−$719.45** (worse than the total → the loss is broad across
markets, not three bad bets). On its own that looks shippable. Then:

- **42 of the 53 legs are one wallet, `0x52b7fc8a` — −$592.66 (−59.4%) — and its last open leg
  is 2026-11-18 11:04 ET.** Drop it: **11 legs, −$4.7%.**
- **5 of the remaining legs are $100 clips: $500 cost, −$500 (−100%).** v74 blocks that class
  (`clip ≥ $60`), and v75 cut `kellyMaxSizeUsd` to 25, so it cannot recur.
- Live-clip dota2 (all legs < $60): **48 legs, $671, −$100.83 (−15.0%)**, of which 42 legs are
  the same departed wallet. The tradable residual is **11 legs at −4.7%**.

13:00 ET tells the same story: **37 legs, $923, −$504.90 (−54.7%), CI [−75.2, −25.9]** —
but **5 legs at ≥$60 carry −$400 (−80%)**, and the live-clip cell is **32 legs, $423, −$104.90
(−24.8%)**, with `0x52b7fc8a` again the largest contributor (4 legs, −$217.99).

So the blacklist would remove 163 live legs / $2,103 of flow from the overnight cell (live-clip
−9.4%) and 32 legs / $423 from 13:00, to fix a loss whose dollar weight is a wallet that stopped
trading three weeks ago and a clip class that is already gated. **That is not a category effect;
it is a graveyard plus a closed defect.**

## 2. The hour scan: 22 cells, six "significant", and the two worst hours are not in the proposal

Same window, all 22 populated ET entry hours, market-clustered CI per cell:

- 01:00 −16.8% [−34.8, −1.4] · 02:00 −17.5% [−33.1, −5.2] · 03:00 −9.2% [−23.0, −1.3]
- **13:00 −54.7% [−75.2, −25.9]** · **14:00 −20.6% [−45.1, −4.8]** · **15:00 −33.6% [−64.0, −0.6]**
- best cells: 12:00 +53.8%, 22:00 +51.3%, 10:00 +23.5% (all CIs straddling zero)
- **6 of 22 cells exclude zero at nominal 95%, against ~1.2 expected under the null.**

Six is more than chance, so time-of-day structure is real. But the proposal gates 01–05 and
13:00 while **14:00 and 15:00 are just as negative and are left alone** — which means the chosen
block is not the shape of the effect, it is where the scan happened to look. And the effect does
not collapse into a vertical: within the same verticals, other hours run tennis +44.0% /
question +0.7% while the overnight block runs tennis −2.1% / question −11.9%. A rule needs the
mechanism named; nobody has named one, and 30 days of a 5-hour block is ~35 legs/hour.

## 3. Is the loss in the book we still run? (the decomposition nothing else prints)

35 wallets traded in the window. **24 of them have opened nothing in its final 7 days.**

- ALL: 731 legs, $14,119, **−$127.83 (−0.9%), CI [−11.7, +11.9]**
- LIVE (11 wallets): 561 legs, $9,671, **+$402.98 (+4.2%), CI [−5.9, +16.3]**
- RETIRED (24 wallets): 170 legs, $4,448, **−$530.81 (−11.9%), CI [−35.4, +19.7]**
- the five biggest losers among the retired — `0x52b7fc8a`, `0x17dd123a`, `0xe156c859`,
  `0xc46661a5`, `0x26165df1`, all with zero legs since 11-18 — sum to **−$1,013.17**, i.e. 7.9×
  the whole window's net.

**Read the LIVE row as biased upward, not as an edge.** Dropping wallets after their losses is
exactly how a +4% is manufactured, and the coefficient is not identified. The number to trust is
the whole window: **−0.9%, CI [−11.7, +11.9]** — indistinguishable from zero, which is a
different statement from the −18% that has been circulating and driving "cut the lane" decisions.

By fill class it does **not** become a graveyard story: filled LIVE **−7.8%** on 109 legs
($1,512), filled RETIRED −22.1% on 86 legs ($2,262). The filled class loses in both halves; it
loses ~3× more in the retired half. So "the source has no edge" survives; "the source is
catastrophic" does not.

## 4. The spread question, re-tested and closed (12-03's re-open condition)

The 12-03 review killed a C-200 2c spread cap as wallet-confounded, and pre-registered a re-open
at "a second wallet with ≥30 wide legs and a ≥20pp tight-vs-wide gap". `profit-capital-day.py`
§S10 adds the tests that condition implied: **dose, market concentration, and a wallet jackknife.**

- wide (>2c) filled, clip<$60: **50 legs in 50 markets**, top-3 markets carry **14%** of risk →
  no single-market explanation.
- **dose is not monotone**: ≤1c **+8.1%** (108), 1–2c **+37.0%** (28), 2–3c **−39.6%** (29),
  3–5c **−19.3%** (19), >5c −62.8% (2). A rule keyed to "wide is bad" predicts the 3–5c bucket
  worst; it is the *second-least* bad.
- **jackknife**: the whole wide class is `0x885ffdf360`'s 34 legs (−55.2%); removing it leaves
  **16 legs, +10.6%**. The negative pooled number is one wallet.
- **and the bid does not select wide books anyway**: filled legs are 26.5% wide (>2c) versus
  unfilled 27.5% — a difference of 1pp, i.e. nothing. The adverse-selection mechanism the cap
  was supposed to exploit is not in the spread dimension.

Pre-registered re-open status: **NOT MET** (only `0x885ffdf360` reaches 30 wide legs). The cap is
closed again, now on the identification test rather than the point estimate.

---

## R1 — LANE R. DECLINE both proposals from the 12-05 daily report.

- **Hypothesis.** The dota2 blacklist and the 01–05/13:00 ET entry gate do not address a live
  cause: their measured loss is dominated by one wallet that stopped trading on 11-18 and by
  the `clip ≥ $60` class v74 already blocks, so gating them would remove live flow and fix nothing.
- **Measurement.** `scripts/vertical-bootstrap.py` (§verticals, §HOUR SCAN, §CONCENTRATION,
  §WALLET-LIVENESS), C-200, window ≥ 11-03, 731 legs / $14,119:
  dota2 53 legs −51.3% CI [−74.5,−19.6] but 42 legs / −$592.66 from `0x52b7fc8a` (last leg 11-18)
  and 5 legs at ≥$60 = −$500; live-clip residual 11 legs, −4.7%. 13:00 −54.7% with 5 ≥$60 legs
  carrying −$400 of −$505. Overnight live-clip 163 legs −9.4%. Hour scan: 6 of 22 cells exclude
  zero; 14:00 (−20.6%) and 15:00 (−33.6%) are not in the proposal.
- **Decision rule.** Decline both. Re-open **only** on a forward, clip-normalised (all legs
  < $60), live-wallet-only cohort of ≥300 legs inside the block with a market-clustered CI
  excluding zero **and** a vertical control showing the same verticals are not equally negative
  outside the block.
- **Refutation.** A forward ≥300-leg live-clip cohort in 01–05 ET that reads CI-negative with the
  vertical control satisfied — that is a rule, and this recommendation is wrong.
- **Effect.** Avoids removing 163 live legs / $2,103 and 32 legs / $423 of flow on the strength
  of $900 of already-gated or departed-wallet loss. Realised P&L effect today: **$0** — the win
  is not spending the gate budget and not re-litigating this in three weeks. **Cost: 5 minutes.**

## R2 — LANE A, propose only. RE-BASE the pending exposure cut before it is applied.

- **Hypothesis.** The pending card `apr-rec-aed49ac8b4bc` ("REDUCE C-200 exposure while the
  wallet SOURCE is rebuilt — every size tier negative ex-top-1") rests on a population whose
  losses are concentrated in wallets that no longer trade, so applying it would cut the lane on
  a graveyard while the live filled cohort is −7.8%, not −18%.
- **Measurement.** `scripts/vertical-bootstrap.py` §WALLET-LIVENESS on the same window:
  filled LIVE **−7.8%** (109 legs, $1,512) vs filled RETIRED **−22.1%** (86 legs, $2,262);
  the five retired wallets alone are −$1,013.17 against a −$127.83 window. The card's own
  evidence (221 filled legs, −$916.74) was measured 12-03, before `0x52b7fc8a` aged out.
- **Decision rule.** Withdraw or re-base it: apply a cut only if the **live-wallet, filled,
  clip < $60** cohort is CI-negative at **≥150 legs**. Until then the card's number does not
  describe the book being cut.
- **Refutation.** A live-wallet filled cohort of ≥150 legs with a market-clustered CI excluding
  zero to the downside re-justifies the cut exactly as written, and this recommendation is wrong.
- **Effect.** $0 directly; it prevents a clip/exposure cut being justified by ≈$1,000 of losses
  that the live set did not produce. **Cost: 20 minutes to re-run the card on the live basis.**

## R3 — LANE B, shipped. No third Lane A proposal.

Nothing else on the board clears the $25/day bar, and I will not pad the list: fees are already
queued and unapplied (`apr-rec-937e7b9629ca`), the taker ask is pending
(`apr-rec-e5d35ca086f0`), and the favourite lane is pending decline
(`apr-rec-a0934f6be9bb`). Re-raising any of them would be the fourth copy of the same ask.

**Instrument shipped in this commit (Lane B, read-only):**
`scripts/vertical-bootstrap.py` gains §HOUR SCAN (all 22 ET hours, clustered CI, and an explicit
"how many cells would chance throw" line), §CONCENTRATION + CLIP-COHORT CHECKS (wallet
jackknife, market concentration, and the ≥$60-clip split that decides redundancy), and
§WALLET-LIVENESS (live vs retired wallets, plus fill class × liveness).
`scripts/profit-capital-day.py` gains §S10 (spread dose-response, weekly vintage, leave-one-
wallet-out, and the skip-wide counterfactual), `--selftest` still 6/6. No RuleSet read or write,
no prisma write, DB opened read-only.

---

**IF YOU WEREN'T HERE:** I would decline both of yesterday's entry rules today and spend the
next decision on the only two things that measure live — the fee booking and the taker fill —
because the loss these rules were written to fix is already gone from the flow.

Contradiction reported, not resolved: filled-live is −7.8% (109 legs) while the live set at all
fill classes is +4.2% (561 legs). The gap is the unfilled class (+6.0% on 444 legs, $7,758),
which is PnL on legs with no print — the same phantom-on-every-surface class flagged on 12-04.
I did not net them; the two bases disagree and the unfilled one is not a bet we know we placed.

QUEUED: DECLINE the dota2 blacklist and the 01-05/13:00 entry gate (lane R, rec-ce8e116e50d2)
QUEUED: RE-BASE the C-200 exposure cut on live wallets before applying (lane A, rec-7d1f5a7babd9)
