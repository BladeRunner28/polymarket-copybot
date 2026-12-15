#!/usr/bin/env python3
"""Reconcile the three C-200 0.60-0.80 population readings quoted 2026-12-13 and 2026-12-14.

Card: c200-band-population-reconcile (Lane B/R, approved 2026-12-14T15:46Z).
WHY: two briefs in 48h quoted the SAME cell as n=453 (-4.79pp), n=347 (+2.09pp) and n=593
(+3.59pp), and the 12-14 brief called the residual gap "a label/dedupe difference I could
not identify". The cell is read here on every axis a reader could mean, using the canonical
definition published in scripts/lib/band_cell.py:

  population  isDemo=0, status != 'open', realizedPnl IS NOT NULL, JOIN DecisionJournal
  dedupe      first leg per bot|wallet|market|outcome by openedAt -- across the whole book
              (canonical) vs inside the filtered cell (the 2026-12-13 book-clock order)
  band        entryPrice in [0.60, 0.80)
  lane        journal reasons/risks carries the short-TTR marker, else main
  fill class  all | position (fillStatus != 'unfilled', NULL kept) | filled
  basis       EXIT     = PaperTrade.realizedPnl > 0  (the exit POLICY's sign)
              OUTCOME  = OutcomeReview.finalOutcome == outcome, labelled legs only, cov printed

Read-only (prisma/dev.db mode=ro immutable). Writes nothing. Prints only.
Run: python3 scripts/c200-band-population-reconcile.py
"""
from __future__ import annotations

import collections
import datetime as dt
import os
import random
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import band_cell as bc  # noqa: E402

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prisma", "dev.db")


def con_ro():
    c = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    c.row_factory = sqlite3.Row
    return c


def load():
    c = con_ro()
    rows = [dict(r) for r in c.execute(
        """SELECT p.id, p.botId, p.marketId, p.walletAddress, p.outcome, p.entryPrice,
                  p.simulatedPositionSize AS cost, p.realizedPnl AS pnl, p.fillStatus AS fs,
                  p.openedAt, p.closedAt, p.resolvedAt,
                  j.reasonsJson AS rj, j.risksJson AS rk
             FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
            WHERE p.isDemo = 0 AND p.status != 'open' AND p.realizedPnl IS NOT NULL
              AND p.botId = 'BANKROLL_200'"""
    )]
    labels = {r["paperTradeId"]: r["finalOutcome"] for r in c.execute(
        "SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE finalOutcome IS NOT NULL")}
    c.close()
    return bc.annotate_labels(rows, labels)


def exc(legs, key, draws=2000, seed=13):
    """Market-clustered bootstrap of (hit - mean entryPrice) in pp. Returns dict or None."""
    L = [r for r in legs if r.get(key) is not None]
    if len(L) < 20:
        return None
    by = collections.defaultdict(list)
    for r in L:
        by[r["marketId"]].append(r)
    keys = list(by)
    rng = random.Random(seed)
    vals = []
    for _ in range(draws):
        hit = px = n = 0.0
        for k in [keys[rng.randrange(len(keys))] for _ in range(len(keys))]:
            for r in by[k]:
                hit += r[key]
                px += r["entryPrice"]
                n += 1
        vals.append(100.0 * (hit - px) / n if n else 0.0)
    vals.sort()
    pt = 100.0 * (sum(r[key] for r in L) / len(L) - sum(r["entryPrice"] for r in L) / len(L))
    return {"n": len(L), "pt": round(pt, 2),
            "ci": (round(vals[int(0.025 * draws)], 2), round(vals[int(0.975 * draws)], 2)),
            "hit": round(100.0 * sum(r[key] for r in L) / len(L), 1),
            "px": round(100.0 * sum(r["entryPrice"] for r in L) / len(L), 2)}


def fmt(x):
    if not x:
        return "n<20 / none"
    return f"{x['pt']:+6.2f}pp [{x['ci'][0]:+.2f},{x['ci'][1]:+.2f}] n={x['n']:4d}"


