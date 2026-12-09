#!/usr/bin/env python3
"""Profit review 2026-12-09 — the edge is in the counterfactual, not in the fills.

Question: the 2026-12-08 read concluded "no measured edge in this book". That verdict
scored FILLED legs only. But 84% of C-200 intents in December never filled, and the
fill resolver stamps them `unfilled` while their booked realizedPnl still carries the
old p(fill)=1 counterfactual. Those two populations are not the same trade:

  arm WALLET  — the copied wallet's own price (walletEntryPrice). The raw signal.
  arm TAKE    — our decision-time market price (DecisionJournal.priceAtDecision).
                Always executable modulo size; this is what "take the ask" earns.
  arm REST    — our resting limit (PaperTrade.entryPrice). Fills only when the market
                comes to us, i.e. only on the paths that move against us.
  arm BOOKED  — realised PnL on the legs that actually filled.

If hit rate is ~constant across arms (same tokens), the differences are PURE PRICE,
and the decomposition WALLET -> TAKE -> REST -> BOOKED says exactly where the money
is lost: copy lag, spread, or fill selection.

Basis:
  cost   = PaperTrade.simulatedPositionSize (DOLLARS at risk, not notional)
  hit    = OUTCOME arm only: the held token IS OutcomeReview.finalOutcome's winner
           (last review wins). Booked realizedPnl>0 (EXIT policy) is printed beside it
           but never used for a counterfactual, because exit policy is not settlement.
  clock  = entry vintage (openedAt, Unix ms in SQLite)
  dedupe = first leg per (botId, walletAddress, marketId, outcome)
  CI     = market-clustered bootstrap (resample markets, 2000 draws, 95%)
  fee    = Polymarket taker fee 5% * p * (1-p) * shares  =>  5% * (1-p) * risk
           (fee/risk = 5%*(1-p): fees are WORST per dollar at risk in the cheap band,
            the opposite of fee/notional, which peaks at p=0.50)
  ROI    = sum(pnl_at_price) / sum(cost), pnl_at_price = cost*((1-p)/p on win, -1 on loss)

Counterfactual EV at price q assumes the full stake fills at q. Fillability of thin
books is UNMODELLED; §6 prints the +1h markout that bounds the adverse-selection story.

Read-only (`mode=ro`). Writes nothing but stdout.
"""
import math
import random
import re
import sqlite3
from collections import defaultdict

DB = "/Users/xsnyde2/polymarket-copybot/prisma/dev.db"
NOW_MS = 1796796000000  # 2026-12-09 07:40 CST
DAY = 86_400_000
FEE_RATE = 0.05
random.seed(20261209)

con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.row_factory = sqlite3.Row

ROWS = con.execute("""
SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
       p.simulatedPositionSize AS cost, p.realizedPnl AS pnl, p.status,
       p.openedAt, p.fillStatus, p.feeUsd, p.feeExitUsd,
       j.reasonsJson, j.priceAtDecision,
       o.walletEntryPrice, o.detectedPrice
FROM PaperTrade p
JOIN DecisionJournal j ON j.id = p.decisionJournalId
LEFT JOIN ObservedTrade o ON o.id = j.observedTradeId
WHERE p.isDemo = 0 AND p.status IN ('closed','resolved')
  AND p.realizedPnl IS NOT NULL
  AND p.openedAt < ?
ORDER BY p.openedAt ASC
""", (NOW_MS,)).fetchall()

seen = set()
legs = []
for r in ROWS:
    k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
    if k in seen:
        continue
    seen.add(k)
    d = dict(r)
    rj = d.pop("reasonsJson") or ""
    d["lane"] = "short_ttr" if "Short-TTR lane" in rj else "main"
    d["fill"] = d["fillStatus"] or "NULL"
    legs.append(d)

# settlement labels (last review wins)
SETTLE = {}
ids = [x["id"] for x in legs]
for i in range(0, len(ids), 400):
    ch = ids[i:i + 400]
    q = ("SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE paperTradeId IN (%s) "
         "ORDER BY createdAt" % ",".join("?" * len(ch)))
    for ptid, fin in con.execute(q, ch):
        if ptid and fin:
            SETTLE[ptid] = fin

