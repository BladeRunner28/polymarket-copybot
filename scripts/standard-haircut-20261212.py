#!/usr/bin/env python3
"""Reproducible STANDARD booking haircut: the ask we did not pay, as a % of cost.

The 2026-12-11 write-up quoted "3.02% of cost (15.2% sub-0.10)" for the gap between
STANDARD's booked price (the mid) and the first ask. That number was computed by hand in
the session; nothing on disk could re-print it. This script re-derives it from the stamp
artifact (data/standard-fill-stamp.jsonl, written by scripts/standard-fill-stamp.ts) so
the figure has a runnable basis.

Method (per leg, exactly as 12-11 described it):
  booked   = decisionPrice  (what STANDARD wrote into entryPrice)
  ask      = book.firstAsk at the chosen window (a seller's price, NOT a fill)
  shares   = sizeUsd / booked            -> paying `ask` instead costs shares*(ask-booked)
  haircut  = (ask - booked) / booked     -> the same thing as a fraction of cost
Reported at two windows because min-ask is monotone in window width: "0-10s" is the
first snapshot (no waiting, no hindsight); "30-60m" is the widest bucket and can only
manufacture a gap.

Read-only. Writes data/standard-haircut.json.
"""
from __future__ import annotations

import collections
import json
import os

SRC = os.path.join(os.path.dirname(__file__), "..", "data", "standard-fill-stamp.jsonl")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "standard-haircut.json")


def last_snapshot(path):
    last = None
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            last = line
    return json.loads(last)


def band(p):
    if p is None:
        return "?"
    if p < 0.10:
        return "0.00-0.10"
    if p < 0.20:
        return "0.10-0.20"
    if p < 0.40:
        return "0.20-0.40"
    return "0.40+"


def cell(rows, key):
    out = []
    for r in rows:
        b = r.get("book") or {}
        w = (b.get("byBucket") or {}).get(key)
        if not w or not w.get("price"):
            continue
        booked, ask, mid = r["decisionPrice"], w["price"], w.get("mid")
        if not booked:
            continue
        out.append({"band": band(booked), "size": r.get("sizeUsd") or 0.0,
                    "booked": booked, "ask": ask, "mid": mid,
                    "haircut": (ask - booked) / booked,
                    "ask_minus_mid": (ask - mid) if mid is not None else None,
                    "at_or_better": ask <= booked + 1e-9,
                    "mid_in_band": (abs(booked - mid) <= 0.005) if mid is not None else None})
    return out


def summarise(rows):
    if not rows:
        return {"n": 0}
    cost = sum(r["size"] for r in rows)
    # dollar-weighted haircut: shares * (ask-booked) summed, over cost
    dollars = sum((r["size"] / r["booked"]) * (r["ask"] - r["booked"]) for r in rows)
    mids = [r["ask_minus_mid"] for r in rows if r["ask_minus_mid"] is not None]
    mib = [r["mid_in_band"] for r in rows if r["mid_in_band"] is not None]
    return {
        "n": len(rows),
        "cost": round(cost, 2),
        "haircut_pct_of_cost": round(100.0 * dollars / cost, 2) if cost else None,
        "mean_pct": round(100.0 * sum(r["haircut"] for r in rows) / len(rows), 2),
        "median_pct": round(100.0 * sorted(r["haircut"] for r in rows)[len(rows) // 2], 2),
        "mean_ask_minus_mid_c": round(100.0 * sum(mids) / len(mids), 3) if mids else None,
        "mean_ask_minus_booked_c": round(100.0 * sum(r["ask"] - r["booked"] for r in rows) / len(rows), 3),
        "at_or_better_pct": round(100.0 * sum(1 for r in rows if r["at_or_better"]) / len(rows), 1),
        "mid_in_band_pct": round(100.0 * sum(1 for x in mib if x) / len(mib), 1) if mib else None,
    }


def main():
    snap = last_snapshot(SRC)
    print(f"snapshot legs: {len(snap.get('legs') or [])}")
    art = {"windows": {}}
    for win in ("0-10s", "10-30s", "30-60s", "1-5m", "5-30m", "30-60m"):
        rows = cell(snap["legs"], win)
        s = summarise(rows)
        if not s["n"]:
            continue
        print(f"\n{win:8s} n={s['n']:4d} cost=${s['cost']:7.0f} "
              f"haircut={s['haircut_pct_of_cost']:6.2f}% of cost "
              f"(mean {s['mean_pct']}%, median {s['median_pct']}%) "
              f"ask-mid={s['mean_ask_minus_mid_c']}c ask-booked={s['mean_ask_minus_booked_c']}c "
              f"atBetter={s['at_or_better_pct']}% "
              f"midInBand={s['mid_in_band_pct']}%")
        bands = collections.defaultdict(list)
        for r in rows:
            bands[r["band"]].append(r)
        bsum = {}
        for b in sorted(bands):
            bs = summarise(bands[b])
            bsum[b] = bs
            print(f"   {b:10s} n={bs['n']:4d} cost=${bs['cost']:6.0f} "
                  f"haircut={bs['haircut_pct_of_cost']:6.2f}% "
                  f"ask-mid={bs['mean_ask_minus_mid_c']}c")
        art["windows"][win] = {"all": s, "by_band": bsum}

    with open(OUT, "w") as fh:
        json.dump(art, fh, indent=1)
    print(f"\nartifact -> {os.path.relpath(OUT, os.path.join(os.path.dirname(__file__), '..'))}")


if __name__ == "__main__":
    main()
