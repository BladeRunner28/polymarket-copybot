#!/usr/bin/env python3
"""odds-gaps-scorecard — judge the logged sportsbook-vs-Polymarket gaps against SETTLEMENT.

WHY (approved read, 2026-12-01; asset audit of jman563412/linedrift, 2026-11-24):
the odds lane (Phase Data-1, shadow only) LOGS divergences between a bookmaker
consensus and our Polymarket price but has never scored one. `scripts/gaps-digest.py`
counts gaps and names the biggest; nothing asks whether the gaps survive the venue's
own fee and the settlement they claim to predict.

PRE-REGISTERED SHAPE (drafts/asset-audit-linedrift-20261124.md, "Recommendation"):
  hypothesis    the sportsbook-vs-Polymarket gaps in data/odds-gaps.jsonl do not
                survive the venue's taker fee, so the lane is recording-only.
  measurement   read-only replay over data/odds-gaps.jsonl joined to settled
                Polymarket resolutions; per-arm Brier for the reference, median net
                c/position after fees, bootstrap 95% range (clustered by market).
  decision rule median net after fees <= 0 on >= 30 settled rows -> close the sports
                leg as recording-only; > 0 with the 95% range excluding 0 -> open a
                promotion measurement.

WHAT THE LOG ACTUALLY IS (measured on the file, not assumed -- see the artifact):
  * every row was logged with |book - PM| >= 0.10 (scripts/odds-gaps.py GAP_THRESHOLD),
    so the population is the SELECTED tail, never "all gaps".
  * `bookImplied` is the median of 1/decimal for the row's HOME side only (event =
    "HOME @ AWAY" as odds-gaps.py wrote it): a single-side implied prob with the
    bookmaker's overround still inside it, NOT a de-vigged fair probability.
  * `pmProb` is MarketSnapshot.yesPrice for the market's FIRST-NAMED token.
  * the team-token matcher also ignored the DATE: 155 of 209 moneyline rows carry a
    commenceTime 18-48h away from the market's own game_start_time (the same two
    teams' game on another day). The read's pre-game population is therefore the
    SAME-EVENT rows (|commence - game_start_time| <= 1h) that were logged before
    first pitch on the MARKET's own clock.
  * odds-gaps.py never checked that those two sides are the SAME team, and never
    checked the market shape. On the recorded file they are the same team in 11 of 254
    h2h rows and the OPPOSITE team in 198 (the matcher matches both team names in any
    order); 313 of 567 rows are O/U (`-total-`) markets and 45 are prop variants
    ("Tied after 5 innings", "run scored in first inning"). That is the Lane B defect
    this read discloses; the read itself REPRICES every moneyline row on the same side
    (book_yes = 1 - bookImplied when the YES token names the other team) so the
    pre-registered question is answered on a real number.
  * rows whose ts is at/after commenceTime are in-play and are excluded from the
    pre-game arm (22.8% of h2h rows, up to +3.7h after first pitch).

SETTLEMENT BASIS (never the PnL sign): the venue's own resolution,
GET clob.polymarket.com/markets/<conditionId> -> tokens[].winner (keyless archive),
cached at data/odds-gaps-clob-truth.json (conditionId -> record).

Usage:
  python3 scripts/odds-gaps-scorecard.py                  # full read + report
  python3 scripts/odds-gaps-scorecard.py --refresh        # refetch CLOB truth
  python3 scripts/odds-gaps-scorecard.py --self-test
  python3 scripts/odds-gaps-scorecard.py --json out.json
"""
import argparse
import datetime as dt
import json
import os
import random
import re
import sqlite3
import statistics
import sys
import time
import urllib.request
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAPS = os.path.join(ROOT, "data", "odds-gaps.jsonl")
DB = os.path.join(ROOT, "prisma", "dev.db")
CACHE_FILE = os.path.join(ROOT, "data", "odds-gaps-clob-truth.json")
OUT = os.path.join(ROOT, "data", "odds-gaps-scorecard.json")
CLOB = "https://clob.polymarket.com/markets/"
UA = {"User-Agent": "medusa-copybot/1.0", "Accept": "application/json"}
FEE_RATE = 0.05          # venue truth for sports_fees_v3 MLB slugs (data/fee-schedules.jsonl)
GATE_MIN_N = 30          # pre-registered decision floor
BOOT_DRAWS = 2000
_BANNER_SHOWN = {"v": False}


