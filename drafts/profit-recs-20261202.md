http://localhost:3013/drafts/profit-recs-20261202

# Profit review — 2026-12-02

**I am withdrawing yesterday's R1. The rule that went live 47 hours ago already owns the entire loss, so the cap I asked you to apply is now a negative-value change.**

RuleSet **v74** (2026-11-30 14:17:45Z) blocks C-200 legs with **clip ≥ $60 AND ttr 2–24h**. That cohort is, to the dollar, the whole C-200 cheap-band loss: **27 legs / $2,700 / −$1,000.00 (−37.0%)** — and it is **117%** of the cell's −$851.18. Strip it and the cheap cell is **22 legs / $1,968 / +$148.82 (+7.6%)** booked (**+$299.41** on the carried basis).

The $10 price-only cap shadowed on that residual population:

| basis (cost = `simulatedPositionSize`, $ at risk) | 12-01 read | 12-02 read |
|---|---|---|
| cheap cell, whole 35.3d era | −$851.18 on $4,668 | −$851.18 on $4,667.99 (MATCH) |
| cap $10 on that cell | **+$756.76 (+$21.42/day)** | +$756.76 (+$21.42/day) — unchanged |
| cap $10 on the **post-v74 residual** | not measured | **−$143.24 (−$4.05/day)** booked, **−$257.30 (−$7.28/day)** carried |

Yesterday's +$756.76 was never wrong; it was measured on a population that no longer exists. Applying it today caps a **+$148.82** population to **+$5.58**.

Instrument: `scripts/profit-cheap-clock-tenor.py` (new, committed with this note, self-test 6/6) + `scripts/profit-cheap-cap-read.py` §S5b (Lane B repair shipped in the same commit: the old instrument printed only the whole-era cell, which is how a pre-v74 number got quoted as if it were live).

---

## 1. The clock also failed its own decision rule — that is the second defect

R1's clause (a) was "the cell's 21d loss exceeds 10% of the $1,900 principal". It read −$275.22 (14.5%) yesterday. Today the same instrument reads **−$47.77 (2.5%)** — clause (a) **not met**, on *the same 49 legs* (34d line unchanged to the cent).

Not a restatement. The 21d window rolled one day. Sweeping the endpoint back 16 days (§S2):

- **15 of 16 endpoints meet clause (a)**, from −$351.18 to −$750.48;
- the only endpoint that does not is today's, and it fails for one reason: on 11-11 the cell's two legs include **+$552.23**, and that leg rolled *into* the 21d window while the −$128.39 day rolled out.

A decision rule that flips on one leg entering a rolling window is not a rule, it is a coin. The cell is −18.2% on 35.3 days and −12.5% on the last 7; those two clocks agree. The 21d figure should never have been load-bearing at n=19, and yesterday I made it load-bearing. Recorded as my error, not as a data problem.

## 2. The cheap cell's sign is a tenor fact, and the "long-dated is positive" close is one tennis match

The cell decomposes (§S7), and the split is not close:

| clip × tenor | n | $risk | booked PnL | ROI |
|---|---|---|---|---|
| **≥ $60, ttr < 24h** | **27** | **$2,700** | **−$1,000.00** | **−37.0%** |
| ≥ $60, 24–168h | 6 | $600 | +$316.10 | +52.7% |
| ≥ $60, ≥ 168h | 12 | $1,200 | −$138.24 | −11.5% |
| < $60, ttr < 24h | 2 | $68 | −$17.99 | −26.5% |
| < $60, ≥ 168h | 2 | $100 | −$11.05 | −11.1% |

Every cheap leg with ttr < 24h and a clip ≥ $60 sits in **2–24h** — there are **zero** under 2h — so v74's cohort and the losing cohort are the same set, not overlapping sets. Last open: 2026-11-27.

**Then the uncomfortable one.** The 24–168h row above (+$316.10) is *one leg*: `atp-shevche-ruud-2026-11-11`, px 0.1533, $100, ttr **163h**, +$552.23. Ex-top-3 the row is **−$236.13**. That same leg is what closed `profit-residual-cheap-longdated-clip` on 2026-11-29 as "a cap on a winning cell" (+$217.41 on 9 carried legs, ≥ 24h).

I am not claiming that close was wrong on its own scope. I am stating the contradiction plainly: **the only positive long-dated cheap reading in this book is a single ATP Challenger match**, and the ≥ 168h slice of the same tier — now 14 legs, 0 hits — is negative with a CI that excludes zero.

## 3. What is left after v74 — and why no slicing change is worth making

Post-v74 the book reads **823 legs / $12,092 / +$587.11** over 35.3 days (§S13). The short-tenor residual is *flat*, not a leak:

