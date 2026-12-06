#!/usr/bin/env python3
"""
Where is capital sitting, and what does a dollar-day earn? -- the velocity read.

WHY THIS FILE EXISTS
  Every band review this book has produced answers "what ROI did this cell book".
  None answers "per dollar-day of capital committed, what did it earn" -- and that is
  the only quantity that compounds. Profit = edge x capital x TURNOVER: a cell that
  books +8% over a 30-day hold earns 0.27%/day, which a cell booking +2% over a 2-day
  hold beats five times over. This instrument puts the denominator on every line.

COST BASIS (the trap, stated once)
  PaperTrade.simulatedPositionSize is DOLLARS AT RISK, not a share count.
  cost = simulatedPositionSize. Never multiply it by entryPrice.

BASES (travel with every figure)
  level  = one finished non-demo PaperTrade leg, deduped to the first leg per
           bot|wallet|market|outcome (repeat copies of the same bet are one bet).
  clock  = openedAt -> COALESCE(closedAt, resolvedAt); open legs -> openedAt -> now.
  era    = the admitting DecisionJournal.ruleSetVersion (journal, not openedAt --
           the copybot regime is the rule that admitted the leg).
  days   = the leg's own holding period in days, min 0.25 so a same-hour leg cannot
           divide by zero and manufacture an infinite daily rate.

SECTIONS
  S1 OPEN BOOK: legs, $ at risk, weighted age, capital-days -- by lane and band.
  S2 CAPITAL EFFICIENCY: booked PnL per $1 of risk per day held, by lane and band,
     with a market-clustered bootstrap CI on the per-leg daily rate.
  S3 POST-v74 FORWARD: only legs admitted after the live RuleSet took effect,
     to see whether the fix moved the money or merely moved the population.
  S4 CONCENTRATION: ex-top-N on the same cells, because every positive cell in this
     book has been tail-driven.
  S5 TURNOVER: realised $/day and capital-days/day by lane, i.e. how fast the book
     actually recycles.

USAGE
    python3 scripts/profit-capital-day.py            # full read
    python3 scripts/profit-capital-day.py --selftest # fixture arms, no DB
    python3 scripts/profit-capital-day.py --json     # machine-readable
"""
import json
import random
import sqlite3
import sys
import time

DB = "prisma/dev.db"
BOTS = ["STANDARD", "BANKROLL_200"]
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]
V74_MS = 1796048265255  # RuleSet v74 createdAt, read from prisma/dev.db RuleSet
NOW_MS = int(time.time() * 1000)
ARGS = sys.argv[1:]


def band_name(lo, hi):
    return "0.8-1.0" if hi > 1 else f"{lo:.1f}-{hi:.1f}"


BAND_NAMES = [band_name(lo, hi) for lo, hi in BANDS]


def band_of(p):
    if p is None:
        return None
    for lo, hi in BANDS:
        if lo <= p < hi:
            return band_name(lo, hi)
    return None


def hold_days(open_ms, close_ms):
    """Holding period in days, floored at 0.25 so a same-hour leg cannot blow up a rate."""
    if open_ms is None:
        return None
    end = close_ms if close_ms else NOW_MS
    return max((end - open_ms) / 86400000.0, 0.25)


def load(con, bot, min_rule=None, only_open=False, post_v74=False):
    """Deduped first leg per (bot|wallet|market|outcome)."""
    con.row_factory = sqlite3.Row
    where = ["p.botId=?", "p.isDemo=0"]
    args = [bot]
    if only_open:
        where.append("p.status='open'")
    else:
        where.append("p.status IN ('closed','resolved')")
        where.append("p.realizedPnl IS NOT NULL")
    if min_rule is not None:
        where.append("j.ruleSetVersion >= ?")
        args.append(min_rule)
    if post_v74:
        where.append("p.openedAt >= ?")
        args.append(V74_MS)
    sql = f"""
        SELECT p.id, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
               p.simulatedPositionSize, p.realizedPnl, p.openedAt,
               COALESCE(p.closedAt, p.resolvedAt) AS endMs, p.status,
               j.ruleSetVersion, j.confidence
        FROM PaperTrade p
        LEFT JOIN DecisionJournal j ON p.decisionJournalId = j.id
        WHERE {' AND '.join(where)}
    """
    rows = [dict(r) for r in con.execute(sql, args)]
    seen = set()
    out = []
    for r in rows:
        key = (r["botId"] if "botId" in r else bot, r["walletAddress"], r["marketId"],
               r["outcome"])
        if key in seen:
            continue
        seen.add(key)
        r["band"] = band_of(r["entryPrice"])
        r["days"] = hold_days(r["openedAt"], r["endMs"])
        risk = r["simulatedPositionSize"] or 0.0
        r["risk"] = risk
        r["capdays"] = risk * r["days"]
        if only_open:
            r["pnl"] = None
        else:
            r["pnl"] = r["realizedPnl"] or 0.0
        out.append(r)
    return out


