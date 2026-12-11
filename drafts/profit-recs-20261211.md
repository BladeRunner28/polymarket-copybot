# Profit review — 2026-12-11 · the band ROI is a wallet trade

**Basis (on every line):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**, not
shares × price); OUTCOME = held to settlement (held token == `OutcomeReview.finalOutcome`, last
review wins); EXIT = `PaperTrade.realizedPnl` (the ledger/dashboard basis — printed alongside so the
two cannot be confused); fee = 5%·(1−p) of dollars at risk, netted; dedupe = first leg per
(bot, wallet, market, outcome); CI = **event-family** bootstrap, 4,000 draws, 2-token and 3-token
slug families both printed because the family rule is a heuristic; lane =
`DecisionJournal.reasonsJson` contains `Short-TTR lane`; window = the modern era,
`openedAt ≥ 2026-11-15` (26.0 days).

Instruments committed with this file, in the same commit:
`scripts/profit-wallet-cross-20261211.py` (new) and a `--cross` mode added to the standing
`scripts/profit-band-report.py`. Nothing applied. No RuleSet row touched. Read-only
(`mode=ro&immutable=1`).

---

## The finding: the card we approved is priced on bets we never placed

On 12-09 and 12-10 this reviewer proposed — and the operator approved — a LANE A reallocation:
**cap 0.20–0.40 at $5, double 0.60–0.80.** The argument was a *band* argument: move risk out of a
−18.6% cell into a +9.1% cell. Two things were never asked: **is the band the dimension that
separates those cells**, and **does the difference survive on the money we actually put down**.

**1. The −18.56% mid-band is the price of intents we never bought.** The 0.20–0.40 cell is
−18.56% on $1,904.91 of *intents*; only **$418.89 (22%) was ever filled**, and on filled legs the
same band is **−8.22%** (EXIT: −2.66%). The card's supporting statistic — the paired test
(0.60–0.80 minus 0.20–0.40, family-clustered) — is **+27.7pp, CI [+4.8, +50.2]** on the intent
population (it excludes zero, as printed on 12-10) and **+15.6pp, CI [−38.9, +62.1]** on filled
legs (it does not). Policy is funded in fills. The pair that licenses the card is a statistic about
legs the bot declined to buy.

**2. Within the band, the sign belongs to the wallet.** Filled lane, held to settlement:

| cell | n | risk | OUTCOME | EXIT |
|---|---|---|---|---|
| **0x885ffd** 0.20–0.40 | 18 | $174.53 | **+16.71%** | +20.13% |
| other wallets 0.20–0.40 | 25 | $244.35 | **−26.03%** | −18.94% |
| **0x885ffd** 0.60–0.80 | 32 | $317.57 | **−3.94%** | −5.80% |
| other wallets 0.60–0.80 | 17 | $163.70 | **+29.27%** | +30.91% |

Both bands flip sign between the wallet that supplies **68% of lane intents and 59% of filled
dollars** and everyone else. That is not a price effect; it is a composition effect. The band table
— the instrument that produced the card — cannot see it.

**3. The basis-free column agrees with the wallet, not the band.** Hit rate minus mean entry price
(break-even hit rate *is* p, so this needs no cost basis at all):

- 0x885ffd 0.60–0.80: **hit 68.8% vs mean p 0.692 → −0.4pp** (n=32). Its favourite cell is
  break-even **before** the fee. It is the largest flow in the band and it has no edge there.
- 0x885ffd 0.20–0.40: **+6.7pp** (n=18); 0x885ffd <0.20: **+4.3pp** (n=13). Its edge is entirely in
  the cheap bands.
- The mid-band "leak" is two wallets: 0x14767d **−29.3pp** (0-for-5 at 0.29) and 0x80896d **−28.4pp**
  (0-for-3). Eight legs, no wins.
- 0xd29312 is the opposite: **+7.6pp** mid (n=8), **+18.0pp** favourites (n=7) — 12% of intent risk.

