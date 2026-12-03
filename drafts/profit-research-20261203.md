http://localhost:3013/drafts/profit-research-20261203

# Profit research — 2026-12-03 (entry 16)

**The book's whole argument with itself is one price band.** 96% of the fill-confirmed loss (−$728 of
−$760) and 70% of the paper-only profit (+$1,590 of +$2,269) sit below 0.10, and that is the only band
where the print-vs-no-print gap is identified rather than assumed: at 0.00–0.10 the legs that filled
return **−70.4%** and the legs that never printed return **+48.7%**, a difference of **−119pp, CI
[−192.7, −24.5]**. In 0.10–0.60 the same difference cannot be distinguished from composition (every
CI spans zero), so yesterday's "the print is the variable" is a sub-0.10 statement, not a book-wide one.
No new rule is justified. The one thing that would make one possible is the STANDARD merge, which is
21 days old and still unapplied.

Basis on every line: cost = `PaperTrade.simulatedPositionSize` (dollars at risk); pnl = `realizedPnl`,
status IN ('closed','resolved'), isDemo=0; dedupe = first leg per bot|wallet|market|outcome; clock =
entry vintage; CI = market-clustered bootstrap (2,000–4,000 draws). Audited = `fillStatus` ∈
{filled, unfilled}; NULL legs have no print verdict and are excluded, never guessed.
Instruments (committed with this note): `scripts/profit-path-research.py`,
`scripts/profit-fill-class-read.py`, `scripts/profit-fill-ident-read.py` (new), `scripts/lip-ledger.py`.

---

## 1. Fresh numbers (measurement first)

| | legs | risk | PnL | ROI | clustered CI |
|---|---|---|---|---|---|
| filled | 371 | $5,624 | **−$760** | **−13.5%** | [−43.6, +23.5] |
| unfilled (audited, no print) | 819 | $12,703 | +$2,270 | +17.9% | [+2.1, +37.5] |
| NULL (never adjudicated) | 5,186 | $57,933 | +$5,809 | +10.0% | — |

Delta vs 12-02: **+9 filled legs, +$132.5 risk, −$59.7 PnL** — seven sub-$25 clips, one $18, and one
$50 clip at 0.0794 (the only sub-0.10 leg among them, and it lost in full). Ex-$100: 348 legs, $3,324, **+1.5%**, CI [−22.6, +30.9] — and ex-top-5 −22.3%
CI [−37.4, −6.7]: the ordinary book is not positive either.

- **$100 clip**: 23 legs, $2,300, **−$810 (−35.2%)**, 8.7% won vs 14.4% breakeven. **141h** since the
  last fill. Forward clock since approval unchanged at **6 filled-settled of 40**. Three legs of the
  class are open right now, all unfilled, all sub-0.10-priced: Rams-2027 (0.0539), Buttigieg-2028
  (0.0579), Shapiro-2028 (0.0589), $100 each.
- **Verticals (filled)**: question 55 legs **−50.4%** CI [−73.3, −17.3], newest verdict 11-22
  (11.1d frozen); esports 73 legs **−53.9%** CI [−76.7, −21.5], 4.6d; sports 216 legs **+37.0%**
  CI [−25.3, +112.2] but **−19.9% ex-top-3**; other 27 legs −47.1%.
- **Coverage**: C-200 1,197/3,244 = **36.9%**; STANDARD **0/10,144 = 0.0%, 17th consecutive day**.

## 2. New: the print gap is identified in exactly one band

`scripts/profit-fill-ident-read.py` asks whether 12-02's filled/unfilled gap is *selection* (a resting
order fills when the market is about to move against it) or *composition* (different wallets, prices,
markets). Three identifications, in order of strength:

1. **Within market — unavailable.** Of 1,169 market×side groups, only **7** hold both a filled and an
   unfilled leg. The cleanest control does not exist on our book and will not for months: the sampler
   almost never gets two wallets into the same side of the same market.
2. **Within wallet — direction yes, power no.** Ten wallets hold ≥5 audited legs of each class.
   Filled −13.4% vs unfilled +12.8% inside the same wallets (**−26.2pp**), negative in **8/10**,
   median per-wallet −37.5pp — but the wallet-clustered CI on the mean is **[−124.6, +9.9]**, so at
   ten wallets this cannot exclude zero.
3. **Within price band — identified, and only here.**

| band | filled | unfilled | diff (CI) |
|---|---|---|---|
| 0.00–0.10 | 21 / $1,035 / **−70.4%** | 87 / $3,264 / **+48.7%** | **−119.1pp [−192.7, −24.5]** |
| 0.10–0.20 | 38 / $2,088 / +1.4% | 92 / +13.3% | −11.9pp [−97.4, +85.9] |
| 0.20–0.40 | 153 / −5.0% | 305 / +7.8% | −12.8pp [−40.1, +15.0] |
| 0.40–0.60 | 77 / +19.1% | 117 / −15.2% | +34.4pp [+5.5, +61.6] |
| 0.60–0.80 | 82 / +1.3% | 208 / −1.3% | +2.6pp [−13.5, +18.2] |

Read it carefully, because it cuts both ways:

- **Sub-0.10 is where the print costs 1.19 dollars per dollar at risk** — a selection penalty larger
  than any edge that band can carry. It holds **96% of the filled loss** ($728 of $760) and **70% of
  the phantom profit** ($1,590 of $2,269).
- **The filled side alone is not proven to lose**: −70.4% has CI [−99.9, +7.1] at n=21. What is proven
  is the *difference*. Do not quote "penny bets lose 70%" as a fact; quote "filled penny bets earn
  119pp less than unprinted ones at the same price, and that gap excludes zero".
