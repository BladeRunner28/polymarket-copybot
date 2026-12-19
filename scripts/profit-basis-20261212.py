#!/usr/bin/env python3
"""
profit-basis-20261212.py -- the basis ledger: which lane, on which basis, actually earns.

WHY THIS FILE EXISTS
--------------------
Every review quotes a lane ROI, and three different bases circulate for the same legs:
  EXIT    = PaperTrade.realizedPnl  (what the dashboard, the drawdown gate and the ladder read)
  OUTCOME = recomputed at the ENTRY price from the last OutcomeReview.finalOutcome
            (what the 12-11 licence line used: "lane filled +22.01%")
  INTENT  = the same legs including ones the fill model never filled (which book exactly $0.00)
On 12-11 the licence line quoted OUTCOME-at-entry for the short-TTR lane; the ledger for the
same lane reads lower. This script prints all three side by side on the SAME population so a
future review cannot pick the flattering one without saying so.

It also prices the fill model: entryPrice differs from DecisionJournal.priceAtDecision on
EVERY leg, always in the bot's favour (observed mean -0.37c). That is an unpaid credit on
every ROI line, worth 0.37/p percentage points -- negligible at 0.70, large at 0.10.

USAGE
    python3 scripts/profit-basis-20261212.py
Reads prisma/dev.db read-only (mode=ro&immutable=1). No writes, no RuleSet touch.
"""
import sqlite3
import random
import re
import time
import collections
from datetime import datetime, timezone

DB = "file:prisma/dev.db?mode=ro&immutable=1"
FEE = 0.05
MODERN_MS = int(datetime(2026, 11, 15, tzinfo=timezone.utc).timestamp() * 1000)
NOW = int(time.time() * 1000)
BANDS = [(0.0, 0.2, "<0.20"), (0.2, 0.4, "0.20-0.40"), (0.4, 0.6, "0.40-0.60"),
         (0.6, 0.8, "0.60-0.80"), (0.8, 1.0001, "0.80+")]

con = sqlite3.connect(DB, uri=True)
con.row_factory = sqlite3.Row


def band(p):
    for lo, hi, n in BANDS:
        if lo <= p < hi:
            return n
    return None


def fam(m):
    t = (m or "").split("-")
    return "-".join(t[:3]) if len(t) >= 3 else (m or "")


def dnorm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def load(bot, since_ms, fill=None, statuses=("closed", "resolved")):
    ph = ",".join("?" * len(statuses))
    sql = f"""
      SELECT p.id, p.walletAddress, p.marketId, p.outcome, p.entryPrice AS px,
             p.simulatedPositionSize AS cost, p.realizedPnl AS booked, p.status,
             p.fillStatus, p.fillBasis, p.openedAt, p.closedAt, p.resolvedAt,
             j.reasonsJson, j.priceAtDecision
      FROM PaperTrade p
      LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
      WHERE p.botId = ? AND p.isDemo = 0 AND p.status IN ({ph})
        AND p.realizedPnl IS NOT NULL AND p.openedAt >= ?
        AND p.entryPrice > 0 AND p.simulatedPositionSize > 0
    """
    params = [bot] + list(statuses) + [since_ms]
    if fill:
        sql += " AND p.fillStatus = ?"
        params.append(fill)
    rows = con.execute(sql, params).fetchall()
    seen, out = set(), []
    for r in rows:
        k = (r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        d = dict(r)
        d["lane"] = "short_ttr" if "Short-TTR lane" in (d["reasonsJson"] or "") else "main"
        d["band"] = band(d["px"])
        out.append(d)
    return out


SETTLE = {}
for r in con.execute("SELECT paperTradeId, finalOutcome, createdAt FROM OutcomeReview ORDER BY createdAt"):
    if r["finalOutcome"]:
        SETTLE[r["paperTradeId"]] = r["finalOutcome"]


def outcome_pnl(x, q=None):
    """PnL held to settlement at price q (default: entry), fee 5%*(1-q) netted."""
    fin = SETTLE.get(x["id"])
    if not fin or not x["outcome"]:
        return None
    q = x["px"] if q is None else q
    if not q or q <= 0 or q >= 1:
        return None
    won = dnorm(fin) == dnorm(x["outcome"])
    gross = x["cost"] * ((1.0 - q) / q) if won else -x["cost"]
    return gross - FEE * max(0.0, 1.0 - q) * x["cost"]


def roipct(L):
    c = sum(x["cost"] for x in L)
    return 100.0 * sum(x["booked"] for x in L) / c if c else 0.0


def famci(L, fn, reps=4000, seed=7):
    by = collections.defaultdict(list)
    for x in L:
        by[fam(x["marketId"])].append(x)
    keys = list(by)
    if len(keys) < 3:
        return None, None
    rng = random.Random(seed)
    out = []
    for _ in range(reps):
        pick = [rng.choice(keys) for _ in keys]
        v = fn([y for k in pick for y in by[k]])
        if v is not None:
            out.append(v)
    out.sort()
    return out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1]


