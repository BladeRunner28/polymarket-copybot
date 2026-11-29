#!/usr/bin/env python3
"""
TENOR-CLIP VERIFY — an INDEPENDENT re-derivation of the main-path 2-24h clip cell.

WHY THIS EXISTS
---------------
The card `profit-mainpath-short-tenor-clip` ($10 cap on C-200 Kelly clips whose leg
resolves inside 24h) was approved 2026-11-29 for a PROPOSAL. A proposal that quotes the
card's own instrument is an echo; this file re-derives the decisive numbers from the DB
with its own population builder, its own tenor lookup and its own rescale, so that a
disagreement with `scripts/profit-tenor.py` shows up as a disagreement instead of
being averaged away.

It deliberately does NOT import profit-tenor.py. Where the two must agree (population
size, cell size, delta) the numbers are printed side by side by the caller.

BASIS (identical to the parent instrument, stated so it can be checked)
  population : PaperTrade isDemo=0, status in (closed,resolved), realizedPnl not null,
               journal.ruleSetVersion >= 68, openedAt >= 2026-09-01, deduped to the
               first leg per bot|wallet|market|outcome.
  cost       : simulatedPositionSize = DOLLARS AT RISK.
  tenor      : MarketSnapshot.timeToResolution (hours) from the last snapshot at or
               before openedAt + 15min; rejected if that snapshot is older than 24h.
  lane       : DecisionJournal.reasonsJson contains 'Short-TTR' -> the $10 channel;
               everything else is the main (Kelly) path.
  cap        : exact linear rescale, pnl' = pnl * min(cap, size) / size.
  CI         : market-clustered bootstrap, 2000 draws.

READ-ONLY. No prisma write, no RuleSet write, no network.
"""
import json
import os
import sqlite3
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(os.path.dirname(HERE), "prisma", "dev.db")
DAY_MS = 86_400_000
MIN_RULE = 68
SINCE = "2026-09-01"


def con():
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    c.row_factory = sqlite3.Row
    return c


def epoch_ms(s):
    import datetime
    return int(datetime.datetime.strptime(s, "%Y-%m-%d").replace(
        tzinfo=datetime.timezone.utc).timestamp() * 1000)


def load(c):
    rows = c.execute(
        """select p.id, p.botId bot, p.walletAddress wallet, p.marketId market,
                  p.outcome, p.entryPrice px, p.simulatedPositionSize sz,
                  p.realizedPnl pnl, p.openedAt ms, p.closedAt, p.resolvedAt,
                  j.ruleSetVersion v, j.reasonsJson reasons
           from PaperTrade p join DecisionJournal j on j.id = p.decisionJournalId
           where p.isDemo=0 and p.status in ('closed','resolved')
             and p.realizedPnl is not null and j.ruleSetVersion >= ?
             and p.openedAt >= ?""",
        (MIN_RULE, epoch_ms(SINCE)),
    ).fetchall()
    seen, out = set(), []
    for r in rows:
        key = (r["bot"], r["wallet"], r["market"], r["outcome"])
        if key in seen:
            continue
        seen.add(key)
        end = r["resolvedAt"] or r["closedAt"]
        if not end or not r["ms"]:
            continue
        px, sz = r["px"] or 0, r["sz"] or 0
        if px <= 0 or sz <= 0:
            continue
        snap = c.execute(
            """select collectedAt, timeToResolution from MarketSnapshot
               where marketId=? and collectedAt<=? and timeToResolution is not null
               order by collectedAt desc limit 1""",
            (r["market"], r["ms"] + 15 * 60_000),
        ).fetchone()
        ttr = None
        if snap is not None and snap["timeToResolution"] is not None:
            if (r["ms"] - snap["collectedAt"]) <= 24 * 3_600_000:
                ttr = float(snap["timeToResolution"])
        out.append(dict(
            id=r["id"],
            bot=r["bot"], market=r["market"], px=float(px), sz=float(sz),
            pnl=float(r["pnl"]), days=max((end - r["ms"]) / DAY_MS, 0.05),
            ttr=ttr, short_ttr=("Short-TTR" in (r["reasons"] or "")),
            ms=r["ms"],
        ))
    return out


