http://192.168.1.10:3013/drafts/profit-recs-20261225

# The $5 sub-0.20 cap you approved on 12-22 is not the size that books — the band map re-inflates it to $17.37, and that band is the whole of the last week's loss

**Date:** 2026-12-25 07:45 CST · **RuleSet in force:** v82 (created 12-23 02:02:01Z, unchanged 54 h) · **Instrument:** `scripts/profit-20261225.py` (committed with this file, **14/14 self-checks PASS**) · **Entry:** 1
**Basis (unchanged):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); gross = `realizedPnl` (GROSS of fee); fee = `COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0)`; NET = gross − fee; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = openedAt; level = one deduped leg; CI = market-clustered bootstrap 2,000 draws seed 7; excess = hit% − mean entryPrice in pp; hurdle = mean rate·p·(1−p); ex_net = excess − hurdle.

---

## 0. The one paragraph

**The cap you approved 3 days ago to stop the lane's worst bleed is a cap on an intermediate variable.** `score-trades.ts:1143` clamps the decision size 10.00 → 5.00 and logs `[BAND-CLIP]`; `openPaperTrade` then calls `mapBankroll200Size` (`src/lib/paper.ts:211`), which maps that $5.00 → $4.962 and multiplies the sub-0.20 branch by `c200LongshotBandFactor` **3.5** → **$17.37 booked**. All **3/3** post-v81 sub-0.20 legs booked $17.37 (3.47× the cap; 1 resolved unfilled, 2 open). In 0.20–0.40 the band map is ×1.0, so the same clip binds perfectly (23/23 post-v81 legs at $4.96). **The band this misses is the whole of the last week's loss:** the five settled sub-0.20 legs opened 12-19…12-22 (all $20.00, the pre-v81 clamp ceiling, all wallet `0x52b7fc8a`, all dota2) **all lost −$100.00**; last-7d settled filled non-swarm NET is **−$76.30** and excluding those five it is **+$28.05**. Scale those five to a binding $5 clip and the week moves **+$75.00** (−$76.30 → −$1.30). **The pre-registered read that is supposed to decide the cap is at 0/30 filled legs and is sized 3.47× what it was registered at.** Everything else is flat: residual book 287 legs / $2,865.63 / NET **−$10.99** (−0.4%), excess +0.15pp, ex_net −0.86pp CI [−4.87,+5.67] against a 1.01pp fee hurdle, and **no band's ex_net CI excludes zero**. One Lane A ask; nothing else moves.

---

## 1. The measurement

**Residual book (live-era, deduped, filled, clip<$90, non-swarm; swarm is the re-keyed cell and is reported separately):**

| cell | n | cost | gross | fee | NET | netROI | ex_net CI |
|---|---|---|---|---|---|---|---|
| non-swarm | 287 | $2,865.63 | +$82.88 | $93.87 | **−$10.99** | −0.4% | −0.86 [−4.87,+5.67] |
| swarm | 52 | $663.13 | −$256.52 | $24.23 | −$280.75 | −42.3% | −10.54 [−19.71,+2.53] |
| all | 339 | $3,528.76 | −$173.64 | $118.10 | −$291.74 | −8.3% | −2.33 [−5.87,+3.33] |

**By band (non-swarm, n and NET over dollars at risk; the CI is on hit−price−hurdle):**

- 0.00–0.10: n=11, $222.37, NET **+$67.84** (+30.5%), ex_net **+2.25pp** CI [−6.9,+20.87] — 1 winner out of 11
- 0.10–0.20: n=26, $532.33, NET **−$21.66** (−4.1%), ex_net **+0.59pp** CI [−11.23,+16.7]
- 0.20–0.40: n=131 (**41% of cost**), $1,171.34, NET −$22.11 (−1.9%), ex_net **−0.99pp** CI [−7.59,8.58]
- 0.40–0.60: n=28, $107.02, NET −$22.88 (−21.4%), ex_net −4.78pp CI [−22.07,14.71]
- 0.60–0.80: n=91 (**29% of cost**), $832.57, NET −$12.18 (−1.5%), ex_net **−0.28pp** CI [−8.52,10.17]

**Lane split inside the two big bands:** 0.60–0.80 short-TTR n=84, $801.16, NET −$24.36 (−3.0%), hit 66.7% vs px 68.2 → ex **−1.52pp**, ex_net **−2.58pp** CI [−11.67,8.44]; 0.60–0.80 main n=7, $31.40, +$12.18, ex_net +27.26pp CI [25.27,32.66] (7 legs, not a sample). 0.20–0.40 short-TTR n=106, $851.80, NET −$23.71 (−2.8%), ex_net −0.82pp CI [−8.44,9.35].