| post-v74 slice | n | $risk | PnL | ROI |
|---|---|---|---|---|
| px < 0.60, ttr < 24h | 424 | $5,493 | −$40.95 | −0.7% |
| px < 0.60, ttr ≥ 24h | 86 | $2,959 | +$595.15 | +20.1% |
| px ≥ 0.60, ttr < 24h | 251 | $2,436 | +$39.54 | +1.6% |
| px ≥ 0.60, ttr ≥ 24h | 62 | $1,203 | −$6.63 | −0.6% |

Skipping every sub-0.60 short-tenor leg across all lanes is worth **+$40.95 over 35 days = +$1.16/day**. That is the entire remaining prize for tenor slicing outside the ≥ 168h cell, and it costs 424 legs of flow. Not a proposal.

One honest caveat on the +$595 row: ex-top-3 it is **−$164.24**. The post-v74 book's profit is three legs. Nothing here is an edge; the book is roughly flat and everything material is tail.

---

## Recommendations (ranked by expected value)

### R1 — LANE A, decision needed: **void the cheap-band cap. Do not apply `c200BandClipCaps`.**

- **Hypothesis:** the cap's entire measured value lives in the clip ≥ $60 / ttr 2–24h cohort that v74 now blocks; on the residual population the cap reduces booked PnL, so applying it would subtract money every day it runs.
- **Measurement:** `scripts/profit-cheap-clock-tenor.py` §S7 (the 27-leg cohort is the whole loss), §S10 (all 27 in 2–24h, none below, last open 11-27), §S11 (residual 22 legs **+$148.82**; cap $10 everywhere → +$5.58 = **−$4.05/day**; carried basis +$299.41 → +$42.11 = **−$7.28/day**), and `scripts/profit-cheap-cap-read.py` §S5b (same numbers from the older instrument, now printing the residual by default). Data: `prisma/dev.db`, read-only, era rv ≥ 68, dedupe first leg per bot|wallet|market|outcome.
- **Decision rule:** apply only if the post-v74 residual cheap cell is negative over ≥ 20 legs. It reads **+$148.82 (+7.6%) on 22 legs**, and cell openings since v74 are **0 settled**. Rule says: do not apply.
- **Refutation:** if the residual cell reaches **20 forward settled legs at ≤ −10%**, the cap is live again — re-raise it with that population. Second: if the ≥ $60 / 2–24h cohort reappears (v74 stops binding, or the cohort empties because flow died rather than because the rule bit), re-measure before acting.
- **Expected effect:** **+$4.05/day avoided** (booked basis) to **+$7.28/day** (carried). Also clears a standing approval from 2026-11-11 that has been executable-in-principle for 21 days. **Cost: 0h.**
- **Nothing was applied:** RuleSet is still **v74**, `c200BandClipCaps` is still absent from its `rulesJson`, no prisma write, DB opened `mode=ro`.

### R2 — LANE A, propose only: **skip C-200 entries whose ttr ≥ `staleExitHardHours` (168h).**