def tenor(l):
    return l["ttr"] is not None and 2.0 <= l["ttr"] < 24.0


def rescale(legs, cap, pred):
    """dollars-at-risk rescale; returns list of (market, delta) per touched leg."""
    rows = []
    for l in legs:
        new_sz = min(cap, l["sz"]) if pred(l) else l["sz"]
        if new_sz == l["sz"]:
            continue
        rows.append((l["market"], l["pnl"] * (new_sz / l["sz"]) - l["pnl"]))
    return rows


def boot_ci(rows, draws=2000, seed=7):
    if not rows:
        return (0.0, 0.0)
    by = {}
    for m, d in rows:
        by.setdefault(m, []).append(d)
    keys = list(by)
    sums = np.array([sum(v) for v in by.values()], dtype=float)
    rng = np.random.default_rng(seed)
    out = np.empty(draws)
    for i in range(draws):
        pick = rng.integers(0, len(keys), len(keys))
        out[i] = sums[pick].sum()
    return (float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5)))


def roi(pnl, ntl):
    return pnl / ntl * 100.0 if ntl else 0.0


def ex_n(legs, n, pnl_of=lambda l: l["pnl"]):
    """Drop the n best legs by pnl_of; return (pnl, notional)."""
    order = sorted(legs, key=pnl_of, reverse=True)
    rest = order[n:]
    return sum(pnl_of(l) for l in rest), sum(l["sz"] for l in rest)


