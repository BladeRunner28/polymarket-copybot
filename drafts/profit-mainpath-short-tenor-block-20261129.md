http://localhost:3013/drafts/profit-mainpath-short-tenor-block-20261129

# LANE A PROPOSAL — BLOCK Kelly-path clips ≥$60 that resolve in 2–24h

**Card:** `profit-mainpath-short-tenor-block` · **approvals id:** `apr-profit-mainpath-short-tenor-block`
**Status:** PROPOSAL ONLY. Nothing applied: no RuleSet write, no `prisma` write, no `apply-vNN` run, no
merge. DB read with `mode=ro`. **Instrument:** `scripts/profit-mainpath-block-read.py` (11/11 selftest),
committed with this file. Everything below is re-runnable from it.

**Verdict first.** Ship it — but as a **variance stop, not an edge**. The blocked cell is
**31 legs / $3,100 at risk / −$1,144.72 (−36.9%)**, and its delta CI **[+$613.8, +$1,684.4]** excludes
zero on the only population where that matters. The cell is *not* measurably worse than fair
(0 wins in 12 carried legs, P = 0.19 under fair pricing), so the block converts a recurring full-loss
ticket into zero and buys **$357.71 of C-200 drawdown**, not $39/day of expected profit. It does not
move the +$250/day ladder. Read the refutation in §7 before applying.

---

## 0. Relationship to the sibling proposal (read both, apply once)

A second approval (`apr-profit-clip-queue-decision-20261127`) covers the same cell from the clip
*queue's* side; its write-up is `drafts/profit-clip-queue-decision-20261129.md`. The two converge on the
same field and the same value — that is independent corroboration, not a duplicate to reconcile later —
and they differ in exactly three places, all measured here:

| | this file | the clip-queue file |
|---|---|---|
| fill basis | **booked** (`simulatedPositionSize`) | **carried** (`fillStatus != 'unfilled'`) |
| window | v68+ truncated at the card's read date (2026-11-26) | open-ended / 60d |
| blocked cell | 31 legs / $3,100 / **−$1,144.72** | 13 legs / $1,300 / **−$953.06** |

