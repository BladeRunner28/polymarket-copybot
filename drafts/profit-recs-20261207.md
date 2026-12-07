# Profit review — 2026-12-07

**Cost basis on every ROI below: cost = `PaperTrade.simulatedPositionSize` = DOLLARS at risk, notional-weighted. Never `entryPrice × size`.**
Windows and populations are stated on each table. All figures come from `scripts/profit-fee-net.py` (new §FN.9, `--selftest` OK) and `scripts/profit-taker-entry.py` (new §S7b, fee identity check PASS), both read-only, both committed with this file.

---

## 0. First, a correction to my own last brief

Yesterday I asked the operator to **re-base the pending exposure cut before applying it** (`rec-7d1f5a7babd9`). That ask is **moot and should be withdrawn**: the cut is already live. `RuleSet v75` (activated 2026-12-03 12:05 CST) changed `kellyMaxSizeUsd 100 → 25` and `c200MaxTimeToResolutionHours 0 → 168`, and its own reason string reads *"cut exposure while the wallet SOURCE is rebuilt"*. The pending inbox item `apr-rec-aed49ac8b4bc` is therefore already implemented, and `apr-rec-129d7f7fed6c` is the ask that should close it.

So the live question is no longer *whether* to cut. It is: **what does the book read now, and is the number we are about to publish (net of fee) true?** On the second question the answer is no, by a wide margin.

---

## 1. The fee ledger is wrong in two directions, and it is about to become the published number

The fee columns are one day old and the operator has a pending ask to flip the read switch (`apr-rec-8599e76a61a6`, "PUBLISH net-of-fee PnL"). Two defects make that publication wrong today.

**1a. Fees are charged on legs the fill chain proved were never bought.** The fill-aware law (`src/lib/fee.ts::feeColumnsFor`) books 0/0 on an `unfilled` leg — correct, and it is what NEW settlements do. The historical rows were priced by a backfill that prices every row, so they keep the old reading. `scripts/profit-fee-net.py §FN.9`, C-200, 30d settled, clock = `openedAt`:

| fill class | legs | notional | stamped fee | law fee |
|---|---|---|---|---|
| filled | 181 | $3,377 | $130.77 | $120.87 |
| **unfilled** | **485** | **$8,518** | **$348.75** | **$0.00** |
| NULL | 3 | $210 | $1.31 | $1.61 |

`$348.75` = **66.4% of the whole 30-day fee bill** ($525.20 across both lanes) and **10.3% of the C-200 filled notional**. The C-200 arithmetic as the ledger currently stands: gross −$345.99 (−10.25%) on $3,377 of owned notional; net of the fee those owned legs actually incurred −$476.76 (**−14.12%**); and if a reader sums the fee column across all settled C-200 rows — which is what a naive net-of-fee surface does — **−$825.51, or −24.4%**, on the same $3,377. The 10.3pp between −14.1% and −24.4% is entirely legs nobody bought.

**1b. The book books a MAKER fill and charges a TAKER entry fee.** The sidecar books `entry = intent − maker_credit` (measured per-band, `rust-sidecar/src/main.rs::maker_credit`), i.e. we are modelled as resting inside the spread. The ledger then charges a taker entry fee on that fill: `fee/notional = rate × (1 − p)`, measured at **4.77%** of notional in `<0.20`, **3.53%** in `0.2-0.4`, **1.70%** in `0.6-0.8` — matching `rate·(1−p)` to within 0.3pp in every band. One of the two is wrong: either we are makers (entry fee ≈ 0, net ≈ −10.5%) or we are takers (the booked price is ~1c too good — median ask−bid premium over our bid is 0.96c, `§S1`). The swing is **3.5–3.9pp of notional**, which is **38% of the filled cohort's gross loss**.

Neither defect is a rounding error on the lane that matters. Both are arithmetic — no CI, no waiting for n.

---

## 2. What the lane reads now, fill-verified and net

`§FN.9`, C-200, filled only, settled, 30d, by rule version:

| version | legs | notional | gross | gross % | fee | net % |
|---|---|---|---|---|---|---|
| v75 (live since 12-03) | 15 | $205 | −$94.64 | −46.1% | $6.68 | **−49.3%** |
| v74 | 14 | $192 | −$119.57 | −62.1% | $6.54 | −65.5% |
| v73 | 97 | $1,735 | −$244.94 | −14.1% | $64.01 | −17.8% |
| v71 | 55 | $1,245 | +$113.16 | +9.1% | $53.54 | +4.8% |
| **all** | **181** | **$3,377** | **−$345.99** | **−10.25%** | **$130.77** | **−14.1%** |

