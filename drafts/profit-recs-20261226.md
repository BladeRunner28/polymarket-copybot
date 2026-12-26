http://192.168.1.10:3013/drafts/profit-recs-20261226

# v83 landed and the cap binds: the book at that size is flat, the era's loss is the pre-cap $20s, and no cell clears a confidence interval — no change

**Date:** 2026-12-26 07:50 CST · **RuleSet in force:** v83 (created 2026-12-26 02:04:43 UTC, `c200LongshotBandFactor` 3.5 → 1, ONE field from v82) · **Instrument:** `scripts/profit-20261226.py` (committed with this file, **14/14 self-checks PASS**) · **Entry:** 39
**Basis (unchanged):** cost = `PaperTrade.simulatedPositionSize` (**dollars at risk**); gross = `realizedPnl` (GROSS of fee); fee = `COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0)`; NET = gross − fee; dedupe = first leg per (bot, wallet, market, outcome) by `openedAt`; clock = openedAt; level = one deduped leg; CI = market-clustered bootstrap 2,000 draws seed 7; excess = hit% − mean entryPrice in pp; hurdle = mean rate·p·(1−p); ex_net = excess − hurdle. Read at 2026-12-26 13:48 UTC.

---

## 0. The one paragraph

**The ask you approved yesterday is live and it does what it said.** v83 is one field (`c200LongshotBandFactor` 3.5 → 1); a short-TTR sub-0.20 leg now books `mapBankroll200Size(5.00)` = **$4.9620** instead of $17.3671, and **3/3** legs opened since it landed book $4.962, 0 above the $5 × 1.05 bar. The last pre-v83 leg (`cs2-lvg-mornin` @0.1633, $17.37, booked 4.5 minutes before the rule) filled and settled **−$17.37** — the exact exposure the 12-25 brief flagged. **The book at the size that now binds is flat:** residual live-era non-swarm n=293, cost $2,912.77, gross +$70.81 (+2.4%), fee $95.67 (**3.3% of cost**), NET **−$24.86 (−0.9%)**, excess +0.38pp, ex_net −0.63pp CI [−4.6,+5.5]. **Since v78 the era's entire loss is the pre-cap size:** n=61 NET −$115.95, of which the **8 legs booked >$5.10 are −$146.05** (all pre-v81 $20 clips, 0 wins) while the **53 legs at the clip that now binds are +$30.10 (+12.0%, ex_net +4.17pp CI [−8.3,+18.3])**. **No cell in the book clears a confidence interval:** 70 cuts at n≥25 over band × score × lane × category × wallet, **0** with a market-clustered CI95 excluding zero in either direction; every band's ex_net CI spans zero. **Reality check that decides the day:** the sidecar books entry **0.38pp below intent on average** (the measured maker credit), so booked excess +0.38pp − 0.38pp = **0.00pp at the decision price** — the whole positive excess is the fill model, and the fee is the whole loss. **No Lane A change is justified.** The measurement that unlocks one is named in §6.

---

## 1. v83 is in force and the cap binds

- **v82 → v83:** one field, `c200LongshotBandFactor` 3.5 → 1. `c200BandClipCaps` still `"0.0-0.2:5,0.20-0.40:5"`, `shortTtrPremiumBandFactor` 2, `shortTtrSizeUsd` 10 — untouched.
- **The derived chain:** decision $10.00 → clip $5.00 → `mapBankroll200Size(5.00)` = **$4.9620** → × 1 = **$4.9620** (was $17.3671 at 3.5). The clamp is applied before the map; with the factor at 1 the intermediate mapping is now the clip.
- **Post-v83 evidence (11.7 h, every C-200 leg, §G):** 6 legs — 3 sub-0.20 at **$4.962** (all filled), 2 at 0.20–0.40 at $4.962, 1 main at 0.6213 booked $4.486 (the 0.6–0.8 band half). No leg books above the cap.
- **The last pre-v83 leg:** `cs2-lvg-mornin-2026-12-25` @0.16332, journal 10.00 → booked **$17.37** at 02:00 UTC (4.5 min before v83), filled and settled **−$17.37**. That is the fifth $17–20 sub-0.20 leg of the era and the only one in the last 7 days.

---

## 2. The book, re-measured at the clip that now binds

**Residual (live-era v68+, deduped, filled, clip<$90, settled):**

