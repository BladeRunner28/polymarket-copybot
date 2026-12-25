#!/usr/bin/env python3
"""Does a settlement clarification separate our winning legs from our losing ones?

Probe for the 2026-11-25 profit-research run. Polymarket published a keyless endpoint on
2026-11-25 (docs.polymarket.com/changelog.md):

    GET https://gamma-api.polymarket.com/market-clarifications
    "published clarifications, the notes that resolve ambiguity in how a market settles"

The question this answers: a clarification published AFTER we entered is a rules change we could
not have read at decision time. Is that class a loss source, large enough to price a gate?

Basis (identical to scripts/profit-path-research.py, so the cohorts reconcile with the daily read):
  cost   = PaperTrade.simulatedPositionSize  (dollars at risk, not notional)
  pnl    = realizedPnl, status IN ('closed','resolved')  (TR-15 OR)
  filter = isDemo=0
  dedupe = first leg per (botId, walletAddress, marketId, outcome)
  clock  = entry vintage (openedAt); a clarification is POST if its createdAt > openedAt
  CI     = market-clustered bootstrap (resample markets, 2,000 draws)

Join: PaperTrade.marketId -> conditionId (MarketSnapshot / ObservedTrade) -> gamma numeric market
id (/markets?condition_ids=..&closed=true) -> /market-clarifications?market_id=..

Read-only. Network caches under data/cache/ (delete to refresh). Writes nothing else.

This file also EVALUATES the gate of card c200-resolution-clarification-read (§E), and prints the
two cuts that card asks for and the 2026-11-25 probe did not: era split (§F, ruleSetVersion via
DecisionJournal) and the entryPrice<0.20 longshot band (§G). `--selftest` exercises the gate on
synthetic cohorts, including the two arms where a thin or identical cohort must NOT open it.
"""
from __future__ import annotations

import collections
import datetime
import json
import os
import random
import sqlite3
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
CACHE_DIR = os.path.join(ROOT, "data", "cache")
GID_CACHE = os.path.join(CACHE_DIR, "gamma-condition-id-map.json")
CLAR_CACHE = os.path.join(CACHE_DIR, "gamma-market-clarifications.json")
GAMMA = "https://gamma-api.polymarket.com"

BASE = """
WITH legs AS (
  SELECT t.id, t.botId, t.walletAddress, t.marketId, t.outcome, t.entryPrice, t.realizedPnl,
         t.simulatedPositionSize, t.fillStatus, t.openedAt, j.ruleSetVersion AS ruleSetVersion
  FROM PaperTrade t LEFT JOIN DecisionJournal j ON j.id = t.decisionJournalId
  WHERE t.isDemo=0 AND t.status IN ('closed','resolved') AND t.realizedPnl IS NOT NULL
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1
"""

QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}
SPORTS = {"ufc","atp","swe","fif","cbb","mlb","col","ucl","ere","unl","bel1","clf","us","bun",
          "itsb","por","lal","nhl","wta","crichundred","den","mls","itf","fl1","mex","bra",
          "elc","sea","fifwc","uel","arg","nfl","efl","wnba","cfb","epl","es2","scop","fr2","nba"}


def vertical(market_id):
    c = (market_id or "").lower().split("-")[0]
    if c in QUESTION: return "question"
    if c in ESPORTS: return "esports"
    if c in SPORTS: return "sports"
    return "other"


def iso(ms):
    return datetime.datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%dT%H:%M:%SZ")


def http_json(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "profit-research/1.0"})
            with urllib.request.urlopen(req, timeout=30) as fh:
                return json.loads(fh.read().decode())
        except Exception as exc:                      # noqa: BLE001 - network, retried
            if i == tries - 1:
                print(f"  [warn] {url[:90]} … {exc}")
                return None
            time.sleep(1.5 * (i + 1))


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def cluster_ci(rows, iters=2000, seed=11):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["marketId"]].append(r)
    keys = list(by)
    if len(keys) < 5:
        return None
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        cost = pnl = 0.0
        for _ in range(len(keys)):
            for r in by[keys[rng.randrange(len(keys))]]:
                cost += r["simulatedPositionSize"] or 0
                pnl += r["realizedPnl"] or 0
        if cost:
            out.append(100.0 * pnl / cost)
    out.sort()
    return [round(out[int(0.025 * len(out))], 1), round(out[int(0.975 * len(out))], 1)]