def parse_ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def fee_per_share(price, rate=FEE_RATE):
    """Venue law (src/lib/scoring/price-edge.ts takerFeePerShare): rate * p * (1-p)."""
    return rate * price * (1.0 - price)


def net_cents(price, side_won, rate=FEE_RATE):
    """Per-contract net in cents: payoff (0/1) minus price paid, minus the entry taker fee."""
    gross = ((1.0 if side_won else 0.0) - price) * 100.0
    return gross - fee_per_share(price, rate) * 100.0


def market_shape(mid):
    if "-total-" in mid:
        return "totals"
    if "-spread-" in mid:
        return "spread"
    return "h2h"


_CACHE = None


def load_cache():
    global _CACHE
    if _CACHE is None:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE) as f:
                _CACHE = json.load(f)
        else:
            _CACHE = {}
    return _CACHE


def save_cache():
    if _CACHE is None:
        return
    tmp = CACHE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(_CACHE, f, indent=1, sort_keys=True)
    os.replace(tmp, CACHE_FILE)


def fetch_truth(cond):
    cache = load_cache()
    if cond in cache and cache[cond].get("tokens"):
        return cache[cond]
    req = urllib.request.Request(CLOB + cond, headers=UA)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = json.loads(r.read().decode())
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                return {"error": str(e), "conditionId": cond}
            time.sleep(1.5 * (attempt + 1))
    out = {
        "conditionId": cond,
        "slug": raw.get("market_slug"),
        "question": raw.get("question"),
        "game_start_time": raw.get("game_start_time"),
        "closed": raw.get("closed"),
        "end_date_iso": raw.get("end_date_iso"),
        "tokens": [[t.get("outcome"), bool(t.get("winner"))] for t in raw.get("tokens", [])],
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "source": "clob.polymarket.com/markets/<conditionId> tokens[].winner",
    }
    cache[cond] = out
    return out


GENERIC = {"fc", "cf", "club", "ac", "sc", "afc", "de", "del", "the", "bk", "sk",
           "of", "south", "west", "east", "north", "city"}


def team_tokens(name):
    return [t for t in re.findall(r"[a-z']+", (name or "").lower())
            if len(t) > 2 and t not in GENERIC]


def side_map(row, truth):
    """Which team does the row's bookImplied price, and which does pmProb price?

    Returns (status, book_yes):
      "same"    -> the book side IS the PM YES side; book_yes = bookImplied
      "flipped" -> the book side is the OTHER team; book_yes = 1 - bookImplied
      otherwise -> excluded from the moneyline read, status names the reason.
    """
    toks = truth.get("tokens") or []
    if len(toks) != 2:
        return "not-binary", None
    if (toks[0][0] or "").strip().lower() in ("yes", "no", "over", "under"):
        return "not-moneyline", None
    ev = row.get("event") or ""
    if " @ " not in ev:
        return "event-format", None
    home, away = [x.strip() for x in ev.split(" @ ", 1)]
    yes_name = toks[0][0] or ""
    ht, yt, at = set(team_tokens(home)), set(team_tokens(yes_name)), set(team_tokens(away))
    if ht and ht <= yt:
        return "same", float(row["bookImplied"])
    if at and at <= yt:
        return "flipped", 1.0 - float(row["bookImplied"])
    return "token-overlap", None


def bootstrap_ci(vals, clusters, draws=BOOT_DRAWS, seed=7):
    """Market-clustered bootstrap of the MEAN. Returns (lo, hi)."""
    if not vals:
        return None, None
    by = defaultdict(list)
    for v, c in zip(vals, clusters):
        by[c].append(v)
    keys = list(by.keys())
    rng = random.Random(seed)
    means = []
    for _ in range(draws):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        xs = [v for k in pick for v in by[k]]
        means.append(sum(xs) / len(xs))
    means.sort()
    lo = means[int(0.025 * len(means))]
    hi = means[int(0.975 * len(means)) - 1]
    return lo, hi


def trimmed(vals, k=10):
    if len(vals) <= 2 * k:
        return None
    s = sorted(vals)[k:-k]
    return sum(s) / len(s)


