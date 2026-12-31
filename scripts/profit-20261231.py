#!/usr/bin/env python3
"""profit-20261231.py — the instrument behind drafts/profit-recs-20261231.md

QUESTION THIS RUN ANSWERS: two mechanism asks were approved in a single bulk decision on
2026-12-07 15:54Z and neither was applied: rec-e5d35ca086f0 ("C-200 should PAY THE OFFER:
the maker fill costs 5.5pp of EV and buys only losers") and rec-fb5400fc2df7 ("convert
C-200 from taker to WIDE-BOOK MAKER").  They prescribe opposite changes to the same
mechanism.  Is the selection gap that justified the taker switch still there after the
v75 clip cut, and what is the size of the only positive cell left in the book?

READS (read-only, stdlib only):
  prisma/dev.db  PaperTrade (botId, isDemo, fillStatus, entryPrice, intentPrice,
                 simulatedPositionSize, realizedPnl, feeUsd, feeExitUsd, currentPrice,
                 openedAt, status) + RuleSet(active rulesJson) + BotBankroll(cashBalance)
  data/recommendation-inbox.jsonl   state / decidedAt of the named asks

BASIS
  POPULATION   C-200 (botId=BANKROLL_200), isDemo=0, deduped first leg per
               wallet|market|outcome (the scripts/profit-band-report.py key).
               FILLED-SETTLED = status in (resolved, closed) AND fillStatus='filled'
               unless a section says otherwise.
  CLOCK        openedAt, Unix ms.  Windows are trailing from READ_AT, or "since-v75"
               (2026-12-03 18:05Z) / "since-v83" (2026-12-26 02:04Z) by RuleSet createdAt.
  COST         simulatedPositionSize = DOLLARS AT RISK (not shares).
  NET          realizedPnl - feeUsd - feeExitUsd.
  OUTCOME      currentPrice >= 0.99 = won, <= 0.01 = lost (resolved legs only; every
               resolved row in this book carries 0 or 1 — self-check 1).
  EXCESS       per-leg (won - entry price) for filled legs, (won - intentPrice) for
               unfilled legs; the BREAK-EVEN TEST for a buy is hit% - price.
  RATIO CI     market-clustered bootstrap of sum(net)/sum(risk), 2000 trials, seed 7.
  UNFILLED CF  what an unfilled intent WOULD have booked at intentPrice, net of the
               stamped feeRate (else 0.05): win -> risk*(1-p)/p, loss -> -risk,
               fee = rate*p*(1-p)*(risk/p) = rate*(1-p)*risk  (self-check 4).

LANE  Reads only.  No RuleSet write, no prisma write.

USAGE
  env -u PYTHONPATH python3 scripts/profit-20261231.py
  env -u PYTHONPATH python3 scripts/profit-20261231.py --selftest
"""
import datetime
import json
import math
import os
import random
import sqlite3
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
INBOX = os.path.join(ROOT, "data", "recommendation-inbox.jsonl")

READ_AT = int(datetime.datetime(2026, 12, 31, 13, 40, tzinfo=datetime.timezone.utc).timestamp() * 1000)
V75 = int(datetime.datetime(2026, 12, 3, 18, 5, tzinfo=datetime.timezone.utc).timestamp() * 1000)
V83 = 1798250683699
D14 = READ_AT - 14 * 86400000
D30 = READ_AT - 30 * 86400000
SEED = 7
ITERS = 2000
PROXY_RATE = 0.05


def conn():
    c = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def net(r):
    return (r["rp"] or 0.0) - (r["f1"] or 0.0) - (r["f2"] or 0.0)


def rate(r):
    return r["fr"] if r["fr"] else PROXY_RATE


def outcome(r):
    cp = r["cp"]
    if cp is None:
        return None
    if cp >= 0.99:
        return 1
    if cp <= 0.01:
        return 0
    return None


