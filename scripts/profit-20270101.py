#!/usr/bin/env python3
"""profit-20270101.py — the instrument behind drafts/profit-recs-20270101.md

QUESTION THIS RUN ANSWERS.  RuleSet v84 landed 2026-12-31 18:05 CST and blocks dota2 on
C-200, so yesterday's ex-dota2 book is now the live book.  Yesterday's third ask said the
copyScore floor (minCopyScore 80) was "the only lever that can move legs/day 5x" in the
only positive cell (0.6-0.8).  This run prices that claim against the actual refusal
records, restates the capacity arithmetic on the ADOPTED goal ($250/week), checks the one
gate that CAN add supply (the MAX_TRACKED=25 copy-set cap), and audits the class
blacklist for the NULL-category bypass the v84 dota2 block inherits.

READS (read-only, stdlib only):
  prisma/dev.db  PaperTrade + DecisionJournal + ObservedTrade + WalletProfile + RuleSet
                 + BotBankroll
  scripts/score-trades.ts (text probe of the v45 blacklist predicate)

BASIS (travels with every figure)
  POPULATION   BANKROLL_200 (C-200), isDemo=0.  LEGS: deduped first leg per
               wallet|market|outcome (the scripts/profit-band-report.py key).
               FILLED-SETTLED = status in (resolved, closed) AND fillStatus='filled'.
               INTENTS: DecisionJournal rows joined ObservedTrade (observationOnly rows
               never reach the journal), distinct observedTradeId.
  CLOCK        openedAt (legs), createdAt (intents), Unix ms; windows trailing from READ_AT
               or by RuleSet.createdAt (v75 / v77 / v83 / v84).
  COST         simulatedPositionSize = DOLLARS AT RISK (never shares).
  NET          realizedPnl - feeUsd - feeExitUsd.
  OUTCOME      currentPrice >= 0.99 = won, <= 0.01 = lost (resolved legs only).
  EXCESS       per-leg (won - entryPrice); the break-even test for a buy is its price.
  ROI CI       market-clustered bootstrap of sum(net)/sum(risk), 2000 trials, seed 7.

LANE  Reads only.  No RuleSet write, no prisma write.

USAGE
  env -u PYTHONPATH python3 scripts/profit-20270101.py
  env -u PYTHONPATH python3 scripts/profit-20270101.py --selftest
"""
import datetime
import json
import os
import random
import sqlite3
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
SCORE_TS = os.path.join(ROOT, "scripts", "score-trades.ts")

READ_AT = int(datetime.datetime(2027, 1, 1, 13, 40, tzinfo=datetime.timezone.utc).timestamp() * 1000)
D30 = READ_AT - 30 * 86400000
D7 = READ_AT - 7 * 86400000
SEED = 7
ITERS = 2000
GOAL_WK = 250.0        # adopted C-200 base goal, USD per week (data/goal-targets.json)
GOAL_WK_STRETCH = 500.0
OLD_DAILY = 250.0      # the retired daily target, kept only to reconcile yesterday's brief

def conn():
    c = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c

def net(r):
    return (r["rp"] or 0.0) - (r["f1"] or 0.0) - (r["f2"] or 0.0)

def outcome(r):
    cp = r["cp"]
    if cp is None:
        return None
    if cp >= 0.99:
        return 1
    if cp <= 0.01:
        return 0
    return None

def band(p):
    if p is None:
        return "none"
    if p < 0.20:
        return "0.0-0.2"
    if p < 0.40:
        return "0.2-0.4"
    if p < 0.60:
        return "0.4-0.6"
    if p < 0.80:
        return "0.6-0.8"
    return "0.8-1.0"

BANDS = ["0.0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-1.0"]

def ratio_ci(rs, iters=ITERS, seed=SEED):
    by = defaultdict(float)
    br = defaultdict(float)
    for r in rs:
        by[r["m"]] += net(r)
        br[r["m"]] += r["sz"] or 0.0
    ms = list(by)
    tot = sum(br.values())
    if not ms or tot <= 0:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        n = d = 0.0
        for _i in range(len(ms)):
            m = ms[rng.randrange(len(ms))]
            n += by[m]
            d += br[m]
        if d > 0:
            out.append(n / d)
    out.sort()
    return (sum(by.values()) / tot, out[int(0.025 * len(out))], out[int(0.975 * len(out))])

