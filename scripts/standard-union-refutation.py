#!/usr/bin/env python3
"""standard-union-refutation — evaluate the STANDARD fill booth's PRE-REGISTERED refutation on
the accumulated union artifact instead of on one 2-hour snapshot.

WHY THIS EXISTS (the defect it repairs). The booth (scripts/standard-fill-stamp.ts) prints its
refutation block from ITS OWN run's legs. The chain runs it every 2h with a fixed scope anchor
(2026-10-29), so the reported population is only the legs opened since that anchor: on
2026-12-01 that is n=199 legs carrying a mid against a gate of 300, and the block reads
"NOT EVALUABLE" — while the union artifact the card actually decides on
(data/standard-fill-stamp.jsonl) carries 444 mid-carrying legs from the 2026-10-29 backfill
plus everything since. A pre-registered gate that the accumulated evidence already satisfies
must not report as unevaluable because the last two hours were small. This script evaluates it
on the union; the chain runs it right after the merge step.

WHAT IT DOES NOT DO. It does not stamp, merge, write a DB row, or change any threshold. The
gate (300 legs) and the tolerance (|mid − decision| <= 0.3c) are IMPORTED from the card's own
constants below, copied from src/lib/standard-fill-stamp.ts GATE_LEGS / MID_BAND_C, and printed
with the verdict so a drift in either is visible rather than silent.

SEMANTICS, MATCHED TO summariseStamps() IN src/lib/standard-fill-stamp.ts
  per leg, per lag bucket:  d    = (attainable price − decisionPrice) * 100   [cents]
                            midC = (snapshot mid   − decisionPrice) * 100      [cents]
  the refutation's population is the WIDEST bucket (the last bucket label that has an
  observation for the leg) — `total: buildCell(WIDEST_BUCKET, widest)` in the TS source.
  The statistic is the mean of midC: |mean| <= 0.3c FIRES the refutation (the booked price WAS
  the mid, so no cent was attainable and the booking change is refuted). A leg with no mid
  contributes to nothing — it is not a zero.

Basis: data/standard-fill-stamp.jsonl (union, newer evidence wins per leg id); legs carry
decisionPrice as booked. Read-only apart from data/standard-fill-stamp-union-refutation.json.

Usage: python3 scripts/standard-union-refutation.py [--union path] [--json path]
Exit: 0 always (a measurement, not a gate); the verdict is in the artifact.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
UNION = os.path.join(ROOT, "data", "standard-fill-stamp.jsonl")
OUT = os.path.join(ROOT, "data", "standard-fill-stamp-union-refutation.json")

# Copied from src/lib/standard-fill-stamp.ts — the card's pre-registered constants.
GATE_LEGS = 300
MID_BAND_C = 0.3
LEVEL_EPS = 1e-9
BUCKETS = ["0-10s", "10-30s", "30-60s", "1-5m", "5-30m", "30-60m"]  # STAMP_LAG_BUCKETS order
WIDEST_BUCKET = BUCKETS[-1]


def cents(a, b):
    return (float(a) - float(b)) * 100.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--union", default=UNION)
    ap.add_argument("--json", default=OUT)
    args = ap.parse_args()

    legs_by_id = {}
    order = []
    with open(args.union) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            o = json.loads(line)
            for r in o.get("legs", []):
                lid = r.get("id")
                if lid is None:
                    continue
                # A day file APPENDS one snapshot per tick; the union carries one merged line.
                # Per leg id, the LAST snapshot wins — the same rule the merge step applies.
                if lid not in legs_by_id:
                    order.append(lid)
                legs_by_id[lid] = r
    legs = [legs_by_id[i] for i in order]

    widest, firsts, per_bucket = [], [], {b: [] for b in BUCKETS}
    for leg in legs:
        book = leg.get("book")
        if not book:
            continue
        dp = leg.get("decisionPrice")
        if dp is None:
            continue
        by = book.get("byBucket") or {}
        for b in BUCKETS:
            obs = by.get(b)
            if not obs:
                continue
            d = cents(obs["price"], dp)
            midc = None if obs.get("mid") is None else cents(obs["mid"], dp)
            per_bucket[b].append({"d": d, "midC": midc, "notional": leg.get("sizeUsd") or 0})
        w = by.get(WIDEST_BUCKET)
        if w:
            widest.append({"d": cents(w["price"], dp),
                           "midC": None if w.get("mid") is None else cents(w["mid"], dp),
                           "notional": leg.get("sizeUsd") or 0})
        fa, fb = book.get("firstAsk"), book.get("firstBid")
        if fa is not None and fb is not None:
            firsts.append({"d": cents(fa, dp), "midC": cents((float(fa) + float(fb)) / 2, dp),
                           "notional": leg.get("sizeUsd") or 0})

    def cell(rows):
        mids = [r["midC"] for r in rows if r["midC"] is not None]
        ds = [r["d"] for r in rows]
        if not mids:
            return {"n": len(rows), "midN": 0}
        notional = sum(r["notional"] for r in rows if r["midC"] is not None)
        wmean = (sum(r["midC"] * r["notional"] for r in rows if r["midC"] is not None) / notional
                 if notional else None)
        return {
            "n": len(rows),
            "midN": len(mids),
            "meanMidC": round(st.mean(mids), 4),
            "medianMidC": round(st.median(mids), 4),
            "moneyWeightedMidC": round(wmean, 4) if wmean is not None else None,
            "shareWithinBand": round(sum(1 for m in mids if abs(m) <= MID_BAND_C + LEVEL_EPS) / len(mids), 4),
            "meanDeltaC": round(st.mean(ds), 4) if ds else None,
            "shareAtOrBetter": round(sum(1 for d in ds if d <= LEVEL_EPS) / len(ds), 4) if ds else None,
        }

    total = cell(widest)
    first = cell(firsts)
    per = {b: cell(per_bucket[b]) for b in BUCKETS}

    n = total.get("midN", 0)
    gate_met = n >= GATE_LEGS
    mean_mid = total.get("meanMidC")
    fired = bool(gate_met and mean_mid is not None and abs(mean_mid) <= MID_BAND_C + LEVEL_EPS)
    if not gate_met:
        verdict = (f"NOT EVALUABLE: {n} of the required {GATE_LEGS} union legs carry a mid "
                   f"(widest bucket). {len(legs)} legs in the union.")
    elif fired:
        verdict = (f"REFUTED — booked price lands within ±{MID_BAND_C}c of the mid on {n} union legs "
                   f"(mean {mean_mid:+.2f}c): the cent the booking change chases was already ours.")
    else:
        verdict = (f"NOT REFUTED — mean(mid − booked) = {mean_mid:+.2f}c over {n} union legs "
                   f"(|mean| > {MID_BAND_C}c); {total['shareWithinBand']:.1%} of legs sit inside the band.")

    print(f"standard union refutation  |  union legs {len(legs)}  |  offered to book arm "
          f"{total['n']}  |  mid-carrying (gate n) {n}  |  gate {GATE_LEGS}  "
          f"{'MET' if gate_met else 'NOT MET'}")
    print(f"  widest bucket   n={total['n']:4d} midN={n:4d} mean={mean_mid if mean_mid is not None else float('nan'):+7.2f}c "
          f"median={total.get('medianMidC')}  money-weighted={total.get('moneyWeightedMidC')}  "
          f"within±{MID_BAND_C}c={total.get('shareWithinBand')}")
    print(f"  first snapshot  n={first.get('n',0):4d} midN={first.get('midN',0):4d} "
          f"mean={first.get('meanMidC')} within±{MID_BAND_C}c={first.get('shareWithinBand')}")
    for b in BUCKETS:
        c = per[b]
        if c.get("midN"):
            print(f"    {b:8s} n={c['n']:4d} midN={c['midN']:4d} mean={c['meanMidC']:+7.2f}c "
                  f"within={c['shareWithinBand']}")
    print(f"\n  VERDICT KEY: {'MET' if gate_met else 'NOT MET'}|{'FIRED' if fired else 'NOT FIRED'}")
    print(f"  VERDICT: {verdict}")

    art = {
        "basis": ("data/standard-fill-stamp.jsonl union; per leg widest lag bucket; "
                  "midC = (snapshot mid − PaperTrade decisionPrice) * 100; |mean| <= 0.3c fires; "
                  "TS constants GATE_LEGS=300, MID_BAND_C=0.3 copied from src/lib/standard-fill-stamp.ts"),
        "union_legs": len(legs), "gate": GATE_LEGS, "band_c": MID_BAND_C,
        "widest": total, "first": first, "per_bucket": per,
        "gate_met": gate_met, "fired": fired, "verdict": verdict,
    }
    with open(args.json, "w") as fh:
        json.dump(art, fh, indent=1)
    print(f"\nartifact -> {os.path.relpath(args.json, ROOT)}")


if __name__ == "__main__":
    main()