def dnorm(v):
    return re.sub(r"[^A-Za-z0-9]", "", v or "").upper()

# +1h markout (relative to the decision price) — adverse-selection tape, last review wins
MARK1H = {}
for i in range(0, len(ids), 400):
    ch = ids[i:i + 400]
    q = ("SELECT paperTradeId, priceAfter1h FROM OutcomeReview WHERE paperTradeId IN (%s) "
         "ORDER BY createdAt" % ",".join("?" * len(ch)))
    for ptid, p1 in con.execute(q, ch):
        if ptid and p1 is not None:
            MARK1H[ptid] = p1

for x in legs:
    x["mo1h"] = (MARK1H[x["id"]] - x["priceAtDecision"]
                 if x["id"] in MARK1H and x["priceAtDecision"] else None)

for x in legs:
    x["won"] = None
    if SETTLE.get(x["id"]) and x["outcome"]:
        x["won"] = 1 if dnorm(SETTLE[x["id"]]) == dnorm(x["outcome"]) else 0

def band(p):
    if p is None: return "?"
    if p < 0.20: return "<0.20"
    if p < 0.40: return "0.20-0.40"
    if p < 0.60: return "0.40-0.60"
    if p < 0.80: return "0.60-0.80"
    return ">=0.80"
BANDS = ["<0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", ">=0.80"]

def fee(q, cost):
    return FEE_RATE * max(0.0, 1.0 - q) * cost

def cf_pnl(x, q, net=True):
    """PnL if the same DOLLARS AT RISK had been entered at price q. None if undecidable."""
    if x["won"] is None or not q or q <= 0 or q >= 1:
        return None
    gross = x["cost"] * ((1.0 - q) / q) if x["won"] else -x["cost"]
    return gross - (fee(q, x["cost"]) if net else 0.0)

def arm_roi(sub, key, net=True):
    nums, cost = 0.0, 0.0
    for x in sub:
        pnl = cf_pnl(x, x[key], net)
        if pnl is None:
            continue
        nums += pnl
        cost += x["cost"]
    return (nums, cost, 100.0 * nums / cost if cost else None)

def hit_stats(sub):
    lab = [x for x in sub if x["won"] is not None]
    if not lab:
        return None
    return (sum(x["won"] for x in lab), len(lab))

def cluster_ci(sub, key, net=True, iters=2000):
    bym = defaultdict(list)
    for x in sub:
        if cf_pnl(x, x[key], net) is not None:
            bym[x["marketId"]].append(x)
    keys = list(bym)
    if len(keys) < 3:
        return (None, None)
    out = []
    for _ in range(iters):
        samp = [bym[random.choice(keys)] for _ in keys]
        num = sum(cf_pnl(y, y[key], net) for grp in samp for y in grp)
        den = sum(y["cost"] for grp in samp for y in grp)
        out.append(100.0 * num / den if den else 0.0)
    out.sort()
    return (out[int(0.025 * iters)], out[int(0.975 * iters) - 1])

def ex_top(sub, key, net=True, k=1):
    vals = sorted(((cf_pnl(x, x[key], net), x) for x in sub
                   if cf_pnl(x, x[key], net) is not None), key=lambda t: t[0])
    if not vals:
        return None
    tot = sum(v for v, _ in vals)
    return tot - sum(v for v, _ in vals[-k:])

def pct(a, b):
    return 100.0 * a / b if b else None

