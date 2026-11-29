# Clip queue → ONE card: ship the ≥$60 / ttr 2–24h BLOCK

**Status: LANE A — PROPOSAL. Nothing applied.** No `apply-vNN` run, no `prisma/dev.db` write, no
merge to main. The apply is the operator's step (§6 gives the exact diff and the one command).
Approved via the approvals inbox 2026-11-29T16:17:43Z as `apr-profit-clip-queue-decision-20261127`
(source card `roadmap:profit-clip-queue-decision-20261127`).

Served at `:3013/drafts/profit-clip-queue-decision-20261129`.

---

## 1. The decision

The clip queue holds four overlapping cards. Price them against each other on **the population that
actually held a position**, and only one of them survives:

| Ships | What | Why |
|---|---|---|
| **ONE rule** | `mainPathShortTtrSkipClipUsd = 60` — skip a C-200 Kelly-path copy when the clip is ≥ $60 **and** the market resolves **2–24h** out | only variant whose post-rule carried book is materially positive; reversible in one field |
| **CLOSE** | `profit-band-clip-rebalance` (the band cap — approved-but-unapplied, level-corrected to $10) and `profit-c200-clip-cap-25` (lane-wide $25) | at its own current level the band cap reaches +2.41% post-rule vs the block's +12.80%; the lane-wide arm is dominated by it on all three fill bases |
| **CLOSE** | `profit-residual-cheap-longdated-clip` ($40/$20 residual ≥168h cap) | its scope already reads **positive** on the carried book; it is a cap on a winning cell |
| **AMEND** | `profit-lambda-owned-population` (λ̂ refit) | refit population is wrong in a measurably worse way than the card says: 24% of the fit rows are intents that never traded, booked as losses; and the card must not be read as "skip the cheap band" (see §9.3) |

This is the card's own pre-registered `decision_rule` and its bar is met, with room: the rule required
**post-rule carried book ≥ 0% and ≥ 10 carried legs touched**. It now reads **+12.80% / 13 legs**
(2026-11-27: +6.01% / 12; the population grew and the class got worse, not better).

**Quote it as a variance stop, never as edge.** Post-rule +12.80% is *one leg*: a single +$552.23
tennis win at ttr 162.7h is **134% of the post-rule PnL**, and ex-top-1 the kept book is **−4.55%**.
What the block buys is the removal of a −$953.06 tail, not an improvement in expectation.

---

## 2. Basis, and what moved since the card was written

- **cost** = `PaperTrade.simulatedPositionSize` = dollars at risk (never `px × size`).
- **PnL** = `realizedPnl` where `status IN ('closed','resolved')` (TR-15 OR), `isDemo = 0`.
- **population** = 60d, `DecisionJournal.ruleSetVersion ≥ 68`, **deduped** first leg per
  (botId | wallet | market | outcome).
- **CARRIED** = `fillStatus != 'unfilled'` — a position existed. `NULL` counts (unstamped legs
  carried risk; the 27% unlinked-intent defect means "no stamp" is not "no fill").
- **tenor** = `MarketSnapshot.timeToResolution` at the last snapshot ≤ `openedAt`.
- **CI** = market/wallet-clustered bootstrap; every CI below names its cluster.

| | card (2026-11-27) | **re-measured 2026-11-29** |
|---|---|---|
| decided legs | 542 | 604 |
| carried legs | 172 | **195** (filled 177, unstamped 18) |
| carried $ | $4,122 (of $11,442 intent) | **$4,509.29 (of $12,735.60 = 35.4%)** |
| carried book | −$677.49 = **−16.44%** | **−$542.22 = −12.02%** |
| mixed/intent book | −2.92% | −1.56% |
| block ⇒ post-rule | +6.01% (ex-top-1 −13.35%) | **+12.80% (ex-top-1 −4.55%)** |
| block touches | 12 legs | **13 legs / $1,300** |