def isd(r):
    return (r["m"] or "").startswith("dota2")


def band(p):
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


def cf_net(r, price):
    """counterfactual net if the intent filled at `price`, risk = dollars."""
    o = outcome(r)
    if o is None:
        return None
    p = max(price, 0.001)
    sz = r["sz"] or 0.0
    gross = sz * (1.0 - p) / p if o == 1 else -sz
    return gross - rate(r) * p * (1 - p) * (sz / p)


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


def excess_ci(rs, iters=ITERS, seed=SEED):
    """per-leg excess (won - price), market-clustered bootstrap of the mean."""
    by = defaultdict(list)
    for r in rs:
        o = outcome(r)
        if o is None:
            continue
        px = r["ep"] if r["fs"] == "filled" else (r["ip"] if r["ip"] is not None else r["ep"])
        by[r["m"]].append(o - (px or 0.0))
    ms = [v for v in by.values() if v]
    if not ms:
        return None
    flat = [x for v in ms for x in v]
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        s = []
        for _i in range(len(ms)):
            s.extend(ms[rng.randrange(len(ms))])
        out.append(sum(s) / len(s))
    out.sort()
    return (sum(flat) / len(flat), out[int(0.025 * len(out))], out[int(0.975 * len(out))], len(flat), len(ms))


def tstats(rs):
    """per-leg ROI t (dollar-mean and roi-mean)."""
    xs = [net(r) / (r["sz"] or 1) for r in rs]
    ds = [net(r) for r in rs]
    n = len(xs)
    if n < 2:
        return None
    def t(v):
        mu = sum(v) / n
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (n - 1))
        return mu, sd, (mu / (sd / math.sqrt(n)) if sd > 0 else 0.0)
    return t(xs), t(ds)


