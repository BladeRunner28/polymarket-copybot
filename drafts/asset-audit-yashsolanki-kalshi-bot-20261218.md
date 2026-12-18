# Asset audit — `YashSolanki2007/kalshi-bot` (2026-12-18)

**Verdict: ⚪ WATCH — the repo is misnamed, and it is the most careful negative result we have seen on
BTC five-minute market making: "All 42 tested configurations lost money across 1,110 Polymarket.com
BTC Up/Down markets."** No licence → read-only, but the findings are citable and they agree with our
own BTC up/down measurement. No code adopted.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-yashsolanki-kalshi-bot-20261218

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **none** — no `LICENSE` in tree → all-rights-reserved, copy nothing |
| Name vs content | `kalshi-bot` holds **Polymarket** BTC 5m research — no Kalshi code found in the tree |
| Size | 244 entries, 52 root scripts + `output/` (181 files, **116 MB** of CSVs); repo 143 MB on clone |
| Provenance | created 2026-09-15, pushed 2026-12-18, author Yash Solanki, single visible commit at depth 1 |
| Tests | `test_cancellation.py`, `test_inside_vol.py`, `test_maker_quotes.py`, `test_position_risk.py` exist; no CI |
| Language/topics | Python + HTML leaderboard; no topics set |

## The headline result (report.md, 40 KB)

- Sample: **1,110** Polymarket BTC Up/Down 5-minute markets, **Aug 18–21 2026 UTC**; 1,152 scheduled,
  38 had no usable Up trades, 4 no opening reference; the 4¢ baseline traded in 1,109 of 1,110.
- Pricing from Chainlink reports (60-second TWAP settlement rule), 250 ms / 1,000 ms cancel-replace
  delay, 5 shares per side, ±25-share net cap, maker fee zero, **no rebate assumed**.
- Result at 250 ms, strict trade-through fill rule:

| Target width | Median live width | Shares filled | Settlement P&L | P&L/share |
|---|---|---|---|---|
| 2¢ | 5¢ | 104,469 | **−$2,957** | −2.83¢ |
| 4¢ | 6¢ | 94,482 | **−$2,755** | −2.92¢ |
| 6¢ | 7¢ | 85,044 | **−$2,474** | −2.91¢ |

- **All 42 configurations negative.** Adding 5-second trade VWAP "produced virtually the same loss per
  share"; signed flow "improved modestly"; widening the side facing pressure "mainly reduced volume".
- **Fill-timing sensitivity is the sharpest finding**: the inside-spread rule averaged 7.74 fills per
  round (median 4) and over 2,825 rounds the simulated result **fell from +$705.19 to −$65.07 when
  fills required 100 ms of resting time after arrival** — and they say plainly that the rule "was
  selected after reviewing the data".
- Every regression policy in the cancellation study lost money in the replay.

## The part that touches our lane directly

**Cross-market maker rankings (Dec 8–13, 2026 UTC)** — 161 repeat makers, 24 multi-asset, with
addresses, matched across **9,216 markets** (BTC/ETH/SOL/XRP at 5m and 15m), 9,899,052 rows →
6,178,816 maker fills in 3,720,236 trades:

- Broadest benchmark: `0x54ec56…f873e4` qualified in all eight series, $1.107M maker notional,
  ~+$13,547 across them — and its own split shows why duration matters: **+$5,216 BTC 5m but −$808
  BTC 15m**.
- Only **two** of the 24 larger wallets had positive maker-only settlement P&L in *both* BTC durations
  in *both* halves (e.g. `0x036306a3…` +$617/+$950 5m and +$1,141/+$459 15m) — and they state both were
  "selected with hindsight" with "no fresh validation period after selection".

**Wallet persistence** (Aug 14–21): 94 of 99 ranked makers returned in the next four days, 79 appeared
on all four; next-market recurrence 66.3% for any maker → 87.9% for the selected group → **89.5% for
top-100 by maker volume**. Their own reading: *"The high-volume group's result illustrates why repeat
activity alone is insufficient to establish superior execution."* Four months later **at least 46 of 99
appeared again** (Dec 8–14) — recurrence established, performance over the gap explicitly **not**
measured.

**Cross-check I ran — no overlap with our book.** None of their 161 repeat makers or 24 major
multi-asset wallets appears among the **455 distinct wallet addresses** in our `PaperTrade` +
`DecisionJournal` (0 ∩ 0). Expected — our flow is esports-dominated and this family is one we skip —
but it is now stated rather than assumed.

## Fit against our measurements

- Our own counterfactual on the same family: card `btc-noncopy-lanes-read` — **1,469 of 1,469
  btc-updown decisions are skips**, counterfactual mean edge **−$0.0522 per $1**, CI [−0.0939, −0.0096].
  Their −2.92¢ per filled share on the *maker* side is the same conclusion reached from the other side
  of the book.
- OrcaLayer's release the same week adds the population view (market makers +$1.16M, "everyone else"
  −$5.49M, only two-sided makers persist). Three independent reads, one direction: **no side to take
  in BTC up/down, and no persistent wallet to follow in it.**
- The **persistence design** here is more careful than the standard version — it distinguishes
  *recurrence* (did the address come back) from *execution quality* (did it earn), and it says when a
  shortlist was chosen with hindsight. Worth borrowing as a method for our own wallet list.
- The **HF archives** it builds on (`estradax/polymarket-5m-updown`,
  `estradax/polymarket-15m-updown`, `mileswangs/polymarket-btc-updown-5m-orderbook-tick-data`) are
  already in our `data/research-asset-queue.json` and earlier weekly briefs — **not a new data lead**.

## NOT portable

- Code: unlicensed. The replay harness is interesting but not liftable.
- Leaderboard HTML and per-round CSVs (116 MB) — a UI and a data dump for a family we skip by rule.
- Anything here as a trading signal: their own text says the ranking "cannot establish wallet
  ownership or future profitability", and the two BTC-positive wallets were hindsight picks.

## Honest caveats

- I read `report.md`, the cross-market and persistence READMEs, and the rankings; I did **not** re-run
  the 42-configuration replay (it needs the PMData/HF archives and hours of compute) — **the P&L
  numbers above are the repo's, not re-derived here.** What I verified myself: the rankings CSV shape
  (161 / 24 addresses), and the zero overlap with our 455 addresses.
- Sample is four days (Aug 18–21) for the quoting study, six days (Dec 8–13) for the rankings — no
  claim survives as a live edge on that, and the author doesn't make one.
