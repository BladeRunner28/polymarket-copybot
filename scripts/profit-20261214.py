#!/usr/bin/env python3
"""
PROFIT REVIEW 2026-12-14 -- where the active lane's edge is, on the outcome basis.

WHY THIS EXISTS. On 2026-12-13 the brief retired the main-path questions and left one open:
98% of the OPEN book was STANDARD, yet the day's flow was 95% C-200 at $2-10 clips. Since
v76 (2026-12-12) the ONLY C-200 lane receiving flow is the SHORT-TTR lane (STANDARD is
never sent short-TTR copies: scripts/score-trades.ts:824), and since v77 (2026-12-13 07:06)
the clips are small. This script answers the standing allocation question for the lane that
is actually trading:

  A. FLOW: which lane/bot receives the book now vs holds the legacy open book.
  B. SHORT-TTR C-200 EDGE BY BAND, outcome basis: hit(outcome) - mean entry price.
     The identity is exact for a BUY: expected ROI = hit/p - 1, break-even hit rate = p.
     No cost basis needed; compares the signal's price to the venue's label.
  C. FILL SPLIT: filled vs never-filled legs of the same cell (fillability / selection).
  D. ROBUSTNESS of the 0.60-0.80 cell: ex-top-wallet, per-wallet, monthly halves, markets.
  E. SIZING: what clip each band actually books after v77 (band factor x lane factor).
  F. CONTRADICTIONS: reproduces the competing population definitions rather than picking one.

COST BASIS: PaperTrade.simulatedPositionSize = DOLLARS at risk (never x entryPrice).
LEVEL: one deduped bet = first leg per bot|wallet|market|outcome (same as profit-band-report).
CLOCK: windows by PaperTrade.openedAt relative to max(openedAt) in the table (stated in output).
CI: market-clustered bootstrap, 2,000 draws, fixed seeds per cell.

Read-only: opens prisma/dev.db with mode=ro. Writes nothing.
"""
import random
import re
import sqlite3
import sys
import time
from collections import defaultdict

DB = "prisma/dev.db"
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.001)]


def con_ro():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def dnorm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def band_label(lo, hi):
    return f"{lo:.1f}-{hi:.1f}"


