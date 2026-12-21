#!/usr/bin/env python3
"""btc-late-favourite-replay — pre-registered read-only replay of the late-window-favourite arm.

WHY (approved read, 2026-12-01T16:21Z; asset audit of govinterset-dotcom/polymarket-algos,
2026-11-26, drafts/asset-audit-polymarket-algos-20261126.md section 6): the `mojo` arm takes the
book LEADER in Polymarket `btc-updown-5m` at >=25% of the window when its ask is >= 0.95. Our own
copy gates skip this class by rule (btc-noncopy-lanes-read: 1,469/1,469 skips, counterfactual
-$0.0522/$1, CI excludes 0) and nothing in the tree measures its near-certainty subset. The read
asks whether that subset clears the break-even our own fee law implies.

PRE-REGISTERED SHAPE (draft section 6, verbatim):
  hypothesis    in PM btc-updown-5m, taking the book leader at >=25% of the window when the ask is
                >=0.95 resolves up often enough to clear the 95.33% break-even implied by our own
                fee law (rate*p*(1-p), crypto rate 0.07).
  measurement   replay our captured btc-updown quotes/tape; bucket by (fraction of window, ask band
                0.95/0.96/0.97+); report realized WR with a market-clustered 95% CI and net EV per
                share after rate*p*(1-p). Target n >= 300 windows before any read is quoted.
  decision rule if the clustered CI LOWER BOUND on realized WR exceeds the band's break-even
                (95.33% at 0.95, 97.20% at 0.97) by 2026-12-31, propose it as a size-capped C-200
                arm (Lane A, separate approval); otherwise drop with the number recorded.

WHAT THIS SCRIPT IS: a READ-ONLY measurement. No DB write, no rule, no size, no lane, no gate, no
settlement call site touched. Population is our OWN l2 capture (data/l2/<assetId>.jsonl, 5-second
top-of-book snapshots), NOT the vendor repo's archive. Nothing is copied from that repo: the rule is
reimplemented from its published definition (licence section 3/4 attach to derivatives).

BASIS (printed by main(), and the reasons it is what it is):
  * population  windows in data/l2-asset-map.jsonl whose marketId is `btc-updown-5m-<epoch>`
                (both token l2 files present = "captured"); a window is USABLE when at least one
                observation falls inside its 300 s life; a window DECIDES when an observation at
                >=25% of the window shows the book leader (mid > 0.5) with ask >= 0.95.
                LEVEL = one window (one decision per window: the FIRST qualifying observation).
  * clock       the market's own window start (the epoch in the slug); fraction of window =
                (obs.ts/1000 - epoch) / 300. Observation timestamps are the recorder's.
  * settle      venue truth only: GET clob.polymarket.com/markets/<conditionId> -> tokens[].winner
                (keyless archive; conditionId resolved from gamma /events?slug=<marketId>).
                NEVER a PnL sign and NEVER the last mark.
  * fee         rate * p * (1-p) at p = the recorded best ask, rate 0.07 (crypto taker,
                src/lib/fee.ts). Break-even WR = ask + fee(ask): 95.33% @ 0.95, 97.20% @ 0.97.

Usage:
  python3 scripts/btc-late-favourite-replay.py            # full read + report
  python3 scripts/btc-late-favourite-replay.py --refresh  # refetch venue settlement cache
  python3 scripts/btc-late-favourite-replay.py --self-test
  python3 scripts/btc-late-favourite-replay.py --json out.json
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import random
import re
import sys
import tempfile
import time
import urllib.request
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP_FILE = os.path.join(ROOT, "data", "l2-asset-map.jsonl")
L2_DIR = os.path.join(ROOT, "data", "l2")
CACHE_FILE = os.path.join(ROOT, "data", "btc-late-favourite-truth.json")
OUT_FILE = os.path.join(ROOT, "data", "btc-late-favourite-replay.json")
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com/markets/"
UA = {"User-Agent": "medusa-copybot/1.0", "Accept": "application/json"}

SLUG_RE = re.compile(r"^btc-updown-5m-(\d+)$")
WINDOW_S = 300.0
LEAD_FRAC = 0.25          # pre-registered: "at >=25% of the window"
ASK_FLOOR = 0.95          # pre-registered: "when the ask is >= 0.95"
FEE_RATE = 0.07           # crypto taker (src/lib/fee.ts)
MIN_N = 300               # pre-registered: "Target n >= 300 windows before any read is quoted"
DECISION_BY = "2026-12-31"
BOOT_DRAWS = 5000
ASK_BANDS = [(0.95, 0.96, "0.95-0.96"), (0.96, 0.97, "0.96-0.97"), (0.97, 1.01, "0.97+")]
FRAC_BANDS = [(0.25, 0.50, "25-50%"), (0.50, 0.75, "50-75%"), (0.75, 1.01, "75-100%")]


# ---------------------------------------------------------------- pure helpers

def parse_window(market_id):
    """`btc-updown-5m-<epoch>` -> epoch int, else None."""
    m = SLUG_RE.match(market_id or "")
    return int(m.group(1)) if m else None


def fee_per_share(price, rate=FEE_RATE):
    """Venue law: takerFeePerShare = rate * p * (1-p)."""
    return rate * price * (1.0 - price)


def breakeven_wr(ask, rate=FEE_RATE):
    """Win rate a taker at `ask` needs: ask + fee(ask) (payout 1 on a win, 0 on a loss)."""
    return ask + fee_per_share(ask, rate)


def net_ev_per_share(ask, won, rate=FEE_RATE):
    """Net $ per share held to settlement: payoff (0/1) - ask - fee(ask)."""
    return (1.0 if won else 0.0) - ask - fee_per_share(ask, rate)


def top_of_book(rec):
    """(best_bid, best_ask, ask_size) from an l2 snapshot; None entries when a side is empty."""
    bids = rec.get("bids") or []
    asks = rec.get("asks") or []
    bb = max((float(b[0]) for b in bids), default=None)
    if asks:
        best = min(asks, key=lambda a: float(a[0]))
        ba, sz = float(best[0]), float(best[1])
    else:
        ba, sz = None, None
    return bb, ba, sz


def in_window_quotes(path, epoch):
    """In-window (frac, bid, ask, ask_size) rows from one token's l2 file, sorted by frac."""
    out = []
    if not os.path.exists(path):
        return out
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            ts = rec.get("ts")
            if not isinstance(ts, (int, float)):
                continue
            frac = (ts / 1000.0 - epoch) / WINDOW_S
            if frac < 0.0 or frac > 1.0:
                continue
            bb, ba, sz = top_of_book(rec)
            if ba is None:
                continue
            out.append((frac, bb, ba, sz))
    out.sort(key=lambda r: r[0])
    return out


