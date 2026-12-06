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
        "SELECT marketId, openedAt, simulatedPositionSize, realizedPnl, walletAddress, fillStatus "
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
    for rec in legs:
        mid, opened, cost, pnl = rec[:4]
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
        for x in ls:
            m, p = x[0], x[1]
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

    # ---------------------------------------------------------------- HOUR SCAN
    print("\n== HOUR SCAN: all 24 ET entry hours, same window ==")
    print("[24 nominal-95%% tests are EXPECTED to throw ~1.2 false positives. A block is a rule "
          "only if it survives a corrected interval or a pre-registered replication -- not because "
          "it is the worst of 24.]")
    hg = {}
    for rec in rows:
        mid, opened, cost, pnl = rec[:4]
        if not opened:
            continue
        h = datetime.fromtimestamp(opened / 1000.0, tz=timezone.utc).astimezone(ET).hour
        hg.setdefault(h, []).append((mid, pnl or 0.0, cost or 0.0))
    print("  %-5s %5s %9s %9s %8s %20s" % ("hour", "legs", "cost$", "PnL$", "ROI%", "CI95 (nominal)"))
    excl = 0
    for h in sorted(hg):
        ls = hg[h]
        r, lo, hi, nm = boot_ci(ls)
        pnl = sum(x[1] for x in ls)
        cost = sum(x[2] for x in ls)
        if lo is not None and (lo > 0 or hi < 0):
            excl += 1
        print("  %02d:00 %5d %9.0f %+9.2f %+8.1f %20s"
              % (h, len(ls), cost, pnl, (r or 0.0) * 100,
                 "[%+.1f%%,%+.1f%%]" % (lo * 100, hi * 100) if lo is not None else "n/a"))
    print("  cells whose nominal CI excludes zero: %d of %d (expected ~1.2 under the null)"
          % (excl, len(hg)))

    # ------------------------------------------------------- CONCENTRATION / REDUNDANCY
    print("\n== CONCENTRATION + CLIP-COHORT CHECKS (the two ways this is not a rule) ==")

    def dissect(label, legs):
        if not legs:
            print("  %-24s empty" % label)
            return
        pnl = sum(r[3] or 0 for r in legs)
        cost = sum(r[2] or 0 for r in legs)
        print("  %-24s n=%3d cost=$%6.0f pnl=$%+8.2f roi=%+6.1f%%  $/leg=%+.1f"
              % (label, len(legs), cost, pnl, 100 * pnl / cost if cost else 0, pnl / len(legs)))
        byw = {}
        for r in legs:
            byw.setdefault(r[4], []).append(r)
        for w, g in sorted(byw.items(), key=lambda x: sum(y[3] or 0 for y in x[1]))[:4]:
            gp = sum(y[3] or 0 for y in g)
            gc = sum(y[2] or 0 for y in g)
            print("      wallet %-12s n=%3d pnl=$%+8.2f roi=%+6.1f%%"
                  % (w[:12], len(g), gp, 100 * gp / gc if gc else 0))
        print("      wallets=%d, distinct markets=%d" % (len(byw), len({y[0] for y in legs})))
        # does removing the worst wallet kill it? (concentration test)
        for w, g in sorted(byw.items(), key=lambda x: sum(y[3] or 0 for y in x[1]))[:2]:
            kept = [r for r in legs if r[4] != w]
            kp = sum(r[3] or 0 for r in kept)
            kc = sum(r[2] or 0 for r in kept)
            print("      drop %-12s -> n=%3d roi=%+6.1f%%" % (w[:12], len(kept), 100 * kp / kc if kc else 0))
        # redundancy test: is the loss the >=$60 clip class v74/v75 already blocks?
        big = [r for r in legs if (r[2] or 0) >= 60]
        small = [r for r in legs if (r[2] or 0) < 60]
        for lbl, g in (("clip>=$60 (blocked)", big), ("clip<$60 (live)", small)):
            gp = sum(r[3] or 0 for r in g)
            gc = sum(r[2] or 0 for r in g)
            print("      %-20s n=%3d cost=$%6.0f pnl=$%+8.2f roi=%+6.1f%%"
                  % (lbl, len(g), gc, gp, 100 * gp / gc if gc else 0))

    dissect("dota2", [r for r in rows if vertical(r[0]) == "dota2"])
    dissect("overnight 01-05 ET", [r for r in rows if hour_block(r[1]) == "overnight 01-05 ET"])
    dissect("13:00 ET", [r for r in rows if hour_block(r[1]) == "13:00 ET"])
    dissect("other hours", [r for r in rows if hour_block(r[1]) == "other hours"])

    # ------------------------------------------------- LIVENESS OF THE WALLET SET
    # The one decomposition that reframes every "the book loses" claim: which wallets
    # supplied the loss, and are they still being copied? RETIRED = no leg after 11-18.
    print("\n== WALLET-LIVENESS DECOMPOSITION (is the loss in the book we still run?) ==")
    print("[RETIRED = the five wallets whose last open leg is >=7d old and whose window PnL "
          "is negative; LIVE = everyone else. Read the LIVE row as UPPER-BOUND biased -- "
          "dropping losers after the fact is how a +8% is manufactured.]")
    last = {}
    costs = {}
    for rec in rows:
        w = rec[4]
        last[w] = max(last.get(w, 0), rec[1] or 0)
    cutoff_w = max(last.values()) - 7 * 86400000 if last else 0
    neg_old = {w for w, t in last.items() if t < cutoff_w}
    print("  wallets with no leg in the final 7 days of the window: %d of %d"
          % (len(neg_old), len(last)))
    for w in sorted(neg_old, key=lambda w: sum((r[3] or 0) for r in rows if r[4] == w))[:8]:
        g = [r for r in rows if r[4] == w]
        gp = sum(r[3] or 0 for r in g)
        gc = sum(r[2] or 0 for r in g)
        print("    retired %-12s n=%3d cost=$%6.0f pnl=$%+8.2f roi=%+6.1f%% last=%s"
              % (w[:12], len(g), gc, gp, 100 * gp / gc if gc else 0,
                 datetime.fromtimestamp(last[w] / 1000, tz=timezone.utc).astimezone(ET).strftime("%Y-%m-%d")))

    def blockrow(label, legs):
        c = sum(r[2] or 0 for r in legs)
        p = sum(r[3] or 0 for r in legs)
        ci = boot_ci([(r[0], r[3] or 0.0, r[2] or 0.0) for r in legs])
        lo, hi = (ci[1], ci[2]) if ci else (None, None)
        print("  %-26s n=%3d cost=$%6.0f pnl=$%+8.2f roi=%+6.1f%% CI95 %s wallets=%d"
              % (label, len(legs), c, p, 100 * p / c if c else 0,
                 "[%+.1f%% %+.1f%%]" % (lo * 100, hi * 100) if lo is not None else "n/a",
                 len({r[4] for r in legs})))
    blockrow("ALL window", rows)
    blockrow("LIVE wallets (still trading)", [r for r in rows if r[4] not in neg_old])
    blockrow("RETIRED wallets", [r for r in rows if r[4] in neg_old])

    print("  by fill class x liveness (a leg with no print is a bet we never placed):")
    for fc in ("filled", "unfilled", None):
        for lbl, sel in (("LIVE", lambda r: r[4] not in neg_old),
                         ("RETIRED", lambda r: r[4] in neg_old)):
            g = [r for r in rows if r[5] == fc and sel(r)]
            if not g:
                continue
            c = sum(r[2] or 0 for r in g)
            p = sum(r[3] or 0 for r in g)
            print("    %-8s %-8s n=%3d cost=$%6.0f pnl=$%+8.2f roi=%+6.1f%%"
                  % (str(fc), lbl, len(g), c, p, 100 * p / c if c else 0))





if __name__ == "__main__":
    main()
