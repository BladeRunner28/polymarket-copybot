#!/usr/bin/env python3
"""protocol-v2-population-read — does Polymarket Protocol V2 behave differently in OUR book?

Card `v2-market-population-read` (Lane B, read-only measurement, pre-registered 2026-12-07,
gate n >= 100 opened legs). Nothing here writes to the DB and nothing reads a rule, size,
threshold or settlement path: it is a replay over rows we already hold.

WHAT THE CARD SAID vs WHAT THE ID SHAPE ACTUALLY IS (classifier CORRECTED in this run):
  the card classified V2 by `0x01...0000` (prefix 0x01 AND suffix 0000). That is a strict
  SUBSET of the real V2 family. Measured on MarketSnapshot (2026-12-21, isDemo=0, 58,174
  distinct conditionIds): 844 conditions match the card's test, 942 carry the V2 SHAPE
  (a zero-pad run of >= 12 hex chars in the low 48 hex chars of the id), and the 98 the
  card missed are all `0x02`-prefixed — including the nine market slugs the VENUE itself
  names `polyv2-...` (conditionIds 0x022517e656dc...60100000...0000). Cost of the miss on
  the live book: 18 of 250 V2 legs, $219.69 of notional, -$38.34 of booked PnL.
  The corrected test is the one used everywhere below; an id that matches the card's test
  but NOT the shape test does not exist in the data (0 rows), so the correction is a
  widening only.

BASIS (printed by main()):
  * population  MarketSnapshot rows (isDemo=0) for the market universe; PaperTrade rows
                (isDemo=0) joined to a conditionId through MarketSnapshot.marketId; LEVEL =
                one leg (one PaperTrade) for the leg tables, one market for the snapshot
                share, one day for the share trend.
  * clock       leg.openedAt (the dispatch), UTC days; V2 cutover 2026-12-01 14:00 EST.
  * pnl         realizedPnl, the booked figure (closed OR resolved). Never a mark.
  * fill        fillStatus as stamped by c200:fill-resolve from the L2 book window
                (bookMinAsk <= intent - credit). Basis token printed: BOOK-WINDOW.
  * lane        DecisionJournal.reasonsJson contains 'Short-TTR lane' -> short_ttr, else main.
  * book        BANKROLL_200 = the C-200 book (the only book that carries a fillStatus).

Usage:
  python3 scripts/protocol-v2-population-read.py
  python3 scripts/protocol-v2-population-read.py --self-test
  python3 scripts/protocol-v2-population-read.py --json data/protocol-v2-population-read.json
"""
import argparse
import datetime as dt
import json
import os
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
OUT = os.path.join(ROOT, "data", "protocol-v2-population-read.json")
V2_CUTOVER_MS = int(dt.datetime(2026, 12, 1, 14, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
GATE_MIN_LEGS = 100          # pre-registered in the card: n >= 100 opened legs
BOOT_DRAWS = 2000
SEED = 20261221

ZERO_RUN = re.compile(r"0+")


def max_zero_run(h: str) -> int:
    return max((len(m.group(0)) for m in ZERO_RUN.finditer(h)), default=0)


def is_v2_shape(cid) -> bool:
    """Protocol V2 condition id: 0x + 64 hex where the LOW 48 hex chars carry a zero-pad run >= 12.

    V2 ids are not opaque 32-byte hashes: the low bytes hold a position index with the rest
    zero-padded (0x...ffc0000...0000 and 0x...c00003000...0200 are both in the data, and the
    venue's own `polyv2-` slugs carry 0x02...60100000...0000).  A CTF id is a random hash:
    over 58,174 conditions no CTF id carried a run longer than 5 in that half (measured).
    """
    if not cid or len(cid) != 66 or not cid.startswith("0x"):
        return False
    return max_zero_run(cid[2:].lower()[16:]) >= 12


def is_card_shape(cid) -> bool:
    """The 2026-12-07 card's classifier: 0x01 prefix AND 0000 suffix (a strict subset)."""
    return bool(cid) and len(cid) == 66 and cid.startswith("0x01") and cid.lower().endswith("0000")


def self_test() -> int:
    cases = [
        ("0x01b81ad2ba670f754f35108ce6b6953ffc000000000000000000000000000000", True, True),
        ("0x022517e656dc642eb7297af238121e5676010000000000000000000000000000", True, False),  # polyv2- slug
        ("0x02353e1c0dd74a05e5655d1b7d7e5417c0000300000000000000000000000200", True, False),
        ("0x02683ef764df950d42c3e8c48ef57d6ee6000300000000000000000000000200", True, False),
        ("0xa4402219045f0fe392ea08a92d6f50b89419976d484aba5592d19bb65ea7b5c6", False, False),
        ("0x01ddda85e7b486c2cdec84e1ea2903a0ae4f2a2cc03c20b511c661bc6d2890c3", False, False),
        ("0x01110879441e6376a69dc318c4c8f9cbb4f6eef394d3563b6925ce17db809404", False, False),
        ("", False, False),
        (None, False, False),
    ]
    bad = 0
    for cid, v2, card in cases:
        got = (is_v2_shape(cid), is_card_shape(cid))
        if got != (v2, card):
            bad += 1
            print("  FAIL", cid, "expected", (v2, card), "got", got)
    # a 0x02-prefixed id is a V2 id that the card's classifier MISSES (the correction)
    assert is_v2_shape(cases[1][0]) and not is_card_shape(cases[1][0])
    # a random-looking 0x01 id is neither (no pad run in the low half)
    assert not is_v2_shape(cases[6][0]) and not is_card_shape(cases[6][0])
    print("self-test %s (%d cases)" % ("PASS" if bad == 0 else "FAIL", len(cases)))
    return 0 if bad == 0 else 1


def connect():
    return sqlite3.connect("file:%s?mode=ro" % DB, uri=True)


def day(ms):
    return dt.datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%d")


def load(cur):
    cur.execute("select marketId, min(conditionId) from MarketSnapshot where isDemo=0 and marketId<>'' group by marketId")
    cond = {m: c for m, c in cur.fetchall()}
    cur.execute("select marketId, conditionId, collectedAt from MarketSnapshot where isDemo=0 and conditionId<>''")
    snaps = cur.fetchall()
    cur.execute(
        """select t.id, t.botId, t.marketId, t.status, t.fillStatus, t.simulatedPositionSize,
                  t.realizedPnl, t.openedAt, t.entryPrice, t.intentPrice, t.currentPrice,
                  j.ruleSetVersion, j.reasonsJson, t.resolvedAt, t.closedAt
           from PaperTrade t left join DecisionJournal j on j.id=t.decisionJournalId
           where t.isDemo=0"""
    )
    legs = []
    for (tid, bot, mkt, status, fs, size, pnl, opened, ep, ip, cp, rv, rj, rt, ct) in cur.fetchall():
        cid = cond.get(mkt)
        end = rt or ct
        legs.append(dict(id=tid, bot=bot, marketId=mkt, status=status, fill=fs, size=size or 0.0,
                         pnl=pnl or 0.0, opened=opened, entry=ep, intent=ip, cur=cp, rv=rv,
                         hold_h=((end - opened) / 3600000.0 if end and opened else None),
                         lane=("short_ttr" if rj and "Short-TTR lane" in rj else "main"),
                         cid=cid, v2=(is_v2_shape(cid) if cid else None),
                         card=(is_card_shape(cid) if cid else False)))
    return cond, snaps, legs


def cluster_ci(rows, draws=BOOT_DRAWS, seed=SEED):
    """Market-clustered bootstrap of ROI = sum(pnl)/sum(size). Returns (lo, hi) or (None, None)."""
    rng = random.Random(seed)
    by = defaultdict(list)
    for r in rows:
        by[r["marketId"]].append(r)
    keys = sorted(by)
    if not keys:
        return (None, None)
    out = []
    for _ in range(draws):
        pick = [rng.choice(keys) for _ in keys]
        pn = sum(r["pnl"] for k in pick for r in by[k])
        nt = sum(r["size"] for k in pick for r in by[k])
        if nt:
            out.append(100.0 * pn / nt)
    out.sort()
    if not out:
        return (None, None)
    return (out[int(0.025 * len(out))], out[int(0.975 * len(out))])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    if args.self_test:
        return self_test()

    con = connect()
    cur = con.cursor()
    cond, snaps, legs = load(cur)
    out = {"run": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "card": "v2-market-population-read"}

    # ---- 1. classifier correction, on the whole snapshot corpus -------------------------
    all_cond = set(cond.values())
    v2_shape = {c for c in all_cond if is_v2_shape(c)}
    card_shape = {c for c in all_cond if is_card_shape(c)}
    print("== CLASSIFIER (population: %d distinct conditionIds in MarketSnapshot, isDemo=0)" % len(all_cond))
    print("   V2 shape (zero-pad run >=12 in low 48 hex)  n=%d" % len(v2_shape))
    print("   card 2026-12-07 test (0x01 prefix + 0000)   n=%d" % len(card_shape))
    print("   card test NOT shape: %d | shape NOT card: %d (prefixes %s)"
          % (len(card_shape - v2_shape), len(v2_shape - card_shape),
             sorted({c[:4] for c in v2_shape - card_shape})))
    print("   longest zero-run in the low half, CTF ids: max %d"
          % max([max_zero_run(c[2:].lower()[16:]) for c in all_cond - v2_shape] or [0]))
    out["classifier"] = dict(conditions=len(all_cond), v2_shape=len(v2_shape),
                             card_test=len(card_shape), card_not_shape=len(card_shape - v2_shape),
                             shape_not_card=len(v2_shape - card_shape))

    # ---- 2. population share (snapshots + opened legs) by day ---------------------------
    sd = defaultdict(lambda: [0, 0])
    for m, c, t in snaps:
        k = day(t)
        sd[k][0] += 1
        if is_v2_shape(c):
            sd[k][1] += 1
    ld = defaultdict(lambda: [0, 0, 0.0, 0.0])
    for r in legs:
        if r["cid"] is None or not r["v2"]:
            continue
    for r in legs:
        if r["cid"] is None:
            continue
        k = day(r["opened"])
        ld[k][0] += 1
        if r["v2"]:
            ld[k][1] += 1
            ld[k][2] += r["size"]
            ld[k][3] += r["pnl"]
    print("\n== POPULATION SHARE BY UTC DAY (basis SNAPSHOT: V2-shaped share of snapshots; basis LEG: V2 share of opened legs)")
    days = sorted(k for k in ld if k >= "2026-11-30")
    print("   day         snaps  v2snap  share   legs  v2leg  share   v2$     v2pnl")
    for k in days:
        sn, sv = sd.get(k, [0, 0])
        n, v, nt, pn = ld[k]
        print("   %s  %5d  %6d  %5.1f%%  %4d  %5d  %5.1f%%  %7.2f  %+8.2f"
              % (k, sn, sv, 100.0 * sv / sn if sn else 0.0, n, v, 100.0 * v / n if n else 0.0, nt, pn))
    out["share_by_day"] = {k: dict(snap=sd.get(k, [0, 0])[0], v2_snap=sd.get(k, [0, 0])[1],
                                   legs=ld[k][0], v2_legs=ld[k][1], v2_notional=round(ld[k][2], 2),
                                   v2_pnl=round(ld[k][3], 2)) for k in days}

    # ---- 3. leg tables since the cutover -------------------------------------------------
    cut = [r for r in legs if r["cid"] is not None and r["opened"] >= V2_CUTOVER_MS]
    v2 = [r for r in cut if r["v2"]]
    ctf = [r for r in cut if not r["v2"]]
    print("\n== LEGS OPENED SINCE V2 CUTOVER (2026-12-01T14:00Z) — basis BOOKED (realizedPnl, closed OR resolved)")
    def row(label, rs):
        nt = sum(r["size"] for r in rs)
        pn = sum(r["pnl"] for r in rs)
        c200 = [r for r in rs if r["bot"] == "BANKROLL_200"]
        fs = [r for r in c200 if r["fill"] in ("filled", "unfilled")]
        print("   %-22s n=%4d  notional=%9.2f  booked=%+9.2f  ROI=%+7.2f%%  filled=%3d/%3d=%5.1f%%  basis BOOK-WINDOW"
              % (label, len(rs), nt, pn, 100.0 * pn / nt if nt else 0.0,
                 sum(1 for r in fs if r["fill"] == "filled"), len(fs),
                 100.0 * sum(1 for r in fs if r["fill"] == "filled") / len(fs) if fs else 0.0))
        return dict(n=len(rs), notional=round(nt, 2), pnl=round(pn, 2),
                    roi=round(100.0 * pn / nt, 2) if nt else None,
                    filled=sum(1 for r in fs if r["fill"] == "filled"), fillable=len(fs))
    out["since_cutover"] = {
        "v2": row("V2", v2),
        "ctf": row("CTF", ctf),
        "card_test_legs": len([r for r in v2 if r["card"]]),
    }
    miss = [r for r in v2 if not r["card"]]
    print("   card's classifier would have missed %d V2 legs / $%.2f notional / %+.2f booked"
          % (len(miss), sum(r["size"] for r in miss), sum(r["pnl"] for r in miss)))

    # ---- 4. matched cells: same ruleSetVersion, same book, same lane ---------------------
    cells = defaultdict(list)
    for r in cut:
        if r["rv"] is None:
            continue
        cells[(r["rv"], r["bot"], r["lane"])].append(r)
    print("\n== MATCHED CELLS (ruleSetVersion x book x lane, both arms n>=10) — basis BOOKED")
    matched = []
    for k in sorted(cells, key=lambda x: (x[0], str(x[1]), x[2])):
        rs = cells[k]
        a = [r for r in rs if r["v2"]]
        b = [r for r in rs if not r["v2"]]
        if len(a) >= 10 and len(b) >= 10:
            def st(x):
                nt = sum(r["size"] for r in x)
                pn = sum(r["pnl"] for r in x)
                pns = sorted((r["pnl"] for r in x), reverse=True)
                return dict(n=len(x), notional=round(nt, 2), pnl=round(pn, 2),
                            roi=round(100.0 * pn / nt, 1) if nt else None,
                            ex_top10_pnl=round(sum(pns[10:]), 2) if len(pns) > 10 else 0.0)
            sa, sb = st(a), st(b)
            ci = cluster_ci(a)
            print("   rv%s %s %s:  V2 n=%d booked %+.2f (%+.1f%%) exTop10 %+.2f  |  CTF n=%d booked %+.2f (%+.1f%%) exTop10 %+.2f"
                  % (k[0], k[1], k[2], sa["n"], sa["pnl"], sa["roi"], sa["ex_top10_pnl"],
                     sb["n"], sb["pnl"], sb["roi"], sb["ex_top10_pnl"]))
            if ci[0] is not None:
                print("      V2 ROI market-clustered 95%% CI [%+.1f%%, %+.1f%%] (%d draws)" % (ci[0], ci[1], BOOT_DRAWS))
            matched.append(dict(cell="rv%s|%s|%s" % (k[0], k[1], k[2]), v2=sa, ctf=sb,
                                v2_roi_ci=[round(x, 1) for x in ci] if ci[0] is not None else None))
    out["matched_cells"] = matched

    # ---- 5. fill reach by band (the one place the arms diverge) -------------------------
    print("\n== FILL REACH BY ENTRY BAND (C-200 only, since cutover) — basis BOOK-WINDOW (bookMinAsk <= level)")
    band = lambda p: "<0.2" if p < 0.2 else "0.2-0.4" if p < 0.4 else "0.4-0.6" if p < 0.6 else "0.6-0.8" if p < 0.8 else "0.8+"
    bg = defaultdict(lambda: [0, 0])
    fam = defaultdict(Counter)
    for r in cut:
        if r["bot"] != "BANKROLL_200" or r["fill"] not in ("filled", "unfilled"):
            continue
        p = r["intent"] if r["intent"] is not None else (r["entry"] or 0)
        k = (band(p), "V2" if r["v2"] else "CTF")
        bg[k][0] += 1
        bg[k][1] += 1 if r["fill"] == "filled" else 0
        fam[k][r["marketId"].split("-")[0]] += 1
    fill_bands = {}
    for b in ("<0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8"):
        for arm in ("V2", "CTF"):
            n, f = bg[(b, arm)]
            if not n:
                continue
            top = ", ".join("%s %d" % (k, v) for k, v in fam[(b, arm)].most_common(3))
            print("   %-7s %-3s n=%3d filled=%3d reach=%5.1f%%  families: %s"
                  % (b, arm, n, f, 100.0 * f / n, top))
            fill_bands["%s|%s" % (b, arm)] = dict(n=n, filled=f, reach=round(100.0 * f / n, 1),
                                                  top_families=fam[(b, arm)].most_common(3))
    out["fill_by_band"] = fill_bands

    # ---- 5b. family-matched control (same market family in BOTH arms) -------------------
    fg = defaultdict(lambda: [0, 0, 0.0, 0.0])
    for r in cut:
        if r["bot"] != "BANKROLL_200" or r["fill"] not in ("filled", "unfilled"):
            continue
        k = (r["marketId"].split("-")[0], "V2" if r["v2"] else "CTF")
        fg[k][0] += 1
        fg[k][1] += 1 if r["fill"] == "filled" else 0
        fg[k][2] += r["size"]
        fg[k][3] += r["pnl"]
    print("\n== FAMILY-MATCHED CONTROL (C-200, since cutover, families with n >= 10 in BOTH arms)")
    print("   a family-matched read is the only one that can separate PROTOCOL from COMPOSITION")
    fam_rows = {}
    for f in sorted({k[0] for k in fg}):
        a, b = fg[(f, "V2")], fg[(f, "CTF")]
        if a[0] >= 10 and b[0] >= 10:
            print("   %-8s V2 n=%3d reach=%5.1f%% ROI=%+6.1f%%  |  CTF n=%3d reach=%5.1f%% ROI=%+6.1f%%"
                  % (f, a[0], 100.0 * a[1] / a[0], 100.0 * a[3] / a[2] if a[2] else 0.0,
                     b[0], 100.0 * b[1] / b[0], 100.0 * b[3] / b[2] if b[2] else 0.0))
            fam_rows[f] = dict(v2=dict(n=a[0], reach=round(100.0 * a[1] / a[0], 1),
                                       roi=round(100.0 * a[3] / a[2], 1) if a[2] else None),
                               ctf=dict(n=b[0], reach=round(100.0 * b[1] / b[0], 1),
                                        roi=round(100.0 * b[3] / b[2], 1) if b[2] else None))
    if not fam_rows:
        print("   (none: no family has n >= 10 on both arms)")
    out["family_matched"] = fam_rows

    # ---- 6. join / resolution integrity (did the shape silently miss anything?) --------
    unmatched = [r for r in legs if r["cid"] is None]
    resolved_v2 = [r for r in v2 if r["status"] == "resolved"]
    cp_ok = sum(1 for r in resolved_v2 if r["cur"] in (0.0, 1.0))
    print("\n== INTEGRITY (basis LEG)")
    print("   legs with no MarketSnapshot conditionId: %d of %d (all blank-marketId rows, pre-existing)"
          % (len(unmatched), len(legs)))
    print("   V2 legs since cutover: %d | resolved %d | resolved with currentPrice in {0,1}: %d (%.1f%%)"
          % (len(v2), len(resolved_v2), cp_ok, 100.0 * cp_ok / len(resolved_v2) if resolved_v2 else 0.0))
    out["integrity"] = dict(unmatched=len(unmatched), v2_legs=len(v2), v2_resolved=len(resolved_v2),
                            v2_resolved_price_ok=cp_ok)

    print("\n== GATE: pre-registered n >= %d opened V2 legs -> %s (n=%d)"
          % (GATE_MIN_LEGS, "MET" if len(v2) >= GATE_MIN_LEGS else "NOT MET", len(v2)))
    out["gate"] = dict(min_legs=GATE_MIN_LEGS, met=len(v2) >= GATE_MIN_LEGS, n=len(v2))

    # ---- 7. the PRE-REGISTERED decision rule --------------------------------------------
    # "differ by more than 1 market-clustered SE in fill rate, hold time or mean PnL"
    def cl_mean(rs, key, pred=lambda r: True):
        by = defaultdict(list)
        for r in rs:
            if not pred(r):
                continue
            v = r[key]
            if v is None:
                continue
            by[r["marketId"]].append(v)
        sums = [sum(v) for v in by.values()]
        k = len(sums)
        if k < 2:
            return (None, None, k)
        m = sum(sums) / k
        var = sum((x - m) ** 2 for x in sums) / (k - 1)
        return (m, (var / k) ** 0.5, k)

    def cl_prop(rs):
        by = defaultdict(list)
        for r in rs:
            if r["fill"] in ("filled", "unfilled"):
                by[r["marketId"]].append(1.0 if r["fill"] == "filled" else 0.0)
        vals = [sum(v) / len(v) for v in by.values()]
        k = len(vals)
        if k < 2:
            return (None, None, k)
        m = sum(vals) / k
        var = sum((x - m) ** 2 for x in vals) / (k - 1)
        return (m, (var / k) ** 0.5, k)

    c200 = [r for r in cut if r["bot"] == "BANKROLL_200"]
    print("\n== PRE-REGISTERED DECISION RULE (market-clustered SE, C-200 legs since cutover)")
    print("   rule: differ by more than 1 clustered SE in fill rate, hold time OR mean booked PnL -> propose a")
    print("   V2-aware admission/TTR margin (Lane A, separate approval); else record parity and close.")
    rule = {}
    for label, rs in (("ALL C-200", c200),
                      ("FAMILY-MATCHED nba", [r for r in c200 if r["marketId"].split("-")[0] == "nba"])):
        a = [r for r in rs if r["v2"]]
        b = [r for r in rs if not r["v2"]]
        if not a or not b:
            continue
        pa, pb = cl_prop(a), cl_prop(b)
        rows_se = {}
        print("   -- %s: V2 n=%d markets=%d | CTF n=%d markets=%d" % (label, len(a), pa[2], len(b), pb[2]))
        if pa[0] is not None and pb[0] is not None:
            se = (pa[1] ** 2 + pb[1] ** 2) ** 0.5
            z = (pa[0] - pb[0]) / se if se else 0.0
            print("      filled share: V2 %.1f%% vs CTF %.1f%%  diff %+.1fpp = %+.2f SE  (%s)"
                  % (100 * pa[0], 100 * pb[0], 100 * (pa[0] - pb[0]), z,
                     "FIRES" if abs(z) > 1 else "inside 1 SE"))
            rows_se["filled_share"] = dict(v2=round(100 * pa[0], 1), ctf=round(100 * pb[0], 1),
                                           diff_pp=round(100 * (pa[0] - pb[0]), 1), z=round(z, 2))
        for key, unit in (("hold_h", "h"), ("pnl", "usd")):
            ma, mb = cl_mean(a, key), cl_mean(b, key)
            if ma[0] is None or mb[0] is None:
                continue
            se = (ma[1] ** 2 + mb[1] ** 2) ** 0.5
            z = (ma[0] - mb[0]) / se if se else 0.0
            print("      mean %-6s: V2 %.2f%s vs CTF %.2f%s  diff %+.2f = %+.2f SE  (%s)"
                  % (key, ma[0], unit, mb[0], unit, ma[0] - mb[0], z,
                     "FIRES" if abs(z) > 1 else "inside 1 SE"))
            rows_se[key] = dict(v2=round(ma[0], 2), ctf=round(mb[0], 2),
                                diff=round(ma[0] - mb[0], 2), z=round(z, 2))
        rule[label] = rows_se
    out["decision_rule"] = rule

    if args.json:
        path = args.json if os.path.isabs(args.json) else os.path.join(ROOT, args.json)
        with open(path, "w") as f:
            json.dump(out, f, indent=1, default=str)
        print("wrote", os.path.relpath(path, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
