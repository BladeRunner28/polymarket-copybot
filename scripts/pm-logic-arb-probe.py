#!/usr/bin/env python3
"""pm-logic-arb-probe — forward probe of the three Polymarket logic-arbitrage inequalities,
priced NET of our own taker-fee law.

WHY THIS EXISTS
  An asset audit (drafts/asset-audit-crypto-arb-scanner-20261223.md) found that a donor's
  Polymarket scanner implements three arbitrage tests with no fee term. Its monotone
  threshold ladder (YES(easy) + NO(hard)) is structurally sound: the basket pays >= $1.00 in
  every branch when both legs share the resolution basis. So the question is not "is the
  math right" but "does anything clear the fee"? This probe answers it forward, with the
  venue's own current fee law, every time it runs.

THE THREE CLASSES
  1. BINARY_COMPLEMENT    ask(YES) + ask(NO) < $1 on one binary market.
  2. NEGRISK_COMPLETE_SET sum(ask(YES_i)) < $1 over every listed outcome of a negRisk event
                          (requires the event flag, >= 3 listed legs, and prints whether an
                          'Other' leg exists — a missing 'Other' makes the sum a price for
                          "the winner is one of the listed N", not an edge).
  3. MONOTONE_LADDER      ask(YES_easy) + ask(NO_hard) < $1 for a threshold pair on the SAME
                          underlying, SAME direction, SAME end date and SAME resolver
                          (`resolvedBy`). Keying on the underlying is what kills the fake
                          cross-asset "edges" a (direction, date) key prints.

FEE LAW (not re-invented here: src/lib/fee.ts + src/lib/scoring/price-edge.ts)
  taker fee per share at price p = rate * p * (1 - p)
  rate: crypto keywords 0.07, politics/finance keywords 0.04, otherwise 0.05
  (the archived 0.10*min(p,1-p) schedule is RETIRED and must not be used.)

PRE-REGISTERED BAR (frozen 2026-12-23; do not edit without a revision note)
  ADOPT  a class only if, inside a forward window of >= 7 days, it shows >= 20 distinct
         market-instants with net edge >= 2.0%  (net cost <= payout/1.02);
         and a market-clustered bootstrap 90% CI on net edge with low > 0.
  REFUTE the whole family (close it, retire the probe) if, over the same >= 7-day window,
         ZERO market-instants in ALL THREE classes reach net edge >= 1.0% (net cost <= 0.99).
  Until one side of that bar is met the probe is SILENT — it only accumulates.

USAGE
  python3 scripts/pm-logic-arb-probe.py            # one pass, appends a run to the JSON
  python3 scripts/pm-logic-arb-probe.py --quiet    # no stdout unless a candidate clears 1%
  python3 scripts/pm-logic-arb-probe.py --verdict  # read runs[] and evaluate the bar
                                                    # (--quiet --verdict: print only a decision)

VOID RUNS (2026-12-26 audit)
  get_json returns None after its retries, load_markets/load_events then break and return [],
  fetch_books returns {} — so a total data-source outage produced a run with markets=0 books=0,
  every class n=0, "0 instants >= 1%" and exit 0 (silent under --quiet). Seven of those days
  satisfy the REFUTE bar ("ZERO instants ... over >= 7 days") on a sample of NOTHING. Such a run
  is now recorded with void=true and exits 2, so the wrapper's failure path fires, and the verdict
  pass excludes void runs and refuses to evaluate a window that does not hold 7 priced days.
"""
import argparse
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.request

GAMMA = "https://gamma-api.polymarket.com"
CLOB_BOOKS = "https://clob.polymarket.com/books"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh) copybot-arb-probe/1.0", "Accept": "application/json"}
OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "pm-logic-arb-probe.json")

