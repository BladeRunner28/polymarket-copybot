#!/usr/bin/env python3
"""
Vertical / entry-hour ROI reads with MARKET-CLUSTERED bootstrap CIs.

WHY THIS FILE EXISTS: the 2026-12-05 C-200 daily report proposed two changes that both
rest on "this pocket loses money" -- blacklisting the dota2 vertical for C-200, and
gating an overnight+13:00 ET entry block. A per-leg ROI with no CI cannot separate a
-$580 pocket from a fat-tail accident, and legs inside one market are not independent,
so the resample unit is the MARKET, not the leg.

COST BASIS: cost = simulatedPositionSize (DOLLARS at risk), never size x entryPrice.

Usage (project root):
    python3 scripts/vertical-bootstrap.py                 # all-time + last 30 settled days
    python3 scripts/vertical-bootstrap.py --since 2026-11-03 --until 2026-12-02
    python3 scripts/vertical-bootstrap.py --bot STANDARD

Read-only: opens the DB immutable-style, writes nothing.
"""
import random
import sqlite3
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")

DB = "prisma/dev.db"
BOOT = 4000


def arg(name, default=None):
    a = sys.argv[1:]
    if name in a:
        i = a.index(name)
        if i + 1 < len(a):
            return a[i + 1]
    return default


BOT = arg("--bot", "BANKROLL_200")
SINCE = arg("--since", None)
UNTIL = arg("--until", None)
SEED = int(arg("--seed", "20261205"))

ESPORT_PREFIX = ("dota2", "cs2", "csgo", "lol-", "val-")


def vertical(mid):
    m = mid or ""
    if m.startswith("dota2"):
        return "dota2"
    if m.startswith(ESPORT_PREFIX):
        return "esports-other"
    for p in ("nba-", "nfl-", "nhl-", "mlb-", "wnba-"):
        if m.startswith(p):
            return "big4-sports"
    for p in ("cbb-", "cfb-", "ucl-", "epl-", "atp-", "wta-", "col-", "scop-", "ufc-", "itf-", "mls-"):
        if m.startswith(p):
            return "college-tennis-other"
    return "question-event"


def hour_block(ms):
    # entry hour in ET, DST-correct (same clock the calibration script uses)
    if not ms:
        return "unknown"
    h = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).astimezone(ET).hour
    if 1 <= h <= 5:
        return "overnight 01-05 ET"
    if h == 13:
        return "13:00 ET"
    return "other hours"


def load(since, until):
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    q = (
        "SELECT marketId, openedAt, simulatedPositionSize, realizedPnl "
        "FROM PaperTrade WHERE botId=? AND isDemo=0 AND status IN ('closed','resolved') "
        "AND realizedPnl IS NOT NULL"
    )
    p = [BOT]
    if since:
        q += " AND date(COALESCE(closedAt,resolvedAt)/1000,'unixepoch','localtime') >= ?"
        p.append(since)
    if until:
        q += " AND date(COALESCE(closedAt,resolvedAt)/1000,'unixepoch','localtime') <= ?"
        p.append(until)
    rows = con.execute(q, p).fetchall()
    con.close()
    return rows


def boot_ci(legs):
    """Market-clustered bootstrap of ROI = sum(pnl)/sum(cost). legs: list of (market,pnl,cost)."""
    if not legs:
        return None
    by = {}
    for m, pnl, cost in legs:
        e = by.setdefault(m, [0.0, 0.0])
        e[0] += pnl
        e[1] += cost
    keys = sorted(by)
    if len(keys) < 2:
        pnl = sum(v[0] for v in by.values())
        cost = sum(v[1] for v in by.values())
        return (pnl / cost if cost else 0.0, None, None, len(keys))
    rnd = random.Random(SEED)
    n = len(keys)
    draws = []
    for _ in range(BOOT):
        sp = sc = 0.0
        for _ in range(n):
            v = by[keys[rnd.randrange(n)]]
            sp += v[0]
            sc += v[1]
        draws.append(sp / sc if sc else 0.0)
    draws.sort()
    lo = draws[int(0.025 * BOOT)]
    hi = draws[int(0.975 * BOOT) - 1]
    pnl = sum(v[0] for v in by.values())
    cost = sum(v[1] for v in by.values())
    return (pnl / cost if cost else 0.0, lo, hi, n)


