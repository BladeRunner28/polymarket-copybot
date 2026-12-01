#!/usr/bin/env python3
"""standard-stamp-scope-read — how much of the STANDARD lane is ADJUDICABLE, and how much of
that the fill booth's scope anchor actually reaches.

Question this answers (item 2 of drafts/profit-path-20261117.md): "run the existing booth logic
over STANDARD's book (currently 0% coverage)". The booth exists and runs every 2h, but its daily
scope anchor is 2026-10-29T00:00Z while the L2 corpus epoch is 2026-08-31T12:45:52Z — 59 days
apart. If settled legs inside that gap carry a book file on disk, then the pre-registered
>=300-leg population is already available and the gate is being deferred, not blocked. If they
do not, the anchor is justified and the ONLY honest statement is "wait for flow".

Read-only. Writes data/standard-stamp-scope-read.json. Changes no rule, stamps no leg.

Basis: PaperTrade isDemo=0 AND botId='STANDARD' AND status IN ('closed','resolved') AND
realizedPnl IS NOT NULL; dedupe is NOT applied (this is a coverage census, not a PnL read, and
every leg is a leg the booth could stamp). Adjudicable = the leg's market has an l2-asset-map
row AND at least one of its assetIds has a book file on disk (data/l2/<assetId>.jsonl, or its
cold-storage symlink target). A book file is NECESSARY, not sufficient: the booth additionally
needs a snapshot inside its lag window, which it reports separately.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
UNION = os.path.join(ROOT, "data", "standard-fill-stamp.jsonl")
AMAP = os.path.join(ROOT, "data", "l2-asset-map.jsonl")
L2DIR = os.path.join(ROOT, "data", "l2")
OUT = os.path.join(ROOT, "data", "standard-stamp-scope-read.json")

L2_EPOCH_MS = 1788180352649        # 2026-08-31T12:45:52Z, earliest L2 book on disk
ANCHOR_MS = 1793232000000          # 2026-10-29T00:00:00Z, the booth's daily scope anchor


def month(ms):
    return dt.datetime.utcfromtimestamp((ms or 0) / 1000).strftime("%Y-%m")


def main():
    # --- union stamp: which legs already carry evidence, and of which kind
    stamped_book, stamped_tape, stamped_any = set(), set(), set()
    with open(UNION) as fh:
        for line in fh:
            o = json.loads(line)
            for r in o.get("legs", []):
                lid = r.get("id")
                if lid is None:
                    continue
                stamped_any.add(lid)
                if r.get("book") is not None:
                    stamped_book.add(lid)
                if r.get("tape") is not None:
                    stamped_tape.add(lid)

    # --- asset map: market -> tokens
    amap = {}
    with open(AMAP) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("marketId"):
                amap[o["marketId"]] = o.get("assetIds") or []

    def book_present(market_id, outcome=None):
        aids = amap.get(market_id)
        if not aids:
            return False
        # outcome picks the token when it is unambiguous; otherwise any token's book counts
        if outcome and len(aids) >= 2:
            o = (outcome or "").lower()
            cand = [aids[0]] if o in ("yes", "true", "1") else [aids[1]] if o in ("no", "false", "0") else aids
        else:
            cand = aids
        for a in cand:
            p = os.path.join(L2DIR, f"{a}.jsonl")
            if os.path.exists(p):
                return True
        return False

    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    legs = [dict(r) for r in con.execute("""
        SELECT id, marketId, outcome, openedAt, entryPrice, simulatedPositionSize, realizedPnl,
               fillStatus
        FROM PaperTrade
        WHERE isDemo=0 AND botId='STANDARD' AND status IN ('closed','resolved')
          AND realizedPnl IS NOT NULL""")]
    con.close()

    cells = collections.OrderedDict()
    for r in legs:
        m = month(r["openedAt"])
        c = cells.setdefault(m, {"month": m, "legs": 0, "bookable": 0,
                                 "stamped_any": 0, "stamped_book": 0, "cost": 0.0, "pnl": 0.0})
        c["legs"] += 1
        c["cost"] += r["simulatedPositionSize"] or 0
        c["pnl"] += r["realizedPnl"] or 0
        if book_present(r["marketId"], r["outcome"]):
            c["bookable"] += 1
        if r["id"] in stamped_any:
            c["stamped_any"] += 1
        if r["id"] in stamped_book:
            c["stamped_book"] += 1

    total = {"legs": len(legs), "bookable": 0, "stamped_any": 0, "stamped_book": 0,
             "cost": 0.0, "pnl": 0.0}
    for c in cells.values():
        for k in ("bookable", "stamped_any", "stamped_book", "cost", "pnl"):
            total[k] += c[k]

    gap = [r for r in legs if L2_EPOCH_MS <= (r["openedAt"] or 0) < ANCHOR_MS]
    gap_bookable = [r for r in gap if book_present(r["marketId"], r["outcome"])]
    post = [r for r in legs if (r["openedAt"] or 0) >= ANCHOR_MS]
    post_bookable = [r for r in post if book_present(r["marketId"], r["outcome"])]
    gap_unstamped_bookable = [r for r in gap_bookable if r["id"] not in stamped_any]
    post_unstamped_bookable = [r for r in post_bookable if r["id"] not in stamped_any]

    print(f"union stamp: {len(stamped_any)} legs any-arm, {len(stamped_book)} book-arm, "
          f"{len(stamped_tape)} tape-arm   |   asset map {len(amap)} markets")
    print(f"\n=== STANDARD settled legs by entry month (settled n={total['legs']}) ===")
    print(f"{'month':9s} {'legs':>5s} {'bookable':>9s} {'stamped':>8s} {'book-arm':>9s} "
          f"{'cost':>9s} {'pnl':>8s}")
    for c in cells.values():
        print(f"{c['month']:9s} {c['legs']:5d} {c['bookable']:9d} {c['stamped_any']:8d} "
              f"{c['stamped_book']:9d} {c['cost']:9.0f} {c['pnl']:+8.0f}")
    print(f"{'TOTAL':9s} {total['legs']:5d} {total['bookable']:9d} {total['stamped_any']:8d} "
          f"{total['stamped_book']:9d} {total['cost']:9.0f} {total['pnl']:+8.0f}")

    print("\n=== SCOPE TEST: the 59-day gap the anchor excludes ===")
    print(f"  legs opened [{dt.datetime.utcfromtimestamp(L2_EPOCH_MS/1000):%Y-%m-%d} .. "
          f"{dt.datetime.utcfromtimestamp(ANCHOR_MS/1000):%Y-%m-%d}): {len(gap)}")
    print(f"    book file present (adjudicable):            {len(gap_bookable)}")
    print(f"    bookable AND not yet stamped:               {len(gap_unstamped_bookable)}")
    print(f"    any-arm stamped already:                    "
          f"{sum(1 for r in gap if r['id'] in stamped_any)}")
    print(f"  legs opened >= anchor:                        {len(post)}")
    print(f"    book file present (adjudicable):            {len(post_bookable)}")
    print(f"    bookable AND not yet stamped:               {len(post_unstamped_bookable)}")

    headroom = len(gap_unstamped_bookable) + len(post_unstamped_bookable)
    print(f"\n  UNADJUDICATED BUT ADJUDICABLE headroom: {headroom} legs "
          f"(gate for item 2 is 300 MID-stamped legs, not book-stamped)")
    print(f"  gate reachable from EVIDENCE ALREADY ON DISK: "
          f"{'YES' if headroom >= 300 else 'NO'}")

    art = {
        "basis": __doc__.split("Basis:")[1].split("Read-only.")[0].strip() if "Basis:" in __doc__ else "",
        "l2_epoch_ms": L2_EPOCH_MS, "anchor_ms": ANCHOR_MS,
        "union": {"any": len(stamped_any), "book": len(stamped_book), "tape": len(stamped_tape)},
        "by_month": list(cells.values()), "total": total,
        "gap": {"legs": len(gap), "bookable": len(gap_bookable),
                "bookable_unstamped": len(gap_unstamped_bookable),
                "stamped_any": sum(1 for r in gap if r["id"] in stamped_any)},
        "post_anchor": {"legs": len(post), "bookable": len(post_bookable),
                        "bookable_unstamped": len(post_unstamped_bookable)},
        "headroom_legs": headroom,
        "gate_reachable_from_disk": headroom >= 300,
    }
    with open(OUT, "w") as fh:
        json.dump(art, fh, indent=1)
    print(f"\nartifact -> {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
