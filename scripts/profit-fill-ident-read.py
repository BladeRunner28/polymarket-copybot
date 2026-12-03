#!/usr/bin/env python3
"""Is the filled/unfilled profit gap ADVERSE SELECTION or COMPOSITION?

The 2026-12-02 finding: legs the fill stamp audited as NOT FILLED book +18% while the
SAME class of legs that did fill books -13%, at the same booked price (1.32c inside a
1.9c spread). Two competing explanations:

  H_adverse  the print IS the selection: a resting order gets hit when the market is
             about to move against it, so filled legs are a worse population at the
             same price and the same market.
  H_comp     the classes differ in WHO/WHAT they are: different wallets, different
             price bands, different markets. Then the gap is composition, and a maker
             conversion would not inherit the unfilled class's return.

Identification used here (all of it available on disk, none of it a new model):
  S1  within-market: same marketId AND outcome holding both a filled and an unfilled
      leg -- the cleanest control. Counts first; if the population is too thin the
      identification is UNAVAILABLE and that is the answer.
  S2  within-wallet: wallets whose book holds >= MIN_EACH audited legs of both classes;
      per-wallet return difference (filled - unfilled), clustered bootstrap over wallets.
  S3  within-price-band: filled vs unfilled return per entry-price band, clustered
      bootstrap over markets, so a price-mix explanation is tested directly.

Basis identical to scripts/profit-path-research.py:
  cost = PaperTrade.simulatedPositionSize (dollars at risk); pnl = realizedPnl with
  status IN ('closed','resolved'); isDemo=0; dedupe first leg per
  (botId, walletAddress, marketId, outcome); entry vintage; audited = fillStatus in
  ('filled','unfilled') -- NULL legs have no print verdict and are excluded, never guessed.

Decision rule printed at the end (pre-registered here, before the numbers):
  if the within-wallet AND within-band difference both stay negative with CIs excluding
  zero, adverse selection is identified and item 1's shadow must book fill-conditional
  PnL. If either difference collapses to zero, the 12-02 headline is composition and the
  filled/unfilled return gap must NOT be read as a selection effect.

Read-only. Changes no rule and no threshold.
"""
from __future__ import annotations

import os
import random
import sqlite3
from collections import defaultdict

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")
MIN_EACH = 5          # legs of each class a wallet needs to enter S2
MIN_BAND_N = 10       # per class per band
ITERS = 4000
SEED = 11

LEGS = """
WITH l AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, openedAt
  FROM PaperTrade
  WHERE isDemo=0 AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL
    AND fillStatus IN ('filled','unfilled')
), d AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY botId, walletAddress, marketId, outcome
                               ORDER BY openedAt) rn FROM l
)
SELECT * FROM d WHERE rn=1
"""


def load():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(LEGS)]
    con.close()
    for r in rows:
        r["_cost"] = r["simulatedPositionSize"] or 0.0
        r["_pnl"] = r["realizedPnl"] or 0.0
    return rows


def ret(rows):
    cost = sum(r["_cost"] for r in rows)
    pnl = sum(r["_pnl"] for r in rows)
    return {"n": len(rows), "cost": round(cost, 2), "pnl": round(pnl, 2),
            "roi_pct": round(100.0 * pnl / cost, 2) if cost else None}


def band(p):
    if p is None:
        return "?"
    for lo, hi in ((0, .10), (.10, .20), (.20, .40), (.40, .60), (.60, .80), (.80, 1.01)):
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "?"


def boot_clusters(items, iters=ITERS, seed=SEED):
    """items: list of (cluster_key, num, den). Resample clusters, return 95% CI on 100*sum(num)/sum(den)."""
    if not items or sum(x[2] for x in items) <= 0:
        return None
    groups = defaultdict(list)
    for k, num, den in items:
        groups[k].append((num, den))
    keys = list(groups)
    if len(keys) < 6:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        num = den = 0.0
        for _ in range(len(keys)):
            k = keys[rng.randrange(len(keys))]
            for a, b in groups[k]:
                num += a
                den += b
        if den > 0:
            out.append(100.0 * num / den)
    out.sort()
    if not out:
        return None
    return [round(out[int(0.025 * (len(out) - 1))], 1), round(out[int(0.975 * (len(out) - 1))], 1)]


