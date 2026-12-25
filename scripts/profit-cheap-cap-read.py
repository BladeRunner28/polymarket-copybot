#!/usr/bin/env python3
"""profit-cheap-cap-read.py — the instrument behind drafts/profit-recs-20261201.md.

QUESTION: the approved-but-never-applied `c200BandClipCaps` cap on the C-200 cheap band — what is
it worth NOW, on which clock, and is the class it caps a fill artifact or a bad class?

Every figure the write-up quotes for that cell comes from this file. Read-only:
`file:prisma/dev.db?mode=ro`. No RuleSet read/write, no prisma write, nothing applied.

BASIS (state it with any number quoted from here):
  cost       = PaperTrade.simulatedPositionSize  (DOLLARS AT RISK, never size*price)
  pnl        = fill-aware: a leg stamped fillStatus='unfilled' books $0 (src/lib/paper.ts::bookedPnl)
  carried    = PaperTrade.realizedPnl AS STORED on the unfilled rows -- the p(fill)=1 counterfactual.
               The late fill-resolution pass stamps `unfilled` afterwards WITHOUT zeroing realizedPnl,
               so this column still answers "what would this leg have earned if it had filled".
  population = isDemo=0, status in (closed,resolved), DecisionJournal.ruleSetVersion >= 68
  dedupe     = first leg per (botId, walletAddress, marketId, outcome) by openedAt
  lane       = reasonsJson contains 'Short-TTR' -> that $10 channel; else botId
  CI         = market-clustered bootstrap of TOTAL PnL, 2,000 draws
  cap shadow = a leg above the cap is rescaled linearly (size -> cap) and its PnL scales with size.
               NO RE-SELECTION (the same market is still copied) and NO fill-rate change (size is not
               a fill input on the sidecar's price-based model). Both are stated as limits.
  clocks     = trailing 34d (the live era), 21d, 7d -- day counts printed, so $/day is honest.

RUN   python3 scripts/profit-cheap-cap-read.py
      python3 scripts/profit-cheap-cap-read.py --selftest
"""
import argparse
import os
import random
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "prisma", "dev.db")
LIVE_RULE = 68
CHEAP_HI = 0.20
STATE_FILE = os.path.join(ROOT, "data", "c200-cheap-cap-shadow.json")


def con():
    c = sqlite3.connect("file:%s?mode=ro" % os.path.normpath(DB), uri=True)
    c.row_factory = sqlite3.Row
    return c


def booked(fs, pnl):
    return 0.0 if fs == "unfilled" else (pnl or 0.0)


def load():
    c = con()
    q = ("select p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice, "
         "p.simulatedPositionSize sz, p.realizedPnl pnl, p.openedAt, p.status, p.fillStatus fs, "
         "j.ruleSetVersion rv, j.reasonsJson reasons "
         "from PaperTrade p join DecisionJournal j on j.id = p.decisionJournalId "
         "where p.isDemo = 0 and p.status in ('closed','resolved') and j.ruleSetVersion >= ? "
         "order by p.openedAt")
    out = []
    for r in c.execute(q, (LIVE_RULE,)).fetchall():
        if not r["entryPrice"] or r["entryPrice"] <= 0 or not r["sz"] or r["sz"] <= 0:
            continue
        stair = "Short-TTR" in (r["reasons"] or "")
        out.append(dict(bot=r["botId"], wallet=r["walletAddress"], market=r["marketId"],
                        outcome=r["outcome"], px=float(r["entryPrice"]), ntl=float(r["sz"]),
                        carried=float(r["pnl"] or 0.0), b=booked(r["fs"], r["pnl"]),
                        op=int(r["openedAt"]), fs=r["fs"],
                        lane="short_ttr" if stair else ("STANDARD" if r["botId"] == "STANDARD" else "C-200")))
    seen, ded = set(), []
    for l in sorted(out, key=lambda x: x["op"]):
        k = (l["bot"], l["wallet"], l["market"], l["outcome"])
        if k in seen:
            continue
        seen.add(k)
        ded.append(l)
    return ded


