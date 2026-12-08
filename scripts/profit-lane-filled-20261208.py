#!/usr/bin/env python3
"""Profit review 2026-12-08 — the short-TTR lane is the live book.

Question: the Kelly edge gate refuses ~99% of candidates (q <= price on 103 of
104 evaluations). The only fills that still happen come from the short-TTR
lane, which is EXEMPT from Kelly. So the forward book is 100% the channel that
bypasses the edge test. Does that channel have measured, fill-verified edge?

Basis (identical to scripts/profit-band-report.py conventions):
  cost   = PaperTrade.simulatedPositionSize (DOLLARS at risk, not notional)
  pnl    = realizedPnl, status IN ('closed','resolved')   [TR-15 OR]
  dedupe = first leg per (botId, walletAddress, marketId, outcome)
  clock  = entry vintage (openedAt, stored as Unix ms in SQLite)
  lane   = 'short_ttr' iff DecisionJournal.reasonsJson contains 'Short-TTR lane'
  CI     = market-clustered bootstrap (resample markets, 2000 draws, 95%)

2026-12-08 (Lane B, card label-integrity-stdout-basis): the `hit` rate is now printed on TWO
bases on the same legs, because comparing a booked `realizedPnl > 0` share against the mean
entry price reads as calibration while it is exit policy. EXIT = booked sign; OUTCOME = the
held token is OutcomeReview.finalOutcome's winning label (last review wins), with its own
n and coverage printed beside it and unlabeled legs EXCLUDED rather than scored as losses.

Read-only. Writes nothing except stdout.
"""
import json, random, re, sqlite3, sys
from collections import defaultdict

DB = "/Users/xsnyde2/polymarket-copybot/prisma/dev.db"
NOW_MS = 1796732400000  # 2026-12-08 07:40 CST
DAY = 86_400_000
random.seed(20261208)

con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.row_factory = sqlite3.Row

ROWS = con.execute("""
SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
       p.simulatedPositionSize AS cost, p.realizedPnl AS pnl, p.status,
       p.openedAt, p.fillStatus, p.feeUsd, p.feeExitUsd,
       j.reasonsJson
FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
WHERE p.isDemo = 0 AND p.status IN ('closed','resolved')
  AND p.realizedPnl IS NOT NULL
ORDER BY p.openedAt ASC
""").fetchall()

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

print(f"deduped settled legs: {len(legs)}   (raw {len(ROWS)})")

# BASIS DECLARATION (2026-12-08, Lane B, card label-integrity-stdout-basis): every table below
# prints a `hit` rate beside the mean entry price. That pairing READS as calibration ("did the
# token win vs what we paid") while the numerator is booked realizedPnl > 0, i.e. EXIT policy.
# Both bases are therefore printed on the SAME legs: EXIT and OUTCOME, the second restricted to
# legs that carry a review label (its n and coverage are printed with it, never extrapolated).
print("[basis EXIT: hit = share of deduped legs whose booked realizedPnl > 0, status closed|resolved; "
      "OUTCOME = the held token is OutcomeReview.finalOutcome's winning label; cost = "
      "simulatedPositionSize ($ at risk); clock = openedAt entry vintage; level = one leg per "
      "(botId, wallet, marketId, outcome) -- the EXIT arm is an EXIT-POLICY read, NOT a settlement call]")

def dnorm(v):
    return re.sub(r"[^A-Za-z0-9]", "", v or "").upper()

SETTLE = {}
_ids = [x["id"] for x in legs]
for _i in range(0, len(_ids), 400):
    _ch = _ids[_i:_i + 400]
    _q = ("SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE paperTradeId IN (%s) "
          "ORDER BY createdAt" % ",".join("?" * len(_ch)))
    for _ptid, _fin in con.execute(_q, _ch):
        if _ptid and _fin:
            SETTLE[_ptid] = _fin  # last review wins

def outcome_arm(sub):
    """(outcome_hits, labeled_n). A leg with no label is EXCLUDED, never counted as a loss."""
    known = [x for x in sub if SETTLE.get(x["id"])]
    return sum(1 for x in known if dnorm(SETTLE[x["id"]]) == dnorm(x["outcome"])), len(known)

def pct(num, den):
    return (100.0 * num / den) if den else None

print(f"settlement labels available: {len(SETTLE)} of {len(legs)} legs "
      f"({100*len(SETTLE)/len(legs) if legs else 0:.1f}% coverage)")