def decision_from_sides(quotes_by_side):
    """First qualifying observation across sides.

    `quotes_by_side` maps side-label -> [(frac, bid, ask, size), ...] (already in-window).
    QUALIFIES when frac >= LEAD_FRAC, the side IS the book leader (mid > 0.5) and its ask
    >= ASK_FLOOR. The earliest qualifying frac wins; a tie is broken by the higher ask, then by
    the side label in sorted order (deterministic). Returns a dict or None.
    """
    cands = []
    for side, rows in quotes_by_side.items():
        for frac, bid, ask, sz in rows:
            if frac < LEAD_FRAC or ask < ASK_FLOOR:
                continue
            mid = None if bid is None else (bid + ask) / 2.0
            if mid is None or mid <= 0.5:
                continue          # not the leader yet -> a different rule, not this arm
            cands.append((frac, -ask, side, ask, sz, mid))
    if not cands:
        return None
    cands.sort()
    frac, _, side, ask, sz, mid = cands[0]
    return {"frac": frac, "side": side, "ask": ask, "size": sz, "mid": mid}


def band_of(ask, bands):
    for lo, hi, lab in bands:
        if lo <= ask < hi:
            return lab
    return None


def frac_band_of(frac, bands=None):
    for lo, hi, lab in (bands or FRAC_BANDS):
        if lo <= frac < hi:
            return lab
    return None


def bootstrap_ci(vals, clusters, draws=BOOT_DRAWS, seed=7):
    """Window-clustered bootstrap of the MEAN. Returns (lo, hi) or (None, None)."""
    if not vals:
        return None, None
    by = defaultdict(list)
    for v, c in zip(vals, clusters):
        by[c].append(v)
    keys = sorted(by.keys())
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


def binom_tail_at_least(wins, n, p):
    """P(X >= wins) for X ~ Binomial(n, p)."""
    return sum(math.comb(n, i) * (p ** i) * ((1.0 - p) ** (n - i)) for i in range(wins, n + 1))