def boot_ci(rows, key="b", n=2000, seed=11):
    bym = {}
    for r in rows:
        bym.setdefault(r["market"], []).append(r[key])
    ks = list(bym)
    if len(ks) < 8:
        return None
    tot = sum(sum(v) for v in bym.values())
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        s = 0.0
        for _ in ks:
            s += sum(bym[ks[rnd.randrange(len(ks))]])
        out.append(s - tot)
    out.sort()
    return out[int(.025 * n)], out[int(.975 * n)]


def cap_shadow(cell, cap, key="b"):
    """Rescale legs above `cap` to `cap`; PnL scales linearly with size. Returns (value, n_bind, saved_on_top)."""
    v, bind = 0.0, 0
    for l in cell:
        if l["ntl"] > cap:
            v += l[key] * cap / l["ntl"]
            bind += 1
        else:
            v += l[key]
    return v, bind


def cell_stats(cell, days):
    risk = sum(x["ntl"] for x in cell)
    pnl = sum(x["b"] for x in cell)
    top = sorted(cell, key=lambda x: -x["b"])
    ci = boot_ci(cell)
    return dict(n=len(cell), risk=risk, pnl=pnl, roi=(pnl / risk if risk else 0.0),
                per_day=(pnl / days if days else 0.0),
                ex1=(pnl - top[0]["b"]) if top else 0.0,
                ex3=(pnl - sum(x["b"] for x in top[:3])) if top else 0.0,
                hit=(sum(1 for x in cell if x["b"] > 0) / len(cell) if cell else 0.0),
                meanpx=(sum(x["px"] for x in cell) / len(cell) if cell else 0.0),
                ci=ci)