def band(p):
    if p < 0.20: return "<0.20"
    if p < 0.40: return "0.20-0.40"
    if p < 0.60: return "0.40-0.60"
    if p < 0.80: return "0.60-0.80"
    return ">=0.80"
BANDS = ["<0.20","0.20-0.40","0.40-0.60","0.60-0.80",">=0.80"]

def agg(sub):
    cost = sum(x["cost"] for x in sub)
    pnl = sum(x["pnl"] for x in sub)
    wins = sum(1 for x in sub if x["pnl"] > 0)
    be = (sum(x["entryPrice"] for x in sub) / len(sub)) if sub else 0.0
    return dict(n=len(sub), cost=cost, pnl=pnl,
                roi=(pnl/cost*100 if cost else 0.0),
                hit=(wins/len(sub) if sub else 0.0), be=be, wins=wins)

def cluster_ci(sub, iters=2000):
    bym = defaultdict(list)
    for x in sub:
        bym[x["marketId"]].append(x)
    keys = list(bym)
    if len(keys) < 3:
        return (None, None)
    rois = []
    for _ in range(iters):
        samp = [bym[random.choice(keys)] for _ in keys]
        c = sum(y["cost"] for grp in samp for y in grp)
        p = sum(y["pnl"] for grp in samp for y in grp)
        rois.append(p / c * 100 if c else 0.0)
    rois.sort()
    return (rois[int(0.025*iters)], rois[int(0.975*iters)-1])

def line(label, sub, ci=False):
    a = agg(sub)
    if not sub:
        print(f"{label:34s} n=0")
        return
    tail = ""
    if ci:
        lo, hi = cluster_ci(sub)
        tail = f"  CI[{lo:+.1f},{hi:+.1f}]" if lo is not None else "  CI(n/a)"
    oh, on = outcome_arm(sub)
    oc = (f"  OUTCOME hit {pct(oh, on):5.1f}% (n={on}, cov {100*on/a['n']:.0f}%)"
          if on else f"  OUTCOME n/a (0 of {a['n']} legs labeled)")
    print(f"{label:34s} n={a['n']:4d} cost=${a['cost']:8.0f} pnl=${a['pnl']:+8.2f} "
          f"roi={a['roi']:+7.2f}%  EXIT hit={a['hit']*100:5.1f}%{oc} vs BE {a['be']*100:5.1f}%{tail}")

def window(days):
    if days is None:
        return legs
    cut = NOW_MS - days * DAY
    return [x for x in legs if x["openedAt"] >= cut]

for label, w in [("ALL-TIME", window(None)), ("last 90d", window(90)), ("last 30d", window(30)), ("last 14d", window(14))]:
    print(f"\n=== C-200 / all bots? — {label} ===")
    for bot in ["BANKROLL_200"]:
        sub = [x for x in w if x["botId"] == bot]
        line(f"{bot} all legs", sub, ci=True)
        for lane in ["main", "short_ttr"]:
            line(f"  {lane} all", [x for x in sub if x["lane"] == lane], ci=True)
            line(f"  {lane} FILLED", [x for x in sub if x["lane"] == lane and x["fill"] == "filled"], ci=True)

print("\n=== fill verdict mix, C-200, by lane and window ===")
for label, w in [("last 90d", window(90)), ("last 30d", window(30)), ("last 14d", window(14))]:
    sub = [x for x in w if x["botId"] == "BANKROLL_200"]
    for lane in ["main", "short_ttr"]:
        ss = [x for x in sub if x["lane"] == lane]
        if not ss: continue
        mix = defaultdict(int)
        for x in ss: mix[x["fill"]] += 1
        print(f"  {label:9s} {lane:9s} n={len(ss):4d}  " +
              "  ".join(f"{k}={v} ({v/len(ss)*100:.0f}%)" for k, v in sorted(mix.items(), key=lambda t:-t[1])))

print("\n=== C-200 short_ttr FILLED by band (all-time / 90d / 30d) ===")
for label, w in [("all-time", window(None)), ("90d", window(90)), ("30d", window(30))]:
    sub = [x for x in w if x["botId"] == "BANKROLL_200" and x["lane"] == "short_ttr" and x["fill"] == "filled"]
    print(f"-- {label} (n={len(sub)})")
    for b in BANDS:
        line(f"  {b}", [x for x in sub if band(x["entryPrice"]) == b], ci=True)

