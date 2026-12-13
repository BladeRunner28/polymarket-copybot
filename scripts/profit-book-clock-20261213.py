#!/usr/bin/env python3
"""
THE BOOK'S CLOCK -- where capital sits vs where the measured edge is (profit review 2026-12-13).

WHY THIS FILE EXISTS. v77 (applied 2026-12-13 07:06 CST) capped C-200 main-path legs at $5 in
0.20-0.40, floored C-200 entries at 0.20, and re-admitted the 0.4-0.6 band for C-200 only. That
answered the "shrink the main path" question. The open question it created is different: the book
is 98% STANDARD, sitting at a mean age of ~124 days, and STANDARD legs carry NO fill label at all
(fillStatus NULL on 100% of them, C-200-only stamping). Meanwhile the only lane where fills are
actually observable (C-200) has just been shrunk to $5 legs. So capital sits where measurement is
impossible and measurement sits where capital is now trivial. This script prices that inversion.

SECTIONS
  A. OPEN BOOK CLOCK   -- by lane: legs, notional, age, MTM, and how much of the MTM is already
                          decided (currentPrice >= 0.97 / <= 0.03) vs still live. A mark is not money.
  B. CAPITAL PRODUCTIVITY -- closed legs by lane x fill label: cost, pnl, ROI, median hold,
                          capital-days, and $ per capital-day. This is edge x turnover, the only
                          honest denominator for "which lane earns its capital".
  C. FILL-LABEL COVERAGE -- what share of each lane's legs can be measured at all, by month. If a
                          lane has no labels, no ROI quoted on it is a position ROI.
  D. ALLOCATION vs EDGE -- notional opened in the last 14 days by lane x band, against the filled-leg
                          ROI of the same cell (market-clustered bootstrap CI). Volume disproportionate
                          to edge is the standing question.
  E. CONCENTRATION       -- for the best filled cell, share of PnL from the top market and top wallet.
  F. HIT RATE - MEAN PRICE -- the same legs on TWO bases, side by side: hit(exit) is the EXIT
                          sign, hit(outcome) is the venue label. The identity expected ROI =
                          hit - p holds on OUTCOME only; the exit arm prices the exit POLICY.

COST BASIS. PaperTrade.simulatedPositionSize is DOLLARS at risk, not shares. Cost = that column.
Never multiply by entryPrice (that error inflated a band from +47.8% to +407% on 2026-10-20).

FILL LABEL. fillStatus='filled' means the counterfactual reachability check stamped the leg filled;
it is NOT a venue-confirmed fill. 'NULL' means never stamped (all STANDARD legs).

USAGE
    python3 scripts/profit-book-clock-20261213.py
    python3 scripts/profit-book-clock-20261213.py --json   # machine-readable dump

Read-only: opens prisma/dev.db with mode=ro. Writes nothing.
"""
import json
import os
import random
import re
import sqlite3
import statistics
import sys
import time

DB = "prisma/dev.db"
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]
NOW_MS = None  # set from MAX(openedAt)+clock in main
AS_JSON = "--json" in sys.argv
# 2026-12-13 (Lane B): under --json the human sections go to STDERR and stdout carries only the
# dump. Before this, --json printed the report AND then the JSON, so the promised machine-readable
# output did not parse. The prints stay `print(` on purpose: the label-basis census reads the
# printed form, and wrapping them in a helper hid three arms from the gate.
_REAL_STDOUT = sys.stdout
if AS_JSON:
    sys.stdout = sys.stderr


def band_name(lo, hi):
    return f"{lo:.1f}-{hi:.1f}" if hi <= 1 else "0.8-1.0"


def band_of(p):
    for lo, hi in BANDS:
        if lo <= p < hi:
            return band_name(lo, hi)
    return None