- **Hypothesis:** a leg whose time-to-resolution exceeds the 168h hard-age exit cannot resolve inside the hold by construction, so it is a mark trade — we pay the spread to buy a lottery and sell it back days later; that cohort's sign is therefore set by the spread, not by the event.
- **Measurement:** `scripts/profit-longdated-clip.py` §S4/§S5 (committed, `PYTHONPATH=` required — see negatives) — **23 legs / $1,535 / −$242.15 (−15.8%)**, pct CI **[−31.1, −4.7]** excluding zero; **8 of 23 (34.8%) ever reach resolution against 90.4% below the boundary**; cheap slice **0/14 hits** at a 11.6c mean price; §S2 **realised −$221.45 vs mark-to-today −$221.46**, i.e. holding so far would have recovered nothing, so this is not an exit artefact. My own instrument agrees directionally: `profit-cheap-clock-tenor.py` §S12 shows **12 of 14 ≥ 168h cheap legs early-exited** (median hold 93h, −4.5%) and only 2 ever resolved.
- **Decision rule:** ship as a RuleSet field defaulted off (`c200MaxTimeToResolutionHours = 168`), apply when the cell's forward 20 legs read ≤ −10% fill-aware **and** the resolution rate stays under 50%. The historical basis already clears −10% at 23 legs; the n is what is thin.
- **Refutation:** the next **20 forward ≥ 168h legs earning ≥ 0** withdraw it — that is a 1-in-6-by-luck bar on the measured rate, and the same shape of refutation that v74 carries. Second, weaker: if ≥ 50% of forward ≥ 168h legs *resolve*, the boundary is mis-measured (the ttr snapshot is stale at entry) and the rule is void.
- **Expected effect:** **+$6.86/day** on 35.3d era pace (the 23-leg cell's −$242.15 / 35.3), CI-bounded to **+$2.04 … +$6.86/day** at the CI's endpoints. It also removes 0.65 legs/day of capital that currently sits 93h+ and mostly never resolves — the velocity half of the same fact. **Cost: 1h** (field + reader + a boundary test), applied after `clampPaperSize` on the BANKROLL_200 branch.
- **Contradiction, stated rather than buried:** `profit-residual-cheap-longdated-clip` was **closed 2026-11-29** as "a cap on a winning cell" on a **≥ 24h** scope (+4.8% there, and +17.9% at ≥ 72h). The sign genuinely flips at **168h**: ≥ 72h = +$269.16, ≥ 168h = −$221.45, and the flip is structural (168h is `staleExitHardHours`), not fitted. Both readings are in the committed instruments above; the operator should see both before deciding.

### R3 — LANE R: the fill stamp is a 29.3% false-negative and every ROI in the record inherits it.

- **Hypothesis:** `fillStatus='unfilled'` does not mean "no risk" — on the 14-leg long-dated cell, **3 of 10 unfilled-stamped legs booked real losses**, and my own fill-aware convention (a stamped-unfilled leg books $0) therefore zeroes real PnL. Yesterday's "the fill is where it dies" and today's residual numbers both run through that convention.
- **Measurement:** `scripts/profit-longdated-clip.py` §S2 header + per-leg table (the 3 stamped legs with non-zero losses); `scripts/profit-cheap-clock-tenor.py` §S11 prints every headline twice, booked and carried, and the two bases disagree by **$150.59** on the 22-leg residual (+$148.82 vs +$299.41). `scripts/profit-fill-basis.py` already computes the tape-confirmed union; nothing has used it as the review basis.
- **Decision rule:** adopt the tape-confirmed basis for every band/sizing read when the two bases disagree by > 10% of |PnL| on ≥ 20 legs. They currently disagree by 101%.
- **Refutation:** if the tape-confirmed basis reproduces the booked numbers within 10% on the same 22 legs, the stamp defect is immaterial to sizing and the booked convention stands.
- **Expected effect:** $0 direct; it decides whether R1's +$4.05/day and R2's +$6.86/day are 1x or 2x what I quote. **Cost: 1h.** Lane R — a read, not a rule change.

---

## IF YOU WEREN'T HERE:

If I had standing authority over Lane A I would **void the cheap-band cap today and ship `c200MaxTimeToResolutionHours = 168`**, in that order — the first stops a change that would now lose $4–7/day, the second is the only remaining cell in the book that (a) is negative at a CI excluding zero, (b) has a structural reason rather than a fitted one, and (c) still receives forward volume (3 open legs / $300, two of them opened today on 2028 nomination markets at 5.8c).

With the authority I actually have (Lane B) I have done the thing that prevents a repeat: **`profit-cheap-cap-read.py` now prints the post-v74 residual by default (§S5b)**, so the next job cannot quote a pre-v74 cell as if it were live.

---

## What I could not measure, stated as negatives

- **No cell in this book has a demonstrated positive edge.** Ex-top-3 every positive row in this note turns negative except the post-v74 86-leg cheap-long-dated slice, and that one is +$595 with a CI of [−$500, +$2,241]. The "no clip goes up anywhere" verdict from every prior review still holds; R2 is a damage limit on a structurally broken hold, not an edge.
- **The ≥ 168h cell is 23 legs.** Its CI excludes zero, but a 0-in-14 hit count has a 17.4% chance under fair pricing at these prices (§S2 null model). That is why R2 ships as a **default-off field with a forward refutation**, not as an applied rule.
- **The cap shadow is still linear-rescale**: no re-selection, no fill-rate change. For the residual cell that hardly matters (it binds 21–22 legs of $100), but the direction of error is unknowable in both directions.
- **`ttr` comes from `MarketSnapshot.timeToResolution` with a 24h staleness cap.** If the dispatch-time snapshot is stale near resolution, legs migrate between tenor buckets. The 27-leg cohort's clean 2–24h / 0-under-2h split argues the field is sound at this horizon; the 163h leg sitting 5h under a 168h boundary argues it is not sound to the hour. R2 uses 168h, not 163h.
- **`scripts/profit-longdated-clip.py` fails under the inherited Hermes venv numpy** (`ImportError: numpy._core._multiarray_umath`, python 3.9 vs cp314 wheels). Run with `PYTHONPATH=`. Pre-existing, same class as the `permarket-leg-cap-read` failure flagged on 12-01; not fixed here.
- **Not re-tested:** gate tuning (two NO-CHANGE shadow reads), exit policy (v70 retirement stands), the 0.20–0.40 short-tenor $18 band-map cell (53 legs / −$118.67 / −12.7%, **CI includes zero** — the last unreached segment of v74's mechanism, but a zero-inclusive CI is not a proposal), wallet selection, the ladder gate (4.0% of bar).

Lane B only: no RuleSet read/write, no prisma write, nothing applied. RuleSet remains v74; `c200BandClipCaps` remains absent.
