#!/usr/bin/env python3
"""
profit-clip-queue-read.py -- independent read behind the clip-queue DECISION card
(profit-clip-queue-decision-20261127, shipped as drafts/profit-clip-queue-decision-20261129.md).

READ-ONLY. Opens prisma/dev.db with `mode=ro&immutable=1`: no RuleSet read/write through the
app path, no prisma write, no lock taken from the crons.

WHY IT EXISTS. scripts/profit-band-report.py --v4 E2/E3 prices the pending clip variants, but
its E3 printout labels the blocked-leg PnL column `blk$` (it is PnL, not notional), it does not
print the ex-top-N tail of the POST-rule book, and it does not say whether the blocked legs are
on the Kelly branch the proposed field keys off. This script answers those three, on its own
SQL, so the decision's headline can be re-derived without trusting the instrument that produced
the card.

COST BASIS: cost = PaperTrade.simulatedPositionSize = DOLLARS AT RISK (never px * size).
PnL: realizedPnl where status IN ('closed','resolved') (TR-15 OR), isDemo=0.
Population: 60d, DecisionJournal.ruleSetVersion >= 68, deduped first leg per
(botId,walletAddress,marketId,outcome). CARRIED = fillStatus != 'unfilled' (a position existed;
NULL = unstamped, which carried risk -- 27% of the instrument era could never be stamped).

USAGE
    python3 scripts/profit-clip-queue-read.py               # C-200 carried, 60d, v68+
    python3 scripts/profit-clip-queue-read.py --days 45
    python3 scripts/profit-clip-queue-read.py --both-lanes  # STANDARD beside C-200
"""
import sqlite3
import sys
import time

DB = "prisma/dev.db"
ARGS = sys.argv[1:]
DAYS = 60
if "--days" in ARGS:
    DAYS = int(ARGS[ARGS.index("--days") + 1])
MIN_RULE = 68
SINCE = int((time.time() - DAYS * 86400) * 1000)
HOUR_MS = 3_600_000


def con_ro():
    c = sqlite3.connect("file:%s?mode=ro&immutable=1" % DB, uri=True)
    c.row_factory = sqlite3.Row
    return c


def load(bot, ttr_lag_ms=0):
    """Deduped first leg per (bot|wallet|market|outcome). ttr_lag_ms widens the as-of read."""
    con = con_ro()
    rows = con.execute(
        """
        SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
               p.simulatedPositionSize AS ntl, p.realizedPnl AS pnl, p.status,
               p.openedAt, p.fillStatus, p.closedAt, p.resolvedAt,
               j.ruleSetVersion, j.reasonsJson, j.risksJson
        FROM PaperTrade p
        LEFT JOIN DecisionJournal j ON p.decisionJournalId = j.id
        WHERE p.isDemo = 0 AND p.status IN ('closed','resolved')
          AND p.realizedPnl IS NOT NULL AND p.openedAt >= ?
          AND j.ruleSetVersion >= ? AND p.botId = ?
        ORDER BY p.openedAt ASC
        """,
        (SINCE, MIN_RULE, bot),
    ).fetchall()
    seen, out = set(), []
    for r in rows:
        k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        if not r["entryPrice"] or r["entryPrice"] <= 0:
            continue
        snap = con.execute(
            "select timeToResolution from MarketSnapshot where marketId=? "
            "and collectedAt<=? and timeToResolution is not null "
            "order by collectedAt desc limit 1",
            (r["marketId"], r["openedAt"] + ttr_lag_ms),
        ).fetchone()
        out.append(
            {
                "id": r["id"],
                "wallet": r["walletAddress"],
                "market": r["marketId"],
                "px": r["entryPrice"],
                "ntl": r["ntl"] or 0.0,
                "pnl": r["pnl"] or 0.0,
                "fill": r["fillStatus"],
                "ttr": float(snap["timeToResolution"]) if snap else None,
                "ms": r["openedAt"],
                "rule": r["ruleSetVersion"],
                "reasons": r["reasonsJson"] or "",
            }
        )
    con.close()
    return out


def roi(legs):
    n = sum(l["ntl"] for l in legs)
    return 100.0 * sum(l["pnl"] for l in legs) / n if n else 0.0


def pnl(legs):
    return sum(l["pnl"] for l in legs)


def ntl(legs):
    return sum(l["ntl"] for l in legs)


def ex_top(legs, k):
    return roi(sorted(legs, key=lambda l: -l["pnl"])[k:])


def ts(ms):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(ms / 1000.0))


def _binom(n, k):
    """n choose k without importing math on the 3.9 interpreter path."""
    num, den = 1, 1
    for i in range(k):
        num *= n - i
        den *= i + 1
    return num // den