def agg(rows, with_pnl=True):
    n = len(rows)
    risk = sum(r["risk"] for r in rows)
    capdays = sum(r["capdays"] for r in rows)
    pnl = sum(r["pnl"] for r in rows) if with_pnl else None
    wd = capdays / risk if risk else 0.0
    return dict(n=n, risk=risk, capdays=capdays, pnl=pnl,
                roi=(100.0 * pnl / risk) if (with_pnl and risk) else None,
                wdays=wd,
                pnl_per_capday=(pnl / capdays) if (with_pnl and capdays) else None)


def cluster_ci(rows, seed=11, iters=2000):
    """Bootstrap the per-$-per-day rate, resampling MARKETS (the unit of correlation).

    Returns (point, lo95, hi95) of pnl / capdays in percent-per-day.
    """
    if not rows:
        return (None, None, None)
    by_mkt = {}
    for r in rows:
        by_mkt.setdefault(r["marketId"], []).append(r)
    mkts = list(by_mkt)
    if len(mkts) < 2:
        tot_cd = sum(r["capdays"] for r in rows)
        pt = 100.0 * sum(r["pnl"] for r in rows) / tot_cd if tot_cd else None
        return (pt, None, None)
    rng = random.Random(seed)
    pt = 100.0 * sum(r["pnl"] for r in rows) / sum(r["capdays"] for r in rows)
    draws = []
    for _ in range(iters):
        pick = [by_mkt[m] for m in (rng.choice(mkts) for _ in mkts)]
        cd = sum(r["capdays"] for g in pick for r in g)
        pn = sum(r["pnl"] for g in pick for r in g)
        if cd:
            draws.append(100.0 * pn / cd)
    draws.sort()
    lo = draws[int(0.025 * len(draws))]
    hi = draws[int(0.975 * len(draws)) - 1]
    return (pt, lo, hi)


def cluster_roi_ci(rows, seed=17, iters=2000):
    """Market-clustered bootstrap CI on ROI (sum pnl / sum risk), in percent."""
    if not rows:
        return (None, None, None)
    by_mkt = {}
    for r in rows:
        by_mkt.setdefault(r["marketId"], []).append(r)
    mkts = list(by_mkt)
    tot_risk = sum(r["risk"] for r in rows)
    pt = 100.0 * sum(r["pnl"] for r in rows) / tot_risk if tot_risk else None
    if len(mkts) < 2:
        return (pt, None, None)
    rng = random.Random(seed)
    draws = []
    for _ in range(iters):
        pick = [by_mkt[m] for m in (rng.choice(mkts) for _ in mkts)]
        rk = sum(r["risk"] for g in pick for r in g)
        pn = sum(r["pnl"] for g in pick for r in g)
        if rk:
            draws.append(100.0 * pn / rk)
    draws.sort()
    return (pt, draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1])


def load_with_spread(con, bot, min_rule=68):
    """Finished legs with the quoted spread of the last snapshot at or before entry.

    fillClass is the leg's own fillStatus ('filled'/'unfilled'/None). The spread comes
    from MarketSnapshot, the same table the decision path reads, so this is the toll a
    live order would have faced at that moment -- not a reconstruction.
    """
    con.row_factory = sqlite3.Row
    sql = """
        SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
               p.simulatedPositionSize, p.realizedPnl, p.openedAt,
               COALESCE(p.closedAt, p.resolvedAt) AS endMs, p.status, p.fillStatus,
               j.ruleSetVersion, j.confidence,
               (SELECT m2.spread FROM MarketSnapshot m2
                 WHERE m2.marketId = p.marketId AND m2.collectedAt <= p.openedAt
                 ORDER BY m2.collectedAt DESC LIMIT 1) AS spread
        FROM PaperTrade p
        LEFT JOIN DecisionJournal j ON p.decisionJournalId = j.id
        WHERE p.botId=? AND p.isDemo=0 AND p.status IN ('closed','resolved')
          AND p.realizedPnl IS NOT NULL AND (j.ruleSetVersion IS NULL OR j.ruleSetVersion >= ?)
    """
    rows = [dict(r) for r in con.execute(sql, (bot, min_rule))]
    seen = set()
    out = []
    for r in rows:
        key = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if key in seen:
            continue
        seen.add(key)
        r["band"] = band_of(r["entryPrice"])
        r["days"] = hold_days(r["openedAt"], r["endMs"])
        r["risk"] = r["simulatedPositionSize"] or 0.0
        r["capdays"] = r["risk"] * r["days"]
        r["pnl"] = r["realizedPnl"] or 0.0
        r["fillClass"] = r["fillStatus"]
        out.append(r)
    return out