**copyScore is still not monotone:** cs 70–80 n=41, $385.59, NET **−$148.37** (−38.5%), ex_net −9.73pp CI [−21.63,5.08]; cs 60–70 +$110.17 (+14.2%); cs 80–90 −$2.45 (−0.6%), ex_net +8.33pp CI [−3.34,21.24]. Nothing here is a proposal — it is the same warning as yesterday.

**Forward:** post-v81 settled n=17, cost $84.35, NET **+$15.48** (+18.4%, 4 main/15 short-TTR); post-v82 n=15, $74.43, NET +$10.74. Clean main-lane filled legs last 5d/7d/14d = **2/7/33** (the amended bar's supply; the bar itself is live and not re-opened here). Open: C-200 4 legs / $49.62 (mtm −$0.17); STANDARD 262 / $2,818.68 (mtm −$443.50, paused at cap).

---

## 2. The finding: the cap is applied before the band map

**The arithmetic the code performs** (§A, derived from the live RuleSet and verified against the booked rows):

- short-TTR sub-0.20: decision **$10.00** → `c200BandClipCaps` min($5.00) → **$5.00** → `mapBankroll200Size` linear map 0.2+((5.00−0.25)/(20.00−0.25))·19.8 = **$4.9620** → × `c200LongshotBandFactor` 3.5 = **$17.37** booked.
- short-TTR 0.60–0.80: same clip $5.00 → map $4.9620 → × `shortTtrPremiumBandFactor` 2 = **$9.92** booked. This one is a deliberate, separately decided multiplier (v80, apr-rec-548bba4ef769) — reported, not proposed.
- 0.20–0.40: clip $5.00 → map ×1.0 = **$4.96** — cap binds, 23/23 post-v81 legs, 0 above $5.05.

**Post-v81 evidence (3.1 days, every C-200 leg):**

- px 0.00–0.20: **3 legs, all $17.37 (3.47× cap)**, 0 filled — `dota2-navi-ch1` 12-24 16:49 @0.1433 (unfilled, resolved $0), `dota2-v2-yes` 12-24 17:55 @0.1883 (unfilled, open), `dota2-kalmy-navi` 12-25 02:10 @0.1733 (unfilled, open); journal size 10.00 on all three.
- px 0.20–0.40: 23 legs, all $4.96, 18 filled, NET +$15.48.
- px 0.60–0.80: 3 legs — $9.92, $9.92 (short-TTR) and $4.49 (main), 1 filled.

**What the cap governs (v68+, filled, settled, non-swarm, px<0.20):** n=37, cost **$754.70**, gross +$81.94, fee $35.76, **NET +$46.18 (+6.1%)**, hit 13.9% vs px 12.3 = +1.63pp, ex_net +1.10pp CI [−8.18,+12.96]. **36 of 37 legs booked >$5.05** ($749.73 = 99.3% of the band's cost carries sizes the cap was meant to stop). Scaled to $5.00 those 36 legs cost $180.00, gross +$23.82, fee $8.35, **NET +$15.47** — i.e. the cap, where it is defeated, is the difference between $51.34 and $15.47 of realised P&L on the same 36 legs. That is the honest shape of this: the band is 5 winners in 37 legs against a 12.3% price, so its edge is a fat tail, not a measured probability; capping it costs ~$0 in expectation and removes $12.37 of tail per leg.

**The last seven days (§C3):** settled filled non-swarm n=48, cost $302.50, gross −$65.58, fee $10.72, **NET −$76.30** (−25.2%), ex_net +1.34pp CI [−10.91,16.12]. The five sub-0.20 legs inside it — all $20.00 booked, all −$20.00 realised, all `0x52b7fc8a`, all dota2:

| opened | px | booked | realised |
|---|---|---|---|
| 12-19 12:31 | 0.1933 | $20.00 | −$20.00 |
| 12-19 12:53 | 0.0644 | $20.00 | −$20.00 |
| 12-20 12:54 | 0.1733 | $20.00 | −$20.00 |
| 12-20 21:53 | 0.1333 | $20.00 | −$20.00 |
| 12-22 10:11 | 0.1033 | $20.00 | −$20.00 |

Excluding them the 7-day book is **n=43, cost $202.50, NET +$28.05**. At a binding $5 cap the 7d NET would be **−$1.30** (+$75.00).

**The pre-registered read that decides the cap (§C4).** rec-471f07be55d0 (approved 2026-12-22 10:15Z) chose a probe **cap** over a block precisely so that "30 filled sub-0.20 legs at the current clip" could still be observed. Clock today: **3 legs, 0 filled, 3 unfilled, 3.1 days elapsed.** At the post-v77 fill share (7/10 = 70%) 30 filled legs is **~44 days**; at the lifetime share (57/229 = 25%) **~125 days**. Because the 3 legs on the clock book $17.37, the read would be answered on legs at 3.47× the registered clip — the size field the approval was built around is not what the book records.

---

## 3. Recommendation

### R1 (Lane A — the only ask) — make the approved $5 sub-0.20 cap the size that books

- **Hypothesis.** The v81 cap governs the input to `mapBankroll200Size`, not the booked clip, so a short-TTR sub-0.20 leg books $17.37 instead of the approved $5.00 — and that 3.47× gap, not the band's truth, is what produced the last week's loss.
- **Measurement.** `scripts/profit-20261225.py` §A (the derived sizing chain from the live RuleSet), §C1 (all C-200 legs since v81 by band, booked size vs the cap), §C2 (the 37-leg live-era sub-0.20 population and its $5 counterfactual), §C3 (the last-7d book and the five $20 legs), §C4 (probe clock and fill share); reads `prisma/dev.db` mode=ro and the RuleSet rows only.
- **Decision rule.** Apply if any post-v81 leg in a v81-capped band books above cap × 1.05. Today: **3/3 sub-0.20 legs at 3.47× cap**, 0/23 in 0.20–0.40. Fix: one field — **`c200LongshotBandFactor` 3.5 → 1.0** for the probe window (a short-TTR sub-0.20 leg then books $4.96, and no other band reads that field on a capped leg: `c200MainPathMinEntryPrice` 0.20 blocks main-path sub-0.20 entries). If the operator prefers to keep the 3.5 for a later re-open, the equivalent structural fix is to move the clip **after** `mapBankroll200Size` (`src/lib/paper.ts:211`) instead of before it (`scripts/score-trades.ts:1143`). Nothing else in the cut. Revert: field back to 3.5 (or `git revert` the ordering patch).
- **Refutation.** (i) The mechanism is wrong if the next 10 sub-0.20 legs book ≤ $5.05 without the change. (ii) The **size** direction is wrong if the 30-filled-leg read the approval pre-registered comes back with clustered excess CI low > 0 (keep-if-negative was the bar) — in that case the cap reverts and the factor returns to 3.5. The read as of today: 0/30 filled.
- **Expected effect on profit.** ~Ø in expectation: the band's post-v68 ex_net is +1.10pp CI [−8.18,+12.96] on n=37, so moving $12.37 of stake per leg off a distribution indistinguishable from zero costs ≲$0.15/day and removes $12.37 of downside per leg (3 legs in 3 days → ~$37 of open risk at the unfilled ones today). **Realised counterfactual: +$75.00 over the last 7 days** (the whole week's −$76.30 is five $20 legs that all lost). It also makes the pre-registered read run at the size it was registered at, instead of at 3.47×.
- **Cost.** ~1 hour: a one-field apply script (pattern: `scripts/apply-vNN-*.ts` with `--revert`) plus a unit test asserting a short-TTR priced 0.15 books ≤ $5.05 after the change.

---

## 4. Watch items (no proposal)

- **The 0.60–0.80 short-TTR ×2 premium has no clock and the cell is 28% of the residual book's cost.** It reads ex_net −2.58pp CI [−11.67,+8.44] on 84 filled-settled legs at exactly the current size ($9.92 = map(5.00)×2), hit 66.7% vs px 68.2. The 30-day all-intent basis that funded the ×4 (+8.72pp CI [+2.77,+14.36] on 12-14) does not reproduce on this basis, but the CI includes zero and the population differs → **no proposal**. Unlock: the card `lane-scoped-band-factors` already carries the open "premium factor 2.0" question; the read that would settle it is 100 filled post-v68 legs in that cell (1 filled leg since the ×2 was set on 12-22).
- **cs 70–80 is still the worst dollar cell** (−$148.37, −38.5% NET, n=41, ex_net −9.73pp CI [−21.63,5.08]); same warning as yesterday, no lever.
- **The five $20 legs were all one wallet** (`0x52b7fc8a`, dota2, short-TTR). Live-era that wallet is 61 legs, NET −$51.13 (−10.1%), hit 29.5% vs px 28.8 — ex_net −0.25pp, CI spans zero. No wallet-level rule is supported by that record; it is a note for whoever next proposes one.
- **Standing baseline not re-litigated:** gate tuning exhausted; STANDARD exit-rule replay is a recorded NULL; stale exit neutral on the live-era book (21 legs, hold-vs-realised delta −$0.09); the amended main-lane bar (apr-rec-21c3aa023054, approved 12-25 01:12Z) is live and accruing at 0.40 clean legs/day (2 in 5 d).

## 5. IF YOU WEREN'T HERE

Make `c200LongshotBandFactor` 1.0 for the probe window so the $5 cap you approved on 12-22 is the clip the book records — it is the only size on the book that is running 3.47× the rule, and it is the five legs that make up the entire last week's loss. Leave everything else running.

QUEUED: rec-51b9d2983c5c (A) — make the approved $5 sub-0.20 cap the size that books (c200LongshotBandFactor 3.5 → 1.0, or clip after the band map): 3/3 post-v81 sub-0.20 legs booked $17.37 = 3.47× the cap; those $20 legs are the whole of the last week's −$76.30