- non-swarm: n=293, cost $2,912.77, gross +$70.81 (+2.4%), fee $95.67, **NET −$24.86 (−0.9%)**, hit 42.8% vs px 42.4 → excess **+0.38pp**, hurdle 1.01, ex_net **−0.63pp CI [−4.6,+5.5]**; breakeven entry slippage = **−0.63pp** (i.e. already past it).
- swarm (re-keyed, 0 legs since v83): n=52, cost $663.13, NET −$280.75 (−42.3%), ex_net −10.54pp CI [−19.71,+2.53].
- all: n=345, cost $3,575.90, NET −$305.61 (−8.5%).

**Windows (settled non-swarm, as-of today):** 1d n=4 −$18.73 · 3d n=20 +$2.01 · 7d n=45 −$64.13 (−22.7%) · 14d n=105 −$131.53 (−19.5%) · 30d n=179 +$44.49 (+2.8%).

**Concentration (§H3):** the book is one leg. Ex-top-1 NET **−$291.95** (−10.0% of cost); ex-top-3 −$530.36; ex-top-5 −$701.29; ex-top-10 −$900.26. Top-1 alone adds +$267.09. The residual book is a coin flip around one Nov-27 win.

---

## 3. The era cut: the loss is the pre-cap $20s, not the live size

**Since v78 (rule set in force since 12-17), settled non-swarm n=61, cost $398.81, NET −$115.95 (−29.1%), ex_net +1.07pp CI [−9.75,+14.5]:**

- **clip ≤ $5.10: n=53, cost $251.67, gross +$38.15, fee $8.05, NET +$30.10 (+12.0%)**, ex_net **+4.17pp CI [−8.33,+18.27]**, hit 42.3% vs px 37.1.
- **clip > $5.10: n=8, cost $147.14, NET −$146.05 (−99.3%)**, hit 0.0% vs px 21.3, ex_net **−21.98pp CI [−37.39,−11.65]**. The eight (all of them the pre-v81 $20 sub-0.20 / $19.85 clips that no rule now produces): `dota2-modus-mnsp` 12-17 $19.85, four `0x52b7fc8a` dota2 $20s 12-19…12-22, `nba-den-gsw` 12-25 $9.92 (−$3.41), and the pre-v83 `cs2-lvg-mornin` $17.37 12-26.
- That cell — the pre-cap clip — is the **only CI-excluding-zero cell in the entire book** and the population no longer exists. It is not a lever; it is the receipt for v81 and v83.

**All-era (v68+) at the clip that now binds:** n=100, cost $453.21, NET −$19.52 (−4.3%), ex_net −1.10pp CI [−9.16,+8.4]. The improvement in the v78+ cohort is 53 legs of noise, not yet a result.

**Post-v81 settled:** n=21, cost $121.57, NET −$3.13 (−2.6%), ex_net +5.42pp CI [−13.17,+28.35]. **Post-v83 settled:** n=1, −$5.16.

---

## 4. Edge map — nothing clears

**By band (residual, settled non-swarm; breakeven_slip = the entry-price worsening at which ex_net hits 0):**

- 0.00–0.10: n=11, $222.37, NET **+$67.84** (+30.5%), ex_net **+2.25pp CI [−6.9,+20.87]**, slip +2.25pp (+35% of px) — 1 winner in 11.
- 0.10–0.20: n=28, $554.66, NET **−$44.92** (−8.1%), ex_net −0.84pp CI [−11.67,+14.46].
- 0.20–0.40: n=134 (**41% of cost**), $1,186.23, NET −$9.31 (−0.8%), ex_net −0.22pp CI [−7.21,+9.37].
- 0.40–0.60: n=28, $107.02, NET −$22.88 (−21.4%), ex_net −4.78pp CI [−22.07,+14.71] (all pre-v79; C-200 skips the band).
- 0.60–0.80: n=92 (**29% of cost**), $842.49, NET −$15.59 (−1.9%), ex_net −0.28pp CI [−8.52,+10.17].

**Lane split:** main n=46, NET −$38.13 (−8.1%), ex_net **+7.85pp CI [−3.29,+21.62]**; short-TTR n=247, NET +$13.27 (+0.5%), ex_net −2.19pp CI [−6.66,+4.52]. 0.6–0.80 short-TTR n=85, −$27.77, ex_net −2.58pp CI [−11.67,+8.44]; 0.2–0.40 short-TTR n=109, −$10.91, ex_net +0.12pp; 0.2–0.40 main n=25, +$1.60, ex_net −1.71pp. 0.6–0.80 main is n=7 (+$12.18) — not a sample.