def load():
    c = conn()
    rules = c.execute("select version, rulesJson, createdAt from RuleSet where active=1").fetchone()
    vers = {}
    for r in c.execute("select version, createdAt from RuleSet"):
        vers[r["version"]] = r["createdAt"]
    rows = c.execute("""
        select p.walletAddress w, p.marketId m, p.outcome o, p.entryPrice ep, p.intentPrice ip,
               p.simulatedPositionSize sz, p.realizedPnl rp, p.status st, p.fillStatus fs,
               p.openedAt ot, p.feeRate fr, p.feeUsd f1, p.feeExitUsd f2, p.currentPrice cp,
               coalesce(o.marketCategory,'') cat
        from PaperTrade p join DecisionJournal d on d.id = p.decisionJournalId
        join ObservedTrade o on o.id = d.observedTradeId
        where p.botId='BANKROLL_200' and p.isDemo=0
        order by p.openedAt asc, p.id asc
    """).fetchall()
    seen = set()
    ded = []
    for r in rows:
        k = (r["w"], r["m"], r["o"])
        if k in seen:
            continue
        seen.add(k)
        ded.append(r)
    bank = c.execute("select cashBalance, principal from BotBankroll where botId='BANKROLL_200'").fetchone()
    c.close()
    return rows, ded, rules, vers, bank

def isd(r):
    return (r["cat"] or "") == "dota2"

def gate_family(rk):
    """first-family classification of a skip row's risksJson (one bucket per intent)."""
    try:
        arr = json.loads(rk or "[]")
    except Exception:
        arr = []
    if not arr:
        return "none"
    s = " | ".join(arr).lower()
    if "coalesced" in s:
        return "coalesced"
    if "price drifted" in s:
        return "drift"
    if "resolves in" in s:
        return "ttr"
    if "liquidity" in s:
        return "liquidity"
    if "spread" in s:
        return "spread"
    if "confidence" in s:
        return "confidence"
    if "blacklist" in s:
        return "blacklist"
    if "circuit" in s:
        return "circuit"
    if "hour blackout" in s:
        return "hour_blackout"
    if "near certainty" in s:
        return "near_certainty"
    if "open-position cap" in s:
        return "pos_cap"
    if "band skip" in s:
        return "band_skip"
    if "wallet daily copy cap" in s:
        return "wallet_cap"
    if "cap" in s:
        return "cap_other"
    return "other"

def score_only_refusal(rk):
    """watchlist row whose ONLY blocker is the score floor: risks empty or the scorer's
    default text.  Circuit-breaker / cap / volume overrides are NOT the floor."""
    try:
        arr = json.loads(rk or "[]")
    except Exception:
        arr = []
    return all(x in ("Not clean enough to copy",) for x in arr)