def hit_excess(L):
    if not L:
        return None
    return 100.0 * (sum(1 for x in L if x["booked"] > 0) / len(L) - sum(x["px"] for x in L) / len(L))


print("[basis EXIT: table() columns 'EXIT%' and 'hit' count legs with booked > 0, where booked IS "
      "PaperTrade.realizedPnl (the exit sign), NOT the venue winner; 'excess' = hit% - mean entry "
      "price; 'OUTCOME%' reads the venue label via OutcomeReview.finalOutcome; cost = "
      "simulatedPositionSize; population = settled status='resolved' legs, isDemo=0, deduped; "
      "clock = openedAt; level = one deduped leg]")
def table(title, L, show_outcome=True):
    print(f"\n{title}  (n={len(L)}, cost=${sum(x['cost'] for x in L):,.2f})")
    hdr = f"  {'band':10s} {'n':>4s} {'cost':>9s} {'EXIT%':>8s} {'CI95':>18s} {'hit':>6s} {'meanP':>6s} {'excess':>7s}"
    if show_outcome:
        hdr += f" {'OUTCOME%':>9s}"
    print(hdr)
    for _, _, bn in BANDS:
        g = [x for x in L if x["band"] == bn]
        if not g:
            continue
        c = sum(x["cost"] for x in g)
        lo, hi = famci(g, roipct)
        f = lambda v: f"{v:+7.1f}" if v is not None else "    n/a"
        line = (f"  {bn:10s} {len(g):4d} {c:9.2f} {roipct(g):+8.2f} "
                f"[{f(lo)},{f(hi)}] {100*sum(1 for x in g if x['booked']>0)/len(g):5.1f}% "
                f"{sum(x['px'] for x in g)/len(g):6.3f} {hit_excess(g):+6.1f}pp")
        if show_outcome:
            op = [outcome_pnl(x) for x in g]
            op = [v for v in op if v is not None]
            line += f" {100*sum(op)/c:+9.2f}" if op and c else "       n/a"
        print(line)


# ---------------------------------------------------------------- §1 the three bases
print("=" * 100)
print("§1 THE THREE BASES, same population: C-200 era opens (openedAt >= 2026-11-15), deduped")
print("   EXIT = realizedPnl; OUTCOME = recomputed at ENTRY price; INTENT = filled+never-filled, cost at risk")
print("=" * 100)
modern = load("BANKROLL_200", MODERN_MS)
for lane in ("short_ttr", "main"):
    L = [x for x in modern if x["lane"] == lane]
    if not L:
        continue
    filled = [x for x in L if x["fillStatus"] == "filled"]
    unfilled = [x for x in L if x["fillStatus"] == "unfilled"]
    print(f"\n  {lane}: settled {len(L)} legs, cost ${sum(x['cost'] for x in L):,.2f}")
    for lab, S in (("filled", filled), ("unfilled", unfilled)):
        if not S:
            continue
        c = sum(x["cost"] for x in S)
        op = [v for v in (outcome_pnl(x) for x in S) if v is not None]
        lo, hi = famci(S, roipct)
        f = lambda v: f"{v:+7.1f}" if v is not None else "    n/a"
        print(f"    {lab:8s} n={len(S):3d} cost=${c:8.2f} EXIT={roipct(S):+7.2f}% "
              f"CI[{f(lo)},{f(hi)}] (${sum(x['booked'] for x in S):+8.2f})  OUTCOME-at-entry="
              f"{(100*sum(op)/c if op and c else float('nan')):+7.2f}% ({len(op)} labelled)")

