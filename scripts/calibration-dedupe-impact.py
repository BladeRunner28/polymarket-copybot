#!/usr/bin/env python3
"""calibration-dedupe-impact — does the PUBLISHED calibration sample count one bet N times?

Card `calibration-dedupe-decision` (open question since v53): the daily calibration read
(scripts/analyze-calibration.py, data/calibration-analysis.json) is computed on RAW
PaperTrade legs. That script carries an opt-in --dedupe that keeps the first leg per
`marketId|outcome`, and the card quotes the gap as pseudo-replication ("legacy duplicate
accumulation rows, pre-guard multi-entry"). Three things were never measured:

  (1) WHAT the duplicate rows actually are. `marketId|outcome` is not a wallet key, so
      --dedupe's key collapses two different things: one wallet re-buying the same
      outcome while its leg is STILL OPEN (accumulation = one bet counted N times) and
      several DIFFERENT wallets holding the same outcome (correlated bets, one bet per
      wallet). This script separates them and prints a third sample (one leg per
      wallet-decision cell) beside raw and the card's --dedupe sample.
  (2) WHETHER accumulation is really PRE-GUARD. Same-wallet overlapping legs are dated
      against the v52 sweep-dedup guard live time (2026-09-09T09:00Z). A leg that opens
      while an earlier leg of the same wallet|market|outcome is still open is an
      accumulation REGARDLESS of the guard era.
  (3) THE STRUCTURAL HALF OF THE GUARD. scripts/dedupe-open-copies.ts `--ensure-index`
      creates a PARTIAL UNIQUE INDEX (PaperTrade_open_key_uniq) on OPEN
      (botId,walletAddress,marketId,outcome). This script reports whether that index
      exists and how many duplicate OPEN keys the book carries.

READ-ONLY: opens prisma/dev.db mode=ro; writes no file, changes no rule, threshold, gate,
sample or statistic. It REPORTS what a basis switch would move; it does not switch it.

BASIS (printed with every number)
    population : PaperTrade, botId=BANKROLL_200, status in (resolved,closed),
                 realizedPnl IS NOT NULL, isDemo=0, venue != 'Kalshi',
                 fillStatus IS NOT 'unfilled'  == the exact query analyze-calibration.py runs
    level      : one leg (raw) / one (marketId,outcome) cell (dedupe A) /
                 one (wallet,marketId,outcome) cell (dedupe B)
    clock      : openedAt (UTC), read at run time
    label      : EXIT basis = realizedPnl > 0 (the book) -- the same label the published ALL
                 line prints; excess = win_rate - mean entryPrice, se=sqrt(wr(1-wr)/N)

USAGE
  python3 scripts/calibration-dedupe-impact.py [--bot BANKROLL_200] [--json out.json]
  python3 scripts/calibration-dedupe-impact.py --selftest
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "..", "prisma", "dev.db")
# v52 sweep-dedup guard live ~2026-09-09T09:00Z (same constant as scripts/dedupe-open-copies.ts)
GUARD_LIVE_MS = int(dt.datetime(2026, 9, 9, 9, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
OPEN_KEY_INDEX = "PaperTrade_open_key_uniq"
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
def band_table(raw, ded):
    rows = []
    for lo, hi in BANDS:
        a = [r for r in raw if lo <= r["entryPrice"] < hi]
        b = [r for r in ded if lo <= r["entryPrice"] < hi]
        sa, sb = stats(a), stats(b)
        flips = (abs(sa["z"]) >= 2.0) != (abs(sb["z"]) >= 2.0) if sa["n"] and sb["n"] else False
        rows.append({"band": f"{lo:.2f}-{hi:.2f}", "raw": sa, "ded": sb, "flip": flips})
    return rows

SQL_POP = """SELECT id, walletAddress, marketId, outcome, entryPrice, realizedPnl, openedAt,
                    closedAt, resolvedAt, simulatedPositionSize
             FROM PaperTrade
             WHERE botId=? AND status IN ('resolved','closed')
               AND realizedPnl IS NOT NULL AND isDemo=0
               AND venue != 'Kalshi' AND fillStatus IS NOT 'unfilled'"""

SQL_OPEN = """SELECT botId, walletAddress, marketId, outcome, openedAt, simulatedPositionSize
              FROM PaperTrade WHERE status='open'"""


def stats(rows):
    """EXIT-basis cell stats over one sample (list of row dicts)."""
    n = len(rows)
    if n == 0:
        return {"n": 0, "mean_p": None, "wr": None, "excess": None, "z": None,
                "pnl": 0.0, "ex_top10": 0.0, "median": None, "wins": 0}
    pnl = sum(r["realizedPnl"] for r in rows)
    pnls = sorted(r["realizedPnl"] for r in rows)
    mean_p = sum(r["entryPrice"] for r in rows) / n
    wins = sum(1 for r in rows if r["realizedPnl"] > 0)
    wr = wins / n
    excess = wr - mean_p
    se = math.sqrt(wr * (1.0 - wr) / n) if n else 0.0
    z = excess / se if se > 0 else 0.0
    # concentration discipline: drop the 10 largest legs (min(10, n))
    top = sum(sorted(pnls, reverse=True)[:10])
    return {"n": n, "mean_p": mean_p, "wr": wr, "excess": excess, "z": z,
            "pnl": pnl, "ex_top10": pnl - top, "median": pnls[n // 2], "wins": wins}


def dedupe(rows, keyfn):
    """First leg by openedAt per key — the keep rule analyze-calibration.py --dedupe uses."""
    seen = {}
    for r in sorted(rows, key=lambda x: x["openedAt"]):
        seen.setdefault(keyfn(r), r)
    return list(seen.values())


def key_a(r):
    return (r["marketId"], r["outcome"])


def key_b(r):
    return (r["walletAddress"], r["marketId"], r["outcome"])


def group_report(rows):
    """Duplicate-group structure keyed on marketId|outcome (dedupe A's key)."""
    groups = {}
    for r in rows:
        groups.setdefault(key_a(r), []).append(r)
    dup_groups = [g for g in groups.values() if len(g) > 1]
    same_wallet, multi_wallet = [], []
    for g in dup_groups:
        if len({r["walletAddress"] for r in g}) == 1:
            same_wallet.append(g)
        else:
            multi_wallet.append(g)
    dup_rows = sum(len(g) for g in dup_groups)
    same_rows = sum(len(g) for g in same_wallet)
    multi_rows = sum(len(g) for g in multi_wallet)
    same_pnl = sum(r["realizedPnl"] for g in same_wallet for r in g)
    multi_pnl = sum(r["realizedPnl"] for g in multi_wallet for r in g)

    overlap_groups = seq_groups = overlap_rows = seq_rows = 0
    for g in same_wallet:
        g = sorted(g, key=lambda x: x["openedAt"])
        ov = False
        for i in range(1, len(g)):
            prev_close = g[i - 1]["closedAt"] or g[i - 1]["resolvedAt"]
            if prev_close is not None and g[i]["openedAt"] < prev_close:
                ov = True
        if ov:
            overlap_groups += 1
            overlap_rows += len(g)
        else:
            seq_groups += 1
            seq_rows += len(g)

    return {
        "n_groups": len(groups), "dup_groups": len(dup_groups), "dup_rows": dup_rows,
        "same_wallet_groups": len(same_wallet), "same_rows": same_rows, "same_pnl": same_pnl,
        "multi_wallet_groups": len(multi_wallet), "multi_rows": multi_rows, "multi_pnl": multi_pnl,
        "overlap_groups": overlap_groups, "overlap_rows": overlap_rows,
        "seq_groups": seq_groups, "seq_rows": seq_rows,
    }


def overlap_legs(rows):
    """Legs opened while an earlier leg of the same wallet|market|outcome was still open.

    Strict definition: an earlier leg exists with openedAt < this leg's openedAt AND a known
    close (closedAt or resolvedAt) LATER than this leg's openedAt. A leg whose predecessor has
    no close stamp is NOT counted (unknown, never assumed overlap).
    """
    by = {}
    for r in rows:
        by.setdefault(key_b(r), []).append(r)
    out = []
    for g in by.values():
        g = sorted(g, key=lambda x: x["openedAt"])
        for i, r in enumerate(g):
            for prev in g[:i]:
                pc = prev["closedAt"] or prev["resolvedAt"]
                if prev["openedAt"] < r["openedAt"] and pc is not None and pc > r["openedAt"]:
                    out.append(r)
                    break
    return out


def open_book_state(open_rows, index_present):
    groups = {}
    for r in open_rows:
        groups.setdefault((r["botId"], r["walletAddress"], r["marketId"], r["outcome"]), []).append(r)
    dups = [g for g in groups.values() if len(g) > 1]
    post = [g for g in dups if any(r["openedAt"] >= GUARD_LIVE_MS for r in g)]
    stakes = sum(r["simulatedPositionSize"] for g in dups for r in g)
    return {
        "open_legs": len(open_rows), "open_keys": len(groups), "dup_open_keys": len(dups),
        "dup_open_legs": sum(len(g) for g in dups), "dup_open_stake": stakes,
        "dup_open_post_guard_keys": len(post), "index_present": bool(index_present),
    }


def fmt_ts(ms):
    if not ms:
        return "never"
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def month_of(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%Y-%m")


def selftest():
    ok = True

    def chk(name, cond):
        nonlocal ok
        print(f"  {'PASS' if cond else 'FAIL'} {name}")
        if not cond:
            ok = False

    rows = [
        {"id": "a1", "walletAddress": "w1", "marketId": "m1", "outcome": "YES", "entryPrice": 0.5,
         "realizedPnl": 5.0, "openedAt": 1000, "closedAt": 2000, "resolvedAt": None,
         "simulatedPositionSize": 10.0},
        {"id": "a2", "walletAddress": "w1", "marketId": "m1", "outcome": "YES", "entryPrice": 0.6,
         "realizedPnl": -3.0, "openedAt": 1500, "closedAt": 2500, "resolvedAt": None,
         "simulatedPositionSize": 10.0},   # overlaps a1 -> accumulation
        {"id": "b1", "walletAddress": "w2", "marketId": "m1", "outcome": "YES", "entryPrice": 0.4,
         "realizedPnl": 2.0, "openedAt": 1200, "closedAt": 1300, "resolvedAt": None,
         "simulatedPositionSize": 10.0},   # different wallet, same cell
        {"id": "b2", "walletAddress": "w2", "marketId": "m1", "outcome": "YES", "entryPrice": 0.4,
         "realizedPnl": -1.0, "openedAt": 5000, "closedAt": 6000, "resolvedAt": None,
         "simulatedPositionSize": 10.0},   # after b1 closed -> sequential
        {"id": "c1", "walletAddress": "w3", "marketId": "m2", "outcome": "NO", "entryPrice": 0.25,
         "realizedPnl": 7.5, "openedAt": 1000, "closedAt": None, "resolvedAt": 2000,
         "simulatedPositionSize": 5.0},
    ]
    a = dedupe(rows, key_a)
    chk("dedupe A keeps first leg per market|outcome (2 of 5)", len(a) == 2 and {r["id"] for r in a} == {"a1", "c1"})
    b = dedupe(rows, key_b)
    chk("dedupe B keeps one leg per wallet cell (3 of 5)", len(b) == 3 and {r["id"] for r in b} == {"a1", "b1", "c1"})

    g = group_report(rows)
    chk("one duplicate group on marketId|outcome, 4 rows in it", g["dup_groups"] == 1 and g["dup_rows"] == 4)
    chk("group is multi-wallet (w1 + w2), so NOT pseudo-replication", g["multi_wallet_groups"] == 1 and g["same_wallet_groups"] == 0)

    g2 = group_report([dict(r) for r in rows[:2]])
    chk("same-wallet overlapping pair classified overlap", g2["same_wallet_groups"] == 1 and g2["overlap_groups"] == 1 and g2["seq_groups"] == 0)
    r3 = [dict(rows[0]), dict(rows[1])]
    r3[1]["openedAt"] = 9000
    g3 = group_report(r3)
    chk("same-wallet non-overlapping pair classified sequential", g3["same_wallet_groups"] == 1 and g3["seq_groups"] == 1 and g3["overlap_groups"] == 0)

    ov = overlap_legs(rows)
    chk("overlap_legs finds only a2 (b2 opened after b1 closed)", {r["id"] for r in ov} == {"a2"})
    unk = [dict(rows[0], closedAt=None, resolvedAt=None), dict(rows[1], id="a3")]
    chk("unknown predecessor close is NOT counted as overlap", overlap_legs(unk) == [])

    st = open_book_state(
        [{"botId": "B", "walletAddress": "w", "marketId": "m", "outcome": "Y", "openedAt": 1, "simulatedPositionSize": 3.0},
         {"botId": "B", "walletAddress": "w", "marketId": "m", "outcome": "Y", "openedAt": 2, "simulatedPositionSize": 3.0},
         {"botId": "B", "walletAddress": "w", "marketId": "m2", "outcome": "Y", "openedAt": 2, "simulatedPositionSize": 3.0}],
        False)
    chk("open book: 1 dup key over 3 legs, stake 6, index absent",
        st["open_legs"] == 3 and st["dup_open_keys"] == 1 and st["dup_open_legs"] == 2
        and abs(st["dup_open_stake"] - 6.0) < 1e-9 and st["index_present"] is False)

    s = stats(rows)
    chk("stats: n=5, 3 wins -> wr 0.6", s["n"] == 5 and s["wins"] == 3 and abs(s["wr"] - 0.6) < 1e-12)
    chk("excess = wr - mean entry price", abs(s["excess"] - (0.6 - (0.5 + 0.6 + 0.4 + 0.4 + 0.25) / 5)) < 1e-12)
    chk("se uses wr(1-wr)/N", abs(s["z"] - s["excess"] / math.sqrt(0.6 * 0.4 / 5)) < 1e-12)

    twelve = [{"entryPrice": 0.5, "realizedPnl": float(i), "openedAt": i, "closedAt": i, "resolvedAt": None,
               "walletAddress": "w", "marketId": str(i), "outcome": "YES"} for i in range(1, 13)]
    s12 = stats(twelve)
    chk("ex-top-10 drops the 10 largest legs (sum 1..12 = 78, top-10 = 3..12 = 75 -> 3)", abs(s12["ex_top10"] - 3.0) < 1e-9)
    empty = stats([])
    chk("empty sample does not divide by zero", empty["n"] == 0 and empty["z"] is None)

    print("SELFTEST " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default="BANKROLL_200")
    ap.add_argument("--json")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest())

    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro", uri=True)
    cur = con.execute(SQL_POP, (args.bot,))
    cols = [c[0] for c in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]

    oc = con.execute(SQL_OPEN)
    ocols = [c[0] for c in oc.description]
    open_rows = [dict(zip(ocols, r)) for r in oc.fetchall()]
    idx = con.execute("SELECT name FROM sqlite_master WHERE type='index' AND name=?",
                      (OPEN_KEY_INDEX,)).fetchone()
    con.close()

    raw = rows
    ded_a = dedupe(rows, key_a)
    ded_b = dedupe(rows, key_b)
    s_raw, s_a, s_b = stats(raw), stats(ded_a), stats(ded_b)
    grp = group_report(rows)
    ov = overlap_legs(rows)
    ov_pre = [r for r in ov if r["openedAt"] < GUARD_LIVE_MS]
    ov_post = [r for r in ov if r["openedAt"] >= GUARD_LIVE_MS]
    ob = open_book_state(open_rows, idx is not None)

    print(f"calibration-dedupe-impact — bot {args.bot} — READ-ONLY (EXIT basis, level = leg)")
    print(f"basis: population = PaperTrade botId={args.bot} status in (resolved,closed) realizedPnl NOT NULL "
          f"isDemo=0 venue!='Kalshi' fillStatus IS NOT 'unfilled' (the query analyze-calibration.py runs); "
          f"label = EXIT basis (realizedPnl > 0); clock = openedAt; read at run time.")

    print("\nA. THE THREE SAMPLES (same rows, three dedupe keys)")
    print(f"  {'sample (EXIT basis)':<34} {'N':>6} {'meanP':>7} {'win%(EXIT basis)':>17} "
          f"{'excess(EXIT basis)':>19} {'z':>7} {'PnL $':>11} {'exTop10 $':>11}")
    for name, s in (("RAW legs (published today)", s_raw),
                    ("dedupe A: market|outcome", s_a),
                    ("dedupe B: wallet|market|outcome", s_b)):
        print(f"  {name:<34} {s['n']:>6} {s['mean_p']:>7.4f} {s['wr']*100:>16.1f}% "
              f"{s['excess']:>+18.4f} {s['z']:>+7.2f} {s['pnl']:>+11.2f} {s['ex_top10']:>+11.2f}")

    print("\nB. WHAT THE DUPLICATE ROWS ARE (key = marketId|outcome, the key --dedupe collapses)")
    print(f"  EXIT basis: groups={grp['n_groups']}  duplicate groups={grp['dup_groups']}  "
          f"duplicate rows={grp['dup_rows']} ({grp['dup_rows']/max(1,len(raw))*100:.1f}% of raw legs)")
    print(f"  EXIT basis: same-wallet groups {grp['same_wallet_groups']} groups / {grp['same_rows']} rows, PnL ${grp['same_pnl']:+.2f}")
    print(f"  EXIT basis: multi-wallet groups (distinct wallets, same outcome) {grp['multi_wallet_groups']} groups / {grp['multi_rows']} rows, PnL ${grp['multi_pnl']:+.2f}")
    print(f"  EXIT basis: inside same-wallet groups -> OVERLAPPING (leg opened while the prior was open) {grp['overlap_groups']} groups / {grp['overlap_rows']} rows; "
          f"SEQUENTIAL (re-entry after close) {grp['seq_groups']} groups / {grp['seq_rows']} rows")

    print("\nB2. ACCUMULATION LEGS vs THE v52 GUARD (a leg opened while an earlier same-key leg was still open)")
    print(f"  EXIT basis: overlap legs all-time {len(ov)} (PnL ${sum(r['realizedPnl'] for r in ov):+.2f}); "
          f"pre-guard {len(ov_pre)} (PnL ${sum(r['realizedPnl'] for r in ov_pre):+.2f}); "
          f"post-guard {len(ov_post)} (PnL ${sum(r['realizedPnl'] for r in ov_post):+.2f})")
    print(f"  EXIT basis: guard live {fmt_ts(GUARD_LIVE_MS)}; post-guard overlap legs span "
          f"{fmt_ts(min((r['openedAt'] for r in ov_post), default=0))} .. {fmt_ts(max((r['openedAt'] for r in ov_post), default=0))}")

    print("\nC. REPEAT LEGS BY MONTH (openedAt of a leg repeating an earlier wallet|market|outcome)")
    bym = {}
    firsts = {}
    for r in sorted(raw, key=lambda x: x["openedAt"]):
        k = key_b(r)
        if k in firsts:
            bym[month_of(r["openedAt"])] = bym.get(month_of(r["openedAt"]), 0) + 1
        else:
            firsts[k] = r
    if bym:
        for m in sorted(bym):
            print(f"  {m}: {bym[m]} repeat legs (EXIT basis counts)")
    else:
        print("  (no repeat legs)")

    print("\nD. VERDICT BASIS (what a switch would move — NOT switched here)")
    print(f"  EXIT basis N raw={s_raw['n']} -> dedupe A={s_a['n']} ({s_raw['n']-s_a['n']} legs dropped) -> dedupe B={s_b['n']} ({s_raw['n']-s_b['n']} legs dropped)")
    print(f"  EXIT basis excess raw {s_raw['excess']:+.4f} (z {s_raw['z']:+.2f}) -> A {s_a['excess']:+.4f} (z {s_a['z']:+.2f}) -> B {s_b['excess']:+.4f} (z {s_b['z']:+.2f})")
    print(f"  EXIT basis concentration: median leg PnL raw ${s_raw['median']:+.2f} / B ${s_b['median']:+.2f}; "
          f"ex-top-10 raw ${s_raw['ex_top10']:+.2f} / B ${s_b['ex_top10']:+.2f}")

    print("\nE. STRUCTURAL GUARD ON THE OPEN BOOK (disclosure; nothing changed)")
    print(f"  open book: {ob['open_legs']} open legs over {ob['open_keys']} distinct keys; duplicate open keys "
          f"{ob['dup_open_keys']} covering {ob['dup_open_legs']} legs / ${ob['dup_open_stake']:.2f} stake "
          f"(post-guard keys: {ob['dup_open_post_guard_keys']})")
    print(f"  partial unique index {OPEN_KEY_INDEX}: "
          f"{'PRESENT' if ob['index_present'] else 'ABSENT'} (dedupe-open-copies.ts --ensure-index creates it)")

    print("\nF. PER-BAND z vs |2| UNDER THE TWO BASES (EXIT basis; flip = significance changes)")
    print(f"  {'band':<12} {'N raw':>6} {'z raw':>7} {'N dedupeB':>9} {'z dedupeB':>9}  flip")
    for b in band_table(raw, ded_b):
        zr, zd = b["raw"]["z"], b["ded"]["z"]
        print(f"  {b['band']:<12} {b['raw']['n']:>6} {zr:>+7.2f} {b['ded']['n']:>9} {zd:>+9.2f}  {'FLIP (EXIT basis)' if b['flip'] else '-'}")
    out = {"bot": args.bot, "raw": s_raw, "dedupe_a": s_a, "dedupe_b": s_b, "groups": grp,
           "overlap_legs": {"all": len(ov), "pre_guard": len(ov_pre), "post_guard": len(ov_post)},
           "repeat_legs_by_month": bym, "open_book": ob}
    if args.json:
        with open(args.json, "w") as f:
            json.dump(out, f, indent=2)
        print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()