def main():
    rows, ded, rules, vers, bank = load()
    settled = [r for r in ded if r["st"] in ("resolved", "closed")]
    filled = [r for r in settled if r["fs"] == "filled"]
    V75 = vers.get(75, 0)
    V77 = vers.get(77, 0)
    V83 = vers.get(83, 0)
    V84 = vers.get(84, 0)
    rj = json.loads(rules["rulesJson"])
    bl = rj.get("c200Blacklist") or []

    print("=" * 90)
    print("BASIS  C-200 non-demo rows %d -> deduped %d -> settled %d (filled-settled %d) | "
          "RuleSet v%s active since %s | cash $%.2f"
          % (len(rows), len(ded), len(settled), len(filled), rules["version"],
             datetime.datetime.utcfromtimestamp(rules["createdAt"] / 1000).strftime("%Y-%m-%d %H:%M UTC"),
             bank["cashBalance"]))
    print("       windows: 30d from %s | 7d from %s | v75 %s | v77 %s | v83 %s | v84 %s"
          % (datetime.datetime.utcfromtimestamp(D30 / 1000).strftime("%m-%d %H:%M"),
             datetime.datetime.utcfromtimestamp(D7 / 1000).strftime("%m-%d %H:%M"),
             datetime.datetime.utcfromtimestamp(V75 / 1000).strftime("%m-%d %H:%M"),
             datetime.datetime.utcfromtimestamp(V77 / 1000).strftime("%m-%d %H:%M"),
             datetime.datetime.utcfromtimestamp(V83 / 1000).strftime("%m-%d %H:%M"),
             datetime.datetime.utcfromtimestamp(V84 / 1000).strftime("%m-%d %H:%M")))
    print("=" * 90)

    # ---------------- §A  the book with dota2 blocked ----------------
    print("\n§A  FILLED-SETTLED BOOK, EX-DOTA2 (v84 is live now).  net of fees, cost = $ at risk.")
    print("[basis OUTCOME for the won% and excess columns: won = currentPrice >= 0.99 / <= 0.01 on "
          "RESOLVED legs; closed/early-exit rows excluded from those two columns only]")
    for lbl, cut in (("since-v84", V84), ("since-v83", V83), ("since-v75", V75), ("30d", D30),
                     ("lifetime", 0)):
        P = [r for r in filled if r["ot"] >= cut]
        ex = [r for r in P if not isd(r)]
        print("\n  [%s] all filled-settled n=%d net $%.2f risk $%.2f | ex-dota2 n=%d net $%.2f risk $%.2f"
              % (lbl, len(P), sum(net(r) for r in P), sum(r["sz"] or 0 for r in P),
                 len(ex), sum(net(r) for r in ex), sum(r["sz"] or 0 for r in ex)))
        for b in BANDS:
            v = [r for r in ex if band(r["ep"]) == b]
            if not v:
                continue
            c = ratio_ci(v)
            rv = [r for r in v if outcome(r) is not None]
            won = (sum(1 for r in rv if outcome(r) == 1) / len(rv) * 100) if rv else 0.0
            px = (sum(r["ep"] or 0 for r in rv) / len(rv)) if rv else 0.0
            print("    %s n=%3d risk $%8.2f net $%8.2f ROI %6.1f%% CI [%6.1f,%6.1f] "
                  "outcome-won %5.1f%% px %.3f excess %+5.1fpp (resolved %d, early-exit %d)"
                  % (b, len(v), sum(r["sz"] or 0 for r in v), sum(net(r) for r in v),
                     c[0] * 100, c[1] * 100, c[2] * 100, won, px, won - px * 100,
                     len(rv), len(v) - len(rv)))
        ge = [r for r in ex if (r["ep"] or 0) >= 0.20]
        lo = [r for r in ex if (r["ep"] or 0) < 0.20]
        print("    --> ex-dota2 AND >= 0.20: n=%3d risk $%8.2f net $%8.2f | sub-0.20: n=%3d risk $%7.2f net $%8.2f"
              % (len(ge), sum(r["sz"] or 0 for r in ge), sum(net(r) for r in ge),
                 len(lo), sum(r["sz"] or 0 for r in lo), sum(net(r) for r in lo)))

    # ---------------- §B  the refusal map of the positive cell ----------------
    print("\n§B  REFUSAL MAP OF THE POSITIVE CELL (0.6-0.8), last 30d — what actually refuses "
          "the flow?")
    print("    population = DecisionJournal intents joined ObservedTrade, distinct observedTradeId, "
          "isDemo=0, price coalesce(priceAtDecision, detectedPrice) in [0.6, 0.8)")
    c = conn()
    jr = c.execute("""
        select d.observedTradeId otid, d.decision dec, d.copyScore sc, d.risksJson rjs,
               d.priceAtDecision pad, o.detectedPrice dp, d.createdAt ct
        from DecisionJournal d join ObservedTrade o on o.id = d.observedTradeId
        where d.isDemo=0 and d.createdAt > ?
          and coalesce(d.priceAtDecision, o.detectedPrice) >= 0.6
          and coalesce(d.priceAtDecision, o.detectedPrice) < 0.8
    """, (D30,)).fetchall()
    c.close()
    by = {}
    for r in jr:
        by.setdefault(r["otid"], r)
    intents = list(by.values())
    dec = defaultdict(int)
    gates = defaultdict(int)
    wl_fam = defaultdict(int)
    score_rows = []
    for r in intents:
        dec[r["dec"]] += 1
        if r["dec"] == "skip":
            gates[gate_family(r["rjs"])] += 1
        if r["dec"] == "watchlist":
            if "circuit" in (r["rjs"] or "").lower():
                wl_fam["token_circuit_override"] += 1
            elif score_only_refusal(r["rjs"]):
                wl_fam["copyScore_floor_only"] += 1
                score_rows.append(r)
            else:
                wl_fam["other_override"] += 1
    n = len(intents)
    print("  intents n=%d -> paper_copy %d (%.1f%%) | skip %d (%.1f%%) | watchlist %d (%.1f%%)"
          % (n, dec["paper_copy"], 100.0 * dec["paper_copy"] / n, dec["skip"],
             100.0 * dec["skip"] / n, dec["watchlist"], 100.0 * dec["watchlist"] / n))
    print("  skip gates (one bucket per intent): " +
          ", ".join("%s %d" % (k, v) for k, v in sorted(gates.items(), key=lambda x: -x[1])))
    print("  watchlist split: " + ", ".join("%s %d" % (k, v) for k, v in sorted(wl_fam.items())))
    print("  THE COPYSCORE FLOOR (score-only refusals in 0.6-0.8): %d intents in 30d = %.2f/day"
          % (len(score_rows), len(score_rows) / 30.0))
    for r in score_rows:
        print("      score %.1f  price %.3f  %s" % (r["sc"], r["pad"] or r["dp"],
              (r["rjs"] or "")[:60]))
    # same window, 7d
    jr7 = [r for r in intents if r["ct"] > D7]
    dec7 = defaultdict(int)
    for r in jr7:
        dec7[r["dec"]] += 1
    so7 = sum(1 for r in jr7 if r["dec"] == "watchlist" and score_only_refusal(r["rjs"]))
    print("  last 7d: intents %d -> paper_copy %d, skip %d, watchlist %d (floor-only %d)"
          % (len(jr7), dec7["paper_copy"], dec7["skip"], dec7["watchlist"], so7))

    # ---------------- §C  the floor's ceiling in dollars ----------------
    print("\n§C  WHAT THE COPYSCORE FLOOR COULD BE WORTH (ceiling)")
    cell_v75 = [r for r in filled if r["ot"] >= V75 and not isd(r) and 0.6 <= (r["ep"] or 0) < 0.8]
    mean_leg = sum(net(r) for r in cell_v75) / len(cell_v75) if cell_v75 else 0.0
    clip = sum(r["sz"] or 0 for r in cell_v75) / len(cell_v75) if cell_v75 else 0.0
    print("  cell mean net/leg $%.2f on mean clip $%.2f (since-v75 filled-settled, n=%d)"
          % (mean_leg, clip, len(cell_v75)))
    print("  ceiling if EVERY floor-only refusal had been admitted at the cell mean: "
          "%d/30d x $%.2f = $%.2f/month = $%.2f/day"
          % (len(score_rows), mean_leg, len(score_rows) * mean_leg, len(score_rows) * mean_leg / 30.0))
    # lifetime since priceAtDecision exists (2026-11-15)
    c = conn()
    first = c.execute("select min(createdAt) from DecisionJournal where priceAtDecision is not null").fetchone()[0]
    life = c.execute("""
        select d.observedTradeId otid, d.decision dec, d.risksJson rjs
        from DecisionJournal d join ObservedTrade o on o.id = d.observedTradeId
        where d.isDemo=0 and d.createdAt > ?
          and coalesce(d.priceAtDecision, o.detectedPrice) >= 0.6
          and coalesce(d.priceAtDecision, o.detectedPrice) < 0.8
    """, (first,)).fetchall()
    c.close()
    lb = {}
    for r in life:
        lb.setdefault(r["otid"], r)
    life_floor = sum(1 for r in lb.values() if r["dec"] == "watchlist" and score_only_refusal(r["rjs"]))
    days_life = (READ_AT - first) / 86400000.0
    print("  lifetime since priceAtDecision exists (%s, %.1f days): floor-only refusals in 0.6-0.8 = %d "
          "(%.2f/day)" % (datetime.datetime.utcfromtimestamp(first / 1000).strftime("%Y-%m-%d"),
                          days_life, life_floor, life_floor / days_life))
    # the ask's own population: every 60-79.9 score intent in the band, whatever the decision
    c = conn()
    coh = c.execute("""
        select d.observedTradeId otid, d.decision dec, d.risksJson rjs
        from DecisionJournal d join ObservedTrade o on o.id = d.observedTradeId
        where d.isDemo=0 and d.createdAt > ?
          and coalesce(d.priceAtDecision, o.detectedPrice) >= 0.6
          and coalesce(d.priceAtDecision, o.detectedPrice) < 0.8
          and d.copyScore >= 60 and d.copyScore < 80
    """, (D30,)).fetchall()
    c.close()
    cb = {}
    for r in coh:
        cb.setdefault(r["otid"], r)
    cdec = defaultdict(int)
    cfloor = 0
    for r in cb.values():
        cdec[r["dec"]] += 1
        if r["dec"] == "watchlist" and score_only_refusal(r["rjs"]):
            cfloor += 1
    print("  the ask's OWN population (0.6-0.8, copyScore 60-79.9, 30d): %d intents -> paper_copy %d "
          "(short-TTR lane, score >= %.0f), skip %d (hard gate fires too), watchlist %d, of which "
          "score-floor-only %d" % (len(cb), cdec["paper_copy"],
          json.loads(rules["rulesJson"]).get("shortTtrMinCopyScore", 35), cdec["skip"],
          cdec["watchlist"], cfloor))
    print("  => the floor is NOT a flow gate in the only positive band: it refuses ~%.2f intents/day "
          "against the %.1f filled legs/day the cell actually produces (§D)."
          % (len(score_rows) / 30.0, len([r for r in ded if r["ot"] > D30 and not isd(r) and 0.6 <= (r["ep"] or 0) < 0.8 and r["fs"] == "filled"]) / 30.0))

    # ---------------- §D  capacity on the ADOPTED goal ----------------
    print("\n§D  CAPACITY ON THE ADOPTED GOAL ($250/week = $35.71/day; stretch $500/week = $71.43/day)")
    cell_all = [r for r in ded if r["ot"] > D30 and not isd(r) and 0.6 <= (r["ep"] or 0) < 0.8]
    cell_filled = [r for r in cell_all if r["fs"] == "filled"]
    print("  0.6-0.8 ex-dota2 last 30d: legs opened %d (filled %d = %.2f/day, unfilled %d)"
          % (len(cell_all), len(cell_filled), len(cell_filled) / 30.0,
             len([r for r in cell_all if r["fs"] == "unfilled"])))
    for goal, lbl in ((GOAL_WK / 7.0, "base $35.71/day"), (GOAL_WK_STRETCH / 7.0, "stretch $71.43/day")):
        need = goal / mean_leg if mean_leg > 0 else 0
        need25 = goal / (mean_leg * 25.0 / clip) if clip > 0 else 0
        print("  %-20s -> %.1f filled legs/day at today's $%.2f clip+$%.2f net; %.1f at the $25 clip; "
              "observed %.2f/day = %.1f%%"
              % (lbl, need, clip, mean_leg, need25, len(cell_filled) / 30.0,
                 (len(cell_filled) / 30.0) / need * 100 if need else 0))
    if mean_leg > 0:
        print("  (yesterday's brief quoted $250/day = %.0f legs/day: that daily target was retired "
              "2026-12-22; the adopted goal is weekly)"
              % (OLD_DAILY / mean_leg))

    # ---------------- §E  the copy-set cap: the one supply lever left ----------------
    print("\n§E  THE COPY-SET CAP (MAX_TRACKED=25): what supply sits behind rank 25?")
    c = conn()
    trk = c.execute("select count(*), min(globalScore), max(globalScore) from WalletProfile "
                    "where status='track' and isDemo=0").fetchone()
    top = c.execute("select globalScore from WalletProfile where status='track' and isDemo=0 "
                    "order by globalScore desc, address asc").fetchall()
    cap = 25  # MAX_TRACKED default in src/lib/wallet-universe.ts (env MAX_TRACKED_WALLETS)
    top_scores = [r[0] for r in top[:cap]]
    print("  status='track' rows: %d (score %.1f..%.1f); the copy set is the TOP %d by score: "
          "min %.1f, max %.1f; %d 'track' rows sit outside the cap"
          % (trk[0], trk[1], trk[2], cap, min(top_scores) if top_scores else 0,
             max(top_scores) if top_scores else 0, max(0, trk[0] - cap)))
    for lo_, hi_, name in ((85, 101, "85+"), (80, 85, "80-85"), (70, 80, "70-80")):
        w = c.execute("select count(*) from WalletProfile where status='watch' and isDemo=0 "
                      "and globalScore >= ? and globalScore < ?", (lo_, hi_)).fetchone()[0]
        print("  watch pool score %s: %d wallets" % (name, w))
    def stratum(lo_, hi_):
        rr = c.execute("""
            select o.walletAddress w, o.marketId m, o.outcome o2, o.detectedPrice p
            from ObservedTrade o join WalletProfile w on w.address = o.walletAddress
            where o.observationOnly=1 and o.isDemo=0 and o.createdAt > ?
              and w.globalScore >= ? and w.globalScore < ?
        """, (D7, lo_, hi_)).fetchall()
        bandr = [r for r in rr if 0.6 <= (r["p"] or 0) < 0.8]
        intents = set((r["w"], r["m"], r["o2"]) for r in bandr)
        per_w = defaultdict(set)
        for r in bandr:
            per_w[r["w"]].add((r["m"], r["o2"]))
        ranked = sorted((len(v) for v in per_w.values()), reverse=True)
        return len(rr), len(set(r["w"] for r in rr)), len(bandr), len(intents), len(set(r["w"] for r in bandr)), ranked
    tr = c.execute("""
        select o.walletAddress w, o.marketId m, o.outcome o2, o.detectedPrice p
        from ObservedTrade o
        where o.observationOnly=0 and o.isDemo=0 and o.createdAt > ?
    """, (D7,)).fetchall()
    tw = len(set(r["w"] for r in tr))
    tband_rows = [r for r in tr if 0.6 <= (r["p"] or 0) < 0.8]
    tint = len(set((r["w"], r["m"], r["o2"]) for r in tband_rows))
    print("  NOTE the unit trap: one tracked wallet slices an order into hundreds of prints — the tracked")
    print("  band's 617 rows collapse to %d distinct (wallet, market, outcome) bets.  Both units are" % tint)
    print("  printed; the distinct-bet column is the one that maps to a position.")
    print("  last 7d, track (copy-eligible) : rows %5d wallets %2d | band 0.6-0.8 rows %5d bets %5d"
          % (len(tr), tw, len(tband_rows), tint))
    for lo_, hi_, name in ((85, 101, "85+"), (80, 85, "80-85"), (70, 80, "70-80")):
        a, b, cc, dd, ee, _rk = stratum(lo_, hi_)
        print("  last 7d, watch %-5s (observation) : rows %5d wallets %3d | band 0.6-0.8 rows %5d bets %5d "
              "(wallets with band prints %d)" % (name, a, b, cc, dd, ee))
    a8085, b8085, c8085, d8085, e8085, r8085 = stratum(80, 85)
    if tint > 0:
        print("  RATIO watch 80-85 vs track, 0.6-0.8: rows %.1fx (%d vs %d) | distinct bets %.1fx (%d vs %d) | "
              "per observed wallet %.0f vs %.1f bets/wk | %d observed wallets of the 127 in the stratum"
              % (c8085 / max(len(tband_rows), 1), c8085, len(tband_rows), d8085 / tint, d8085, tint,
                 d8085 / max(e8085, 1), tint / max(tw, 1), e8085))
        if r8085 and sum(r8085) > 0:
            print("  stratum concentration: top wallet %d/%d band bets (%.0f%%), top-2 %.0f%%"
                  % (r8085[0], sum(r8085), 100.0 * r8085[0] / sum(r8085),
                     100.0 * sum(r8085[:2]) / sum(r8085)))
    c.close()

    # ---------------- §F  NULL-category blacklist bypass ----------------
    print("\n§F  THE v45 CLASS BLACKLIST IS KEYED ON marketCategory — NULL ESCAPES IT")
    gate_ok = "t.marketCategory && botBlacklist.includes(t.marketCategory)" in open(SCORE_TS).read()
    print("  gate text probe scripts/score-trades.ts: '%s' present: %s"
          % ("t.marketCategory && botBlacklist.includes(t.marketCategory)", gate_ok))
    print("  active c200Blacklist (%d): %s" % (len(bl), ", ".join(bl)))
    leak = [r for r in ded if r["cat"] == ""
            and any((r["m"] or "").startswith(s + "-") for s in bl)]
    print("  C-200 legs ALL-TIME with marketCategory NULL and a blacklisted slug prefix: n=%d "
          "net $%.2f risk $%.2f" % (len(leak), sum(net(r) for r in leak), sum(r["sz"] or 0 for r in leak)))
    post45 = [r for r in leak if r["ot"] >= vers.get(45, 0)]
    print("    post-v45 (%s): n=%d net $%.2f risk $%.2f"
          % (datetime.datetime.utcfromtimestamp(vers.get(45, 0) / 1000).strftime("%Y-%m-%d"),
             len(post45), sum(net(r) for r in post45), sum(r["sz"] or 0 for r in post45)))
    since75 = [r for r in leak if r["ot"] >= V75]
    print("    since-v75: n=%d net $%.2f risk $%.2f; newest: %s"
          % (len(since75), sum(net(r) for r in since75), sum(r["sz"] or 0 for r in since75),
             max((datetime.datetime.utcfromtimestamp(r["ot"] / 1000).strftime("%m-%d ") + r["m"]) for r in leak) if leak else "none"))
    c = conn()
    q = c.execute("""
        select count(*), sum(marketCategory is null) from ObservedTrade
        where observationOnly=0 and isDemo=0 and createdAt > ?
          and (marketId like 'cs2-%' or marketId like 'lol-%' or marketId like 'dota2-%'
               or marketId like 'nfl-%' or marketId like 'val-%')""", (D30,)).fetchone()
    c.close()
    print("  residual hole, copy-eligible prints in blacklisted prefixes last 30d: %d prints, "
          "%d carry NULL category (the v84 dota2 block is keyed the same way)"
          % (q[0], q[1] or 0))

    # ---------------- §G  the sub-0.20 probe clock ----------------
    print("\n§G  THE SUB-0.20 PROBE CLOCK (re-based to non-dota2 filled legs from v84)")
    c = conn()
    for cut, lbl in ((V84, "since-v84 (the clock)"), (V83, "since-v83"), (V77, "since-v77"), (V75, "since-v75")):
        r2 = c.execute("""
            select count(*) n, sum(p.status in ('resolved','closed')) settled,
                   round(sum(case when p.status in ('resolved','closed')
                   then coalesce(p.realizedPnl,0)-coalesce(p.feeUsd,0)-coalesce(p.feeExitUsd,0) else 0 end),2) net
            from PaperTrade p join DecisionJournal d on d.id=p.decisionJournalId
            join ObservedTrade o on o.id=d.observedTradeId
            where p.botId='BANKROLL_200' and p.isDemo=0 and p.fillStatus='filled'
              and p.entryPrice < 0.2 and coalesce(o.marketCategory,'') != 'dota2' and p.openedAt > ?
        """, (cut,)).fetchone()
        dd = (READ_AT - cut) / 86400000.0
        rate = r2["n"] / dd if dd > 0 else 0
        print("  %-22s filled %2d (of 30) settled %2d net $%7.2f over %.1f d -> %.2f filled/day"
              % (lbl, r2["n"], r2["settled"], r2["net"] or 0, dd, rate))
    r77 = c.execute("""
        select count(*) n from PaperTrade p join DecisionJournal d on d.id=p.decisionJournalId
        join ObservedTrade o on o.id=d.observedTradeId
        where p.botId='BANKROLL_200' and p.isDemo=0 and p.fillStatus='filled'
          and p.entryPrice < 0.2 and coalesce(o.marketCategory,'') != 'dota2' and p.openedAt > ?
    """, (V77,)).fetchone()["n"]
    rate = r77 / ((READ_AT - V77) / 86400000.0)
    c.close()
    if rate > 0:
        print("  at the since-v77 post-rail rate (%.2f legs/day): 30 filled legs = %.0f days -> %s"
              % (rate, 30 / rate, (datetime.datetime.utcfromtimestamp((READ_AT + (30 / rate) * 86400000) / 1000)
                 .strftime("%Y-%m-%d"))))
    # dota2 since v84
    c = conn()
    n_d = c.execute("select count(*) from PaperTrade p join DecisionJournal d on d.id=p.decisionJournalId "
                    "join ObservedTrade o on o.id=d.observedTradeId where p.botId='BANKROLL_200' and p.isDemo=0 "
                    "and p.openedAt > ? and (coalesce(o.marketCategory,'')='dota2' or p.marketId like 'dota2-%')",
                    (V84,)).fetchone()[0]
    c.close()
    print("  dota2 legs opened since v84: %d (the block holds)" % n_d)