# ---------------------------------------------------------------- §2 the book by band, both lanes
print("\n" + "=" * 100)
print("§2 FILLED, RESOLVED, 90d -- what money actually bought. EXIT and OUTCOME side by side")
print("=" * 100)
for bot in ("BANKROLL_200", "STANDARD"):
    L = load(bot, NOW - 90 * 86400000, fill="filled" if bot == "BANKROLL_200" else None,
             statuses=("resolved",))
    table(f"  {bot} filled/resolved 90d", L)

# ---------------------------------------------------------------- §3 the trap: 0.80+ pocket
print("\n" + "=" * 100)
print("§3 THE ONE POSITIVE CI-EXCLUDED CELL IN THE BOOK -- and why it is a window, not an edge")
print("[basis EXIT: wins = legs with booked > 0, where booked IS PaperTrade.realizedPnl (the exit sign); "
      "cost = simulatedPositionSize; clock = openedAt; level = one deduped leg, status='resolved'. "
      "The OUTCOME wins beside it read the venue label via OutcomeReview.finalOutcome]")
print("=" * 100)
for lab, since in (("60d", NOW - 60 * 86400000), ("90d", NOW - 90 * 86400000),
                   ("lifetime", 0)):
    L = [x for x in load("STANDARD", since, statuses=("resolved",)) if x["px"] >= 0.8]
    if not L:
        continue
    c = sum(x["cost"] for x in L)
    lo, hi = famci(L, roipct)
    f = lambda v: f"{v:+7.1f}" if v is not None else "    n/a"
    last = max(x["openedAt"] for x in L)
    lab_ok = [x for x in L if outcome_pnl(x) is not None]
    ow = sum(1 for x in lab_ok if outcome_pnl(x) > 0)
    print(f"  STANDARD 0.80+ {lab:9s}: n={len(L):3d} cost=${c:7.2f} ROI={roipct(L):+6.2f}% "
          f"CI[{f(lo)},{f(hi)}] EXIT wins={sum(1 for x in L if x['booked']>0)}/{len(L)} "
          f"OUTCOME wins={ow}/{len(lab_ok)} (cov {100*len(lab_ok)/len(L):.0f}%) "
          f"WALLETS={len(set(x['walletAddress'] for x in L))} "
          f"last open {datetime.fromtimestamp(last/1000, timezone.utc):%Y-%m-%d}")

# ---------------------------------------------------------------- §4 STANDARD, the whole lane
print("\n" + "=" * 100)
print("§4 STANDARD -- 97% of open capital. Does any cell separate from zero?")
print("=" * 100)
for lab, since in (("90d", NOW - 90 * 86400000), ("lifetime", 0)):
    L = load("STANDARD", since, statuses=("resolved",))
    table(f"  STANDARD resolved {lab}", L, show_outcome=False)