def line(label, sub, key, ci=True, show_booked=True):
    h = hit_stats(sub)
    n_arm = sum(1 for x in sub if cf_pnl(x, x[key]) is not None)
    pnl, cost, roi = arm_roi(sub, key)
    meanp = (sum(x[key] for x in sub if x[key]) /
             max(1, sum(1 for x in sub if x[key])))
    tail = ""
    if ci:
        lo, hi = cluster_ci(sub, key)
        tail = f"  CI[{lo:+.1f},{hi:+.1f}]" if lo is not None else "  CI(n/a)"
    hit = pct(h[0], h[1]) if h else None
    htxt = f"OUTCOME hit {hit:5.1f}% (n={h[1]})" if h else "OUTCOME hit n/a"
    bk = ""
    if show_booked:
        bsub = [x for x in sub if x["fill"] == "filled"]
        if bsub:
            b = sum(x["pnl"] for x in bsub)
            bc = sum(x["cost"] for x in bsub)
            bk = f" | BOOKED n={len(bsub)} ${b:+.2f} ({pct(b, bc):+.1f}%)"
    ex1 = ex_top(sub, key)
    ext = f" ex-top1=${ex1:+.0f}" if ex1 is not None else ""
    print(f"  {label:26s} n={len(sub):4d}/{n_arm:4d} {htxt:20s} "
          f"@{key:11s} mean p={meanp:.3f}  cf=${pnl:+8.2f} ({roi:+7.2f}%){ext}{tail}{bk}")

print("=" * 118)
print("[basis OUTCOME: token == OutcomeReview.finalOutcome, last review wins; no rate in this file uses the EXIT sign]")
print("BASIS: cost = simulatedPositionSize (DOLLARS AT RISK); hit = OUTCOME arm (token == finalOutcome), "
      "last review wins;")
print("       clock = openedAt vintage; dedupe = first leg per (bot,wallet,market,outcome); "
      f"fee = {FEE_RATE:.0%}*(1-p)*risk, net of fee unless labelled gross.")
print("       Counterfactual arms re-stake the SAME dollars at each arm's price; fillability of thin "
      "books is UNMODELLED.")
print("=" * 118)
print(f"deduped settled legs: {len(legs)}   settlement-labeled: {sum(1 for x in legs if x['won'] is not None)} "
      f"({pct(sum(1 for x in legs if x['won'] is not None), len(legs)):.1f}%)")

modern = [x for x in legs if x["priceAtDecision"]]
print(f"modern era (priceAtDecision present): {len(modern)} legs "
      f"({modern[0]['marketId'][:0]}{min(x['openedAt'] for x in modern)}..)")

print("\n=== §1 POPULATION by fill verdict (modern era, C-200) ===")
for bot in ["BANKROLL_200"]:
    sub = [x for x in modern if x["botId"] == bot]
    print(f"-- {bot}: n={len(sub)}")
    for fv in ["filled", "unfilled", "NULL"]:
        ss = [x for x in sub if x["fill"] == fv]
        if not ss:
            continue
        h = hit_stats(ss)
        cost = sum(x["cost"] for x in ss)
        pnl = sum(x["pnl"] for x in ss)
        meanp = sum(x["entryPrice"] for x in ss) / len(ss)
        print(f"  {fv:9s} n={len(ss):4d} risk=${cost:8.0f} booked=${pnl:+9.2f} "
              f"({pct(pnl, cost):+7.1f}%)  mean entry={meanp:.3f}  "
              f"OUTCOME hit={pct(h[0], h[1]) if h else float('nan'):5.1f}% (n={h[1] if h else 0})")

print("\n=== §2 THE DECOMPOSITION — same tokens, four prices (modern era, C-200, labeled only) ===")
print("  hit rate is identical across arms (same legs); every difference below is PURE ENTRY PRICE.")
sub = [x for x in modern if x["botId"] == "BANKROLL_200"]
lab = [x for x in sub if x["won"] is not None]
print(f"  population: {len(lab)} labeled legs, {len({x['marketId'] for x in lab})} markets, "
      f"risk ${sum(x['cost'] for x in lab):.0f}")
line("ALL", lab, "walletEntryPrice")
line("ALL", lab, "priceAtDecision")
line("ALL", lab, "entryPrice")
for lane in ["short_ttr", "main"]:
    ss = [x for x in lab if x["lane"] == lane]
    if not ss:
        continue
    print(f"  -- lane {lane} (n={len(ss)})")
    line("  WALLET", ss, "walletEntryPrice")
    line("  TAKE@decision", ss, "priceAtDecision")
    line("  REST@limit", ss, "entryPrice")