SIZES = [5.0, 10.0, 25.0, 50.0]   # share sizes: each class is scanned at every size
MAX_GAMMA_ROWS = 2400         # 6 pages x 400
MAX_EVENTS_FOR_SET = 120      # only price complete sets on the largest events
MIN_LEG_NOTIONAL = 5.0        # ignore dust levels

CRYPTO_WORDS = ["btc", "bitcoin", "eth", "ethereum", "solana", "crypto", "token", "airdrop", "fdv", "market cap"]
POLFIN_WORDS = ["election", "president", "senate", "congress", "nominee", "parliament", "prime minister",
                "fed", "rate cut", "inflation", "cpi", "gdp", "recession", "tariff", "stock", "nasdaq",
                "s&p", "earnings", "shutdown", "impeach", "poll", "vote", "governor", "mayor"]

BAR = {
    "frozen_at": "2026-12-23",
    "adopt_min_distinct_instants": 20,
    "adopt_min_net_edge_pct": 2.0,
    "adopt_ci": "market-clustered bootstrap 90% low > 0",
    "refute_if_zero_instants_above_net_edge_pct": 1.0,
    "refute_window_days": 7,
    "fee_law": "rate * p * (1-p) per share (src/lib/fee.ts)",
}


def fee_rate(text):
    t = (text or "").lower()
    if any(w in t for w in CRYPTO_WORDS):
        return 0.07
    if any(w in t for w in POLFIN_WORDS):
        return 0.04
    return 0.05


def fee_per_share(price, rate):
    return rate * price * (1.0 - price)


def get_json(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode())
        except Exception as exc:  # noqa: BLE001
            if i == tries - 1:
                sys.stderr.write("GET failed %s: %s %s\n" % (url[:80], type(exc).__name__, exc))
                return None
            time.sleep(2 + 3 * i)
    return None


def post_json(url, payload, tries=3):
    data = json.dumps(payload).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=dict(UA, **{"Content-Type": "application/json"}))
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as exc:  # noqa: BLE001
            if i == tries - 1:
                sys.stderr.write("POST failed %s: %s %s\n" % (url[:60], type(exc).__name__, exc))
                return None
            time.sleep(2 + 2 * i)
    return None


def vwap(levels, shares, side):
    """Volume-weighted price for `shares` against a book side. Asks: cheapest first."""
    rows = []
    for lv in levels or []:
        try:
            p = float(lv.get("price"))
            s = float(lv.get("size"))
        except (TypeError, ValueError):
            continue
        if 0 < p < 1 and s > 0:
            rows.append((p, s))
    if not rows:
        return None
    rows.sort(key=lambda x: x[0], reverse=(side == "bid"))  # ask: cheapest (min) first; bid: highest first
    need, cost = shares, 0.0
    for p, s in rows:
        take = min(need, s)
        cost += take * p
        need -= take
        if need <= 1e-9:
            break
    if need > 1e-9:
        return None
    return cost / shares


def parse_threshold(question):
    m = re.search(r"\$\s?([0-9][0-9,]*(?:\.[0-9]+)?)\s?(k|m)?\b", question or "", re.I)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    if m.group(2):
        val *= 1000.0 if m.group(2).lower() == "k" else 1000000.0
    up = bool(re.search(r"\b(above|over|at least|reach|exceed|higher than|hit)\b", question, re.I))
    down = bool(re.search(r"\b(below|under|less than|dip|lower than|drop to)\b", question, re.I))
    if up == down:
        return None
    return ("UP" if up else "DOWN", val)


ASSET_RE = re.compile(r"\b(?:will|does|can)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9.$ ]{1,24}?)\s+"
                      r"(?:dip|drop|fall|rise|reach|hit|close|trade|be|go|stay|settle|touch|break|surge|rally)", re.I)


def parse_asset(question):
    m = ASSET_RE.search(question or "")
    return m.group(1).strip().lower() if m else None