# ---------------------------------------------------------------- §5 the fill model's free credit
print("\n" + "=" * 100)
print("§5 THE FILL MODEL PAYS US 0.37c ON EVERY LEG -- entryPrice vs priceAtDecision, by band")
print("=" * 100)
rows = con.execute("""
    SELECT p.entryPrice e, j.priceAtDecision d, p.fillStatus f, p.openedAt
    FROM PaperTrade p JOIN DecisionJournal j ON j.id = p.decisionJournalId
    WHERE p.isDemo = 0 AND p.openedAt >= ? AND j.priceAtDecision IS NOT NULL AND p.entryPrice > 0
""", (NOW - 90 * 86400000,)).fetchall()
print(f"  {'band':10s} {'n':>5s} {'mean(entry-dec), c':>19s} {'pp of cost at mean p':>21s}")
for _, _, bn in BANDS:
    g = [r for r in rows if band(r["e"]) == bn and r["d"]]
    if not g:
        continue
    mp = sum(r["e"] for r in g) / len(g)
    md = sum(r["e"] - r["d"] for r in g) / len(g)
    print(f"  {bn:10s} {len(g):5d} {md*100:+19.3f} {100*md/mp:+20.2f}pp")
allg = [r for r in rows if r["d"]]
md = sum(r["e"] - r["d"] for r in allg) / len(allg)
_fb = con.execute("SELECT fillBasis FROM PaperTrade WHERE botId=? AND isDemo=0 AND openedAt>=?",
                  ("BANKROLL_200", NOW - 90 * 86400000)).fetchall()
print(f"  ALL        {len(allg):5d} {md*100:+19.3f}")
print(f"  fillBasis values on C-200 90d: {dict(collections.Counter(r[0] for r in _fb))} "
      f"(no leg carries a venue-confirmed fill; STANDARD carries none at all)")

# ---------------------------------------------------------------- §6 the open book
print("\n" + "=" * 100)
print("§6 OPEN BOOK -- cost, mark, age, and which rule can ever close it")
print("=" * 100)
for bot in ("STANDARD", "BANKROLL_200"):
    L = con.execute("""SELECT entryPrice e, currentPrice c, simulatedPositionSize cost, openedAt, marketId
                       FROM PaperTrade WHERE botId=? AND status='open' AND isDemo=0""", (bot,)).fetchall()
    if not L:
        continue
    cost = sum(r["cost"] for r in L)
    mtm = sum(r["cost"] * (((r["c"] if r["c"] is not None else r["e"]) - r["e"]) / r["e"]) for r in L if r["e"])
    ages = sorted((NOW - r["openedAt"]) / 86400000 for r in L)
    print(f"  {bot}: {len(L)} legs, cost ${cost:,.2f}, MTM ${mtm:+,.2f} ({100*mtm/cost:+.1f}%), "
          f"age median {ages[len(ages)//2]:.0f}d, max {ages[-1]:.0f}d, "
          f"capital-days {sum((NOW-r['openedAt'])/86400000*r['cost'] for r in L):,.0f}")
    for lo, hi, lab in ((0, 0.05, "mark<0.05"), (0.05, 0.2, "0.05-0.20"), (0.2, 0.5, "0.20-0.50"),
                        (0.5, 0.9, "0.50-0.90"), (0.9, 2, "mark>=0.90")):
        g = [r for r in L if lo <= (r["c"] if r["c"] is not None else 0) < hi]
        if g:
            print(f"     {lab:12s} n={len(g):4d} cost=${sum(r['cost'] for r in g):8,.2f}")
    old = [r for r in L if (NOW - r["openedAt"]) / 86400000 >= 120]
    if old:
        print(f"     >120d        n={len(old):4d} cost=${sum(r['cost'] for r in old):8,.2f} "
              f"({100*len([r for r in old if r['marketId'].startswith('will-')])/len(old):.0f}% will-* slugs)")
import json as _json
rules = _json.loads(con.execute("SELECT rulesJson FROM RuleSet WHERE active=1").fetchone()[0])
print(f"  rules in force: standardStaleExitHours={rules.get('standardStaleExitHours')} "
      f"standardStaleExitBandMin={rules.get('standardStaleExitBandMin')} "
      f"staleExitHardHours={rules.get('staleExitHardHours')} (C-200 only) "
      f"kellyEnabled={rules.get('kellyEnabled')} c200LongshotBandFactor={rules.get('c200LongshotBandFactor')}")

