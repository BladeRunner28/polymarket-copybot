#!/usr/bin/env python3
"""Where, if anywhere, does the fill-confirmed book make money?

Question this answers: the all-time headline is positive only because it counts legs that never
traded (unfilled) or were never adjudicated (NULL). On the class we can PROVE we held, the book is
-19.2% C-200 and 0% adjudicated on STANDARD. So before proposing any new rule, find whether a
profitable subpopulation exists at all, and what the loss concentrates in.

Basis (stated because every figure depends on it):
  cost   = PaperTrade.simulatedPositionSize  (DOLLARS AT RISK, not notional)
  pnl    = realizedPnl, status IN ('closed','resolved')  (TR-15 OR)
  dedupe = first leg per (botId, walletAddress, marketId, outcome)
  label  = realizedPnl > 0  (a PnL label, NOT the market outcome)
  clock  = entry vintage (openedAt), never settlement date
  CI     = market-clustered bootstrap, because legs on one market are one bet

Read-only. Writes data/profit-path.json. Changes no rule and no threshold.
"""
from __future__ import annotations

import collections
import json
import os
import random
import re
import sqlite3

DB = os.path.join(os.path.dirname(__file__), "..", "prisma", "dev.db")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "profit-path.json")

BASE = """
WITH legs AS (
  SELECT id, botId, walletAddress, marketId, outcome, entryPrice, realizedPnl,
         simulatedPositionSize, fillStatus, fillResolvedAt, openedAt, closedAt, resolvedAt
  FROM PaperTrade
  WHERE isDemo=0 AND status IN ('closed','resolved') AND realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1
"""


def load():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(BASE)]
    con.close()
    return rows


def category(market_id):
    """Market ids are '<category>-<rest>-<date>'; the first token names the vertical."""
    m = re.match(r"^([a-z0-9]+)", (market_id or "").lower())
    return m.group(1) if m else "?"


def band(p):
    if p is None: return "?"
    for lo, hi in ((0.0, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)):
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "?"


def clip(size):
    if size is None: return "?"
    if size >= 90: return "$100"
    if size >= 40: return "$40-99"
    if size >= 18: return "$18-39"
    return "<$18"


QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
# Canonical sports token set = UNION of the two sets the instruments carried until 2026-11-29, when
# they disagreed by 11 tokens: every NBA/CBB/European-league leg read "other" here and "sports" in
# scripts/profit-fee-reprice-filled.py (and vice versa for clf/us/itsb/fl1/crichundred/elc).
SPORTS = {"ufc", "atp", "swe", "fif", "cbb", "mlb", "col", "ucl", "ere", "unl", "bel1",
          "clf", "us", "bun", "itsb", "por", "lal", "nhl", "wta", "crichundred", "den",
          "mls", "itf", "fl1", "mex", "bra", "elc", "sea", "fifwc", "uel", "arg", "nfl",
          "efl", "wnba", "cfb", "epl", "nba", "es2", "jpn", "kor", "aus", "ind", "pak",
          "rsa", "nz", "eng", "sco", "wal", "ire", "fra", "ger", "esp", "ita", "ned",
          "bel", "sui", "aut", "pol", "tur", "gre"}


def vertical(row):
    """Coarse bucket. Question markets are the ones whose ids carry no league token."""
    c = category(row["marketId"])
    if c in QUESTION:
        return "question"
    if c in ESPORTS:
        return "esports"
    if c in SPORTS:
        return "sports"
    return "other"


def hold_bucket(h):
    if h is None: return "?"
    if h < 1: return "<1d"
    if h < 3: return "1-3d"
    if h < 7: return "3-7d"
    if h < 30: return "7-30d"
    return ">30d"