def selftest():
    assert booked("unfilled", -100.0) == 0.0
    assert booked(None, 12.5) == 12.5
    cell = [dict(ntl=100.0, b=-100.0), dict(ntl=8.0, b=+40.0)]
    v, bind = cap_shadow(cell, 10)
    assert bind == 1 and abs(v - (-10.0 + 40.0)) < 1e-9, v   # -100 * 10/100 = -10
    v, bind = cap_shadow(cell, 50)
    assert bind == 1 and abs(v - (-50.0 + 40.0)) < 1e-9, v
    v, bind = cap_shadow(cell, 1000)
    assert bind == 0 and abs(v - (-60.0)) < 1e-9, v
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    L = load()
    span = (max(x["op"] for x in L) - min(x["op"] for x in L)) / 86400000.0
    newest = max(x["op"] for x in L)
    clocks = [("34d live era", L, span),
              ("21d", [l for l in L if l["op"] >= newest - 21 * 86400000], 21.0),
              ("7d", [l for l in L if l["op"] >= newest - 7 * 86400000], 7.0)]

    print("BASIS  cost=simulatedPositionSize (dollars at risk)  pnl=fill-aware  CI=market-clustered 2,000 draws")
    print("live era: %d deduped settled legs, %.1f days, $%.0f risk, $%.2f booked\n"
          % (len(L), span, sum(x["ntl"] for x in L), sum(x["b"] for x in L)))

    print("S1  the whole book, per clock (fill-aware)")
    for name, rows, days in clocks:
        s = cell_stats(rows, days)
        ci = "[%+.0f,%+.0f]" % s["ci"] if s["ci"] else "n/a"
        print("  %-13s %4d legs $%7.0f  %+6.1f%%  $%+7.2f/day  ex1 %+6.1f%%  CI %s"
              % (name, s["n"], s["risk"], 100 * s["roi"], s["per_day"],
                 100 * s["ex1"] / s["risk"] if s["risk"] else 0, ci))

    print("\nS2  THE CELL: C-200 Kelly path, entry < $0.20")
    print("  [basis EXIT: hit = share of legs whose FILL-AWARE BOOKED pnl > 0; an unfilled leg books")
    print("   0.00 and therefore counts as a miss -- this is a booked-positive rate over ATTEMPTS,")
    print("   not a settlement win rate. The fill-conditioned split is S3.]")
    for name, rows, days in clocks:
        cell = [l for l in rows if l["lane"] == "C-200" and l["px"] < CHEAP_HI]
        if not cell:
            continue
        s = cell_stats(cell, days)
        ci = "[%+.0f,%+.0f]" % s["ci"] if s["ci"] else "n/a"
        print("  %-13s %3d legs $%6.0f clip/leg $%5.1f  %+7.1f%%  $%+7.2f/day  hit %.0f%%  meanpx %.3f  (breakeven %.0f%%) [EXIT basis]"
              % (name, s["n"], s["risk"], s["risk"] / s["n"], 100 * s["roi"], s["per_day"],
                 100 * s["hit"], s["meanpx"], 100 * s["meanpx"]))
        print("  %-13s   ex-top-1 %+7.1f%%  ex-top-3 %+7.1f%%  CI %s"
              % ("", 100 * s["ex1"] / s["risk"], 100 * s["ex3"] / s["risk"], ci))

    print("\nS3  fill-conditioned: is the cell a FILL artifact or a bad class?")
    base = [l for l in L if l["lane"] == "C-200" and l["px"] < CHEAP_HI]
    for label, sel in (("filled", lambda l: l["fs"] == "filled"),
                       ("unfilled", lambda l: l["fs"] == "unfilled"),
                       ("unresolved(NULL)", lambda l: l["fs"] is None)):
        cell = [l for l in base if sel(l)]
        if not cell:
            continue
        risk = sum(x["ntl"] for x in cell)
        print("  %-17s %2d legs $%6.0f  booked $%+8.2f (%+6.1f%%)  carried $%+8.2f (%+6.1f%% on the same risk)"
              % (label, len(cell), risk, sum(x["b"] for x in cell), 100 * sum(x["b"] for x in cell) / risk,
                 sum(x["carried"] for x in cell), 100 * sum(x["carried"] for x in cell) / risk))

    print("\nS4  SIZING PATH inside the cell: the $100 Kelly clips vs the $20 band map")
    for label, sel in ((">= $60 (Kelly-funded)", lambda l: l["ntl"] >= 60),
                       ("$20-60", lambda l: 20 <= l["ntl"] < 60),
                       ("< $20", lambda l: l["ntl"] < 20)):
        cell = [l for l in base if sel(l)]
        if not cell:
            continue
        risk = sum(x["ntl"] for x in cell)
        print("  %-22s %2d legs $%6.0f  booked $%+8.2f (%+7.1f%%)  filled %d/%d"
              % (label, len(cell), risk, sum(x["b"] for x in cell), 100 * sum(x["b"] for x in cell) / risk,
                 sum(1 for x in cell if x["fs"] == "filled"), len(cell)))

    print("\nS5  CAP SHADOW (linear rescale above cap, no re-selection, no fill-rate change)")
    print("     %-13s %-6s %5s %6s %8s %8s %9s %8s" % ("clock", "cap", "bind", "legs", "base$", "capped$", "delta$", "$/day"))
    for name, rows, days in clocks:
        cell = [l for l in rows if l["lane"] == "C-200" and l["px"] < CHEAP_HI]
        if not cell:
            continue
        b0 = sum(x["b"] for x in cell)
        for cap in (10, 25, 40):
            v, bind = cap_shadow(cell, cap)
            print("     %-13s $%-5d %5d %6d %+8.2f %+8.2f %+9.2f %+8.2f"
                  % (name, cap, bind, len(cell), b0, v, v - b0, (v - b0) / days))

    # ---------------- S5b (added 2026-12-02, Lane B repair)
    # S5 measures the cell on the WHOLE live era, but RuleSet v74 (2026-11-30T14:17:45Z) blocks
    # clip >= $60 AND ttr 2-24h in this lane, and that cohort is the cell's entire loss. A reader
    # who quotes S5 alone will price a cap against a population the live ruleset no longer admits.
    print("\nS5b POST-v74 RESIDUAL: what the cap would touch on the book as it is now")
    c2 = con()
    try:
        r74 = c2.execute("select createdAt from RuleSet where version=74").fetchone()
        v74_ms = int(r74["createdAt"]) if r74 and r74["createdAt"] else None
    except Exception:
        v74_ms = None
    cell_all = [dict(l) for l in L if l["lane"] == "C-200" and l["px"] < CHEAP_HI]
    for l in cell_all:
        row = c2.execute(
            "select timeToResolution t from MarketSnapshot where marketId=? and collectedAt<=? "
            "and timeToResolution is not null order by collectedAt desc limit 1",
            (l["market"], l["op"] + 900_000)).fetchone()
        l["ttr"] = float(row["t"]) if row and row["t"] is not None else None
    c2.close()
    blocked = [l for l in cell_all
               if l["ntl"] >= 60 and l["ttr"] is not None and 2 <= l["ttr"] < 24]
    resid = [l for l in cell_all if l not in blocked]
    print("     cell %d legs $%.0f booked %+.2f  minus v74's cohort %d legs ($%.0f, booked %+.2f)"
          % (len(cell_all), sum(x["ntl"] for x in cell_all), sum(x["b"] for x in cell_all),
             len(blocked), sum(x["ntl"] for x in blocked), sum(x["b"] for x in blocked)))
    b0 = sum(x["b"] for x in resid)
    print("     RESIDUAL %d legs $%.0f booked %+.2f  <-- the population a cap touches today"
          % (len(resid), sum(x["ntl"] for x in resid), b0))
    for cap in (10, 25, 40):
        v, nb = cap_shadow(resid, cap)
        print("     residual cap $%-3d -> %+8.2f  delta %+8.2f  binds %d" % (cap, v, v - b0, nb))
    post = [l for l in cell_all if v74_ms and l["op"] >= v74_ms]
    print("     cell openings since v74 (settled): %d legs" % len(post))

    print("\nS6  same shadow, whole book (so the cell's share of the lever is visible)")
    for name, rows, days in clocks:
        b0 = sum(x["b"] for x in rows)
        v, bind = cap_shadow(rows, 25)
        print("     %-13s cap $25: %+8.2f -> %+8.2f  delta %+8.2f  $%+7.2f/day  (%d/%d legs bind)"
              % (name, b0, v, v - b0, (v - b0) / days, bind, len(rows)))

    print("\nS7  FORWARD POPULATION: what the cap would actually bind at today's sizing")
    for name, rows, days in clocks:
        cell = [l for l in rows if l["lane"] == "C-200" and l["px"] < CHEAP_HI]
        if not cell:
            continue
        over = [l for l in cell if l["ntl"] > 10]
        print("     %-13s %2d/%2d cheap legs above $10 = $%.0f of $%.0f risk  (%.0f%% ; binds %.1f legs/day)"
              % (name, len(over), len(cell), sum(x["ntl"] for x in over), sum(x["ntl"] for x in cell),
                 100 * sum(x["ntl"] for x in over) / sum(x["ntl"] for x in cell), len(over) / days))

    print("\nS8  the APPROVED field's status in code (why the apply cannot run)")
    readers = 0
    for root_dir, _, files in os.walk(os.path.join(ROOT, "src")):
        for f in files:
            if not f.endswith((".ts", ".tsx")):
                continue
            p = os.path.join(root_dir, f)
            try:
                txt = open(p, encoding="utf-8").read()
            except OSError:
                continue
            if "c200BandClipCaps" in txt:
                readers += 1
    print("     files under src/ mentioning c200BandClipCaps: %d  (rule-field-guard refuses a field" % readers)
    print("     that DEFAULT_RULES does not carry, and apply-v73 refuses one no reader consumes)")
    print("     RuleSet versions: ", end="")
    c = con()
    vs = [(r["version"], r["active"]) for r in c.execute("select version, active from RuleSet order by version desc limit 4")]
    print(", ".join("v%d%s" % (v, "*" if a else "") for v, a in vs))

    import json
    json.dump(dict(generatedAt=newest, spanDays=round(span, 2),
                   cheapCell=dict(n=len(base), risk=sum(x["ntl"] for x in base),
                                  booked=sum(x["b"] for x in base))),
              open(STATE_FILE, "w"), indent=1)
    print("\nwrote %s (summary only)" % os.path.relpath(STATE_FILE, ROOT))


if __name__ == "__main__":
    sys.exit(main())
