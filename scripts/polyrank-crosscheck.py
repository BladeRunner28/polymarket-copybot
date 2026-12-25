#!/usr/bin/env python3
"""polyrank-crosscheck — cross-check the wallet-rank shadow ordering against PolyRank's public read.

WHY (approved read: drafts/asset-audit-polyrank-mcp-20261116.md REC; bulk-approved 2026-12-01T16:21Z;
roadmap card `research-approved-reads-execution` RESULT 3/4, 2026-12-20):

  hypothesis    our shrunk-arm band-excess ordering of wallets and PolyRank's public
                composite/calibration rank agree materially on the wallets both cover.
  measurement   read-only, keyless: GET https://api.polyrank.app/v1/public/trader/<address> and
                .../trader/<address>/calibration for the shadow arm's pre-registered population
                (`~25-54 wallets with n_eff >= 8` = the hard_q admitted set, 54 today), then
                Spearman rho between our shrunk-arm ordering and their public composite rank;
                bootstrap 95% CI resampling WALLETS (the unit of the pair; no market-cluster
                structure exists on the vendor side).
  decision rule rho >= 0.5 with a bootstrap 95% CI excluding 0 -> keep PolyRank as a standing
                corroboration source and cite it in the shadow verdict; else record "no external
                agreement" and drop the source from the queue. A disagreement refutes neither arm.
  post-hoc      the 10-bin calibration diagram is the ONLY read the vendor returns for every
                wallet; two statistics are derived from it and reported as POST-HOC (not
                pre-registered): `brier` (forecast accuracy, lower better) and `excess`
                (N-weighted mean(observed_rate - predicted_mean), the price-normalised share of
                their bets that resolved better than their own prices implied). `brier` is
                measured to be a PRICE-LEVEL ARTIFACT here (corr(brier, mean price) ~ -0.86:
                a wallet that only buys near-certainties gets Brier ~ 0 by construction), so the
                price-normalised `excess` is the comparable read and `brier` is reported beside it
                with the confound measured, not hidden.

WHAT THE VENDOR ACTUALLY EXPOSES (measured on the 54 hard_q wallets, 2026-12-20):
  * composite_score / rank are PRESENT on 6 of 54; the other 48 return
    score_absent = {"reason":"filters","cohort":954} -- the public leaderboard filters on
    Min resolved markets 50, Min lifetime volume $10,000, Min realized P&L $500, Min profit
    factor 1.05, Active within 30d, Top 20% Brier skill, Top 35% hit rate vs implied,
    Median entry price >= 0.03 (definition block on GET /v1/public/leaderboard).
    Coverage is therefore 11.1% of our elite set BY CONSTRUCTION of their filter, not of ours.
  * the calibration diagram returns for all 54 (n_total 22 .. 85,520, median 1,738).

READ-ONLY: no DB, no rule, no lane, no dependency. Network only with --fetch (cached otherwise).

Usage:
  python3 scripts/polyrank-crosscheck.py            # score from the cached raw pulls
  python3 scripts/polyrank-crosscheck.py --fetch    # refresh the raw pulls, then score
  python3 scripts/polyrank-crosscheck.py --self-test
  python3 scripts/polyrank-crosscheck.py --json out.json
"""
import argparse
import datetime as dt
import json
import os
import random
import statistics
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHADOW = os.path.join(ROOT, "data", "wallet-rank-shadow.json")
RAW = os.path.join(ROOT, "data", "polyrank-crosscheck-raw.json")
OUT = os.path.join(ROOT, "data", "polyrank-crosscheck.json")
BASE = "https://api.polyrank.app/v1/public/trader/"
UA = {"User-Agent": "medusa-copybot/1.0", "Accept": "application/json"}
RHO_BAR = 0.5
BOOT_DRAWS = 5000
BOOT_SEED = 20261220
CI = 0.95
MIN_N_SUBSET = 500