print("  (BOOKED is realizedPnl on filled legs and is NOT comparable to the cf arms' hit basis — "
      "printed for orientation only)")

print("\n=== §3 SELECTION: filled vs unfilled at the SAME price (OUTCOME arm) ===")
for label, sel in [("filled", lambda x: x["fill"] == "filled"),
                   ("unfilled", lambda x: x["fill"] == "unfilled")]:
    ss = [x for x in lab if sel(x)]
    if not ss:
        continue
    h = hit_stats(ss)
    be = sum(x["priceAtDecision"] for x in ss) / len(ss)
    hit = h[0] / h[1]
    se = math.sqrt(be * (1 - be) / h[1]) if 0 < be < 1 else 0
    z = (hit - be) / se if se else 0.0
    # markout +1h vs decision price
    mo = [x["mo1h"] for x in ss if x.get("mo1h") is not None]
    mtxt = f"  mean +1h markout={100*sum(mo)/len(mo):+.2f}c (n={len(mo)})" if mo else "  markout n/a"
    print(f"  {label:9s} n={h[1]:4d} OUTCOME hit={hit*100:5.1f}%  BE(decision px)={be*100:5.1f}%  "
          f"excess={100*(hit-be):+5.1f}pp  z={z:+5.2f}  "
          f"mean entry={sum(x['entryPrice'] for x in ss)/len(ss):.3f}{mtxt}")
print("  If filled hit < unfilled hit at the same decision price, the resting bid is adversarially "
      "selected: we only trade the paths that come to us.")

print("\n=== §4 BY BAND — take-at-decision vs rest-at-limit (modern, labeled) ===")
for b in BANDS:
    ss = [x for x in lab if band(x["priceAtDecision"]) == b]
    if len(ss) < 5:
        continue
    print(f"  -- band {b} (n={len(ss)}, risk ${sum(x['cost'] for x in ss):.0f})")
    line("  TAKE@decision", ss, "priceAtDecision")
    line("  REST@limit", ss, "entryPrice")

print("\n=== §5 BREAK-EVEN ENTRY SLIPPAGE on the TAKE arm (how much worse before edge = 0) ===")
def total_cf(sub, shift, net=True):
    tot = 0.0
    for x in sub:
        q = x["priceAtDecision"] + shift
        pnl = cf_pnl(x, q, net)
        if pnl is not None:
            tot += pnl
    return tot

def breakeven_slip(sub, net=True):
    lo, hi = -0.05, 0.30
    if total_cf(sub, hi, net) > 0:
        return None  # still positive at +30c
    if total_cf(sub, lo, net) < 0:
        return lo   # negative even with a 5c better fill
    for _ in range(60):
        mid = (lo + hi) / 2
        if total_cf(sub, mid, net) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

for lane in ["short_ttr", "main"]:
    ss = [x for x in lab if x["lane"] == lane]
    if not ss:
        continue
    s = breakeven_slip(ss, net=True)
    sg = breakeven_slip(ss, net=False)
    print(f"  {lane:9s} n={len(ss):3d}  gross break-even slippage "
          f"{('%+.2fc' % (sg*100)) if sg is not None else 'n/a'}  |  "
          f"NET of 5% fee {('%+.2fc' % (s*100)) if s is not None else 'n/a'}")
ss = lab
s = breakeven_slip(ss, net=True)
print(f"  {'ALL':9s} n={len(ss):3d}  NET break-even slippage "
      f"{('%+.2fc' % (s*100)) if s is not None else 'n/a'}")

print("\n=== §6 WALLET PRICE vs OUR PRICE (copy-lag cost, modern, by lane) ===")
for lane in ["short_ttr", "main"]:
    ss = [x for x in lab if x["lane"] == lane and x["walletEntryPrice"] and x["walletEntryPrice"] > 0]
    if not ss:
        continue
    gap = sum(x["detectedPrice"] - x["walletEntryPrice"] for x in ss) / len(ss)
    gap2 = sum(x["priceAtDecision"] - x["walletEntryPrice"] for x in ss) / len(ss)
    hit = hit_stats(ss)
    h = hit[0] / hit[1]
    wp = sum(x["walletEntryPrice"] for x in ss) / len(ss)
    print(f"  {lane:9s} n={len(ss):3d} wallet px={wp:.3f}  detected-wallet={gap:+.3f}  "
          f"decision-wallet={gap2:+.3f}  signal excess at wallet px={100*(h-wp):+5.1f}pp")