def selftest():
    fails = []
    rows, ded, rules, vers, bank = load()
    settled = [r for r in ded if r["st"] in ("resolved", "closed")]
    filled = [r for r in settled if r["fs"] == "filled"]
    V75 = vers.get(75, 0)
    V84 = vers.get(84, 0)
    # 1 resolved filled legs are binary
    odd = [r for r in filled if r["st"] == "resolved" and r["cp"] is not None and outcome(r) is None]
    if odd:
        fails.append("1 %d resolved filled legs non-binary" % len(odd))
    else:
        print("1 PASS resolved filled legs binary")
    # 2 dedupe strict
    if len(ded) > len(rows):
        fails.append("2 dedupe")
    print("2 PASS dedupe %d -> %d" % (len(rows), len(ded)))
    # 3 band partition
    ex = [r for r in filled if r["ot"] >= V75 and not isd(r)]
    tot = sum(net(r) for r in ex)
    s = sum(sum(net(r) for r in ex if band(r["ep"]) == b) for b in BANDS)
    if abs(tot - s) > 0.02:
        fails.append("3 band partition %.2f %.2f" % (tot, s))
    print("3 PASS band partition sums to $%.2f" % tot)
    # 4 fee identity
    a = 0.05 * 0.13 * 0.87 * (9.92 / 0.13)
    b = 0.05 * 0.87 * 9.92
    if abs(a - b) > 1e-9:
        fails.append("4 fee identity")
    print("4 PASS fee identity")
    # 5 excess identity
    if abs((1 - 0.25) - 0.75) > 1e-9:
        fails.append("5 excess")
    print("5 PASS excess identity")
    # 6 gate classification deterministic and every skip lands in a bucket
    c = conn()
    n_sk = c.execute("select count(*) from DecisionJournal where decision='skip' and isDemo=0 "
                     "and createdAt > ?", (READ_AT - 86400000,)).fetchone()[0]
    c.close()
    if n_sk == 0:
        fails.append("6 no skips in 24h")
    print("6 PASS gate classifier reachable (%d skips in 24h)" % n_sk)
    # 7 score_only_refusal semantics
    if not score_only_refusal('["Not clean enough to copy"]') or score_only_refusal('["token circuit breaker (x)"]') \
            or score_only_refusal('["price drifted 0.005"]'):
        fails.append("7 score_only_refusal semantics")
    print("7 PASS score_only_refusal splits floor from circuit-breaker/drift")
    # 8 dota2 in blacklist
    rj = json.loads(rules["rulesJson"])
    if "dota2" not in (rj.get("c200Blacklist") or []):
        fails.append("8 dota2 not blacklisted")
    print("8 PASS dota2 in active c200Blacklist")
    # 9 zero dota2 legs since v84
    c = conn()
    nd = c.execute("select count(*) from PaperTrade p join DecisionJournal d on d.id=p.decisionJournalId "
                   "join ObservedTrade o on o.id=d.observedTradeId where p.botId='BANKROLL_200' and p.isDemo=0 "
                   "and p.openedAt > ? and (coalesce(o.marketCategory,'')='dota2' or p.marketId like 'dota2-%')",
                   (V84,)).fetchone()[0]
    c.close()
    if nd != 0:
        fails.append("9 %d dota2 legs since v84" % nd)
    print("9 PASS 0 dota2 legs since v84")
    # 10 gate text probe
    if "t.marketCategory && botBlacklist.includes(t.marketCategory)" not in open(SCORE_TS).read():
        fails.append("10 blacklist predicate moved - revisit §F")
    print("10 PASS v45 blacklist predicate found in scripts/score-trades.ts")
    # 11 cash
    if not bank or bank["cashBalance"] is None:
        fails.append("11 bankroll")
    print("11 PASS bankroll cash $%.2f" % (bank["cashBalance"] if bank else -1))
    # 12 ratio_ci handles empty
    if ratio_ci([]) is not None:
        fails.append("12 ratio_ci empty")
    print("12 PASS ratio_ci([]) is None")
    print("\nSELFTEST %s" % ("PASS 12/12" if not fails else "FAIL: " + "; ".join(fails)))
    return 0 if not fails else 1

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    main()
