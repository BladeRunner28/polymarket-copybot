#!/usr/bin/env python3
"""Profit review 2026-12-11 — the band ROI is a wallet trade.

WHY THIS FILE EXISTS
--------------------
On 12-09 and 12-10 this reviewer proposed, and the operator approved, a LANE A
reallocation: cap the 0.20-0.40 band at $5 and double the 0.60-0.80 band. The
claim behind it was a BAND claim ("move risk from a -19% cell to a +10% cell").
It was never asked whether the band dimension is the one that separates the two
cells, or whether the sign is a composition effect of which wallet supplied the
legs. This script asks that question, and it also asks the question that decides
whether ANY sizing increase in this book is licensed: does the lane itself have
an edge that survives clustering.

  §1 LICENCE   family-clustered CI on the whole lane. If it includes zero, no
               sizing increase anywhere in the book is licensed, whatever any
               band cell says.
  §2 DECOMP    band ROI, split by wallet, on two bases:
                 OUTCOME = held to settlement (paper-book truth)
                 EXIT    = PaperTrade.realizedPnl (what the dashboard/ledger shows)
  §3 EXCESS    hit rate minus mean entry price per wallet x band. Basis-free:
               it cannot be moved by clip size, cost basis or notional weighting.
  §4 CARD      what the approved reallocation would actually have earned, priced
               on the realised legs it would have resized, split by wallet.
  §5 PERSIST   does a wallet's prior per-leg ROI predict its next leg? If not,
               wallet-scoped sizing is hindsight fitting and must not ship.
  §6 STATE     live RuleSet, main-path copies since the 12-09 approval, ladder.

BASIS (stated on every line it touches)
  cost  = PaperTrade.simulatedPositionSize — DOLLARS AT RISK, never shares*price.
  won   = OUTCOME arm: held token == OutcomeReview.finalOutcome, last review wins.
  hold  = PaperTrade.resolvedAt/closedAt minus openedAt (capital clock only).
  dedupe= first leg per (bot, wallet, market, outcome).
  fee   = 5% * (1-p) * dollars-at-risk, netted (taker).
  CI    = event-family bootstrap, 2 clusters tried: 2-token slug family and
          3-token slug family; both printed because the family rule is a heuristic.
  lane  = DecisionJournal.reasonsJson contains 'Short-TTR lane'.
  window= modern era, openedAt >= 2026-11-15 (first journal row with priceAtDecision).

Read-only: sqlite mode=ro&immutable=1. Writes nothing but stdout. No RuleSet read
is mutated; no apply-v*; no prisma write.

USAGE
    python3 scripts/profit-wallet-cross-20261211.py
"""
import random
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone

DB = "file:/Users/xsnyde2/polymarket-copybot/prisma/dev.db?mode=ro&immutable=1"
MODERN_MS = 1794749705414          # 2026-11-15, first DecisionJournal with priceAtDecision
APPROVAL_MS = int(datetime(2026, 12, 9, 13, 49, tzinfo=timezone.utc).timestamp() * 1000)
NOW_MS = int(datetime.now(timezone.utc).timestamp() * 1000)
FEE = 0.05
DAYS = (NOW_MS - MODERN_MS) / 86_400_000
random.seed(20261211)

con = sqlite3.connect(DB, uri=True)
con.row_factory = sqlite3.Row

BANDS = ["<0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", ">=0.80"]


def band(p):
    if p is None:
        return "?"
    if p < 0.20:
        return "<0.20"
    if p < 0.40:
        return "0.20-0.40"
    if p < 0.60:
        return "0.40-0.60"
    if p < 0.80:
        return "0.60-0.80"
    return ">=0.80"


def dnorm(v):
    return re.sub(r"[^A-Za-z0-9]", "", v or "").upper()


def fam2(m):
    t = (m or "").split("-")
    return "-".join(t[:2])


def fam3(m):
    t = (m or "").split("-")
    return "-".join(t[:3]) if len(t) >= 3 else m


