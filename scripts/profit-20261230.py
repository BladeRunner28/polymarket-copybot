#!/usr/bin/env python3
"""profit-20261230.py — the instrument behind drafts/profit-recs-20261230.md

QUESTION THIS RUN ANSWERS: the 2026-12-29 13:26Z decision on rec-efe3cfdee254 picked
option (b) -- demote wallet 0x52b7fc8a (SimpleTony) track->watch instead of blocking the
dota2 category.  Is that decision IN FORCE, and what is the money doing meanwhile?

READS (read-only, stdlib only):
  prisma/dev.db   PaperTrade + DecisionJournal(ruleSetVersion, copyScore, reasonsJson) +
                  ObservedTrade(marketCategory) + WalletProfile(status, globalScore) +
                  RuleSet(active rulesJson)
  data/recommendation-inbox.jsonl   the decided ask (state, decided, choice)

BASIS (every number below is printed with it):
  POPULATION   C-200 (botId=BANKROLL_200), isDemo=0, deduped first leg per
               wallet|market|outcome (same key as scripts/profit-band-report.py).
  CLOCK        openedAt (Unix ms).  Windows are trailing from READ_AT unless "post-v83"
               (openedAt >= the active RuleSet row's createdAt, 2026-12-26 02:04Z).
  COST         simulatedPositionSize = DOLLARS AT RISK (not shares).
  NET          realizedPnl - feeUsd - feeExitUsd  (realizedPnl is already fill-aware:
               fillStatus='unfilled' legs settle at 0.00).
  CI           market-clustered bootstrap of the RATIO  sum(net)/sum(risk), 3000 trials,
               seed 7.  Cluster = marketId.  This is the same estimand as the printed
               ROI (notional-weighted), not a mean-of-legs CI -- the two disagree when
               clip sizes vary, and a review must not quote one beside the other.
  HIT / EXCESS filled-and-settled legs only; excess = hit% - mean entry price, i.e.
               the break-even test for a BUY (fees are the extra hurdle, not applied here).

LANE   This file reads only.  No RuleSet write, no prisma write, no WalletProfile write.

USAGE
  env -u PYTHONPATH python3 scripts/profit-20261230.py
  env -u PYTHONPATH python3 scripts/profit-20261230.py --selftest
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
INBOX = os.path.join(ROOT, "data", "recommendation-inbox.jsonl")

# frozen clocks for reproducibility; the review is written at READ_AT
READ_AT = int(datetime.datetime(2026, 12, 30, 13, 40, tzinfo=datetime.timezone.utc).timestamp() * 1000)
DECIDED_REC = "rec-efe3cfdee254"          # the 12-29 dota2 ask
DECIDED_AT = int(datetime.datetime(2026, 12, 29, 13, 26, 41, tzinfo=datetime.timezone.utc).timestamp() * 1000)
ST_WALLET = "0x52b7fc8a97df5f18974c06a83909f60c81010aa1"  # SimpleTony
ITERS = 3000
SEED = 7


def is_dota2(market_id):
    return (market_id or "").startswith("dota2")


def net(r):
    return (r["pnl"] or 0.0) - (r["f1"] or 0.0) - (r["f2"] or 0.0)


def ratio_ci(rows, iters=ITERS, seed=SEED):
    """Market-clustered bootstrap of sum(net)/sum(risk). Returns (lo, hi, point)."""
    rng = random.Random(seed)
    bym = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        bym[r["marketId"]][0] += net(r)
        bym[r["marketId"]][1] += (r["sz"] or 0.0)
    ms = list(bym.values())
    tot = sum(x[1] for x in ms)
    if not ms or tot == 0:
        return None
    out = []
    for _ in range(iters):
        sn = sr = 0.0
        for _i in range(len(ms)):
            a, b = ms[rng.randrange(len(ms))]
            sn += a
            sr += b
        if sr > 0:
            out.append(sn / sr)
    out.sort()
    return out[int(0.025 * len(out))], out[int(0.975 * len(out))], sum(x[0] for x in ms) / tot


def ymd(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def load(con):
    rows = [dict(r) for r in con.execute("""
        SELECT p.walletAddress w, p.marketId, p.outcome, p.entryPrice px,
               p.simulatedPositionSize sz, p.realizedPnl pnl, p.feeUsd f1, p.feeExitUsd f2,
               p.status st, p.fillStatus fs, p.openedAt op, p.closedAt cl,
               j.ruleSetVersion rv, j.copyScore cs, j.reasonsJson rj,
               o.marketCategory cat
        FROM PaperTrade p
        LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
        LEFT JOIN ObservedTrade o ON o.id = j.observedTradeId
        WHERE p.isDemo = 0 AND p.botId = 'BANKROLL_200'
        ORDER BY p.openedAt, p.id
    """)]
    seen = set()
    legs = []
    for r in rows:
        k = (r["w"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        legs.append(r)
    return rows, legs


def settled(rs):
    return [r for r in rs if r["st"] in ("closed", "resolved") and r["pnl"] is not None]


def filled(rs):
    return [r for r in rs if r["fs"] == "filled"]


def line(label, rs, show_hit=False):
    if not rs:
        print("  %-26s n=  0" % label)
        return
    ci = ratio_ci(rs)
    risk = sum(r["sz"] or 0 for r in rs)
    nv = sum(net(r) for r in rs)
    s = "  %-26s n=%3d risk=%8.2f net=%8.2f roi=%7.1f%% CI[%6.1f%%,%7.1f%%]" % (
        label, len(rs), risk, nv, 100 * nv / risk if risk else 0, 100 * ci[0], 100 * ci[1])
    if show_hit:
        hit = sum(1 for r in rs if r["pnl"] > 0) / len(rs)
        px = sum(r["px"] for r in rs) / len(rs)
        s += " hit=%3.0f%% px=%4.1f%% excess=%+.1fpp" % (100 * hit, 100 * px, 100 * (hit - px))
    print(s)


def band_of(p):
    for lo, hi, nm in [(0.0, 0.1, "0.0-0.1"), (0.1, 0.2, "0.1-0.2"), (0.2, 0.4, "0.2-0.4"),
                       (0.4, 0.6, "0.4-0.6"), (0.6, 0.8, "0.6-0.8"), (0.8, 1.01, "0.8-1.0")]:
        if lo <= p < hi:
            return nm
    return "?"


def main(con, legs, active_rules, active_version, active_created, wallet, inbox_row):
    print("[basis] C-200 isDemo=0 deduped wallet|market|outcome; cost=simPos (dollars at risk); "
          "NET=realizedPnl-feeUsd-feeExitUsd; CI=market-clustered ratio bootstrap 3000 trials seed 7")
    print("[clock] READ_AT=%s · active RuleSet v%s (created %s) · v83_created=%d" % (
        ymd(READ_AT), active_version, ymd(active_created), active_created))
    print("[pop]   %d deduped C-200 legs, %d settled" % (len(legs), len(settled(legs))))

    print("\n=== A. C-200 filled-settled by window ===")
    for win, lab in [(7, "7d"), (14, "14d"), (30, "30d"), (90, "90d")]:
        sub = filled(settled([r for r in legs if r["op"] >= READ_AT - win * 86400 * 1000]))
        line(lab, sub, show_hit=True)
    pv83 = filled(settled([r for r in legs if r["op"] >= active_created]))
    line("post-v83 (12-26+)", pv83, show_hit=True)

    print("\n=== B. the wallet vs the rest (filled settled) ===")
    for win, lab in [(7, "7d"), (14, "14d"), (30, "30d"), (90, "90d"), (None, "lifetime")]:
        if win is None:
            pool = settled(legs)
        else:
            pool = settled([r for r in legs if r["op"] >= READ_AT - win * 86400 * 1000])
        f = filled(pool)
        line(lab + " ALL", f)
        line(lab + " 0x52b7fc8a", [r for r in f if r["w"] == ST_WALLET], show_hit=True)
        line(lab + " ex-0x52b7fc8a", [r for r in f if r["w"] != ST_WALLET], show_hit=True)
    line("post-v83 0x52b7fc8a", [r for r in pv83 if r["w"] == ST_WALLET], show_hit=True)
    line("post-v83 ex-0x52b7fc8a", [r for r in pv83 if r["w"] != ST_WALLET], show_hit=True)

    st_settled = [r for r in settled(legs) if r["w"] == ST_WALLET]
    st_d = [r for r in st_settled if is_dota2(r["marketId"])]
    st_nd = [r for r in st_settled if not is_dota2(r["marketId"])]
    print("\n  wallet class mix (settled): dota2 %d legs net %.2f | non-dota2 %d legs net %.2f" % (
        len(st_d), sum(net(r) for r in st_d), len(st_nd), sum(net(r) for r in st_nd)))

    # is the CLASS or the WALLET the losing bet? lifetime dota2, filled settled, by wallet
    gw = defaultdict(lambda: [0, 0.0])
    for r in filled(settled(legs)):
        if is_dota2(r["marketId"]):
            gw[r["w"]][0] += 1
            gw[r["w"]][1] += net(r)
    tot_d = sum(v[0] for v in gw.values())
    st_d_life = gw.get(ST_WALLET, [0, 0.0])
    others_net = sum(v[1] for k, v in gw.items() if k != ST_WALLET)
    print("\n  lifetime dota2 filled settled: %d legs, %d wallets · 0x52b7fc8a %d legs (%.1f%%) net %.2f · "
          "other wallets net %.2f on %d legs" % (
              tot_d, len(gw), st_d_life[0], 100.0 * st_d_life[0] / max(1, tot_d), st_d_life[1],
              others_net, tot_d - st_d_life[0]))

    print("\n=== C. fill meter, post-v83 settled ===")
    pv83s = settled([r for r in legs if r["op"] >= active_created])
    for lab, pred in [("dota2", lambda r: is_dota2(r["marketId"])),
                      ("non-dota2", lambda r: not is_dota2(r["marketId"]))]:
        v = [r for r in pv83s if pred(r)]
        f = [r for r in v if r["fs"] == "filled"]
        u = [r for r in v if r["fs"] == "unfilled"]
        nnull = len([r for r in v if r["fs"] not in ("filled", "unfilled")])
        print("  %-10s settled=%3d filled=%3d unfilled=%3d null=%2d fillrate=%.0f%%" % (
            lab, len(v), len(f), len(u), nnull, 100 * len(f) / max(1, len(f) + len(u))))
    print("  dota2 lifetime filled:")
    line("  dota2 lifetime", [r for r in filled(settled(legs)) if is_dota2(r["marketId"])], show_hit=True)

    print("\n=== D. the 12-29 decision vs the live tree ===")
    print("  ask %s state=%s decided=%s choice=%s" % (
        inbox_row.get("id"), inbox_row.get("state"), inbox_row.get("decided"), inbox_row.get("choice")))
    print("  wallet %s label=%s status=%s globalScore=%s lastScannedAt=%s" % (
        ST_WALLET[:12], wallet["label"], wallet["status"], wallet["globalScore"],
        ymd(wallet["lastScannedAt"]) if wallet["lastScannedAt"] else None))
    rk = [r[0] for r in con.execute(
        "SELECT address FROM WalletProfile WHERE isDemo=0 ORDER BY globalScore DESC")]
    pool = len(rk)
    print("  wallet rank by score %d of %d · scan pool 4524-approx (isDemo=0=%d) at 25/2h => ~%d d to rescan" % (
        rk.index(ST_WALLET) + 1 if ST_WALLET in rk else -1, pool, pool, round(pool / 25 / 12, 1)))
    print("  rules: c200Blacklist=%s" % active_rules.get("c200Blacklist"))
    print("  rules: standardBlacklist has dota2=%s · minWalletGlobalScore=%s · track rule in "
          "src/lib/scoring/wallet.ts: score>=min+10 & penalty<50" % (
              "dota2" in (active_rules.get("standardBlacklist") or []),
              active_rules.get("minWalletGlobalScore")))
    post = [r for r in legs if r["op"] >= DECIDED_AT]
    post_d = [r for r in post if r["w"] == ST_WALLET and is_dota2(r["marketId"])]
    print("  legs admitted AFTER the decision: %d total, %d from 0x52b7fc8a dota2, net %.2f" % (
        len(post), len(post_d), sum(net(r) for r in post_d if r["st"] in ("closed", "resolved"))))
    for r in post_d:
        print("    %s %s %s px=%.3f sz=%.2f %s %s pnl=%s" % (
            ymd(r["op"]), r["marketId"][:40], r["outcome"][:14], r["px"], r["sz"],
            r["st"], r["fs"], r["pnl"]))
    blank_d = [r for r in pv83s if is_dota2(r["marketId"]) and not (r["cat"] or "")]
    print("  blank-marketCategory rows in the dota2 class (would BYPASS a v45 blacklist): %d" % len(blank_d))
    print("  class block would have caught %d of %d post-v83 dota2 legs (cat='%s')" % (
        len([r for r in pv83s if is_dota2(r["marketId"]) and r["cat"] == "dota2"]),
        len([r for r in pv83s if is_dota2(r["marketId"])]),
        "dota2"))

    print("\n=== E. the residual book: C-200 ex-0x52b7fc8a, filled, 90d by band ===")
    ex = [r for r in filled(settled([r for r in legs if r["op"] >= READ_AT - 90 * 86400 * 1000]))
          if r["w"] != ST_WALLET]
    g = defaultdict(list)
    for r in ex:
        g[band_of(r["px"])].append(r)
    for k in sorted(g):
        line("  " + k, g[k], show_hit=True)

    print("\n=== F. sub-0.20 probe state (bar: 30 filled sub-0.20 legs post-v81, market-clustered ex_net CI) ===")
    probe = [r for r in filled(pv83s) if r["px"] < 0.20]
    print("  filled sub-0.20 since v83: %d / 30 · from 0x52b7fc8a %d · dota2 %d · net %.2f" % (
        len(probe),
        len([r for r in probe if r["w"] == ST_WALLET]),
        len([r for r in probe if is_dota2(r["marketId"])]),
        sum(net(r) for r in probe)))
    for r in probe:
        print("    %s %s %s px=%.3f sz=%.2f pnl=%s" % (
            ymd(r["op"]), r["marketId"][:36], r["outcome"][:12], r["px"], r["sz"], r["pnl"]))

    print("\n=== G. SCORECARD ===")
    print("  post-v83 filled net %.2f · of which 0x52b7fc8a dota2 %.2f · 7d filled net %.2f "
          "(0x52b7fc8a %.2f, ex %.2f)" % (
              sum(net(r) for r in pv83),
              sum(net(r) for r in pv83 if r["w"] == ST_WALLET and is_dota2(r["marketId"])),
              sum(net(r) for r in filled(settled([r for r in legs if r["op"] >= READ_AT - 7 * 86400 * 1000]))),
              sum(net(r) for r in filled(settled([r for r in legs
                                                  if r["op"] >= READ_AT - 7 * 86400 * 1000 and r["w"] == ST_WALLET]))),
              sum(net(r) for r in filled(settled([r for r in legs
                                                  if r["op"] >= READ_AT - 7 * 86400 * 1000 and r["w"] != ST_WALLET])))))


def selftest(con, legs, active_rules, active_version, wallet, inbox_row):
    raw, _ = load(con)
    ok = []

    def chk(name, cond):
        ok.append((name, bool(cond)))
        print(("PASS  " if cond else "FAIL  ") + name)

    chk("dedupe <= raw", len(legs) <= len(raw))
    chk("active ruleset is v83", active_version == 83)
    chk("c200Blacklist lacks dota2 (that is the finding)", "dota2" not in (active_rules.get("c200Blacklist") or []))
    chk("standardBlacklist has dota2", "dota2" in (active_rules.get("standardBlacklist") or []))
    chk("wallet row exists", wallet is not None and wallet["address"] == ST_WALLET)
    chk("wallet status in {track,watch,ignore}", wallet["status"] in ("track", "watch", "ignore"))
    chk("decision recorded and before READ_AT",
        inbox_row.get("decided") is not None and DECIDED_AT < READ_AT)
    chk("choice recorded = b", str(inbox_row.get("choice")) == "b")
    s = settled(legs)
    chk("settled legs all carry pnl", all(r["pnl"] is not None for r in s))
    f = filled(s)
    chk("filled subset of settled", all(r["fs"] == "filled" for r in f) and len(f) <= len(s))
    chk("wallet partition sums", abs(sum(net(r) for r in f if r["w"] == ST_WALLET)
                                     + sum(net(r) for r in f if r["w"] != ST_WALLET)
                                     - sum(net(r) for r in f)) < 1e-6)
    pv83s = settled([r for r in legs if r["op"] >= 1798250683699])
    chk("post-v83 class partition sums",
        abs(sum(net(r) for r in pv83s if is_dota2(r["marketId"]))
            + sum(net(r) for r in pv83s if not is_dota2(r["marketId"]))
            - sum(net(r) for r in pv83s)) < 1e-6)
    chk("fill statuses are filled|unfilled|none",
        all(r["fs"] in (None, "filled", "unfilled") for r in s))
    ci = ratio_ci(filled(s)[:80], iters=200, seed=1)
    chk("ratio CI brackets its point", ci is not None and ci[0] <= ci[2] * 1.02 + 1e-9 and ci[1] >= ci[2] * 0.98 - 1e-9)
    print("\n%d/%d self-checks PASS" % (sum(1 for _, v in ok if v), len(ok)))
    return 0 if all(v for _, v in ok) else 1


def main_entry():
    con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    raw, legs = load(con)
    row = con.execute("SELECT version, rulesJson, createdAt FROM RuleSet WHERE active=1 "
                      "ORDER BY id DESC LIMIT 1").fetchone()
    active_rules = json.loads(row["rulesJson"])
    active_version, active_created = row["version"], row["createdAt"]
    w = con.execute("SELECT * FROM WalletProfile WHERE address=?", (ST_WALLET,)).fetchone()
    wallet = dict(w) if w else None
    inbox = [json.loads(l) for l in open(INBOX) if l.strip()]
    inbox_row = next((d for d in inbox if d.get("id") == DECIDED_REC), {})
    if "--selftest" in sys.argv:
        return selftest(con, legs, active_rules, active_version, wallet, inbox_row)
    main(con, legs, active_rules, active_version, active_created, wallet, inbox_row)
    return 0


if __name__ == "__main__":
    sys.exit(main_entry())