def blocked(l):
    """The proposed rule: Kelly-path clip >= $60 AND 2 <= ttr < 24h."""
    return l["ntl"] >= 60 and l["ttr"] is not None and 2 <= l["ttr"] < 24


def variants(carried):
    """The queue's live arms priced on ONE population. Includes the $10 levels the cards were
    CORRECTED to (profit-band-clip-rebalance was level-corrected to $10 on 2026-11-24 and
    profit-mainpath-short-tenor-clip proposes $10), so the closure is priced at the card's own
    current level rather than the one in its title."""
    print("\n" + "=" * 88)
    print("VARIANT TABLE -- every queue arm on the same carried legs (block = skip, cap = rescale)")
    print("=" * 88)
    bp, bn = pnl(carried), ntl(carried)
    print("  base: n=%d $%.2f pnl $%+.2f ROI %+.2f%%" % (len(carried), bn, bp, roi(carried)))
    arms = [
        ("block >=$60, ttr 2-24h", lambda l: l["ntl"] >= 60 and _t24(l), 0),
        ("block >=$60, any tenor", lambda l: l["ntl"] >= 60, 0),
        ("block >=$60, ttr >=24h", lambda l: l["ntl"] >= 60 and l["ttr"] is not None and l["ttr"] >= 24, 0),
        ("cap >=$60 at $10, ttr 2-24h", lambda l: l["ntl"] >= 60 and _t24(l), 10),
        ("cap >=$60 at $18, ttr 2-24h", lambda l: l["ntl"] >= 60 and _t24(l), 18),
        ("cap >=$60 at $25, ttr 2-24h", lambda l: l["ntl"] >= 60 and _t24(l), 25),
        ("block px<0.20", lambda l: l["px"] < 0.20, 0),
        ("block px<0.20 & ttr 2-24h", lambda l: l["px"] < 0.20 and _t24(l), 0),
        ("cap px<0.20 at $10 (band card)", lambda l: l["px"] < 0.20, 10),
        ("cap px<0.20 at $18", lambda l: l["px"] < 0.20, 18),
        ("cap px<0.20 at $25", lambda l: l["px"] < 0.20, 25),
    ]
    # LABEL BASIS (2026-11-29): the first column is the number of CARRIED LEGS the arm selects,
    # not a settled-win count -- "hit" was a word that lied about what is printed (its value is
    # len(g), a leg count). Renamed; no number changed.
    print("  %-30s %4s %9s %10s %10s" % ("variant", "legs", "leg pnl", "post ROI", "post pnl"))
    for lab, pred, cap in arms:
        g = [l for l in carried if pred(l)]
        p2 = n2 = 0.0
        for l in carried:
            if pred(l):
                if cap > 0:
                    ns = min(l["ntl"], cap)
                    p2 += l["pnl"] * (ns / l["ntl"]) if l["ntl"] else 0.0
                    n2 += ns
                # block (cap == 0): leg and its cost leave the book
            else:
                p2 += l["pnl"]
                n2 += l["ntl"]
        print("  %-30s %4d %+9.2f %+9.2f%% %+10.2f"
              % (lab, len(g), pnl(g), 100 * p2 / n2 if n2 else 0.0, p2))
    print("  cap arms rescale linearly (paper PnL is linear in size); block arms drop the leg")


def _t24(l):
    return l["ttr"] is not None and 2 <= l["ttr"] < 24