Read this as a forward watch, not as a verdict on v75: 15 legs cannot convict a rule. What it does say is that **the cut has not shown up in the fills yet**, and the point estimate of the era the operator just changed is the worst in the table.

The 60-day fill-verified carried book (`profit-band-report.py --v4 §E1`) is 230 legs / $4,962 / **−15.31%**, market-clustered CI wide enough to include zero. So: negative in every cut we take, never CI-distinguishable from zero. There is no positive edge here to scale and no negative edge proven enough to argue over — which is exactly why the fee arithmetic below, which needs no sample, is the thing worth fixing first.

---

## 3. The money actually at stake in the queue: the taker ask, re-priced net

Two pending asks prescribe **opposite** mechanism changes from the same evidence:
- `apr-rec-e5d35ca086f0` — *pay the offer*: "taker pays −2.5pp of price and buys +8.0pp of selection = **net +5.5pp (~+$5.6/day)**".
- `apr-rec-fb5400fc2df7` — *stop crossing; rest post-only in wide books*, because makers beat takers.

Both are priced **gross of fee**. The fee is what separates them, because a taker pays an entry fee on every intent it fills — 2.4× the notional the maker book currently owns. `scripts/profit-taker-entry.py §S7b`, v68+, 1,023 deduped intents, 40.2 days, cost = dollars at risk, rate 0.05 (0.02/0.07 shown as sensitivity):

| arm | gross $/day | fee $/day | net $/day | net ROI | @0.02 | @0.07 |
|---|---|---|---|---|---|---|
| maker: positions @bid (status quo) | −15.30 | 0.86 | **−16.16** | −8.8% | −8.5% | −9.0% |
| taker: all intents @ask | −14.41 | 17.89 | **−32.30** | −7.2% | −4.8% | −8.8% |
| taker: all intents @ask+1c | −32.89 | 17.67 | **−50.55** | −11.3% | −8.9% | −12.9% |

The selection gain is real and it is the size the ask claims (+5.5pp of ROI, `§S2`: positions @bid −8.7% vs all intents @ask −3.2%). But the arm that captures it **carries 2.4× the notional**, so in dollars the gain is +$0.89/day gross, and the fee bill that comes with the extra flow is **$17.89/day**. Paired per leg against the maker book (a leg the maker book never held counts 0 in its arm, fee charged per mechanism):

> **Switch the cohort to taker-at-ask: net −$648.72 over 40.2 days = −$16.14/day, −3.6% of intent notional, market-clustered 95% CI [−14.9, +9.7]pp.**

The CI includes zero, so this does not *prove* the switch loses — but it removes the basis for approving it. The ask says +$5.6/day; the honest number is **−$16 ± $12/day**, a ~$22/day spread on the same trades. At 0.02 the taker arm is −4.8% vs maker −8.5%, i.e. the sign of the comparison only flips if the effective fee is far below the ledger's 0.05 proxy. That is the refutation below, and it is testable without shipping anything.

---

## 4. What is NOT supported (so it does not get bundled with the above)

- **No band reallocation.** Fill-verified, 30d, net (`§FN.9` band table): `<0.20` **−18.3% gross / −23.0% net** (39 legs, 4.77% fee), `0.2-0.4` **−4.4% / −8.0%** (80 legs), `0.6-0.8` **+4.3% / +2.6%** (62 legs). The `0.6-0.8` cell is the only positive one and its market CI includes zero. Sizing into it would be sizing into a 62-leg point estimate — and its fee is the smallest of the three (1.72%), so the band's advantage is as much the fee curve as the outcome.
- **The favourite cell does not survive its own correlation.** `0.80-1.01` positions re-priced at the ask: **+15.4%, CI [+12.9,+17.7], 26 legs, 26 winners** — and at the **bet** level (19 distinct markets) the one-sided 95% lower bound is **85.41% against an 85.62% break-even: FAILS**. The band-level CI is the same correlated streak counted 26 times. This is why `apr-rec-a0934f6be9bb` declined the favourite lane on 1,348 net-negative legs, and I would not re-open it.
- **v75's read stays pre-registered for 2026-12-10** (`apr-rec-85eaf002f10e`). I am not pre-empting it with 15 legs.

---

## R1 — LANE B tool shipped; the restatement is the ask. Make the fee ledger charge only for positions that existed.