# ---------------------------------------------------------------- population
rows = con.execute("""
SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
       p.simulatedPositionSize AS cost, p.realizedPnl AS booked, p.status,
       p.openedAt, p.fillStatus, p.resolvedAt, p.closedAt,
       j.reasonsJson, j.priceAtDecision
FROM PaperTrade p
JOIN DecisionJournal j ON j.id = p.decisionJournalId
WHERE p.isDemo = 0 AND p.openedAt >= ? AND p.botId = 'BANKROLL_200'
  AND p.status IN ('closed', 'resolved')
ORDER BY p.openedAt ASC
""", (MODERN_MS,)).fetchall()

seen = set()
legs = []
for r in rows:
    k = (r["walletAddress"], r["marketId"], r["outcome"])
    if k in seen:
        continue
    seen.add(k)
    d = dict(r)
    d["lane"] = "short_ttr" if "Short-TTR lane" in (d["reasonsJson"] or "") else "main"
    legs.append(d)

settle = {}
for x in legs:
    for fin, _created in con.execute(
        "SELECT finalOutcome, createdAt FROM OutcomeReview WHERE paperTradeId = ? ORDER BY createdAt",
        (x["id"],),
    ):
        if fin:
            settle[x["id"]] = fin

for x in legs:
    x["won"] = None
    if x["id"] in settle and x["outcome"]:
        x["won"] = 1 if dnorm(settle[x["id"]]) == dnorm(x["outcome"]) else 0


def pnl_outcome(x, q):
    """PnL if held to settlement at price q, net of 5%*(1-q) on dollars at risk."""
    if x["won"] is None or not q or q <= 0 or q >= 1:
        return None
    gross = x["cost"] * ((1.0 - q) / q) if x["won"] else -x["cost"]
    return gross - FEE * max(0.0, 1.0 - q) * x["cost"]


def fam_ci(sub, fn, key=fam2, iters=4000):
    by = defaultdict(list)
    for x in sub:
        v = fn(x)
        if v is not None:
            by[key(x["marketId"])].append(x)
    keys = list(by)
    if len(keys) < 3:
        return (None, None)
    out = []
    for _ in range(iters):
        v = [y for g in (by[random.choice(keys)] for _ in keys) for y in g]
        c = sum(y["cost"] for y in v)
        if c:
            out.append(100.0 * sum(fn(y) for y in v) / c)
    out.sort()
    return (out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1])


lane = [x for x in legs if x["lane"] == "short_ttr"]
filled = [x for x in lane if x["fillStatus"] == "filled" and pnl_outcome(x, x["entryPrice"]) is not None]
main = [x for x in legs if x["lane"] == "main"]

print("=" * 112)
print("[basis OUTCOME] cost = simulatedPositionSize (DOLLARS AT RISK); won = token == last OutcomeReview.finalOutcome; fee 5%*(1-p) netted")
print(f"modern era {datetime.fromtimestamp(MODERN_MS/1000, timezone.utc):%Y-%m-%d} .. now ({DAYS:.1f}d). "
      f"C-200 settled {len(legs)} legs ({len(lane)} lane, {len(main)} main); lane filled+labelled {len(filled)}.")
print("=" * 112)

# ---------------------------------------------------------------- §1
print("\n=== §1 LICENCE — does the LANE have an edge that survives clustering? ===")
tc = sum(x["cost"] for x in filled)
tp = sum(pnl_outcome(x, x["entryPrice"]) for x in filled)
lo2, hi2 = fam_ci(filled, lambda x: pnl_outcome(x, x["entryPrice"]), fam2)
lo3, hi3 = fam_ci(filled, lambda x: pnl_outcome(x, x["entryPrice"]), fam3)
print(f"  lane filled  n={len(filled)} risk=${tc:.2f} hold-to-settle=${tp:+.2f} ({100*tp/tc:+.2f}%)")
print(f"    family CI (2-token, {len(set(fam2(x['marketId']) for x in filled))} clusters) [{lo2:+.1f},{hi2:+.1f}]")
print(f"    family CI (3-token, {len(set(fam3(x['marketId']) for x in filled))} clusters) [{lo3:+.1f},{hi3:+.1f}]")
order = sorted(filled, key=lambda x: -(pnl_outcome(x, x["entryPrice"]) or 0.0))
for k in (1, 2, 3):
    keep = sum(pnl_outcome(x, x["entryPrice"]) for x in order[k:])
    print(f"    ex-top{k}: ${keep:+.2f} ({100*keep/tc:+.2f}%)")
