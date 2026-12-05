#!/usr/bin/env python3
"""Which markets lost their L2 snapshot tape, and how much is at stake on them?

The cold-archive job of 2026-11-24 replaced 43,458 files in data/l2 with symlinks onto
/Volumes/Storage. The recorder cannot append through those symlinks (EPERM under the launchd
sandbox, verified: a shell in the same user appends fine), so its snapshots for any archived asset
that re-enters the universe were dropped -- 16,356 times by 2026-12-04, with no alert.

Since 2026-12-04 the recorder spills those snapshots to data/l2-spill/ instead. This script is the
alert path: it lists every spilled asset, the market it belongs to, bytes spilled, and every
PaperTrade leg on that market (so "we cannot adjudicate this leg" is a dollar figure, not a worry).

Read-only. Writes data/l2-spill-report.json.
"""
from __future__ import annotations

import collections
import json
import os
import sqlite3
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
SPILL = os.path.join(ROOT, "data", "l2-spill")
ASSET_MAP = os.path.join(ROOT, "data", "l2-asset-map.jsonl")
L2 = os.path.join(ROOT, "data", "l2")
OUT = os.path.join(ROOT, "data", "l2-spill-report.json")


def asset_to_market():
    m = {}
    if not os.path.exists(ASSET_MAP):
        return m
    with open(ASSET_MAP) as f:
        for line in f:
            try:
                row = json.loads(line)
            except Exception:
                continue
            for a in row.get("assetIds") or []:
                m[str(a)] = row.get("marketId")
    return m


