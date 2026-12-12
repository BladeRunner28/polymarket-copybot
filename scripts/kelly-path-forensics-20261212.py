#!/usr/bin/env python3
"""C-200 Kelly main-path forensics — 2026-12-12. READ-ONLY (SQLite mode=ro).

Reproduces the headline in drafts/profit-recs-20261209.md §18 EXACTLY
(25 filled legs, 4 wins, -$758.52 on $959) and then prints the decomposition,
the halt counterfactual, and the four candidate admission filters.

Population (identical to profit-fill-selection-20261209.py, so the numbers are
comparable rather than re-invented):
  PaperTrade botId='BANKROLL_200', isDemo=0, status IN ('closed','resolved'),
  realizedPnl IS NOT NULL, openedAt < CUTOFF
  dedupe    = first leg per (botId, walletAddress, marketId, outcome)
  lane      = DecisionJournal.reasonsJson contains "Short-TTR lane" -> short_ttr, else main
  modern    = DecisionJournal.priceAtDecision IS NOT NULL
  won       = OutcomeReview.finalOutcome (last review wins)   [outcome-basis; reported, not used for booked ROI]
  ttr       = MarketSnapshot.timeToResolution on the snapshot at-or-before openedAt
  risk      = PaperTrade.simulatedPositionSize (DOLLARS AT RISK)

Nothing is written: no RuleSet row, no PnL mutation, no apply-v*.
"""
import math
import re
import sqlite3

DB = "/Users/xsnyde2/polymarket-copybot/prisma/dev.db"
CUT_1209 = 1796796000000   # 2026-12-09 07:40 CST — the 12-09 read's cutoff
CUT_1212 = 1797156000000   # 2026-12-12 11:20 CST
con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.row_factory = sqlite3.Row


def load(cutoff):
    rows = con.execute("""
      SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome,
             p.entryPrice, p.simulatedPositionSize AS cost, p.realizedPnl AS pnl,
             p.fillStatus, p.openedAt,
             j.reasonsJson, j.priceAtDecision, j.copyScore
      FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
      WHERE p.isDemo = 0 AND p.status IN ('closed','resolved')
        AND p.realizedPnl IS NOT NULL AND p.openedAt < ?
      ORDER BY p.openedAt""", (cutoff,)).fetchall()
    seen, out = set(), []
    for r in rows:
        k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        d = dict(r)
        d["lane"] = "short_ttr" if "Short-TTR lane" in (d["reasonsJson"] or "") else "main"
        out.append(d)
    return out


def settle(rows):
    ids = [x["id"] for x in rows]
    lab = {}
    for i in range(0, len(ids), 400):
        ch = ids[i:i + 400]
        for pid, fin in con.execute(
                "SELECT paperTradeId, finalOutcome FROM OutcomeReview WHERE paperTradeId IN (%s)"
                " ORDER BY createdAt" % ",".join("?" * len(ch)), ch):
            if pid and fin:
                lab[pid] = fin
    for x in rows:
        x["won"] = None
        if lab.get(x["id"]) and x["outcome"]:
            x["won"] = 1 if re.sub(r"[^A-Za-z0-9]", "", lab[x["id"]]).upper() == \
                re.sub(r"[^A-Za-z0-9]", "", x["outcome"]).upper() else 0
        r = con.execute(
            "SELECT timeToResolution t FROM MarketSnapshot WHERE marketId=? "
            "AND timeToResolution IS NOT NULL AND collectedAt<=? "
            "ORDER BY collectedAt DESC LIMIT 1", (x["marketId"], x["openedAt"])).fetchone()
        x["ttr"] = r["t"] if r else None
    return rows


def hist_depth(rows, allrows):
    by = {}
    for y in allrows:
        if y["botId"] == "BANKROLL_200" and (y["fillStatus"] or "") == "filled":
            by.setdefault(y["walletAddress"], []).append(y)
    for x in rows:
        prior = [y for y in by.get(x["walletAddress"], []) if y["openedAt"] < x["openedAt"]]
        x["hist_n"] = len(prior)
    return rows


def ci_roi(ls, iters=4000, seed=20261212):
    """Market-clustered bootstrap CI on ROI (sum pnl / sum cost), resampling markets."""
    import random
    rng = random.Random(seed)
    cl = {}
    for x in ls:
        cl.setdefault(x["marketId"], []).append(x)
    ks = list(cl)
    out = []
    for _ in range(iters):
        f = [y for k in (rng.choice(ks) for _ in ks) for y in cl[k]]
        c = sum(y["cost"] for y in f)
        if c:
            out.append(100 * sum(y["pnl"] for y in f) / c)
    out.sort()
    return out[int(0.025 * iters)], out[int(0.975 * iters)], len(ks)


def S(ls):
    n = len(ls)
    cost = sum(x["cost"] or 0 for x in ls)
    pnl = sum(x["pnl"] or 0 for x in ls)
    w = sum(1 for x in ls if (x["pnl"] or 0) > 0)
    return n, w, cost, pnl, (100 * pnl / cost if cost else 0.0)


def L(lbl, ls, width=32):
    n, w, cost, pnl, roi = S(ls)
    return (f"{lbl:<{width}} n={n:>3} W={w:>2} ({100*w/n if n else 0:>5.1f}%) "
            f"risk=${cost:>8.2f} pnl=${pnl:>+9.2f} ROI={roi:>+7.1f}%")