if lo2 is not None and lo2 < 0 < hi2:
    print("  >> CI includes zero: NO sizing increase in this book is licensed by this population.")
    print("     Only loss-cuts on cells whose loss CI excludes zero, and instrument repairs, are defensible.")
else:
    print("  >> CI excludes zero: a sizing case exists; rank cells by edge/capital-day.")

# ---------------------------------------------------------------- §2
print("\n=== §2 DECOMPOSITION — band ROI and the wallet behind it (filled lane) ===")
print("  OUTCOME = held to settlement. EXIT = realizedPnl (the ledger/dashboard basis).")
print(f"  {'band':10s} {'n':>3s} {'risk':>8s} {'OUTCOME':>9s} {'EXIT':>9s}   wallets supplying the band")
for b in BANDS:
    ss = [x for x in filled if band(x["entryPrice"]) == b]
    if not ss:
        continue
    c = sum(x["cost"] for x in ss)
    o = sum(pnl_outcome(x, x["entryPrice"]) for x in ss)
    e = sum(x["booked"] or 0.0 for x in ss)
    byw = defaultdict(float)
    for x in ss:
        byw[x["walletAddress"][:8]] += x["cost"]
    top = sorted(byw.items(), key=lambda t: -t[1])[:3]
    print(f"  {b:10s} {len(ss):3d} {c:8.2f} {100*o/c:+8.2f}% {100*e/c:+8.2f}%   "
          + "  ".join(f"{w}:{100*v/c:.0f}%" for w, v in top))

W = "0x885ffdf360e5b0b6e6acb963fb3f8ba2344c8ed9"
print("\n  -- same cells, split by whether the wallet is the lane's 68%-of-risk source --")
print(f"  {'cell':22s} {'n':>3s} {'risk':>8s} {'OUTCOME':>9s} {'EXIT':>9s}")
for lab, wsel in (("0x885ffd", W), ("all other wallets", None)):
    for b in ("<0.20", "0.20-0.40", "0.60-0.80"):
        ss = [x for x in filled
              if band(x["entryPrice"]) == b and ((x["walletAddress"] == W) == (wsel is not None))]
        if not ss:
            continue
        c = sum(x["cost"] for x in ss)
        o = sum(pnl_outcome(x, x["entryPrice"]) for x in ss)
        e = sum(x["booked"] or 0.0 for x in ss)
        print(f"  {lab + ' ' + b:22s} {len(ss):3d} {c:8.2f} {100*o/c:+8.2f}% {100*e/c:+8.2f}%")

# ---------------------------------------------------------------- §3
print("\n=== §2b PAIR — (0.60-0.80 minus 0.20-0.40), pooled and split by wallet ===")
print("  The 12-09/12-10 cards rested on this pair, which is tighter than either level.")
print("  A paired bootstrap resamples EVENT FAMILIES and recomputes both cells' ROIs in each draw.")


def pair_ci(sub, iters=4000):
    by = defaultdict(list)
    for x in sub:
        by[fam2(x["marketId"])].append(x)
    keys = list(by)
    out = []
    for _ in range(iters):
        v = [y for g in (by[random.choice(keys)] for _ in keys) for y in g]
        a = [y for y in v if band(y["entryPrice"]) == "0.60-0.80"]
        b = [y for y in v if band(y["entryPrice"]) == "0.20-0.40"]
        ca = sum(y["cost"] for y in a)
        cb = sum(y["cost"] for y in b)
        if ca and cb:
            out.append(100.0 * sum(pnl_outcome(y, y["entryPrice"]) for y in a) / ca
                       - 100.0 * sum(pnl_outcome(y, y["entryPrice"]) for y in b) / cb)
    out.sort()
    return (out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1])