def era(rsv):
    if rsv is None:
        return "unknown"
    return "pre-49" if rsv < 49 else ("49-57" if rsv < 58 else "58+")


def mean_pnl(rows):
    return sum(r["realizedPnl"] or 0 for r in rows) / len(rows) if rows else 0.0


def median_pnl(rows):
    if not rows:
        return 0.0
    v = sorted(r["realizedPnl"] or 0 for r in rows)
    m = len(v) // 2
    return v[m] if len(v) % 2 else 0.5 * (v[m - 1] + v[m])


def cluster_diff_se(a, b, iters=2000, seed=13):
    """Market-clustered bootstrap SE (and 95% interval) of mean-PnL-per-leg, a minus b."""
    def by_mkt(rows):
        d = collections.defaultdict(list)
        for r in rows:
            d[r["marketId"]].append(r["realizedPnl"] or 0.0)
        return d
    A, B = by_mkt(a), by_mkt(b)
    if len(A) < 5 or len(B) < 5:
        return None
    ka, kb = list(A), list(B)
    rng = random.Random(seed)
    out = []
    for _ in range(iters):
        va = []
        for _ in ka:
            va.extend(A[ka[rng.randrange(len(ka))]])
        vb = []
        for _ in kb:
            vb.extend(B[kb[rng.randrange(len(kb))]])
        out.append(sum(va) / len(va) - sum(vb) / len(vb))
    out.sort()
    mu = sum(out) / len(out)
    var = sum((x - mu) ** 2 for x in out) / (len(out) - 1)
    return var ** 0.5, out[int(0.025 * len(out))], out[int(0.975 * len(out))]


def gate_verdict(joined, post, rest):
    """The card's own gate, in one place: (a) exposure >=10% of joined legs and n>=100,
    (b) the post-entry cohort's mean PnL per leg differs from the rest by more than 1
    market-clustered SE. Both clauses are required; either failing closes the card."""
    share = 100.0 * len(post) / max(len(joined), 1)
    dp, dr = mean_pnl(post), mean_pnl(rest)
    se = cluster_diff_se(post, rest)
    exposure_ok = share >= 10.0 and len(post) >= 100
    diff_ok = se is not None and abs(dp - dr) > se[0]
    return {"share": share, "n_post": len(post), "n_joined": len(joined),
            "mean_post": dp, "mean_rest": dr, "se": se,
            "exposure_ok": exposure_ok, "diff_ok": diff_ok,
            "met": exposure_ok and diff_ok}


def stats(rows, k=3):
    n = len(rows)
    if not n:
        return {"n": 0}
    cost = sum(r["simulatedPositionSize"] or 0 for r in rows)
    pnl = sum(r["realizedPnl"] or 0 for r in rows)
    ordered = sorted((r["realizedPnl"] or 0 for r in rows), reverse=True)
    wins = [x for x in ordered if x > 0]
    losses = [x for x in ordered if x <= 0]
    aw = sum(wins) / len(wins) if wins else 0.0
    al = abs(sum(losses) / len(losses)) if losses else 0.0
    return {
        "n": n, "markets": len({r["marketId"] for r in rows}),
        "wallets": len({r["walletAddress"] for r in rows}),
        "cost": round(cost, 2), "pnl": round(pnl, 2),
        "roi": round(100.0 * pnl / cost, 1) if cost else None,
        "ex_topk_roi": round(100.0 * (sum(ordered[k:]) if n > k else 0.0) / cost, 1) if cost else None,
        "win_pct": round(100.0 * len(wins) / n, 1),
        "be_pct": round(100.0 * al / (aw + al), 1) if (aw + al) else None,
        "top": round(ordered[0], 2),
    }