def main():
    rows = load()
    filled = [r for r in rows if r["fillStatus"] == "filled"]
    unfilled = [r for r in rows if r["fillStatus"] == "unfilled"]
    print(f"audited deduped legs: {len(rows)}  filled={len(filled)}  unfilled={len(unfilled)}")
    for lab, sub in (("filled", filled), ("unfilled", unfilled)):
        print(f"{lab:9s} {ret(sub)} CI {boot_clusters([(r['marketId'], r['_pnl'], r['_cost']) for r in sub])}")

    # ---------- S1: within-market identification availability ----------
    print("\n=== S1. WITHIN-MARKET (same marketId AND outcome, both classes present) ===")
    groups = defaultdict(lambda: {"filled": [], "unfilled": []})
    for r in rows:
        groups[(r["marketId"], r["outcome"])][r["fillStatus"]].append(r)
    mixed = {k: v for k, v in groups.items() if v["filled"] and v["unfilled"]}
    print(f"market x side groups: {len(groups)} | with BOTH classes: {len(mixed)}")
    if mixed:
        for k, v in sorted(mixed.items(), key=lambda kv: -(len(kv[1]['filled']) + len(kv[1]['unfilled'])))[:10]:
            f, u = ret(v["filled"]), ret(v["unfilled"])
            print(f"  {str(k[0])[:40]:40s} side={k[1]} filled n={f['n']} roi={f['roi_pct']} | "
                  f"unfilled n={u['n']} roi={u['roi_pct']}")
    print("  -> identification " + ("AVAILABLE" if len(mixed) >= 30 else
          "UNAVAILABLE on our own book (needs >=30 mixed market-sides)"))

    # ---------- S2: within-wallet ----------
    print(f"\n=== S2. WITHIN-WALLET (wallets holding >= {MIN_EACH} audited legs of EACH class) ===")
    byw = defaultdict(lambda: {"filled": [], "unfilled": []})
    for r in rows:
        byw[r["walletAddress"]][r["fillStatus"]].append(r)
    qual = {w: v for w, v in byw.items()
            if len(v["filled"]) >= MIN_EACH and len(v["unfilled"]) >= MIN_EACH}
    print(f"wallets with both classes: {sum(1 for v in byw.values() if v['filled'] and v['unfilled'])}"
          f" | qualifying (>= {MIN_EACH} each): {len(qual)}")
    if qual:
        items, wtot = [], {"f_cost": 0.0, "f_pnl": 0.0, "u_cost": 0.0, "u_pnl": 0.0}
        print(f"{'wallet':14s} {'f_n':>4s} {'f_roi':>8s} {'u_n':>4s} {'u_roi':>8s} {'diff_pp':>8s}")
        diffs = []
        for w, v in sorted(qual.items(), key=lambda kv: -sum(r['_cost'] for r in kv[1]['filled'])):
            f, u = ret(v["filled"]), ret(v["unfilled"])
            d = (f["roi_pct"] or 0) - (u["roi_pct"] or 0)
            diffs.append(d)
            print(f"{w[:12]:14s} {f['n']:4d} {f['roi_pct']:8.1f} {u['n']:4d} {u['roi_pct']:8.1f} {d:8.1f}")
            for cls, pre in (("filled", "f"), ("unfilled", "u")):
                wtot[f"{pre}_cost"] += sum(r["_cost"] for r in v[cls])
                wtot[f"{pre}_pnl"] += sum(r["_pnl"] for r in v[cls])
            items.append((w, sum(r["_pnl"] for r in v["filled"]) - sum(r["_pnl"] for r in v["unfilled"]),
                          sum(r["_cost"] for r in v["filled"]) + sum(r["_cost"] for r in v["unfilled"]) * 0))
        fw = 100.0 * wtot["f_pnl"] / wtot["f_cost"] if wtot["f_cost"] else 0.0
        uw = 100.0 * wtot["u_pnl"] / wtot["u_cost"] if wtot["u_cost"] else 0.0
        print(f"  dollar-weighted inside these wallets: filled {fw:.1f}% on ${wtot['f_cost']:.0f} | "
              f"unfilled {uw:.1f}% on ${wtot['u_cost']:.0f} | diff {fw - uw:+.1f}pp")
        print(f"  median per-wallet diff {sorted(diffs)[len(diffs)//2]:+.1f}pp | "
              f"negative in {sum(1 for d in diffs if d < 0)}/{len(diffs)} wallets")
        # wallet-clustered CI on the per-wallet diff (mean, equal weight per wallet)
        rng = random.Random(SEED)
        boot = []
        for _ in range(ITERS):
            s = [diffs[rng.randrange(len(diffs))] for _ in range(len(diffs))]
            boot.append(sum(s) / len(s))
        boot.sort()
        print(f"  wallet-clustered 95% CI on mean per-wallet diff: "
              f"[{boot[int(0.025*len(boot))]:.1f}, {boot[int(0.975*len(boot))]:.1f}]pp (n={len(diffs)} wallets)")

    # ---------- S3: within-price-band ----------
    print("\n=== S3. WITHIN-PRICE-BAND (filled vs unfilled, market-clustered CI on each side) ===")
    bb = defaultdict(lambda: {"filled": [], "unfilled": []})
    for r in rows:
        bb[band(r["entryPrice"])][r["fillStatus"]].append(r)
    s3 = []
    for b in sorted(bb):
        f, u = bb[b]["filled"], bb[b]["unfilled"]
        if len(f) < MIN_BAND_N or len(u) < MIN_BAND_N:
            continue
        fs, us = ret(f), ret(u)
        d = (fs["roi_pct"] or 0) - (us["roi_pct"] or 0)
        # CI on the DIFFERENCE, not on each side: resample markets (with their legs of both
        # classes) inside the band and recompute filled-minus-unfilled dollar-weighted ROI.
        # Two overlapping single-side CIs cannot be subtracted; this can.
        rng = random.Random(SEED)
        mkeys = sorted({r["marketId"] for r in f} | {r["marketId"] for r in u})
        st = []
        for _ in range(ITERS):
            pick = [mkeys[rng.randrange(len(mkeys))] for _ in range(len(mkeys))]
            fc = fp = uc = up = 0.0
            for mk in pick:
                for r in f:
                    if r["marketId"] == mk:
                        fc += r["_cost"]; fp += r["_pnl"]
                for r in u:
                    if r["marketId"] == mk:
                        uc += r["_cost"]; up += r["_pnl"]
            if fc > 0 and uc > 0:
                st.append(100.0 * fp / fc - 100.0 * up / uc)
        st.sort()
        dci = [round(st[int(0.025 * (len(st) - 1))], 1), round(st[int(0.975 * (len(st) - 1))], 1)] if st else None
        s3.append({"band": b, "filled": fs, "unfilled": us, "diff_pp": round(d, 1), "diff_ci95": dci})
        print(f"  {b:10s} filled n={fs['n']:3d} ${fs['cost']:6.0f} {fs['roi_pct']:7.1f}% "
              f"CI {boot_clusters([(r['marketId'], r['_pnl'], r['_cost']) for r in f])} | "
              f"unfilled n={us['n']:3d} ${us['cost']:6.0f} {us['roi_pct']:7.1f}% "
              f"CI {boot_clusters([(r['marketId'], r['_pnl'], r['_cost']) for r in u])} | "
              f"diff {d:+.1f}pp CI {dci}")
    if s3:
        print(f"  bands where filled underperforms: {sum(1 for x in s3 if x['diff_pp'] < 0)}/{len(s3)}")
        tot_u = sum(r["_pnl"] for r in unfilled)
        tot_f = sum(r["_pnl"] for r in filled)
        for x in s3:
            sh = 100.0 * x["unfilled"]["pnl"] / tot_u if tot_u else None
            print(f"  {x['band']:10s} holds {sh:5.1f}% of ALL unfilled profit "
                  f"(${x['unfilled']['pnl']:.0f} of ${tot_u:.0f}) | "
                  f"holds {100.0 * x['filled']['pnl'] / tot_f:5.1f}% of the filled loss "
                  f"(${x['filled']['pnl']:.0f} of ${tot_f:.0f})")

    # ---------- verdict ----------
    print("\n=== VERDICT (pre-registered decision rule) ===")
    print("  H_adverse identified only if BOTH within-wallet and within-band diffs are negative.")
    print("  Anything else: the 12-02 filled/unfilled gap is composition, not selection.")


if __name__ == "__main__":
    main()