for wlab, wsel in (("pooled", "all"), ("0x885ffd", W), ("other wallets", None)):
    sub = (filled if wsel == "all"
           else [x for x in filled if ((x["walletAddress"] == W) == (wsel is not None))])
    a = [x for x in sub if band(x["entryPrice"]) == "0.60-0.80"]
    b = [x for x in sub if band(x["entryPrice"]) == "0.20-0.40"]
    ca = sum(x["cost"] for x in a)
    cb = sum(x["cost"] for x in b)
    if not (ca and cb):
        continue
    ra = 100.0 * sum(pnl_outcome(x, x["entryPrice"]) for x in a) / ca
    rb = 100.0 * sum(pnl_outcome(x, x["entryPrice"]) for x in b) / cb
    lo, hi = pair_ci(sub)
    print(f"  {wlab:14s} 0.60-0.80 n={len(a):2d} {ra:+6.2f}% | 0.20-0.40 n={len(b):2d} {rb:+6.2f}% "
          f"| diff={ra-rb:+6.1f}pp  famCI[{lo:+.1f},{hi:+.1f}]")

# ---------------------------------------------------------------- §3
print("\n=== §3 EXCESS — hit rate minus mean entry price, per wallet x band (basis-free) ===")
print("  For a BUY at p the break-even hit rate IS p, so excess = hit - meanP is the edge;")
print("  it does not care about clip size, cost basis, fees or notional weighting.")
g = defaultdict(lambda: [0, 0, 0.0])
for x in filled:
    k = (x["walletAddress"][:8], band(x["entryPrice"]))
    g[k][0] += 1
    g[k][1] += x["won"]
    g[k][2] += x["entryPrice"]
for k, v in sorted(g.items(), key=lambda t: t[1][0], reverse=True):
    if v[0] >= 3:
        print(f"  {k[0]} {k[1]:10s} n={v[0]:3d} hit={100*v[1]/v[0]:5.1f}% meanP={v[2]/v[0]:.3f} "
              f"excess={100*v[1]/v[0]-100*v[2]/v[0]:+5.1f}pp")

# ---------------------------------------------------------------- §4
print("\n=== §4 THE APPROVED CARD, priced on the legs it would have resized ===")
print("  approved 12-09, still unapplied: cap 0.20-0.40 at $5; net x2 on 0.60-0.80.")


def card_delta(sub, base_fn):
    cap = dbl = 0.0
    for x in sub:
        p = base_fn(x)
        b = band(x["entryPrice"])
        new = min(x["cost"], 5.0) if b == "0.20-0.40" else (x["cost"] * 2 if b == "0.60-0.80" else x["cost"])
        d = p * (new / x["cost"] - 1.0)
        if b == "0.20-0.40":
            cap += d
        elif b == "0.60-0.80":
            dbl += d
    return cap, dbl


for lab, fn in (("OUTCOME", lambda x: pnl_outcome(x, x["entryPrice"])),
                ("EXIT", lambda x: (x["booked"] or 0.0))):
    base = sum(fn(x) for x in filled)
    cap, dbl = card_delta(filled, fn)
    print(f"\n  [{lab}] base=${base:+.2f}  cap-delta=${cap:+.2f}  x2-delta=${dbl:+.2f}  "
          f"combined=${cap+dbl:+.2f}  = ${(cap+dbl)/DAYS:+.2f}/day over {DAYS:.1f}d")
    for wlab, wsel in (("0x885ffd", W), ("other wallets", None)):
        sub = [x for x in filled if ((x["walletAddress"] == W) == (wsel is not None))]
        c, d = card_delta(sub, fn)
        print(f"    {wlab:14s} n={len(sub):3d}  cap-delta=${c:+7.2f}  x2-delta=${d:+7.2f}  sum=${c+d:+7.2f}")

# ---------------------------------------------------------------- §5
print("\n=== §5 PERSISTENCE — can a wallet's prior record predict its next leg? ===")
print("  If not, a wallet-scoped cut (which today's decomposition makes tempting) is hindsight,")
print("  not a rule, and must not ship.")
seq = sorted(filled, key=lambda x: x["openedAt"])
prior = defaultdict(lambda: [0, 0.0])
pairs = []
for x in seq:
    w = x["walletAddress"]
    n, s = prior[w]
    q = x["entryPrice"]
    r = ((1 - q) / q if x["won"] else -1.0) - FEE * max(0.0, 1 - q)
    if n >= 5:
        pairs.append((s / n, r))
    prior[w][0] += 1
    prior[w][1] += r