def load_markets():
    rows, seen = [], set()
    for off in range(0, MAX_GAMMA_ROWS, 400):
        page = get_json("%s/markets?active=true&closed=false&limit=400&offset=%d" % (GAMMA, off))
        if not page:
            break
        for m in page:
            try:
                tids = json.loads(m.get("clobTokenIds") or "[]")
                outs = json.loads(m.get("outcomes") or "[]")
            except (ValueError, TypeError):
                continue
            if len(tids) != 2 or len(outs) != 2 or not m.get("enableOrderBook"):
                continue
            key = m.get("conditionId") or tids[0]
            if key in seen:
                continue
            seen.add(key)
            ev = (m.get("events") or [{}])[0] if isinstance(m.get("events"), list) else {}
            rows.append({
                "q": m.get("question") or "",
                "slug": m.get("slug") or "",
                "end": (m.get("endDate") or "")[:10],
                "resolver": m.get("resolvedBy") or "",
                "negRisk": bool(m.get("negRisk")),
                "negRiskOther": bool(m.get("negRiskOther")),
                "eventSlug": ev.get("slug") or "",
                "groupTitle": m.get("groupItemTitle") or "",
                "yes": tids[0], "no": tids[1],
                "vol": float(m.get("volumeNum") or 0),
            })
        time.sleep(0.8)
    return rows


def load_events():
    """negRisk events with their FULL market lists — the only honest basis for a complete set."""
    # NOTE: /events answers 406 {"error":"gzip_required"} above limit=50 unless the client
    # sends Accept-Encoding: gzip. Stay at 50 per page (uncompressed) instead of adding gzip.
    events = []
    for off in range(0, 400, 50):
        page = get_json("%s/events?active=true&closed=false&negRisk=true&limit=50&offset=%d" % (GAMMA, off))
        if not page:
            break
        for ev in page:
            if isinstance(ev, dict) and ev.get("negRisk"):
                events.append(ev)
        time.sleep(0.8)
    return events


def fetch_books(token_ids):
    books = {}
    for i in range(0, len(token_ids), 80):
        resp = post_json(CLOB_BOOKS, [{"token_id": t} for t in token_ids[i:i + 80]])
        if isinstance(resp, list):
            for b in resp:
                if isinstance(b, dict) and b.get("asset_id"):
                    books[b["asset_id"]] = b
        time.sleep(0.5)
    return books


def net_edge(gross_cost, payout, legs, rates):
    """gross_cost: summed leg prices; payout: guaranteed $ per share-pair; legs: [(vwap, rate)]."""
    fees = sum(fee_per_share(px, rt) for px, rt in zip(legs, rates))
    total = gross_cost + fees
    if total <= 0:
        return None, None, None
    edge_pct = (payout - total) / total * 100.0
    return round(total, 6), round(fees, 6), round(edge_pct, 4)


def bootstrap_ci(vals, clusters, iters=2000, lo=5, hi=95, seed=11):
    """Market-clustered bootstrap of the mean. Deterministic LCG — no numpy on system python."""
    import random
    rng = random.Random(seed)
    by = {}
    for v, c in zip(vals, clusters):
        by.setdefault(c, []).append(v)
    keys = list(by)
    if len(keys) < 3:
        return None
    means = []
    for _ in range(iters):
        s, n = 0.0, 0
        for _ in keys:
            grp = by[keys[rng.randrange(len(keys))]]
            s += sum(grp)
            n += len(grp)
        if n:
            means.append(s / n)
    means.sort()
    return (round(means[int(len(means) * lo / 100.0)], 4), round(means[int(len(means) * hi / 100.0)], 4))