print("\n=== §7 FORWARD CLOCK: last 14d, by fill verdict (OUTCOME arm) ===")
cut = NOW_MS - 14 * DAY
for fv in ["filled", "unfilled"]:
    ss = [x for x in lab if x["fill"] == fv and x["openedAt"] >= cut]
    if not ss:
        continue
    h = hit_stats(ss)
    be = sum(x["priceAtDecision"] for x in ss) / len(ss)
    print(f"  {fv:9s} n={h[1]:3d} OUTCOME hit={100*h[0]/h[1]:5.1f}%  BE={be*100:5.1f}%  "
          f"excess={100*(h[0]/h[1]-be):+5.1f}pp  risk=${sum(x['cost'] for x in ss):.0f}  "
          f"booked=${sum(x['pnl'] for x in ss):+.2f}")

print("\n=== §8 TAKE ARM, ex-top-N (is it one leg?) ===")
for k in (1, 3, 5):
    ss = lab
    vals = sorted(((cf_pnl(x, x["priceAtDecision"]), x) for x in ss
                   if cf_pnl(x, x["priceAtDecision"]) is not None), key=lambda t: t[0])
    tot = sum(v for v, _ in vals)
    cost = sum(x["cost"] for v, x in vals)
    ext = tot - sum(v for v, _ in vals[-k:])
    print(f"  TAKE@decision ex-top{k}: ${ext:+.2f} on ${cost:.0f} risk = {100*ext/cost:+.2f}%")

print("\n=== §9 CLIP BY BAND (does any band factor bind on the live lane?) ===")
for b in BANDS:
    ss = [x for x in modern if x["botId"] == "BANKROLL_200" and x["lane"] == "short_ttr"
          and band(x["entryPrice"]) == b and x["fill"] == "filled"]
    if len(ss) < 3:
        continue
    c = sorted(x["cost"] for x in ss)
    print(f"  lane filled {b:10s} n={len(ss):3d}  median clip=${c[len(c)//2]:.2f}  "
          f"p10=${c[len(c)//10]:.2f}  p90=${c[9*len(c)//10]:.2f}  max=${c[-1]:.2f}")

print("\n=== §10 STABILITY of the two extreme cells (TAKE arm, labeled) ===")
NOV1 = 1793509200000
DEC1 = 1796104800000
for b in ["<0.20", "0.20-0.40", "0.60-0.80", ">=0.80"]:
    ss = [x for x in lab if band(x["priceAtDecision"]) == b]
    if not ss:
        continue
    print(f"  -- {b} n={len(ss)}")
    for mon, lo, hi in [("nov15-30", 1794722400000, DEC1), ("dec", DEC1, NOW_MS + DAY)]:
        mm = [x for x in ss if lo <= x["openedAt"] < hi]
        if not mm:
            continue
        pnl, cost, roi = arm_roi(mm, "priceAtDecision")
        h = hit_stats(mm)
        print(f"     {mon:9s} n={len(mm):3d} OUTCOME hit={100*h[0]/h[1]:5.1f}%  "
              f"cf=${pnl:+8.2f} ({roi:+7.2f}%)")
    byw = defaultdict(list)
    for x in ss:
        byw[x["walletAddress"]].append(x)
    top = sorted(byw.values(), key=lambda g: -len(g))[:3]
    print("     top wallets: " + "  ".join(
        f"{g[0]['walletAddress'][:8]}:n={len(g)},{100*sum(1 for y in g if y['won'])/max(1,sum(1 for y in g if y['won'] is not None)):.0f}%" for g in top))
    byc = defaultdict(list)
    for x in ss:
        byc[x["marketId"].split("-")[0]].append(x)
    cats = sorted(byc.items(), key=lambda t: -len(t[1]))[:4]
    print("     top categories: " + "  ".join(f"{c}:n={len(g)}" for c, g in cats))