def fetch_raw(wallets, sleep=0.12):
    """Keyless GET of the public trader record + 10-bin calibration diagram per wallet."""
    out = {"fetched_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "trader": {}, "calibration": {}}
    for w in wallets:
        for kind, path in (("trader", w), ("calibration", w + "/calibration")):
            req = urllib.request.Request(BASE + path, headers=UA)
            try:
                with urllib.request.urlopen(req, timeout=25) as r:
                    out[kind][w] = json.loads(r.read())
            except Exception as e:  # recorded, never silently skipped
                out[kind][w] = {"error": str(e)}
            time.sleep(sleep)
    return out


def rank_positions(xs):
    """1-based average ranks (ties averaged)."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def pearson(a, b):
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va == 0 or vb == 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (va * vb) ** 0.5


def spearman(a, b):
    return pearson(rank_positions(a), rank_positions(b))


def boot_ci(a, b, draws=BOOT_DRAWS, seed=BOOT_SEED):
    """95% percentile CI on Spearman rho, resampling WALLETS (the unit of the pair)."""
    n = len(a)
    if n < 3:
        return {"lo": None, "hi": None, "draws": 0, "p_pos": None}
    rng = random.Random(seed)
    vals = []
    for _ in range(draws):
        idx = [rng.randrange(n) for _ in range(n)]
        r = spearman([a[i] for i in idx], [b[i] for i in idx])
        if r is not None:
            vals.append(r)
    if not vals:
        return {"lo": None, "hi": None, "draws": 0, "p_pos": None}
    vals.sort()
    lo = vals[int((1 - CI) / 2 * len(vals))]
    hi = vals[min(len(vals) - 1, int((1 + CI) / 2 * len(vals)))]
    return {"lo": lo, "hi": hi, "draws": len(vals),
            "p_pos": sum(1 for v in vals if v > 0) / len(vals)}


def calib_stats(rec):
    """From a 10-bin reliability diagram: N, brier, mean(observed - predicted), mean price, base rate."""
    bins = (rec or {}).get("bins") or []
    n = sum(int(b.get("n") or 0) for b in bins)
    if n <= 0:
        return None
    s_brier = 0.0
    s_exc = 0.0
    s_p = 0.0
    s_o = 0.0
    for b in bins:
        nb = int(b.get("n") or 0)
        if not nb:
            continue
        p = float(b["predicted_mean"])
        o = float(b["observed_rate"])
        s_brier += nb * (o * (1 - p) ** 2 + (1 - o) * p ** 2)
        s_exc += nb * (o - p)
        s_p += nb * p
        s_o += nb * o
    return {"n": n, "brier": s_brier / n, "excess": s_exc / n,
            "mean_price": s_p / n, "base_rate": s_o / n,
            "nonempty_bins": sum(1 for b in bins if b.get("n"))}


def arm_rho(pairs, invert=False):
    """pairs = [(our_pos, vendor_value)]; our_pos lower is better, vendor lower-better if invert."""
    if len(pairs) < 3:
        return {"n": len(pairs), "rho": None, "ci": {"lo": None, "hi": None, "draws": 0, "p_pos": None}}
    a = [-p[0] for p in pairs]
    b = [(-p[1] if invert else p[1]) for p in pairs]
    r = spearman(a, b)
    return {"n": len(pairs), "rho": r, "ci": boot_ci(a, b)}


def score(shadow, raw):
    hard = list(shadow["arms"]["hard_q"]["wallets"])
    shrunk = list(shadow["arms"]["shrunk"]["wallets"])
    spos = {w: i + 1 for i, w in enumerate(shrunk)}
    trader = raw.get("trader") or {}
    cal = raw.get("calibration") or {}
    absent_reason = {}
    wallets = {}
    for w in hard:
        t = trader.get(w) or {}
        c = calib_stats(cal.get(w))
        if t.get("composite_score") is None:
            reason = ((t.get("score_absent") or {}).get("reason") or t.get("error") or "null")
            absent_reason[reason] = absent_reason.get(reason, 0) + 1
        wallets[w] = {"shrunk_pos": spos.get(w), "composite": t.get("composite_score"),
                      "vendor_rank": t.get("rank"), "calib": c}
    comp_pairs = [(v["shrunk_pos"], v["composite"]) for v in wallets.values()
                  if v["composite"] is not None and v["shrunk_pos"]]
    brier_pairs = [(v["shrunk_pos"], v["calib"]["brier"]) for v in wallets.values()
                   if v["calib"] and v["shrunk_pos"]]
    excess_pairs = [(v["shrunk_pos"], v["calib"]["excess"]) for v in wallets.values()
                    if v["calib"] and v["shrunk_pos"]]
    # N>=500 subset
    big = [w for w, v in wallets.items() if v["calib"] and v["calib"]["n"] >= MIN_N_SUBSET and v["shrunk_pos"]]
    sb = [(wallets[w]["shrunk_pos"], wallets[w]["calib"]["brier"]) for w in big]
    se = [(wallets[w]["shrunk_pos"], wallets[w]["calib"]["excess"]) for w in big]
    prices = [wallets[w]["calib"]["mean_price"] for w in wallets if wallets[w]["calib"]]
    briers = [wallets[w]["calib"]["brier"] for w in wallets if wallets[w]["calib"]]
    res = {
        "population": {"hard_q": len(hard), "shrunk_admitted": len(shrunk),
                       "with_composite": len(comp_pairs), "with_calibration": len(brier_pairs),
                       "composite_absent_reasons": absent_reason,
                       "composite_coverage_pct": round(100.0 * len(comp_pairs) / max(1, len(hard)), 1)},
        "primary_composite": arm_rho(comp_pairs, invert=False),
        "calibration_brier": arm_rho(brier_pairs, invert=True),
        "calibration_excess_posthoc": arm_rho(excess_pairs, invert=False),
        "subset_n500": {"n": len(big),
                        "calibration_brier": arm_rho(sb, invert=True),
                        "calibration_excess_posthoc": arm_rho(se, invert=False)},
        "brier_confound": {"corr_brier_vs_mean_price": pearson(briers, prices) if len(briers) >= 3 else None,
                           "n": len(briers)},
        "per_wallet": wallets,
        "fetched_at": raw.get("fetched_at"),
    }
    return res


def verdict(res):
    """The pre-registered decision rule, applied literally to the PRIMARY arm."""
    p = res["primary_composite"]
    rho, ci = p.get("rho"), p.get("ci") or {}
    if rho is None:
        return {"bar": RHO_BAR, "met": False,
                "why": "primary arm unusable: only %d of %d wallets carry a public composite"
                       % (res["population"]["with_composite"], res["population"]["hard_q"])}
    met = rho >= RHO_BAR and ci.get("lo") is not None and ci["lo"] > 0
    return {"bar": RHO_BAR, "met": bool(met),
            "why": "rho=%.3f, CI [%s, %s] on n=%d" % (rho, ci.get("lo"), ci.get("hi"), p["n"])}


# --------------------------------------------------------------------- self-test
def selftest():
    fails = []

    def chk(name, cond, detail=""):
        print("  %s %s%s" % ("PASS" if cond else "FAIL", name, (" -- " + detail) if detail and not cond else ""))
        if not cond:
            fails.append(name)

    # spearman on a known pair: perfectly monotone -> +1, reversed -> -1
    chk("spearman monotone +1", abs(spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1.0) < 1e-9)
    chk("spearman reversed -1", abs(spearman([1, 2, 3, 4], [40, 30, 20, 10]) + 1.0) < 1e-9)
    chk("spearman ties averaged", abs(spearman([1, 2, 2, 3], [1, 2, 2, 3]) - 1.0) < 1e-9)

    # brier / excess from a 2-bin diagram, hand-computed:
    # bin A: n=10, p=0.2, o=0.5 -> brier term 0.5*(0.64)+0.5*(0.04)=0.34 ; excess 0.3
    # bin B: n=30, p=0.8, o=0.9 -> brier 0.9*0.04+0.1*0.64=0.10 ; excess 0.1
    # N=40: brier = (10*0.34 + 30*0.10)/40 = (3.4+3)/40 = 0.16 ; excess = (10*0.3+30*0.1)/40 = 6/40 = 0.15
    st = calib_stats({"bins": [{"predicted_mean": 0.2, "observed_rate": 0.5, "n": 10},
                               {"predicted_mean": 0.8, "observed_rate": 0.9, "n": 30}]})
    chk("brier arithmetic", abs(st["brier"] - 0.16) < 1e-12, str(st))
    chk("excess arithmetic", abs(st["excess"] - 0.15) < 1e-12, str(st))
    chk("mean price arithmetic", abs(st["mean_price"] - (10 * 0.2 + 30 * 0.8) / 40) < 1e-12)
    chk("empty diagram -> None", calib_stats({"bins": []}) is None)

    # arm_rho sign conventions: our_pos lower better; invert=True for a lower-better vendor metric
    pairs = [(1, 0.01), (2, 0.05), (3, 0.09), (4, 0.20)]
    chk("agree (lower-better) -> +1", abs(arm_rho(pairs, invert=True)["rho"] - 1.0) < 1e-9)
    chk("disagree (lower-better) -> -1", abs(arm_rho([(1, 0.2), (2, 0.09), (3, 0.05), (4, 0.01)], invert=True)["rho"] + 1.0) < 1e-9)
    chk("higher-better composite -> +1", abs(arm_rho([(1, 90), (2, 80), (3, 70), (4, 60)])["rho"] - 1.0) < 1e-9)
    chk("fewer than 3 pairs -> rho None", arm_rho([(1, 0.9), (2, 0.8)])["rho"] is None)

    # a positive but sub-bar rho must NOT pass: (1,90),(2,60),(3,80),(4,70) -> rho = +0.4
    res = {"population": {"with_composite": 4, "hard_q": 54},
           "primary_composite": arm_rho([(1, 90), (2, 60), (3, 80), (4, 70)])}
    v = verdict(res)
    chk("verdict requires the bar (sub-bar rho fails)", v["met"] is False and v["bar"] == 0.5
        and 0 < res["primary_composite"]["rho"] < 0.5, str(res["primary_composite"]))
    # and a NEGATIVE rho with a CI excluding 0 must fail too
    resn = {"population": {"with_composite": 6, "hard_q": 54},
            "primary_composite": arm_rho([(i, 60 + i) for i in range(1, 7)])}
    vn = verdict(resn)
    chk("verdict fails on a negative rho", vn["met"] is False, str(vn))
    res2 = {"population": {"with_composite": 6, "hard_q": 54}, "primary_composite": arm_rho(
        [(i, 100 - i) for i in range(1, 7)])}
    v2 = verdict(res2)
    chk("verdict can go PASS on a clean 6-pair monotone set", v2["met"] is True, str(v2))

    # coverage accounting: a null composite is counted absent, not scored as zero
    sh = {"arms": {"hard_q": {"wallets": ["a", "b", "c", "d"]},
                   "shrunk": {"wallets": ["a", "c", "b", "d"]}}}
    raw = {"trader": {"a": {"composite_score": 90.0, "rank": 1},
                      "b": {"composite_score": None, "score_absent": {"reason": "filters"}},
                      "c": {"composite_score": 70.0, "rank": 30},
                      "d": {"composite_score": 60.0, "rank": 40}},
           "calibration": {w: {"bins": [{"predicted_mean": 0.5, "observed_rate": 0.5, "n": 5}]} for w in "abcd"}}
    r = score(sh, raw)
    chk("null composite excluded from pairs", r["population"]["with_composite"] == 3, str(r["population"]))
    chk("absent reason recorded", r["population"]["composite_absent_reasons"].get("filters") == 1)

    print("SELF-TEST: %s (%d failures)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    if args.self_test:
        sys.exit(selftest())

    shadow = json.load(open(SHADOW))
    if args.fetch:
        raw = fetch_raw(shadow["arms"]["hard_q"]["wallets"])
        json.dump(raw, open(RAW, "w"))
    else:
        if not os.path.exists(RAW):
            sys.exit("no raw cache at %s -- run with --fetch" % RAW)
        raw = json.load(open(RAW))
    res = score(shadow, raw)
    v = verdict(res)
    res["verdict"] = v
    res["generated_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    res["shadow_generated_at"] = shadow.get("generated_at")
    out = args.json or OUT
    json.dump(res, open(out, "w"), indent=1)

    print("[basis OUTCOME: PolyRank public API (api.polyrank.app, keyless), which scores a wallet's "
          "resolved Polymarket bets against the venue outcome; Brier = forecast error of the wallet's "
          "own prices over its resolved book (lower better); excess = mean(observed_rate - predicted_mean), "
          "N-weighted over the 10-bin diagram; population = the wallet-rank shadow's hard_q admitted set "
          "(54 wallets, n_eff>=8, BH q<=0.10, band-excess>0, forward window from shadow_start 2026-11-09T18:13:32Z); "
          "our ordering = shrunk-arm rank position (1 = best); clock = vendor snapshot %s; level = one wallet]"
          % res["fetched_at"])
    pop = res["population"]
    print("POPULATION hard_q=%d  shrunk_admitted=%d  composite_available=%d (%.1f%%)  calibration_available=%d  absent=%s"
          % (pop["hard_q"], pop["shrunk_admitted"], pop["with_composite"], pop["composite_coverage_pct"],
             pop["with_calibration"], pop["composite_absent_reasons"]))
    for name, key, inv in (("PRIMARY composite_score", "primary_composite", False),
                           ("Brier (10-bin, lower better)", "calibration_brier", True),
                           ("excess post-hoc (obs-pred)", "calibration_excess_posthoc", False)):
        a = res[key]
        print("  %-30s n=%3d  rho=%s  CI [%s, %s]  P(>0)=%s"
              % (name, a["n"], ("%.3f" % a["rho"]) if a["rho"] is not None else "n/a",
                 ("%.3f" % a["ci"]["lo"]) if a["ci"]["lo"] is not None else "n/a",
                 ("%.3f" % a["ci"]["hi"]) if a["ci"]["hi"] is not None else "n/a",
                 ("%.2f" % a["ci"]["p_pos"]) if a["ci"]["p_pos"] is not None else "n/a"))
    s = res["subset_n500"]
    print("  SUBSET calibration n>=%d (n=%d): Brier rho=%s  excess rho=%s [OUTCOME basis]"
          % (MIN_N_SUBSET, s["n"],
             ("%.3f" % s["calibration_brier"]["rho"]) if s["calibration_brier"]["rho"] is not None else "n/a",
             ("%.3f" % s["calibration_excess_posthoc"]["rho"]) if s["calibration_excess_posthoc"]["rho"] is not None else "n/a"))
    print("  Brier confound: corr(brier, mean price) = %.3f over n=%d wallets [OUTCOME basis]"
          % (res["brier_confound"]["corr_brier_vs_mean_price"] or 0.0, res["brier_confound"]["n"]))
    print("VERDICT (bar rho>=%.2f, CI excluding 0, primary arm): %s -- %s"
          % (v["bar"], "MET" if v["met"] else "NOT MET", v["why"]))
    print("artifact: %s" % out)


if __name__ == "__main__":
    main()