**The cell is leg-for-leg the same, and the bases differ by exactly $291.66** — the three
`unfilled`-stamped legs in §3. On the open-ended window (the clip-queue file's): booked is
37 legs / $3,700 / −$1,244.72 and filled+NULL is **13 legs / $1,300 / −$953.06**, its headline. On this
file's truncated window the two arms are 31 / $3,100 / −$1,144.72 and **12 / $1,200 / −$853.06**. Same
gap, same legs. Neither read changes the decision.

**One real difference to settle before applying:** the clip-queue file places the skip immediately
after `applyKellyBandRails` (~L972), i.e. on `railedSize`; this file places it on the **final booked**
`positionSize` (after the 10:00-ET hour haircut at L1041 and `c200BandSizeFactor` at L1051). Those are
not the same rule: a $100 2–24h Kelly leg opened at 10:00 ET books $50, so it **is** blocked under the
clip-queue placement and **is not** under this one. The measured −$1,144.72 is the booked-size version,
so applying the earlier placement blocks a small superset of what was measured. My recommendation is the
later placement (reproduces the measurement); either way the direction is unchanged.

---

## 1. What is proposed

One new RuleSet field, one skip, default off:

| | |
|---|---|
| field | `mainPathShortTtrSkipClipUsd` (number, default `0` = disabled) |
| proposed value | `60` |
| fires when | `kellySized === true` **and** `2 <= ttr < 24` (hours to resolution at entry) **and** final booked `positionSize >= mainPathShortTtrSkipClipUsd` |
| action | journal the leg-block reason, `continue` — no copy, no dispatch, no row |
| revert | set the field to `0` → byte-identical to v73 behaviour |
| lane scope | C-200 main lane only. The `$10` short-TTR lane never sets `kellySized` (it is excluded at `score-trades.ts:921`); STANDARD never sets it. Neither is touched. |

The key is the **sizer branch, never the price** — a leg is in scope because the Kelly path produced
its clip, not because its quote looks like one.

---

## 2. Basis (state this beside any number)

cost = `simulatedPositionSize` = **dollars at risk** (never size × price); PnL = `realizedPnl` on
`status IN ('closed','resolved')`; `isDemo=0`; `ruleSetVersion ≥ 68`; dedupe first leg per
(bot|wallet|market|outcome); clock = **entry vintage** (`openedAt`); tenor =
`MarketSnapshot.timeToResolution` in hours from the last snapshot ≤ `openedAt+15m` (stale >24h → None);
CI = market-clustered bootstrap of total PnL (2,000 draws); lane = `reasonsJson` contains `Short-TTR`.

**Window:** v68+ era, entries 2026-10-27 15:06 → 2026-11-25 (the read date of the card), **687 legs /
572 markets / 29.2 days / $13,105 at risk / −$235.44 (−1.8%)**. The card printed 686 / $13,088 /
−$205.5 / 29.3d; one leg ($17 risk, −$30 PnL) moved after that read. Every cell figure below reproduces.

---

## 3. The cell, on four fill bases

| base | legs | risk | PnL | ROI | CI (markets) |
|---|---|---|---|---|---|
| **booked (card's basis)** | 31 | $3,100 | **−$1,144.72** | **−36.9%** | [−1,684, −614] (31) |
| carried (fill verdict or PnL) | 15 | $1,500 | −$1,144.72 | −76.3% | [−1,483, −786] (15) |
| filled + NULL (the 11-27 review's basis) | 12 | $1,200 | −$853.06 | −71.1% | [−1,200, −501] (12) |
| filled only (provable) | 9 | $900 | −$900.00 | −100.0% | degenerate |

- **Delta = −(blocked PnL) = +$1,144.72 → +$39.14/day**; delta CI **[+613.8, +1,684.4]**.
  (The card's `+$39.02/day` and `[+621.8,+1,665.7]` differ only by bootstrap seed and that one leg.)
- **Post-rule book:** 656 legs / $10,005 / **+$909.28 (+9.1%)**, CI [−570, +2,925];
  **ex-top-1 +3.6%, ex-top-3 −1.4%.** The +9.1% is carried by its top three legs. Say that out loud
  whenever the 9.1% is quoted.
- **Halves by entry vintage: −21.5% (n=16) then −53.3% (n=15)** — the cell is getting worse, not better,
  which is the one property that argues against "it will mean-revert".
- **Integrity flag:** 3 of the 12 losing legs are stamped `fillStatus='unfilled'` yet carry −$291.66
  (`scop-cel-dun`, `nhl-nsh-ana`, `will-the-democratic-party-candidate…`). This is the mirror of the
  phantom-profit class found on 2026-11-29. **It is also the whole gap between the two published reads:
  11-27's carried basis (+$853.06) is this cell *minus* those 3 legs, and the booked basis (+$1,144.72)
  includes them. Nothing else differs.** The recommendation survives all four bases; the *number* is
  $853–$1,145.

---

## 4. What the cell actually is — and why "clip × tenor" is the right intersection

The cell is **two opposite populations with nothing in between**:

| slice | legs | risk | PnL | ROI |
|---|---|---|---|---|
| **px < 0.20 (cheap)** | 21 | $2,100 | **−$1,191.66** | **−56.7%** |
| px 0.20 – 0.80 | 0 | — | — | — |
| **px ≥ 0.80 (favourite)** | 10 | $1,000 | **+$46.94** | +4.7% |

A blended −36.9% across the two is not a measurement: every dollar of the loss is in the cheap half and
the favourite half is mildly positive. Three consequences:

1. **The tenor axis is load-bearing.** Blocking the same clip ≥$60 at *any* tenor (arm A below) has a
   delta CI that **spans zero** ([−413, +2,097]): the 24–168h $100 clips are **+$355.65 on 8 legs
   (+44.5%)**. The tenor scope is what stops the rule from cutting a winner.
2. **The clip axis is load-bearing inside the cheap band too.** Within px<0.20 & 2–24h, the clips
   **under** $60 are 19 legs / $211 / **+$160.30 (+75.9%)** while the ≥$60 clips are 21 legs /
   −$1,191.66. So a price-scoped block (`px<0.20 & 2–24h`, any clip) buys **+$35.26/day — less than
   this rule's +$39.14/day — while blocking 40 legs instead of 31** and giving up those small clips.
3. **The favourite half is dead forward.** 177 C-200 legs booked above a `c200MaxEntryPrice = 0.80`
   cap that has been live since v60; the **last one is 2026-11-09, sixteen days before this read**.
   Whatever admitted them stopped there, so the rule's *forward* population is the cheap half alone
   (**+$40.74/day** on 21 legs). I did not diagnose that admission defect here — it is a separate
   card, and it is the reason blocking the favourite half costs only −$1.60/day.

Tenor is not a knife-edge: the loss is spread across 2–4h (−25%), 4–8h (−50%), 8–12h (−37.4%),
12–18h (−41.5%), 18–24h (−15.3%). No tighter cut is justified by this data.

---

## 5. Ranked against every alternative on the same legs

| arm (what it blocks) | legs | delta/day | delta CI | kept ROI |
|---|---|---|---|---|
| **C. clip ≥$60 & 2–24h (this card)** | **31** | **+39.14** | **[+614, +1,684]** | +9.1% |
| A. px<0.20 & clip ≥$60, any tenor | 38 | +36.85 | [−413, +2,097] | +9.1% |
| B. px<0.20 & 2–24h, any clip | 40 | +35.26 | [+240, +1,725] | +7.4% |
| E. the whole 2–24h main path | 200 | +34.94 | [+136, +2,010] | +9.9% |
| D. px<0.20, any tenor, any clip | 67 | +29.42 | [−899, +2,173] | +7.1% |
| floor `minTimeToResolutionHours = 24` (approved, unapplied) | 551 | +24.34 | [−522, +1,874] | +12.2% |

**C dominates E on dollars and on blast radius**: C avoids *more* dollars ($1,144.72) than blocking the
entire 2–24h main path ($1,022.04), because the small clips inside that path are **+$122.68 (+5.9% on
169 legs)** — E throws that away. C blocks 31 legs; E blocks 200.

**Cap ladder on the same scope** (a cap rescales the legs, a block removes them):

| cap | binds | delta/day |
|---|---|---|
| $60 | 31 | +15.66 |
| $40 | 34 | +21.84 |
| $25 | 34 | +25.25 |
| $18 | 34 | +26.84 |
| $10 | 85 | +29.46 |
| **block** | **31** | **+39.14** |

The curve is monotone to the block. **A cap is dominated at every level**, which is the honest reason
to propose a block rather than the $10 clip the sibling card carries.

**The 24h floor is not a substitute and not admissible:** reproduced here at **551 legs / $9,213 /
−$711.98 (+$24.34/day, CI spans zero)** — and it blocks the short-TTR lane's 2–24h book, which is
**+$310.06 (+7.7%) on 351 legs**. The floor and this rule are not additive (the block is a subset of the
floor); if the floor is ever applied, this rule becomes a no-op.

---

## 6. The one thing that could make me wrong (read this before applying)

**The cell is not measurably negative-edge — it is a winless run at fair prices.** The cheap half has
**12 carried legs, 0 wins**, mean entry **12.8¢**, i.e. **1.54 wins expected** at fair pricing.
P(0 wins | fair) = **0.193**; z against the fair-price variance = **−1.16**. Nothing here says these
longshots are mispriced. What it says is that a $100 clip at a 12.8¢ price is a 7.8:1 payout that has
come up zero 12 times running, and the book cannot absorb that variance while it is trying to prove a
$250/day baseline.

So the block is priced as:

| it buys | it does not buy |
|---|---|
| C-200 settled max drawdown **−$712.22 → −$354.51 (−$357.71, −50%)** | expected edge — the cell is fair-priced |
| cumulative C-200 settled PnL **−$404.27 → +$740.45** | any progress on the +$250/day ladder by itself |
| removal of the only cell that produced a 12-ticket losing streak | a forecast that these markets stop losing |

If the operator wants only proven-edge changes, this card should be **declined** and the next profit
review should price the +$15–30 tier (+$540.41, +14.5% on 197 legs) instead. I rank this first because
the drawdown, not the edge, is what is blocking the ladder — but that is a judgement, stated as one.

---

## 7. Pre-registered refutation (and why the rule needs a shadow to be falsifiable at all)

**The defect in the card as written:** its refutation is *"forward 30 legs in exactly that class at
ROI ≥ 0"*. After the rule ships, the class stops producing legs — a blocked leg never opens, never
settles, never books. **As written the rule cannot be refuted.** That makes it an unfalsifiable probe,
so the shadow is part of the proposal, not an extra:

1. **Write-only shadow (mandatory).** On every skip, append one row — use the clip-queue file's
   instrument so only ONE shadow exists: `src/lib/mainpath-ttr-shadow.ts` →
   `data/mainpath-ttr-block-shadow.jsonl`, row `{decisionJournalId, marketId, outcome, entryPrice,
   wouldBeSizeUsd, ttrHours, walletAddress, openedAt}` — and mark it to resolution with a
   `mark-shadow-*` sibling of `scripts/mark-shadow-longshot.ts` (the existing pattern, 6 lanes already
   use it). Fail-soft: it must never throw into the dispatch path. No PnL flows from it; it exists so
   the counterfactual keeps accruing.
2. **Refutation R1:** **12 forward shadow-carried legs** in the blocked class at ROI ≥ 0 → set the field
   back to `0`. At the observed 12 carried legs / 29.2 days (0.41/day) that is ~4 weeks, well inside the
   2027-01-02 anchor. *(The clip-queue file bars this at "≥20 shadow rows". Read that as ≥12 of those
   rows carrying a fill verdict — 20 unfilled rows would satisfy the letter of it while proving
   nothing, since 16 of the 31 legs in this class booked $0.00 (52%).)*
3. **Refutation R2:** the kept book reads < 0% **ex-top-3** on 25 forward settled legs in the preserved
   scope (2–24h main path, clips < $60) → revert. (It reads −1.4% ex-top-3 today, which is exactly why
   this clause exists.)
4. **Refutation R3:** C-200 settled drawdown over the 30 days after the rule is not lower than the 30
   days before → revert; the stated purchase did not happen.

---

## 8. Apply instructions (the operator's step, after he reads this)

Not run. This task wrote no apply script: `scripts/apply-mainpath-short-ttr-block.ts` already exists
(written, never run, `--yes`-gated, from the sibling task `t_c9876841`) and sets exactly this field to
this value, so use it rather than adding a second. The two code changes below are the other half and are
inert until the field is set (`0` = off).

```ts
// src/lib/rules.ts — Rules interface (L357, next to kellyMaxSizeUsd)
mainPathShortTtrSkipClipUsd: number;      // 0 = off; skip Kelly-path copies >= $X resolving in 2-24h
// DEFAULT_RULES (L516)
mainPathShortTtrSkipClipUsd: 0,           // legacy: every ruleset lacking it behaves as today
```
```ts
// scripts/score-trades.ts — after the C-200 high-entry cap (L1114), BEFORE the dispatch at L1247.
// Reads the FINAL booked size (post Kelly -> rails -> band-size factor), and the SIZER BRANCH,
// never the price.
```
**Ordering hazard (the one real trap):** `positionSize` is still moving at L1114 — the Kelly rails
(L972), the ×3 confidence boost (L993), the premium overlay (L1012), the hour haircut (L1041) and
`c200BandSizeFactor` (L1051) all run before it. Put the block **after L1051 and before L1247**, or it
will judge a size that is not the size that books. `kellySized` is set at L984 and never reset — that is
the flag to test. The short-TTR lane's `$10` legs must stay `kellySized = false` — verify, do not assume.

**Quote the ACTIVE ruleset, not the default:** `DEFAULT_RULES.kellyMaxSizeUsd` is **60** (rules.ts L516)
while the live v73 row carries **100** — the $100 clips this rule targets are produced by the stored
value, so a reader who checks only the source default will under-estimate which clips exist.

The skip, placed between L1051 and L1247:

```ts
if (
  kellySized &&
  rules.mainPathShortTtrSkipClipUsd > 0 &&
  ttr >= 2 && ttr < 24 &&
  positionSize >= rules.mainPathShortTtrSkipClipUsd
) {
  log(`[MAINPATH-BLOCK] ${t.marketId} ttr=${ttr.toFixed(1)}h size=$${positionSize.toFixed(2)} — skip (2-24h Kelly clip)`);
  legBlocks.push(`BANKROLL_200: 2-24h Kelly clip >= $${rules.mainPathShortTtrSkipClipUsd}`);
  continue;
}
```

**Boundary probe before apply:** `(ttr, size)` at (1.99, 100), (2.00, 100), (10, 59.99), (10, 60.00),
(10, 60.01), (23.99, 100), (24.00, 100) — expect skip only at the 2.00/10/60.01/23.99 cells. Then one
live cycle proving a $100 main-path 2–24h leg is skipped, a $100 25–48h leg books, and a short-TTR
lane leg books $10.

**Do not ship together with the cheap-band cap** (`c200BandClipCaps "0.0-0.2:25"`, apply-v73, never
run): **21 of the 31 cohort legs are px<0.20** — under that cap they book $25 and this block never
fires. The two are substitutes, and the cap's own delta CI spans zero on the card's own read
([−648, +1,826] vs this rule's [+614, +1,684]).

**Nothing retro-applies:** 0 of the 24 open C-200 legs are inside the blocked class (measured), and no
`PaperTrade` row is edited by either change.

---

## 9. Before / after — every figure that moves

| figure | today (v73) | with the field at 60 | note |
|---|---|---|---|
| C-200 settled PnL (v68+ window) | −$404.27 | **+$740.45** | +$1,144.72 |
| C-200 settled max drawdown | −$712.22 | **−$354.51** | −$357.71 |
| whole-book ROI (both lanes, same window) | −1.8% (−$235.44) | **+9.1%** (+$909.28) | dollars at risk denominator |
| copies/day in the class | ~1.1 legs/day | 0 | 7 legs/week recently, 100% cheap |
| risk/day in the class | ~$106/day of clip | $0 | $3,100 / 29.2 days |
| published reports / PnL series | — | **unchanged** | no report reads a blocked leg; nothing is re-stamped |

---

## 10. Corrections to the card's own text (so the record is clean)

- **"the only delta on the board whose market-clustered CI excludes zero"** — not strictly true.
  Arms B (+240) and E (+136) also clear zero, as does the whole-2–24h block. C clears it by **2.7×** the
  margin on **31 legs instead of 200**; state the margin, not the uniqueness.
- **The 11-27 review's "the delta CI is degenerate"** — right about the substance, wrong about the
  mechanism. The interval is *not* degenerate: **31 legs in 31 distinct markets**, so the market-clustered
  bootstrap is a leg bootstrap and no market contributes twice. What is true is that its width is set by
  how many of **12 discrete −100% events** land in a draw, so the honest reading is *"the sign is not in
  doubt; the magnitude is a count of full losses"* — which is why §6 refuses to call it edge.
- **$39.02/day** re-cuts at **+$39.14/day**; the cell's dollars are **−$1,144.72**, not −$1,144.7 with a
  different population — the one-leg drift in §2 explains the rest.

---

## 11. What I could not measure

- **Forward value.** Every dollar here is realized on 31 legs, of which 15 ever carried risk and only 9
  are provably `filled`. The forward rate (12 carried / 29.2 days) is thin, and the rule's value **is**
  the inverse of its refutation sample — hence the shadow in §7.
- **Why 177 C-200 legs booked above the 0.80 entry cap** (last 2026-11-09). Not diagnosed here. If that
  admission path is still alive under another name, the favourite half is not dead and the block's
  forward scope is larger than the cheap half.
- **Whether the 3 `unfilled`-stamped losses are real.** They are −$291.66 of the cell. If adjudication
  says they never filled, the cell is $853.06 and the block is worth +$29.2/day, not +$39.14.

## 12. Reproduce

```bash
python3 scripts/profit-mainpath-block-read.py --selftest          # 11/11
python3 scripts/profit-mainpath-block-read.py --until 2026-11-26  # the figures in this file
python3 scripts/profit-mainpath-block-read.py                     # open-ended (37 legs today)
```