- **Hypothesis.** The historical fee rows price legs the fill resolver proved unfilled, so any net-of-fee surface published from them charges cost against a book that never held it.
- **Measurement.** `scripts/profit-fee-net.py §FN.9` (§1a table above): $348.75 on 485 C-200 legs, 66.4% of the 30-day fee bill, 10.3% of filled notional. **Shipped in this commit:** `scripts/backfill-fee-usd.ts --zero-unfilled` (dry run by default; scope = `fillStatus='unfilled' AND realizedPnl=0`, the class `bookedPnl()` already voids, so the late-stamped class keeps its fee). Measured dry run today: **523 legs, $9,425 notional, $381.89 of fee (entry $307.98 + exit $73.91)**, zero of which corresponds to a position. The `--apply` is the ask — `src/lib/fee.ts` records the deliberate decision not to rewrite these rows without approval, and I am not overriding that.
- **Decision rule.** Apply if the dry run reproduces $381.89 ± $1 on 523 legs and touches no row whose `realizedPnl ≠ 0`.
- **Refutation.** If the venue tape shows the booked level printed on ≥90% of those 485 legs inside the fill window, the class was real, the fee is real, and this repair is void.
- **Effect / cost.** Removes 10.3pp of phantom drag from the C-200 net figure before the switch ships. **1h.** No RuleSet, no PnL mutation.

## R2 — LANE A, propose only. Do not approve the taker-entry ask on its current numbers.

- **Hypothesis.** The taker switch's claimed +$5.6/day is a gross number that reverses once the entry fee is charged on the 2.4× notional it unlocks.
- **Measurement.** `scripts/profit-taker-entry.py §S7b`: paired net delta **−$16.14/day**, −3.6% of intent notional, CI [−14.9,+9.7]pp, 1,023 intents / 40.2d / rate 0.05 with 0.02 and 0.07 sensitivity.
- **Decision rule.** Approve only on a forward ≥500-intent cohort where the **net-of-fee** paired delta clears zero with a clustered CI excluding zero, at both the touch and ask+1c. Until then `apr-rec-e5d35ca086f0` is priced on the wrong side of the fee.
- **Refutation.** If the venue's captured rate on the taker cohort's markets is ≤0.02 and the fee bill lands ≤$7/day, the drag falls below the selection gain and the ask stands as written.
- **Effect / cost.** Avoids a change worth −$10 to −$16/day (~−$300 to −$480/month) at current flow; 0h to decide, 20 min to re-price forward.

## R3 — LANE A, propose only. Pick ONE fee basis that matches the fill model, and publish it with the other beside it.

- **Hypothesis.** The book cannot both book maker fills (`entry = intent − credit`) and charge a taker entry fee; whichever is chosen moves every net figure by 3.5–3.9pp of notional.
- **Measurement.** `§FN.9` band table (fee% vs `rate·(1−p)`) and `§FN.9` net columns: filled 30d = **−10.25% gross, −13.82% net on the entry-only law, −14.12% net on the stamped entry+exit bill**.
- **Decision rule.** If ≥70% of filled legs' entries printed at or above our booked level on the venue tape (i.e. we would have been filled as a resting maker), publish maker basis (exit fee only); otherwise publish taker basis (entry + exit). Never the mixture.
- **Refutation.** If the tape shows our booked level unreachable on ≥70% of filled legs, the maker booking is fiction, the entry fee is right, and the R2 maker arm gets $6.80/day more expensive — which strengthens R2 rather than weakening it.
- **Effect / cost.** Fixes a ±4pp ambiguity in every published net figure and in the ladder's net derivation. **1h.**

---

**IF YOU WEREN'T HERE:** I would zero the phantom fee class today (R1) and refuse to flip `FEE_NET_LEDGER=1` until it is zeroed and R3's basis is chosen, because the first net number published will be quoted for months and it is currently wrong by more than the lane's entire gross edge.

**Ranking rationale.** R1 first: it is CI-free arithmetic, it is a repair (no decision), and it blocks a publication. R2 second: it is the only item in the queue with a quantified dollar sign on it ($22/day spread), and it is a "do not do" that costs nothing to accept. R3 third: it matters, but it is upstream of the same publication R1 protects, so ship R1 first and decide R3 in the same window.

**Reproduce.**
```
python3 scripts/profit-fee-net.py --days 30          # §FN.9 tables
python3 scripts/profit-taker-entry.py                # §S7b, arms + paired delta
python3 scripts/profit-band-report.py --v4          # §E1 carried book, §E5 headroom
python3 scripts/profit-fee-net.py --selftest        # law identity, 2000 legs
npx tsx scripts/backfill-fee-usd.ts --zero-unfilled # R1 dry run (523 legs / $381.89)
```
Read-only throughout (`mode=ro` / `immutable=1`); no RuleSet row, no prisma write, no PnL mutation. `scripts/profit-taker-entry.py` was extended (§S7b) and `scripts/profit-fee-net.py` (§FN.9) — same population, same joins, no new instrument.