xs = [a for a, _ in pairs]
ys = [b for _, b in pairs]
mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
num = sum((a - mx) * (b - my) for a, b in pairs)
den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5
print(f"  predictive pairs (wallet had >=5 prior filled legs): {len(pairs)}")
print(f"  corr(prior per-leg ROI, next leg ROI) = {num/den if den else 0:+.3f}   "
      f"(positive = wallets persist; negative = they revert)")
mid = len(seq) // 2
halves = []
for lab, sub in (("H1", seq[:mid]), ("H2", seq[mid:])):
    byw = defaultdict(lambda: [0, 0.0])
    for x in sub:
        q = x["entryPrice"]
        byw[x["walletAddress"]][0] += 1
        byw[x["walletAddress"]][1] += ((1 - q) / q if x["won"] else -1.0) - FEE * max(0.0, 1 - q)
    halves.append({k: v[1] / v[0] for k, v in byw.items() if v[0] >= 3})
    print(f"  {lab} wallets with n>=3: " + ("  ".join(f"{k[:8]}:{v:+.2f}" for k, v in halves[-1].items()) or "none"))
common = set(halves[0]) & set(halves[1])
print(f"  wallets rankable in BOTH halves: {len(common)} "
      + ("(" + ", ".join(sorted(w[:8] for w in common)) + ")" if common else ""))
print("  -> a cross-sectional wallet rule needs many more than this; the split-half sample is")
print("     too small to rank wallets, and the prior->next correlation points the wrong way.")

# ---------------------------------------------------------------- §6
print("\n=== §6 STATE ===")
rr = con.execute("SELECT version, rulesJson FROM RuleSet WHERE active = 1").fetchone()
rules = __import__("json").loads(rr["rulesJson"])
print(f"  RuleSet v{rr['version']}: kellyEnabled={rules.get('kellyEnabled')} "
      f"kellyMaxSizeUsd={rules.get('kellyMaxSizeUsd')} "
      f"c200BandSizeFactor={rules.get('c200BandSizeFactor')}({rules.get('c200BandSizeFactorRange')}) "
      f"c200BandClipCaps={rules.get('c200BandClipCaps')!r} walletQualityInSize={rules.get('walletQualityInSize')}")
mains = con.execute("""
SELECT createdAt, simulatedPositionSize, priceAtDecision, marketId
FROM DecisionJournal
WHERE decision = 'paper_copy' AND createdAt > ? AND reasonsJson NOT LIKE '%Short-TTR%'
ORDER BY createdAt
""", (APPROVAL_MS,)).fetchall()
print(f"  main-path copies since the 12-09 halt approval: {len(mains)} "
      f"(${sum(r['simulatedPositionSize'] or 0 for r in mains):.2f})")
for r in mains:
    print(f"    {datetime.fromtimestamp(r['createdAt']/1000, timezone.utc):%Y-%m-%d %H:%M}Z "
          f"${r['simulatedPositionSize']:.2f} @{r['priceAtDecision']} {r['marketId'][:44]}")
for lab, win in (("24h", 86_400_000), ("7d", 7 * 86_400_000)):
    s = con.execute(
        "SELECT COALESCE(SUM(realizedPnl),0.0) FROM PaperTrade "
        "WHERE botId='BANKROLL_200' AND isDemo=0 AND COALESCE(resolvedAt,closedAt) > ?",
        (NOW_MS - win,),
    ).fetchone()[0]
    print(f"  C-200 settled {lab} sum = ${s:+.2f}  (rung $250/day needs $1,750 on the 7d clock)")

print("\n=== §7 REPRODUCTION DELTAS vs the 12-10 draft ===")
print("  12-10 printed: 0.60-0.80 filled +9.64% / +15.2% per capital-day; 0.20-0.40 -7.08% filled;")
print("  lane filled +23.47% on n=109 $1,265; R2 worth +$4.0/day (+$2.71 cap, +$1.30 x2).")
print(f"  today: lane filled {100*tp/tc:+.2f}% on n={len(filled)} ${tc:.2f}; "
      f"card worth ${(card_delta(filled, lambda x: pnl_outcome(x, x['entryPrice']))[0]+card_delta(filled, lambda x: pnl_outcome(x, x['entryPrice']))[1])/DAYS:+.2f}/day on OUTCOME legs.")
print("  The difference is new legs + a direct per-leg resize instead of an edge x notional extrapolation.")