**Category:** dota2 n=108, $836.15, NET −$30.75 (−3.7%), ex_net **+3.42pp CI [−4.97,+13.3]**; nba n=50 +$105.29, ex_net −4.85pp; will n=17 −$43.39, ex_net −19.89pp CI [−36.2,+3.18]; cbb n=12 −$64.85; cwbb n=8 −$73.31; epl n=6 +$115.14. The only cell whose ex_net CI low is above zero is **cfb n=8 (+21.15pp CI [0.55,+41.64])** — eight legs, below every bar.

**Score still not monotone:** cs 70–80 n=43, $395.52, NET **−$143.86 (−36.4%)**, ex_net −8.20pp CI [−20.66,+6.17] — the worst dollar cell; cs 80–90 n=44, −$2.45, ex_net +8.33pp CI [−3.34,+21.24]; cs 60–70 n=86, +$115.03. Same warning as the last two briefs, no lever.

**Wallets:** 0x885ffdf3 n=82 +$64.43 (ex_net −1.22pp); 0x52b7fc8a n=65 **−$69.86 (−13.0%)**, ex_net −0.22pp CI [−10.14,+11.94]; 0x17dd123a n=24 −$39.91; 0xd29312e2 n=21 +$64.45; 0x3231d2d6 n=36 −$34.00.

**The scan (§E):** 70 cells at n≥25 (1-, 2- and 3-way over band, score bucket, lane, category, wallet; ≥5 markets each, market-clustered bootstrap). **0 cells with CI95 low > 0. 0 cells with CI95 high < 0.** The five worst by dollars: cs70–80 −$143.86 (ROI CI [−59.3,+5.4]); cs70–80 short-TTR −$108.18; wallet 0x52b7fc8a −$69.86; cs50–60 short-TTR 0x52b7fc8a −$52.04. None significant.

---

## 5. Capital velocity, fillability, and the two reality checks

**Velocity is not the problem (Axis 2, §F).** Hold of a settled leg: median **0.37 d** (mean 0.52, p75 0.68, p90 1.03, max 7.0) — capital turns 153.6× over the era on 293 legs. Realised **NET $−14.65 per $1,000 of capital-day** (1,697 capital-days): 0.0–0.1 **+$524.63** (n=11), 0.1–0.2 −$105.25, 0.2–0.4 −$18.02, 0.4–0.6 −$340.62, 0.6–0.8 −$27.99. Open book: C-200 **6 legs / $29.30**, avg age 0.2 d; STANDARD **263 legs / $2,827.68**, avg age **137.4 d**, oldest 2026-07-15, MTM −$483.43 — frozen at its v82 cap, paused, and its stale-exit replay is a recorded NULL (hold-vs-realised −$0.09). Capital is not the constraint in the lane that trades.

**Fillability / breakeven slippage (Axis 5).** For every band that carries dollars the breakeven entry slippage is already negative: 0.20–0.40 −0.22pp, 0.60–0.80 short-TTR −2.58pp, 0.10–0.20 −0.84pp. Only 0.00–0.10 has room (+2.25pp, 35% of a 6.5c price) and it is 8% of cost on 11 legs. Nothing in this book can absorb a worse fill.

**H1 — the fee is the loss (§H1).** fee $95.67 = **3.28% of cost** against gross +$70.81 (+2.43%). Mean price 0.42 is where `rate·p·(1−p)` peaks; there is no size, band or wallet cut that changes the sign of a zero-edge book paying 3.3% a leg.

**H2 — the positive excess is the fill model (§H2).** mean(intent − entry) = **+0.38pp** on n=293 (range 0.06–0.46pp); mean(decision − entry) = +0.38pp on n=231. Booked excess +0.38pp − 0.38pp = **0.00pp at the decision price**. At the price the bot actually saw, the book is a fair coin and the fee is the entire loss. (This is the measured per-band maker credit in `rust-sidecar maker_credit()`, not an observed fill; the `c200-maker-fill-assumption` card is the standing question about it and is NOT re-opened here.)

---

## 6. The clocks, the flow — and the measurement that unlocks a change