Both reads agree on the shape and the ranking; the newer one is *stronger*, so the decision does not
depend on averaging the two. Instrument for this read: **`scripts/profit-clip-queue-read.py`**
(own SQL, `mode=ro&immutable=1`, output reproduced verbatim in §12).

---

## 3. Measurement — carried book, clip tier, the blocked class

**Carried book (C-200, 60d, v68+, deduped): n=195, $4,509.29, −$542.22 = −12.02%.**
Tail: ex-top-1 **−24.82%** · ex-top-3 −34.16% · ex-top-5 −39.08% · ex-top-10 −45.09%.

**Clip ≥ $60 (carried): 22 legs / $2,200 / −$735.65 = −33.44%.** Split by tenor:

| cell | n | $ at risk | PnL | ROI | wins |
|---|---|---|---|---|---|
| **≥$60 & ttr 2–24h** | **13** | **$1,300** | **−$953.06** | **−73.31%** | 3/13 |
| ≥$60 & ttr ≥ 24h | 9 | $900 | **+$217.41** | **+24.16%** | 3/9 |

The same clip, same tier, same prices — opposite sign on either side of 24h. **The tenor is the
instrument; the clip size is not.** 21 of 22 legs are exactly $100 (the `kellyMaxSizeUsd = 100`
cap), i.e. the rule addresses precisely the cell the Kelly cap creates.

The 13 blocked legs (all `$100`, all main-path Kelly, **0 of 13** on the short-TTR lane):

| openedAt | market | px | ttr h | PnL |
|---|---|---|---|---|
| 2026-11-01 | will-bitcoin… | 0.051 | 11.0 | −100.00 |
| 2026-11-03 | ucl-mnu-r… | 0.885 | 9.7 | **+12.99** |
| 2026-11-06 | cfb-ucla… | 0.845 | 12.5 | **+18.34** |
| 2026-11-07 | lal-mad-b… | 0.865 | 15.7 | **+15.61** |
| 2026-11-08 | dota2-pla… | 0.074 | 3.7 | −100.00 |
| 2026-11-09 | nba-was-d… | 0.193 | 5.7 | −100.00 |
| 2026-11-10 | dota2-fro… | 0.153 | 5.5 | −100.00 |
| 2026-11-16 | dota2-nem… | 0.191 | 4.2 | −100.00 |
| 2026-11-17 | will-bitc… | 0.163 | 17.8 | −100.00 |
| 2026-11-17 | dota2-lgd… | 0.143 | 6.4 | −100.00 |
| 2026-11-17 | dota2-lgd… | 0.193 | 5.0 | −100.00 |
| 2026-11-21 | ufc-jproc… | 0.163 | 8.5 | −100.00 |
| 2026-11-27 | nba-mia-n… | 0.064 | 6.9 | −100.00 |

**Mechanism (this is the part that generalises).** Split the class by price, then split the *whole
cheap band* by clip tier:

| | n | wins | mean px | PnL | P(≤wins \| fair) |
|---|---|---|---|---|---|
| blocked, px < 0.20 | 10 | **0** | 0.139 | **−$1,000.00** | **0.224** |
| blocked, px ≥ 0.20 | 3 | 3 | 0.865 | +$46.94 | 1.000 |

| cheap band (<0.20), carried | n | $ | PnL | ROI |
|---|---|---|---|---|
| clip $15–60 | 22 | $465.36 | **+$267.72** | **+57.53%** |
| clip ≥ $60 | 17 | $1,700.00 | **−$822.14** | **−48.36%** |
| clip < $15 | 0 | — | — | — (v57-B long-shot floor means no cheap leg books under $15) |

So the cheap band is **not** the defect — a flat $100 chip on it is. The $15–60 tier of the same band
makes **+57.5%**. That single table is why the band cap and the λ̂ "skip the band" reading both lose
to the block, and why the block is the *narrowest* change that addresses the damage.

---