print("\n=== C-200 main FILLED by band (all-time) ===")
sub = [x for x in legs if x["botId"] == "BANKROLL_200" and x["lane"] == "main" and x["fill"] == "filled"]
print(f"(n={len(sub)})")
for b in BANDS:
    line(f"  {b}", [x for x in sub if band(x["entryPrice"]) == b], ci=True)

print("\n=== net of stamped fees on filled legs (entry+exit feeUsd) ===")
for label, w in [("all-time", window(None)), ("30d", window(30))]:
    for lane in ["main", "short_ttr"]:
        sub = [x for x in w if x["botId"] == "BANKROLL_200" and x["lane"] == lane and x["fill"] == "filled"]
        fee = sum((x["feeUsd"] or 0) + (x["feeExitUsd"] or 0) for x in sub)
        a = agg(sub)
        print(f"  {label:8s} {lane:9s} gross ${a['pnl']:+8.2f} ({a['roi']:+.2f}%)  fee ${fee:7.2f} "
              f"= {fee/a['cost']*100 if a['cost'] else 0:+.2f}% of risk  net ${(a['pnl']-fee):+8.2f} "
              f"({((a['pnl']-fee)/a['cost']*100 if a['cost'] else 0):+.2f}%)")

print("\n=== per-leg economics: lane FILLED, median clip, expectancy per leg ===")
for label, w in [("all-time", window(None)), ("90d", window(90)), ("30d", window(30))]:
    sub = [x for x in w if x["botId"] == "BANKROLL_200" and x["lane"] == "short_ttr" and x["fill"] == "filled"]
    if not sub: continue
    costs = sorted(x["cost"] for x in sub)
    a = agg(sub)
    print(f"  {label:8s} n={a['n']:4d} median clip ${costs[len(costs)//2]:.2f}  "
          f"mean PnL/leg ${a['pnl']/a['n']:+.2f}  total ${a['pnl']:+.2f}")

print("\n=== concentration: ex-top-N (fill-verified) ===")
def ex_top(sub, label):
    s = sorted(sub, key=lambda x: x["pnl"], reverse=True)
    tot = sum(x["pnl"] for x in s)
    a = agg(s)
    out = [f"{label:26s} n={len(s):3d} tot=${tot:+8.2f}"]
    for k in (1, 3, 5):
        out.append(f"ex-top{k}=${tot - sum(x['pnl'] for x in s[:k]):+8.2f}")
    if tot:
        out.append(f"top1={s[0]['pnl']/tot*100:.0f}% of total")
    print("  " + "  ".join(out))
    print(f"     top legs: " + " | ".join(f"{x['marketId'][:34]} ${x['pnl']:+.2f}" for x in s[:3]))

for label, w in [("all-time", window(None)), ("30d", window(30))]:
    for lane in ["short_ttr", "main"]:
        ex_top([x for x in w if x["botId"]=="BANKROLL_200" and x["lane"]==lane and x["fill"]=="filled"],
               f"{label} {lane} FILLED")

print("\n=== wallet concentration (short_ttr FILLED, all-time) ===")
sub = [x for x in legs if x["botId"]=="BANKROLL_200" and x["lane"]=="short_ttr" and x["fill"]=="filled"]
byw = defaultdict(list)
for x in sub: byw[x["walletAddress"]].append(x)
for wlt, ss in sorted(byw.items(), key=lambda t:-sum(y["pnl"] for y in t[1]))[:6]:
    a = agg(ss)
    print(f"  {wlt[:12]} n={a['n']:3d} cost=${a['cost']:7.0f} pnl=${a['pnl']:+8.2f} roi={a['roi']:+7.1f}%")

print("\n=== category prefix (short_ttr FILLED) all-time ===")
byc = defaultdict(list)
for x in sub: byc[x["marketId"].split("-")[0]].append(x)
for c, ss in sorted(byc.items(), key=lambda t:-sum(y["pnl"] for y in t[1])):
    a = agg(ss)
    if a["n"] >= 5:
        oh, on = outcome_arm(ss)
        otail = (f"  OUTCOME hit={pct(oh, on):5.1f}% (n={on}, cov {100*on/a['n']:.0f}%)"
                 if on else f"  OUTCOME n/a (0 of {a['n']} labeled)")
        print(f"  {c:10s} n={a['n']:4d} cost=${a['cost']:7.0f} pnl=${a['pnl']:+8.2f} "
              f"roi={a['roi']:+7.1f}% EXIT hit={a['hit']*100:5.1f}%{otail} vs BE {a['be']*100:5.1f}%")