- **The sub-0.20 probe (rec-471f07be55d0, approved 12-22; 30 filled legs at the clip): 4/30 filled since v81 — 3 of them since v83, 3/3 filled, all $4.962, in 11.7 h.** Pre-v83 the same clock read 1 filled in 87 h. Fill share by era: v68–v77 23% (50/219), v77–v81 70% (7/10), v81–v83 20% (1/5), **v83+ 100% (3/3)**. At the post-v83 rate (6.1 filled/day) 30 filled legs is **~4 days**; at the v81–v83 rate (1/87 h) it is ~94 days. **The read the cap was pre-registered for is now accruing at the size it was registered at.**
- **The live flow is 12.3 legs/day, one wallet, one category:** since v83, 6 legs in 11.7 h — 5 dota2, 5 short-TTR, 5 from 0x52b7fc8a, all $4.962 (one main 0.6213 at $4.486 unfilled). Before v83 (87 h) it was 9.7 legs/day. Two of the six are the same match as two others (`dota2-yes-4p` + `-game1`, `dota2-tr7-tt2` + `-game2`) — the per-market leg cap (2) is not binding on sibling markets and 4 of the 6 legs are 2 correlated pairs.
- **The 0.60–0.80 short-TTR ×2 premium cell is dormant (§H5):** n=85 over the era, NET −$27.77, but **1 leg since v80 set it on 12-22** ($9.92). The 28%-of-cost cell the last three briefs watched is no longer receiving flow.
- **The main-lane bar (amended rec-21c3aa023054, live since 12-25):** clean non-swarm filled main legs last 5/7/14/30 d = **2/3/31/38**; cs≥80 main lifetime 44. At 0.4/day the 100-leg bar cannot be reached inside its own 60-day supply stop (~24 legs). It will close UNGRADEABLE on supply, not on a result — worth knowing before then, not worth re-amending 24 h after the last amendment.

**The measurement that unlocks a change (not an ask — the unlock):**

1. **The 30-filled-leg sub-0.20 read** decides the cap: keep-if-negative was the approval's bar; if the clustered ex_net CI low comes back > 0 the factor goes back to 3.5. ~4 days at the current fill rate; 4/30 in.
2. **The live-size cohort at n≥150.** The population the current rules actually produce — v78+, clip ≤ $5.10 — is n=53 today, **ex_net +4.17pp CI [−8.3,+18.3]**, +12.0% NET. A CI low above zero there is the first licence in this book to raise the clip; n=150 lands in ~16 days at 5.9 settled legs/day. Until then a scale-up would be betting on a 13pp-wide interval.

---

## 7. What I tested and rejected (so nobody does it twice)

- **Cut the 0.60–0.80 short-TTR ×2 premium.** The cell is dormant (1 leg since the ×2 shipped), its CI spans zero, and the premium was re-keyed deliberately twice (v71, v80) on a read that did not reproduce. No flow to cut.
- **Stop the dota2 / sub-0.20 flow.** dota2 is the only large category with a **positive** point estimate (ex_net +3.42pp CI [−4.97,+13.3]) and its sub-0.20 legs at $4.96 are the population the probe is now measuring; killing it kills the only live read.
- **Raise the clip where the point estimate is best** (0.0–0.1 n=11, main lane n=46, cs 80–90 n=44, cfb n=8). All CI-spanning; the best large-n candidate is cs 70–80 at **−36.4%**, the worst dollar cell.
- **A wallet cap on 0x52b7fc8a.** Live-era ex_net −0.22pp CI [−10.14,+11.94] — indistinguishable from the book; the wallet copy cap already closed NO-CHANGE under its own shadow read.
- **Stale exit / STANDARD unwind.** Recorded NULL (21 legs, hold-vs-realised −$0.09); STANDARD is paused at 263/263.
- **Gate tuning.** Exhausted; not re-opened (and today's blank-`marketCategory` bypass is already `apr-rec-2b422f2634b5`, pending, from the tuning review).

---

## 8. Recommendation: none

**No Lane A change is justified today.** The cap you approved landed, binds, and has started the read it was registered for. The book is a zero-edge coin flip paying a 3.3% taker fee; the only CI-excluding-zero cell in it (−21.98pp on the 8 pre-cap $20 legs) is a population the rules no longer create; the one positive-size cell (+12.0% NET on 53 legs at the current clip) is 13pp wide of zero. Applying anything today would be fitting noise.

**IF YOU WEREN'T HERE:** leave everything running — v83 needs no follow-up, the sub-0.20 read is 4/30 and accruing ~6 filled legs/day at $4.962, and the next decision this book owes you is that read's verdict, in about four days.

QUEUED: none