## 4. Why BLOCK, not cap — the variant ladder on one population

Same 195 carried legs, every queue arm priced by the same instrument
(`scripts/profit-band-report.py --v4` §E3, `--selftest-v4 7/7`; `scripts/profit-clip-queue-read.py`
`VARIANT TABLE`):

| variant | legs hit | PnL of hit legs | post-rule carried ROI |
|---|---|---|---|
| **block ≥$60, ttr 2–24h** | **13** | **−$953.06** | **+12.80%** |
| cap ≥$60 at **$10**, ttr 2–24h (`profit-mainpath-short-tenor-clip`) | 13 | −$953.06 | +9.45% |
| block ≥$60, any tenor | 22 | −$735.65 | +8.38% |
| cap ≥$60 at $18, ttr 2–24h | 13 | −$953.06 | +6.95% |
| block px<0.20, ttr 2–24h | 31 | −$721.23 | +5.79% |
| cap ≥$60 at $25, ttr 2–24h | 13 | −$953.06 | +4.88% |
| cap px<0.20 at $18 | 39 | −$554.42 | +3.58% |
| cap px<0.20 at $25 (band cap, title level) | 39 | −$554.42 | +2.49% |
| cap px<0.20 at **$10** (band cap, corrected level) | 39 | −$554.42 | +2.41% |
| block px<0.20 (the λ̂-refit proxy) | 39 | −$554.42 | +0.52% |
| block ≥$60, ttr **≥24h** | 9 | **+$217.41** | **−21.05%** |

Read it as one sentence: **blocking beats capping on the same legs, and every cheap-band variant is a
weaker instrument for the same damage** — the most aggressive cheap-band arm in the queue
(a $10 cap, i.e. the level `profit-band-clip-rebalance` was corrected to on 2026-11-24) still only
reaches **+2.41%**, one fifth of the block's post-rule book. The last row refutes the "just cut the
$100 clip" instinct: the identical clip at ≥24h is the only positive cell in the tier, and any
any-tenor or lane-wide cut spends it.

Rejected alternatives, priced: lowering `kellyMaxSizeUsd` with no new field (equivalent to the cap
arm, +2.26% at $18 any-tenor) also cuts the long-dated winner; a cheap-band block gives +0.52%.

Consistency note: the sibling proposal for the $10 tenor cap
(`drafts/profit-tenor-clip-20261129.md`, kanban `t_93a47213`, same approvals batch) independently
concludes that cap "should not be built — it is dominated by the ≥$60 block on every basis, and once
either the block or the approved cheap-band field is in place this cap is worth nothing (or less)".
Two instruments, two populations (their arm is the booked/filled tape basis at ~+$38/day, mine is
the carried population at 0.617 intents/day), **same ranking**. Neither is a contradiction of the
other; the agreement is the point.

---

## 5. Reality checks (what this is NOT)

1. **Not edge.** Post-rule +12.80% rests on one leg (+$552.23, ttr 162.7h = 134% of post PnL).
   ex-top-1 **−4.55%**, ex-top-3 −17.58%, ex-top-5 −24.39%, ex-top-10 −32.61%. The block buys
   drawdown, and only drawdown.
2. **The hit-rate is not the evidence.** 0/10 at a mean price of 0.139 happens **22.4%** of the time
   under fair pricing. A single sample of 13 legs cannot prove the class is mispriced. What *is*
   measured is the dollar damage and its concentration: 21.3% of carried risk sitting in a cell that
   is −73%, while the same cell at ≥24h is +24%.
3. **The delta CI is degenerate and must not be quoted.** Every blocked leg is a full loss, so any
   bootstrap resample containing one is positive; the instrument prints the warning itself
   (`delta CI [+200, +2153]` measures *inclusion*, not expectation). The honest column is the
   post-rule ROI CI: wallet-clustered **[−21.9, +64.1]** — it includes zero.