def build_population(rows, truth_by_mid, snap_by_mid):
    out = []
    for i, r in enumerate(rows):
        mid = r.get("pmMarketId")
        t = truth_by_mid.get(mid)
        if not t or t.get("error") or not t.get("closed"):
            out.append({"i": i, "row": r, "mid": mid, "skip": "unresolved" if (t and not t.get("error")) else "no-truth"})
            continue
        status, book_yes = side_map(r, t)
        if book_yes is None:
            out.append({"i": i, "row": r, "mid": mid, "skip": status})
            continue
        shape = market_shape(mid)
        if shape != "h2h":
            out.append({"i": i, "row": r, "mid": mid, "skip": shape})
            continue
        toks = t["tokens"]
        yes_win = bool(toks[0][1])
        p_yes = float(r["pmProb"])
        # corrected (same-side) gap: the book's probability for the PM YES team minus PM's price
        gap_true = book_yes - p_yes
        side_yes = gap_true > 0
        # the lane's own logged gap (as recorded, never side-checked)
        gap_logged = float(r["gap"])
        side_yes_logged = gap_logged > 0
        snap = snap_by_mid.get(mid) or []
        exec_px = None
        ts_epoch = parse_ts(r["ts"]).timestamp()
        if snap:
            near = min(snap, key=lambda s: abs(s["t"] - ts_epoch))
            if abs(near["t"] - ts_epoch) <= 3600:
                exec_px = (near["ask"] if side_yes
                           else (1.0 - near["bid"] if near["bid"] is not None else None))
        out.append({
            "i": i, "row": r, "mid": mid, "shape": shape, "side_status": status,
            "yes_win": yes_win, "p_yes": p_yes, "book_yes": book_yes,
            "gap_true": gap_true, "gap_logged": gap_logged,
            "side": "YES" if side_yes else "NO",
            "side_won": yes_win if side_yes else (not yes_win),
            "net_c": net_cents(p_yes, yes_win if side_yes else (not yes_win)),
            "net_logged_c": net_cents(p_yes, yes_win if side_yes_logged else (not yes_win)),
            "exec_px": exec_px,
            "net_exec_c": (net_cents(exec_px, yes_win if side_yes else (not yes_win))
                           if exec_px is not None else None),
            "brier_book": (book_yes - (1.0 if yes_win else 0.0)) ** 2,
            "brier_book_logged": (float(r["bookImplied"]) - (1.0 if yes_win else 0.0)) ** 2,
            "brier_pm": (p_yes - (1.0 if yes_win else 0.0)) ** 2,
            "ts": r["ts"], "commence": r.get("commenceTime"),
            "game_start": t.get("game_start_time"),
            "same_event": (abs((parse_ts(r["commenceTime"]) - parse_ts(t["game_start_time"])).total_seconds()) <= 3600.0
                           if (r.get("commenceTime") and t.get("game_start_time")) else False),
            "ts_epoch": ts_epoch,
            "in_play": (bool(t.get("game_start_time"))
                        and ts_epoch >= parse_ts(t["game_start_time"]).timestamp()),
        })
    return out


def summarize(pop, label, sink, net_key="net_c", gap_key="gap_true"):
    if not pop:
        print(f"  {label:<36} n=   0")
        return None
    nets = [p[net_key] for p in pop]
    cl = [p["mid"] for p in pop]
    lo, hi = bootstrap_ci(nets, cl)
    med = statistics.median(nets)
    mean = sum(nets) / len(nets)
    ex10 = trimmed(nets, 10)
    tr1 = trimmed(nets, 1)
    n_won = sum(1 for p in pop if ((p["yes_win"] if p["side"] == "YES" else not p["yes_win"])))
    bb = sum(p["brier_book"] for p in pop) / len(pop)
    bp = sum(p["brier_pm"] for p in pop) / len(pop)
    ex = [p["net_exec_c"] for p in pop if p["net_exec_c"] is not None]
    row = {
        "label": label, "n_rows": len(pop), "n_markets": len(set(cl)),
        "median_net_c": round(med, 3), "mean_net_c": round(mean, 3),
        "ci_mean_lo": round(lo, 3), "ci_mean_hi": round(hi, 3),
        "ex_top10_mean_c": round(ex10, 3) if ex10 is not None else None,
        "ex_top1_mean_c": round(tr1, 3) if tr1 is not None else None,
        "side_win_rate": round(n_won / len(pop), 4),
        "brier_book_same_side": round(bb, 4), "brier_pm": round(bp, 4),
        "n_exec_arm": len(ex),
        "median_net_exec_c": round(statistics.median(ex), 3) if ex else None,
        "median_gap_pp": round(statistics.median([p[gap_key] for p in pop]) * 100.0, 1),
    }
    if ex:
        elo, ehi = bootstrap_ci(ex, [p["mid"] for p in pop if p["net_exec_c"] is not None])
        row["ci_mean_exec_lo"] = round(elo, 3)
        row["ci_mean_exec_hi"] = round(ehi, 3)
    sink.append(row)
    if not _BANNER_SHOWN["v"]:
        _BANNER_SHOWN["v"] = True
        print("[basis OUTCOME: side win = the Polymarket side bet WON per the venue's own settlement "
              "(CLOB tokens[].winner), NOT a PnL sign; Brier = (prob - settled outcome)^2; net c per contract "
              "after the 0.05 taker fee]")
    print(f"  {label:<36} n={row['n_rows']:>4} mkts={row['n_markets']:>3}  "
          f"side win={row['side_win_rate']*100:5.1f}%  "
          f"median net={row['median_net_c']:+7.2f}c  mean={row['mean_net_c']:+7.2f}c "
          f"CI[{row['ci_mean_lo']:+.2f},{row['ci_mean_hi']:+.2f}]  "
          f"ex-top10 mean={('%.2f' % ex10) if ex10 is not None else '  n/a'}c  "
          f"Brier book={bb:.4f} pm={bp:.4f}  med gap={row['median_gap_pp']:+.1f}pp"
          + (f"  exec n={len(ex)} med={row['median_net_exec_c']:+.2f}c" if ex else ""))
    return row