print("[basis EXIT: win = booked PnL > 0 per leg; level = one leg; clock = the leg's own row.]")
def show(label, rows, k=3, ci=True):
    s: dict = dict(stats(rows, k))
    if not s["n"]:
        print(f"{label:30s} n=0")
        return s
    s["ci"] = cluster_ci(rows) if ci else None
    print(f"{label:30s} n={s['n']:5d} mkts={s['markets']:5d} cost=${s['cost']:9.0f} "
          f"pnl={s['pnl']:+9.0f} roi={s['roi']:+7.1f}% ex-top{k}={s['ex_topk_roi']:+7.1f}% "
          f"win={s['win_pct']:5.1f}% be={s['be_pct'] or 0:4.1f}% CI {s['ci']} [EXIT basis]")
    return s


def load_legs():
    con = sqlite3.connect(f"file:{os.path.abspath(DB)}?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    legs = [dict(r) for r in con.execute(BASE)]
    mids = sorted({r["marketId"] for r in legs if r["marketId"]})
    cond = {}
    for ch in chunks(mids, 400):
        q = ("SELECT marketId, MAX(conditionId) FROM ObservedTrade WHERE conditionId IS NOT NULL "
             "AND marketId IN (%s) GROUP BY marketId" % ",".join("?" * len(ch)))
        cond.update({a: b for a, b in con.execute(q, ch)})
        q2 = ("SELECT marketId, MAX(conditionId) FROM MarketSnapshot WHERE conditionId IS NOT NULL "
              "AND marketId IN (%s) GROUP BY marketId" % ",".join("?" * len(ch)))
        for a, b in con.execute(q2, ch):
            cond.setdefault(a, b)
    con.close()
    return legs, mids, cond


def main():
    os.makedirs(CACHE_DIR, exist_ok=True)
    legs, mids, cond = load_legs()
    print(f"settled deduped legs: {len(legs)}   distinct markets: {len(mids)}   "
          f"conditionIds: {len(cond)}")

    gid = json.load(open(GID_CACHE)) if os.path.exists(GID_CACHE) else {}
    todo = [c for c in cond.values() if c not in gid]
    print(f"gamma market id lookups: {len(todo)}")
    for i, ch in enumerate(chunks(todo, 40)):
        url = GAMMA + "/markets?" + urllib.parse.urlencode(
            [("condition_ids", c) for c in ch] + [("closed", "true"), ("limit", "200")])
        for m in (http_json(url) or []):
            if m.get("conditionId"):
                gid[m["conditionId"]] = str(m.get("id"))
        if i % 25 == 0:
            json.dump(gid, open(GID_CACHE, "w"))
        time.sleep(0.1)
    json.dump(gid, open(GID_CACHE, "w"))

    gids = sorted({gid[c] for c in cond.values() if c in gid})
    clar = json.load(open(CLAR_CACHE)) if os.path.exists(CLAR_CACHE) else {}
    todo = [g for g in gids if g not in clar]
    print(f"markets resolved: {len(gids)}   clarification lookups: {len(todo)}")
    for i, ch in enumerate(chunks(todo, 40)):
        url = GAMMA + "/market-clarifications?" + urllib.parse.urlencode(
            [("market_id", g) for g in ch] + [("limit", "100")])
        got = collections.defaultdict(list)
        for row in (http_json(url) or []):
            got[str(row.get("marketId"))].append({
                "createdAt": row.get("createdAt"), "clearBook": row.get("clearBook"),
                "content": (row.get("content") or "")})
        for g in ch:
            clar[g] = got.get(g, [])
        if i % 25 == 0:
            json.dump(clar, open(CLAR_CACHE, "w"))
        time.sleep(0.1)
    json.dump(clar, open(CLAR_CACHE, "w"))

    for r in legs:
        g = gid.get(cond.get(r["marketId"], ""))
        rows = clar.get(g, []) if g else []
        r["_gid"] = g
        r["_nclar"] = len(rows)
        r["_post"] = None
        r["_clear"] = None
        if rows:
            first = min(rows, key=lambda x: x["createdAt"] or "")
            r["_post"] = (first["createdAt"] or "") > iso(r["openedAt"])
            r["_clear"] = bool(first.get("clearBook"))

    # content taxonomy over everything pulled: is this flag "dispute" or "rules copyedit"?
    texts = [x for rows in clar.values() for x in rows]
    boiler = sum(1 for x in texts if "rules have been updated for clarity" in
                 (x.get("content") or "").lower())
    clear = sum(1 for x in texts if x.get("clearBook"))
    print(f"\nclarification rows pulled {len(texts)} | clearBook {clear} "
          f"({100.0 * clear / max(len(texts), 1):.1f}%) | "
          f"'updated for clarity' boilerplate {boiler} ({100.0 * boiler / max(len(texts), 1):.1f}%)")

    print("\n=== A. CLARIFICATION EXPOSURE, all settled deduped (both lanes) ===")
    show("all settled", legs)
    show("has any clarification", [r for r in legs if r["_nclar"]])
    show("no clarification", [r for r in legs if not r["_nclar"] and r["_gid"]])
    show("no gamma id (unmapped)", [r for r in legs if not r["_gid"]])
    show("clarification AFTER entry", [r for r in legs if r["_post"]])
    show("clarification BEFORE entry", [r for r in legs if r["_post"] is False])
    show("post-entry & clearBook", [r for r in legs if r["_post"] and r["_clear"]])

    print("\n=== B. BY VERTICAL ===")
    for v in ("question", "sports", "esports", "other"):
        sub = [r for r in legs if vertical(r["marketId"]) == v]
        show(f"{v}: all", sub)
        show(f"{v}: clarified", [r for r in sub if r["_nclar"]])
        show(f"{v}: post-entry clar", [r for r in sub if r["_post"]])

    print("\n=== C. FILL-CONFIRMED (as stamped) ===")
    filled = [r for r in legs if r["fillStatus"] == "filled"]
    show("filled all", filled)
    show("filled clarified", [r for r in filled if r["_nclar"]], ci=False)
    show("filled not clarified", [r for r in filled if not r["_nclar"] and r["_gid"]])

    print("\n=== D. WHERE THE CLARIFIED PnL COMES FROM ===")
    tot = sum(r["realizedPnl"] or 0 for r in legs if r["_gid"])
    oncl = sum(r["realizedPnl"] or 0 for r in legs if r["_nclar"])
    print(f"booked PnL on clarified markets ${oncl:,.0f} of ${tot:,.0f} "
          f"({100.0 * oncl / tot if tot else 0:.1f}%)")
    fam = collections.Counter(r["marketId"].split("-")[0] for r in legs if r["_post"])
    print("post-entry clarification legs by family token:", fam.most_common(8))
    for r in sorted([r for r in legs if r["_post"]], key=lambda x: -(x["realizedPnl"] or 0))[:5]:
        print(f"   {iso(r['openedAt'])[:10]} {r['botId'][:12]:12s} {r['marketId'][:52]:52s} "
              f"{r['outcome'][:6]:6s} {r['entryPrice']:<8} ${r['simulatedPositionSize']:.2f} "
              f"{r['realizedPnl']:+.2f}")
    print("\n=== E. CARD GATE (c200-resolution-clarification-read) ===")
    joined = [r for r in legs if r["_gid"]]
    post = [r for r in legs if r["_post"]]
    rest = [r for r in joined if not r["_post"]]
    g = gate_verdict(joined, post, rest)
    share, dp, dr, se = g["share"], g["mean_post"], g["mean_rest"], g["se"]
    now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"population: settled deduped isDemo=0 legs joined to a gamma market (n={len(joined)} "
          f"of {len(legs)}; {len(legs) - len(joined)} unmapped) | clock: read {now} | level: leg")
    print(f"exposure   {len(post)} post-entry of {len(joined)} joined = {share:.2f}%  "
          f"(gate: >=10% and n>=100) -> {'PASS' if g['exposure_ok'] else 'FAIL'}")
    print(f"mean PnL   post {dp:+.2f}/leg vs rest {dr:+.2f}/leg = {dp - dr:+.2f}  "
          f"(median {median_pnl(post):+.2f} vs {median_pnl(rest):+.2f})")
    if se:
        print(f"difference {dp - dr:+.2f} vs 1 SE {se[0]:.2f}, 95% CI [{se[1]:+.2f}, {se[2]:+.2f}] "
              f"(market-clustered, 2000 draws) -> "
              f"{'PASS' if g['diff_ok'] else 'FAIL'}")
    else:
        print("difference: SE not determinable (fewer than 5 markets in an arm) -> FAIL")
    fams = collections.Counter(r["marketId"].split("-")[0] for r in post)
    top_fam, top_n = fams.most_common(1)[0] if fams else ("-", 0)
    ex10 = sorted(post, key=lambda x: -(x["realizedPnl"] or 0))[10:]
    print(f"concentration: top family '{top_fam}' {top_n}/{len(post)} legs "
          f"({100.0 * top_n / max(len(post), 1):.1f}%); "
          f"ex-top-10 mean {mean_pnl(ex10):+.2f}/leg (n={len(ex10)})")
    failed = [n for n, ok in (("exposure", g["exposure_ok"]), ("difference", g["diff_ok"])) if not ok]
    if g["met"]:
        print("VERDICT: GATE MET -> propose a clarification-aware admission/exit read (Lane A, queue it)")
    else:
        print(f"VERDICT: GATE NOT MET ({', '.join(failed)}) -> close the card and record the basis; "
              "the cohort may carry a real sign without being large enough to gate on")

    print("\n=== F. BY ERA (ruleSetVersion via DecisionJournal) ===")
    for e in ("pre-49", "49-57", "58+", "unknown"):
        sub = [r for r in legs if era(r.get("ruleSetVersion")) == e]
        show(f"{e}: all", sub)
        show(f"{e}: post-entry clar", [r for r in sub if r["_post"]], ci=False)

    print("\n=== G. LONGSHOT BAND (entryPrice < 0.20) ===")
    cheap = [r for r in legs if (r["entryPrice"] if r["entryPrice"] is not None else 1.0) < 0.20]
    show("band: all", cheap)
    show("band: post-entry clar", [r for r in cheap if r["_post"]], ci=False)

    print("\nre-run: python3 scripts/profit-clarification-read.py   "
          "(delete data/cache/gamma-*.json to refresh the venue side)")