def cp_lower(wins, n, alpha=0.05):
    """Exact ONE-SIDED 95% Clopper-Pearson lower bound on the win rate.

    The bootstrap on an 8-of-8 sample returns [1,1] and is uninformative about the tail; this
    bound is what the data can actually exclude (8/8 -> 0.05**(1/8) = 68.8%, below the 95.33%
    break-even), which is why the pre-registered n>=300 floor exists.
    """
    if n <= 0:
        return None
    if wins <= 0:
        return 0.0
    if wins >= n:
        return alpha ** (1.0 / n)          # P(X >= n | p) = p**n = alpha
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2.0
        if binom_tail_at_least(wins, n, mid) > alpha:
            hi = mid                     # too high a p still clears the tail
        else:
            lo = mid
    return (lo + hi) / 2.0


def classify(n, pooled, by_band, min_n=MIN_N):
    """Pre-registered decision rule -> (verdict, reason).

    n < MIN_N                        -> POPULATION-BLOCKED (no WR read may be quoted at all)
    any band's CI lower > that band's break-even (at the band's LOWER edge ask) -> PROMOTE-CANDIDATE
    else                             -> DROP
    """
    if n < min_n:
        return ("POPULATION-BLOCKED",
                "n=%d windows < the pre-registered n>=%d floor; no WR read may be quoted" % (n, min_n))
    if pooled and pooled.get("ci_lo") is not None and pooled.get("breakeven") is not None \
            and pooled["ci_lo"] > pooled["breakeven"]:
        return ("PROMOTE-CANDIDATE",
                "pooled WR CI lower %.4f > break-even %.4f" % (pooled["ci_lo"], pooled["breakeven"]))
    hits = []
    for lab, b in (by_band or {}).items():
        if b.get("ci_lo") is None or b.get("breakeven_lo") is None:
            continue
        if b["ci_lo"] > b["breakeven_lo"]:
            hits.append((lab, b))
    if hits:
        lab, b = sorted(hits)[0]
        return ("PROMOTE-CANDIDATE",
                "band %s WR CI lower %.4f > break-even %.4f" % (lab, b["ci_lo"], b["breakeven_lo"]))
    return ("DROP", "no band's WR CI lower bound clears its break-even")


# ---------------------------------------------------------------- venue truth

_CACHE = None


def load_cache(path=None):
    global _CACHE
    if _CACHE is None:
        p = path or CACHE_FILE
        _CACHE = json.load(open(p)) if os.path.exists(p) else {}
    return _CACHE


def save_cache(path=None):
    if _CACHE is None:
        return
    p = path or CACHE_FILE
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(_CACHE, f, indent=1, sort_keys=True)
    os.replace(tmp, p)


def _get_json(url, tries=3):
    req = urllib.request.Request(url, headers=UA)
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode())
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def fetch_truth(market_id, refresh=False):
    """masketId -> {conditionId, tokens: [[token_id, outcome, winner]], closed, source}."""
    cache = load_cache()
    if not refresh and market_id in cache and cache[market_id].get("tokens"):
        return cache[market_id]
    out = {"marketId": market_id, "error": None}
    try:
        ev = _get_json("%s/events?slug=%s" % (GAMMA, market_id))
        if not ev:
            out["error"] = "gamma-no-event"
            cache[market_id] = out
            return out
        m = (ev[0].get("markets") or [{}])[0]
        cond = m.get("conditionId")
        out["conditionId"] = cond
        out["closed"] = bool(m.get("closed"))
        out["outcomes"] = m.get("outcomes")
        out["outcomePrices"] = m.get("outcomePrices")
        out["clobTokenIds"] = m.get("clobTokenIds")
        tok = _get_json(CLOB + str(cond))
        out["tokens"] = [[t.get("token_id"), t.get("outcome"), bool(t.get("winner"))]
                         for t in tok.get("tokens", [])]
        out["source"] = "clob.polymarket.com/markets/<conditionId> tokens[].winner"
        out["fetched_at"] = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)
    cache[market_id] = out
    return out


def winner_token(truth):
    """The winning token id per venue settlement, or None when not settled/2 tokens unclear."""
    toks = (truth or {}).get("tokens") or []
    if len(toks) != 2:
        return None
    wins = [t[0] for t in toks if t[2]]
    return wins[0] if len(wins) == 1 else None


# ---------------------------------------------------------------- population

def load_map_windows(map_file=None):
    """All `btc-updown-5m-*` rows from the l2 asset map: [{marketId, epoch, assetIds}]."""
    p = map_file or MAP_FILE
    rows = []
    with open(p) as fh:
        for line in fh:
            line = line.strip()
            if '"btc-updown-5m' not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            epoch = parse_window(r.get("marketId"))
            if epoch is None:
                continue
            rows.append({"marketId": r["marketId"], "epoch": epoch,
                         "assetIds": list(r.get("assetIds") or [])})
    return rows


