#!/usr/bin/env python3
"""Profit review 2026-12-10 — is the late-drift gate the flow blocker, and would a
relaxed lane bar pay?

Why this file exists
--------------------
`shortTtrMaxDrift` is a rule value (0.05 = 5c) and the drift-shadow risk string even
prints "short-ttr lane (relaxed drift & score bar)" on rows it refuses — but the HARD
gate in `src/lib/scoring/trade.ts:117-123` uses `effectiveDriftTolerance(rules, price)`
(0.004 = 0.4c), never the lane's 5c bar. `laneEligible` (line 98-105) only decides
which sizer a trade gets. So the lane's relaxed bar cannot admit anything: every
candidate the gate refuses is refused at 0.4c.

That is either (a) a flow leak worth +X/day, or (b) the reason the book is not
bleeding. data/drift-shadow.jsonl is the only population that can answer it: it
records every candidate the late-drift gate refused, and the resolve rows settle them.

Two measurements:
  §1 the refusal census — how often is drift the ONLY block? If it almost never is,
     relaxing drift cannot unlock flow at all, because the same candidate is refused
     by confidence/ttr/score regardless.
  §2 the settlement — net ROI of refused candidates by adverse-drift bucket, on the
     drift-only population and on the whole refused set.

Basis: cost = stakeUsd (dollars at risk, the file's own $10 clip); fee 5%*(1-p)*cost;
win = resolve value 1 for the row's own outcome token; dedupe = earliest poll per
(market, outcome, wallet); clock = the row's own timestamp. Fillability is not an
issue here — these decisions were never placed.

Read-only. Writes nothing.
"""
import json
from collections import Counter, defaultdict

PATH = "/Users/xsnyde2/polymarket-copybot/data/drift-shadow.jsonl"
MODERN = "2026-11-15"

cands, res = [], {}
with open(PATH) as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = r.get("type")
        if t == "resolve":
            res[(r.get("marketId"), r.get("outcome"))] = r.get("value")
        elif t == "candidate":
            cands.append(r)


def dnorm(v):
    return "".join(ch for ch in (v or "") if ch.isalnum()).upper()


resn = {(m, dnorm(o)): v for (m, o), v in res.items()}

print("=== §0 POPULATION ===")
print(f"  candidate rows {len(cands)}, resolve rows {len(res)}")
ts = [c.get("ts") or c.get("decidedAt") or "" for c in cands]
print(f"  window {min(ts)} .. {max(ts)}")
print(f"  schema split: {Counter('v1' if c.get('schema') is None else 'v2' for c in cands)}")

print("\n=== §1 IS DRIFT EVER THE ONLY REFUSAL? (otherBlocks census) ===")
oc = Counter(c.get("otherBlocks") for c in cands)
for k, v in sorted(oc.items(), key=lambda t: (t[0] is not None, t[0])):
    print(f"  otherBlocks={k}: {v}")
carr = [c for c in cands if c.get("otherBlocks") is not None]
drift_only = [c for c in carr if c.get("otherBlocks") == 0]
print(f"  rows carrying the field: {len(carr)} of {len(cands)}")
print(f"  DRIFT-ONLY refusals: {len(drift_only)} "
      f"({100.0*len(drift_only)/max(1,len(carr)):.3f}% of rows that say)")
mod_do = [c for c in drift_only if (c.get("ts") or c.get("decidedAt") or "") >= MODERN]
print(f"  of those, modern-era: {len(mod_do)}")
print("  VERDICT: relaxing the drift bar moves a candidate only when drift is the sole block.")
print("  Every other row is still refused by confidence/ttr/score — i.e. the gate is not")
print("  withholding flow, the confidence+score bars are (already closed NO-CHANGE).")

print("\n=== §2 SETTLEMENT of refused candidates, by adverse-drift bucket ===")
seen = set()
rows = []
for c in cands:
    key = (c.get("marketId"), dnorm(c.get("outcome")), c.get("wallet"))
    if key in seen:
        continue
    seen.add(key)
    rk = (c.get("marketId"), dnorm(c.get("outcome")))
    if rk not in resn:
        continue
    p = c.get("currentPrice")
    w = c.get("walletEntryPrice")
    if p is None:
        p = c.get("entryPrice")
    if not p or not w or p <= 0 or p >= 1:
        continue
    won = 1 if resn[rk] == 1 else 0
    cost = c.get("stakeUsd") or 10.0
    gross = cost * ((1 - p) / p) if won else -cost
    rows.append({
        "ts": c.get("ts") or c.get("decidedAt") or "",
        "p": p, "won": won, "cost": cost, "pnl": gross - 0.05 * (1 - p) * cost,
        "adv": max(0.0, p - w), "other": c.get("otherBlocks"),
    })

print(f"  joined + deduped: {len(rows)} signals ({100.0*len(rows)/max(1,len(cands)):.1f}% of rows settle)")
print("[basis OUTCOME: settlement of the row's OWN outcome token, read from the drift-shadow resolve rows (value in {0,1}); level = one deduped (market,outcome,wallet) candidate; clock = the candidate's own ts; cost = stakeUsd dollars at risk; fee = 5%*(1-p)*cost. NOT an exit read: none of these candidates was ever placed, so there is no exit path to price.]")
BUCKETS = [(0.004, 0.01), (0.01, 0.02), (0.02, 0.05), (0.05, 0.10), (0.10, 1.0)]

for name, sel in (("ALL ERAS", rows),
                  ("MODERN >= 2026-11-15", [r for r in rows if r["ts"] >= MODERN])):
    for scope, pool in (("drift-only", [r for r in sel if r["other"] == 0]),
                        ("any-block", sel)):
        if not pool:
            continue
        print(f"\n  -- {name} :: {scope}  n={len(pool)}")
        for lo, hi in BUCKETS:
            ss = [r for r in pool if lo <= r["adv"] < hi]
            if not ss:
                continue
            pnl = sum(r["pnl"] for r in ss)
            cost = sum(r["cost"] for r in ss)
            hit = sum(r["won"] for r in ss)
            mp = sum(r["p"] for r in ss) / len(ss)
            print(f"     adv {lo:.3f}-{hi:.3f}: n={len(ss):5d} hit(outcome)={100*hit/len(ss):5.1f}% "
                  f"meanp={mp:.3f} net=${pnl:+9.0f} ROI={100*pnl/cost:+7.2f}%")