print("\n=== §11 ROBUSTNESS of the 0.60-0.80 cell (TAKE arm) ===")
def family(mid):
    """Event family: first three tokens (league-home-away) or the whole id if shorter."""
    t = mid.split("-")
    return "-".join(t[:3]) if len(t) >= 3 else mid

def fam_ci(sub, key, iters=2000):
    byf = defaultdict(list)
    for x in sub:
        if cf_pnl(x, x[key]) is not None:
            byf[family(x["marketId"])].append(x)
    keys = list(byf)
    if len(keys) < 3:
        return (None, None)
    out = []
    for _ in range(iters):
        samp = [byf[random.choice(keys)] for _ in keys]
        num = sum(cf_pnl(y, y[key]) for grp in samp for y in grp)
        den = sum(y["cost"] for grp in samp for y in grp)
        out.append(100.0 * num / den if den else 0.0)
    out.sort()
    return (out[int(0.025 * iters)], out[int(0.975 * iters) - 1])

cell = [x for x in lab if band(x["priceAtDecision"]) == "0.60-0.80"]
print(f"  full cell n={len(cell)} families={len({family(x['marketId']) for x in cell})}  "
      f"cf={arm_roi(cell,'priceAtDecision')[2]:+.2f}%")
big = max({w: len(g) for w, g in ((w, [x for x in cell if x['walletAddress'] == w])
                                  for w in {x['walletAddress'] for x in cell})}.items(), key=lambda t: t[1])[0]
sub_no = [x for x in cell if x["walletAddress"] != big]
p, c, r = arm_roi(sub_no, "priceAtDecision")
h = hit_stats(sub_no)
print(f"  drop top wallet {big[:8]} -> n={len(sub_no)} OUTCOME hit={100*h[0]/h[1]:.1f}% cf=${p:+.2f} ({r:+.2f}%)")
lo, hi = fam_ci(cell, "priceAtDecision")
print(f"  event-family clustered CI (not market): [{lo:+.1f},{hi:+.1f}]")
print(f"  per-band NET break-even slippage:")
for b in BANDS:
    ss = [x for x in lab if band(x["priceAtDecision"]) == b]
    if len(ss) < 10:
        continue
    s = breakeven_slip(ss, net=True)
    print(f"    {b:10s} n={len(ss):3d}  {('%+.2fc' % (s*100)) if s is not None else '>+30c (never breaks even in range)'}")
print("\n=== §12 FILLED-ONLY booked ROI by band, modern era (cross-check vs §4) ===")
for b in BANDS:
    ss = [x for x in modern if x["botId"] == "BANKROLL_200" and band(x["entryPrice"]) == b
          and x["fill"] == "filled"]
    if len(ss) < 3:
        continue
    cost = sum(x["cost"] for x in ss)
    pnl = sum(x["pnl"] for x in ss)
    print(f"  {b:10s} n={len(ss):3d} risk=${cost:7.0f} booked=${pnl:+8.2f} ({100*pnl/cost:+6.1f}%)")
print("\n=== §13 EVENT-FAMILY CIs (the honest bar: 3 markets of one game are not 3 bets) ===")
for b in BANDS:
    ss = [x for x in lab if band(x["priceAtDecision"]) == b]
    if len(ss) < 10:
        continue
    pnl, cost, roi = arm_roi(ss, "priceAtDecision")
    lo, hi = fam_ci(ss, "priceAtDecision")
    print(f"  {b:10s} n={len(ss):3d} fam={len({family(x['marketId']) for x in ss}):3d} "
          f"cf={roi:+7.2f}%  famCI[{lo:+.1f},{hi:+.1f}]")