# ---------------------------------------------------------------- §7 state
print("\n" + "=" * 100)
print("§7 STATE -- is the approved halt being honoured, and what settled")
print("=" * 100)
appr = int(datetime(2026, 12, 12, 2, 15, tzinfo=timezone.utc).timestamp() * 1000)  # 20:15 CST
post = con.execute("""SELECT p.openedAt, p.entryPrice, p.simulatedPositionSize, p.fillStatus, p.botId, j.reasonsJson
                      FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id=p.decisionJournalId
                      WHERE p.isDemo=0 AND p.openedAt >= ? ORDER BY p.openedAt""", (appr,)).fetchall()
mainpath = [r for r in post if r["botId"] == "BANKROLL_200" and "Short-TTR lane" not in (r["reasonsJson"] or "")]
print(f"  opens since the 12-11 20:15 CST approval: {len(post)} total; "
      f"C-200 MAIN PATH (what the halt covers): {len(mainpath)} legs, ${sum(r['simulatedPositionSize'] for r in mainpath):.2f}")
for r in mainpath:
    print(f"    {datetime.fromtimestamp(r['openedAt']/1000, timezone.utc):%m-%d %H:%M}Z "
          f"${r['simulatedPositionSize']:.2f} @{r['entryPrice']:.3f} {r['fillStatus']}")
for days in (7, 30):
    for bot in ("BANKROLL_200", "STANDARD"):
        r = con.execute("""SELECT count(*) n, sum(realizedPnl) p FROM PaperTrade
                           WHERE botId=? AND isDemo=0 AND status IN ('closed','resolved')
                             AND resolvedAt >= ?""", (bot, NOW - days * 86400000)).fetchone()
        print(f"  settled {days}d {bot:12s}: n={r['n']:4d} pnl=${(r['p'] or 0):+8.2f}")

v75_ms = int(datetime(2026, 12, 3, 18, 5, tzinfo=timezone.utc).timestamp() * 1000)  # 12:05 CST
rows75 = con.execute("""SELECT p.openedAt, p.entryPrice, p.simulatedPositionSize cost, p.realizedPnl pnl, j.reasonsJson
                        FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id=p.decisionJournalId
                        WHERE p.botId='BANKROLL_200' AND p.isDemo=0 AND p.openedAt >= ?
                          AND p.fillStatus='filled' AND p.status IN ('closed','resolved')
                          AND p.realizedPnl IS NOT NULL""", (v75_ms,)).fetchall()
main75 = [r for r in rows75 if "Short-TTR lane" not in (r["reasonsJson"] or "")]
d75 = (NOW - v75_ms) / 86400000.0
mc = sum(r["cost"] for r in main75)
mp = sum(r["pnl"] for r in main75)
print(f"  POST-v75 main path (since 2026-12-03 12:05 CST, {d75:.1f}d): filled settled n={len(main75)} "
      f"cost=${mc:.2f} pnl=${mp:+.2f} ROI={100*mp/mc if mc else 0:+.2f}% rate={len(main75)/d75:.2f} legs/day "
      f"avg clip=${mc/len(main75) if main75 else 0:.2f}")
if main75:
    print(f"  => halt value at the post-v75 realised rate: {len(main75)/d75:.2f} legs/day x "
          f"${mc/len(main75):.2f} x {-100*mp/mc:.1f}% = ${-mp/d75:.2f}/day; "
          f"at the modern-era rate (-70.36% x today's clip) = ${len(main75)/d75*(mc/len(main75))*0.7036:.2f}/day")
lane20 = con.execute("""SELECT count(*) n FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id=p.decisionJournalId
                        WHERE p.botId='BANKROLL_200' AND p.isDemo=0 AND p.status IN ('closed','resolved')
                          AND p.entryPrice < 0.20 AND p.fillStatus='filled' AND p.realizedPnl IS NOT NULL
                          AND j.reasonsJson LIKE '%Short-TTR lane%'""").fetchone()["n"]
print(f"  lane filled <0.20 settled legs (the 12-08 pre-registration bar is n=100): {lane20}")