def filt(lbl, pred, pop):
    b = [x for x in pop if pred(x)]
    k = [x for x in pop if not pred(x)]
    bl = -sum(x["pnl"] for x in b if x["pnl"] < 0)
    bg = sum(x["pnl"] for x in b if x["pnl"] > 0)
    n, w, cost, pnl, roi = S(k)
    ratio = f"{bl/bg:6.2f}" if bg else "   inf"
    return (f"{lbl:<34} blocked n={len(b):>2}  loss_blocked=${bl:>8.2f}  "
            f"gain_blocked=${bg:>7.2f}  loss/gain={ratio}   kept: n={n:>2} W={w} "
            f"pnl=${pnl:>+8.2f} ROI={roi:>+6.1f}%")


for tag, cut in (("2026-12-09 07:40 (headline cutoff)", CUT_1209),
                 ("2026-12-12 11:20 (today)", CUT_1212)):
    rows = settle(load(cut))
    modern = [x for x in rows if x["priceAtDecision"]]
    c200 = [x for x in modern if x["botId"] == "BANKROLL_200" and (x["fillStatus"] or "") == "filled"]
    main = [x for x in c200 if x["lane"] == "main"]
    lane = [x for x in c200 if x["lane"] == "short_ttr"]
    hist_depth(main, rows)
    hist_depth(lane, rows)

    print("=" * 104)
    print(f"POPULATION AS OF {tag}")
    print("=" * 104)
    print("  " + L("Kelly MAIN path (filled)", main))
    print("  " + L("short-TTR lane (filled)", lane))
    print("  " + L("whole C-200 filled modern", c200))
    print(f"    headline target: n=25, 4 wins, -758.52 on 959 -> "
          f"{'MATCH' if len(main)==25 and abs(S(main)[3]+758.52)<0.01 else 'n/a for this cutoff'}")
    for lbl, ss in (("main", main), ("main px<0.20", [x for x in main if x["entryPrice"] < 0.20]),
                    ("main px>=0.20", [x for x in main if x["entryPrice"] >= 0.20]),
                    ("lane", lane)):
        if ss:
            lo, hi, k = ci_roi(ss)
            print(f"    booked ROI CI (market-clustered, 4000 draws) {lbl:<14} "
                  f"[{lo:+.1f}%, {hi:+.1f}%]  clusters={k}")

    if cut == CUT_1212:
        print()
        print("  HALT COUNTERFACTUAL — kellyEnabled 1->0 applied at the 12-09 read")
        blocked = [x for x in main if x["openedAt"] >= CUT_1209]
        print("  " + L("legs the halt would have blocked", blocked))
        print(f"    booked now ${S(main)[3]:+.2f} -> with halt ${S(main)[3]-S(blocked)[3]:+.2f}"
              f"   (halt saves ${-S(blocked)[3]:+.2f})")
        for x in sorted(blocked, key=lambda y: y["pnl"]):
            print(f"      {x['marketId'][:34]:34} px={x['entryPrice']:.3f} "
                  f"clip=${x['cost']:>6.2f} pnl=${x['pnl']:>+7.2f} "
                  f"ttr={x['ttr'] if x['ttr'] is None else round(x['ttr'],1)}h")
        print()

    print("  BY PRICE BAND")
    for lbl, lo, hi in (("<0.20", 0, .2), ("0.20-0.40", .2, .4), (">=0.40", .4, 2)):
        ss = [x for x in main if lo <= x["entryPrice"] < hi]
        if ss:
            print("    " + L(lbl, ss))
    print("  BY CLIP")
    for c in sorted({round(x["cost"], 2) for x in main}, reverse=True):
        print("    " + L(f"${c:.2f}", [x for x in main if abs(x["cost"] - c) < .01]))
    print("  BY TTR")
    for lbl, lo, hi in (("<6h", 0, 6), ("6-24h", 6, 24), (">24h", 24, 1e9)):
        ss = [x for x in main if x["ttr"] is not None and lo <= x["ttr"] < hi]
        if ss:
            print("    " + L(lbl, ss))
    print("  BY COPIED WALLET")
    for w in sorted({x["walletAddress"] for x in main}):
        print("    " + L(w[:12], [x for x in main if x["walletAddress"] == w]))

    print()
    print("  CANDIDATE ADMISSION FILTERS (on the main-path population)")
    print("  " + filt("(i)   block entry price < 0.40", lambda x: x["entryPrice"] < 0.40, main))
    print("  " + filt("(ii)  block ttr <= 24h", lambda x: x["ttr"] is not None and x["ttr"] <= 24, main))
    for N in (1, 2, 3, 5):
        print("  " + filt(f"(iii) block wallet hist < {N}", lambda x, N=N: x["hist_n"] < N, main))
    print("  " + filt("(iv)  block entry price < 0.20", lambda x: x["entryPrice"] < 0.20, main))
    print()
    print("  COLLATERAL — the same blocks applied to the LANE (they are score-layer rules)")
    print("    " + L("lane px<0.40 (lost by (i))", [x for x in lane if x["entryPrice"] < 0.40]))
    print("    " + L("lane ttr<=24h (lost by (ii))", [x for x in lane if x["ttr"] is not None and x["ttr"] <= 24]))
    print("    " + L("lane px<0.20 (lost by (iv) if unscoped)", [x for x in lane if x["entryPrice"] < 0.20]))
    print()
    print("  (iv) is the only block that removes loss without removing a single winner, and it")
    print("  must be scoped to the Kelly main path: the LANE books the same <0.20 band at +ROI.")
    print()

print("Read-only. No RuleSet write, no PnL mutation.")