- **0.40–0.60 runs the other way** (+34.4pp, CI excludes zero) but on $98 vs $139 of risk — a $19 vs
  −$21 difference. It is a real sign and a trivial amount; treat it as a hint, not a signal.

## 3. Approved path — deltas only

1. **Maker-vs-taker shadow** — no writer; stand-in is the 11-22 reachability union (gate met: 873
   settled markets, delta −16.3pp per $1 intended, CI [−33.2, −1.2]pp). Today adds one constraint: a
   band-aggregate maker read will be dominated by 0.20–0.60 where no selection is measurable, and the
   band where the premise was strongest (sub-0.10) is exactly where the maker inherits the −119pp.
   Item 1's decision rule still has no absolute floor (12-02: a perfect mid fill lands at −5.7% and
   clears the +5pp bar). **Unchanged, and unshippable as written.**
2. **STANDARD fill adjudication** — stamp chain runs every 2h (union now 1,093 legs, refutation gate
   met, `booked INSIDE spread 92.7%`); **fillStatus still 0/10,144**. The merge is explicitly Lane A
   and has been waiting since 2026-11-12 (`drafts/standard-fill-aware-booking-20261112.md`: 90d
   STANDARD PnL **−$1,724 (−4.88%) → projected −$3,286 (−9.30%)**). 21 days.
3. **$100 clip** — v74's 2–24h ≥$60 block (`mainPathShortTtrSkipClipUsd=60`) does not bind on the
   long-dated tier: **two $100 clips were opened 22h AFTER v74** (Buttigieg-2028, Shapiro-2028, both
   ttr 16,960h, 12-02T12:29Z), so the "no $100 leg since v74" read is false on the DB. 141h since the
   last $100 *fill*, and all three open $100 legs sit at ≥168h — the field approved on 12-02 is the
   only lever that would have blocked them.
4. **ML objective re-point** — **stale 53 days** (`data/archive-analysis/fill-model-*` last written
   2026-10-11). The label item 4 wanted now exists at n=1,190 audited legs; per the central finding it
   stays parked until the STANDARD class is adjudicated.
5. **LIP** — re-fetched (14:15Z): **0 of 9,861** live/upcoming programs clear $0.0131/contract-hour.
   High-water ceiling rose to **$0.010729** (KXAAAGASM-26DEC31-3.40, 24h window, $515 pool) = 0.82×
   gate — the closest live miss since this gate was set, and still a structural close even at 100%
   share. Nothing to build.

## 4. External research (change detection)

- **Polymarket changelog**: newest entry still **Dec 1** (Protocol V2 rollout, recorded 12-02). No new
  entry today. The Nov 11 CLOB deprecations take effect **Dec 14** (`associate_trades` deprecated;
  `asset_id`-only filters on `/orders` and `/data/orders` rejected) — grepped the repo: **zero uses**,
  so our read path is unaffected. Nov 30 CLOB WS v2 24h connection cap: `scripts/record-l2.ts` already
  reconnects on close — covered.
- **Kalshi changelog**: four Dec 3 entries — `value_dollars`/`revenue_dollars` on settlements (already
  recorded), `portfolio_value_dollars`, `subaccount_type: managed_isolated` for subaccounts 64–4095, and
  SBE binary WSS. None touch us (no Kalshi order placement, no subaccounts). Note the docs now carry
  forward-dated entries (Dec 4/10/15) — datestamps there are not evidence a change is live.
- **Forums**: Reddit is still host-blocked (Atom returns 404/empty today; 13 days). No community signal
  available; the collector prereg gate is 12-05 and I am not spending budget on it before then.
- **arXiv q-fin.TR** (fetched 12-03): `2611.41626` (puAMM, 11-30) measures Polymarket depth at **10K
  shares = 6.6× mid** — four orders of magnitude above our $10–20 clips, so it does not transfer.
  `2611.41622` (pairing bias, 11-30) is on-chain AMM token topology, not prediction markets. Neither
  is a hypothesis we can test with our fill.

## 5. Ranking (by what could actually change the P&L per hour of work)

1. **Item 2's merge** — the gate on $35,616 of question-market risk and the only lane still trading
   sub-0.10 live (75 open legs, $730, 0% adjudicated; booked record there 14 legs, 14 losses). Not a
   money-maker; it is the reason no money question can be answered.
2. **The 168h field** (approved 12-02, absent from v74) — 3 open legs / $300, and today's finding says
   they are all in the band where selection is measured. Cheap, already approved, still unapplied.
3. **Item 1's decision rule** — instrument exists and gate is met; rule needs an absolute floor and
   band stratification before it can be trusted either way.
4. **Item 4** — parked behind item 2, by the standing rule.
5. **Item 5** — closed; re-read costs 40s/day and stays closed.

## 6. What would unlock a rule (stated so tomorrow does not re-derive it)

- **Sub-0.10 band rule** (cap or exclude): needs **40 filled sub-0.10 legs** with a clustered CI
  excluding zero on the filled side alone. At 21 now and 0.4–0.8 new per day, that is ~25–45 days —
  i.e. around go-live. The STANDARD merge would supply ~90 band legs at once instead.
- **Item 1**: a shadow that books fill-conditional PnL per band, plus an absolute floor (≥0% or "not
  worse than the taker cohort's own CI bound"), otherwise it can pass while losing.
- **Item 2**: merge, then the 60% coverage read the path already specifies.

## 7. Negative results (today's honest answer)

- No new rule. No cell of the filled book has a CI excluding zero on the positive side; the one
  CI-negative cell (sub-0.10 difference) is a difference, not a return.
- No changelog item changes anything we trade; no forum evidence is reachable; no paper transfers.
- The within-market identification — the only clean one — does not exist on our data (7 mixed groups).