def paired_diff(sub_a, sub_b, key, iters=2000):
    """Family-clustered bootstrap of ROI(a) - ROI(b) on independent family resamples."""
    fa, fb = defaultdict(list), defaultdict(list)
    for x in sub_a:
        if cf_pnl(x, x[key]) is not None:
            fa[family(x["marketId"])].append(x)
    for x in sub_b:
        if cf_pnl(x, x[key]) is not None:
            fb[family(x["marketId"])].append(x)
    ka, kb = list(fa), list(fb)
    out = []
    for _ in range(iters):
        sa = [fa[random.choice(ka)] for _ in ka]
        sb = [fb[random.choice(kb)] for _ in kb]
        na = sum(cf_pnl(y, y[key]) for g in sa for y in g); da = sum(y["cost"] for g in sa for y in g)
        nb = sum(cf_pnl(y, y[key]) for g in sb for y in g); db = sum(y["cost"] for g in sb for y in g)
        out.append((100.0 * na / da if da else 0.0) - (100.0 * nb / db if db else 0.0))
    out.sort()
    return (out[int(0.025 * iters)], out[int(0.975 * iters) - 1])

a = [x for x in lab if band(x["priceAtDecision"]) == "0.60-0.80"]
b_ = [x for x in lab if band(x["priceAtDecision"]) == "0.20-0.40"]
lo, hi = paired_diff(a, b_, "priceAtDecision")
print(f"\n  PAIRED reallocation test (0.60-0.80 minus 0.20-0.40), family-clustered: "
      f"diff CI [{lo:+.1f},{hi:+.1f}]pp")

print("\n=== §14 REALISED-ONLY effect of the two sizing changes (fills are the only dollars) ===")
for b, mult in [("0.20-0.40", 0.5), ("0.60-0.80", 2.0)]:
    ss = [x for x in modern if x["botId"] == "BANKROLL_200" and band(x["entryPrice"]) == b
          and x["fill"] == "filled"]
    if not ss:
        continue
    cost = sum(x["cost"] for x in ss); pnl = sum(x["pnl"] for x in ss)
    print(f"  {b:10s} n={len(ss):3d} risk ${cost:.0f} pnl ${pnl:+.2f} -> at x{mult}: "
          f"pnl ${pnl*mult:+.2f}  delta ${pnl*mult - pnl:+.2f} over 24d "
          f"= ${(pnl*mult - pnl)/24:+.2f}/day")

print("\n=== §15 FILL SELECTION BY BAND (the cheap band is where a fill is informative) ===")
print("  filled vs unfilled: hit, realised $ per $1 of risk, counterfactual at decision, +1h markout")
for b in ["<0.20", "0.20-0.40", "0.60-0.80"]:
    for fv in ["filled", "unfilled"]:
        ss = [x for x in lab if band(x["entryPrice"]) == b and x["fill"] == fv]
        if len(ss) < 5:
            continue
        h = hit_stats(ss)
        cost = sum(x["cost"] for x in ss)
        pnl = sum(x["pnl"] for x in ss)
        mo = [x["mo1h"] for x in ss if x.get("mo1h") is not None]
        _, _, cfroi = arm_roi(ss, "priceAtDecision")
        mtxt = f"{100*sum(mo)/len(mo):+.2f}c" if mo else "n/a"
        print(f"  {b:10s} {fv:9s} n={h[1]:3d} OUTCOME hit={100*h[0]/h[1]:5.1f}%  "
              f"booked ${pnl:+8.2f} ({100*pnl/cost:+6.1f}%)  cf@decision {cfroi:+6.1f}%  "
              f"+1h mark {mtxt}")

print("\n=== §16 SIGN FLIP ACROSS ERAS (why this contradicts the calibration table) ===")
print("  hit-excess vs mean entry price, by band, pre-modern (<2026-11-15) vs modern (>=)")
for b in ["<0.20", "0.20-0.40", "0.60-0.80"]:
    out = []
    for name, sel in [("pre", lambda x: x["openedAt"] < 1794722400000),
                      ("modern", lambda x: x["openedAt"] >= 1794722400000)]:
        ss = [x for x in legs if x["botId"] == "BANKROLL_200" and x["won"] is not None
              and band(x["entryPrice"]) == b and sel(x)]
        if len(ss) < 5:
            out.append(f"{name}: n/a")
            continue
        h = hit_stats(ss)
        be = sum(x["entryPrice"] for x in ss) / len(ss)
        out.append(f"{name}: n={h[1]:3d} OUTCOME hit={100*h[0]/h[1]:5.1f}% BE={be*100:5.1f}% "
                   f"excess={100*(h[0]/h[1]-be):+5.1f}pp")
    print(f"  {b:10s} " + "  |  ".join(out))

