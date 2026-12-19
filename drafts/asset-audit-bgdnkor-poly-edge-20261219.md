# Asset audit — `bgdnkor/poly-edge` (2026-12-19)

**Verdict: 🔴 DROP on adoption, ⚪ ONE useful name — the live run shows a third way a negRisk "arb" is
fake that we had not labelled: the event's outcome list is incomplete (61 active legs of 128 slots, 67
unfilled placeholders), and every "EXECUTABLE" verdict it printed today was that.** MIT, zero
dependency, and the depth walker is real — but it has **no fee model and no completeness test**.

Dashboard: http://192.168.1.10:3013/drafts/asset-audit-bgdnkor-poly-edge-20261219

*(Not the same repo as `dovafy-labs/polyedge-extension`, audited 2026-12-17 — different author,
different artifact.)*

---

## Anatomy

| Fact | Value |
|---|---|
| Licence | **MIT** ✓ |
| Provenance | created 2026-12-19T05:32:39Z, pushed 10:58Z; last commit "v1.2.0: add Polymarket live whale tracker & trades" |
| Size | 6 files / 72 KB: `poly_edge.py` **38 KB / 826 LOC**, `docs/index.html` 27.6 KB (client-side dashboard), `SKILL.md`, `docs/endpoint.json` |
| Deps | **none** — Python 3.10+ stdlib only, keyless; verifier: only `clob/gamma/data-api.polymarket.com`, no `subprocess`/`eval`/`exec` |
| Surfaces | CLI (`arb`, `verify`, `spreads`, `scan`, `book`), **stdio MCP server** (5 tools), an Agent Skill, a static dashboard |
| Money funnel | **$29 USDC "Pro Automation Pack"** (daemon, imbalance scanner, snapshot recorder) + a Telegram bot on the dashboard page |

## What the code actually does

- `arb` — sums YES **mid prices** (`outcomePrices` from gamma) over the event's *active* legs;
  `sum < 1` → `UNDERPRICED_BASKET`, `sum > 1` → `OVERROUND_SHORT`. No depth, no fees.
- `verify` — the good part: walks real `clob.polymarket.com/book` asks/bids across all legs in
  parallel, VWAP at 100/500/1,000 shares, reports the bottleneck leg and a
  **`EXECUTABLE` vs `PHANTOM_ILLIQUID`** verdict.
- **`fee` appears 0 times in the file.** Its headline field is called `net_edge_pct` and it is
  `(1 − ΣVWAP)×100` — net of the depth walk only.

## Run live today (this audit)

```
$ python3 poly_edge.py arb --min-edge 0.5 --min-vol 5000
  61 legs  Σmid 0.8995  +10.05%  UNDERPRICED_BASKET  $755,240  Presidential Election Winner 2028
  44 legs  Σmid 0.9490   +5.10%  UNDERPRICED_BASKET  $597,477  Republican Presidential Nominee 2028
  30 legs  Σmid 1.0340   -3.40%  OVERROUND_SHORT     $379,411  NBA: 2027 Champion
  54 legs  Σmid 1.0270   -2.70%  OVERROUND_SHORT     $307,489  French Presidential Election Winner
   6 legs  Σmid 1.0135   -1.35%  OVERROUND_SHORT     $335,799  "Avengers: Doomsday" Opening Weekend
```

`verify` on the first one is its one **EXECUTABLE** verdict of the session:

```
Event: Presidential Election Winner 2028 (61 legs) | Verdict: EXECUTABLE (BUY_ALL_YES)
Mid sum 0.8995 (+10.05%) | Top-of-book Ask/Bid sum 0.945/None (real top edge: +5.50%)
Optimal fill 5,899.7 shares (~$167.17 peak net profit)
  100 sh  VWAP 0.9479  +5.21%  FILLABLE   bottleneck Stephen Miller (6,768,628 sh)
 1000 sh  VWAP 0.9547  +4.53%  FILLABLE
```

`verify nba-2027-champion` → **PHANTOM_ILLIQUID** (bottleneck Brooklyn Nets, 0 shares). So the depth
verifier does its job on the illiquidity case.

## Why the EXECUTABLE verdict is wrong — the incomplete outcome set

Pulled the same event from gamma myself:

- **`markets` = 128 slots, only 61 active.** The other 67 are placeholder markets titled
  **"Person AO", "Person AP", "Person AR" …** — Polymarket pre-creates slots for candidates it has
  not listed yet.
- The same is true of every event in that `arb` table: `republican-presidential-nominee-2028`
  **44 active of 128** ("Person W/X/Y" placeholders), `nba-2027-champion` **30 active of 36**
  ("Team A"…"Team F").
- Buying YES on the 61 listed legs pays **$1 only if the winner is one of those 61**. The $1 is not
  an identity; it is a bet. The event's own mid sum — **0.8995** — is the price the market puts on
  exactly that condition; the asks cost **0.945**. So the "+5.50% top-of-book edge" is paying 94.5¢
  for a claim the event itself prices at 89.95¢: **negative by construction, before fees.**

Numbers I computed on the live book (all 61 legs have an ask; Σ best ask = 0.945 exactly, matching
their print):

| fee rate (our proxy) | Σ fee/share over 61 legs | net edge |
|---|---|---|
| 0.03 | 0.0265 | +2.85% |
| **0.04 (politics+finance)** | **0.0354** | **+1.96%** |
| 0.05 | 0.0442 | +1.08% |
| 0.07 (crypto) | 0.0619 | **−0.69%** |

Even the gross-of-nothing number is really **−4.5¢ against mid**, and this is a 61-leg taker basket
(61 sequential orders) whose payout hinges on an unlisted candidate not winning a 2028 election.

Our own repo already carries the lesson (`asset-audit-almach-20261211.md`: "the unseen outcomes hold
the missing probability mass"; complete-set 0/77 at parity, NegRisk basket −2.20¢). What this repo
adds is a **live, named instance** and the third failure mode worth writing into the rule:

1. **mid illusion** — no depth behind the price (their `PHANTOM_ILLIQUID`),
2. **missing leg** — a leg with no book at all (their `missing_asks/bids` guard),
3. **unfilled option slots** — the list is not the outcome space (they have **no** test for this, and
   it is what their one EXECUTABLE verdict trips on).

## NOT portable

- The MCP server as a tool grant — 5 read-only tools over the same public endpoints we already query,
  behind a $29 upsell for the daemon.
- `arb`'s mid-price scanner (strictly worse than our sampler's cumulative-depth fields).
- The dashboard (`docs/index.html`) — client-side viewer for the same endpoints.

## Honest caveats

- I executed `arb`, `verify` (×2) and `spreads`; I did not read all 826 lines, and the whale-tracker
  endpoint added in v1.2.0 was not exercised.
- The `verify` depth walk is genuinely better than its `arb` scanner, and the author's README does
  tell you to use it — the failure is a missing gate, not a hidden one.
- The repo is hours old (created 2026-12-19 05:32Z) with 0 stars; no issue history to check.
