# Asset audit — JackieInv2/prediction-market-arbitrage-scanner — 2026-12-31

**Verdict: DROP as code (`license: none`, 1 commit created and pushed 6 seconds apart, and its whole design document
is a local file that was never published) — but its one verifiable citation is the find of the series: an ACM Web
2027 paper that measures exactly our business and finds copy-trading Polymarket smart money does not replicate.**
28 files (22 py, 2 csv, 1 md, 1 yaml, 1 txt), 312 KB, **1 commit** (`cda3f07`), created
2026-12-31T04:43:04Z → pushed 04:43:10Z, 0★. IOC screen **exit 0, no pattern matched**. **Its 41 tests pass**
(`pytest tests -q`, `/tmp/venv_ab` + `requests`). Candidate from `copybot-edge-scan` 2026-12-31T05:40Z.

## Provenance: every threshold cites a file that is not in the repo

The code repeatedly defers to `~/workspace/research_notes/prediction-market-strategies/synthesized-strategy.md`
(`README.md:10`, `config.py:25`, `config.py:69`, `strategies/market_making.py:7`, `strategies/volume_spike.py:3`).
That file is not published, so "Jia & Sun … profit factor >= 1.2 … bidirectional ratio <= 10%" and the POLBOTS
"581 wallets checked, 45 pass" replay cannot be checked against anything a reader can see. Repo created and pushed
six seconds apart with one commit = generated and pushed in a single shot.

## Its fee model — right shape, richer category table, one rounding error

```python
# prediction_market_system/fees.py:6-9
Polymarket taker: shares * fee_rate * price * (1 - price), peak at 50c.
  Crypto 0.07, Sports/Econ/Culture/Weather/Other 0.05,
  Finance/Politics/Tech/Mentions 0.04, Geopolitics 0. Masters pay $0.
Kalshi taker: round_up(0.07 * contracts * price * (1 - price)).  Maker = 1/4 taker.
```

That is the first donor with the correct **functional form** on both venues (`c·C·p·(1−p)`, not a flat % of price),
and its category table cross-checks against **our own captured venue schedules** (`data/fee-schedules.jsonl`,
4,428 rows): we hold rate **0.07** (45 markets: bitcoin/ethereum thresholds), **0.05** (3,483: match/sports),
**0.04** (410: elections, chancellors), **0.03** (292: season futures — UEFA/MLS/Ballon d'Or) and **0** (96: NFL
single games). Their table reproduces 0.07/0.05/0.04/0.00 and **misses the 0.03 tier** — which is the argument for
reading the venue's per-market `feeSchedule` (what we do) instead of a hand-written category table that has to be
re-typed every time the venue changes.

Two errors to name, both already known to us:

- `kalshi_taker_fee` rounds **up to the cent** (`math.ceil(amount*100 - 1e-9)/100`). Since 12-30 we know from
  `docs.kalshi.com/getting_started/fee_rounding` that the cent grid is the **non-direct-member** case; the fee
  itself is `ceil_6dp` and a direct member's balance grid is $0.0001, with rounding rebated per order.
- `kalshi_maker_fee` = `_round_up_to_cent(0.25 * kalshi_taker_fee(...))` — it ceilings the **already-ceiled**
  taker fee, compounding the grid error into the maker path.
- Floats everywhere, no `Decimal`, no venue documents captured.

## The find: arXiv:2610.34754 — copy trading Polymarket smart money, measured

`wallet_vetting.py:7` cites `Jia & Sun (arXiv:2610.34754)`. The id resolves (fetched today, HTTPS 200, 1 entry) to
**"Beyond Profit Rankings: Identifying, Understanding, and Evaluating Smart Money in Prediction Markets"**, Huaiyu
Jia (HKUST-GZ) et al., **ACM Web Conference 2027** (Dublin), v1 2026-10-26, **CC BY 4.0** — HTML full text read.
It reconstructs wallet-level Polymarket activity from on-chain data and then **runs the experiment we are running**:

**Profitability persistence (§4.2).** 1,101 candidate wallets, 1,088 forming 3,207 complete weekly pairings; test
observations 2,156. Base rate of a profitable next week **0.2493** (Brier). Previous-week profitability alone:
Brier **0.2306**; adding activity + PnL: **0.2278**, **AUC 0.681** (8.6 % better than the base rate) — previously
profitable wallets have **2.63× the odds** of being profitable next week. **But excluding zero-PnL weeks the effect
collapses: Brier 0.2459/0.2470, AUC 0.577.** Their own word: *"limited robustness."*

**Behavioural clustering (§4.3).** Six dimensions, 14 subgroups: 40.0 % prefer high-price entry, 51.3 % are
domain-focused, 43.5 % enter late. Cross-week retention 89.4 % for high-frequency trading but **34.8 %** for
low-price entry.

**The copy-trading result (§4.5.2, §4.6) — the part that matters to us:**