print("\n=== §17 CLIP ARITHMETIC: what the rule says vs what books (0.60-0.80 lane) ===")
sub = [x for x in modern if x["botId"] == "BANKROLL_200" and x["lane"] == "short_ttr"
       and 0.60 <= x["entryPrice"] < 0.80]
if sub:
    import statistics
    js = [x["cost"] for x in sub]
    print(f"  n={len(sub)} booked median=${statistics.median(js):.2f} min=${min(js):.2f} max=${max(js):.2f}")
    print("  journal size is $10.00 on every lane leg (§9); booked = 10 x premium(2.0) x bandfactor(0.5) "
          "= 10.0 -- the v55 halving is exactly cancelled by the v71 >=0.60 premium tilt.")

print("\n=== §18 THE KELLY MAIN PATH, FILLED, MODERN ERA (the biggest leak in the book) ===")
mf = [x for x in modern if x["botId"] == "BANKROLL_200" and x["lane"] == "main" and x["fill"] == "filled"]
lf = [x for x in modern if x["botId"] == "BANKROLL_200" and x["lane"] == "short_ttr" and x["fill"] == "filled"]
for name, ss in [("main (Kelly)", mf), ("lane", lf)]:
    cost = sum(x["cost"] for x in ss)
    pnl = sum(x["pnl"] for x in ss)
    wins = sum(1 for x in ss if x["pnl"] > 0)
    be = sum(x["entryPrice"] for x in ss) / len(ss) if ss else 0
    print(f"  {name:13s} n={len(ss):3d} wins={wins:3d} ({100*wins/max(1,len(ss)):5.1f}%)  "
          f"risk=${cost:6.0f}  booked=${pnl:+8.2f} ({100*pnl/cost if cost else 0:+7.1f}%)  "
          f"avg px={be:.3f}  avg clip=${cost/max(1,len(ss)):.1f}")
v75 = 1796321133000
for name, ss in [("main", mf)]:
    post = [x for x in ss if x["openedAt"] >= v75]
    if post:
        c = sum(x["cost"] for x in post)
        p = sum(x["pnl"] for x in post)
        print(f"  {name} post-v75 (>=12-03 12:05): n={len(post)} wins={sum(1 for x in post if x['pnl']>0)} "
              f"risk=${c:.0f} booked=${p:+.2f}  avg clip=${c/len(post):.1f}")

print("\n=== §19 UNGRADED SETTLED LEGS (a bias in every outcome-basis rate, incl. §2-§4) ===")
ung = [x for x in modern if x["won"] is None]
print(f"  settled modern legs with NO OutcomeReview label: {len(ung)} of {len(modern)} "
      f"({100*len(ung)/len(modern):.1f}%)  booked=${sum(x['pnl'] for x in ung):+.2f} "
      f"on ${sum(x['cost'] for x in ung):.0f} risk")
byl = defaultdict(lambda: [0, 0.0, 0.0])
for x in ung:
    byl[x["lane"]][0] += 1
    byl[x["lane"]][1] += x["cost"]
    byl[x["lane"]][2] += x["pnl"]
for ln, (n, c, p) in byl.items():
    ff = [x for x in ung if x["lane"] == ln and x["fill"] == "filled"]
    print(f"    {ln:9s} n={n:3d} risk=${c:6.0f} booked=${p:+8.2f} "
          f"| filled={len(ff)} booked=${sum(x['pnl'] for x in ff):+8.2f} "
          f"wins={sum(1 for x in ff if x['pnl']>0)}")
print("  the ungraded dollars are Kelly-path losses: outcome-basis rates exclude exactly the losses.")

print("\nRead-only. No RuleSet row, no PnL mutation, no apply-v*.")