def build_population(windows, l2_dir=None, refresh=False, fetch=True):
    d = l2_dir or L2_DIR
    funnel = {"mapped_windows": len(windows), "both_files": 0, "in_window_obs": 0,
              "decided": 0, "settled": 0, "files_start_after_window": 0,
              "files_start_in_window": 0, "by_month": {}}
    per_window = []
    for w in windows:
        mo = dt.datetime.utcfromtimestamp(w["epoch"]).strftime("%Y-%m")
        bm = funnel["by_month"].setdefault(mo, {"mapped": 0, "both_files": 0, "in_window": 0})
        bm["mapped"] += 1
        paths = [os.path.join(d, a + ".jsonl") for a in w["assetIds"]]
        if len(paths) != 2 or not all(os.path.exists(p) for p in paths):
            continue
        funnel["both_files"] += 1
        bm["both_files"] += 1
        sides = {}
        for idx, p in enumerate(paths):
            sides[idx] = in_window_quotes(p, w["epoch"])
        if not any(sides.values()):
            funnel["files_start_after_window"] += 1
            per_window.append({"marketId": w["marketId"], "status": "files-no-in-window-obs"})
            continue
        funnel["files_start_in_window"] += 1
        funnel["in_window_obs"] += 1
        bm["in_window"] += 1
        dec = decision_from_sides(sides)
        if dec is None:
            per_window.append({"marketId": w["marketId"], "status": "no-qualifying-obs",
                               "obs": sum(len(v) for v in sides.values()),
                               "first_frac": min(v[0][0] for v in sides.values() if v)})
            continue
        funnel["decided"] += 1
        row = {"marketId": w["marketId"], "status": "decided", "epoch": w["epoch"],
               "obs": sum(len(v) for v in sides.values()),
               "first_frac": min(v[0][0] for v in sides.values() if v),
               "frac": dec["frac"], "frac_band": frac_band_of(dec["frac"]),
               "ask": dec["ask"], "ask_band": band_of(dec["ask"], ASK_BANDS),
               "side": dec["side"], "side_token": w["assetIds"][dec["side"]],
               "ask_size": dec["size"], "mid": dec["mid"],
               "breakeven": breakeven_wr(dec["ask"])}
        if fetch:
            truth = fetch_truth(w["marketId"], refresh=refresh)
            row["truth_error"] = truth.get("error")
            wt = winner_token(truth)
            row["winner_token"] = wt
            if wt is None:
                row["settled"] = False
            else:
                row["settled"] = True
                row["won"] = (wt == row["side_token"])
                row["net_ev"] = net_ev_per_share(dec["ask"], row["won"])
                funnel["settled"] += 1
        per_window.append(row)
    return funnel, per_window


def summarize(per_window):
    dec = [r for r in per_window if r.get("status") == "decided"]
    settled = [r for r in dec if r.get("settled")]
    out = {"decisions": len(dec), "settled": len(settled), "bands": {}, "frac_bands": {},
           "pooled": None}
    if settled:
        wins = [1.0 if r["won"] else 0.0 for r in settled]
        evs = [r["net_ev"] for r in settled]
        cl = [r["marketId"] for r in settled]
        lo, hi = bootstrap_ci(wins, cl)
        evlo, evhi = bootstrap_ci(evs, cl)
        bes = [r["breakeven"] for r in settled]
        be_lo = min(r["breakeven"] for r in settled)
        out["pooled"] = {
            "n": len(settled), "wr": sum(wins) / len(wins),
            "ci_lo": lo, "ci_hi": hi,
            "mut": sum(evs) / len(evs), "ev_ci_lo": evlo, "ev_ci_hi": evhi,
            "breakeven": be_lo, "breakeven_mean": sum(bes) / len(bes),
            "mean_ask": sum(r["ask"] for r in settled) / len(settled),
            "wins": int(sum(wins)),
            "cp_lo": cp_lower(int(sum(wins)), len(settled)),
        }
    for lab in [b[2] for b in ASK_BANDS]:
        rows = [r for r in settled if r.get("ask_band") == lab]
        b = {"n": len(rows)}
        if rows:
            wins = [1.0 if r["won"] else 0.0 for r in rows]
            evs = [r["net_ev"] for r in rows]
            cl = [r["marketId"] for r in rows]
            lo, hi = bootstrap_ci(wins, cl)
            b.update({"wr": sum(wins) / len(rows), "ci_lo": lo, "ci_hi": hi,
                      "mut": sum(evs) / len(evs),
                      "breakeven_lo": min(r["breakeven"] for r in rows),
                      "mean_ask": sum(r["ask"] for r in rows) / len(rows),
                      "wins": int(sum(wins)),
                      "cp_lo": cp_lower(int(sum(wins)), len(rows))})
        out["bands"][lab] = b
    for lab in [b[2] for b in FRAC_BANDS]:
        rows = [r for r in settled if r.get("frac_band") == lab]
        b = {"n": len(rows)}
        if rows:
            wins = [1.0 if r["won"] else 0.0 for r in rows]
            b.update({"wr": sum(wins) / len(rows), "wins": int(sum(wins)),
                      "mut": sum(r["net_ev"] for r in rows) / len(rows)})
        out["frac_bands"][lab] = b
    return out