def stats(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    wins = [r["realizedPnl"] for r in rows if (r["realizedPnl"] or 0) > 0]
    losses = [r["realizedPnl"] for r in rows if (r["realizedPnl"] or 0) <= 0]
    # ex-top-3 PnL: is the cell carried by a few legs?
    ordered = sorted((r["realizedPnl"] or 0 for r in rows), reverse=True)
    ex3 = sum(ordered[3:]) if n > 3 else 0.0
    return {
        "n": n,
        "markets": len({r["marketId"] for r in rows}),
        "wallets": len({r["walletAddress"] for r in rows}),
        "cost": round(cost, 2),
        "pnl": round(pnl, 2),
        "roi_pct": round(100.0 * pnl / cost, 1) if cost else None,
        "win_pct": round(100.0 * len(wins) / n, 1),
        "avg_win": round(sum(wins) / len(wins), 2) if wins else None,
        "avg_loss": round(sum(losses) / len(losses), 2) if losses else None,
        "breakeven_win_pct": (round(100.0 * abs(sum(losses) / len(losses)) /
                                   ((sum(wins) / len(wins)) + abs(sum(losses) / len(losses))), 1)
                              if wins and losses else None),
        "ex_top3_pnl": round(ex3, 2),
        "ex_top3_roi_pct": round(100.0 * ex3 / cost, 1) if cost else None,
    }


def cluster_ci(rows, iters=2000, seed=7):
    """Market-clustered bootstrap of ROI: resample MARKETS, not legs."""
    by_market = collections.defaultdict(list)
    for r in rows:
        by_market[r["marketId"]].append(r)
    keys = list(by_market)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        pick = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
        cost = pnl = 0.0
        for k in pick:
            for r in by_market[k]:
                cost += r["simulatedPositionSize"] or 0
                pnl += r["realizedPnl"] or 0
        if cost:
            out.append(100.0 * pnl / cost)
    out.sort()
    if not out:
        return None
    return [round(out[int(0.025 * len(out))], 1), round(out[int(0.975 * len(out))], 1)]


SUPPRESSED = []


print("[basis EXIT: win% and be% are both taken on realizedPnl > 0 per leg (be% = the entry-price breakeven that win% is compared against); level = one leg; clock = the leg's own row.]")
def table(rows, keyfn, title, minn=8):
    """Print one grouped table. Cells with fewer than `minn` legs are NOT printed, which is
    fine as a display choice and a lie as a population claim: on 2026-11-22 the
    FILL-CONFIRMED clip table summed to 299 of 302 legs and $4,506 of $4,676 at risk because
    the 3-leg "$40-99" cell was suppressed, so its rows could not be reconciled with the
    headline ROI. Every suppressed cell is now declared in a footer line and in the artifact
    (art["suppressed_cells"]) so no reader can mistake a table for the whole population."""
    print(f"\n=== {title} ===")
    print(f"{'cell':16s} {'legs':>5s} {'mkts':>5s} {'cost':>9s} {'pnl':>9s} {'roi%':>7s} "
          f"{'win%':>6s} {'be%':>6s} {'ex-top3':>9s}")
    groups = collections.defaultdict(list)
    for r in rows:
        groups[keyfn(r)].append(r)
    out, dropped = [], []
    for k, v in sorted(groups.items(), key=lambda kv: -(sum(x["realizedPnl"] or 0 for x in kv[1]))):
        if len(v) < minn:
            dropped.extend(v)
            continue
        s = stats(v)
        out.append({"cell": k, **s})
        print(f"{k:16s} {s['n']:5d} {s['markets']:5d} {s['cost']:9.0f} {s['pnl']:9.0f} "
              f"{s['roi_pct'] if s['roi_pct'] is not None else 0:7.1f} "
              f"{s['win_pct']:6.1f} {s['breakeven_win_pct'] or 0:6.1f} {s['ex_top3_pnl']:9.0f}")
    shown = stats([r for r in rows])
    if dropped:
        ds = stats(dropped)
        print(f"{'[suppressed]':16s} {ds['n']:5d} {ds['markets']:5d} {ds['cost']:9.0f} "
              f"{ds['pnl']:9.0f} {ds['roi_pct'] if ds['roi_pct'] is not None else 0:7.1f} "
              f"{ds['win_pct']:6.1f} {ds['breakeven_win_pct'] or 0:6.1f} {ds['ex_top3_pnl']:9.0f}"
              f"   (cells below minn={minn}; shown rows are NOT the whole population)")
        SUPPRESSED.append({"table": title, "minn": minn,
                           "suppressed": ds,
                           "population": {"n": shown["n"], "cost": shown["cost"], "pnl": shown["pnl"]}})
    return out


def main():
    rows = load()
    filled = [r for r in rows if r["fillStatus"] == "filled"]
    print(f"settled deduped legs: {len(rows)}   fill-confirmed: {len(filled)}")

    doc = __doc__ or ""
    art = {"basis": (doc.split("Basis")[1].split("Read-only")[0].strip()
                     if "Basis" in doc and "Read-only" in doc else ""),
           "n_all": len(rows), "n_filled": len(filled)}

    art["filled_by_category"] = table(filled, lambda r: category(r["marketId"]),
                                     "FILL-CONFIRMED by market category")
    art["filled_by_band"] = table(filled, lambda r: band(r["entryPrice"]),
                                  "FILL-CONFIRMED by entry price band")
    art["filled_by_clip"] = table(filled, lambda r: clip(r["simulatedPositionSize"]),
                                  "FILL-CONFIRMED by clip size")
    art["all_by_category"] = table(rows, lambda r: category(r["marketId"]),
                                   "ALL SETTLED by market category (incl. unadjudicated)")
    art["all_by_vertical"] = table(rows, vertical, "ALL SETTLED by vertical")
    art["filled_by_vertical"] = table(filled, vertical, "FILL-CONFIRMED by vertical")

    # --- 2026-11-19: is the loss UNIFORM across the filled class, or concentrated in one
    # price cell? The clip table already says the $100 tier carries it; the band table says
    # the sub-0.10 band is 0 wins. Print the CI on every band cell so the cell that is
    # distinguishable from zero is named, not inferred.
    bands = collections.defaultdict(list)
    for r in filled:
        bands[band(r["entryPrice"])].append(r)
    print("\n=== FILL-CONFIRMED by entry band, with market-clustered CI ===")
    band_ci = []
    for k in sorted(bands):
        v = bands[k]
        if len(v) < 10:
            continue
        s, ci = stats(v), cluster_ci(v)
        band_ci.append({"band": k, **s, "ci95": ci})
        print(f"  {k:10s} n={s['n']:4d} cost=${s['cost']:8.0f} roi={s['roi_pct']:7.1f}% "
              f"win={s['win_pct']:5.1f}% be={s['breakeven_win_pct'] or 0:5.1f}% "
              f"ex-top3={s['ex_top3_roi_pct']:6.1f}% CI {ci}")
    art["filled_by_band_ci"] = band_ci

    # Composition of the sub-0.10 cell: is it the $100 clip wearing a price label?
    penny = bands.get("0.00-0.10", [])
    if penny:
        p100 = [r for r in penny if (r["simulatedPositionSize"] or 0) >= 90]
        rest = [r for r in penny if (r["simulatedPositionSize"] or 0) < 90]
        print(f"\n  sub-0.10 composition: n={len(penny)}  $100-clip={len(p100)} "
              f"(${sum(r['simulatedPositionSize'] or 0 for r in p100):.0f})  "
              f"other={len(rest)} (${sum(r['simulatedPositionSize'] or 0 for r in rest):.0f}, "
              f"pnl ${sum(r['realizedPnl'] or 0 for r in rest):.2f})")
        art["penny_cell"] = {"n": len(penny), "n_100clip": len(p100), "n_other": len(rest),
                             "pnl_other": round(sum(r["realizedPnl"] or 0 for r in rest), 2),
                             "prices": sorted(round(r["entryPrice"], 3) for r in penny)}

    # --- 2026-11-19: ADJUDICABILITY CEILING. Item 2 asks for >=60% of the question-market
    # legs to tape out as filled. Two hard bounds sit above that rule: a leg opened before
    # the L2 corpus existed can never be adjudicated, and a leg on a market the recorder never
    # mapped has no book to read either. Print both, so "unadjudicated" is separated from
    # "unadjudicable" instead of being reported as one unmeasured mass.
    L2_EPOCH_MS = 1788180352649  # 2026-08-31T12:45:52Z, the earliest L2 book on disk
    mapped = set()
    map_path = os.path.join(os.path.dirname(__file__), "..", "data", "l2-asset-map.jsonl")
    if os.path.exists(map_path):
        with open(map_path) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if o.get("marketId"):
                    mapped.add(o["marketId"])
    print(f"\n=== ADJUDICABILITY CEILING (L2 epoch {L2_EPOCH_MS}; asset map {len(mapped)} markets) ===")
    print(f"{'vertical':9s} {'era':5s} {'legs':>5s} {'cost':>8s} {'pnl':>7s} {'adj%':>5s} "
          f"{'mapped%':>7s} {'pnl_provable':>12s}")
    ceilout = []
    for v in ("question", "sports", "esports", "other"):
        for era, pred in (("pre", lambda r: r["openedAt"] < L2_EPOCH_MS),
                          ("post", lambda r: r["openedAt"] >= L2_EPOCH_MS)):
            sub = [r for r in rows if vertical(r) == v and pred(r)]
            if not sub:
                continue
            adj = sum(1 for r in sub if r["fillStatus"] is not None)
            mp = [r for r in sub if r["marketId"] in mapped]
            s = stats(sub)
            prov = round(sum(r["realizedPnl"] or 0 for r in mp), 0)
            ceilout.append({"vertical": v, "era": era, **s, "adjudicated": adj,
                            "adj_pct": round(100.0 * adj / len(sub), 1),
                            "mapped_legs": len(mp),
                            "mapped_pct": round(100.0 * len(mp) / len(sub), 1),
                            "mapped_pnl": prov})
            print(f"{v:9s} {era:5s} {s['n']:5d} ${s['cost']:7.0f} {s['pnl']:+7.0f} "
                  f"{100.0 * adj / len(sub):5.1f} {100.0 * len(mp) / len(sub):7.1f} {prov:+12.0f}")
    art["adjudicability_ceiling"] = ceilout

    # --- 2026-11-19: BOOKING vs VERDICT ORDER. A leg booked before its no-fill verdict
    # existed keeps its PnL; the fill-aware path only zeroes legs it already knows are
    # unfilled. Print the order split, because it decides whether the "measured window" is
    # a book result or a booking artefact. fillResolvedAt is the verdict stamp.
    print("\n=== BOOKING vs VERDICT ORDER (settled, adjudicated) ===")
    order_out = []
    for era, pred in (("pre-oct", lambda r: r["openedAt"] < 1790812800000),
                      ("oct+", lambda r: r["openedAt"] >= 1790812800000)):
        for fs in ("filled", "unfilled"):
            sub = [r for r in rows if pred(r) and r["fillStatus"] == fs]
            if not sub:
                continue
            book_ts = lambda r: r["closedAt"] or r["resolvedAt"] or 0
            late = [r for r in sub if (r.get("fillResolvedAt") or 0) >= book_ts(r)]
            s, sl = stats(sub), stats(late)
            order_out.append({"era": era, "fillStatus": fs, "n": s["n"], "cost": s["cost"],
                              "pnl": s["pnl"], "late_n": sl["n"], "late_pnl": sl.get("pnl")})
            print(f"  {era:8s} {fs:9s} n={s['n']:4d} cost=${s['cost']:8.0f} pnl={s['pnl']:+8.0f}"
                  f"  | verdict-after-booking n={sl['n']:4d} pnl={(sl.get('pnl') or 0):+8.0f}")
    art["booking_vs_verdict"] = order_out




    # Coverage by lane, and by entry vintage -- the number that decides whether a lane's
    # headline PnL is admissible at all. Read straight from PaperTrade, dedupe-free.
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    cov = [{"botId": r[0], "n": r[1], "adj": r[2], "filled": r[3]} for r in con.execute("""
        SELECT botId, COUNT(*), SUM(fillStatus IS NOT NULL), SUM(fillStatus='filled')
        FROM PaperTrade WHERE isDemo=0 AND status IN ('closed','resolved')
          AND realizedPnl IS NOT NULL GROUP BY botId""")]
    for c in cov:
        c["coverage_pct"] = round(100.0 * (c["adj"] or 0) / c["n"], 1) if c["n"] else None
    art["coverage_by_lane"] = cov
    print("\n=== FILL-ADJUDICATION COVERAGE by lane (settled legs) ===")
    for c in cov:
        print(f"  {c['botId']:13s} n={c['n']:5d} adjudicated={c['adj'] or 0:5d} "
              f"({c['coverage_pct']}%) filled={c['filled'] or 0}")

    covw = [dict(zip(("botId", "week", "n", "coverage_pct"), r)) for r in con.execute("""
        SELECT botId, strftime('%Y-%m-%d', openedAt/1000, 'unixepoch') wk, COUNT(*),
               ROUND(100.0*SUM(fillStatus IS NOT NULL)/COUNT(*),1)
        FROM PaperTrade WHERE isDemo=0 AND openedAt > (strftime('%s','now','-15 days')*1000)
        GROUP BY botId, wk ORDER BY wk DESC, botId""")]
    art["coverage_recent_by_week"] = covw
    print("\n=== COVERAGE, entry vintage, last 15d ===")
    for c in covw:
        print(f"  {c['week']} {c['botId']:13s} n={c['n']:4d} cov={c['coverage_pct']}%")
    con.close()

    # --- 2026-11-30: FILL FRESHNESS by vertical. The filled book's loss (question -50.4%,
    # esports -53.9%) is measured on legs whose verdicts stopped arriving, while the live
    # flow (sports, $10 clips) is +45.8% but tail-carried. A class whose newest verdict is
    # 8 days old is not "still losing" -- it is FROZEN, and no forward evidence is accruing
    # on it. Print the newest verdict timestamp per vertical so a stale cohort cannot be
    # read as current flow, and so "the loss is still being booked" is falsifiable.
    import datetime as _dt
    fresh = {}
    for r in filled:  # the class we can PROVE we held; where does its evidence accrue?
        v = vertical(r)
        ts = max(r["closedAt"] or 0, r["resolvedAt"] or 0)
        d = fresh.setdefault(v, {"legs": 0, "pnl": 0.0, "newest": 0, "legs_7d": 0, "pnl_7d": 0.0})
        d["legs"] += 1
        d["pnl"] += r["realizedPnl"] or 0
        d["newest"] = max(d["newest"], ts)
    now_ms = max((max(r["closedAt"] or 0, r["resolvedAt"] or 0) for r in rows), default=0)
    for v, d in fresh.items():
        sub7 = [r for r in filled if vertical(r) == v and
                max(r["closedAt"] or 0, r["resolvedAt"] or 0) >= now_ms - 7 * 86400000]
        d["legs_7d"] = len(sub7)
        d["pnl_7d"] = round(sum(r["realizedPnl"] or 0 for r in sub7), 2)
        o7 = sorted((r["realizedPnl"] or 0 for r in sub7), reverse=True)
        d["ex3_7d"] = round(sum(o7[3:]), 2) if len(o7) > 3 else None
    print("\n=== FILL FRESHNESS by vertical (FILL-CONFIRMED legs; newest verdict vs book clock) ===")
    ff_out = []
    for v, d in sorted(fresh.items(), key=lambda kv: -kv[1]["legs"]):
        age_d = (now_ms - d["newest"]) / 86400000.0 if d["newest"] else None
        rec = {"vertical": v, "legs": d["legs"], "pnl": round(d["pnl"], 2),
               "newest_verdict": (_dt.datetime.utcfromtimestamp(d["newest"] / 1000)
                                  .strftime("%Y-%m-%dT%H:%MZ") if d["newest"] else None),
               "age_days": round(age_d, 1) if age_d is not None else None,
               "legs_7d": d["legs_7d"], "pnl_7d": d["pnl_7d"], "ex_top3_pnl_7d": d["ex3_7d"]}
        ff_out.append(rec)
        print(f"  {v:9s} legs={d['legs']:4d} pnl={d['pnl']:+9.0f} newest={rec['newest_verdict']} "
              f"age={rec['age_days']}d  last7d: legs={d['legs_7d']:3d} pnl={d['pnl_7d']:+8.2f} "
              f"ex-top3={d['ex3_7d']}")
    art["fill_freshness"] = ff_out

    # hold time needs settlement timestamps
    for r in rows:
        ts = r["closedAt"] or r["resolvedAt"]
        r["_hold"] = ((ts - r["openedAt"]) / 86400000.0) if ts and r["openedAt"] else None
    art["filled_by_hold"] = table(filled, lambda r: hold_bucket(r["_hold"]),
                                  "FILL-CONFIRMED by holding time")

    # CI on anything that looks positive in the filled class
    print("\n=== market-clustered 95% CI on FILL-CONFIRMED cells ===")
    ci_out = []
    for label, subset in (("filled:ALL", filled),
                          ("filled:ex-$100-clip",
                           [r for r in filled if (r["simulatedPositionSize"] or 0) < 90]),
                          ("filled:sports", [r for r in filled if vertical(r) == "sports"]),
                          ("filled:sports ex-top3",
                           sorted([r for r in filled if vertical(r) == "sports"],
                                  key=lambda r: -(r["realizedPnl"] or 0))[3:]),
                          ("filled:question", [r for r in filled if vertical(r) == "question"]),
                          ("filled:esports", [r for r in filled if vertical(r) == "esports"])):
        if len(subset) >= 20:
            ci = cluster_ci(subset)
            s = stats(subset)
            ci_out.append({"cell": label, "n": s["n"], "roi_pct": s["roi_pct"], "ci95": ci})
            print(f"  {label:22s} n={s['n']:4d} roi={s['roi_pct']:7.1f}%  CI {ci}")
    art["filled_ci"] = ci_out

    # --- 2026-11-28: TAIL DEPENDENCE of the ex-$100 sign flip. 11-27 read -2.2% on this
    # class; today it reads positive. A positive built on three legs is not a repair, so
    # print the class with ex-top-1/3/5 AND each of them with its own CI before anyone
    # reads the flip as "the ordinary book is healthy".
    sub100 = [r for r in filled if (r["simulatedPositionSize"] or 0) < 90]
    ordered100 = sorted(sub100, key=lambda r: -(r["realizedPnl"] or 0))
    print("\n=== ex-$100 FILLED: tail dependence of the sign ===")
    tail_out = {}
    for k in (0, 1, 3, 5, 10):
        sub = ordered100[k:]
        if len(sub) < 20:
            continue
        s = stats(sub)
        tail_out[f"ex_top{k}"] = {"n": s["n"], "cost": s["cost"], "pnl": s["pnl"],
                                  "roi_pct": s["roi_pct"], "ci95": cluster_ci(sub)}
        print(f"  ex-top{k:<2d} n={s['n']:4d} cost=${s['cost']:8.0f} pnl={s['pnl']:+8.0f} "
              f"roi={s['roi_pct']:7.1f}%  CI {tail_out[f'ex_top{k}']['ci95']}")
    print("  largest contributors in the class:")
    for r in ordered100[:5]:
        print(f"    {str(r['marketId'])[:34]:34s} px={r['entryPrice']:6.3f} "
              f"clip=${(r['simulatedPositionSize'] or 0):6.2f} pnl={r['realizedPnl']:+8.2f}")
    art["filled_ex100_tail"] = tail_out

    # --- 2026-11-28: the $100-tier FORWARD CLOCK (approved item 3's refutation sample:
    # a forward 40-leg $100-tier sample earning >= the sub-$40 tiers). Read by ENTRY
    # vintage since the approval, all statuses, so "how many of the 40 exist yet" is a
    # count of decisions made, not of settlements received.
    APPROVAL_MS = 1794422460000  # 2026-11-11T18:41:00Z (verify: date -u -r 1794422460)
    con2 = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    fwd = [dict(zip(("botId", "status", "fillStatus", "n", "cost", "pnl"), r)) for r in con2.execute("""
        SELECT botId, status, COALESCE(fillStatus,'none'), COUNT(*),
               ROUND(SUM(simulatedPositionSize),2),
               ROUND(SUM(CASE WHEN status IN ('closed','resolved') THEN realizedPnl ELSE 0 END),2)
        FROM PaperTrade WHERE isDemo=0 AND openedAt >= ? AND simulatedPositionSize >= 90
        GROUP BY botId, status, COALESCE(fillStatus,'none') ORDER BY 1,3 DESC""", (APPROVAL_MS,))]
    con2.close()
    print("\n=== $100-TIER FORWARD CLOCK since approval (entry vintage >= 2026-11-11T18:41Z) ===")
    tot_open = tot_filled = 0
    for f in fwd:
        print(f"  {f['botId']:13s} status={f['status']:<9s} fill={f['fillStatus']:<9s} "
              f"n={f['n']:4d} cost=${f['cost'] or 0:8.0f} pnl={f['pnl'] or 0:+8.2f}")
        if f["status"] == "open":
            tot_open += f["n"]
        elif f["fillStatus"] == "filled":
            tot_filled += f["n"]
    print(f"  -> refutation sample: {tot_filled} FILLED settled of 40 (item 3), "
          f"{tot_open} still open")
    art["clip_100_forward_clock"] = {"rows": fwd, "open": tot_open,
                                     "filled_settled": tot_filled, "approval_ms": APPROVAL_MS}

    # --- 2026-11-28: WHICH approved fix would have removed the post-approval $100 clips?
    # Two fixes are approved: the 2->24h TTR floor (minTimeToResolutionHours, GLOBAL gate,
    # live value 2) and the $25 clip cap (withdrawn as a second fix on 11-21: its residual
    # after the floor was profitable). So the tenor of these legs decides which one binds.
    con3 = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con3.row_factory = sqlite3.Row
    legs100 = [dict(r) for r in con3.execute("""
        SELECT id, marketId, status, fillStatus, entryPrice, simulatedPositionSize,
               realizedPnl, openedAt FROM PaperTrade
        WHERE isDemo=0 AND openedAt >= ? AND simulatedPositionSize >= 90""", (APPROVAL_MS,))]
    ten = {"2-24h": [], ">=24h": [], "unknown": []}
    for leg in legs100:
        row = con3.execute(
            "SELECT timeToResolution, collectedAt FROM MarketSnapshot WHERE marketId=? "
            "AND collectedAt<=? AND timeToResolution IS NOT NULL "
            "ORDER BY collectedAt DESC LIMIT 1",
            (leg["marketId"], leg["openedAt"] + 15 * 60_000)).fetchone()
        ttr = None
        if row is not None and (leg["openedAt"] - (row["collectedAt"] or 0)) <= 86400000:
            ttr = float(row["timeToResolution"])
        if ttr is None:
            ten["unknown"].append(leg)
        elif ttr < 24:
            ten["2-24h"].append(leg)
        else:
            ten[">=24h"].append(leg)
    con3.close()
    print("\n=== $100-tier post-approval legs: tenor at entry (does the floor or the cap bind?) ===")
    ten_out = {}
    for k, v in ten.items():
        settled = [r for r in v if r["status"] != "open"]
        # Named tf, not `filled`: the module-level `filled` list is the FILL-CONFIRMED
        # population, and rebinding it here left it holding the LAST bucket's legs for every
        # block below (measured 2026-12-08: the maker-rebate block printed nothing because
        # this line had left `filled` as the empty "unknown" bucket).
        tf = [r for r in settled if r["fillStatus"] == "filled"]
        cost = sum(r["simulatedPositionSize"] or 0 for r in tf)
        pnl = sum(r["realizedPnl"] or 0 for r in settled)
        ten_out[k] = {"legs": len(v), "settled": len(settled), "filled": len(tf),
                      "filled_cost": round(cost, 2), "settled_pnl": round(pnl, 2)}
        print(f"  {k:8s} legs={len(v):3d} settled={len(settled):3d} filled={len(tf):3d} "
              f"filled_cost=${cost:7.0f} settled_pnl={pnl:+8.2f}")
    art["clip_100_tenor_postapproval"] = ten_out

    # --- 2026-12-05: ITEM 2's DECISION RULE IS ARITHMETICALLY UNREACHABLE. The approved rule
    # reads ">=60% of the question-market legs tape out as filled at non-negative ROI". Two
    # hard ceilings sit under it, printed here per lane:
    #   (a) a leg opened before the L2 epoch, or on a market the recorder never mapped, can
    #       never receive a fill verdict -- so 60% is only attainable if the bookable share
    #       of the class is at least 60%;
    #   (b) the class's FORWARD flow is the population a waiting period would accrue on.
    # If attainable coverage < 60%, the rule can never fire however long we wait. That is a
    # different answer from "not enough adjudication yet", and it decides whether item 2 is
    # a waiting period or a closed question.
    print("\n=== ITEM 2: can the question class EVER reach the 60% fill-adjudication gate? ===")
    item2 = {}
    for lane in ("BANKROLL_200", "STANDARD"):
        q = [r for r in rows if r["botId"] == lane and vertical(r) == "question"]
        if not q:
            continue
        post = [r for r in q if r["openedAt"] >= L2_EPOCH_MS]
        mappedq = [r for r in post if r["marketId"] in mapped]
        stampedq = [r for r in q if r["fillStatus"] is not None]
        byfs = {}
        for r in q:
            k = r["fillStatus"] or "null"
            d = byfs.setdefault(k, {"n": 0, "cost": 0.0, "pnl": 0.0})
            d["n"] += 1
            d["cost"] += r["simulatedPositionSize"] or 0
            d["pnl"] += r["realizedPnl"] or 0
        for d in byfs.values():
            d["cost"], d["pnl"] = round(d["cost"], 2), round(d["pnl"], 2)
            d["roi_pct"] = round(100.0 * d["pnl"] / d["cost"], 1) if d["cost"] else None
        rec = {"legs": len(q), "cost": round(sum(r["simulatedPositionSize"] or 0 for r in q), 2),
               "pnl": round(sum(r["realizedPnl"] or 0 for r in q), 2),
               "by_fill_status": byfs,
               "post_epoch": len(post), "mapped": len(mappedq), "stamped": len(stampedq),
               "attainable_coverage_pct": round(100.0 * len(mappedq) / len(q), 1) if q else None,
               "stamped_pct": round(100.0 * len(stampedq) / len(q), 1) if q else None}
        item2[lane] = rec
        print(f"  {lane:13s} question legs={len(q):5d} cost=${rec['cost']:9.0f} pnl={rec['pnl']:+9.0f}")
        print(f"    by fillStatus: " + "  ".join(
            f"{k} n={v['n']} pnl={v['pnl']:+.0f}" for k, v in sorted(byfs.items(), key=lambda kv: -kv[1]["n"])))
        print(f"    post-L2={len(post)}  on-mapped-market={len(mappedq)}  stamped={len(stampedq)}"
              f"  -> attainable coverage {rec['attainable_coverage_pct']}% (gate 60%)")
    art["item2_question_gate"] = item2

    # --- 2026-12-05: FORWARD FLOW by lane x vertical, entry vintage. How many legs of each
    # class were DECIDED in the last 7/30 days, regardless of settlement status -- because a
    # class with no forward flow cannot accrue the evidence a gate needs. Read from PaperTrade
    # directly (no dedupe: this is a decision counter, not a position book).
    con4 = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con4.row_factory = sqlite3.Row
    flow_rows = [dict(r) for r in con4.execute("""
        SELECT id, botId, marketId, openedAt, simulatedPositionSize, status, fillStatus
        FROM PaperTrade WHERE isDemo=0 AND openedAt > (strftime('%s','now','-30 days')*1000)""")]
    con4.close()
    now_ms = max((r["openedAt"] for r in flow_rows), default=0)
    print("\n=== FORWARD FLOW (legs DECIDED per lane x vertical; entry vintage) ===")
    flow_out = {}
    for lane in ("BANKROLL_200", "STANDARD"):
        for win, days in (("7d", 7), ("30d", 30)):
            sub = [r for r in flow_rows if r["botId"] == lane and r["openedAt"] >= now_ms - days * 86400000]
            if not sub:
                continue
            vc = collections.Counter(vertical(r) for r in sub)
            cost = round(sum(r["simulatedPositionSize"] or 0 for r in sub), 2)
            adj = sum(1 for r in sub if r["fillStatus"] is not None)
            rec = {"legs": len(sub), "cost": cost, "adjudicated": adj,
                   "per_week": round(len(sub) / (days / 7.0), 1),
                   "by_vertical": dict(vc)}
            flow_out[f"{lane}:{win}"] = rec
            print(f"  {lane:13s} {win:3s} legs={len(sub):4d} (${cost:7.0f})  {rec['per_week']:5.1f}/wk"
                  f"  adj={adj:4d}  " + " ".join(f"{k}={v}" for k, v in vc.most_common(6)))
    q7 = flow_out.get("BANKROLL_200:7d", {}).get("by_vertical", {}).get("question", 0) + \
         flow_out.get("STANDARD:7d", {}).get("by_vertical", {}).get("question", 0)
    if q7:
        rec_years = 300 / (q7 / 7.0 * 52)
        flow_out["question_weeks_to_300_legs"] = round(rec_years * 52, 1)
        print(f"  -> question-class forward flow {q7} legs/7d -> {rec_years:.1f} years to 300 legs"
              f" (the booth's own gate size)")
    else:
        flow_out["question_weeks_to_300_legs"] = None
        print("  -> question-class forward flow is ZERO legs/7d: the gate can never accrue")
    art["forward_flow"] = flow_out

    # --- 2026-12-08: VENUE CHANGE PROBE (Polymarket Protocol V2). docs.polymarket.com/changelog
    # (2026-12-01): new crypto/finance/commodities/weather markets from 2026-12-01 14:00 EST use
    # Polymarket Protocol V2, and "major sports leagues' future-game markets will begin being
    # created on December 2". A protocol migration is the one class of venue change that can stop
    # the BOOK rather than the strategy: if resolution or booking broke on V2 markets, every
    # research read downstream freezes while each lane still looks healthy. So print, by era, how
    # many legs were opened and how many have RESOLVED -- a V2 break shows up as a resolution
    # rate that collapses on the newer cohort, not as an error.
    V2_EPOCH_MS = 1796151600000  # 2026-12-01T19:00:00Z = 14:00 EST, the V2 cutover
    print("\n=== VENUE CHANGE PROBE: Polymarket Protocol V2 cutover (2026-12-01T19:00Z) ===")
    con5 = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con5.row_factory = sqlite3.Row
    v2rows = [dict(r) for r in con5.execute("""
        SELECT id, marketId, status, fillStatus, openedAt, resolvedAt
        FROM PaperTrade WHERE isDemo=0 AND openedAt >= (strftime('%s','now','-16 days')*1000)""")]
    con5.close()
    print(f"{'era':7s} {'legs':>5s} {'resolved':>9s} {'open':>5s} {'adj%':>6s} {'filled':>7s}")
    v2_out = []
    for era, pred in (("pre-V2", lambda r: r["openedAt"] < V2_EPOCH_MS),
                      ("V2+", lambda r: r["openedAt"] >= V2_EPOCH_MS)):
        sub = [r for r in v2rows if pred(r)]
        if not sub:
            continue
        res = sum(1 for r in sub if r["status"] == "resolved")
        opn = sum(1 for r in sub if r["status"] == "open")
        adj = sum(1 for r in sub if r["fillStatus"] is not None)
        fil = sum(1 for r in sub if r["fillStatus"] == "filled")
        closed = len(sub) - opn
        rec = {"era": era, "legs": len(sub), "resolved": res, "open": opn,
               "resolved_pct": round(100.0 * res / len(sub), 1),
               "resolved_of_closed_pct": round(100.0 * res / closed, 1) if closed else None,
               "adj_pct": round(100.0 * adj / len(sub), 1), "filled": fil,
               "tokens": collections.Counter(category(r["marketId"]) for r in sub).most_common(6)}
        v2_out.append(rec)
        print(f"{era:7s} {rec['legs']:5d} {res:4d} ({rec['resolved_pct']:4.1f}%) {opn:5d} "
              f"{rec['adj_pct']:6.1f} {fil:7d}   " + " ".join(f"{k}={v}" for k, v in rec["tokens"]))
    art["venue_change_probe_v2"] = v2_out

    # --- 2026-12-08: MAKER REBATE vs TAKER FEE at the PUBLISHED schedule. The 2026-11-20 change
    # (docs.polymarket.com/changelog) replaced daily market-wide maker pools with VOLUME TIERS
    # paying 3/7/10/15% of the taker fee the eligible maker fills generate -- the kind of change
    # that reads as "a maker lane now pays for itself". Price it on this book before anyone acts:
    # rebate = tier * fee_law, fee_law = cost * rate * (1 - p) for the entry (see
    # scripts/profit-fee-category.py for the derivation and the category table read 2026-12-07:
    # Sports/Finance/Tech/elections/Other 0.05, non-election Politics/Economics/Culture/Weather
    # 0.01, Geopolitics 0). A maker also EARNS the half-spread instead of paying it, which is the
    # real prize -- but it requires the fill, and item 1 already failed on fill scarcity.
    RATE = {"sports": 0.05, "esports": 0.05, "other": 0.05, "question": 0.01}
    print("\n=== MAKER REBATE (2026-11-20 volume tiers) vs TAKER FEE on the filled book ===")
    reb = {}
    for v in ("sports", "esports", "other", "question"):
        sub = [r for r in filled if vertical(r) == v]
        if not sub:
            continue
        cost = sum(r["simulatedPositionSize"] or 0 for r in sub)
        pnl = sum(r["realizedPnl"] or 0 for r in sub)
        fee = sum((r["simulatedPositionSize"] or 0) * RATE[v] * (1.0 - (r["entryPrice"] or 0))
                  for r in sub if r["entryPrice"] and 0 < r["entryPrice"] < 1)
        reb[v] = {"n": len(sub), "cost": round(cost, 2), "pnl": round(pnl, 2),
                  "fee_usd": round(fee, 2), "rebate_3pct": round(0.03 * fee, 2),
                  "rebate_15pct": round(0.15 * fee, 2),
                  "rebate_15pct_pct_of_cost": round(100.0 * 0.15 * fee / cost, 2) if cost else None}
        print(f"  {v:9s} n={len(sub):4d} cost=${cost:7.0f} fee(entry)=${fee:6.2f} "
              f"rebate@3%=${0.03 * fee:5.2f}  rebate@15%=${0.15 * fee:5.2f} "
              f"({100.0 * 0.15 * fee / cost if cost else 0:.2f}% of cost)")
    art["maker_rebate_vs_fee"] = reb

    # --- 2026-12-09: VENUE CARRY PROBE -- Polymarket Holding Rewards. The 2026-12-09 changelog
    # raised the rate 3.25% -> 5% annualized on POSITION VALUE in a FIXED eligible-event list
    # (help.polymarket.com/en/articles/13364459): 2028 US president/nominee/party, the 2026
    # midterms, five "leader out before 2027" markets, Russia-Ukraine ceasefire before 2027, and
    # the 2026 crypto price-ladder events. A rate raise reads like free carry; price it against
    # the OPEN book before anything is sized for it. Position value is a mid mark, which this book
    # stores only at entry, so cost is a PROXY (a floor for legs bought below mid, a ceiling above
    # it) -- stated, not netted. Open legs are NOT deduped: duplicate accumulation rows are real
    # positions here, and the endpoint pays on the shares actually held.
    HR_ELIGIBLE = [
        ("us2028", ("presidential-election-winner-2028", "2028-republican-presidential-nominee",
                    "2028-democratic-presidential-nominee", "2028-us-presidential-election")),
        ("midterms26", ("balance-of-power-2026-midterms", "win-the-senate-in-2026",
                        "win-the-house-in-2026")),
        ("leaderout27", ("erdogan-out-before-2027", "zelenskyy-out-as-ukraine-president-before-2027",
                         "netanyahu-out-before-2027", "xi-jinping-out-before-2027",
                         "putin-out-as-president-of-russia-before-2027")),
        ("ceasefire27", ("russia-x-ukraine-ceasefire-before-2027",)),
        ("crypto26", ("what-price-will-bitcoin-hit", "what-price-will-ethereum-hit",
                      "what-price-will-hyperliquid-hit", "what-price-will-solana-hit",
                      "what-price-will-xrp-hit")),
    ]
    HR_ANNUAL = 0.05
    con6 = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    open_rows = [dict(zip(("marketId", "size", "px", "botId"), r)) for r in con6.execute(
        "SELECT marketId, simulatedPositionSize, entryPrice, botId FROM PaperTrade "
        "WHERE isDemo=0 AND status='open'")]
    con6.close()
    open_cost = sum(r["size"] or 0 for r in open_rows)
    print("\n=== VENUE CARRY PROBE: Polymarket Holding Rewards (5%/yr from 2026-12-09) vs OPEN book ===")
    hr_out, hr_cost = [], 0.0
    for lab, pats in HR_ELIGIBLE:
        sub = [r for r in open_rows if any(p in (r["marketId"] or "") for p in pats)]
        c = sum(r["size"] or 0 for r in sub)
        hr_cost += c
        hr_out.append({"family": lab, "legs": len(sub), "cost": round(c, 2),
                       "carry_usd_per_day": round(c * HR_ANNUAL / 365.0, 4)})
        print(f"  {lab:13s} legs={len(sub):3d} cost=${c:8.2f}  carry@5%={c * HR_ANNUAL / 365.0:+.4f}/day")
    share = 100.0 * hr_cost / open_cost if open_cost else 0.0
    print(f"  eligible total ${hr_cost:.2f} of ${open_cost:.2f} open = {share:.1f}%  "
          f"carry ${hr_cost * HR_ANNUAL / 365.0:.4f}/day  (${hr_cost * HR_ANNUAL:.2f}/yr)")
    art["holding_rewards"] = {"annual_rate": HR_ANNUAL, "open_legs": len(open_rows),
                              "open_cost": round(open_cost, 2), "eligible_cost": round(hr_cost, 2),
                              "eligible_share_pct": round(share, 2),
                              "carry_usd_per_day": round(hr_cost * HR_ANNUAL / 365.0, 4),
                              "families": hr_out}

    # --- 2026-12-10: REBATE TIER PROBE -- do Polymarket's reward ladders reach US?
    # Both programs (taker-rebates.md and maker-rebates.md, read 2026-12-10) pay 0% below
    # $200,000 of 30-day WEIGHTED VOLUME, then 10/25/40/50/60% (taker: Gold..Onyx) or
    # 3/7/10/15% (maker: Tier 1..4). wV = size * (1 - p) on FEE-PAYING trades only, so a
    # taker-only book pays fees on every leg and the ladder reads like a rebate on the
    # measured execution leak. Price it on OUR 30-day flow before anyone sizes for it.
    # Two populations, both printed: FILLED legs (trades we can prove happened) and ALL
    # legs (ceiling -- an unfilled/NULL leg may never have traded, so it cannot earn wV).
    TAKER_TIERS = [(200_000, 0.10, "Gold"), (1_000_000, 0.25, "Platinum"),
                   (4_000_000, 0.40, "Diamond"), (10_000_000, 0.50, "Obsidian"),
                   (75_000_000, 0.60, "Onyx")]
    MAKER_TIERS = [(200_000, 0.03, "T1"), (1_000_000, 0.07, "T2"),
                   (4_000_000, 0.10, "T3"), (10_000_000, 0.15, "T4")]

    def fee_rate(r):
        return RATE[vertical(r)] if r.get("entryPrice") else 0.0

    def wv(legs):
        return sum((r["simulatedPositionSize"] or 0) * (1.0 - (r["entryPrice"] or 0))
                   for r in legs if r["entryPrice"] and 0 < r["entryPrice"] < 1)

    def taker_fee(legs):
        return sum((r["simulatedPositionSize"] or 0) * fee_rate(r) * (1.0 - (r["entryPrice"] or 0))
                   for r in legs if r["entryPrice"] and 0 < r["entryPrice"] < 1)

    con7 = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con7.row_factory = sqlite3.Row
    rows30 = [dict(r) for r in con7.execute("""
        SELECT botId, marketId, simulatedPositionSize, entryPrice, COALESCE(fillStatus,'none') fs
        FROM PaperTrade WHERE isDemo=0 AND openedAt > (strftime('%s','now','-30 days')*1000)""")]
    con7.close()
    arms = {"30d:filled": [r for r in rows30 if r["fs"] == "filled"],
            "30d:all": rows30}
    print("\n=== REBATE TIER PROBE (Polymarket; 0% below $200k 30-day weighted volume) ===")
    tier_out = {}
    for lab, legs in arms.items():
        cost = sum(r["simulatedPositionSize"] or 0 for r in legs)
        v = wv(legs)
        fee = taker_fee(legs)
        t = next((t for t in TAKER_TIERS if v >= t[0]), None)
        m = next((t for t in MAKER_TIERS if v >= t[0]), None)
        tier_out[lab] = {"legs": len(legs), "cost": round(cost, 2), "wv": round(v, 2),
                         "fee": round(fee, 2), "taker_tier": t[2] if t else "None",
                         "taker_rebate": round(t[1] * fee, 2) if t else 0.0,
                         "maker_tier": m[2] if m else "None",
                         "maker_rebate_on_same_fee": round(m[1] * fee, 2) if m else 0.0,
                         "multiple_to_200k": round(200_000.0 / v, 1) if v else None}
        print(f"  {lab:11s} legs={len(legs):4d} cost=${cost:8.0f} wV=${v:8.0f} "
              f"fee@taker=${fee:7.2f}  taker tier={tier_out[lab]['taker_tier']} "
              f"rebate=${tier_out[lab]['taker_rebate']:6.2f}  "
              f"(Gold needs {tier_out[lab]['multiple_to_200k']}x this flow)")
    art["rebate_tier_probe"] = tier_out

    art["suppressed_cells"] = SUPPRESSED

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        json.dump(art, fh, indent=1)
    print(f"\nartifact -> {os.path.relpath(OUT)}")


if __name__ == "__main__":
    main()