def con_ro():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def dnorm(s):
    """Outcome text -> identity: alnum-only, lowercased (mirrors src/lib/outcome-identity.ts)."""
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def load_settle(c, ids):
    """Venue label per leg from OutcomeReview.finalOutcome (last review wins, as profit-basis-2026-12-12)."""
    out = {}
    if not ids:
        return out
    q = ("SELECT paperTradeId, finalOutcome FROM OutcomeReview "
         "WHERE finalOutcome IS NOT NULL AND paperTradeId IN (%s) ORDER BY createdAt"
         % ",".join("?" * len(ids)))
    for r in c.execute(q, ids):
        out[r["paperTradeId"]] = r["finalOutcome"]
    return out


def load_closed():
    c = con_ro()
    rows = c.execute(
        """
        SELECT p.id, p.botId, p.marketId, p.walletAddress, p.outcome, p.entryPrice,
               p.simulatedPositionSize AS cost, p.realizedPnl AS pnl, p.fillStatus,
               p.openedAt, COALESCE(p.resolvedAt, p.closedAt) AS endedAt,
               j.ruleSetVersion
          FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
         WHERE p.isDemo = 0 AND p.status != 'open' AND p.realizedPnl IS NOT NULL
           AND p.openedAt IS NOT NULL AND COALESCE(p.resolvedAt, p.closedAt) IS NOT NULL
        """
    ).fetchall()
    settle = load_settle(c, [r["id"] for r in rows])
    out = []
    for r in rows:
        d = dict(r)
        d["holdd"] = max(0.0, (d["endedAt"] - d["openedAt"]) / 86400000.0)
        d["won"] = 1 if (d["pnl"] or 0) > 0 else 0
        d["band"] = band_of(d["entryPrice"])
        lab = settle.get(d["id"])
        d["outcomeLabel"] = lab
        d["wonOut"] = (1 if dnorm(lab) == dnorm(d["outcome"]) else 0) if lab else None
        out.append(d)
    return out