def scan(mkts, events, books, size):
    out = {"BINARY_COMPLEMENT": [], "NEGRISK_COMPLETE_SET": [], "MONOTONE_LADDER": [], "LOGIC_LADDER_SKIPPED": []}

    # 1. binary complement
    for m in mkts:
        by, bn = books.get(m["yes"]), books.get(m["no"])
        if not by or not bn:
            continue
        ay = vwap(by.get("asks"), size, "ask")
        an = vwap(bn.get("asks"), size, "ask")
        if ay is None or an is None:
            continue
        rate = fee_rate(m["q"])
        total, fees, edge = net_edge(ay + an, 1.0, [ay, an], [rate, rate])
        out["BINARY_COMPLEMENT"].append({"k": m["slug"], "gross": round(ay + an, 6), "net": total,
                                        "fees": fees, "edge_pct": edge, "rate": rate, "q": m["q"][:70]})

    # 2. negRisk complete sets — priced off the EVENT's own market list, never off a
    #    paginated market sample. A partial basket (any leg missing, unbooked, or a
    #    placeholder row) is skipped and counted: summing the outcomes you happen to
    #    hold prints a fake edge (a 0.079 "complete set" is a subset, not an arb).
    complete_events = 0
    skipped_incomplete = 0
    for ev in events:
        legs = [m for m in (ev.get("markets") or []) if isinstance(m, dict)]
        if not ev.get("negRisk") or len(legs) < 3:
            continue
        asks, rates, ok = [], [], True
        for m in legs:
            try:
                tids = json.loads(m.get("clobTokenIds") or "[]")
                outs = json.loads(m.get("outcomes") or "[]")
            except (ValueError, TypeError):
                ok = False
                break
            # every listed leg must be an order-book binary market we can price
            if len(tids) != 2 or len(outs) != 2 or not m.get("enableOrderBook"):
                ok = False
                break
            a = vwap((books.get(tids[0]) or {}).get("asks"), size, "ask")
            if a is None:
                ok = False
                break
            asks.append(a)
            rates.append(fee_rate(m.get("question")))
        if not ok:
            skipped_incomplete += 1
            continue
        complete_events += 1
        has_other = any("other" in ((m.get("groupItemTitle") or "") + " " + (m.get("question") or "")).lower()
                        for m in legs)
        total, fees, edge = net_edge(sum(asks), 1.0, asks, rates)
        out["NEGRISK_COMPLETE_SET"].append({"k": ev.get("slug") or "?", "n_legs": len(legs),
                                           "has_other": has_other,
                                           "gross": round(sum(asks), 6), "net": total, "fees": fees,
                                           "edge_pct": edge, "rate": max(rates),
                                           "q": (ev.get("title") or "")[:110]})
    out["_negrisk_complete_events"] = complete_events
    out["_negrisk_skipped_incomplete"] = skipped_incomplete

    # 3. monotone ladder, keyed on underlying + direction + end date + resolver
    groups = {}
    for m in mkts:
        if m["negRisk"]:
            continue
        thr = parse_threshold(m["q"])
        asset = parse_asset(m["q"])
        if not thr or not asset:
            continue
        if books.get(m["yes"]) is None or books.get(m["no"]) is None:
            continue
        groups.setdefault((asset, thr[0], m["end"], m["resolver"]), []).append((thr[1], m))
    for (asset, direction, end, _res), items in groups.items():
        if len(items) < 2:
            continue
        items.sort(key=lambda x: x[0], reverse=(direction == "DOWN"))  # easier strike first
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (v_easy, e), (v_hard, h) = items[i], items[j]
                if v_easy == v_hard:
                    continue
                b_e = books.get(e["yes"])
                b_h = books.get(h["no"])
                ae = vwap((b_e or {}).get("asks"), size, "ask")
                ah = vwap((b_h or {}).get("asks"), size, "ask")
                if ae is None or ah is None:
                    continue
                rate = fee_rate(e["q"])
                total, fees, edge = net_edge(ae + ah, 1.0, [ae, ah], [rate, rate])
                out["MONOTONE_LADDER"].append({"k": "%s|%s|%s|%s" % (asset, direction, end, e["slug"]),
                                              "gross": round(ae + ah, 6), "net": total, "fees": fees,
                                              "edge_pct": edge, "rate": rate,
                                              "q": (e["q"] + " + " + h["q"])[:110]})
    return out