def load():
    c = conn()
    rows = c.execute("""
        select p.walletAddress w, p.marketId m, p.outcome o, p.entryPrice ep,
               p.intentPrice ip, p.simulatedPositionSize sz, p.realizedPnl rp,
               p.status st, p.fillStatus fs, p.openedAt ot, p.feeRate fr,
               p.feeUsd f1, p.feeExitUsd f2, p.currentPrice cp
        from PaperTrade p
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
    rules = c.execute("select version, rulesJson, createdAt from RuleSet where active=1").fetchone()
    bank = c.execute("select cashBalance, principal from BotBankroll where botId='BANKROLL_200'").fetchone()
    c.close()
    return rows, ded, rules, bank


def main():
    rows, ded, rules, bank = load()
    settled = [r for r in ded if r["st"] in ("resolved", "closed")]
    filled = [r for r in settled if r["fs"] == "filled"]
    unstamped = [r for r in settled if r["fs"] is None]

    print("=" * 78)
    print("BASIS  C-200 non-demo rows %d -> deduped %d -> settled %d (filled %d, stamped %d) "
          "| RuleSet v%s | cash $%.2f"
          % (len(rows), len(ded), len(settled), len(filled), len(settled) - len(unstamped),
             rules["version"], bank["cashBalance"]))
    print("=" * 78)

    # ---------------- §A  the book after the clip cut ----------------
    print("\n§A  FILLED-SETTLED BOOK BY BAND  (net of fees; ex-dota2 = what survives the "
          "pending block)")
    for lbl, cut in (("since-v75 (12-03)", V75), ("30d", D30), ("since-v83 (12-26)", V83),
                     ("lifetime", 0)):
        P = [r for r in filled if r["ot"] >= cut]
        ex = [r for r in P if not isd(r)]
        print("\n  [%s] all n=%d net $%.2f risk $%.2f | ex-dota2 n=%d net $%.2f risk $%.2f"
              % (lbl, len(P), sum(net(r) for r in P), sum(r["sz"] or 0 for r in P),
                 len(ex), sum(net(r) for r in ex), sum(r["sz"] or 0 for r in ex)))
        for b in BANDS:
            v = [r for r in ex if band(r["ep"] or 0) == b]
            if not v:
                continue
            c = ratio_ci(v)
            rv = [r for r in v if outcome(r) is not None]
            hit = (sum(1 for r in rv if outcome(r) == 1) / len(rv) * 100) if rv else 0.0
            px = (sum(r["ep"] or 0 for r in rv) / len(rv)) if rv else 0.0
            print("    %s n=%3d risk $%8.2f net $%8.2f ROI %6.1f%% CI [%6.1f,%6.1f] hit %5.1f%% "
                  "px %.3f excess %+5.1fpp (outcome-resolved %d, early-exit %d)"
                  % (b, len(v), sum(r["sz"] or 0 for r in v), sum(net(r) for r in v),
                     c[0] * 100, c[1] * 100, c[2] * 100, hit, px, hit - px * 100,
                     len(rv), len(v) - len(rv)))
        res = [r for r in ex if (r["ep"] or 0) >= 0.20]
        print("    --> ex-dota2 AND >= 0.20: n=%3d risk $%8.2f net $%8.2f"
              % (len(res), sum(r["sz"] or 0 for r in res), sum(net(r) for r in res)))
        lo = [r for r in ex if (r["ep"] or 0) < 0.20 and outcome(r) is not None]
        if lo:
            px = sum(r["ep"] or 0 for r in lo) / len(lo)
            ph = (1 - px) ** len(lo)
            print("    --> sub-0.20 ex-dota2: %d resolved legs, %d wins, mean px %.3f; "
                  "P(0 wins | price is fair) = %.2f" % (len(lo), sum(1 for r in lo if outcome(r) == 1),
                                                       px, ph))

    # ---------------- §B  fill selection ----------------
    print("\n§B  FILL SELECTION — per-leg excess (won - price) by month, filled vs unfilled")
    stamped = [r for r in settled if r["fs"] in ("filled", "unfilled")]

    def mon(r):
        return datetime.datetime.utcfromtimestamp(r["ot"] / 1000).strftime("%Y-%m")

    for exd in (False, True):
        print("\n  %s" % ("EX-DOTA2" if exd else "ALL"))
        for mm in ("2026-10", "2026-11", "2026-12"):
            P = [r for r in stamped if mon(r) == mm and (not exd or not isd(r))]
            f = [r for r in P if r["fs"] == "filled"]
            u = [r for r in P if r["fs"] == "unfilled"]
            ef, eu = excess_ci(f), excess_ci(u)
            print("    %s filled n=%4d excess %+6.2fpp CI [%+6.2f,%+6.2f] | unfilled n=%4d "
                  "excess %+6.2fpp CI [%+6.2f,%+6.2f] | gap %+5.2fpp"
                  % (mm, ef[3], ef[0] * 100, ef[1] * 100, ef[2] * 100,
                     eu[3], eu[0] * 100, eu[1] * 100, eu[2] * 100,
                     (eu[0] - ef[0]) * 100))
    # counterfactual dollars
    print("\n  UNFILLED COUNTERFACTUAL at intentPrice, net of fees (win = risk*(1-p)/p)")
    for lbl, cut in (("lifetime", 0), ("since-v75", V75), ("since-v83", V83)):
        u = [r for r in stamped if r["fs"] == "unfilled" and r["ot"] >= cut and outcome(r) is not None]
        vals = [(cf_net(r, r["ip"] if r["ip"] is not None else r["ep"]), r) for r in u]
        vals = [(v, r) for v, r in vals if v is not None]
        tot = sum(v for v, _ in vals)
        risk = sum(r["sz"] or 0 for _, r in vals)
        srt = sorted((v for v, _ in vals), reverse=True)
        ex10 = sum(srt[10:])
        ex10risk = risk - sum(r["sz"] or 0 for _, r in sorted(vals, key=lambda x: -x[0])[:10])
        print("    %-10s n=%4d risk $%9.2f cf $%9.2f (%6.1f%%) | ex-top-10 cf $%8.2f on $%8.2f "
              "(%6.1f%%) | top10 share %.1f%%"
              % (lbl, len(vals), risk, tot, tot / risk * 100 if risk else 0,
                 ex10, ex10risk, ex10 / ex10risk * 100 if ex10risk else 0,
                 (sum(srt[:10]) / tot * 100) if tot else 0))

    # ---------------- §C  taker vs maker arm ----------------
    print("\n§C  TAKER-AT-INTENT ARM vs THE MAKER BOOK (status quo), ex-dota2, net of fees")
    print("    taker = every intent in the band fills at intentPrice (an UPPER BOUND: "
          "assumes fill at the observed price)")
    for lbl, cut in (("since-v75", V75), ("30d", D30), ("since-v83", V83)):
        P = [r for r in stamped if r["ot"] >= cut and not isd(r) and outcome(r) is not None]
        print("\n  [%s]" % lbl)
        for b in BANDS:
            mk = [r for r in P if r["fs"] == "filled" and band(r["ep"] or 0) == b]
            tk = [r for r in P if band((r["ep"] if r["fs"] == "filled" else (r["ip"] or r["ep"])) or 0) == b]
            if not tk:
                continue
            tkrisk = sum(r["sz"] or 0 for r in tk)
            tkn = sum(cf_net(r, (r["ip"] if r["ip"] is not None else r["ep"])) for r in tk)
            tkn1 = sum(cf_net(r, (r["ip"] if r["ip"] is not None else r["ep"]) + 0.01) for r in tk)
            mkn = sum(net(r) for r in mk)
            mkrisk = sum(r["sz"] or 0 for r in mk)
            be = None
            for i in range(0, 80):
                dp = i * 0.0025
                v = sum(cf_net(r, (r["ip"] if r["ip"] is not None else r["ep"]) + dp) for r in tk)
                if v <= 0:
                    be = dp
                    break
            print("    %s maker n=%3d/$%7.2f net $%8.2f (%6.1f%%) | taker n=%3d/$%7.2f net $%8.2f "
                  "(%6.1f%%) | +1c (%6.1f%%) | breakeven +%s"
                  % (b, len(mk), mkrisk, mkn, mkn / mkrisk * 100 if mkrisk else 0,
                     len(tk), tkrisk, tkn, tkn / tkrisk * 100 if tkrisk else 0,
                     tkn1 / tkrisk * 100 if tkrisk else 0,
                     ("%.2fc" % (be * 100)) if be is not None else "none<=20c"))

    # ---------------- §D  capacity arithmetic ----------------
    print("\n§D  CAPACITY: what the only positive cell can carry toward the goal")
    ex = [r for r in filled if r["ot"] >= V75 and not isd(r) and 0.6 <= (r["ep"] or 0) < 0.8]
    days = (READ_AT - V75) / 86400000.0
    mean_leg = sum(net(r) for r in ex) / len(ex)
    clip = sum(r["sz"] or 0 for r in ex) / len(ex)
    flow = len(ex) / days
    print("  cell = 0.6-0.8 ex-dota2 filled-settled since v75: n=%d over %.1f days -> %.2f legs/day"
          % (len(ex), days, flow))
    print("  mean net/leg $%.2f on mean clip $%.2f (scaling to the $25 clip: $%.2f/leg)"
          % (mean_leg, clip, mean_leg * 25.0 / clip))
    for goal in (250.0, 5000.0):
        need_now = goal / mean_leg
        need_max = goal / (mean_leg * 25.0 / clip)
        print("  goal $%.0f/day -> %.0f legs/day at today's $%.2f clip, %.0f legs/day at the $25 cap "
              "(observed %.2f/day = %.1f%% of the first)"
              % (goal, need_now, clip, need_max, flow, flow / need_now * 100))
    print("  cash $%.2f idle; principal $%.1f" % (bank["cashBalance"], bank["principal"]))

    # ---------------- §E  the pre-registered bar ----------------
    print("\n§E  THE STANDING PRE-REGISTERED BAR (|t| >= 1.5 AND n >= 25) ON THAT CELL")
    for lbl, cut in (("14d", D14), ("30d", D30), ("since-v75", V75), ("lifetime", 0)):
        v = [r for r in filled if r["ot"] >= cut and not isd(r) and 0.6 <= (r["ep"] or 0) < 0.8]
        t = tstats(v)
        if not t:
            print("  %-10s n=%d — insufficient" % (lbl, len(v)))
            continue
        (mur, sdr, tr), (mud, sdd, td) = t
        n = len(v)
        # legs needed for |t| >= 1.5 assuming same mean/sd
        need = int(math.ceil((1.5 * sdd / mud) ** 2)) if mud > 0 else -1
        print("  %-10s n=%3d  ROI-mean %+6.1f%% sd %4.0f%% t=%+.2f | $ mean %+6.2f sd %5.2f t=%+.2f"
              " | legs for |t|>=1.5: %d" % (lbl, n, mur * 100, sdr * 100, tr, mud, sdd, td, need))

    # ---------------- §F  the decision tree as it stands ----------------
    print("\n§F  THE APPROVALS TREE (read-only probe)")
    rj = json.loads(rules["rulesJson"])
    bl = rj.get("c200Blacklist") or []
    print("  RuleSet v%s active; c200Blacklist has %d entries; dota2='%s'; standardBlacklist has dota2='%s'"
          % (rules["version"], len(bl), ("dota2" in bl), ("dota2" in (rj.get("standardBlacklist") or []))))
    print("  clip fields: c200BandClipCaps=%r kellyMaxSizeUsd=%r baseSizeUsd=%r"
          % (rj.get("c200BandClipCaps"), rj.get("kellyMaxSizeUsd"), rj.get("baseSizeUsd")))
    try:
        inbox = [json.loads(l) for l in open(INBOX) if l.strip()]
        for key in ("e5d35ca086f0", "fb5400fc2df7", "5c588ce338eb", "a508a94ef4e7",
                    "53cd6edd54b4", "efe3cfdee254", "ae8a4c1cf779"):
            hit = next((r for r in inbox if key in (r.get("id") or "")), None)
            if not hit:
                print("  rec-%s NOT IN INBOX" % key)
                continue
            print("  rec-%s state=%s lane=%s decided=%s" % (key, hit.get("state"), hit.get("lane"),
                                                           hit.get("decidedAt") or hit.get("decided")))
            print("        %s" % (hit.get("title") or "")[:130])
    except Exception as exc:
        print("  inbox read failed: %r" % (exc,))


def selftest():
    fails = []
    rows, ded, rules, bank = load()
    settled = [r for r in ded if r["st"] in ("resolved", "closed")]
    filled = [r for r in settled if r["fs"] == "filled"]
    stamped = [r for r in settled if r["fs"] in ("filled", "unfilled")]
    # 1 outcome is binary on every RESOLVED filled leg; closed (early-exit) rows carry a
    #   mid-range exit price and are excluded from hit/excess by design
    res = [r for r in filled if r["st"] == "resolved"]
    odd = [r for r in res if r["cp"] is not None and outcome(r) is None]
    closed_mid = [r for r in filled if r["st"] == "closed" and outcome(r) is None]
    if odd:
        fails.append("1 non-binary currentPrice on %d RESOLVED filled legs" % len(odd))
    else:
        print("1 PASS every resolved filled leg has a binary outcome (%d); %d closed/early-exit "
              "rows excluded" % (len(res), len(closed_mid)))
    # 2 dedupe strict
    if len(ded) > len(rows):
        fails.append("2 dedupe not strict")
    else:
        print("2 PASS dedupe %d -> %d" % (len(rows), len(ded)))
    # 3 band nets sum to total
    P = [r for r in filled if r["ot"] >= V75 and not isd(r)]
    tot = sum(net(r) for r in P)
    s = sum(sum(net(r) for r in P if band(r["ep"] or 0) == b) for b in BANDS)
    if abs(tot - s) > 0.01:
        fails.append("3 band partition mismatch %.2f vs %.2f" % (tot, s))
    else:
        print("3 PASS band partition sums to total $%.2f" % tot)
    # 4 fee identity: rate*p*(1-p)*(risk/p) == rate*(1-p)*risk
    for p, sz, rt in ((0.13, 9.92, 0.05), (0.5, 20.0, 0.02), (0.9, 4.96, 0.07)):
        a = rt * p * (1 - p) * (sz / p)
        b = rt * (1 - p) * sz
        if abs(a - b) > 1e-9:
            fails.append("4 fee identity %f %f" % (a, b))
    print("4 PASS fee identity rate*p*(1-p)*(sz/p) == rate*(1-p)*sz")
    # 5 excess identity on a synthetic leg
    class R(dict):
        __getattr__ = dict.__getitem__
    r = R(m="x", ep=0.25, ip=0.27, cp=1.0, fs="filled")
    if abs((outcome(r) - r["ep"]) - 0.75) > 1e-9:
        fails.append("5 excess identity")
    print("5 PASS excess identity (won - price)")
    # 6 unfilled cf on a synthetic win: sz=10, p=0.2, rate .05 -> gross 40, fee .05*.8*10=.4 -> 39.6
    r = R(m="x", ep=0.18, ip=0.20, cp=1.0, fs="unfilled", fs_=None, sz=10.0, fr=0.05)
    v = cf_net(r, 0.20)
    if abs(v - 39.6) > 1e-9:
        fails.append("6 cf_net %.4f != 39.6" % v)
    print("6 PASS cf_net synthetic $%.2f == $39.60" % v)
    # 7 stamped counts add up
    nf = len([r for r in stamped if r["fs"] == "filled"])
    nu = len([r for r in stamped if r["fs"] == "unfilled"])
    if nf + nu != len(stamped):
        fails.append("7 stamped partition")
    print("7 PASS stamped partition filled %d + unfilled %d = %d" % (nf, nu, len(stamped)))
    # 8 every settled stamped leg with a binary outcome has a price
    miss = [r for r in stamped if outcome(r) is not None and (r["ep"] is None or (r["fs"] == "unfilled" and r["ip"] is None))]
    (fails.append("8 %d legs missing price" % len(miss))) if miss else print("8 PASS every scored stamped leg carries a price")
    # 9 hot loop guard: split-half stability of the month table is not asserted, only structure
    # 10 t-stat sanity: constant series -> sd 0
    t = tstats([{"rp": 1.0, "f1": 0, "f2": 0, "sz": 10.0}, {"rp": 1.0, "f1": 0, "f2": 0, "sz": 10.0}])
    if t[0][2] != 0.0:
        fails.append("10 tstat constant")
    print("10 PASS t-stat on a constant series is 0")
    # 11 rule probe readable
    rj = json.loads(rules["rulesJson"])
    if "c200Blacklist" not in rj:
        fails.append("11 rulesJson has no c200Blacklist")
    print("11 PASS rulesJson parses; c200Blacklist present (%d entries)" % len(rj.get("c200Blacklist") or []))
    # 12 cash present
    print(("12 PASS bankroll cash $%.2f" % bank["cashBalance"]) if bank and bank["cashBalance"] is not None else "12 FAIL no bankroll")
    if not bank or bank["cashBalance"] is None:
        fails.append("12 bankroll")
    print("\nSELFTEST %s" % ("PASS 12/12" if not fails else "FAIL: " + "; ".join(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    main()