def report(title, legs, keyfn):
    groups = {}
    for mid, opened, cost, pnl in legs:
        groups.setdefault(keyfn(mid, opened), []).append((mid, pnl or 0.0, cost or 0.0))
    print("\n%s  (n=%d legs, cost=$%.0f, PnL=$%+.2f)"
          % (title, len(legs), sum(r[2] or 0 for r in legs), sum(r[3] or 0 for r in legs)))
    print("  %-22s %5s %8s %10s %8s %8s %18s %s"
          % ("group", "legs", "markets", "cost$", "PnL$", "ROI%", "ROI 95% CI (clustered)", "ex-top3$"))
    rows = []
    for g, ls in groups.items():
        r, lo, hi, nm = boot_ci(ls)
        pnl = sum(x[1] for x in ls)
        cost = sum(x[2] for x in ls)
        bym = {}
        for m, p, c in ls:
            bym[m] = bym.get(m, 0.0) + p
        top3 = sorted(bym.values(), reverse=True)[:3]
        ex3 = pnl - sum(top3)
        ci = ("[%+.1f%%, %+.1f%%]" % (lo * 100, hi * 100)) if lo is not None else "n/a (1 market)"
        rows.append((r, g, len(ls), nm, cost, pnl, ci, ex3, top3))
        print("  %-22s %5d %8d %10.0f %+8.2f %+8.1f %18s %+8.2f"
              % (g, len(ls), nm, cost, pnl, r * 100, ci, ex3))
        if len(top3) == 3 and sum(top3) > 0:
            print("  %-22s   top-3 markets carry %+.2f of that" % ("", sum(top3)))
    return rows


def main():
    print("vertical-bootstrap — bot=%s since=%s until=%s (basis EXIT: cost=simulatedPositionSize)"
          % (BOT, SINCE or "all-time", UNTIL or "now"))
    print("resample unit = marketId; %d bootstrap draws; seed=%d" % (BOOT, SEED))

    allt = load(None, UNTIL)
    report("ALL-TIME", allt, lambda mid, o: vertical(mid))

    rows = load(SINCE or "2026-11-03", UNTIL)
    report("SINCE %s" % (SINCE or "2026-11-03"), rows, lambda mid, o: vertical(mid))
    report("SINCE %s — by ENTRY hour block (ET)" % (SINCE or "2026-11-03"), rows,
           lambda mid, o: hour_block(o))

    # overlap: dota2 inside the gated hour blocks (so the two proposals are not additive)
    ov = [r for r in rows if vertical(r[0]) == "dota2" and hour_block(r[1]) in ("overnight 01-05 ET", "13:00 ET")]
    print("\nOVERLAP: dota2 legs that also sit in a candidate hour block (since %s): n=%d PnL=$%+.2f"
          % (SINCE or "2026-11-03", len(ov), sum(r[3] or 0 for r in ov)))

    # what the two changes leave behind, on the same settled population
    keep = [r for r in rows if vertical(r[0]) != "dota2" and hour_block(r[1]) in ("other hours", "unknown")]
    print("RESIDUAL after both changes (non-dota2, outside 01-05/13:00 ET): n=%d cost=$%.0f PnL=$%+.2f ROI=%+.2f%%"
          % (len(keep), sum(r[2] or 0 for r in keep), sum(r[3] or 0 for r in keep),
             (100.0 * sum(r[3] or 0 for r in keep) / sum(r[2] or 1 for r in keep))))


if __name__ == "__main__":
    main()