# ---------------------------------------------------------------- self-test

def _mk_l2(path, rows):
    with open(path, "w") as f:
        for rec in rows:
            f.write(json.dumps(rec) + "\n")


def self_test():
    fails = []

    def check(name, cond):
        if not cond:
            fails.append(name)
        print("  %-58s %s" % (name, "ok" if cond else "FAIL"))

    # 1. slug parsing
    check("parse_window accepts btc-updown-5m-1790090100", parse_window("btc-updown-5m-1790090100") == 1790090100)
    check("parse_window rejects 15m slug", parse_window("btc-updown-15m-1790090100") is None)
    check("parse_window rejects non-btc slug", parse_window("eth-updown-5m-1790090100") is None)

    # 2. fee law + break-even (the pre-registered constants)
    check("fee(0.95) = 0.003325", abs(fee_per_share(0.95) - 0.003325) < 1e-9)
    check("break-even @0.95 = 95.33%", abs(breakeven_wr(0.95) - 0.953325) < 1e-6)
    check("break-even @0.97 = 97.20%", abs(breakeven_wr(0.97) - 0.972037) < 1e-6)
    check("net EV win @0.95 = +4.67c", abs(net_ev_per_share(0.95, True) - 0.046675) < 1e-6)
    check("net EV loss @0.95 = -95.33c", abs(net_ev_per_share(0.95, False) + 0.953325) < 1e-6)

    # 3. qualification rule
    lead = {0: [(0.30, 0.96, 0.97, 100.0)], 1: [(0.30, 0.02, 0.04, 100.0)]}
    d = decision_from_sides(lead)
    check("leader with ask 0.97 at frac 0.30 qualifies", d is not None and d["side"] == 0 and d["ask"] == 0.97)
    early = {0: [(0.20, 0.96, 0.97, 100.0)], 1: [(0.20, 0.02, 0.04, 100.0)]}
    check("ask 0.97 BEFORE 25% of window does not qualify", decision_from_sides(early) is None)
    low = {0: [(0.40, 0.93, 0.94, 100.0)], 1: [(0.40, 0.05, 0.07, 100.0)]}
    check("leader ask 0.94 (< floor) does not qualify", decision_from_sides(low) is None)
    notlead = {0: [(0.40, 0.45, 0.47, 100.0)]}
    check("ask 0.95 with mid <= 0.5 (not leader) rejected", decision_from_sides(notlead) is None)
    # the FIRST qualifying observation is the decision, even if a later one is more extreme
    two = {0: [(0.30, 0.945, 0.95, 50.0), (0.60, 0.99, 0.995, 10.0)]}
    d2 = decision_from_sides(two)
    check("first qualifying obs wins (ask 0.95, not the later 0.995)", d2 is not None and d2["ask"] == 0.95 and abs(d2["frac"] - 0.30) < 1e-9)
    # the loser's side never qualifies
    loser = {0: [(0.30, 0.01, 0.02, 10.0), (0.31, 0.36, 0.38, 10.0)], 1: [(0.30, 0.97, 0.98, 10.0)]}
    d3 = decision_from_sides(loser)
    check("only the leader side can decide", d3 is not None and d3["side"] == 1)

    # 4. bands
    check("ask band 0.95 -> 0.95-0.96", band_of(0.95, ASK_BANDS) == "0.95-0.96")
    check("ask band 0.965 -> 0.96-0.97", band_of(0.965, ASK_BANDS) == "0.96-0.97")
    check("ask band 0.99 -> 0.97+", band_of(0.99, ASK_BANDS) == "0.97+")
    check("frac band 0.586 -> 50-75%", frac_band_of(0.586) == "50-75%")
    check("frac band 0.80 -> 75-100%", frac_band_of(0.80) == "75-100%")

    # 5. window filter: observations outside [0,1] of the window are dropped
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "a.jsonl")
        ep = 1000
        rows = [
            {"ts": (ep - 5) * 1000, "bids": [["0.9", 1]], "asks": [["0.95", 1]]},
            {"ts": (ep + 90) * 1000, "bids": [["0.96", 5]], "asks": [["0.97", 3]]},
            {"ts": (ep + 400) * 1000, "bids": [["0.98", 5]], "asks": [["0.99", 3]]},
        ]
        _mk_l2(p, rows)
        q = in_window_quotes(p, ep)
        check("out-of-window snapshots dropped (only frac 0.30 kept)", len(q) == 1 and abs(q[0][0] - 0.30) < 1e-9)
        check("top_of_book reads best ask + its size", q[0][2] == 0.97 and q[0][3] == 3.0)

    # 6. bootstrap is deterministic and separates a clean sweep from a mixed book
    lo, hi = bootstrap_ci([1.0] * 8, list(range(8)))
    check("bootstrap on 8/8 wins -> CI [1,1]", lo == 1.0 and hi == 1.0)
    lo2, hi2 = bootstrap_ci([1.0, 0.0] * 4, list(range(8)))
    check("bootstrap on 4/8 wins -> CI brackets the mean", lo2 < 0.5 < hi2)
    lo3, hi3 = bootstrap_ci([1.0, 0.0] * 4, list(range(8)))
    check("bootstrap deterministic (seed fixed)", (lo2, hi2) == (lo3, hi3))

    # 6b. exact one-sided lower bound: 8/8 cannot exclude the break-even, 300/300 can
    c8, c300 = cp_lower(8, 8), cp_lower(300, 300)
    check("CP lower 8/8 = 68.8% (below the 95.33% break-even)", abs(c8 - 0.6877) < 0.002)
    check("CP lower 300/300 = 99.0% (above the break-even)", abs(c300 - 0.99005) < 0.0005)
    check("CP lower 4/8 in (0.15, 0.25)", 0.15 < cp_lower(4, 8) < 0.25)
    check("CP lower 0/8 = 0", cp_lower(0, 8) == 0.0)

    # 7. the pre-registered gate: floor first, then the CI lower bound
    v, _ = classify(8, {"ci_lo": 1.0, "breakeven": 0.953325}, {"0.97+": {"ci_lo": 1.0, "breakeven_lo": 0.972037}})
    check("8/8 wins but n=8 < 300 -> POPULATION-BLOCKED", v == "POPULATION-BLOCKED")
    v, _ = classify(300, {"ci_lo": 0.99, "breakeven": 0.953325}, {})
    check("n=300, pooled CI lo 0.99 > be 0.9533 -> PROMOTE-CANDIDATE", v == "PROMOTE-CANDIDATE")
    v, _ = classify(300, {"ci_lo": 0.94, "breakeven": 0.953325},
                    {"0.95-0.96": {"ci_lo": 0.94, "breakeven_lo": 0.953325},
                     "0.97+": {"ci_lo": 0.975, "breakeven_lo": 0.972037}})
    check("n=300, pooled misses but 0.97+ band clears -> PROMOTE-CANDIDATE", v == "PROMOTE-CANDIDATE")
    v, _ = classify(300, {"ci_lo": 0.92, "breakeven": 0.953325},
                    {"0.95-0.96": {"ci_lo": 0.92, "breakeven_lo": 0.953325}})
    check("n=300, no band clears -> DROP", v == "DROP")

    # 8. settlement join: winner token id decides the side, unresolved is NOT a loss
    truth = {"tokens": [["A", "Up", False], ["B", "Down", True]]}
    check("winner_token reads the single tokens[].winner", winner_token(truth) == "B")
    check("unsettled (no winner) -> None, never a default side", winner_token({"tokens": [["A", "Up", False], ["B", "Down", False]]}) is None)

    # 9. end to end on a synthetic tree: 1 deciding window of 2 (other starts after expiry)
    with tempfile.TemporaryDirectory() as td:
        ep = 2000
        mid_ok = "btc-updown-5m-%d" % ep
        mid_late = "btc-updown-5m-%d" % (ep + 300)
        mapf = os.path.join(td, "map.jsonl")
        with open(mapf, "w") as f:
            f.write(json.dumps({"marketId": mid_ok, "assetIds": ["tokA", "tokB"]}) + "\n")
            f.write(json.dumps({"marketId": mid_late, "assetIds": ["tokC", "tokD"]}) + "\n")
        d = os.path.join(td, "l2")
        os.makedirs(d)
        _mk_l2(os.path.join(d, "tokA.jsonl"), [{"ts": (ep + 180) * 1000, "bids": [["0.02", 5]], "asks": [["0.04", 5]]}])
        _mk_l2(os.path.join(d, "tokB.jsonl"), [{"ts": (ep + 180) * 1000, "bids": [["0.95", 5]], "asks": [["0.97", 4]]}])
        # the second window (epoch ep+300) has files but only snapshots AFTER it closed (frac > 1)
        _mk_l2(os.path.join(d, "tokC.jsonl"), [{"ts": (ep + 700) * 1000, "bids": [["0.05", 5]], "asks": [["0.07", 5]]}])
        _mk_l2(os.path.join(d, "tokD.jsonl"), [{"ts": (ep + 700) * 1000, "bids": [["0.93", 5]], "asks": [["0.95", 5]]}])
        wins = load_map_windows(mapf)
        check("load_map_windows reads both btc-updown-5m rows", len(wins) == 2)
        _, pw = build_population(wins, l2_dir=d, fetch=False)
        check("synthetic tree: one window decides, one is files-no-in-window-obs",
              sum(1 for r in pw if r.get("status") == "decided") == 1
              and sum(1 for r in pw if r.get("status") == "files-no-in-window-obs") == 1)
        dec = [r for r in pw if r.get("status") == "decided"][0]
        check("decision is the leader side (tokB, ask 0.97 at frac 0.60)",
              dec["side_token"] == "tokB" and dec["ask"] == 0.97 and abs(dec["frac"] - 0.60) < 1e-9)

    print("\nSELF-TEST: %s (%d checks failed)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


# ---------------------------------------------------------------- report

def fmt_pct(x):
    return "n/a" if x is None else "%.1f%%" % (100.0 * x)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="refetch the venue settlement cache")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", default=None, help="write the artifact here (default data/btc-late-favourite-replay.json)")
    ap.add_argument("--no-fetch", action="store_true", help="skip venue settlement fetch (offline dry run)")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    windows = load_map_windows()
    funnel, per_window = build_population(windows, refresh=args.refresh, fetch=not args.no_fetch)
    if not args.no_fetch:
        save_cache()
    summ = summarize(per_window)
    pooled = summ.get("pooled")
    verdict, reason = classify(summ["settled"], pooled, summ["bands"])

    print("[basis OUTCOME: 'win rate' below = share of deciding btc-updown-5m windows where the token")
    print("  we would have bought at the recorded ask is the VENUE WINNER (clob /markets/<conditionId>")
    print("  tokens[].winner, keyless archive) -- NOT a PnL sign and NOT a last mark; net EV per share")
    print("  = (1 if venue winner else 0) - ask - 0.07*ask*(1-ask); break-even WR = ask + fee(ask);")
    print("  population = data/l2-asset-map.jsonl rows with marketId btc-updown-5m-<epoch>; decision =")
    print("  first in-window observation at >=25% of the window with the book leader (mid>0.5) at ask")
    print("  >= 0.95; clock = the market's own window start (slug epoch), fraction = (ts/1000-epoch)/300;")
    print("  level = ONE WINDOW (one decision per window); window-clustered bootstrap 5,000 draws]")

    print("\nPOPULATION FUNNEL (l2 capture, %s):" % dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"))
    print("  mapped btc-updown-5m windows in data/l2-asset-map.jsonl : %d" % funnel["mapped_windows"])
    print("  both token l2 files present                            : %d" % funnel["both_files"])
    print("  ...with >=1 observation INSIDE the 300s window         : %d (files exist but start after expiry: %d)"
          % (funnel["in_window_obs"], funnel["files_start_after_window"]))
    print("  ...that qualify (leader mid>0.5 at ask>=0.95, frac>=25%%): %d" % funnel["decided"])
    print("  ...settled by the venue                                 : %d" % funnel["settled"])
    print("  accrual by month (mapped / both-files / in-window): "
          + ", ".join("%s %d/%d/%d" % (m, b["mapped"], b["both_files"], b["in_window"])
                      for m, b in sorted(funnel["by_month"].items())))

    if pooled:
        print("\nPOOLED ARM (ask >= 0.95, first qualifying obs per window):")
        print("  n=%d windows, wins %d, win rate %s CI95 [%s, %s]"
              % (pooled["n"], pooled["wins"], fmt_pct(pooled["wr"]), fmt_pct(pooled["ci_lo"]), fmt_pct(pooled["ci_hi"])))
        print("  mean ask %.4f, break-even WR at the cheapest entry %s (mean %s)"
              % (pooled["mean_ask"], fmt_pct(pooled["breakeven"]), fmt_pct(pooled["breakeven_mean"])))
        print("  net EV per share %+.4f CI95 [%+.4f, %+.4f]"
              % (pooled["mut"], pooled["ev_ci_lo"], pooled["ev_ci_hi"]))
        print("  exact one-sided 95%% Clopper-Pearson lower bound on win rate %s (bootstrap CI on a"
              " small all-wins sample is uninformative about the tail)" % fmt_pct(pooled.get("cp_lo")))

    print("\nBY ASK BAND:")
    for lab in [b[2] for b in ASK_BANDS]:
        b = summ["bands"].get(lab) or {"n": 0}
        if b.get("n"):
            print("  ask %-8s n=%d wins %d win rate %s CI95 [%s, %s] break-even(lo) %s net EV/share %+.4f"
                  % (lab, b["n"], b["wins"], fmt_pct(b["wr"]), fmt_pct(b["ci_lo"]), fmt_pct(b["ci_hi"]),
                     fmt_pct(b["breakeven_lo"]), b["mut"]))
        else:
            print("  ask %-8s n=0" % lab)

    print("\nBY WINDOW-FRACTION BAND:")
    for lab in [b[2] for b in FRAC_BANDS]:
        b = summ["frac_bands"].get(lab) or {"n": 0}
        if b.get("n"):
            print("  frac %-9s n=%d wins %d win rate %s net EV/share %+.4f"
                  % (lab, b["n"], b["wins"], fmt_pct(b["wr"]), b["mut"]))
        else:
            print("  frac %-9s n=0" % lab)

    print("\nPER-WINDOW DECISIONS:")
    for r in per_window:
        if r.get("status") != "decided":
            continue
        print("  %s frac %.3f (%s) side %d ask %.2f size %8.1f mid %.3f breakeven %s -> %s net %+.4f"
              % (r["marketId"], r["frac"], r["frac_band"], r["side"], r["ask"], r["ask_size"] or 0.0,
                 r["mid"], fmt_pct(r["breakeven"]),
                 ("WON" if r.get("won") else ("LOST" if r.get("settled") else "UNSETTLED")),
                 r.get("net_ev", float("nan"))))

    print("\nVERDICT: %s — %s" % (verdict, reason))
    print("Pre-registered floor: n >= %d windows before any read is quoted; decision deadline %s."
          % (MIN_N, DECISION_BY))

    artifact = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "card": "research-approved-reads-execution (RESULT 4/4, polymarket-algos)",
        "prereg": "drafts/asset-audit-polymarket-algos-20261126.md section 6",
        "basis": {
            "population": "data/l2-asset-map.jsonl rows with marketId btc-updown-5m-<epoch>; both token l2 files present; decision = first in-window observation at >=25% of the window with the book leader (mid>0.5) at ask >= 0.95",
            "clock": "the market's own window start (slug epoch); fraction = (obs.ts/1000 - epoch)/300; obs ts from the l2 recorder",
            "level": "one window (one decision per window)",
            "settlement": "clob.polymarket.com/markets/<conditionId> tokens[].winner (keyless archive), conditionId from gamma /events?slug=<marketId>; never a PnL sign",
            "fee": "rate*p*(1-p), rate 0.07 (crypto taker, src/lib/fee.ts), p = recorded best ask",
            "bootstrap": "window-clustered, 5000 draws, seed 7",
        },
        "constants": {"fee_rate": FEE_RATE, "window_s": WINDOW_S, "lead_frac": LEAD_FRAC,
                      "ask_floor": ASK_FLOOR, "min_n": MIN_N, "decision_by": DECISION_BY,
                      "breakeven_at_095": breakeven_wr(0.95), "breakeven_at_097": breakeven_wr(0.97)},
        "funnel": funnel,
        "summary": summ,
        "verdict": verdict,
        "verdict_reason": reason,
        "per_window": per_window,
    }
    outp = args.json or OUT_FILE
    tmp = outp + ".tmp"
    with open(tmp, "w") as f:
        json.dump(artifact, f, indent=1, sort_keys=True)
    os.replace(tmp, outp)
    print("\nartifact: %s" % os.path.relpath(outp, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