def report(bot):
    print("=" * 88)
    print("%s -- carried book, %dd, v%d+, deduped (cost = dollars at risk)" % (bot, DAYS, MIN_RULE))
    print("=" * 88)
    all_legs = load(bot)
    carried = [l for l in all_legs if l["fill"] != "unfilled"]
    print("  decided %d | intent $%.2f | carried %d ($%.2f = %.1f%%: filled %d, unstamped %d)"
          % (len(all_legs), ntl(all_legs), len(carried), ntl(carried),
             100.0 * ntl(carried) / ntl(all_legs) if ntl(all_legs) else 0,
             sum(1 for l in carried if l["fill"] == "filled"),
             sum(1 for l in carried if l["fill"] is None)))
    print("  carried book: PnL $%+.2f on $%.2f = %+.2f%%  (mixed population %+.2f%%)"
          % (pnl(carried), ntl(carried), roi(carried), roi(all_legs)))
    print("  tail: ex-top1 %+.2f%% | ex-top3 %+.2f%% | ex-top5 %+.2f%% | ex-top10 %+.2f%%"
          % (ex_top(carried, 1), ex_top(carried, 3), ex_top(carried, 5), ex_top(carried, 10)))

    clipped = [l for l in carried if l["ntl"] >= 60]
    print("\n  clip tier >= $60 (carried): n=%d $%.2f pnl $%+.2f = %+.2f%%"
          % (len(clipped), ntl(clipped), pnl(clipped), roi(clipped)))
    for lo, hi, lab in [(0, 24, "ttr 2-24h"), (24, 1e9, "ttr >=24h"), (-1, 2, "ttr <2h / none")]:
        g = [l for l in clipped if l["ttr"] is not None and lo <= l["ttr"] < hi] \
            if lo >= 0 else [l for l in clipped if l["ttr"] is None or l["ttr"] < 2]
        if g:
            print("    %-14s n=%2d $%7.2f pnl $%+8.2f  ROI %+7.2f%%  wins %d"
                  % (lab, len(g), ntl(g), pnl(g), roi(g), sum(1 for l in g if l["pnl"] > 0)))

    blk = [l for l in carried if blocked(l)]
    if not blk:
        print("\n  BLOCKED CLASS: none in window")
        return carried, blk
    print("\n  BLOCKED CLASS (>= $60 & ttr 2-24h): n=%d $%.2f pnl $%+.2f = %+.2f%% | wins %d/%d"
          % (len(blk), ntl(blk), pnl(blk), roi(blk),
             sum(1 for l in blk if l["pnl"] > 0), len(blk)))
    print("  %-11s %-9s %-6s %-6s %-5s %9s %6s  %s"
          % ("openedAt", "market", "clip", "px", "ttr_h", "pnl", "rule", "reasons (first 90)"))
    for l in sorted(blk, key=lambda x: x["ms"]):
        print("  %-11s %-9s %-6.2f %-6.3f %-5s %+9.2f %6s  %s"
              % (ts(l["ms"]), l["market"][:9], l["ntl"], l["px"],
                 ("%.1f" % l["ttr"]) if l["ttr"] is not None else "?", l["pnl"], l["rule"],
                 (l["reasons"][:90]).replace("\n", " ")))

    kept = [l for l in carried if not blocked(l)]
    print("\n  POST-RULE BOOK: n=%d $%.2f pnl $%+.2f = %+.2f%%"
          % (len(kept), ntl(kept), pnl(kept), roi(kept)))
    print("  post tail: ex-top1 %+.2f%% | ex-top3 %+.2f%% | ex-top5 %+.2f%% | ex-top10 %+.2f%%"
          % (ex_top(kept, 1), ex_top(kept, 3), ex_top(kept, 5), ex_top(kept, 10)))
    top = max(carried, key=lambda l: l["pnl"])
    print("  biggest kept single leg: %s %s +$%.2f (ttr %s h, clip $%.2f) -- %.1f%% of post pnl"
          % (top["market"][:14], ts(top["ms"]), top["pnl"],
             ("%.1f" % top["ttr"]) if top["ttr"] is not None else "?", top["ntl"],
             100.0 * top["pnl"] / pnl(kept) if pnl(kept) else 0))

    # scope check: is the class on the Kelly branch, and how much flow does it touch?
    print("\n  SCOPE CHECK (the field keys on the SIZER BRANCH, not on price):")
    exact = sum(1 for l in blk if abs(l["ntl"] - 100) < 0.01)
    print("    clips exactly $100 (the kellyMaxSizeUsd=100 cap): %d of %d"
          % (exact, len(blk)))
    print("    clips >= $60 but < $100: %d | >= $100: %d"
          % (sum(1 for l in blk if l["ntl"] < 100), sum(1 for l in blk if l["ntl"] >= 100)))
    stt = sum(1 for l in blk if "short_ttr" in l["reasons"] or "short-TTR" in l["reasons"])
    print("    legs whose journal names the short_ttr lane: %d of %d (the field excludes the lane)"
          % (stt, len(blk)))
    days = DAYS
    print("    blocked flow: %.3f legs/day, $%.2f/day of carried risk"
          % (len(blk) / days, ntl(blk) / days))

    # mechanism: is the defect the BAND or the SIZE on the band?
    print("\n  MECHANISM -- block the same class split by price, then the cheap band by clip tier:")
    for lab, g in [("px < 0.20", [l for l in blk if l["px"] < 0.20]),
                   ("px >= 0.20", [l for l in blk if l["px"] >= 0.20])]:
        if g:
            w = sum(1 for l in g if l["pnl"] > 0)
            mp = sum(l["px"] for l in g) / len(g)
            # under fair pricing (hit == p) the chance of observing <= w wins in n
            pf = sum(_binom(len(g), k) * mp ** k * (1 - mp) ** (len(g) - k) for k in range(w + 1))
            print("    %-11s n=%2d wins %d | mean px %.3f | pnl $%+8.2f | P(<=%d wins | fair) = %.3f"
                  % (lab, len(g), w, mp, pnl(g), w, pf))
    cheap = [l for l in carried if l["px"] < 0.20]
    for lo, hi, lab in [(0, 15, "clip <$15"), (15, 60, "clip $15-60"), (60, 1e9, "clip >=$60")]:
        g = [l for l in cheap if lo <= l["ntl"] < hi]
        if g:
            print("    cheap band, %-10s n=%3d $%7.2f pnl $%+8.2f ROI %+7.2f%%"
                  % (lab, len(g), ntl(g), pnl(g), roi(g)))

    # firing population: the field sees INTENTS, not carried legs. Price both.
    firing = [l for l in all_legs if blocked(l)]
    print("\n  FIRING POPULATION (intents, incl. void-unfilled -- what the field actually sees):")
    print("    n=%d ($%.2f, %.3f legs/day) | carried subset n=%d | void-unfilled %d"
          % (len(firing), ntl(firing), len(firing) / DAYS, len(blk),
             sum(1 for l in firing if l["fill"] == "unfilled")))
    if firing:
        print("    clip range $%.2f-$%.2f | px range %.3f-%.3f | mean ttr %.1fh"
              % (min(l["ntl"] for l in firing), max(l["ntl"] for l in firing),
                 min(l["px"] for l in firing), max(l["px"] for l in firing),
                 sum(l["ttr"] or 0 for l in firing) / len(firing)))
    kept_all = [l for l in all_legs if not blocked(l)]
    print("    MIXED (intent) book before: n=%d pnl $%+.2f on $%.2f = %+.2f%%  ->  after: n=%d "
          "pnl $%+.2f on $%.2f = %+.2f%%"
          % (len(all_legs), pnl(all_legs), ntl(all_legs), roi(all_legs), len(kept_all),
             pnl(kept_all), ntl(kept_all), roi(kept_all)))
    print("    $100 carried tier after: n=%d $%.2f pnl $%+.2f = %+.2f%%"
          % (len([l for l in carried if l["ntl"] >= 100 and not blocked(l)]),
             ntl([l for l in carried if l["ntl"] >= 100 and not blocked(l)]),
             pnl([l for l in carried if l["ntl"] >= 100 and not blocked(l)]),
             roi([l for l in carried if l["ntl"] >= 100 and not blocked(l)])))

    # late-stamped class: fillStatus='unfilled' but PnL != 0 (the 2026-11-29 defect,
    # commit c044e8fc) -- these legs DID hold a position, so the block's value is a FLOOR.
    late = [l for l in all_legs if l["fill"] == "unfilled" and abs(l["pnl"]) > 0.001]
    late_blk = [l for l in late if blocked(l)]
    print("\n  LATE-STAMPED SENSITIVITY (unfilled stamp, nonzero PnL -- legs that DID trade):")
    print("    late-stamped %d legs, pnl $%+.2f | of these in the blocked class: %d legs, $%+.2f"
          % (len(late), pnl(late), len(late_blk), pnl(late_blk)))
    if late_blk:
        carried_plus = carried + late_blk
        kept_plus = [l for l in carried_plus if not blocked(l)]
        print("    if they count as carried: base book %+.2f%% (n=%d $%.2f) -> post %+.2f%% "
              "(blocked $%+.2f)"
              % (roi(carried_plus), len(carried_plus), ntl(carried_plus), roi(kept_plus),
                 pnl(late_blk)))

    # boundary / as-of sensitivity
    lag = load(bot, ttr_lag_ms=15 * 60 * 1000)
    lag_carried = [l for l in lag if l["fill"] != "unfilled"]
    blk_lag = [l for l in lag_carried if blocked(l)]
    same_ids = {l["id"] for l in blk} == {l["id"] for l in blk_lag}
    print("\n  TTR AS-OF SENSITIVITY: last snapshot <= openedAt vs <= openedAt+15m: %s "
          "(n %d -> %d, pnl $%+.2f -> $%+.2f)"
          % ("IDENTICAL set" if same_ids else "SET DIFFERS", len(blk), len(blk_lag),
             pnl(blk), pnl(blk_lag)))
    near = [l for l in carried if l["ntl"] >= 60 and l["ttr"] is not None
            and 24 <= l["ttr"] < 30]
    if near:
        print("  BOUNDARY: clips >= $60 with ttr in [24,30h): n=%d pnl $%+.2f (must NOT be blocked)"
              % (len(near), pnl(near)))
    return carried, blk


def main():
    print("[basis EXIT: realizedPnl on the closed/resolved leg; cost = simulatedPositionSize]")
    print("[rule under test: skip C-200 Kelly-path copies with clip >= $60 and 2 <= ttr < 24h]")
    carried, _ = report("BANKROLL_200")
    variants(carried)
    if "--both-lanes" in ARGS:
        report("STANDARD")


if __name__ == "__main__":
    main()