def load_open():
    c = con_ro()
    rows = c.execute(
        """
        SELECT id, botId, marketId, walletAddress, entryPrice, currentPrice,
               simulatedPositionSize AS cost, unrealizedPnl AS mtm, openedAt, fillStatus
          FROM PaperTrade WHERE isDemo = 0 AND status = 'open' AND openedAt IS NOT NULL
        """
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["age"] = max(0.0, (NOW_MS - d["openedAt"]) / 86400000.0)
        d["band"] = band_of(d["entryPrice"])
        out.append(d)
    return out


def dedupe(legs):
    seen, out = set(), []
    for l in legs:
        k = (l["botId"], l["walletAddress"], l["marketId"], l["outcome"])
        if k in seen:
            continue
        seen.add(k)
        out.append(l)
    return out


def roi(legs):
    n = sum(l["cost"] for l in legs)
    p = sum(l["pnl"] for l in legs)
    return (p / n * 100.0) if n else 0.0, n, p


def _pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * q / 100.0
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    frac = k - lo
    return xs[lo] * (1 - frac) + xs[hi] * frac


def cluster_ci(legs, reps=2000, seed=7):
    """Market-clustered bootstrap of notional-weighted ROI, in %."""
    if not legs:
        return (0.0, 0.0)
    by = {}
    for l in legs:
        by.setdefault(l["marketId"], []).append(l)
    keys = list(by)
    rng = random.Random(seed)
    out = []
    for _ in range(reps):
        pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        sp = sn = 0.0
        for j in pick:
            for l in by[j]:
                sp += l["pnl"]
                sn += l["cost"]
        out.append((sp / sn * 100.0) if sn else 0.0)
    return _pct(out, 2.5), _pct(out, 97.5)


def excess_ci(legs, reps=2000, seed=13, key="won"):
    """Market-clustered bootstrap of (hit rate - mean entry price) in pp, on `key`'s basis."""
    if not legs:
        return (0.0, 0.0, 0.0)
    by = {}
    for l in legs:
        by.setdefault(l["marketId"], []).append(l)
    keys = list(by)
    rng = random.Random(seed)
    out = []
    for _ in range(reps):
        pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        h = p = n = 0
        for j in pick:
            for l in by[j]:
                h += l[key]
                p += l["entryPrice"]
                n += 1
        out.append((h - p) / n * 100.0 if n else 0.0)
    return (_pct(out, 2.5), _pct(out, 97.5),
            (sum(l[key] for l in legs) - sum(l["entryPrice"] for l in legs)) / len(legs) * 100.0)


def pct(a, b):
    return 0.0 if not b else 100.0 * a / b


def main():
    global NOW_MS
    NOW_MS = int(time.time() * 1000)
    closed = load_closed()
    opened = load_open()
    for l in opened:
        l["age"] = max(0.0, (NOW_MS - l["openedAt"]) / 86400000.0)
    R = {"open": {}, "productivity": {}, "coverage": {}, "alloc": [], "concentration": {}}

    # ---------------------------------------------------------------- A. open book clock
    print("=" * 100)
    print(f"A. OPEN BOOK CLOCK   (clock = {NOW_MS} ms = last activity in db)")
    print("=" * 100)
    print(f"{'lane':<13}{'legs':>6}{'notional':>11}{'meanAge':>9}{'medAge':>8}{'MTM$':>10}{'MTM%':>8}"
          f"{'decWin$':>10}{'live$':>10}{'decLoss$':>11}")
    tot_cost = sum(l["cost"] for l in opened)
    for bot in ("STANDARD", "BANKROLL_200"):
        L = [l for l in opened if l["botId"] == bot]
        if not L:
            continue
        cost = sum(l["cost"] for l in L)
        mtm = sum(l["mtm"] for l in L)
        dec_win = sum(l["cost"] for l in L if l["currentPrice"] >= 0.97)
        dec_loss = sum(l["cost"] for l in L if l["currentPrice"] <= 0.03)
        live = cost - dec_win - dec_loss
        print(f"{bot:<13}{len(L):>6}{cost:>11,.0f}{statistics.mean([l['age'] for l in L]):>9.1f}"
              f"{statistics.median([l['age'] for l in L]):>8.1f}{mtm:>10,.0f}{mtm/cost*100:>7.1f}%"
              f"{dec_win:>10,.0f}{live:>10,.0f}{dec_loss:>11,.0f}")
        R["open"][bot] = {
            "legs": len(L), "cost": round(cost, 2), "mtm": round(mtm, 2),
            "mean_age": round(statistics.mean([l["age"] for l in L]), 1),
            "median_age": round(statistics.median([l["age"] for l in L]), 1),
            "decided_win_cost": round(dec_win, 2), "live_cost": round(live, 2),
            "decided_loss_cost": round(dec_loss, 2),
            "share_of_book": round(pct(cost, tot_cost), 1),
            "band_mix": {b: [len([l for l in L if l["band"] == b]),
                             round(sum(l["cost"] for l in L if l["band"] == b), 2)]
                         for b in [band_name(*x) for x in BANDS]},
        }
    print(f"\nbook total: {tot_cost:,.2f} across {len(opened)} open legs; "
          f"STANDARD share {pct(R['open'].get('STANDARD', {}).get('cost', 0), tot_cost):.1f}%")

    # ---------------------------------------------------------------- B. capital productivity
    print()
    print("=" * 100)
    print("B. REALISED CAPITAL PRODUCTIVITY (closed legs, cost dollars-at-risk, capital-days = cost*hold)")
    print("=" * 100)
    print(f"{'lane':<13}{'fill':<9}{'legs':>6}{'cost':>11}{'pnl$':>10}{'ROI':>8}"
          f"{'medHold':>9}{'capDays':>12}{'$/capDay':>10}")
    for bot in ("STANDARD", "BANKROLL_200"):
        for fs in ("filled", "unfilled", "NULL"):
            L = [l for l in closed if l["botId"] == bot and
                 ((l["fillStatus"] is None and fs == "NULL") or l["fillStatus"] == fs)]
            if not L:
                continue
            cost = sum(l["cost"] for l in L)
            p = sum(l["pnl"] for l in L)
            cd = sum(l["cost"] * l["holdd"] for l in L)
            print(f"{bot:<13}{fs:<9}{len(L):>6}{cost:>11,.0f}{p:>10,.0f}{p/cost*100:>7.1f}%"
                  f"{statistics.median([l['holdd'] for l in L]):>9.1f}{cd:>12,.0f}"
                  f"{(p/cd if cd else 0):>10.4f}")
            R["productivity"][f"{bot}|{fs}"] = {
                "legs": len(L), "cost": round(cost, 2), "pnl": round(p, 2),
                "roi": round(p / cost * 100, 2) if cost else None,
                "median_hold_days": round(statistics.median([l["holdd"] for l in L]), 1),
                "capital_days": round(cd, 1), "usd_per_capital_day": round(p / cd, 5) if cd else None,
            }

    # lifetime ROI with a market-clustered CI, deduped -- the number the fill question is asked against
    for label, L in (("STANDARD lifetime (deduped)", dedupe([l for l in closed if l["botId"] == "STANDARD"])),
                     ("STANDARD last 90d (deduped)", dedupe([l for l in closed if l["botId"] == "STANDARD"
                                                             and l["openedAt"] >= NOW_MS - 90 * 86400000])),
                     ("C-200 filled lifetime", dedupe([l for l in closed if l["botId"] == "BANKROLL_200"
                                                       and l["fillStatus"] == "filled"]))):
        if not L:
            continue
        r, cost, p = roi(L)
        lo, hi = cluster_ci(L)
        print(f"  {label:<30}{len(L):>6} legs  ${cost:>10,.0f}  ${p:>9,.0f}  {r:>+7.2f}%  CI [{lo:+.2f},{hi:+.2f}]")
        R.setdefault("roi_ci", {})[label] = {"n": len(L), "cost": round(cost, 2), "pnl": round(p, 2),
                                             "roi": round(r, 2), "ci": [round(lo, 2), round(hi, 2)]}

    # ---------------------------------------------------------------- C. coverage
    print()
    print("=" * 100)
    print("C. FILL-LABEL COVERAGE (share of closed legs that carry any fill label, by month)")
    print("=" * 100)
    months = {}
    for l in closed:
        m = __import__("datetime").datetime.utcfromtimestamp(l["openedAt"] / 1000).strftime("%Y-%m")
        months.setdefault((l["botId"], m), [0, 0])
        months[(l["botId"], m)][0] += 1
        if l["fillStatus"] is not None:
            months[(l["botId"], m)][1] += 1
    for (bot, m) in sorted(months):
        n, lab = months[(bot, m)]
        R["coverage"].setdefault(bot, {})[m] = {"legs": n, "labelled": lab,
                                                "pct": round(100.0 * lab / n, 1) if n else None}
        print(f"{bot:<13}{m:<9}{n:>7} legs{lab:>7} labelled{pct(lab, n):>7.1f}%")

    # ---------------------------------------------------------------- D. allocation vs edge
    print()
    print("=" * 100)
    print("D. ALLOCATION vs EDGE -- notional opened last 14d by lane x band, against FILLED-leg ROI of that cell")
    print("=" * 100)
    win14 = [l for l in opened + closed if l["openedAt"] >= NOW_MS - 14 * 86400000]
    print(f"{'lane':<13}{'band':<8}{'new$14d':>9}{'newLegs':>8}   |  {'filled n':>8}{'filledROI':>10}"
          f"{'CI95':>22}{'excess pp':>11}{'CI(e-p)':>20}")
    for bot in ("STANDARD", "BANKROLL_200"):
        for b in [band_name(*x) for x in BANDS]:
            new = [l for l in win14 if l["botId"] == bot and l["band"] == b]
            fl = dedupe([l for l in closed if l["botId"] == bot and l["band"] == b
                         and l["fillStatus"] == "filled"])
            if not new and not fl:
                continue
            newusd = sum(l["cost"] for l in new)
            row = {"bot": bot, "band": b, "new_usd_14d": round(newusd, 2), "new_legs": len(new)}
            if fl:
                r, _, _ = roi(fl)
                lo, hi = cluster_ci(fl)
                elo, ehi, ep = excess_ci(fl)
                row.update({"filled_n": len(fl), "filled_roi": round(r, 2),
                            "ci": [round(lo, 2), round(hi, 2)],
                            "excess_pp": round(ep, 2), "excess_ci": [round(elo, 2), round(ehi, 2)]})
                print(f"{bot:<13}{b:<8}{newusd:>9,.0f}{len(new):>8}   |  {len(fl):>8}{r:>9.2f}%"
                      f"{f'[{lo:+.1f},{hi:+.1f}]':>22}{ep:>+10.2f}{f'[{elo:+.1f},{ehi:+.1f}]':>20}")
            else:
                print(f"{bot:<13}{b:<8}{newusd:>9,.0f}{len(new):>8}   |  {'-':>8}{'(no filled legs)':>10}")
            R["alloc"].append(row)

    # ---------------------------------------------------------------- E. concentration
    print()
    print("=" * 100)
    print("E. CONCENTRATION of the strongest filled cell(s)")
    print("=" * 100)
    for bot in ("STANDARD", "BANKROLL_200"):
        fl = dedupe([l for l in closed if l["botId"] == bot and l["fillStatus"] == "filled"])
        if not fl:
            continue
        bym, byw = {}, {}
        for l in fl:
            bym[l["marketId"]] = bym.get(l["marketId"], 0) + l["pnl"]
            byw[l["walletAddress"]] = byw.get(l["walletAddress"], 0) + l["pnl"]
        total = sum(l["pnl"] for l in fl)
        tm = max(bym.values()) if bym else 0
        tw = max(byw.values()) if byw else 0
        print(f"{bot:<13} filled n={len(fl):<5} markets={len(bym):<5} wallets={len(byw):<5} "
              f"pnl={total:>10,.0f}  topMarket={tm:>9,.0f} ({pct(tm,total):>5.1f}%)  "
              f"topWallet={tw:>9,.0f} ({pct(tw,total):>5.1f}%)")
        R["concentration"][bot] = {"filled_n": len(fl), "markets": len(bym), "wallets": len(byw),
                                   "pnl": round(total, 2), "top_market": round(tm, 2),
                                   "top_wallet": round(tw, 2),
                                   "top_market_share": round(pct(tm, total), 1),
                                   "top_wallet_share": round(pct(tw, total), 1)}

    # ---------------------------------------------------------------- F. hit - mean price, two bases
    print()
    print("=" * 100)
    print("F. HIT RATE - MEAN ENTRY PRICE (pp), market-clustered CI -- the SAME LEGS ON TWO BASES.")
    print("   expected ROI = hit - p for a BUY, which is exact only where hit IS the resolution")
    print("   probability. hit(exit) is the EXIT sign: an early exit that books a loss on a token")
    print("   that later WON scores 0 there and 1 on hit(outcome), so the two arms must be read")
    print("   apart -- the exit arm prices the exit POLICY, the outcome arm prices the SELECTION.")
    print("=" * 100)
    print("[basis EXIT: hit(exit) = legs whose PaperTrade.realizedPnl > 0; cost = simulatedPositionSize;")
    print(" clock = openedAt; level = one deduped leg, status != 'open', fillStatus != 'unfilled']")
    print(f"{'lane':<13}{'band':<8}{'window':<8}{'n':>6}{'meanP':>7}{'hit(exit)':>10}"
          f"{'excess':>8}{'CI95':>20}")
    fcells = []
    for bot in ("STANDARD", "BANKROLL_200"):
        for b in [band_name(*x) for x in BANDS]:
            for wname, days in (("90d", 90), ("life", None)):
                L = [l for l in closed if l["botId"] == bot and l["band"] == b
                     and l["fillStatus"] != "unfilled"
                     and (days is None or l["openedAt"] >= NOW_MS - days * 86400000)]
                L = dedupe(L)
                if len(L) < 20:
                    continue
                elo, ehi, ep = excess_ci(L)
                hit = 100.0 * sum(l["won"] for l in L) / len(L)
                mp = 100.0 * sum(l["entryPrice"] for l in L) / len(L)
                print(f"{bot:<13}{b:<8}{wname:<8}{len(L):>6}{mp:>7.1f}{hit:>9.1f}"
                      f"{ep:>+8.2f}{f'[{elo:+.1f},{ehi:+.1f}]':>20}")
                fcells.append((bot, b, wname, L, mp, hit, ep, elo, ehi))

    print()
    print("[basis OUTCOME: hit(outcome) = the leg's own outcome matched to OutcomeReview.finalOutcome;")
    print(" unlabeled legs EXCLUDED and shown as cov = labelled/n; same clock, same level, same dedupe]")
    print(f"{'lane':<13}{'band':<8}{'window':<8}{'n':>6}{'cov':>8}{'meanP':>7}"
          f"{'hit(outcome)':>13}{'excess':>8}{'CI95':>20}")
    for bot, b, wname, L, mp, hit, ep, elo, ehi in fcells:
        O = [l for l in L if l["wonOut"] is not None]
        rec = {"bot": bot, "band": b, "window": wname, "n": len(L), "n_labelled": len(O),
               "mean_p": round(mp, 2), "hit_exit": round(hit, 2), "excess_pp_exit": round(ep, 2),
               "ci_exit": [round(elo, 2), round(ehi, 2)],
               "hit_outcome": None, "excess_pp_outcome": None, "ci_outcome": None}
        if len(O) < 20:
            note = "(no venue label)" if not O else "(<%d labelled legs)" % 20
            print(f"{bot:<13}{b:<8}{wname:<8}{len(L):>6}{len(O):>8}   {note}")
            R.setdefault("excess", []).append(rec)
            continue
        olo, ohi, oep = excess_ci(O, key="wonOut")
        ohit = 100.0 * sum(l["wonOut"] for l in O) / len(O)
        omp = 100.0 * sum(l["entryPrice"] for l in O) / len(O)
        print(f"{bot:<13}{b:<8}{wname:<8}{len(L):>6}{len(O):>8}{omp:>7.1f}"
              f"{ohit:>12.1f}{oep:>+8.2f}{f'[{olo:+.1f},{ohi:+.1f}]':>20}")
        rec.update({"mean_p_labelled": round(omp, 2), "hit_outcome": round(ohit, 2),
                    "excess_pp_outcome": round(oep, 2), "ci_outcome": [round(olo, 2), round(ohi, 2)]})
        R.setdefault("excess", []).append(rec)

    # ---------------------------------------------------------------- G. MTM integrity
    print()
    print("=" * 100)
    print("G. OPEN-BOOK MTM INTEGRITY by currentPrice bucket (is the mark consistent with the price?)")
    print("=" * 100)
    buckets = [("<=0.03 decided loss", 0.0, 0.03), ("0.03-0.30", 0.03, 0.30),
               ("0.30-0.70 live", 0.30, 0.70), ("0.70-0.97", 0.70, 0.97),
               (">=0.97 decided win", 0.97, 1.0001)]
    for bot in ("STANDARD", "BANKROLL_200"):
        print(f"\n{bot}")
        for name, lo, hi in buckets:
            L = [l for l in opened if l["botId"] == bot and lo <= l["currentPrice"] < hi]
            if not L:
                continue
            cost = sum(l["cost"] for l in L)
            mtm = sum(l["mtm"] for l in L)
            # implied mark: what MTM should be if shares = cost/entry and price = currentPrice
            implied = sum(l["cost"] * (l["currentPrice"] / l["entryPrice"] - 1) for l in L)
            print(f"  {name:<22}{len(L):>5} legs  cost {cost:>9,.0f}  MTM {mtm:>9,.0f}"
                  f" ({pct(mtm, cost):>6.1f}%)  implied@price {implied:>9,.0f} ({pct(implied, cost):>6.1f}%)"
                  f"  gap {mtm - implied:>8,.0f}")
            R.setdefault("mtm_buckets", {}).setdefault(bot, {})[name] = {
                "legs": len(L), "cost": round(cost, 2), "mtm": round(mtm, 2),
                "implied": round(implied, 2), "gap": round(mtm - implied, 2)}

    # ---------------------------------------------------------------- H. STANDARD fill join
    print()
    print("=" * 100)
    print("H. STANDARD FILL JOIN -- does the lane's booked ROI survive its own reachability stamp?")
    print("   source: data/standard-fill-stamp.jsonl (union) x PaperTrade.realizedPnl. "
          "Reachable = some observed best-ask at or below the booked decision price.")
    print("   REACHABILITY, not a fill: it ignores queue position and size.")
    print("=" * 100)
    stamp_path = "data/standard-fill-stamp.jsonl"
    if os.path.exists(stamp_path):
        try:
            stamp = json.loads(open(stamp_path).read().strip())
        except Exception:
            stamp = None
        if stamp and stamp.get("legs"):
            con = con_ro()
            ids = [l["id"] for l in stamp["legs"]]
            q = ("SELECT id, marketId, entryPrice, simulatedPositionSize cost, realizedPnl pnl, status "
                 "FROM PaperTrade WHERE isDemo=0 AND id IN (%s)" % ",".join("?" * len(ids)))
            meta = {r["id"]: dict(r) for r in con.execute(q, ids).fetchall()}
            rows = []
            for l in stamp["legs"]:
                m = meta.get(l["id"])
                if not m or m["pnl"] is None:
                    continue
                best = None
                first_touch = None
                buckets = (l.get("book") or {}).get("byBucket") or {}
                for lbl in ("0-10s", "10-30s", "30-60s", "1-5m", "5-30m", "30-60m"):
                    b = buckets.get(lbl)
                    if not b or b.get("price") is None:
                        continue
                    if best is None or b["price"] < best:
                        best = b["price"]
                    if first_touch is None and b["price"] <= l["decisionPrice"] + 1e-9:
                        first_touch = lbl
                if best is None:
                    continue
                rows.append({"id": l["id"], "marketId": m["marketId"], "cost": m["cost"], "pnl": m["pnl"],
                             "reach": best <= l["decisionPrice"] + 1e-9,
                             "first_touch": first_touch,
                             "delta_c": (best - l["decisionPrice"]) * 100})
            if rows:
                def _line(label, sub):
                    cost = sum(r["cost"] for r in sub)
                    p = sum(r["pnl"] for r in sub)
                    lo, hi = cluster_ci(sub)
                    print(f"{label:<24}{len(sub):>5} legs  cost {cost:>8,.0f}  pnl {p:>8,.0f}  "
                          f"ROI {p / cost * 100 if cost else 0:>7.1f}%  CI [{lo:+.1f},{hi:+.1f}]  "
                          f"mean slippage {statistics.mean([r['delta_c'] for r in sub]):+.2f}c")
                _line("stamped w/ price", rows)
                _line("  reachable at booked", [r for r in rows if r["reach"]])
                _line("  never reachable", [r for r in rows if not r["reach"]])
                # Does WHEN the market first came to us carry the edge? The 11-13 draft's 24h
                # window (+2.5%) and this 60m window (+14.2%) can both be true if the legs that
                # only touch late are the bad ones. Price that here rather than assert it.
                order = ["0-10s", "10-30s", "30-60s", "1-5m", "5-30m", "30-60m"]
                for lbl in order:
                    sub = [r for r in rows if r.get("first_touch") == lbl]
                    if len(sub) >= 10:
                        cost = sum(r["cost"] for r in sub)
                        p = sum(r["pnl"] for r in sub)
                        lo, hi = cluster_ci(sub)
                        print(f"  first touch {lbl:<10}{len(sub):>5} legs  cost {cost:>8,.0f}  "
                              f"pnl {p:>8,.0f}  ROI {p / cost * 100:>7.1f}%  CI [{lo:+.1f},{hi:+.1f}]")
                for r in rows:
                    pass
                # era control: same ROI for all STANDARD legs opened in the stamp window
                w0 = min(meta[r["id"]]["openedAt"] for r in rows) if "openedAt" in meta[rows[0]["id"]] else None
                R["standard_fill"] = {
                    "stamped": len(rows),
                    "reachable": len([r for r in rows if r["reach"]]),
                    "roi_all": round(sum(r["pnl"] for r in rows) / sum(r["cost"] for r in rows) * 100, 2),
                    "roi_reachable": round(
                        sum(r["pnl"] for r in rows if r["reach"]) /
                        max(1e-9, sum(r["cost"] for r in rows if r["reach"])) * 100, 2),
                    "roi_unreachable": round(
                        sum(r["pnl"] for r in rows if not r["reach"]) /
                        max(1e-9, sum(r["cost"] for r in rows if not r["reach"])) * 100, 2),
                }
        else:
            print("stamp file has no legs array")
    else:
        print("no stamp file")

    # ---------------------------------------------------------------- I. first copy vs repeat
    print()
    print("=" * 100)
    print("I. FIRST COPY vs REPEAT COPY -- the same bet, taken again by a DIFFERENT wallet")
    print("   dedupe key keeps one leg per (bot,wallet,market,outcome); ordering by openedAt gives")
    print("   copy #1 (first wallet in) vs copy #2+ (later wallets piling into the same side).")
    print("=" * 100)
    for bot in ("STANDARD", "BANKROLL_200"):
        ev = {}
        for l in closed:
            if l["botId"] != bot:
                continue
            k = (l["marketId"], l["outcome"])
            ev.setdefault(k, []).append(l)
        buckets = {}
        for k, legs in ev.items():
            legs.sort(key=lambda x: x["openedAt"])
            for i, l in enumerate(legs, start=1):
                b = "1 (first)" if i == 1 else ("2" if i == 2 else ("3" if i == 3 else "4+"))
                buckets.setdefault(b, []).append(l)
        if not buckets:
            continue
        print(f"\n{bot}")
        for b in ("1 (first)", "2", "3", "4+"):
            L = buckets.get(b) or []
            if len(L) < 10:
                continue
            cost = sum(l["cost"] for l in L)
            p = sum(l["pnl"] for l in L)
            lo, hi = cluster_ci(L)
            recent = [l for l in L if l["openedAt"] >= NOW_MS - 90 * 86400000]
            rr = (sum(l["pnl"] for l in recent) / max(1e-9, sum(l["cost"] for l in recent)) * 100
                  if recent else 0.0)
            print(f"  copy {b:<10}{len(L):>6} legs  ${cost:>9,.0f}  ${p:>8,.0f}  {p / cost * 100:>+7.2f}%  "
                  f"CI [{lo:+.1f},{hi:+.1f}]  meanP {statistics.mean([l['entryPrice'] for l in L]) * 100:>5.1f}c  "
                  f"|90d {rr:>+6.2f}% (n={len(recent)})")
            R.setdefault("copy_order", {}).setdefault(bot, {})[b] = {
                "n": len(L), "cost": round(cost, 2), "pnl": round(p, 2),
                "roi": round(p / cost * 100, 2), "ci": [round(lo, 2), round(hi, 2)],
                "mean_price_c": round(statistics.mean([l["entryPrice"] for l in L]) * 100, 1),
                "n90": len(recent), "roi90": round(rr, 2)}

    if AS_JSON:
        sys.stdout = _REAL_STDOUT
        print(json.dumps(R, indent=2))


if __name__ == "__main__":
    main()