def main():
    c = con()
    legs = load(c)
    span = (max(l["ms"] for l in legs) - min(l["ms"] for l in legs)) / DAY_MS
    tot_pnl = sum(l["pnl"] for l in legs)
    tot_ntl = sum(l["sz"] for l in legs)
    print("population %d legs / %d markets / %.1f days / $%.0f risk / PnL $%.1f (%.1f%%)"
          % (len(legs), len({l["market"] for l in legs}), span, tot_ntl, tot_pnl,
             roi(tot_pnl, tot_ntl)))

    # ---- the cell the card names: C-200 Kelly path, 2-24h, NOT the short-TTR lane
    cell = [l for l in legs if l["bot"] == "BANKROLL_200" and tenor(l) and not l["short_ttr"]]
    cp = sum(l["pnl"] for l in cell)
    cn = sum(l["sz"] for l in cell)
    print("\nCELL main-path 2-24h (C-200): %d legs / %d mkts / $%.0f risk / PnL $%.1f (%.1f%%)"
          % (len(cell), len({l["market"] for l in cell}), cn, cp, roi(cp, cn)))
    for n in (1, 3, 5):
        p, nn = ex_n(cell, n)
        print("   ex-top-%d  PnL $%8.1f  ROI %6.1f%%" % (n, p, roi(p, nn)))

    # ---- $10 cap on that cell, exact linear rescale
    def is_cell(l):
        return l["bot"] == "BANKROLL_200" and tenor(l) and not l["short_ttr"]

    rows = rescale(legs, 10.0, is_cell)
    delta = sum(d for _, d in rows)
    ci = boot_ci(rows)
    print("\n$10 CAP on the cell: binds %d clips / delta $%+.2f (%+.2f/day over %.1f d) CI [%+.0f,%+.0f]"
          % (len(rows), delta, delta / span, span, ci[0], ci[1]))
    tops = sorted((d for _, d in rows), reverse=True)
    print("   delta concentration: top-1 $%+.2f (%.0f%%) ex-top-1 $%+.2f ex-top-3 $%+.2f ex-top-5 $%+.2f"
          % (tops[0], 100.0 * tops[0] / delta if delta else 0, delta - sum(tops[:1]),
             delta - sum(tops[:3]), delta - sum(tops[:5])))

    # ---- the kept book: what the rule LEAVES, and does it survive concentration
    per_mkt = {}
    for m, d in rows:
        per_mkt[m] = per_mkt.get(m, 0.0) + d
    kept_legs = []
    for l in legs:
        adj = l["pnl"]
        if is_cell(l):
            adj = l["pnl"] * (min(10.0, l["sz"]) / l["sz"])
        kept_legs.append(dict(pnl=adj, sz=min(10.0, l["sz"]) if is_cell(l) else l["sz"],
                              market=l["market"]))
    kp = sum(l["pnl"] for l in kept_legs)
    kn = sum(l["sz"] for l in kept_legs)
    print("\nKEPT BOOK: %d legs / $%.0f risk / PnL $%.1f (%.1f%%)" % (len(kept_legs), kn, kp, roi(kp, kn)))
    for n in (1, 3, 5):
        p, nn = ex_n(kept_legs, n)
        print("   ex-top-%d  PnL $%8.1f  ROI %6.1f%%" % (n, p, roi(p, nn)))

    # ---- what the cap LEAVES BEHIND inside its own tenor (cells n>=5)
    cells = {}
    for l in legs:
        if not (l["bot"] == "BANKROLL_200" and tenor(l)):
            continue
        new_sz = min(10.0, l["sz"]) if is_cell(l) else l["sz"]
        adj = l["pnl"] * (new_sz / l["sz"])
        band = "0.00-0.20" if l["px"] < 0.20 else "0.20-0.40" if l["px"] < 0.40 \
            else "0.40-0.60" if l["px"] < 0.60 else "0.60-0.80" if l["px"] < 0.80 else "0.80-1.00"
        tier = "<$15" if l["sz"] < 15 else "$15-30" if l["sz"] < 30 else "$30-60" if l["sz"] < 60 else "$60+"
        ch = "main" if not l["short_ttr"] else "shortTTR"
        cells.setdefault((ch, band, tier), []).append((adj, new_sz))
    print("\nLEFTOVER cells inside 2-24h after the cap (n>=5, sorted by PnL):")
    for (ch, band, tier), v in sorted(cells.items(), key=lambda kv: sum(a for a, _ in kv[1])):
        n = len(v)
        if n < 5:
            continue
        p = sum(a for a, _ in v)
        s = sum(b for _, b in v)
        print("   %-8s %-9s %-7s n=%4d  $%7.0f risk  PnL $%8.1f  ROI %6.1f%%"
              % (ch, band, tier, n, s, p, roi(p, s)))

    # ---- MARGINAL: after the approved cheap-band $10 field, what is the tenor cap worth?
    def is_cheap(l):
        return l["bot"] == "BANKROLL_200" and l["px"] < 0.20

    cheap_rows = rescale(legs, 10.0, is_cheap)
    cheap_delta = sum(d for _, d in cheap_rows)
    both = []
    for l in legs:
        new_sz = l["sz"]
        if is_cheap(l):
            new_sz = min(10.0, new_sz)
        if is_cell(l):
            new_sz = min(10.0, new_sz)
        if new_sz != l["sz"]:
            both.append((l["market"], l["pnl"] * (new_sz / l["sz"]) - l["pnl"]))
    both_delta = sum(d for _, d in both)
    bci = boot_ci(both)
    cci = boot_ci(cheap_rows)
    print("\nSUBSTITUTES test (booked basis):")
    print("   cheap $10 alone (px<0.20 C-200):      binds %3d  delta $%+8.2f  (%+.2f/day) CI [%+.0f,%+.0f]"
          % (len(cheap_rows), cheap_delta, cheap_delta / span, cci[0], cci[1]))
    print("   tenor $10 alone:                     binds %3d  delta $%+8.2f  (%+.2f/day) CI [%+.0f,%+.0f]"
          % (len(rows), delta, delta / span, ci[0], ci[1]))
    print("   both:                                binds %3d  delta $%+8.2f  (%+.2f/day) CI [%+.0f,%+.0f]"
          % (len(both), both_delta, both_delta / span, bci[0], bci[1]))
    print("   MARGINAL tenor given cheap:          %+.2f/day  (both - cheap = %+.2f)"
          % ((both_delta - cheap_delta) / span, both_delta - cheap_delta))
    print("   MARGINAL cheap given tenor:          %+.2f/day"
          % ((both_delta - delta) / span))

    # ---- BLOCK vs CAP on the same cell (the escalation the card pre-registered)
    block = [l for l in cell if l["sz"] >= 60]
    bp = sum(l["pnl"] for l in block)
    bn = sum(l["sz"] for l in block)
    brows = [(l["market"], -l["pnl"]) for l in block]
    bci2 = boot_ci(brows)
    print("\nBLOCK the cell's clips >= $60: %d legs / $%.0f risk / blocked PnL $%.1f (%.1f%%) "
          "delta CI [%+.0f,%+.0f]" % (len(block), bn, bp, roi(bp, bn), bci2[0], bci2[1]))
    print("   (delta = -blocked PnL, so the CI above is stated on the DELTA)")
    halves = sorted(block, key=lambda l: l["ms"])
    h = len(halves) // 2
    for nm, part in (("half1", halves[:h]), ("half2", halves[h:])):
        p = sum(l["pnl"] for l in part)
        s = sum(l["sz"] for l in part)
        print("   %s n=%2d  PnL $%8.1f  ROI %6.1f%%" % (nm, len(part), p, roi(p, s)))

    # the BLOCK's kept book, on the same concentration test as the cap
    blocked_ids = {(l["market"], l["ms"]) for l in block}
    bkept = [dict(pnl=l["pnl"], sz=l["sz"], market=l["market"])
             for l in legs if (l["market"], l["ms"]) not in blocked_ids]
    kp = sum(l["pnl"] for l in bkept)
    kn = sum(l["sz"] for l in bkept)
    print("   KEPT BOOK after the block: %d legs / $%.0f risk / PnL $%.1f (%.1f%%)"
          % (len(bkept), kn, kp, roi(kp, kn)))
    for n in (1, 3, 5):
        p, nn = ex_n(bkept, n)
        print("      ex-top-%d  PnL $%8.1f  ROI %6.1f%%" % (n, p, roi(p, nn)))
    # what the block leaves INSIDE its own cell (the residual 2026-11-25 flagged)
    resid = {}
    for l in cell:
        if l["sz"] >= 60:
            continue
        tier = "<$15" if l["sz"] < 15 else "$15-30" if l["sz"] < 30 else "$30-60"
        band = "0.00-0.20" if l["px"] < 0.20 else "0.20-0.40" if l["px"] < 0.40 \
            else "0.40-0.60" if l["px"] < 0.60 else "0.60-0.80" if l["px"] < 0.80 else "0.80-1.00"
        resid.setdefault((band, tier), []).append(l)
    print("   residual of the cell after the block (n>=5, the cap's own leftover problem):")
    for (band, tier), v in sorted(resid.items(), key=lambda kv: sum(x["pnl"] for x in kv[1])):
        if len(v) < 5:
            continue
        p = sum(x["pnl"] for x in v)
        s = sum(x["sz"] for x in v)
        print("      %-9s %-7s n=%3d  $%6.0f risk  PnL $%8.1f  ROI %6.1f%%"
              % (band, tier, len(v), s, p, roi(p, s)))

    # ---- ORDER MATTERS: if both are shipped, what does the second one add?
    cap_given_block = []
    for l in cell:
        if l["sz"] >= 60:
            continue          # already gone
        new_sz = min(10.0, l["sz"])
        if new_sz != l["sz"]:
            cap_given_block.append((l["market"], l["pnl"] * (new_sz / l["sz"]) - l["pnl"]))
    cgb = sum(d for _, d in cap_given_block)
    cgb_ci = boot_ci(cap_given_block)
    block_given_cap = []
    for l in block:
        at10 = l["pnl"] * (min(10.0, l["sz"]) / l["sz"])
        block_given_cap.append((l["market"], -at10))
    bgc = sum(d for _, d in block_given_cap)
    bgc_ci = boot_ci(block_given_cap)
    print("\nORDER (which one to ship if only one, and what the second adds):")
    print("   cap $10 GIVEN the block:   binds %3d  delta $%+8.2f  (%+.2f/day) CI [%+.0f,%+.0f]"
          % (len(cap_given_block), cgb, cgb / span, cgb_ci[0], cgb_ci[1]))
    print("   block GIVEN the cap $10:   binds %3d  delta $%+8.2f  (%+.2f/day) CI [%+.0f,%+.0f]"
          % (len(block_given_cap), bgc, bgc / span, bgc_ci[0], bgc_ci[1]))

    # ---- THE SAME ARMS ON THE TAPE BASES -- the claim under test is "CI excludes zero on all
    #      three fill bases", so every arm is re-priced on the population the venue can reach.
    import importlib.util as _iu
    _s = _iu.spec_from_file_location("_pft", os.path.join(HERE, "profit-fill-tape.py"))
    if _s is None or _s.loader is None:
        print("\n[tape] profit-fill-tape.py not importable -- booked basis only")
        return
    pf = _iu.module_from_spec(_s)
    _s.loader.exec_module(pf)
    tlegs = [t for t in pf.load(SINCE)
             if t.get("status") != "open" and t.get("realizedPnl") is not None
             and (t.get("rv") or 0) >= MIN_RULE]
    pf.classify(tlegs, workers=8)
    tape = {t["id"]: t for t in tlegs}

    def touch(leg, W):
        t = tape.get(leg["id"])
        if t is None:
            return None
        s = t.get("tape_series")
        if not s:
            return None
        t0 = t["openedTs"] // 1000
        sub = [p for t2, p in s if t2 <= t0 + W]
        if not sub:
            return None
        return min(sub) <= t["trueP"] + 0.001

    def arms(pop):
        def d_cap(l):
            return l["pnl"] * (min(10.0, l["sz"]) / l["sz"]) - l["pnl"]

        cap = [(l["market"], d_cap(l)) for l in pop if is_cell(l) and l["sz"] > 10]
        blk = [(l["market"], -l["pnl"]) for l in pop
               if is_cell(l) and l["sz"] >= 60]
        cgb = [(l["market"], d_cap(l)) for l in pop
               if is_cell(l) and l["sz"] < 60 and l["sz"] > 10]
        bgc = [(l["market"], -l["pnl"] * (min(10.0, l["sz"]) / l["sz"])) for l in pop
               if is_cell(l) and l["sz"] >= 60]
        return cap, blk, cgb, bgc

    print("\nTHREE FILL BASES -- n / delta $ / $/day / market-clustered CI on the delta")
    print("   %-24s %-10s %5s %12s %9s %18s" % ("arm", "basis", "n", "delta $", "$/day", "CI"))
    for lab, sel in (("booked", lambda l: True),
                     ("touched 1h", lambda l: touch(l, 3600) is True),
                     ("touched 5m", lambda l: touch(l, 300) is True)):
        pop = [l for l in legs if sel(l)]
        cap, blk, cgb, bgc = arms(pop)
        drop = [l for l in cell if l["sz"] >= 60 and l not in pop]
        print("      [dropped blocked legs not on this basis: n=%d  their PnL sum $%.2f  zero-PnL rows %d]"
              % (len(drop), sum(l["pnl"] for l in drop), sum(1 for l in drop if l["pnl"] == 0.0)))
        base = sum(l["pnl"] for l in pop)
        basen = sum(l["sz"] for l in pop)
        print("   -- %s: %d legs / $%.0f / PnL $%.1f (%.1f%%)  [baseline for the day rate]"
              % (lab, len(pop), basen, base, roi(base, basen)))
        for nm, rows_ in (("cap $10 alone", cap), ("block >=$60 alone", blk),
                          ("cap given block", cgb), ("block given cap", bgc)):
            dv = sum(d for _, d in rows_)
            lo, hi = boot_ci(rows_)
            print("   %-24s %-10s %5d %+12.2f %+9.2f   [%+.0f,%+.0f]"
                  % (nm, lab, len(rows_), dv, dv / span, lo, hi))



if __name__ == "__main__":
    main()