def summarize(name, rows):
    """Per-class summary, split by the share size the VWAP was priced at.

    DENOMINATORS (2026-12-25 audit): `rows` here is the size-slice concatenation, so
    len(rows) counts a market once per size (4x for 4 sizes) and a monotone LADDER PAIR
    once per pair (one row per (easy, hard) leg pair, several pairs share one easy leg).
    - n        : size-slice rows (kept for compat; NOT a population count)
    - n_rows   : same thing, explicitly labelled
    - n_instants: distinct r["k"] -- a market (binary/negrisk) or ladder-pair (monotone)
    - instants_net_edge_ge_*: distinct r["k"] clearing the bar at ANY size, i.e. the
      count the pre-registered ADOPT bar is written in. (Was max-over-size of row counts.)
    - instants_ge_1pct_ids / instants_ge_2pct_ids: the distinct `k` ids that clear the bar, at any
      size. Ids (not just counts) so a verdict pass can UNION them across the 7-day window — a
      market is re-observed every day, so adding daily counts would double-count it (2026-12-26).
    """
    if not rows:
        return {"class": name, "n": 0, "n_rows": 0, "n_instants": 0, "by_size": {},
                "instants_ge_1pct_ids": [], "instants_ge_2pct_ids": []}
    by_size = {}
    for r in rows:
        by_size.setdefault(r.get("size"), []).append(r)

    out = {"class": name, "n": len(rows), "n_rows": len(rows),
           "n_instants": len({r["k"] for r in rows}), "by_size": {}}
    for sz in sorted(k for k in by_size if k is not None):
        sub = by_size[sz]
        edges = [r["edge_pct"] for r in sub]
        clusters = [r["k"].split("|")[0] if "|" in r["k"] else r["k"] for r in sub]
        best = sorted(sub, key=lambda r: -r["edge_pct"])[0]
        out["by_size"]["%g" % sz] = {
            "n": len(sub),
            "min_gross": min(r["gross"] for r in sub),
            "min_net": min(r["net"] for r in sub),
            "median_edge_pct": round(statistics.median(edges), 4),
            "best_edge_pct": best["edge_pct"],
            "best_example": (best.get("q") or best["k"])[:110],
            "instants_net_edge_ge_1pct": len({r["k"] for r in sub if r["edge_pct"] >= 1.0}),
            "instants_net_edge_ge_2pct": len({r["k"] for r in sub if r["edge_pct"] >= 2.0}),
            "ci90_mean_edge_pct": bootstrap_ci(edges, clusters),
        }
    # headline = the size with the best achievable net edge
    best_size = max(out["by_size"], key=lambda k: out["by_size"][k]["best_edge_pct"])
    head = out["by_size"][best_size]
    out.update({
        "best_size": float(best_size),
        "best_edge_pct": head["best_edge_pct"],
        "min_net": min(v["min_net"] for v in out["by_size"].values()),
        "min_gross": min(v["min_gross"] for v in out["by_size"].values()),
        "instants_net_edge_ge_1pct": len({r["k"] for r in rows if r["edge_pct"] >= 1.0}),
        "instants_net_edge_ge_2pct": len({r["k"] for r in rows if r["edge_pct"] >= 2.0}),
        "instants_ge_1pct_ids": sorted({r["k"] for r in rows if r["edge_pct"] >= 1.0}),
        "instants_ge_2pct_ids": sorted({r["k"] for r in rows if r["edge_pct"] >= 2.0}),
    })
    return out