**4. Priced as a resize of the legs it would have touched, the card is worth half what I claimed.**
12-10 priced it by extrapolating band edge over reallocated notional: **+$4.0/day**. Applied leg by
leg (each leg's dollars scaled, PnL recomputed):

- OUTCOME: base **+$281.82** → cap **+$12.06**, ×2 **+$35.40**, combined **+$47.46 = +$1.82/day**.
- EXIT (ledger basis): base +$318.82 → cap **+$0.61**, ×2 **+$32.19**, combined **+$32.80 = +$1.26/day**.
- Split: **0x885ffd −$29.63**; **other wallets +$77.09**.

So the card is, mechanically, *"shrink the big wallet, grow the small ones"* executed through a
band proxy. The cap takes $17 out of the one wallet that is positive in the mid band; the ×2
doubles the band in which that same wallet sits at −0.4pp.

**5. And the wallet ranking does not persist, so the proxy cannot be swapped for the real thing.**
This matters because the tempting follow-up ("size by wallet, not by band") is the obvious repair:

- corr(prior per-leg ROI → next leg ROI) = **−0.314**, 71 pairs. Negative: wallets revert.
- Wallets rankable (n≥3) in **both** halves of the era: **2** (0x885ffd +0.21→+0.12, 0xd29312
  +0.38→+0.47).

A cross-sectional wallet rule cannot be fitted on two names, and the only two that span both
halves both stayed positive — which is not a sample you can act on. **The wallet-scoped cut is
hindsight, and I am not proposing it.** `walletQualityInSize` is 0 in v75; this read says leave it.

## The licence line: nothing else in this book is measurable enough to resize

The lane's own level, filled and held to settlement: **n=111, $1,280.15, +$281.82 (+22.01%)**,
event-family CI **[−23.6, +77.9]** (87 clusters; 3-token family [−25.3, +76.9]). Ex-top-2
**−8.94%**; ex-top-3 −17.50%.

That number includes zero by 23 points on the low side. It is not a licence to *increase* any
clip. The only cells in the book whose CI excludes zero are losses: the Kelly main path
(−66.93% booked, n=19, CI [−95.5, −12.0] on the 21 labelled intents, measured 12-09) and the mid
band's *intent* population — which is not where the money is.

## State: the halt is approved for the third day and the path traded three times this morning

- Active RuleSet **v75**, unchanged since 12-03: `kellyEnabled=1`, `kellyMaxSizeUsd=25`,
  `c200BandSizeFactor=0.5 (0.6–0.8)`, `c200BandClipCaps=''`, `walletQualityInSize=0`.
- Main-path copies since the 12-09 approval: **4, $72.00** — and **three of them today**:
  `dota2-lynx-modus-2026-12-11-game1 $18 @0.075` (10:55Z), `dota2-konca-xtreme-2026-12-11-game1
  $18 @0.345` (11:17Z), `dota2-lynx-modus-2026-12-11 $18 @0.295` (12:34Z). Two legs on one match.
- C-200 settled **7d = −$91.05** (rung $250/day needs +$1,750); 24h = −$9.97.
- This ask is already on the page as **`apr-rec-35709a276803`** (pending). Not re-raised — a second
  copy of the same decision is noise, and the page already carries fresher evidence than mine.

## Closed doors (so the next reviewer does not reopen them)

- **Flow / drift gate:** closed 12-10 (loosening admits a losing population). Not touched today.
- **Exit policy:** closed 12-10 (realised vs hold; only the mid band's exit earns, gap −5.56pp).
- **Maker-vs-taker:** closed 11-18 (+0.7pp, bar was ≥5pp on ≥200 legs).
- **dota2 into `c200Blacklist`:** tempting (BANKROLL_200 dota2 = 36 legs / $800.42 / **−$477.17**
  modern, 19 of them the Kelly path) but **refuted by its own population**: the lane's 11 *unfilled*
  dota2 intents priced at decision would have made **+$148.83**, against **−$28.94** on the 8 that
  filled. Sign disagrees by fill status; n=8. No case. The Kelly halt removes the −$409 anyway.
- **Clip escalation:** the lane's family CI includes zero (§ above). Not licensed.

---

## Recommendations (ranked by expected value; Lane A = propose only)

**R1 — LANE A — Execute the pending Kelly halt (`apr-rec-35709a276803`).**
*Hypothesis:* the main path's admission is anti-predictive, so every hour it stays enabled costs
the measured rate — and it is still trading (3 legs, $54, in the last 2.5 hours).
*Measurement:* `scripts/profit-wallet-cross-20261211.py` §6 (live RuleSet + main-path copies since
the approval) and `scripts/profit-capital-clock-20261210.py` §2/§5 (main filled n=19, realised
−66.93%, hold-to-settle −70.74%).
*Decision rule:* `kellyEnabled=0` in the active RuleSet, **or** a lane-scoped skip with zero
main-path copies in 24h. If neither by the next review, mark the card DECLINED and stop carrying it
— an approval that never applies is worse than a decline, because the loss keeps booking.
*Refutation:* a forward cohort of ≥25 filled main-path legs with hit ≥ break-even − 2pp withdraws
the halt.
*Effect:* **+$6.5/day** at the post-v75 clip, **+$32/day** at the era's average clip.
*Cost:* 0h operator (one rule field, or one skip branch).

**R2 — LANE A — Apply only the $5 cap half of the band card; HOLD the ×2 half.**
*Hypothesis:* the cap is a loss-cut on a cell that is negative on both bases (0.20–0.40 filled:
−8.22% OUTCOME / −2.66% EXIT, n=43) and needs no edge claim; the ×2 is an *increase* in a cell whose
band CI-low is 0.0pp, whose filled-basis pair CI includes zero, and whose 68%-of-flow contributor
sits at −0.4pp hit excess.
*Measurement:* `scripts/profit-wallet-cross-20261211.py` §1 (licence), §2 (wallet split), §2b (pair
by wallet and basis), §4 (the card priced per leg).
*Decision rule:* cap now. Apply the ×2 only when the forward 0.60–0.80 **filled** cohort reaches
**n≥60 with family-CI-low > 0** *and* 0x885ffd's own excess in that band is **≥ +3pp** — both, not
either. Restore the 0.20–0.40 band if its forward filled cohort (n≥40) returns > 0.
*Refutation:* if forward filled 0.60–0.80 (n≥60) has CI-low > 0 and the wallet cross shows the same
sign for the top wallet and for the others, the band dimension is identified after all — apply the
×2 immediately and this recommendation was over-cautious.
*Effect:* **+$0.46/day** (cap) instead of +$1.82/day (both); the $1.36/day given up is the price of
not doubling an unproven cell. On the EXIT basis the cap alone is +$0.02/day.
*Cost:* 0h.

**R3 — LANE B — APPLIED THIS RUN — the band report can no longer print a band ROI without its
wallet decomposition.**
*Hypothesis:* the band table was the instrument that produced the card, and a band ROI is not
identified when different wallets supply different bands; adding the cross makes the confound
visible at the moment of reading rather than a review later.
*Measurement:* `python3 scripts/profit-band-report.py --cross` — prints, per band, the top-two
wallets and "others" with n, risk, EXIT%, OUTCOME%, hit, mean p and **excess**, on the lane's
modern filled population (n=113 / $1,294.99 as of this run).
*Decision rule:* the cross is part of the standing report from today; any band claim quoted in a
future review must reproduce its cell here.
*Refutation:* if over the next 100 filled lane legs the band cells carry the same sign for the top
wallet and for "others", band ROIs are identified and this column is decoration — remove it.
*Effect:* **$0/day directly**; it is the guard against re-approving a wallet bet as a price bet.
*Cost:* 1h (written, run, and installed in this commit).

**IF YOU WEREN'T HERE:** I would apply the Kelly halt. It is the only line in this book whose loss
CI excludes zero, it has been approved three times, and it has traded $54 this morning while the
approval sat. Everything else measured today is either inside its own confidence interval or is a
wallet bet wearing a price label.

## Reported contradictions (not quietly resolved)

- **"R2 is worth +$4.0/day" (12-10 draft, my own claim).** Reproduces at **+$1.82/day** (OUTCOME,
  per-leg resize) and **+$1.26/day** (EXIT). The 12-10 figure extrapolated band edge over
  reallocated notional; the per-leg compute is the direct one. The claim was overstated ~2.2×.
- **"The pair test excludes zero" (12-09 and 12-10).** True on **intents**
  (+27.7pp, [+4.8,+50.2]); false on **filled** legs (+15.6pp, [−38.9,+62.1]). Both are true of the
  same 26 days; only one of them is money.
- **"The lane books +22% and has one reliable engine."** It books +22.01%, and its family CI is
  **[−23.6,+77.9]**. There is no CI-separated engine in this book; there is one CI-separated loss.
- **12-10's 0.60–0.80 filled cell reads +9.64% / 0.20–0.40 −7.08%; today +7.36% / −8.22%.** Same
  method, more legs and labels. Direction unchanged; magnitude moved by one resolved leg.
- **`c200Blacklist`/`standardBlacklist` were checked for a defect and are clean.** The gate compares
  slug prefix to slug prefix (`src/lib/market-category.ts`), dota2 is STANDARD-only by design, and
  the C-200 lane is deliberately allowed it — the measured reversal of that design note is in the
  closed-door list above, not a bug.

## Reproduce

```
python3 scripts/profit-wallet-cross-20261211.py      # §1 licence §2 wallet split §2b pair
                                                     # §3 excess §4 card priced §5 persistence §6 state
python3 scripts/profit-band-report.py --cross        # the standing band report + wallet cross
python3 scripts/profit-capital-clock-20261210.py     # §2 main path, §5 live state (unchanged)
```

Both new/edited files read `prisma/dev.db` with `mode=ro&immutable=1` (the band report opens it
read-write by habit but issues SELECTs only). No RuleSet row, no PnL mutation, no `apply-v*`.

## Raised to the approvals inbox (this run)

- `rec-7d41ce64b3ea` (A) — APPLY the $5 cap on 0.20–0.40 and HOLD the ×2 on 0.60–0.80 (R2; raised
  as a 3-way PICK so a click records an answer). The Kelly halt (R1) is already pending as
  `apr-rec-35709a276803` and was **not** duplicated. R3 is a Lane B repair, applied and committed
  here.