def main():
    amap = asset_to_market()
    spilled = []
    if os.path.isdir(SPILL):
        for fn in sorted(os.listdir(SPILL)):
            if not fn.endswith(".jsonl"):
                continue
            aid = fn[:-6]
            p = os.path.join(SPILL, fn)
            st = os.stat(p)
            with open(p, "rb") as f:
                f.seek(max(0, st.st_size - 4096))
                tail = f.read().decode("utf-8", "replace").strip().splitlines()
            last_ts = None
            if tail:
                try:
                    last_ts = json.loads(tail[-1]).get("ts")
                except Exception:
                    last_ts = None
            first_ts = None
            with open(p) as f:
                for line in f:
                    try:
                        first_ts = json.loads(line).get("ts")
                    except Exception:
                        first_ts = None
                    break
            spilled.append({
                "assetId": aid,
                "marketId": amap.get(aid),
                "bytes": st.st_size,
                "mtime": st.st_mtime,
                "firstTs": first_ts,
                "lastTs": last_ts,
            })

    # Blast radius: every market whose tape is archived (symlinked onto /Volumes) and which still
    # received legs AFTER the archive went down. Those legs are the ones at risk of an unprovable
    # fill verdict -- independent of whether the recorder has spilled yet for them.
    ARCHIVE_TS = 1795622400000  # 2026-11-24T08:00Z, ~first cold-archive write (symlinks dated 11-24 18:36Z)
    archived_assets = []
    if os.path.isdir(L2):
        for fn in os.listdir(L2):
            if fn.endswith(".jsonl") and os.path.islink(os.path.join(L2, fn)):
                archived_assets.append(fn[:-6])
    archived_markets = sorted({m for a in archived_assets if (m := amap.get(a))})

    post_archive = []
    if archived_markets:
        con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
        con.row_factory = sqlite3.Row
        for i in range(0, len(archived_markets), 500):
            chunk = archived_markets[i:i + 500]
            q = ",".join("?" * len(chunk))
            for r in con.execute(
                f"""SELECT marketId, coalesce(fillStatus,'NULL') fill, count(*) n,
                           round(sum(simulatedPositionSize),2) cost
                    FROM PaperTrade
                    WHERE isDemo=0 AND marketId IN ({q}) AND openedAt >= ?
                    GROUP BY 1,2 ORDER BY 1,2""",
                chunk + [ARCHIVE_TS],
            ):
                post_archive.append(dict(r))
        con.close()

    markets = sorted({s["marketId"] for s in spilled if s["marketId"]})
    exposure = []
    if markets:
        con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
        con.row_factory = sqlite3.Row
        q = ",".join("?" * len(markets))
        for r in con.execute(
            f"""SELECT marketId, status, coalesce(fillStatus,'NULL') fill,
                       count(*) n, round(sum(simulatedPositionSize),2) cost,
                       round(sum(coalesce(realizedPnl,0)),2) pnl
                FROM PaperTrade WHERE isDemo=0 AND marketId IN ({q})
                GROUP BY 1,2,3 ORDER BY 1,2""",
            markets,
        ):
            exposure.append(dict(r))
        con.close()

    res = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": "spill files are snapshots the recorder captured but could not append to the cold-archived primary tape",
        "spilledAssets": len(spilled),
        "spilledBytes": sum(s["bytes"] for s in spilled),
        "assets": spilled,
        "markets": markets,
        "archivedAssets": len(archived_assets),
        "archivedMarkets": len(archived_markets),
        "legsOpenedSinceArchiveOnArchivedMarkets": post_archive,
        "exposure": exposure,
    }
    # A leg needs its tape only while it has NO fill verdict. `fillStatus` NULL = we never decided
    # whether it filled (the tape a missing snapshot would have answered); 'filled'/'unfilled' is a
    # verdict we already hold, so a lost tape cannot change it. Printing the whole cost as "at risk"
    # overstated the live number 6.6x (4 legs / $236.00, of which $200.00 was already adjudicated
    # 'unfilled'), which is exactly the kind of dollar figure that gets quoted instead of audited.
    no_verdict = [r for r in post_archive if r["fill"] == "NULL"]
    verdict_held = [r for r in post_archive if r["fill"] != "NULL"]
    at_risk = {
        "legs": sum(r["n"] for r in no_verdict),
        "cost": round(sum(r["cost"] or 0 for r in no_verdict), 2),
        "legsWithVerdict": sum(r["n"] for r in verdict_held),
        "costWithVerdict": round(sum(r["cost"] or 0 for r in verdict_held), 2),
        "basis": "at risk = fillStatus NULL only (no verdict held, so a missing tape can still change it); "
                 "filled/unfilled legs already have their verdict and are reported separately",
    }
    res["legsOpenedSinceArchive"] = {
        "legs": sum(r["n"] for r in post_archive),
        "cost": round(sum(r["cost"] or 0 for r in post_archive), 2),
        **at_risk,
    }
    with open(OUT, "w") as f:
        json.dump(res, f, indent=2)

    print(f"spilled assets {len(spilled)}  bytes {sum(s['bytes'] for s in spilled):,}  "
          f"markets {len(markets)}  archived assets {len(archived_assets):,} / {len(archived_markets):,} markets")
    if post_archive:
        legs = sum(r["n"] for r in post_archive)
        cost = sum(r["cost"] or 0 for r in post_archive)
        print(f"  legs opened since the archive on archived-tape markets: {legs} / ${cost:,.2f} cost "
              f"— ${at_risk['cost']:,.2f} on {at_risk['legs']} leg(s) with NO fill verdict (what a missing "
              f"tape actually endangers); {at_risk['legsWithVerdict']} leg(s) / ${at_risk['costWithVerdict']:,.2f} "
              f"already adjudicated (filled|unfilled)")
        for r in post_archive:
            print(f"    {r['marketId'][:48]:<48} fill={r['fill']:<9} n={r['n']:>3} ${r['cost']:>8,.2f}")
    for m in markets:
        rows = [e for e in exposure if e["marketId"] == m]
        legs = sum(r["n"] for r in rows)
        cost = sum(r["cost"] or 0 for r in rows)
        pnl = sum(r["pnl"] or 0 for r in rows)
        fills = ", ".join(f"{r['status']}/{r['fill']}x{r['n']}" for r in rows) or "no legs"
        print(f"  {m[:52]:<52} legs={legs:>3} cost=${cost:>8,.2f} pnl=${pnl:>9,.2f}  {fills}")
    if not spilled:
        print("  (nothing spilled yet — the recorder writes to data/l2-spill/ only when the primary "
              "tape is unwritable)")
    print(f"artifact -> {OUT}")


if __name__ == "__main__":
    main()