# ---------------------------------------------------------------- §8 the 0.40-0.60 contradiction
print("\n" + "=" * 100)
print("§8 STANDARD 0.40-0.60: the standing 'only CI-negative band' claim, re-priced by dedupe basis")
print("=" * 100)


def _std(days, dedupe):
    rows = con.execute("""SELECT walletAddress, marketId, outcome, entryPrice p, simulatedPositionSize cost,
                                 realizedPnl booked FROM PaperTrade
                          WHERE botId='STANDARD' AND isDemo=0 AND status IN ('closed','resolved')
                            AND realizedPnl IS NOT NULL AND openedAt >= ? AND entryPrice>=0.4
                            AND entryPrice<0.6 AND simulatedPositionSize>0""", (NOW - days * 86400000,)).fetchall()
    seen, out = set(), []
    for r in rows:
        k = (r["walletAddress"], r["marketId"], r["outcome"])
        if dedupe and k in seen:
            continue
        seen.add(k)
        out.append(dict(r))
    return out


for days, lab in ((90, "90d"), (3650, "lifetime")):
    for ded in (False, True):
        L = _std(days, ded)
        c = sum(x["cost"] for x in L)
        lo, hi = famci(L, roipct)
        f = lambda v: f"{v:+7.2f}" if v is not None else "   n/a"
        print(f"  {lab:9s} dedupe={str(ded):5s}: n={len(L):5d} cost=${c:9.2f} "
              f"ROI={roipct(L):+7.2f}% CI[{f(lo)},{f(hi)}]")

# ---------------------------------------------------------------- §9 the basis-free read
print("\n" + "=" * 100)
print("§9 HIT EXCESS (hit% - mean entry price, basis-free), 30d/60d/90d/lifetime, family-clustered CI")
print("   A BUY at p returns (1-p)/-p, so break-even hit rate IS p; excess is the edge with no")
print("   cost basis anywhere. The old '<0.20 is the only significantly positive band' claim")
print("   (excess +18.73pp, z=+6.38, Sept) is worth re-reading against this column.")
print("[basis EXIT for hit(exit): a leg counts as a hit when booked > 0, booked IS "
      "PaperTrade.realizedPnl (the exit sign), NOT the venue winner; cost = simulatedPositionSize; "
      "clock = openedAt; level = one deduped leg, status='resolved'. hit(outcome) reads the venue "
      "label and EXCLUDES unlabeled legs (cov printed) -- it is the settlement arm, not a fix-up]")
print("=" * 100)


def excess(L):
    return 100.0 * (sum(1 for x in L if x["booked"] > 0) / len(L) - sum(x["px"] for x in L) / len(L))


for bot in ("STANDARD", "BANKROLL_200"):
    for days, lab in ((30, "30d"), (60, "60d"), (90, "90d"), (3650, "lifetime")):
        L = load(bot, NOW - days * 86400000 if days < 3650 else 0,
                 fill="filled" if bot == "BANKROLL_200" else None, statuses=("resolved",))
        print(f"  {bot} {lab}:")
        for _, _, bn in BANDS:
            g = [x for x in L if x["band"] == bn]
            if len(g) < 20:
                continue
            lo, hi = famci(g, excess)
            f = lambda v: f"{v:+6.2f}" if v is not None else "  n/a"
            lab_ok = [x for x in g if outcome_pnl(x) is not None]
            ho = 100.0 * sum(1 for x in lab_ok if outcome_pnl(x) > 0) / len(lab_ok) if lab_ok else None
            hit_out = f"{ho:5.1f}%" if ho is not None else "  n/a"
            print(f"    {bn:10s} n={len(g):4d} hit(exit)={100*sum(1 for x in g if x['booked']>0)/len(g):5.1f}% "
                  f"meanP={sum(x['px'] for x in g)/len(g):.3f} excess={excess(g):+6.2f}pp "
                  f"CI[{f(lo)},{f(hi)}] hit(outcome)={hit_out} cov={len(lab_ok)}/{len(g)}")