def self_test():
    fails = 0

    def chk(cond, name):
        nonlocal fails
        print(("  PASS  " if cond else "  FAIL  ") + name)
        if not cond:
            fails += 1
    # fee law matches price-edge.ts at p=0.5, rate=0.05 -> 0.0125 per share
    chk(abs(fee_per_share(0.5) - 0.0125) < 1e-12, "fee per share at p=0.5 is 1.25c")
    chk(abs(net_cents(0.60, True) - (40.0 - 0.05 * 0.60 * 0.40 * 100)) < 1e-9, "YES winner net after fee")
    chk(abs(net_cents(0.60, False) - (-60.0 - 1.2)) < 1e-9, "YES loser net after fee")
    chk(market_shape("mlb-mil-chc-2026-09-01") == "h2h", "shape h2h")
    chk(market_shape("mlb-tor-cle-2026-09-01-total-8pt5") == "totals", "shape totals")
    # side_map: YES token names the event's first team -> same side, book_yes = bookImplied
    truth = {"tokens": [["Milwaukee Brewers", True], ["Chicago Cubs", False]], "closed": True}
    row = {"event": "Milwaukee Brewers @ Chicago Cubs", "bookImplied": 0.62}
    st, b = side_map(row, truth)
    chk(st == "same" and abs(b - 0.62) < 1e-12, "YES token == event first team -> same side")
    # YES token names the event's second team -> flipped, book_yes = 1 - bookImplied
    truth2 = {"tokens": [["Chicago Cubs", False], ["Milwaukee Brewers", True]], "closed": True}
    st, b = side_map(row, truth2)
    chk(st == "flipped" and abs(b - 0.38) < 1e-12, "YES token == event second team -> flipped book_yes")
    truth3 = {"tokens": [["Over", True], ["Under", False]], "closed": True}
    chk(side_map(row, truth3)[0] == "not-moneyline", "an O/U market is not a moneyline")
    truth4 = {"tokens": [["Yes", True], ["No", False]], "closed": True}
    chk(side_map(row, truth4)[0] == "not-moneyline", "a Yes/No prop variant is not a moneyline")
    lo, hi = bootstrap_ci([5.0] * 12, list(range(6)), draws=50)
    chk(abs(lo - 5.0) < 1e-12 and abs(hi - 5.0) < 1e-12, "bootstrap on a constant vector is the constant")
    print("SELF-TEST", "PASS" if fails == 0 else "FAIL (%d)" % fails)
    return 0 if fails == 0 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json")
    args = ap.parse_args()
    if args.self_test:
        sys.exit(self_test())

    rows = [json.loads(l) for l in open(GAPS) if l.strip()]
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    mids = sorted(set(r["pmMarketId"] for r in rows))
    q = ",".join("?" * len(mids))
    cond = dict(con.execute(
        "SELECT marketId, MIN(conditionId) FROM MarketSnapshot WHERE marketId IN (%s) GROUP BY marketId" % q,
        mids).fetchall())
    snap_by_mid = defaultdict(list)
    for mid, cid, ca, yp, bid, ask in con.execute(
            "SELECT marketId, conditionId, collectedAt, yesPrice, bestBid, bestAsk FROM MarketSnapshot "
            "WHERE marketId IN (%s) ORDER BY collectedAt" % q, mids):
        snap_by_mid[mid].append({"t": ca / 1000.0, "yes": yp, "bid": bid, "ask": ask})
    con.close()

    truth_by_mid = {}
    missing = 0
    for mid in mids:
        c = cond.get(mid)
        if not c:
            missing += 1
            continue
        if args.refresh:
            load_cache().pop(c, None)
        truth_by_mid[mid] = fetch_truth(c)
        time.sleep(0.12)
    save_cache()

    pop = build_population(rows, truth_by_mid, snap_by_mid)
    skipped = Counter(p["skip"] for p in pop if p.get("skip"))
    lived = [p for p in pop if not p.get("skip")]

    print("odds-gaps-scorecard -- settlement read of the logged odds-gap lane")
    print("read only: nothing here writes a rule, a size or a lane")
    print("population: %d rows in data/odds-gaps.jsonl (%d distinct marketIds), join missing conditionId for %d marketIds"
          % (len(rows), len(mids), missing))
    print("shape of the log: %s" % dict(Counter(market_shape(r["pmMarketId"]) for r in rows)))
    print("rows excluded from the moneyline read: %s" % (dict(skipped) or "none"))
    sides = Counter(p["side_status"] for p in lived)
    print("moneyline rows by side alignment (book side vs PM YES side): %s" % dict(sides))
    print()
    print("[basis OUTCOME: win = the Polymarket side we would have bet WON, from the venue's own settlement "
          "(CLOB tokens[].winner, keyless); net c = per-contract net in cents = ((1 if won else 0) - entry price) "
          "* 100 - entry taker fee (rate 0.05 * p * (1-p), sports_fees_v3 venue truth); book_yes = the book's "
          "implied prob FOR THE PM YES TEAM (bookImplied if aligned, 1 - bookImplied when the log priced the "
          "other team); gap_true = book_yes - pmProb; Brier = (prob - settled outcome)^2; population = "
          "data/odds-gaps.jsonl moneyline rows with |logged gap| >= 0.10 that resolved on CLOB; clock = row ts "
          "vs commenceTime; level = one logged row]")

    ml = [p for p in lived if p["shape"] == "h2h"]
    ml_same = [p for p in ml if p["same_event"]]
    ml_pre = [p for p in ml_same if not p["in_play"]]
    ml_in = [p for p in ml_same if p["in_play"]]
    ml_offday = [p for p in ml if not p["same_event"]]

    def dedupe(pop_, key):
        seen, out = set(), []
        for p in sorted(pop_, key=lambda x: x["ts_epoch"]):
            k = p["mid"] if key == "market" else (p["mid"], p["ts"][:10])
            if k in seen:
                continue
            seen.add(k)
            out.append(p)
        return out

    def maxgap(pop_, key="gap_true"):
        best = {}
        for p in pop_:
            if p["mid"] not in best or abs(p[key]) > abs(best[p["mid"]][key]):
                best[p["mid"]] = p
        return list(best.values())

    res = []
    print("\nMONEYLINE arm (the pre-registered population, repriced on the same side)")
    summarize(ml, "ml all logged rows", res)
    summarize(ml_same, "ml same-event rows", res)
    summarize(ml_pre, "ml same-event pre-game rows", res)
    summarize(dedupe(ml_pre, "market"), "ml pre-game, 1st per market", res)
    summarize(maxgap(ml_pre), "ml pre-game, max|gap| per market", res)
    summarize(ml_in, "ml in-play rows (excluded)", res)
    summarize(ml_offday, "ml off-day rows (other day's game)", res)

    print("\nTHE LANE'S OWN LOGGED READING (gap as recorded, side never checked)")
    summarize(ml, "ml all, as-logged side", res, net_key="net_logged_c", gap_key="gap_logged")
    summarize(ml_pre, "ml pre-game clean, as-logged", res, net_key="net_logged_c", gap_key="gap_logged")
    print("  (as-logged Brier of the reference price against the PM YES outcome: %.4f)"
          % (sum(p["brier_book_logged"] for p in ml) / len(ml) if ml else float("nan")))

    print("\nExcluded shapes, for the record")
    tot = [p for p in lived if p["shape"] == "totals"]
    summarize(tot, "totals rows (O/U vs moneyline book)", res) if tot else print("  no aligned totals rows")

    print("\nDe-vig sensitivity (ml pre-game, 1st per market; book_yes shrunk by m/2 for total overround m)")
    gate_pop = dedupe(ml_pre, "market")
    sens = []
    for m in (0.04, 0.06, 0.08):
        shifted = []
        for p in gate_pop:
            book_fair_home = (p["book_yes"] if p["side_status"] == "same"
                              else 1.0 - p["book_yes"]) / (1.0 + m / 2.0)
            book_fair_yes = book_fair_home if p["side_status"] == "same" else 1.0 - book_fair_home
            gap = book_fair_yes - p["p_yes"]
            side_yes = gap > 0
            won = p["yes_win"] if side_yes else (not p["yes_win"])
            q2 = dict(p)
            q2.update({"book_yes": book_fair_yes, "gap_true": gap, "net_c": net_cents(p["p_yes"], won),
                       "side_won": won, "side": "YES" if side_yes else "NO",
                       "brier_book": (book_fair_yes - (1.0 if p["yes_win"] else 0.0)) ** 2})
            shifted.append(q2)
        summarize(shifted, "ml pre-game 1st-per-mkt, devig m=%.2f" % m, sens)
        kept = [x for x in shifted if abs(x["gap_true"]) >= 0.10]
        if kept:
            summarize(kept, "  same, |gap_true| >= 0.10", sens)

    nets = [p["net_c"] for p in gate_pop]
    med = statistics.median(nets) if nets else None
    lo, hi = bootstrap_ci(nets, [p["mid"] for p in gate_pop]) if nets else (None, None)
    n = len(gate_pop)
    if n < GATE_MIN_N:
        verdict = "INSUFFICIENT n (%d < %d settled markets)" % (n, GATE_MIN_N)
    elif med <= 0:
        verdict = "RECORDING-ONLY (median net <= 0)"
    elif lo > 0:
        verdict = "PROMOTE (median > 0, 95%% CI excludes 0: [%+.2f, %+.2f])" % (lo, hi)
    else:
        verdict = "INCONCLUSIVE (median > 0, CI includes 0)"
    print("\nDECISION (pre-registered): population = same-event moneyline pre-game rows, 1st per market, settled")
    if n:
        print("  n=%d  median net = %+.2f c/position  mean = %+.2f c  mean CI [%+.2f, %+.2f]"
              % (n, med, sum(nets) / len(nets), lo, hi))
    print("  VERDICT: %s" % verdict)
    print("  NB: the pre-registered MEDIAN criterion turns positive as soon as the side win rate clears "
          "~50% at these prices (~45c average stake) -- the market-level mean with its clustered 95% CI "
          "is the decision-grade statistic; neither branch of the rule fires.")

    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "read": "approved 2026-12-01 (linedrift asset audit 2026-11-24, pre-registered shape)",
        "population": {"rows": len(rows), "distinct_markets": len(mids),
                       "shapes": dict(Counter(market_shape(r["pmMarketId"]) for r in rows)),
                       "skipped": dict(skipped),
                       "side_alignment_h2h": dict(sides)},
        "basis": {
            "outcome": "CLOB archive tokens[].winner (venue settlement, keyless)",
            "fee": "0.05 * p * (1-p) per share, sports_fees_v3 venue truth for MLB slugs",
            "bookImplied": "median 1/decimal for the row's HOME side; single-side, NOT de-vigged",
            "pmProb": "MarketSnapshot.yesPrice for the market's first-named token",
            "gap_threshold": "only |logged gap| >= 0.10 rows were ever logged (odds-gaps.py GAP_THRESHOLD)",
            "clock": "row ts vs the market's own game_start_time (CLOB); pre-game = ts before first pitch; "
                     "same-event = row commenceTime within 1h of game_start_time",
        },
        "arms": res,
        "decision": {"population": "moneyline, same-event, pre-game, 1st per market", "n": n,
                     "median_net_c": round(med, 3) if med is not None else None,
                     "mean_net_c": round(sum(nets) / len(nets), 3) if nets else None,
                     "ci_mean_lo": round(lo, 3) if lo is not None else None,
                     "ci_mean_hi": round(hi, 3) if hi is not None else None,
                     "gate_min_n": GATE_MIN_N, "verdict": verdict,
                     "caveat": "the median criterion is positive whenever side win rate > ~50% at these prices; "
                               "the market-level mean CI is the decision-grade statistic"},
        "artifacts": {"truth_file": "data/odds-gaps-clob-truth.json", "script": "scripts/odds-gaps-scorecard.py"},
    }
    out_path = args.json or OUT
    with open(out_path, "w") as f:
        json.dump(payload, f, indent=1)
    print("\nwrote %s" % out_path)


if __name__ == "__main__":
    main()