def load_legs(c, bot):
    rows = c.execute(
        """SELECT p.id, p.marketId, p.walletAddress, p.outcome, p.entryPrice,
                  p.simulatedPositionSize AS cost, p.realizedPnl AS pnl,
                  p.openedAt, p.status, p.fillStatus AS fs,
                  j.ruleSetVersion AS rv, j.reasonsJson AS rj, j.risksJson AS rk
             FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
            WHERE p.isDemo = 0 AND p.status != 'open' AND p.realizedPnl IS NOT NULL
              AND p.botId = ?""",
        (bot,),
    ).fetchall()
    seen, out = set(), []
    for r in sorted(rows, key=lambda x: x["openedAt"]):
        k = (r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        out.append(dict(r))
    labels = {}
    for r in c.execute(
        "SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE finalOutcome IS NOT NULL"
    ):
        labels[r["paperTradeId"]] = r["finalOutcome"]
    for b in out:
        s = (b["rj"] or "") + (b["rk"] or "")
        b["lane"] = "short_ttr" if ("hort-TTR" in s or "short-ttr" in s) else "main"
        lab = labels.get(b["id"])
        b["labelled"] = lab is not None
        b["wonOut"] = (1 if dnorm(lab) == dnorm(b["outcome"]) else 0) if lab else None
        b["band"] = next(
            (band_label(lo, hi) for lo, hi in BANDS if lo <= b["entryPrice"] < hi), "?"
        )
    return out


def excess_ci(legs, draws=2000, seed=13):
    """Market-clustered bootstrap of (hit(outcome) - mean entry price), pp.
    Uses labelled legs only; returns (lo, hi, point, n, hit%, mean_px)."""
    L = [b for b in legs if b["wonOut"] is not None]
    if not L:
        return None
    by = defaultdict(list)
    for b in L:
        by[b["marketId"]].append(b)
    keys = list(by)
    rng = random.Random(seed)
    vals = []
    for _ in range(draws):
        h = p = n = 0.0
        for k in [keys[rng.randrange(len(keys))] for _ in range(len(keys))]:
            for b in by[k]:
                h += b["wonOut"]
                p += b["entryPrice"]
                n += 1
        vals.append(100.0 * (h - p) / n if n else 0.0)
    vals.sort()
    point = 100.0 * (
        sum(b["wonOut"] for b in L) / len(L) - sum(b["entryPrice"] for b in L) / len(L)
    )
    return (
        round(vals[int(0.025 * draws)], 2),
        round(vals[int(0.975 * draws)], 2),
        round(point, 2),
        len(L),
        round(100.0 * sum(b["wonOut"] for b in L) / len(L), 1),
        round(sum(b["entryPrice"] for b in L) / len(L), 3),
    )


def roi_ci(legs, draws=2000, seed=7):
    """Market-clustered bootstrap of notional-weighted ROI (cost = dollars at risk), %."""
    if not legs:
        return None
    by = defaultdict(list)
    for b in legs:
        by[b["marketId"]].append(b)
    keys = list(by)
    rng = random.Random(seed)
    vals = []
    for _ in range(draws):
        sp = sn = 0.0
        for k in [keys[rng.randrange(len(keys))] for _ in range(len(keys))]:
            for b in by[k]:
                sp += b["pnl"]
                sn += b["cost"]
        vals.append(100.0 * sp / sn if sn else 0.0)
    vals.sort()
    cost = sum(b["cost"] for b in legs)
    pnl = sum(b["pnl"] for b in legs)
    return (
        round(vals[int(0.025 * draws)], 2),
        round(vals[int(0.975 * draws)], 2),
        round(100.0 * pnl / cost, 2) if cost else 0.0,
        len(legs),
        round(cost, 2),
        round(pnl, 2),
    )


def fmt_ex(r):
    if not r:
        return "n/a"
    lo, hi, pt, n, hit, px = r
    return f"n={n:4d} hit={hit:5.1f}% px={px:.3f} excess={pt:+6.2f}pp CI[{lo:+6.2f},{hi:+6.2f}]"


def fmt_roi(r):
    if not r:
        return "n/a"
    lo, hi, pt, n, cost, pnl = r
    return f"n={n:4d} cost=${cost:8.2f} pnl=${pnl:8.2f} ROI={pt:+7.2f}% CI[{lo:+7.2f},{hi:+7.2f}]"


def main():
    c = con_ro()
    c200 = load_legs(c, "BANKROLL_200")
    std = load_legs(c, "STANDARD")
    now_open = int(time.time() * 1000)
    c200_now = max(b["openedAt"] for b in c200)
    std_now = max(b["openedAt"] for b in std)

    print("=" * 96)
    print("A. FLOW vs OPEN BOOK (live read)")
    print("=" * 96)
    op = c.execute(
        """SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost,
                  ROUND(SUM(unrealizedPnl),2) mtm
             FROM PaperTrade WHERE isDemo=0 AND status='open' GROUP BY botId"""
    ).fetchall()
    for r in op:
        print(f"OPEN  {r['botId']:<13} legs={r['n']:4d} cost=${r['cost']:9.2f} MTM=${r['mtm']:9.2f}")
    fl = c.execute(
        """SELECT botId, COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost
             FROM PaperTrade WHERE isDemo=0 AND openedAt > ?
            GROUP BY botId""",
        (now_open - 24 * 3600 * 1000,),
    ).fetchall()
    for r in fl:
        print(f"24h   {r['botId']:<13} legs={r['n']:4d} cost=${r['cost']:9.2f}")
    fl_rows = c.execute(
        """SELECT p.botId, p.simulatedPositionSize cost, j.reasonsJson rj, j.risksJson rk
             FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
            WHERE p.isDemo=0 AND p.openedAt > ?""",
        (now_open - 24 * 3600 * 1000,),
    ).fetchall()
    by_lane = defaultdict(lambda: [0, 0.0])
    for r in fl_rows:
        s = (r["rj"] or "") + (r["rk"] or "")
        ln = "short_ttr" if ("hort-TTR" in s or "short-ttr" in s) else "main"
        by_lane[(r["botId"], ln)][0] += 1
        by_lane[(r["botId"], ln)][1] += r["cost"]
    for (bot, ln), (n, cost) in sorted(by_lane.items()):
        print(f"24h   {bot:<13} {ln:<9} legs={n:3d} cost=${cost:8.2f}")
    dead = c.execute(
        """SELECT COUNT(*) n, ROUND(SUM(simulatedPositionSize),2) cost
             FROM PaperTrade WHERE isDemo=0 AND status='open' AND botId='STANDARD'
              AND currentPrice <= 0.03"""
    ).fetchone()
    print(f"STANDARD open marked <=0.03: {dead['n']} legs / ${dead['cost']}")
    print(f"STANDARD wallets all-time: {len({b['walletAddress'] for b in std})}")
    print(f"C-200 settled bets: {len(c200)} (short_ttr {sum(1 for b in c200 if b['lane']=='short_ttr')}, "
          f"main {sum(1 for b in c200 if b['lane']=='main')}); STANDARD settled bets: {len(std)}")

    print()
    print("=" * 96)
    print("B. ACTIVE LANE = C-200 short-TTR, outcome-basis excess by band (hit - mean entry price)")
    print(f"   clock = openedAt relative to max(openedAt) {time.strftime('%Y-%m-%d', time.gmtime(c200_now/1000))}")
    print("[basis OUTCOME: hit = share of legs whose OutcomeReview.finalOutcome matches the leg's "
          "outcome (venue label, NOT the realizedPnl sign); px = mean entryPrice; excess = hit - px "
          "in pp; CI = market-clustered bootstrap, 2,000 draws; population = deduped (wallet, "
          "market, outcome) isDemo=0 closed/resolved legs carrying a finalOutcome label "
          "(unlabelled excluded); clock = openedAt relative to max(openedAt); level = one deduped leg]")
    print("=" * 96)
    st = [b for b in c200 if b["lane"] == "short_ttr"]
    for wname, days in (("life", None), ("90d", 90), ("30d", 30)):
        print(f"-- {wname}")
        for lo, hi in BANDS:
            bl = band_label(lo, hi)
            s = [b for b in st if b["band"] == bl and
                 (days is None or b["openedAt"] >= c200_now - days * 86400000)]
            if s:
                print(f"  {bl}  {fmt_ex(excess_ci(s))}")

    print()
    print("-- main-path C-200 (for contrast; outcome labels sparse here)")
    mn = [b for b in c200 if b["lane"] == "main"]
    for lo, hi in BANDS:
        bl = band_label(lo, hi)
        s = [b for b in mn if b["band"] == bl]
        if s:
            r = excess_ci(s)
            if r:
                print(f"  {bl}  {fmt_ex(r)}  (label cov {sum(1 for b in s if b['labelled'])}/{len(s)})")

    print()
    print("=" * 96)
    print("C. THE 0.60-0.80 SHORT-TTR CELL -- fills, robustness, months")
    print("=" * 96)
    cell = [b for b in st if 0.6 <= b["entryPrice"] < 0.8]
    for wname, days in (("life", None), ("90d", 90), ("30d", 30)):
        s = [b for b in cell if days is None or b["openedAt"] >= c200_now - days * 86400000]
        print(f"[{wname}] ALL   outcome: {fmt_ex(excess_ci(s))}")
        print(f"[{wname}] ALL   money  : {fmt_roi(roi_ci(s))}")
        f = [b for b in s if b["fs"] == "filled"]
        u = [b for b in s if b["fs"] == "unfilled"]
        if f:
            print(f"[{wname}] FILLED  outcome: {fmt_ex(excess_ci(f))}")
            print(f"[{wname}] FILLED  money  : {fmt_roi(roi_ci(f))}")
        if u:
            print(f"[{wname}] UNFILLED outcome (counterfactual): {fmt_ex(excess_ci(u))}")
        nl = [b for b in s if b["fs"] is None]
        if nl:
            print(f"[{wname}] NULL(never stamped) outcome: {fmt_ex(excess_ci(nl))}")
    print(f"markets in 30d cell: {len({b['marketId'] for b in cell if b['openedAt'] >= c200_now-30*86400000})}"
          f" across {sum(1 for b in cell if b['openedAt'] >= c200_now-30*86400000)} bets")
    s30 = [b for b in cell if b["openedAt"] >= c200_now - 30 * 86400000]
    ex30 = excess_ci(s30)
    if ex30:
        be = ex30[4] / 100.0  # break-even entry price = hit rate
        print(f"breakeven entry price = hit rate {ex30[4]:.1f}c; paid {ex30[5]*100:.1f}c; "
              f"slippage headroom = {(be - ex30[5])*100:+.1f}c")

    wl = defaultdict(list)
    for b in s30:
        wl[b["walletAddress"]].append(b)
    print("-- 30d by wallet (n>=5)")
    for wa, lst in sorted(wl.items(), key=lambda kv: -len(kv[1])):
        if len(lst) >= 5:
            r = excess_ci(lst)
            m = roi_ci(lst)
            print(f"  {wa[:12]}  {fmt_ex(r)}  ROI={(m[2] if m else 0):+6.2f}%")
    ws = sorted(wl.items(), key=lambda kv: -sum(x["cost"] for x in kv[1]))
    print("-- 30d ex-top-wallet excess")
    for k in (1, 2):
        keep = [b for wa, lst in ws[k:] for b in lst]
        if keep:
            print(f"  ex-top-{k}: {fmt_ex(excess_ci(keep))}")
    print("-- 30d by month of entry")
    for m in ("2026-11", "2026-12"):
        s = [b for b in s30 if time.strftime("%Y-%m", time.gmtime(b["openedAt"] / 1000)) == m]
        if s:
            print(f"  {m}: {fmt_ex(excess_ci(s))} | money {fmt_roi(roi_ci(s))}")

    print()
    print("=" * 96)
    print("E. SIZING POST-v77 (what each short-TTR band actually books)")
    print("=" * 96)
    for lo, hi in BANDS:
        bl = band_label(lo, hi)
        s = [b for b in st if b["band"] == bl and b["openedAt"] >= c200_now - 30 * 86400000]
        if s:
            print(f"  {bl}  n={len(s):4d}  mean_clip=${sum(b['cost'] for b in s)/len(s):5.2f}  "
                  f"notional=${sum(b['cost'] for b in s):8.2f}")
    post = [b for b in st if (b["rv"] or 0) >= 77]
    print(f"  post-v77 short-TTR settled bets: {len(post)}, mean clip "
          f"${sum(b['cost'] for b in post)/max(1,len(post)):.2f}")

    print()
    print("=" * 96)
    print("F. CONTRADICTIONS — competing populations printed side by side")
    print("=" * 96)
    # 2026-12-13 book-clock definition: fillStatus != 'unfilled', C-200, 0.6-0.8, life
    no_unf = [b for b in cell if b["fs"] != "unfilled"]
    print(f"0.60-0.80 C-200 life, fs!='unfilled' (12-13 book-clock def): {fmt_ex(excess_ci(no_unf))}")
    unf = [b for b in cell if b["fs"] == "unfilled"]
    print(f"0.60-0.80 C-200 life, fs=='unfilled' (excluded there):        {fmt_ex(excess_ci(unf))}")
    # STANDARD <0.20 excess (12-12 quoted +7.20pp [+0.31,+15.10] n=143)
    stdcheap = [b for b in std if b["entryPrice"] < 0.2]
    print(f"STANDARD <0.20 life: {fmt_ex(excess_ci(stdcheap))}")
    print(f"STANDARD <0.20 90d : {fmt_ex(excess_ci([b for b in stdcheap if b['openedAt'] >= std_now-90*86400000]))}")
    print(f"STANDARD <0.20 30d : {fmt_ex(excess_ci([b for b in stdcheap if b['openedAt'] >= std_now-30*86400000]))}")

    print()
    print("=" * 96)
    print("G. STANDARD per-bet money basis by band (for the record)")
    print("=" * 96)
    for wname, days in (("life", None), ("90d", 90), ("30d", 30)):
        print(f"-- {wname}")
        for lo, hi in BANDS:
            bl = band_label(lo, hi)
            s = [b for b in std if b["band"] == bl and
                 (days is None or b["openedAt"] >= std_now - days * 86400000)]
            if s:
                print(f"  {bl}  {fmt_roi(roi_ci(s))}")
    stdcheap = [b for b in std if b["entryPrice"] < 0.2]
    ex5 = sorted(stdcheap, key=lambda b: -b["pnl"])[5:]
    print(f"  STANDARD <0.20 ex-top-5 money: {fmt_roi(roi_ci(ex5))}")

    print()
    print("-- main-path C-200 FILLED money basis, 30d (contrast)")
    mp30 = [b for b in mn if b["fs"] == "filled" and b["openedAt"] >= c200_now - 30 * 86400000]
    for lo, hi in BANDS:
        bl = band_label(lo, hi)
        s = [b for b in mp30 if b["band"] == bl]
        if s:
            print(f"  {bl}  {fmt_roi(roi_ci(s))}")

    print()
    print("=" * 96)
    print("SELF-CHECKS")
    print("=" * 96)
    ok = True
    # 1) cell partitions into filled + unfilled + NULL, and labels cover all of them
    parts = sum(1 for b in cell if b["fs"] in ("filled", "unfilled", None))
    unlab = sum(1 for b in cell if not b["labelled"])
    print(f"  cell partition filled/unfilled/NULL: {parts} == {len(cell)} and unlabelled={unlab} -> "
          f"{'PASS' if parts == len(cell) and unlab == 0 else 'FAIL'}")
    ok &= parts == len(cell) and unlab == 0
    # 2) short+main partition equals all bets
    print(f"  lanes partition: {len(st)+len(mn)} == {len(c200)} -> "
          f"{'PASS' if len(st)+len(mn)==len(c200) else 'FAIL'}")
    ok &= len(st) + len(mn) == len(c200)
    # 3) dedupe key unique
    keys = [(b["walletAddress"], b["marketId"], b["outcome"]) for b in std]
    print(f"  STANDARD dedupe unique: {len(set(keys))} == {len(keys)} -> "
          f"{'PASS' if len(set(keys))==len(keys) else 'FAIL'}")
    ok &= len(set(keys)) == len(keys)
    # 4) filled+unfilled cost equals all cost in 30d cell (within a cent)
    s30f = [b for b in s30 if b["fs"] == "filled"]
    s30u = [b for b in s30 if b["fs"] != "filled"]
    diff = abs(sum(b["cost"] for b in s30) - sum(b["cost"] for b in s30f) - sum(b["cost"] for b in s30u))
    print(f"  30d cell cost fills+unfilled vs all: diff=${diff:.2f} -> {'PASS' if diff<0.01 else 'FAIL'}")
    ok &= diff < 0.01
    if not ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