4. **The class damage is a FLOOR, not a point.** 42 legs in the window are stamped
   `fillStatus='unfilled'` yet carry non-zero PnL (the c044e8fc late-stamp defect); **3 of them are
   in this class, −$291.66**. Count them as carried and the base book is −17.34% and the block is
   worth ≥ $1,244.72. I have not added them to the headline because the stamp says they did not
   trade; the direction of the error is safe.
5. **The boundary is load-bearing.** Two `≥$60` clips sit in ttr **[24, 30h)** with **−$174.51**
   combined; they must NOT be caught. A `≤30h` or `< 48h` scope would pull them in.
6. **`ttr` source does not decide it.** Last snapshot ≤ `openedAt` and ≤ `openedAt+15m` select an
   **identical** 13-leg set (n 13→13, −$953.06→−$953.06).
7. **This does not fix the cheap band.** After the block, 22 cheap legs at $15–60 remain (+57.5% —
   keep them). The λ̂ refit's remaining scope is that whole band, and its implied action must not be
   "skip the band" (§9.3).

---

## 6. The change (spec — the apply is yours)

### 6.1 Field

`mainPathShortTtrSkipClipUsd: number` — **default `0` = OFF**, threshold in dollars.
New RuleSet row = **v74** (version is `max(version)+1`; `74` is free — the *change label* `v74` in
`score-trades.ts` belongs to the long-shot concurrency rail, which shipped default-off and never
wrote a row, so nothing collides at the row level).

> **Naming, resolved.** The decision card says "apply `mainPathShortTtrClipUsd` in BLOCK form". That
> field is the $10 **cap** card. A block is a **skip**, and the skip field
> `mainPathShortTtrSkipClipUsd` is already specced on card `profit-mainpath-short-tenor-block` at
> exactly the $60 threshold. Shipping a skip under a cap's name is a label lie; ship the skip field.
> *Override:* if you want one field with two semantics instead, say so and the spec changes to a
> single field read as cap when > 0 and block when sentinel — **do not** do it silently.

### 6.2 Code (2 files + 1 helper). Anchors verified against the tree at commit `43d6f644` (2026-11-29); re-check the two line numbers before applying — a sibling commit in this repo moves them.

```ts
// src/lib/rules.ts -- interface Rules, beside kellyMaxSizeUsd (~L357)
  // Clip-queue decision 2026-11-29: SKIP a C-200 Kelly-path copy whose clip is >= this many USD
  // when the market resolves inside 24h. 0 = OFF, and a ruleset lacking the field reads 0, so
  // pre-change behaviour is byte-identical.
  mainPathShortTtrSkipClipUsd: number;

// src/lib/rules.ts -- DEFAULT_RULES, after kellyMinEdgePct (~L518)
  mainPathShortTtrSkipClipUsd: 0,
```