def selftest():
    ok = 0

    def arm(cond, label):
        nonlocal ok
        assert cond, f"selftest FAILED: {label}"
        ok += 1

    arm(era(None) == "unknown", "era unknown")
    arm((era(48), era(49), era(57), era(58)) == ("pre-49", "49-57", "49-57", "58+"), "era bounds")
    rows = [{"realizedPnl": x} for x in (-10.0, 0.0, 5.0, 20.0)]
    arm(mean_pnl(rows) == 3.75 and median_pnl(rows) == 2.5, "mean/median")
    arm(cluster_diff_se([{"marketId": "a", "realizedPnl": 1.0}],
                        [{"marketId": "b", "realizedPnl": 1.0}]) is None, "SE refuses <5 markets")

    def mk(prefix, n, pnl, mkt=20):
        return [{"marketId": f"{prefix}{i % mkt}", "realizedPnl": pnl} for i in range(n)]

    g = gate_verdict(mk("a", 1000, 0.0), mk("b", 100, -3.0, 50), mk("c", 900, 0.0, 400))
    arm(g["exposure_ok"] and g["diff_ok"] and g["met"], "gate met at 10% and a real shift")
    g = gate_verdict(mk("a", 1000, 0.0), mk("b", 50, -9.0, 40), mk("c", 950, 0.0))
    arm((not g["exposure_ok"]) and (not g["met"]), "thin cohort cannot open the gate")
    g = gate_verdict(mk("a", 1000, 0.0, 400), mk("b", 200, 0.0, 80), mk("c", 800, 0.0, 320))
    arm((not g["diff_ok"]) and (not g["met"]), "identical cohorts cannot open the gate")
    print(f"selftest {ok}/{ok} PASS")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        selftest()
    else:
        main()