| Metric | Paper | Live |
|---|---|---|
| Executed BUYs | 283 | 20 |
| Entry candidates | 2,896 | 1,384 |
| **Candidate-to-fill** | **9.77 %** | **1.45 %** |
| Submitted FOK fill rate | 39.69 % | 100 % |
| Higher / equal / lower price vs source | 201 / 61 / 21 | **13 / 5 / 2** |
| Mean price gap per share | +0.01015 | +0.00619 |
| Median confirmation gap | – | 112 s |
| Entry cost | 693.46 pUSD | 20.36 USDC |
| Total PnL | **+44.18 pUSD** | **−3.04 USDC** |
| Largest-event PnL | +56.07 | – |
| **PnL excluding the largest event** | **−11.89 pUSD** | – |
| 18 paired closed trades | −3.23 | −3.19 |

> *"Historical profitability does not necessarily translate into persistent trading advantages or profitable copy
> trading."* (§5)

The follower-side identity they derive is the one our own account lives or dies by:
`π_S − π_F = (p_F − p_S) + (c_F − c_S)` — a higher entry price mechanically eats the follower's profit even when
both pick the right outcome. **94 % of their paper fills printed above the source price** (201 of 283) and the
median gap was a full cent per share.

### What that says about our book, in our own numbers

- Their paper book **+$44.18 is one trade**: drop the single ETH fill and it is **−$11.89**. Ours (tuning review
  #132, profit-recs 12-31): blended 30d **+$330.18 is 3 legs**; ex-top-3 **−$46.95**. Same shape.
- They lost money **live**, at a **112 s median confirmation lag**. Our median copy lag is **7 min (p90 22 min)** —
  roughly 4× slower — and our C-200 lane is **−$1.97/leg over 30 d (n = 215)**.
- Their candidate-to-fill (9.77 % paper / 1.45 % live) is the same order of magnitude as our flow (≈7 copy legs/day
  out of 238 daily signals).
- Their persistence read is the **pre-registered prior against the flow lever we have been looking for**: wallet
  selection predicts *activity*, not edge, and the edge vanishes once zero weeks are excluded.

## Wallet-vetting gates — the one thing worth measuring (and we have none)

`wallet_vetting.py` (131 lines) encodes six hard gates: `MIN_SETTLED_TRADES = 100`, `MIN_PROFIT_FACTOR = 1.2`,
`MAX_BIDIRECTIONAL_RATIO = 0.10`, `MAX_DAYS_SINCE_LAST_TRADE = 30`, `MAX_SINGLE_MARKET_SHARE = 0.50` (one-big-win),
`MAX_TRADES_PER_DAY_MAKER_FLAG = 50`, plus a speed-trader flag and a dual-window (all-time + 30 d) panel; score is
informational and **`passes()` requires every gate** — a high score never overrides a failed one.

Our code has **none of this**: `grep -rli 'profitFactor|bidirectional|profit_factor' src scripts` returns nothing;
wallets arrive from the leaderboard and radar seeds. So it is a real gap — but the paper above says to expect the
measurement to fail. Filed as a pre-registered read rather than a filter: **`rec-7b65ca6e54c3`** (lane R) — pass vs
fail settled excess, propose a seed filter only if CI-low > 0 at n ≥ 100 legs per arm; **no separation closes the
wallet-selection axis**. Refutation stated up front.

## Fit table

| Donor component | Ours | Verdict |
|---|---|---|
| Polymarket fee-by-category table (0.07/0.05/0.04/0) | `data/fee-schedules.jsonl` captured from the venue, incl. 0.03 they miss | ⚪ confirms our source-of-truth; **do not** hard-code a table |
| Kalshi ceil-to-cent + ceiled maker fee | corrected 12-30 (`ceil_6dp`, $0.0001 direct grid, per-order rebate) | ❌ wrong per the venue's own doc |
| `wallet_vetting.py` six hard gates | nothing equivalent | ✅ **ask `rec-7b65ca6e54c3`** (measure first; paper says it likely fails) |
| Copy-trading scaffold (paper engine, backtester, 4 strategies) | our live paper system, 215 legs / 30 d | ❌ nothing to take |
| Code (`license: none`, 1 commit) | — | ❌ nothing vendored |
| **arXiv:2610.34754** | our lane's core premise | ✅ **the keeper** — read, recorded on the cards |

## Sources

- Clone `/tmp/audit_20261231/pmas` (28 files, 1 commit `cda3f07`); `fees.py` (66), `wallet_vetting.py` (131),
  `strategies/copy_trading.py` (117) read; `requirements.txt` = `requests` only
- `pytest tests -q` → **41 passed in 0.03 s** (venv `/tmp/venv_ab`, python 3.14, `env -u PYTHONPATH`)
- IOC screen exit 0; `data/fee-schedules.jsonl` rate histogram computed locally (4,428 rows)
- `https://export.arxiv.org/api/query?id_list=2610.34754` (HTTP 200, 1 result) and
  `https://arxiv.org/html/2610.34754v1` (HTTP 200, 358 KB) — §4.2, §4.3, §4.5.2, §4.6, §5 read
- Could not run: their `scripts/run_backtest.py` end-to-end (needs `requests` only, but the demo Kalshi data is
  synthetic — nothing to learn from a run)