def evaluate_bar(hist, bar=None):
    """Read the pre-registered ADOPT/REFUTE bar off the runs[] history.

    Returned as (lines, decision) where decision is 'ADOPT:<class>', 'REFUTE' or None.

    DENOMINATORS (2026-12-26 audit). The bar is written per DISTINCT market-instant over a >= 7-day
    forward window. Two ways to fake a REFUTE, both closed here:
      1. EMPTY SAMPLE. A run whose fetches failed has 0 instants >= 1% in every class, so seven dead
         days read as "zero instants over seven days". Void runs are excluded, and the window is
         only evaluated when it holds `refute_window_days` PRICED days.
      2. ADDING DAILY COUNTS. A market is re-observed every day; counts must be UNIONED by instant
         id across the window, never summed. Runs written before the id lists existed
         (schema < 2, i.e. everything before 2026-12-26) cannot be unioned and are excluded.
    """
    bar = bar or BAR
    days = int(bar["refute_window_days"])
    classes = ("BINARY_COMPLEMENT", "NEGRISK_COMPLETE_SET", "MONOTONE_LADDER")
    runs = hist.get("runs") or []
    usable = [r for r in runs
              if not r.get("void") and isinstance(r.get("classes"), dict)
              and all("instants_ge_1pct_ids" in (r["classes"].get(c) or {}) for c in classes)]
    lines = ["  verdict basis: level = distinct market-instant (MONOTONE_LADDER: ladder pair);"
             " clock = runs[] window; population = all three classes, all sizes, isDemo n/a (no book)"]
    if not usable:
        lines.append("  verdict: NOT EVALUABLE — no usable runs (a run must be non-void and carry"
                     " instants_ge_*_ids; %d run(s) in history, 0 usable)" % len(runs))
        return lines, None
    dates = sorted({(r.get("run_at") or "")[:10] for r in usable})
    last = dates[-1]
    import datetime as _dt
    try:
        last_d = _dt.date.fromisoformat(last)
    except ValueError:
        lines.append("  verdict: NOT EVALUABLE — unparseable run date %r" % last)
        return lines, None
    first_d = last_d - _dt.timedelta(days=days - 1)
    lo_s, hi_s = first_d.isoformat(), last
    win = [r for r in usable if lo_s <= (r.get("run_at") or "")[:10] <= hi_s]
    win_dates = sorted({(r.get("run_at") or "")[:10] for r in win})
    lines.append("  verdict window: %s..%s (%d calendar day(s), %d priced day(s) of %d required,"
                 " %d run(s) in window, %d of %d runs in history excluded as void/pre-schema)"
                 % (lo_s, hi_s, (last_d - first_d).days + 1, len(win_dates), days, len(win),
                    len(runs) - len(usable), len(runs)))
    if len(win_dates) < days:
        lines.append("  verdict: NOT EVALUABLE — window incomplete (%d of %d priced days). The bar"
                     " needs %d priced days; a void/dead run is not a zero measurement."
                     % (len(win_dates), days, days))
        return lines, None

    union1, union2, adopt = {}, {}, []
    for c in classes:
        s1, s2 = set(), set()
        for r in win:
            cc = r["classes"].get(c) or {}
            s1.update(cc.get("instants_ge_1pct_ids") or [])
            s2.update(cc.get("instants_ge_2pct_ids") or [])
        union1[c], union2[c] = s1, s2
        ci_pair, ci_note = None, "no CI (fewer than 3 clusters)"
        if len(s2) >= int(bar["adopt_min_distinct_instants"]):
            best_run = max(win, key=lambda r: len(((r["classes"].get(c) or {}).get("instants_ge_2pct_ids") or [])))
            cc = best_run["classes"].get(c) or {}
            sz = cc.get("best_size")
            if sz is not None:
                ci_pair = ((cc.get("by_size") or {}).get("%g" % float(sz)) or {}).get("ci90_mean_edge_pct")
                ci_note = "CI90 %s from run %s at %gsh" % (ci_pair, best_run.get("run_at"), float(sz))
        low_ok = bool(ci_pair) and ci_pair[0] > 0
        lines.append("  %-22s distinct instants >=1%%: %-3d  >=2%%: %-3d  (ADOPT needs %d at >=2%%"
                     " with CI low > 0; %s; low>0=%s)"
                     % (c, len(s1), len(s2), int(bar["adopt_min_distinct_instants"]), ci_note, low_ok))
        if len(s2) >= int(bar["adopt_min_distinct_instants"]) and low_ok:
            adopt.append(c)
    if adopt:
        return lines, "ADOPT:" + adopt[0]
    if sum(len(v) for v in union1.values()) == 0:
        return lines, "REFUTE"
    return lines, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true", help="print nothing unless a candidate clears 1 pct net edge")
    ap.add_argument("--no-write", action="store_true", help="do not append to data/pm-logic-arb-probe.json")
    ap.add_argument("--verdict", action="store_true",
                    help="evaluate the pre-registered bar over runs[] (with --quiet: print only a decision)")
    args = ap.parse_args()

    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    mkts = load_markets()
    events = load_events()
    tids = [t for m in mkts for t in (m["yes"], m["no"])]
    for ev in events:
        for mm in ev.get("markets") or []:
            try:
                tids.extend(json.loads(mm.get("clobTokenIds") or "[]")[:2])
            except (ValueError, TypeError):
                continue
    tids = list(dict.fromkeys(tids))
    books = fetch_books(tids)
    scanned = {k: [] for k in ("BINARY_COMPLEMENT", "NEGRISK_COMPLETE_SET", "MONOTONE_LADDER")}
    last_part = {}
    for size in SIZES:
        part = scan(mkts, events, books, size)
        last_part = part
        for k in scanned:
            scanned[k].extend([dict(r, size=size) for r in part.get(k, [])])

    summary = {
        "run_at": started,
        "markets_seen": len(mkts),
        "negrisk_events_seen": len(events),
        "negrisk_complete_events": last_part.get("_negrisk_complete_events"),
        "negrisk_skipped_incomplete": last_part.get("_negrisk_skipped_incomplete"),
        "books_fetched": len(books),
        "sizes": SIZES,
        "bar": BAR,
        "classes": {},
    }
    for name in ("BINARY_COMPLEMENT", "NEGRISK_COMPLETE_SET", "MONOTONE_LADDER"):
        summary["classes"][name] = summarize(name, scanned[name])

    total_above = sum(summary["classes"][n].get("instants_net_edge_ge_1pct", 0)
                      for n in ("BINARY_COMPLEMENT", "NEGRISK_COMPLETE_SET", "MONOTONE_LADDER"))
    summary["instants_net_edge_ge_1pct_all"] = total_above

    # VOID guard (2026-12-26 audit): a run that fetched nothing is NOT a clean zero.
    priced_instants = sum(summary["classes"][n].get("n_instants", 0)
                          for n in ("BINARY_COMPLEMENT", "NEGRISK_COMPLETE_SET", "MONOTONE_LADDER"))
    summary["priced_instants"] = priced_instants
    void_reason = None
    if not mkts:
        void_reason = "no markets returned by gamma (fetch failed or empty) — markets_seen=0"
    elif not books:
        void_reason = "no order books returned by CLOB — books_fetched=0"
    elif priced_instants == 0:
        void_reason = "no priced instants: every class came back empty after the VWAP pass"
    summary["void"] = bool(void_reason)
    summary["void_reason"] = void_reason

    if not args.no_write:
        path = os.path.abspath(OUT_PATH)
        hist = {"bar": BAR, "runs": [], "first_run_at": started}
        if os.path.exists(path):
            try:
                with open(path) as fh:
                    hist = json.load(fh)
                hist.setdefault("runs", [])
            except ValueError:
                pass
        hist["bar"] = BAR
        hist["runs"].append(summary)
        hist["runs"] = hist["runs"][-400:]
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(hist, fh, indent=1)
        os.replace(tmp, path)

    if void_reason:
        # A VOID run measures nothing. Under --quiet the old code returned 0 here, so a total
        # data-source outage was recorded as a clean "0 instants >= 1%" day (2026-12-26 audit).
        print("pm-logic-arb-probe VOID %s: %s (markets=%d books=%d priced_instants=%d). "
              "This run measured NOTHING — it is recorded with void=true and is NOT a clean zero; "
              "the REFUTE bar needs a priced sample." % (started, void_reason, len(mkts), len(books),
                                                        priced_instants))
        return 2

    if args.verdict:
        try:
            with open(os.path.abspath(OUT_PATH)) as fh:
                hist_read = json.load(fh)
        except (ValueError, IOError) as exc:
            print("  verdict: NOT EVALUABLE — cannot read %s (%s)" % (OUT_PATH, exc))
            return 1
        vlines, decision = evaluate_bar(hist_read)
        if decision or not args.quiet:
            for ln in vlines:
                print(ln)
            if decision and decision.startswith("ADOPT:"):
                print("  BAR MET — ADOPT %s: >= %d distinct market-instants at >= %.1f%% net edge in"
                      " a >= %d-day window with a market-clustered CI90 low > 0. Raise it; do not"
                      " write a RuleSet from a probe." % (
                          decision.split(":", 1)[1], int(BAR["adopt_min_distinct_instants"]),
                          float(BAR["adopt_min_net_edge_pct"]), int(BAR["refute_window_days"])))
            elif decision == "REFUTE":
                print("  BAR MET — REFUTE the logic-arb family: ZERO distinct market-instants >= %.1f%%"
                      " net edge in all three classes across %d priced days. Retire the probe."
                      % (float(BAR["refute_if_zero_instants_above_net_edge_pct"]),
                         int(BAR["refute_window_days"])))

    if args.quiet and total_above == 0:
        return 0
    print("pm-logic-arb-probe %s  markets=%d books=%d sizes=%s"
          % (started, len(mkts), len(books), ",".join("%g" % s for s in SIZES)))
    for name in ("BINARY_COMPLEMENT", "NEGRISK_COMPLETE_SET", "MONOTONE_LADDER"):
        s = summary["classes"][name]
        if not s.get("n"):
            print("  %-22s n=0 (no priced sample this pass)" % name)
            continue
        print("  %-22s rows=%-5d instants=%-4d best net edge %+7.2f%% at %gsh | min gross %.4f min net %.4f | "
              "instants >=1%%: %d >=2%%: %d"
              % (name, s["n_rows"], s["n_instants"], s["best_edge_pct"], s["best_size"], s["min_gross"], s["min_net"],
                 s["instants_net_edge_ge_1pct"], s["instants_net_edge_ge_2pct"]))
        for sz in sorted(s["by_size"], key=float):
            v = s["by_size"][sz]
            print("      %-4ssh n=%-4d min gross %.4f min net %.4f best %+7.2f%%  CI90 mean %s"
                  % (sz, v["n"], v["min_gross"], v["min_net"], v["best_edge_pct"], v["ci90_mean_edge_pct"]))
    print("  bar: ADOPT >= %d instants at >= %.1f%% net edge w/ CI90 low > 0 | REFUTE if 0 instants >= %.1f%% "
          "over %d days" % (BAR["adopt_min_distinct_instants"], BAR["adopt_min_net_edge_pct"],
                            BAR["refute_if_zero_instants_above_net_edge_pct"], BAR["refute_window_days"]))
    print("  basis: rows = market x size-slice rows; instants = distinct markets (MONOTONE_LADDER:"
          " distinct ladder pairs, not markets); this run only -- the 7-day bar is evaluated over"
          " runs[] by --verdict (the daily wrapper runs --quiet --verdict)")
    print("  instants clearing net edge >= 1.0%% across all three classes: %d" % total_above)
    return 0


if __name__ == "__main__":
    sys.exit(main())
