#!/usr/bin/env python3
"""calibration-dedupe-switch-preview — READ-ONLY before/after diff for the approved
Lane A switch (rec-fa357f02949c option a): published calibration sample
RAW legs -> decision-level dedupe B (first leg by openedAt per walletAddress|marketId|outcome),
with the RAW sample printed/written beside it.

This script does NOT modify scripts/analyze-calibration.py, data/calibration-analysis.json,
prisma/dev.db or any RuleSet. It re-implements analyze-calibration.py's computation
(same SQL, same band_stats, same OutcomeReview settlement join, same bands) over one
snapshot and prints BOTH samples side by side, so the proposal can quote the exact
before/after diff of every figure the switch moves.

Parity check: the RAW arm is asserted against the published data/calibration-analysis.json
(total + all 5 bands, EXIT basis, and totalOutcome). If parity fails the script exits 3.

USAGE  python3 scripts/calibration-dedupe-switch-preview.py [--out path.json] [--bot BANKROLL_200]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
PUBLISHED = os.path.join(ROOT, "data", "calibration-analysis.json")
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]


def two_sided_p(z):
    return 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(z) / math.sqrt(2.0))))


def finish_time_ms(row):
    v = row
    if isinstance(v, str):
        try:
            return int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp() * 1000)
        except ValueError:
            return 0
    return int(v or 0)


def dnorm(value):
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def band_stats(rows):
    n = len(rows)
    wr = sum(1 for _, w, _ in rows if w) / n if n else 0.0
    avg_p = sum(p for p, _, _ in rows) / n if n else 0.0
    excess = wr - avg_p
    se = math.sqrt(wr * (1 - wr) / n) if n else 0.0
    z = excess / se if se > 0 else 0.0
    pnl = sum(pnl for _, _, pnl in rows)
    return {
        "n": n,
        "winRate": round(wr, 4),
        "avgEntry": round(avg_p, 4),
        "excessReturn": round(excess, 4),
        "z": round(z, 3),
        "p": round(two_sided_p(z), 6),
        "significant": abs(z) >= 2.0,
        "realizedPnl": round(pnl, 2),
    }


def compute(rows, settlement):
    """analyze-calibration.py's exact per-sample computation. rows: (id,p,pnl,opened,mid,outcome)."""
    et = ZoneInfo("America/New_York")
    by_band = defaultdict(list)
    by_hour = defaultdict(list)
    by_band_out = defaultdict(list)
    by_hour_out = defaultdict(list)
    outcome_unknown = 0
    for tid, p, pnl, opened, _mid, outcome in rows:
        won = pnl > 0
        by_band[None].append((p, won, pnl))
        for lo, hi in BANDS:
            if lo <= p < hi:
                by_band[(lo, hi)].append((p, won, pnl))
        ms = finish_time_ms(opened)
        hour = None
        if ms:
            hour = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).astimezone(et).hour
            by_hour[hour].append((p, won, pnl))
        final = settlement.get(tid)
        won_out = None
        if final:
            won_out = dnorm(final) == dnorm(outcome)
        if won_out is None:
            outcome_unknown += 1
        else:
            by_band_out[None].append((p, won_out, pnl))
            for lo, hi in BANDS:
                if lo <= p < hi:
                    by_band_out[(lo, hi)].append((p, won_out, pnl))
            if hour is not None:
                by_hour_out[hour].append((p, won_out, pnl))
    total = band_stats(by_band.pop(None))
    total_out = band_stats(by_band_out.pop(None))
    bands = []
    for lo, hi in BANDS:
        s = band_stats(by_band.get((lo, hi), []))
        s["band"] = f"{lo:.2f}-{hi:.2f}"
        so = band_stats(by_band_out.get((lo, hi), []))
        so["band"] = s["band"]
        s["outcome"] = so
        bands.append(s)
    hours = []
    for h in range(24):
        s = band_stats(by_hour.get(h, []))
        if s["n"] == 0:
            continue
        s["hour"] = h
        so = band_stats(by_hour_out.get(h, []))
        so["hour"] = h
        s["outcome"] = so
        hours.append(s)
    return {
        "total": total,
        "totalOutcome": total_out,
        "outcomeCoverage": round(total_out["n"] / max(len(rows), 1), 4),
        "outcomeUnknownLegs": outcome_unknown,
        "bands": bands,
        "hours": hours,
        "n_rows": len(rows),
    }