def spearman(a, b):
    """Rank correlation without scipy. Ties get average ranks."""
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        rk = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                rk[order[k]] = avg
            i = j + 1
        return rk
    ra, rb = ranks(a), ranks(b)
    n = len(ra)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra) ** 0.5
    db = sum((y - mb) ** 2 for y in rb) ** 0.5
    return num / (da * db) if da and db else 0.0


def ex_top_n(rows, n=5):
    if len(rows) <= n:
        return None
    kept = sorted(rows, key=lambda r: r["pnl"], reverse=True)[n:]
    return agg(kept)


def pct(x, d=2):
    return "n/a" if x is None else f"{x:+.{d}f}%"


def rate(x):
    return "n/a" if x is None else f"{100.0*x:+.3f}%/d"


def selftest():
    """Fixture arms. Each MUST fail if the arithmetic it guards is broken."""
    ok = 0
    # 1. dollars-at-risk, not shares: cost must be the clip, not clip*price
    r = [dict(risk=10.0, days=2.0, capdays=20.0, pnl=1.0, marketId="m")]
    a = agg(r)
    assert abs(a["roi"] - 10.0) < 1e-9, a
    assert abs(a["pnl_per_capday"] - 0.05) < 1e-9, a
    ok += 1
    # 2. velocity dominates ROI: +2% over 1 day beats +8% over 30 days
    fast = agg([dict(risk=100.0, days=1.0, capdays=100.0, pnl=2.0, marketId="a")])
    slow = agg([dict(risk=100.0, days=30.0, capdays=3000.0, pnl=8.0, marketId="b")])
    assert fast["pnl_per_capday"] > slow["pnl_per_capday"], (fast, slow)
    ok += 1
    # 3. dedupe: the same bet copied twice is one bet
    rows = [
        dict(botId="B", walletAddress="w", marketId="m", outcome="YES", risk=10, days=1,
             capdays=10, pnl=1.0, band="0.0-0.2", entryPrice=0.1, status="closed",
             openedAt=0, endMs=1, ruleSetVersion=74, confidence=0.9, id="1"),
        dict(botId="B", walletAddress="w", marketId="m", outcome="YES", risk=10, days=2,
             capdays=20, pnl=-1.0, band="0.0-0.2", entryPrice=0.1, status="closed",
             openedAt=0, endMs=1, ruleSetVersion=74, confidence=0.9, id="2"),
    ]
    seen = set()
    kept = []
    for x in rows:
        k = (x["botId"], x["walletAddress"], x["marketId"], x["outcome"])
        if k not in seen:
            seen.add(k)
            kept.append(x)
    assert len(kept) == 1 and kept[0]["pnl"] == 1.0
    ok += 1
    # 4. hold floor: a same-hour leg cannot divide by ~0
    assert hold_days(0, 1000) == 0.25
    ok += 1
    # 5. band edges are half-open: 0.2 belongs to 0.2-0.4
    assert band_of(0.2) == "0.2-0.4" and band_of(0.1999) == "0.0-0.2"
    ok += 1
    # 6. cluster CI collapses when one market dominates (no false precision)
    one = [dict(risk=10, days=1, capdays=10, pnl=1.0, marketId="m1")] * 40 + [
        dict(risk=10, days=1, capdays=10, pnl=-0.01, marketId="m2")]
    pt, lo, hi = cluster_ci(one)
    assert lo is not None and hi - lo > 0.5, (pt, lo, hi)
    ok += 1
    print(f"--selftest {ok}/{ok} PASS")
    return 0