print("\n=== binomial z of hit rate vs entry-price break-even (EXIT and OUTCOME) ===")
import math
for lane in ["short_ttr","main"]:
    for label, w in [("all-time", window(None)), ("30d", window(30))]:
        ss = [x for x in w if x["botId"]=="BANKROLL_200" and x["lane"]==lane and x["fill"]=="filled"]
        if len(ss) < 5: continue
        a = agg(ss); be = a["be"]
        se = math.sqrt(be*(1-be)/len(ss)) if 0 < be < 1 else 0
        z = (a["hit"]-be)/se if se else 0
        oh, on = outcome_arm(ss)
        if on:
            ose = math.sqrt(be * (1 - be) / on) if 0 < be < 1 else 0
            oz = (pct(oh, on) / 100 - be) / ose if ose else 0
            otail = (f"OUTCOME hit={pct(oh, on):5.1f}% BE={be*100:.1f}% z={oz:+.2f} "
                     f"(n={on}, cov {100*on/len(ss):.0f}%)")
        else:
            otail = f"OUTCOME not printed: 0 of {len(ss)} legs labeled"
        print(f"  {lane:9s} {label:8s} n={len(ss):3d} EXIT hit={a['hit']*100:.1f}% BE={be*100:.1f}% "
              f"z={z:+.2f}  |  {otail}")

print("\n=== per-dollar-of-risk strength (the sizing question) ===")
for lane in ["short_ttr","main"]:
    ss = [x for x in window(30) if x["botId"]=="BANKROLL_200" and x["lane"]==lane and x["fill"]=="filled"]
    a = agg(ss)
    if a["cost"]:
        print(f"  30d {lane:9s} PnL per $1 at risk = {a['pnl']/a['cost']:+.4f}  (n={a['n']}, risk ${a['cost']:.0f})")

print("\n=== IS THE SIGN A BAND EFFECT OR A CLIP-SIZE EFFECT? (C-200 FILLED) ===")
print("clip buckets within entry bands; gross ROI, n, ex-top1, and share of losses")
CUTS = [(0, 20), (20, 40), (40, 70), (70, 1e9)]
def clipb(c):
    for lo, hi in CUTS:
        if lo <= c < hi: return f"${lo}-{hi if hi<1e9 else 'inf'}"
    return "?"
for label, w in [("all-time", window(None)), ("30d", window(30))]:
    print(f"-- {label}")
    sub = [x for x in w if x["botId"]=="BANKROLL_200" and x["fill"]=="filled"]
    for b in BANDS:
        bs = [x for x in sub if band(x["entryPrice"]) == b]
        if not bs: continue
        parts = []
        for cb in [f"${lo}-{hi if hi<1e9 else 'inf'}" for lo,hi in CUTS]:
            ss = [x for x in bs if clipb(x["cost"]) == cb]
            if not ss: continue
            a = agg(ss)
            ex1 = a["pnl"] - max(y["pnl"] for y in ss)
            parts.append(f"{cb}: n={a['n']} roi={a['roi']:+.1f}% ex1=${ex1:+.0f}")
        print(f"  band {b:10s} " + " | ".join(parts))
print("\n-- pooled by clip bucket (all bands) --")
for cb in [f"${lo}-{hi if hi<1e9 else 'inf'}" for lo,hi in CUTS]:
    ss = [x for x in window(None) if x["botId"]=="BANKROLL_200" and x["fill"]=="filled" and clipb(x["cost"])==cb]
    if ss:
        a = agg(ss); lo,hi = cluster_ci(ss)
        oh, on = outcome_arm(ss)
        otail = (f"OUTCOME hit={pct(oh, on):.1f}% (n={on}, cov {100*on/a['n']:.0f}%)"
                 if on else f"OUTCOME n/a (0 of {a['n']} labeled)")
        print(f"  {cb:8s} n={a['n']:3d} cost=${a['cost']:7.0f} pnl=${a['pnl']:+8.2f} "
              f"roi={a['roi']:+7.1f}% CI[{lo:+.1f},{hi:+.1f}] EXIT hit={a['hit']*100:.1f}% "
              f"BE={a['be']*100:.1f}% {otail}")