```ts
// scripts/score-trades.ts -- inside `if (isKellyCandidate && premiumCalibration) {`,
// AFTER  const railedSize = applyKellyBandRails(kelly.sizeUsd, legacyEquiv, currentPrice);   (~L972)
// BEFORE positionSize = railedSize;                                                          (~L983)
            // Clip-queue decision 2026-11-29: BLOCK, not cap. On the carried book (60d, v68+,
            // deduped) this class is 13 legs / $1,300 / -$953.06 (-73.31%), while the SAME clip at
            // ttr >= 24h is 9 legs / +$217.41 (+24.16%) -- the tenor is the instrument, not the
            // size. Keys on the SIZER BRANCH (inside isKellyCandidate), never on price.
            const skipClipUsd = rules.mainPathShortTtrSkipClipUsd;
            if (skipClipUsd > 0 && ttr !== undefined && ttr < 24 && railedSize >= skipClipUsd) {
              log(
                `[MAINPATH-TTR-BLOCK] ${t.marketId} clip=$${railedSize.toFixed(2)} ` +
                  `ttr=${ttr.toFixed(1)}h >= $${skipClipUsd.toFixed(0)} inside 24h -- skipping C-200 copy`
              );
              recordMainPathTtrBlockShadow({
                decisionJournalId: decision.id, marketId: t.marketId, outcome: t.outcome,
                entryPrice: currentPrice, wouldBeSizeUsd: railedSize, ttrHours: ttr,
                walletAddress: t.walletAddress,
              });
              legBlocks.push(`BANKROLL_200: mainPathShortTtrSkipClip (>= $${skipClipUsd} & ttr < 24h)`);
              continue; // C-200 main-lane only -- the STANDARD leg is unaffected
            }
```

`continue` is inside `for (const botId of ["STANDARD","BANKROLL_200"])` (L803), the same shape the
Kelly `skip` branch already uses at L951 — it ends this bot's turn, not the observation's.
`ttr` (L497, hours-to-resolution at entry) and `decision` (L639) are both in scope.

**Shadow (required, not optional).** A blocked leg writes no `PaperTrade` row, so without a shadow
the rule's own refutation is unmeasurable. `src/lib/mainpath-ttr-shadow.ts` appends one JSONL row to
`data/mainpath-ttr-block-shadow.jsonl` (`decisionJournalId, marketId, outcome, entryPrice,
wouldBeSizeUsd, ttrHours, walletAddress, openedAt`), fail-soft like `recordFillIntent` — it must
never throw into the dispatch path.

### 6.3 Ship order and probes

1. `npx tsc --noEmit` clean; `npx vitest run` (sizing-path change ⇒ run the suite, not a subset).
2. **Boundary probe** — 59.99 / 60.00 / 60.01 × ttr 23.9 / 24.0 / 24.1, plus the two real legs at
   ttr 24–30h (must pass). Expect: blocked only at (≥60.00, ttr<24.0); `>=` on size, `<` on tenor.
3. **Default-off probe** — with the field at `0`, one live cycle must book every leg it books today.
   `0` must be inert, not "skip everything with size ≥ 0".
4. **One live cycle proving the scope** — a $100 main-path 2–24h leg is skipped; a $100 25–48h leg
   and a short-TTR lane leg are untouched.
5. `npx tsx scripts/apply-mainpath-short-ttr-block.ts` (dry run, writes nothing) →
   `--yes` → new row v74, one `RuleChange` row, `beforeJson {"mainPathShortTtrSkipClipUsd":0}`.
   The script refuses until steps 1–4 have landed the reader (`assertRuleFieldHasReader`).
6. **REVERT:** `npx tsx scripts/apply-mainpath-short-ttr-block.ts --revert` (sets the field back to
   `0`). No `PaperTrade` row is ever retro-edited; revert is byte-identical to today.

---

## 7. Before/after — every figure that moves

**No stored row is rewritten.** The rule changes what is *admitted* going forward; every number
below is the counterfactual "had this been live for the window", on the same 195 carried legs.

| figure | today | with the block | note |
|---|---|---|---|
| carried book ROI | −12.02% | **+12.80%** | same $4,509 base, 13 legs removed |
| carried ex-top-1 | −24.82% | **−4.55%** | the tail is still negative |
| carried ex-top-3 / 5 / 10 | −34.16 / −39.08 / −45.09 | −17.58 / −24.39 / −32.61 | |
| mixed (intent) book ROI | −1.56% | **+11.57%** | `n=604 → 567`, `$12,735.60 → $9,035.60` |
| $100 carried tier | −33.44% (n=22) | **+24.16%** (n=9) | the tier survives; the cell goes |
| clip-tier table rows | $30–60 / ≥$60 | ≥$60 row = 9 legs +$217.41 | the `>$30` recompute in every band report |
| positions/day (carried) | 3.25 | **3.03** | |
| firing flow it stops | — | **0.617 intents/day, $61.7/day of intent, $21.67/day of carried risk** | the field sees intents, not carried legs |
| stored rows touched | — | **0** | RuleSet + RuleChange rows only |

Which reads will therefore move *as legs land*: the daily C-200 report's ROI/burn, `profit-recs` and
`tuning-review` clip-tier tables, the `/analytics` band charts, and the E1–E3 read above. **Split any
forward read at the apply date** (`ruleSetVersion = 74`) — a "v68+" window will otherwise blend the
pre/post eras and show the block as a slow improvement rather than a step.

---

## 8. Refutation clock — as written it cannot mature before go-live, so it is replaced

Card as written: *"20 forward carried legs in the blocked class reading ≥ 0 ROI → withdraw."*

- carried rate in the class: **0.217 legs/day** → 20 carried legs ≈ **92 days ≈ 2027-03-02**.
- **go-live is 2027-01-02** (34 days out). The clause is unfalsifiable on its own terms.
- firing rate in the class: **0.617 intents/day** → 20 firing intents ≈ **32 days ≈ 2026-12-31**.

**Pre-registered replacement (counts FIRING intents, prices the counterfactual from the shadow):**

- Read on **≥ 20 shadow rows** (`data/mainpath-ttr-block-shadow.jsonl`), marked at resolution from
  `MarketSnapshot` (or CLOB tape), i.e. what the 13 legs would have made.
- **WITHDRAW the block** (field → 0) if those 20 counterfactual legs read **ROI ≥ 0** — the class
  earns back, and the block is cutting a positive cell.
- **KEEP** if ROI < 0, and *tighten* only if the cheap half (px<0.20) is still 0-for-n.
- Second, independent clause (unchanged in substance): **≥150 carried v68+ cheap legs hitting ≥18%**
  → the era did not break; withdraw the λ̂ amendment and keep only the block.

At 0.617/day the first read lands ~2026-12-31, i.e. **just inside the go-live anchor** — that is the
reason to count intents rather than carried legs.

---

## 9. The two closures and the λ̂ amendment

### 9.1 Close the two cap cards — `profit-band-clip-rebalance` and `profit-c200-clip-cap-25`

**Naming note first**, because the card named one and the queue described the other: the
`decision_rule` says "close `profit-c200-clip-cap-25`", but that id is the **lane-wide** $25 cap
(falsified 2026-11-24). The "band cap $25 approved-but-unapplied" the queue's WHY paragraph
describes is `profit-band-clip-rebalance` (`c200BandClipCaps`, absent from RuleSet v73 and from
`src/` — the field has no reader and `apply-v73` has never run). **Both close**, and the band cap is
closed at its *own current level*: that card was level-corrected to **$10** on 2026-11-24, so $10 is
the level that matters, not the $25 in its title.

On the carried population:

- `profit-band-clip-rebalance` @ $10 (its corrected level) → **+2.41%** post-rule; @ $25 → +2.49%.
- `profit-c200-clip-cap-25` (lane-wide) → dominated by the band-scoped arm on all three fill bases
  since 2026-11-24 and by the block on the carried book.

Its arithmetic is the reason it loses: the cap touches 39 cheap legs whose net PnL is −$554.42, but
only the 10 inside the block's cell (−$1,000) are the damage — the other **29 legs are +$445.58** and
the cap cuts them too. It buys 1/5 of the block's post-rule book while still leaving the $100 chip
intact everywhere. Both are strictly dominated; close as sizing instruments for this cell. Neither
field gets built.

### 9.2 Close `profit-residual-cheap-longdated-clip`
Its scope is px<0.20 **AND** ttr ≥168h, capped at $40. On the carried book that region is not a
loss: of the 17 cheap ≥$60 carried legs, the 7 outside 2–24h are **+$177.86**; the 9 ≥$60 legs at
≥24h are **+$217.41 (3/9 wins)**. A cap there spends a positive cell to smooth a curve. Close.

### 9.2b What happens to the $10 tenor cap card (`profit-mainpath-short-tenor-clip`)
**Not closed from here.** It is a live kanban card (`t_93a47213`) in another worker's hands and its
proposal lands under its own approval; touching it would collide. Its own conclusion is the same as
this one (dominated by the block, worth nothing once the block is in), so the queue still closes to
one card — the second closure is its proposal's to make, and §4 prices its arm (+9.45%) for whoever
reads both.

### 9.3 Amend `profit-lambda-owned-population`
The card's own `decision_rule` asks for a refit restricted to "tape-owned legs". Two things the card
does not say, both measured today:

1. **The current fit population is worse than "wallet prints".** `scripts/calibrate-premium.py`
   (`finished_trades()`) fits on **every** finished C-200 row with **no fill filter and no dedupe**:
   all-time that is 3,149 rows — **2,047 unstamped, 748 `unfilled`, 354 filled (11.2%)**. The 748
   void intents enter the MLE as $0-PnL non-wins, so a quarter of the evidence is intent that never
   traded. That is the contamination to remove, and it is one `WHERE fillStatus != 'unfilled'` plus
   a dedupe away.
2. **The amendment must not be read as "skip the cheap band".** On carried legs the cheap band's
   `$15–60` tier is **+57.53% on 22 legs**; only the `≥$60` tier is −48.36%. A band-wide refit that
   drives `f*` to 0 everywhere kills a positive cell. The amendment is: refit on **v68+ carried
   legs**, publish **both** λ̂ tables side by side, and let the *implied f\** per price band be the
   artefact — **no size change ships from it without its own priced card**.

Also time-box it: the calibration cron refits on **1st & 15th**, so the next refit is **2026-12-01**,
two days out. If the population fix does not land before it, that refit re-derives λ̂ from the
contaminated pool again — state that in the card so the sequencing is visible rather than discovered.

---

## 10. Overridable flags (each is one line; the number that changes is named)

- **F1 — threshold $60, not $30.** No carried leg in the class sits between $60 and $100 (13/13 are
  exactly $100), so $60 vs $100 does not move today's read; $60 is the card's number and survives a
  raise of `kellyMaxSizeUsd`. *Change:* a lower threshold widens the class and buys −$735.65 more
  over 60d but blocks the ≥24h cell's neighbours.
- **F2 — tenor ceiling 24h, no floor.** The floor is already `minTimeToResolutionHours = 2`
  (global). *Change:* a `≥24h` scope flips the sign (−21.05% post-rule). Do not go above 24h.
- **F3 — shadow ON in the same change.** Costs one JSONL append per blocked leg. *Change:* turn it
  off and the block becomes unfalsifiable inside the go-live window.
- **F4 — close, don't delete, the two cap cards.** They stay in the roadmap as `Done` with the
  comparison; reopening is a one-line move back to `Backlog`.
- **F5 — the λ̂ amendment ships no size change.** If you want the refit to also drive size, that is a
  separate Lane A card with its own before/after.

---

## 11. Re-read (paste-ready)

```bash
cd ~/polymarket-copybot
python3 scripts/profit-clip-queue-read.py                    # the decision's numbers, own SQL
python3 scripts/profit-band-report.py --v4 | sed -n '/E2\./,/E4\./p'   # the variant ladder
python3 scripts/profit-band-report.py --selftest-v4          # 7/7 synthetic arms
npx tsx scripts/apply-mainpath-short-ttr-block.ts            # dry run, writes nothing
```

`profit-clip-queue-read.py` prints, in order: population and void classes · carried book and tail ·
clip ≥$60 tenor split · the blocked leg list · post-rule book and tail · the clip/price mechanism
table · the firing population and the mixed-book before/after · the late-stamped sensitivity · the
`ttr` as-of sensitivity · the 24–30h boundary cell.

---

## 12. Appendix — verbatim instrument output (2026-11-29, C-200)

```
decided 604 | intent $12735.60 | carried 195 ($4509.29 = 35.4%: filled 177, unstamped 18)
carried book: PnL $-542.22 on $4509.29 = -12.02%  (mixed population -1.56%)
tail: ex-top1 -24.82% | ex-top3 -34.16% | ex-top5 -39.08% | ex-top10 -45.09%
clip tier >= $60 (carried): n=22 $2200.00 pnl $-735.65 = -33.44%
  ttr 2-24h      n=13 $1300.00 pnl $ -953.06  ROI  -73.31%  wins 3
  ttr >=24h      n= 9 $ 900.00 pnl $ +217.41  ROI  +24.16%  wins 3
BLOCKED CLASS (>= $60 & ttr 2-24h): n=13 $1300.00 pnl $-953.06 = -73.31% | wins 3/13
POST-RULE BOOK: n=182 $3209.29 pnl $+410.84 = +12.80%
post tail: ex-top1 -4.55% | ex-top3 -17.58% | ex-top5 -24.39% | ex-top10 -32.61%
biggest kept single leg: atp-shevche-ru 2026-11-11 11:15 +$552.23 (ttr 162.7 h, clip $100.00) -- 134.4% of post pnl
SCOPE CHECK: clips exactly $100: 13 of 13 | short_ttr lane: 0 of 13 | 0.217 legs/day, $21.67/day carried risk
MECHANISM
  px < 0.20   n=10 wins 0 | mean px 0.139 | pnl $-1000.00 | P(<=0 wins | fair) = 0.224
  px >= 0.20  n= 3 wins 3 | mean px 0.865 | pnl $  +46.94 | P(<=3 wins | fair) = 1.000
  cheap band, clip $15-60 n= 22 $ 465.36 pnl $ +267.72 ROI  +57.53%
  cheap band, clip >=$60 n= 17 $1700.00 pnl $ -822.14 ROI  -48.36%
FIRING POPULATION: n=37 ($3700.00, 0.617 legs/day) | carried 13 | void-unfilled 24
  clip range $100.00-$100.00 | px range 0.051-0.940 | mean ttr 10.3h
  MIXED book before: -1.56%  ->  after: +11.57%   ($12,735.60 -> $9,035.60)
  $100 carried tier after: n=9 $900.00 pnl $+217.41 = +24.16%
LATE-STAMPED: 42 legs, pnl $+343.26 | in the blocked class: 3 legs, $-291.66
  if they count as carried: base -17.34% (n=198) -> post +12.80%
TTR AS-OF: last snapshot <= openedAt vs <= openedAt+15m: IDENTICAL set (n 13 -> 13)
BOUNDARY: clips >= $60 with ttr in [24,30h): n=2 pnl $-174.51 (must NOT be blocked)
```

Variant ladder, same population (`--v4` §E3 and `profit-clip-queue-read.py`):

```
base: n=195 $4509.29 pnl $-542.22 ROI -12.02%
variant                         hit   hit pnl   post ROI   post pnl
block >=$60, ttr 2-24h           13   -953.06    +12.80%    +410.84
block >=$60, any tenor           22   -735.65     +8.38%    +193.43
block >=$60, ttr >=24h            9   +217.41    -21.05%    -759.63
cap >=$60 at $10, ttr 2-24h      13   -953.06     +9.45%    +315.53
cap >=$60 at $18, ttr 2-24h      13   -953.06     +6.95%    +239.29
cap >=$60 at $25, ttr 2-24h      13   -953.06     +4.88%    +172.57
block px<0.20                    39   -554.42     +0.52%     +12.20
block px<0.20 & ttr 2-24h        31   -721.23     +5.79%    +179.01
cap px<0.20 at $10 (band card)   39   -554.42     +2.41%     +65.85
cap px<0.20 at $18               39   -554.42     +3.58%    +108.92
cap px<0.20 at $25               39   -554.42     +2.49%     +79.91
cap arms rescale linearly (paper PnL is linear in size); block arms drop the leg
```