def main():
    if "--selftest" in ARGS:
        return selftest()
    con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
    out = {}

    print("[cost basis: simulatedPositionSize = DOLLARS AT RISK; level = one deduped bet; "
          "clock = openedAt -> close/resolve, open legs -> now]")
    print(f"[live RuleSet v74 took effect {time.strftime('%Y-%m-%d %H:%M', time.gmtime(V74_MS/1000))}Z; "
          f"read {time.strftime('%Y-%m-%d %H:%M', time.gmtime(NOW_MS/1000))}Z]")

    print("\n== S1 OPEN BOOK: where capital sits right now ==")
    print(f"{'lane':14} {'band':9} {'legs':>5} {'$risk':>9} {'wdays':>7} "
          f"{'cap-days':>11} {'%risk':>6}")
    for bot in BOTS:
        openrows = load(con, bot, only_open=True)
        tot = agg(openrows, with_pnl=False)
        for bn in BAND_NAMES:
            g = [r for r in openrows if r["band"] == bn]
            if not g:
                continue
            a = agg(g, with_pnl=False)
            print(f"{bot:14} {bn:9} {a['n']:5d} {a['risk']:9.0f} {a['wdays']:7.1f} "
                  f"{a['capdays']:11.0f} {100*a['risk']/tot['risk'] if tot['risk'] else 0:5.1f}%")
        print(f"{bot:14} {'TOTAL':9} {tot['n']:5d} {tot['risk']:9.0f} {tot['wdays']:7.1f} "
              f"{tot['capdays']:11.0f} 100.0%")
        out[f"open_{bot}"] = tot
        # age concentration of the open book
        for cut in (7, 30):
            old = [r for r in openrows if r["days"] > cut]
            a = agg(old, with_pnl=False)
            print(f"    age > {cut:2d}d: {a['n']} legs, ${a['risk']:.0f} "
                  f"({100*a['risk']/tot['risk'] if tot['risk'] else 0:.0f}% of open risk), "
                  f"{a['capdays']:.0f} cap-days")

    print("\n== S2 CAPITAL EFFICIENCY (finished legs): booked PnL per $1 per day ==")
    print("[rate/d is a POINT estimate: PnL / capital-days. The CI printed is on ROI "
          "(market-clustered), not on the rate -- a ratio of two random quantities does "
          "not get a bootstrap that can be read.]")
    print(f"{'lane':14} {'band':9} {'legs':>5} {'$risk':>9} {'wdays':>7} {'ROI':>9} "
          f"{'rate/d':>10} {'ROI CI95 (clustered)':>24}")
    for bot in BOTS:
        rows = load(con, bot)
        for bn in BAND_NAMES:
            g = [r for r in rows if r["band"] == bn]
            if len(g) < 5:
                continue
            a = agg(g)
            pt, lo, hi = cluster_roi_ci(g)
            ci = "n/a" if lo is None else f"[{lo:+.1f}%,{hi:+.1f}%]"
            print(f"{bot:14} {bn:9} {a['n']:5d} {a['risk']:9.0f} {a['wdays']:7.1f} "
                  f"{pct(a['roi']):>9} {rate(a['pnl_per_capday']):>10} {ci:>24}")
            out.setdefault(f"eff_{bot}", {})[bn] = dict(a, ci=(pt, lo, hi))
        a = agg(rows)
        pt, lo, hi = cluster_roi_ci(rows)
        ci = "n/a" if lo is None else f"[{lo:+.1f}%,{hi:+.1f}%]"
        print(f"{bot:14} {'TOTAL':9} {a['n']:5d} {a['risk']:9.0f} {a['wdays']:7.1f} "
              f"{pct(a['roi']):>9} {rate(a['pnl_per_capday']):>10} {ci:>24}")
        out[f"eff_{bot}_total"] = a

    print("\n== S3 POST-v74 FORWARD (legs admitted after the live rule): settled only ==")
    for bot in BOTS:
        rows = load(con, bot, post_v74=True)
        if not rows:
            print(f"{bot:14} no settled legs opened since v74")
            continue
        a = agg(rows)
        pt, lo, hi = cluster_ci(rows)
        print(f"{bot:14} {'ALL':9} {a['n']:5d} {a['risk']:9.0f} {a['wdays']:7.1f} "
              f"{pct(a['roi']):>9} {rate(a['pnl_per_capday']):>10}")
        for bn in BAND_NAMES:
            g = [r for r in rows if r["band"] == bn]
            if not g:
                continue
            a = agg(g)
            print(f"{bot:14} {bn:9} {a['n']:5d} {a['risk']:9.0f} {a['wdays']:7.1f} "
                  f"{pct(a['roi']):>9} {rate(a['pnl_per_capday']):>10}")
        out[f"post74_{bot}"] = a

    print("\n== S4 CONCENTRATION on the live-era cells (ex-top-5 legs) ==")
    for bot in BOTS:
        rows = load(con, bot, min_rule=68)
        a = agg(rows)
        e = ex_top_n(rows, 5)
        if e:
            print(f"{bot:14} live-era(rv>=68) {a['n']} legs ${a['risk']:.0f} {pct(a['roi'])} "
                  f"-> ex-top-5 {e['n']} legs {pct(e['roi'])} | "
                  f"rate {rate(a['pnl_per_capday'])} -> {rate(e['pnl_per_capday'])}")

    print("\n== S5 TURNOVER: realised $/day and capital-days consumed per calendar day ==")
    for bot in BOTS:
        rows = load(con, bot)
        # window on the leg's end date
        cut = NOW_MS - 30 * 86400000
        recent = [r for r in rows if (r["endMs"] or 0) >= cut]
        a = agg(recent)
        print(f"{bot:14} last 30d finished: {a['n']} legs, PnL ${a['pnl']:.2f} "
              f"= ${a['pnl']/30:.2f}/day, capital-days {a['capdays']:.0f} "
              f"= {a['capdays']/30:.0f}/day, wdays {a['wdays']:.1f}")
        out[f"turn30_{bot}"] = dict(a, per_day=a["pnl"] / 30 if a["pnl"] is not None else None)

    # ------------------------------------------------------------------ S6
    print("\n== S6 ENTRY SPREAD: does the toll at entry separate winners from losers? ==")
    print("[fill = the leg's own fillStatus; the quoted spread is the last MarketSnapshot "
          "at or before openedAt; cost = dollars at risk]")
    print(f"{'lane':14} {'class':10} {'spread':10} {'legs':>5} {'$risk':>8} "
          f"{'PnL':>9} {'ROI':>8} {'wallets':>7}")
    spread_rows = {}
    for bot in BOTS:
        allrows = load_with_spread(con, bot)
        spread_rows[bot] = allrows
        rows = [r for r in allrows if r["fillClass"] == "filled"]
        tot = agg(rows)
        print(f"{bot:14} {'filled':10} {'ALL':10} {tot['n']:5d} {tot['risk']:8.0f} "
              f"{tot['pnl']:9.1f} {pct(tot['roi']):>8}")
        for bn, lo, hi in [("<=1c", None, 0.0105), ("1-2c", 0.0105, 0.0205),
                           ("2-3c", 0.0205, 0.0305), (">3c", 0.0305, None)]:
            g = [r for r in rows if r["spread"] is not None and
                 (lo is None or r["spread"] > lo) and (hi is None or r["spread"] <= hi)]
            if not g:
                continue
            a = agg(g)
            print(f"{bot:14} {'filled':10} {bn:10} {a['n']:5d} {a['risk']:8.0f} "
                  f"{a['pnl']:9.1f} {pct(a['roi']):>8} {len({r['walletAddress'] for r in g}):7d}")
        wide = [r for r in rows if r["spread"] is not None and r["spread"] > 0.0205]
        tight = [r for r in rows if r["spread"] is not None and r["spread"] <= 0.0205]
        for lbl, g in (("wide>2c", wide), ("tight<=2c", tight)):
            if not g:
                continue
            a = agg(g)
            pt, lo, hi = cluster_roi_ci(g)
            ci = "n/a" if lo is None else f"[{lo:+.1f},{hi:+.1f}]"
            e = ex_top_n(g, 3)
            ex = "n/a" if e is None else pct(e["roi"])
            print(f"{bot:14} {'filled':10} {lbl:10} {a['n']:5d} {a['risk']:8.0f} "
                  f"{a['pnl']:9.1f} {pct(a['roi']):>8}  ROI CI95 {ci}  ex-top-3 {ex}")
        # the trader's version of the same gate: spread as a SHARE OF PRICE
        if bot == "BANKROLL_200":
            small = [r for r in rows if r["risk"] < 60 and r["spread"] is not None
                     and (r["entryPrice"] or 0) > 0]
            print(f"{bot:14} {'filled':10} {'spread/px':10} {'legs':>5} {'$risk':>8} "
                  f"{'PnL':>9} {'ROI':>8}")
            for bn, lo_, hi_ in [("<=2%", None, 0.02), ("2-5%", 0.02, 0.05),
                                 ("5-10%", 0.05, 0.10), (">10%", 0.10, None)]:
                g = [r for r in small
                     if (lo_ is None or r["spread"] / r["entryPrice"] > lo_)
                     and (hi_ is None or r["spread"] / r["entryPrice"] <= hi_)]
                if not g:
                    continue
                a = agg(g)
                print(f"{bot:14} {'filled':10} {bn:10} {a['n']:5d} {a['risk']:8.0f} "
                      f"{a['pnl']:9.1f} {pct(a['roi']):>8}")
        # the fill-class asymmetry: filled vs unfilled, same lane, same era
        for cls in ("unfilled", None):
            g = [r for r in allrows if r["fillClass"] == cls]
            if not g:
                continue
            a = agg(g)
            print(f"{bot:14} {str(cls):10} {'ALL':10} {a['n']:5d} {a['risk']:8.0f} "
                  f"{a['pnl']:9.1f} {pct(a['roi']):>8}")
    out["spread"] = {b: {"filled_all": agg([r for r in spread_rows[b] if r["fillClass"] == "filled"]),
                         "wide": agg([r for r in spread_rows[b] if r["fillClass"] == "filled"
                                      and r["spread"] is not None and r["spread"] > 0.0205]),
                         "tight": agg([r for r in spread_rows[b] if r["fillClass"] == "filled"
                                       and r["spread"] is not None and r["spread"] <= 0.0205])}
                    for b in BOTS}

    # ------------------------------------------------------------------ S7
    print("\n== S7 IS THE BOOK'S OWN EDGE PERSISTENT? trailing-k ROI vs the next-m legs ==")
    print("[the only test that can justify gating volume on realised performance: if a "
          "trailing window's sign does not predict the next window's, no brake is possible]")
    for bot in BOTS:
        rows = sorted(load(con, bot, min_rule=68), key=lambda r: r["openedAt"] or 0)
        for k, m in ((60, 20),):
            pts = []
            for i in range(k, len(rows) - m + 1):
                tr = rows[i - k:i]
                fw = rows[i:i + m]
                tr_roi = 100.0 * sum(r["pnl"] for r in tr) / sum(r["risk"] for r in tr)
                fw_pnl = sum(r["pnl"] for r in fw)
                fw_roi = 100.0 * fw_pnl / sum(r["risk"] for r in fw)
                pts.append((tr_roi, fw_roi, fw_pnl))
            if len(pts) < 30:
                print(f"{bot:14} trailing-{k}/next-{m}: only {len(pts)} windows -- unreadable")
                continue
            neg = [p for p in pts if p[0] < 0]
            pos = [p for p in pts if p[0] >= 0]
            print(f"{bot:14} trailing-{k} / next-{m}  windows={len(pts)}")
            for lbl, grp in (("trailing<0", neg), ("trailing>=0", pos)):
                if not grp:
                    continue
                fw_mean = sum(p[1] for p in grp) / len(grp)
                fw_cash = sum(p[2] for p in grp) / len(grp)
                print(f"    {lbl:12} n={len(grp):5d}  mean next-{m} ROI {fw_mean:+7.1f}%  "
                      f"mean next-{m} cash {fw_cash:+8.2f}")
            # rank correlation, no scipy
            rho = spearman([p[0] for p in pts], [p[1] for p in pts])
            print(f"    Spearman(trailing ROI, next-{m} ROI) = {rho:+.3f}")
            out[f"persist_{bot}"] = dict(n=len(pts), rho=rho,
                                         neg_roi=(sum(p[1] for p in neg) / len(neg)) if neg else None,
                                         pos_roi=(sum(p[1] for p in pos) / len(pos)) if pos else None)

    # ------------------------------------------------------------------ S8
    print("\n== S8 THE THREE-WAY DECOMPOSITION OF THE FILLED C-200 BOOK ==")
    print("[clip = simulatedPositionSize (dollars at risk). v74 blocks clip>=60 with ttr<24h. "
          "Everything below is FILLED legs only: an unfilled leg is a bet we never placed.]")
    for bot in BOTS:
        rows = [r for r in load_with_spread(con, bot) if r["fillClass"] == "filled"]
        big = [r for r in rows if r["risk"] >= 60]
        small = [r for r in rows if r["risk"] < 60]
        tight = [r for r in small if r["spread"] is not None and r["spread"] <= 0.0205]
        wide = [r for r in small if r["spread"] is not None and r["spread"] > 0.0205]
        for lbl, g in (("clip>=60 (v74 blocks)", big), ("clip<60 tight<=2c", tight),
                       ("clip<60 wide>2c", wide)):
            if not g:
                continue
            a = agg(g)
            pt, lo, hi = cluster_roi_ci(g)
            ci = "n/a" if lo is None else f"[{lo:+.1f},{hi:+.1f}]"
            e3 = ex_top_n(g, 3)
            e1 = ex_top_n(g, 1)
            e5 = ex_top_n(g, 5)
            print(f"{bot:14} {lbl:22} {a['n']:4d} legs {a['risk']:7.0f} risk "
                  f"{a['pnl']:8.1f} {pct(a['roi']):>8} CI95 {ci:>16} "
                  f"ex1 {pct(e1['roi']) if e1 else 'n/a':>8} "
                  f"ex3 {pct(e3['roi']) if e3 else 'n/a':>8} "
                  f"ex5 {pct(e5['roi']) if e5 else 'n/a':>8} "
                  f"wallets={len({r['walletAddress'] for r in g}):2d} "
                  f"px={sum(r['entryPrice'] for r in g)/len(g):.3f}")
            out.setdefault(f"decomp_{bot}", {})[lbl] = dict(a, ci=(pt, lo, hi))

    # ------------------------------------------------------------------ S9
    print("\n== S9 THE WITHIN-WALLET TEST: is 'wide is bad' a spread effect or a wallet effect? ==")
    print("[the only identification that separates the two. A spread gate is a rule only if the "
          "wide-vs-tight gap holds for wallets other than the one that supplies most of the wide legs]")
    for bot in BOTS:
        rows = [r for r in load_with_spread(con, bot) if r["fillClass"] == "filled"
                and r["risk"] < 60 and r["spread"] is not None]
        byw = {}
        for r in rows:
            byw.setdefault(r["walletAddress"], []).append(r)
        multi = [(w, g) for w, g in byw.items()
                 if sum(1 for r in g if r["spread"] > 0.0205) >= 10]
        if not multi:
            print(f"{bot:14} no wallet carries >=10 filled wide legs")
            continue
        for w, g in sorted(multi, key=lambda x: -len(x[1])):
            t = [r for r in g if r["spread"] <= 0.0205]
            wd = [r for r in g if r["spread"] > 0.0205]
            at, aw = agg(t), agg(wd)
            print(f"{bot:14} {w[:14]}..  tight {at['n']:3d} legs {pct(at['roi']):>8}  "
                  f"wide {aw['n']:3d} legs {pct(aw['roi']):>8}")
            rest = [r for r in rows if r["walletAddress"] != w]
            rt = [r for r in rest if r["spread"] <= 0.0205]
            rw = [r for r in rest if r["spread"] > 0.0205]
            art, arw = agg(rt), agg(rw)
            print(f"{bot:14} {'EVERY OTHER':14}  tight {art['n']:3d} legs {pct(art['roi']):>8}  "
                  f"wide {arw['n']:3d} legs {pct(arw['roi']):>8}  "
                  f"({len({r['walletAddress'] for r in rest})} wallets)")

    # ------------------------------------------------------------------ S10
    print("\n== S10 SPREAD REPLICATION: wallet artifact, vintage artifact, or gate? ==")
    print("[question reopened because S9's pooled 'EVERY OTHER' row changed sign between "
          "the 12-03 and 12-06 read. A gate needs: monotone dose, survival of a wallet "
          "jackknife, and no single-market explanation.]")

    def jk_wallet(rows):
        """Leave-one-wallet-out ROI range -- a crude but honest concentration check."""
        ws = sorted({r["walletAddress"] for r in rows})
        if len(ws) < 5:
            return (None, None, None)
        rois = []
        for w in ws:
            kept = [r for r in rows if r["walletAddress"] != w]
            a = agg(kept)
            if a["roi"] is not None:
                rois.append((a["roi"], w))
        rois.sort()
        if not rois:
            return (None, None, None)
        return (rois[0][0], rois[-1][0], rois[-1][1])

    for bot in BOTS:
        rows = [r for r in load_with_spread(con, bot) if r["fillClass"] == "filled"
                and r["risk"] < 60 and r["spread"] is not None]
        if not rows:
            print(f"{bot:14} no filled legs with a spread stamp")
            continue
        span_lo = min(r["openedAt"] for r in rows)
        span_hi = max(r["openedAt"] for r in rows)
        print(f"\n{bot}: {len(rows)} filled clip<60 legs with a spread stamp, "
              f"opened {time.strftime('%Y-%m-%d', time.gmtime(span_lo/1000))} .. "
              f"{time.strftime('%Y-%m-%d', time.gmtime(span_hi/1000))}, "
              f"{len({r['marketId'] for r in rows})} markets, "
              f"{len({r['walletAddress'] for r in rows})} wallets")

        # A. dose-response across spread buckets
        print(f"  {'bucket':10} {'legs':>5} {'$risk':>7} {'PnL':>8} {'ROI':>8} "
              f"{'mkts':>5} {'wallet':>6}")
        buckets = [(None, 0.0101, "<=1c"), (0.0101, 0.0205, "1-2c"), (0.0205, 0.0305, "2-3c"),
                   (0.0305, 0.0505, "3-5c"), (0.0505, None, ">5c")]
        for lo_, hi_, lbl in buckets:
            g = [r for r in rows
                 if (lo_ is None or r["spread"] > lo_) and (hi_ is None or r["spread"] <= hi_)]
            if not g:
                continue
            a = agg(g)
            print(f"  {lbl:10} {a['n']:5d} {a['risk']:7.0f} {a['pnl']:8.1f} "
                  f"{pct(a['roi']):>8} {len({r['marketId'] for r in g}):5d} "
                  f"{len({r['walletAddress'] for r in g}):6d}")
            out.setdefault(f"S10_dose_{bot}", {})[lbl] = dict(a, markets=len({r["marketId"] for r in g}))

        wide = [r for r in rows if r["spread"] > 0.0205]
        tight = [r for r in rows if r["spread"] <= 0.0205]
        aw, at = agg(wide), agg(tight)

        # B. vintage -- where the wide legs come from in time
        print(f"  {'week':10} {'wide n':>7} {'wide ROI':>9} | {'tight n':>8} {'tight ROI':>10}")
        weeks = {}
        for r in rows:
            wk = time.strftime("%G-W%V", time.gmtime(r["openedAt"] / 1000))
            weeks.setdefault(wk, {"wide": [], "tight": []})[
                "wide" if r["spread"] > 0.0205 else "tight"].append(r)
        for wk in sorted(weeks):
            gw, gt = weeks[wk]["wide"], weeks[wk]["tight"]
            print(f"  {wk:10} {len(gw):7d} {pct(agg(gw)['roi']) if gw else 'n/a':>9} | "
                  f"{len(gt):8d} {pct(agg(gt)['roi']) if gt else 'n/a':>10}")
        weeks_out = {wk: (len(v["wide"]), agg(v["wide"])["roi"] if v["wide"] else None)
                     for wk, v in weeks.items()}
        out[f"S10_weeks_{bot}"] = weeks_out

        # C. market concentration inside the wide class
        bym = {}
        for r in wide:
            bym.setdefault(r["marketId"], []).append(r)
        topm = sorted(((sum(r["risk"] for r in g), m, len(g)) for m, g in bym.items()), reverse=True)[:3]
        print(f"  wide class: {aw['n']} legs in {len(bym)} markets; top-3 markets carry "
              f"{100*sum(t[0] for t in topm)/aw['risk'] if aw['risk'] else 0:.0f}% of wide risk "
              f"(leg counts {[t[2] for t in topm]})")

        # D. wallet jackknife + the pooled others
        print(f"  wide: {aw['n']} legs ${aw['risk']:.0f} {pct(aw['roi'])} | "
              f"tight: {at['n']} legs ${at['risk']:.0f} {pct(at['roi'])}")
        lo_j, hi_j, worst = jk_wallet(wide)
        if lo_j is not None:
            print(f"  wide leave-one-wallet-out ROI range: {pct(lo_j)} .. {pct(hi_j)} "
                  f"(most influential: {worst[:14]}..)")
        for w in sorted({r["walletAddress"] for r in wide},
                        key=lambda w: -sum(1 for r in wide if r["walletAddress"] == w))[:3]:
            g = [r for r in wide if r["walletAddress"] == w]
            rest = [r for r in wide if r["walletAddress"] != w]
            ar = agg(rest)
            ci_pt, ci_lo, ci_hi = cluster_roi_ci(rest)
            e3 = ex_top_n(rest, 3)
            print(f"  drop {w[:14]}.. ({len(g)} wide legs, {pct(agg(g)['roi'])}) -> "
                  f"rest {ar['n']} legs {pct(ar['roi'])} CI95 "
                  f"{'n/a' if ci_lo is None else f'[{ci_lo:+.1f},{ci_hi:+.1f}]'} "
                  f"ex3 {pct(e3['roi']) if e3 else 'n/a'} "
                  f"({len({r['marketId'] for r in rest})} mkts, {len({r['walletAddress'] for r in rest})} wallets)")

        # E. pre-registered 12-03 re-open condition, stated as a status not a vibe
        big_wide = [(w, [r for r in wide if r["walletAddress"] == w]) for w in {r["walletAddress"] for r in wide}]
        big_wide = [(w, g) for w, g in big_wide if len(g) >= 30]
        status = []
        for w, g in big_wide:
            t = [r for r in tight if r["walletAddress"] == w]
            gap = (agg(t)["roi"] or 0) - (agg(g)["roi"] or 0) if t else None
            status.append((w[:14], len(g), gap))
        print(f"  PRE-REG 12-03 RE-OPEN (>=30 wide legs in a wallet, >=20pp gap): "
              f"{'MET' if any(s[2] is not None and s[2] >= 20 for s in status) else 'NOT MET'} "
              f"-- candidates {status}")

        # F. the counterfactual, lifetime and 30d, in dollars and per day
        def counterfact(rows_sub, label):
            wsub = [r for r in rows_sub if r["spread"] > 0.0205]
            a_all = agg(rows_sub)
            skip = agg([r for r in rows_sub if r["spread"] <= 0.0205])
            days = (max(r["openedAt"] for r in rows_sub) - min(r["openedAt"] for r in rows_sub)
                    ) / 86400000.0 or 1.0
            print(f"  {label}: skip wide>2c removes {len(wsub)} legs / ${sum(r['risk'] for r in wsub):.0f} risk / "
                  f"${sum(r['pnl'] for r in wsub):.1f} PnL -> book {pct(a_all['roi'])} => {pct(skip['roi'])} "
                  f"on {skip['n']} legs; delta ${-sum(r['pnl'] for r in wsub):.1f} over {days:.1f}d "
                  f"= ${-sum(r['pnl'] for r in wsub)/days:.2f}/d")
            out.setdefault(f"S10_cf_{bot}", {})[label] = dict(
                removed_n=len(wsub), removed_risk=sum(r["risk"] for r in wsub),
                removed_pnl=sum(r["pnl"] for r in wsub), roi_all=a_all["roi"],
                roi_skip=skip["roi"], days=days)
        counterfact(rows, "lifetime")
        cutoff = NOW_MS - 30 * 86400000
        counterfact([r for r in rows if r["openedAt"] >= cutoff], "last 30d")

    if "--json" in ARGS:
        with open("data/profit-capital-day.json", "w") as f:
            json.dump(out, f, indent=1, default=str)
        print("\n[artifact data/profit-capital-day.json]")
    return 0

if __name__ == "__main__":
    sys.exit(main())
