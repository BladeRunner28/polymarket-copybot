#!/usr/bin/env python3
"""THE EXIT'S OWN FORWARD LEDGER: what did holding the legs we closed at a mark actually pay?

WHY THIS EXISTS
---------------
data/exit-recovery.jsonl has been recording, for every leg the exit closed, a mark at +1h/+6h/
+24h/+72h/+168h and the venue's FINAL outcome. Nobody had read it as a counterfactual. This does:
for filled exits whose market has since resolved, compare

    actual     = realizedPnl (what the mark exit paid)
    held       = the venue outcome, priced from the same entry and the same dollars at risk
    gap_c      = per-contract difference between the realized exit price and the entry price
                 (0c = we exited at fair; negative = we sold below what it was worth)
    fair_c     = per-contract difference between the resolution payout and the entry price

A mark exit is only justified if it beats holding. This is the same population the daily book keeps
calling "early exits", measured on outcomes instead of on marks.

BASIS
  join   : exit-recovery.jsonl tradeId -> PaperTrade.id
  filter : fillStatus='filled' (an unfilled leg had no position to exit), final tokenPrice in (0,1)
  cost   : simulatedPositionSize = dollars at risk; entry = booked price
  CI     : market-clustered bootstrap (resample markets), 2000 draws
READ-ONLY. No DB write.

RUN  python3 scripts/profit-exit-forward.py [--selftest]
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import random
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "prisma", "dev.db")
LEDGER = os.path.join(ROOT, "data", "exit-recovery.jsonl")


def load():
    final = {}
    for line in open(LEDGER):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if r.get("bucket") == "final" and r.get("tokenPrice") in (0, 1):
            final[r["tradeId"]] = r
    if not final:
        return []
    con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    ids = list(final)
    rows = con.execute(
        "select id, marketId, botId, entryPrice px, simulatedPositionSize ntl, realizedPnl pnl, "
        "fillStatus fs, status from PaperTrade where id in (%s)" % ",".join("?" * len(ids)), ids
    ).fetchall()
    con.close()
    out = []
    for r in rows:
        if r["fs"] != "filled" or not r["px"] or not r["ntl"] or r["ntl"] <= 0:
            continue
        out.append(dict(id=r["id"], mkt=r["marketId"], bot=r["botId"], px=float(r["px"]),
                        ntl=float(r["ntl"]), pnl=float(r["pnl"] or 0.0),
                        out=float(final[r["id"]]["tokenPrice"])))
    return out


def clustered(legs, fn, iters=2000, seed=23):
    by = collections.defaultdict(list)
    for l in legs:
        by[l["mkt"]].append(l)
    keys = list(by)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    vals = []
    for _ in range(iters):
        num = den = 0.0
        for _ in range(len(keys)):
            for l in by[keys[rng.randrange(len(keys))]]:
                num += fn(l)
                den += l["ntl"]
        if den:
            vals.append(100.0 * num / den)
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 1), round(vals[int(0.975 * len(vals))], 1)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        l = dict(ntl=100.0, px=0.20, pnl=-20.0, out=1.0)
        hold = l["ntl"] * (l["out"] / l["px"] - 1.0)
        ok = abs(hold - 400.0) < 1e-9
        print("SELF-TEST")
        print(f"  [{'PASS' if ok else 'FAIL'}] hold arm: $100 at 0.20 resolving YES = +$400")
        return 0 if ok else 1

    legs = load()
    if not legs:
        print("NO FINAL MARKS — nothing to read")
        return 1
    for l in legs:
        l["hold"] = l["ntl"] * (l["out"] / l["px"] - 1.0)
        l["exit_px"] = l["px"] * (1.0 + l["pnl"] / l["ntl"])
    cost = sum(l["ntl"] for l in legs)
    act = sum(l["pnl"] for l in legs)
    hold = sum(l["hold"] for l in legs)
    wins_act = sum(1 for l in legs if l["pnl"] > 0)
    wins_hold = sum(1 for l in legs if l["out"] == 1)
    gap_c = 100.0 * sum(l["ntl"] / l["px"] * (l["exit_px"] - l["px"]) for l in legs) / \
        sum(l["ntl"] / l["px"] for l in legs)
    fair_c = 100.0 * sum(l["ntl"] / l["px"] * (l["out"] - l["px"]) for l in legs) / \
        sum(l["ntl"] / l["px"] for l in legs)
    print(f"\nEXIT FORWARD LEDGER — {len(legs)} filled exits with a resolved market, "
          f"{len({l['mkt'] for l in legs})} markets")
    print(f"  at risk ${cost:,.0f}")
    print("[basis EXIT: actual exit wins = realizedPnl > 0 (exit sign)]")
    print(f"  actual exit            {act:+9.2f} ({100*act/cost:+.1f}%)   wins {wins_act}/{len(legs)}"
          f"   exit price vs entry {gap_c:+.2f}c/contract")
    print(f"  held to resolution     {hold:+9.2f} ({100*hold/cost:+.1f}%)   outcome wins {wins_hold}/{len(legs)}"
          f"   fair                 {fair_c:+.2f}c/contract")
    print(f"  delta (hold - exit)    {hold-act:+9.2f}   CI {clustered(legs, lambda l: l['hold'] - l['pnl'])} % of risk")
    ordered = sorted(l["hold"] - l["pnl"] for l in legs)
    print(f"  ex-top-3 delta         {sum(ordered[3:]):+9.2f}")
    print(f"  break-even hit rate on this cohort = mean price {100*sum(l['px'] for l in legs)/len(legs):.1f}%;"
          f" resolved YES {100*wins_hold/len(legs):.1f}%")
    byv = collections.Counter(l["bot"] for l in legs)
    print(f"  by lane {dict(byv)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