def key_b(r):
    # r = (id, wallet, entryPrice, realizedPnl, openedAt, marketId, outcome)
    return (r[1], r[5], r[6])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default="BANKROLL_200")
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-parity", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    sql = """SELECT id, walletAddress, entryPrice, realizedPnl, openedAt, marketId, outcome,
                    closedAt, resolvedAt
             FROM PaperTrade
             WHERE botId=? AND status IN ('resolved','closed')
               AND realizedPnl IS NOT NULL AND isDemo=0
               AND venue != 'Kalshi'
               AND fillStatus IS NOT 'unfilled'"""
    full_all = con.execute(sql, (args.bot,)).fetchall()
    settlement = {}
    ids = [r[0] for r in full_all]
    for i in range(0, len(ids), 400):
        chunk = ids[i:i + 400]
        q = ("SELECT paperTradeId, finalOutcome FROM OutcomeReview "
             "WHERE paperTradeId IN (%s) ORDER BY createdAt" % ",".join("?" * len(chunk)))
        for ptid, final in con.execute(q, chunk):
            if ptid and final:
                settlement[ptid] = final
    con.close()

    full = [x[:7] for x in full_all]
    raw_rows = [(r[0], r[2], r[3], r[4], r[5], r[6]) for r in full]
    # dedupe B: first leg by openedAt per wallet|market|outcome (same keep rule as --dedupe)
    seen = {}
    for r in sorted(full, key=lambda x: finish_time_ms(x[4])):
        seen.setdefault(key_b(r), r)
    ded_full = list(seen.values())
    ded_rows = [(r[0], r[2], r[3], r[4], r[5], r[6]) for r in ded_full]
    dropped = len(full) - len(ded_full)

    raw = compute(raw_rows, settlement)
    ded = compute(ded_rows, settlement)

    # RETRACTED KEY arm (marketId|outcome -- the old --dedupe, NOT offered): printed only to
    # show that the approval card's quoted figures come from this key and do not reproduce.
    seen_a = {}
    for r in sorted(full, key=lambda x: finish_time_ms(x[4])):
        seen_a.setdefault((r[5], r[6]), r)
    ded_a_full = list(seen_a.values())
    ded_a = compute([(r[0], r[2], r[3], r[4], r[5], r[6]) for r in ded_a_full], settlement)

    # PARITY: the RAW arm recomputed at the published artifact's OWN snapshot must equal it.
    # The published file is written by the EOD job, so legs finished after its analyzedAt must
    # be excluded from the parity arm (they are counted as snapshot drift, not a mismatch).
    parity = {"checked": False}
    if os.path.exists(PUBLISHED) and not args.no_parity:
        pub = json.load(open(PUBLISHED))
        _snap_at = pub.get("analyzedAt")
        if pub.get("sample") == "decision-dedupeB" and isinstance(pub.get("raw"), dict):
            # 2027-01-01: the published artifact now carries the DECISION sample (dedupe B);
            # the RAW arm this script replicates is stored beside it under the raw key.
            pub = dict(pub["raw"])
            pub["analyzedAt"] = _snap_at
        snap_ms = finish_time_ms(pub.get("analyzedAt"))
        snap_rows = [(x[0], x[2], x[3], x[4], x[5], x[6]) for x in full_all
                     if max(x[7] or 0, x[8] or 0) <= snap_ms]
        drift = [x for x in full_all if max(x[7] or 0, x[8] or 0) > snap_ms]
        snap = compute(snap_rows, settlement)
        mism = []
        for k in ("n", "winRate", "avgEntry", "excessReturn", "z", "realizedPnl"):
            if pub["total"][k] != snap["total"][k]:
                mism.append(f"total.{k}: published {pub['total'][k]} vs recomputed {snap['total'][k]}")
            if pub["totalOutcome"][k] != snap["totalOutcome"][k]:
                mism.append(f"totalOutcome.{k}: published {pub['totalOutcome'][k]} vs recomputed {snap['totalOutcome'][k]}")
        pbands = {b["band"]: b for b in pub["bands"]}
        for b in snap["bands"]:
            pb = pbands.get(b["band"])
            if not pb:
                mism.append(f"band {b['band']} missing in published")
                continue
            for k in ("n", "winRate", "avgEntry", "excessReturn", "z", "realizedPnl"):
                if pb[k] != b[k]:
                    mism.append(f"band {b['band']}.{k}: published {pb[k]} vs recomputed {b[k]}")
            for k in ("n", "z", "excessReturn"):
                if pb.get("outcome", {}).get(k) != b["outcome"][k]:
                    mism.append(f"band {b['band']}.outcome.{k}: published {pb.get('outcome',{}).get(k)} vs recomputed {b['outcome'][k]}")
        parity = {"checked": True, "match": len(mism) == 0, "mismatches": mism[:20],
                  "snapshotRows": len(snap_rows), "snapshotDriftRows": len(drift),
                  "publishedAnalyzedAt": pub.get("analyzedAt"),
                  "publishedDeduped": pub.get("deduped")}

    print(f"calibration-dedupe-switch-preview — bot {args.bot} — READ-ONLY, one snapshot")
    print(f"population: analyze-calibration.py's own query; rows before dedupe = {len(full)}; "
          f"dedupe B (wallet|market|outcome, first by openedAt) = {len(ded_full)}; dropped = {dropped}")
    if parity.get("checked"):
        print(f"PARITY vs published {os.path.basename(PUBLISHED)} (analyzedAt {parity['publishedAnalyzedAt']}, "
              f"snapshot rows {parity['snapshotRows']} + {parity['snapshotDriftRows']} legs finished since): "
              f"{'EXACT MATCH on total+5 bands+outcome arms (RAW arm replication is faithful)' if parity['match'] else 'MISMATCH'}")
        for m in parity.get("mismatches", []):
            print("   !", m)
    print("")
    print("BEFORE -> AFTER (total, EXIT basis = realizedPnl>0)")
    for k, lab in (("n", "N"), ("avgEntry", "meanP"), ("winRate", "win%"), ("excessReturn", "excess"),
                   ("z", "z"), ("p", "p"), ("realizedPnl", "PnL$")):
        a, b = raw["total"][k], ded["total"][k]
        print(f"  {lab:>8}: {a} -> {b}")
    print(f"  significant(|z|>=2): {raw['total']['significant']} -> {ded['total']['significant']}")
    print("")
    print("BEFORE -> AFTER (total, OUTCOME basis)")
    for k in ("n", "avgEntry", "winRate", "excessReturn", "z", "realizedPnl"):
        print(f"  {k:>12}: {raw['totalOutcome'][k]} -> {ded['totalOutcome'][k]}")
    print(f"  outcomeCoverage: {raw['outcomeCoverage']} -> {ded['outcomeCoverage']}   unknownLegs: {raw['outcomeUnknownLegs']} -> {ded['outcomeUnknownLegs']}")
    print("")
    print("BANDS (EXIT | OUTCOME)  before -> after   FLIP if |z|>=2 toggles")
    db = {b["band"]: b for b in ded["bands"]}
    for b in raw["bands"]:
        a, c = b, db[b["band"]]
        fo = "" if a["significant"] == c["significant"] else "  **FLIP**"
        fo2 = "" if a["outcome"]["significant"] == c["outcome"]["significant"] else "  **OUTCOME-FLIP**"
        print(f"  {b['band']}: EXIT N {a['n']}->{c['n']} wr {a['winRate']}->{c['winRate']} excess {a['excessReturn']}->{c['excessReturn']} z {a['z']}->{c['z']} PnL {a['realizedPnl']}->{c['realizedPnl']}{fo}")
        print(f"            OUT  N {a['outcome']['n']}->{c['outcome']['n']} excess {a['outcome']['excessReturn']}->{c['outcome']['excessReturn']} z {a['outcome']['z']}->{c['outcome']['z']} PnL {a['outcome']['realizedPnl']}->{c['outcome']['realizedPnl']}{fo2}")
    print("")
    print("HOURS (EXIT basis; openedAt->ET)  before -> after")
    dh = {h["hour"]: h for h in ded["hours"]}
    for h in raw["hours"]:
        c = dh.get(h["hour"])
        if c is None:
            print(f"  {h['hour']:02d}:00 ET  before-only (N {h['n']} -> 0)")
            continue
        fo = "" if h["significant"] == c["significant"] else "  **FLIP**"
        print(f"  {h['hour']:02d}:00 ET  N {h['n']}->{c['n']} wr {h['winRate']}->{c['winRate']} excess {h['excessReturn']}->{c['excessReturn']} z {h['z']}->{c['z']} PnL {h['realizedPnl']}->{c['realizedPnl']}{fo}")
    for h, c in dh.items():
        if not any(x["hour"] == h for x in raw["hours"]):
            print(f"  {h:02d}:00 ET  after-only (N 0 -> {c['n']})")
    print("")
    sig_raw_b = [b["band"] for b in raw["bands"] if b["significant"]]
    sig_ded_b = [b["band"] for b in ded["bands"] if b["significant"]]
    sig_raw_h = [h["hour"] for h in raw["hours"] if h["significant"]]
    sig_ded_h = [h["hour"] for h in ded["hours"] if h["significant"]]
    print(f"significant BANDS  raw={sig_raw_b} -> dedupeB={sig_ded_b}")
    print(f"significant HOURS  raw={sig_raw_h} -> dedupeB={sig_ded_h}")
    print(f"significant OUTCOME band raw={[b['band'] for b in raw['bands'] if b['outcome']['significant']]} -> dedupeB={[b['band'] for b in ded['bands'] if b['outcome']['significant']]}")
    print("")
    print(f"RETRACTED KEY (marketId|outcome, NOT offered) total: N={ded_a['total']['n']} excess={ded_a['total']['excessReturn']} "
          f"z={ded_a['total']['z']} PnL={ded_a['total']['realizedPnl']} | sig bands {[b['band'] for b in ded_a['bands'] if b['significant']]} "
          f"| sig hours {[h['hour'] for h in ded_a['hours'] if h['significant']]}")
    print(f"  its 0.40-0.60 row: N={[b for b in ded_a['bands'] if b['band']=='0.40-0.60'][0]}")

    out = {
        "bot": args.bot,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "rowsBeforeDedupe": len(full),
        "decisionRowsDedupeB": len(ded_full),
        "decisionRowsDedupeA": len(ded_a_full),
        "droppedRows": dropped,
        "parity": parity,
        "raw": raw,
        "dedupeB": ded,
        "dedupeA_retracted": ded_a,
    }
    if args.out:
        with open(args.out, "w") as f:
            json.dump(out, f, indent=2)
        print(f"wrote {args.out}")
    if parity.get("checked") and not parity["match"]:
        sys.exit(3)


if __name__ == "__main__":
    main()