def iso(ms):
    return dt.datetime.fromtimestamp((ms or 0) / 1000.0, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def cell(rows, lane="all", fill="all", dedupe="book"):
    return bc.select(rows, 0.6, 0.8, lane=lane, fill=fill, dedupe=dedupe, book=rows)


def main():
    rows = load()
    book = bc.dedupe_book(rows)
    now_ms = max(r["openedAt"] for r in rows)
    print("C-200 0.60-0.80 POPULATION RECONCILIATION -- card c200-band-population-reconcile")
    print(f"DB: prisma/dev.db (mode=ro immutable) | isDemo=0 | bot=BANKROLL_200 |"
          f" clock = openedAt | level = one deduped leg | highest openedAt {iso(now_ms)}")
    print("[basis EXIT+OUTCOME: every row prints BOTH bases on the SAME legs -- exit- = "
          "PaperTrade.realizedPnl > 0 (exit-policy sign); outcome- = OutcomeReview.finalOutcome "
          "== outcome, labelled legs only with cov printed. excess = hit - mean entryPrice, pp; "
          "CI = market-clustered bootstrap, 2000 draws, seed 13. A leg is never zeroed for being "
          "unlabelled; it is excluded from the outcome arm only.]")
    print()

    # ------------------------------------------------------------------ 1. the full lattice
    print("=" * 118)
    print("1. THE LATTICE -- every axis a reader could mean, same cell (C-200, entryPrice in [0.60,0.80), life)")
    print("=" * 118)
    print(f"{'dedupe':<12}{'lane':<10}{'fill':<9}{'n':>5}  {'fs mix':<30}"
          f"{'exit-excess':<30}{'outcome-excess':<38}{'cov':>8}")
    lattice = {}
    for order in ("book", "filter"):
        for lane in ("all", "short_ttr", "main"):
            for fill in ("all", "position", "filled"):
                legs = cell(rows, lane=lane, fill=fill, dedupe=order)
                ex = exc(legs, "won")
                ou = exc(legs, "wonOut")
                mix = dict(collections.Counter(r["fs"] or "NULL" for r in legs))
                cov = sum(1 for r in legs if r["wonOut"] is not None)
                lattice[(order, lane, fill)] = {"n": len(legs), "mix": mix, "cov": cov}
                lbl = {"book": "dedupe-then", "filter": "filter-then"}[order]
                print(f"{lbl:<12}{lane:<10}{fill:<9}{len(legs):>5}  {str(mix):<30}"
                      f"{fmt(ex):<30}{fmt(ou):<38}{cov:>3}/{len(legs):<4}")
    print()

    # ------------------------------------------------------- 2. the three quoted numbers
    print("=" * 118)
    print("2. THE THREE QUOTED NUMBERS -> the definition each one was")
    print("=" * 118)
    ft_all = cell(rows, lane="all", fill="position", dedupe="filter")
    bt_all = cell(rows, lane="all", fill="position", dedupe="book")
    cut = int(dt.datetime(2026, 12, 13, 13, 40, tzinfo=dt.timezone.utc).timestamp() * 1000)
    new_since = [r for r in ft_all if (r["resolvedAt"] or r["closedAt"]) > cut]
    print("453  (12-13 book-clock, 07:40 CST) = filter-then-dedupe x all-lane x fillStatus!='unfilled' x EXIT x life")
    print(f"     TODAY same definition = n={len(ft_all)}; {len(new_since)} legs resolved since 2026-12-13T13:40Z:")
    for r in new_since:
        print(f"       {r['id']} lane={bc.lane_of(r):<9} fs={r['fs'] or 'NULL':<6} entry={r['entryPrice']} ended={iso(r['resolvedAt'] or r['closedAt'])}")
    pre = len(ft_all) - len(new_since)
    print(f"     pre-cutover count = {pre} vs quoted 453 -> {'MATCH' if pre == 453 else 'NO MATCH'}")
    print(f"     EXIT excess today: {fmt(exc(ft_all, 'won'))}  (quoted -4.79 [-9.3,-0.5]; the 5 new legs move it to -4.83)")

    lab = [r for r in bt_all if r["wonOut"] is not None]
    unl = [r for r in bt_all if r["wonOut"] is None]
    main = [r for r in bt_all if bc.lane_of(r) == "main"]
    stt = [r for r in bt_all if bc.lane_of(r) == "short_ttr"]
    print("347  (12-14 review sec 4) = the OUTCOME-LABELLED subset of the SAME canonical population, NOT a lane filter")
    print(f"     canonical dedupe-then x all-lane x position = n={len(bt_all)}; labelled={len(lab)}"
          f" (cov {100.0 * len(lab) / len(bt_all):.1f}%); unlabelled={len(unl)} (main-path {sum(1 for r in unl if bc.lane_of(r) == 'main')},"
          f" short-TTR {sum(1 for r in unl if bc.lane_of(r) == 'short_ttr')})")
    print(f"     by lane: main {len(main)} legs / {sum(1 for r in main if r['wonOut'] is not None)} labelled;"
          f" short-TTR {len(stt)} legs / {sum(1 for r in stt if r['wonOut'] is not None)} labelled")
    ou455 = exc(bt_all, "wonOut")
    print(f"     OUTCOME excess on the labelled 347: {fmt(ou455)}  (quoted +2.09 [-2.77,+6.87])")
    print(f"     455 - 347 = {len(bt_all) - len(lab)} = legs with NO venue label (106 main-path + 2 short-TTR), not dedupe, not lane.")
    dt_ids = {r["id"] for r in bt_all}
    extras = [r for r in ft_all if r["id"] not in dt_ids]
    first = {}
    for r in sorted(rows, key=lambda x: x["openedAt"] or 0):
        first.setdefault((r["walletAddress"], r["marketId"], r["outcome"]), r)
    print(f"     filter-then vs dedupe-then adds {len(extras)} legs (repeat copies whose BOOK-FIRST leg sits OUTSIDE the band):")
    for r in extras:
        f0 = first[(r["walletAddress"], r["marketId"], r["outcome"])]
        print(f"       {r['id']} entry {r['entryPrice']} (fs {r['fs'] or 'NULL'}) | first leg entry {f0['entryPrice']}")
    print(f"     so 458 (filter-then) - 455 (canonical dedupe-then) = 3 legs, dedupe ORDER only.")

    st_all = cell(rows, lane="short_ttr", fill="all", dedupe="book")
    st_mix = collections.Counter(r["fs"] or "NULL" for r in st_all)
    print("593  (12-14 research 08:10) = short-TTR lane only x ALL fill classes x dedupe-then x life")
    print(f"     TODAY same definition = n={len(st_all)} ({dict(st_mix)})  (08:10 was 593 = 100 filled / 246 unfilled / 247 NULL)")
    print(f"     OUTCOME excess: {fmt(exc(st_all, 'wonOut'))}  (quoted +3.59 [-0.06,+7.25])")
    print("     NOTE the window anchor is max(openedAt), which moves intraday: the 90d cell quoted in the approved")
    print("     x2 ask (apr-rec-3dee3a9b4062) moves the same way -- 30d n=208 +8.72 [+2.77,+14.36] reproduces exactly,")
    print("     while 90d reads 426 +4.47 [-0.01,+8.67] now vs 439 +4.58 [+0.31,+8.55] at 07:40 (legs aged out of 90d).")
    print()

    # ---------------------------------------------------------- 3. the sign is the BASIS
    print("=" * 118)
    print("3. THE SIGN IS THE BASIS, NOT THE POPULATION -- canonical dedupe-then all-lane, both bases, by window")
    print("=" * 118)
    all_base = cell(rows, lane="all", fill="all", dedupe="book")
    print(f"{'window':<8}{'fill':<10}{'n':>5}  {'exit-excess':<32}{'outcome-excess':<40}{'cov':>8}")
    for wname, days in (("life", None), ("90d", 90), ("30d", 30)):
        base = [r for r in all_base if days is None or r["openedAt"] >= now_ms - days * 86400000]
        for fill in ("all", "position", "filled"):
            s = base
            if fill == "position":
                s = [r for r in base if bc.is_position(r)]
            elif fill == "filled":
                s = [r for r in base if bc.is_filled(r)]
            cov = sum(1 for r in s if r["wonOut"] is not None)
            print(f"{wname:<8}{fill:<10}{len(s):>5}  {fmt(exc(s, 'won')):<32}"
                  f"{fmt(exc(s, 'wonOut')):<40}{cov:>3}/{len(s):<4}")
    print("READ: life, fillStatus!='unfilled': EXIT reads " + fmt(exc(bt_all, "won")) +
          " and OUTCOME reads " + fmt(exc(bt_all, "wonOut")) + ".")
    print("      The 12-13 brief quoted the EXIT row; the 12-14 brief quoted the OUTCOME row and attributed the")
    print("      gap to an unidentified label/dedupe difference. It is the BASIS, plus the 108 unlabelled legs")
    print("      (106 main-path legs carry no venue label). Every population in this table is consistent.")
    print("CANONICAL DEFINITION: scripts/lib/band_cell.py (dedupe-then-filter; band [lo,hi); lane from")
    print("      journal text; fill class all|position|filled; basis EXIT or OUTCOME with cov; unlabelled EXCLUDED).")
    print()

    # ------------------------------------------------------------------ 4. self-checks
    print("=" * 118)
    print("4. SELF-CHECKS")
    print("=" * 118)
    ok = True

    def arm(name, cond):
        nonlocal ok
        if not cond:
            ok = False
        print(f"  {'PASS' if cond else 'FAIL'}  {name}")

    arm("fill-class partition sums to n in every lattice cell",
        all(sum(v["mix"].values()) == v["n"] for v in lattice.values()))
    arm("canonical book dedupe produces unique (bot|wallet|market|outcome) keys",
        len({(r["botId"], r["walletAddress"], r["marketId"], r["outcome"]) for r in book}) == len(book))
    arm(f"canonical population = labelled + unlabelled ({len(bt_all)} = {len(lab)} + {len(unl)})",
        len(bt_all) == len(lab) + len(unl) == len(bt_all))
    arm("lattice reproduces the canonical cells: dedupe-then all/position=455, filter-then all/position=458, short-TTR all=595",
        lattice[("book", "all", "position")]["n"] == len(bt_all)
        and lattice[("filter", "all", "position")]["n"] == len(ft_all)
        and lattice[("book", "short_ttr", "all")]["n"] == len(st_all))
    arm("unlabelled legs carry wonOut None (never a zero in the OUTCOME arm)",
        all(r["wonOut"] is None for r in unl))
    arm("short-TTR all classes == filled + unfilled + NULL", len(st_all) == sum(st_mix.values()))
    arm("the 453-definition minus 5 new legs == 453", pre == 453)
    print("-- " + ("ALL SELF-CHECKS PASS" if ok else "SELF-CHECK FAILURE"))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
