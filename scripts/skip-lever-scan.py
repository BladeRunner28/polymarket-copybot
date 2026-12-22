#!/usr/bin/env python3
"""skip-lever-scan — the big-N lever scan on the REFUSED population (skip + watchlist).

WHY THIS EXISTS
  scripts/c200-lever-scan.py scans the FILLED book: it can only see candidates our rules let
  through, so it can never say whether a refusal was right. scripts/refusal-counterfactual.py
  prices refusals but only since the live era (21,600 rows) and only by price band. This scans
  the whole refusal population (351,299 skip + 36,484 watchlist rows) on every axis the DB
  carries and asks the only two questions that matter:
    (a) would any class of refused candidate have made money?
    (b) which refusal rule is costing flow?

READ-ONLY. Writes data/skip-lever-scan.json. It never writes a RuleSet and never raises an
approval ask.

METHOD (deliberately the same basis as refusal-counterfactual.py so the two artefacts are
comparable and no reader has to hold two definitions in their head)
  - Counterfactual: back the refused candidate at its entry price, hold to settlement, pay 1 on
    a win else 0. Per-unit PnL = (1-p) on a win, -p on a loss. Break-even hit rate = mean price.
  - excess_pp = (hit% - mean price%) x 100 — the price-normalised selection edge, independent
    of stake size. A band's mean price IS its break-even hit rate, so "excess" is not a
    comparison to the crowd, it is a comparison to the price we would have paid.
  - Outcome truth: the venue's own winner flag in data/.clob-truth-raw/<conditionId>.json
    (decisive = exactly one winner AND at least one loser). Labels compared case-insensitively
    (our YES/NO/team name vs the venue's Yes/No/team name) — a raw == scores every settled
    refusal as a loss.
  - Uncertainty: 90% CLUSTER bootstrap over marketId, 400 draws (same as c200-lever-scan.py).
    The legs of one market are not independent draws; row counts overstate the evidence, so
    distinct_markets is reported next to every n and quote the smaller number.
  - Price basis: DecisionJournal.priceAtDecision when present (21,021 rows), else
    ObservedTrade.detectedPrice (366,762 rows). The two agree to a mean |diff| of 0.0003 on the
    21,021 rows that carry both, so the fallback is a measurement, not a guess. Each cell
    reports what share of its rows came from the recorded decision price.

WHAT THIS DOES NOT MODEL (read a positive result as an UPPER BOUND, a negative one as evidence
the filter was right)
  - Fill probability. A refused candidate we then chased might never have filled; the unfilled
    population is exactly the class this book has repeatedly mis-credited.
  - Fees, spread crossing, exit timing. Hold-to-settlement is the cleanest SELECTION basis: it
    tests whether the candidate was a good bet, not whether our exit policy was good.
  - Capacity. `pnl` below is per-ONE-SHARE counterfactual PnL summed over the cell, ROI is on
    the sum of prices paid. It is a selection ledger, not a size proposal.

USAGE   python3 scripts/skip-lever-scan.py            (numpy used if importable, else pure python)
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
TRUTH_DIR = os.path.join(ROOT, "data", ".clob-truth-raw")
OUT = os.path.join(ROOT, "data", "skip-lever-scan.json")

try:  # optional: numpy only speeds the bootstrap up, it changes no number
    import numpy as np
except Exception:  # pragma: no cover
    np = None

MIN_N_CELL = 30        # a cell must have this many rows before it is printed at all
MIN_N_VERDICT = 100    # a cell must have this many rows before it can be called WRONG/RIGHT
MIN_MKTS_VERDICT = 25  # ...and this many distinct markets, because the CI is CLUSTERED over markets
MIN_ABS_EXCESS_PP = 2.0  # a call needs at least a 2pp price-normalised edge
CLUSTER_DRAWS = 400
CLUSTER_SEED = 7

BANDS = [(0.00, 0.05), (0.05, 0.20), (0.20, 0.40), (0.40, 0.60),
         (0.60, 0.80), (0.80, 0.90), (0.90, 1.01)]

# Refusal reason -> the RuleSet field that would have to move to admit the candidate.
# Keyed on substrings of the free-text risksJson entries the engine actually wrote (86 distinct
# shapes exist in the refusal population; the shapes below cover the tail that matters).
# A shape that matches nothing lands in "other" and is reported as unattributed, not hidden.
REASON_RULES = [
    ("drift gate (moved against us)", ("drifted",), "maxPriceDrift / longshotDriftCap"),
    ("band skip", ("band skip",), "c200SkipBandRange / standardSkipBandRange"),
    ("blacklist category", ("blacklist",), "c200Blacklist / standardBlacklist"),
    ("near certainty price", ("near certainty",), "maxEntryPrice (c200MaxEntryPrice / standardMaxEntryPrice)"),
    ("high-entry cap", ("high-entry cap",), "c200MaxEntryPrice / standardMaxEntryPrice"),
    ("confidence floor", ("< min", "confidence"), "minConfidence / longshotMinConfidence"),
    ("confidence floor", ("confidence", "< min"), "minConfidence / longshotMinConfidence"),
    ("confidence floor (long-shot)", ("long-shot floor",), "longshotMinConfidence / longshotMinCopyScore"),
    ("time-to-resolution floor", ("resolves in", "< min"), "minTimeToResolutionHours"),
    ("very long time to resolution", ("very long time to resolution",), "c200MaxTimeToResolutionHours"),
    ("liquidity floor", ("liquidity",), "minLiquidity"),
    ("spread cap", ("spread", "> max"), "maxSpread"),
    ("spread eats into edge", ("spread eats",), "maxSpread"),
    ("wallet daily copy cap", ("wallet daily copy cap",), "maxCopiesPerWalletPerDay"),
    ("coalesce / dedupe", ("coalesced",), "maxMarketLegsPerMarketId (dedupe)"),
    ("kelly no-edge", ("kelly no-edge",), "kellyEnabled / kellyMinEdgePct"),
    ("gross exposure cap", ("gross exposure cap",), "maxGrossExposureUsd"),
    ("hour blackout", ("hour blackout",), "hour blackout window (no field in v79 rulesJson)"),
    ("drawdown gate", ("drawdown gate",), "maxDrawdownPct"),
    ("daily loss limit", ("daily loss limit",), "dailyLossLimitUsd"),
    ("market-slug cap", ("market-slug cap",), "maxMarketSlugPositions"),
    ("per-cycle copy cap", ("per-cycle copy cap",), "maxCopiesPerCycle"),
    ("per-wallet notional cap", ("per-wallet cap",), "maxWalletNotionalPctOfCap"),
    ("short-TTR copy cap", ("short-ttr lane copy cap",), "shortTtrMaxCopiesPerCycle"),
    ("score-but-late drift", ("but drift",), "highScoreMaxDrift / longshotDriftPct"),
    ("premium overlay", ("premium",), "premiumOverlayEnabled / premiumOverlayK"),
    ("wallet quality floor", ("wallet score", "< min"), "minWalletGlobalScore"),
    ("mean-reversion risk", ("mean reversion",), "mean-reversion gate (no field in v79 rulesJson)"),
    ("regulatory sentiment cap", ("regulatory sentiment",), "regulatoryScoreCap"),
    ("copyScore floor", ("not clean enough",), "minCopyScore"),
    ("relabelled copy->skip (no gate)", ("relabelled copy",), "none — bookkeeping row, not a refusal"),
    ("lane note (short-ttr lane)", ("short-ttr lane (relaxed",), "shortTtrMinCopyScore / shortTtrMaxDrift"),
]


def band_of(p: float) -> str:
    for lo, hi in BANDS:
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "out-of-range"


def score_bucket(cs) -> str:
    if cs is None:
        return "noscore"
    if cs < 35:
        return "<35"
    if cs < 60:
        return "35-60"
    if cs < 70:
        return "60-70"
    if cs < 80:
        return "70-80"
    return "80+"


def norm_outcome(x):
    if x is None:
        return None
    return re.sub(r"\s+", " ", str(x)).strip().lower()


def reason_classes(risks_json: str):
    """Return (classes, sample_text). classes=[] means unattributable."""
    try:
        risks = json.loads(risks_json or "[]")
    except Exception:
        return ([], None)
    out = []
    sample = None
    for x in risks:
        t = str(x)
        tl = t.lower()
        hit = None
        for label, keys, _field in REASON_RULES:
            if all(k in tl for k in keys):
                hit = label
                break
        if hit:
            if hit not in out:
                out.append(hit)
            if sample is None:
                sample = t[:180]
    return (out, sample)


REASON_FIELD = {label: field for label, _keys, field in REASON_RULES}

# Which RuleSet field admits a refused candidate in each price band. The band cells carry no
# reason string of their own, so the admission field has to be named from the band it sits in.
# (v79 active rule set; read off rulesJson.)
BAND_FIELD = {
    "0.00-0.05": "longshotMinCopyScore(70) / longshotMinConfidence(0.55) / c200LongshotBandFloor(0.05) / maxConcurrentLongshotPctOfNetWorth(20)",
    "0.05-0.20": "longshotMinCopyScore(70) / longshotMinConfidence(0.55) / c200MainPathMinEntryPrice(0.2) / longshotDriftPct(0.08)",
    "0.20-0.40": "c200MainPathMinEntryPrice(0.2) is the floor being hit — relax it, or minCopyScore(80) / minConfidence(0.7) on the main path",
    "0.40-0.60": "c200SkipBandRange / standardSkipBandRange ('0.4-0.6')",
    "0.60-0.80": "c200MaxEntryPrice(0.8) / standardMaxEntryPrice(0.85) / c200BandSizeFactorRange('0.6-0.8')",
    "0.80-0.90": "c200MaxEntryPrice(0.8) / standardMaxEntryPrice(0.85)",
    "0.90-1.01": "maxEntryPrice(0.95) near-certainty gate",
}


def drift_of(rj):
    """The drift gate writes the move it measured. That number is the price-basis error: the
    recorded entry price is the PRE-drift price, so a counterfactual taken at it is not a price
    anyone could have paid. Returns (magnitude, moved_against_us) or None."""
    m = re.search(r"price drifted ([0-9.]+)( against us)?", rj or "")
    if not m:
        return None
    return (float(m.group(1)), bool(m.group(2)))


def drift_price_basis_check(cand):
    """Re-price the drift-gate candidates at the price the gate itself measured as current."""
    out = []
    for lo, hi in BANDS:
        sub = [r for r in cand if lo <= r["px"] < hi and r["drift"] is not None]
        if not sub:
            continue
        hit = sum(r["win"] for r in sub) / len(sub)
        px = sum(r["px"] for r in sub) / len(sub)
        adj = [min(0.99, r["px"] + r["drift"][0]) if r["drift"][1]
               else max(0.001, r["px"] - r["drift"][0]) for r in sub]
        px_adj = sum(adj) / len(adj)
        adv = [r for r in sub if r["drift"][1]]
        fav = [r for r in sub if not r["drift"][1]]
        adv_x = None
        if adv:
            h2 = sum(r["win"] for r in adv) / len(adv)
            p2 = sum(min(0.99, r["px"] + r["drift"][0]) for r in adv) / len(adv)
            adv_x = round(100 * (h2 - p2), 2)
        out.append({
            "band": f"{lo:.2f}-{hi:.2f}", "n": len(sub),
            "n_against_us": len(adv), "n_in_favour": len(fav),
            "win_pct": round(100 * hit, 2),
            "mean_entry_px": round(px, 4),
            "mean_entry_px_drift_corrected": round(px_adj, 4),
            "excess_pp": round(100 * (hit - px), 2),
            "excess_pp_drift_corrected": round(100 * (hit - px_adj), 2),
            "excess_pp_against_us_only_corrected": adv_x,
        })
    return out



def load_truth():
    """conditionId -> {'winner': name|None, 'decisive': bool, 'closed': bool}"""
    truth = {}
    if not os.path.isdir(TRUTH_DIR):
        return truth
    for name in os.listdir(TRUTH_DIR):
        if not name.endswith(".json"):
            continue
        cid = name[:-5].lower()
        try:
            with open(os.path.join(TRUTH_DIR, name)) as fh:
                j = json.load(fh)
        except Exception:
            continue
        toks = j.get("tokens") or []
        winners = [t.get("outcome") for t in toks if t.get("winner") is True]
        losers = [t.get("outcome") for t in toks if t.get("winner") is False]
        truth[cid] = {
            "winner": winners[0] if len(winners) == 1 else None,
            "decisive": bool(winners) and bool(losers),
            "closed": bool(j.get("closed")),
        }
    return truth


def boot_ci90_cluster(rows, draws=CLUSTER_DRAWS, seed=CLUSTER_SEED):
    """90% cluster bootstrap over marketId. rows = [(marketId, excess)] -> (lo, hi) or (None, None)."""
    agg = {}
    for m, e in rows:
        a = agg.get(m)
        if a is None:
            agg[m] = [e, 1]
        else:
            a[0] += e
            a[1] += 1
    if not agg:
        return (None, None)
    sums = [a[0] for a in agg.values()]
    cnts = [a[1] for a in agg.values()]
    C = len(sums)
    if C < 2:
        return (None, None)
    rng = random.Random(seed)
    means = []
    if np is not None:
        ns = np.asarray(sums, dtype=float)
        nc = np.asarray(cnts, dtype=float)
        for _ in range(draws):
            idx = np.random.default_rng(rng.randrange(1 << 30)).integers(0, C, C)
            means.append(float(ns[idx].sum() / nc[idx].sum()))
    else:
        for _ in range(draws):
            s = 0.0
            c = 0
            for _i in range(C):
                k = rng.randrange(C)
                s += sums[k]
                c += cnts[k]
            means.append(s / c)
    means.sort()
    return (means[int(0.05 * draws)], means[int(0.95 * draws) - 1])


AXES = [
    ("band", lambda r: r["band"], MIN_N_CELL),
    ("band_x_score", lambda r: f"{r['band']} | {r['score']}", MIN_N_CELL),
    ("band_x_cat", lambda r: f"{r['band']} | {r['cat']}", MIN_N_CELL),
    ("band_x_version", lambda r: f"{r['band']} | v{r['ver']}", MIN_N_CELL),
    ("band_x_reason", lambda r: f"{r['band']} | {r['reason']}", MIN_N_CELL),
    ("reason", lambda r: r["reason"], MIN_N_CELL),
    ("score_x_cat", lambda r: f"{r['score']} | {r['cat']}", MIN_N_CELL),
    ("reason_x_cat", lambda r: f"{r['reason']} | {r['cat']}", MIN_N_CELL),
    ("band_x_decision", lambda r: f"{r['band']} | {r['dec']}", MIN_N_CELL),
    ("band_x_score_x_cat", lambda r: f"{r['band']} | {r['score']} | {r['cat']}", MIN_N_VERDICT),
]


def summarise(dim, key, legs):
    n = len(legs)
    wins = sum(x["win"] for x in legs)
    px = sum(x["px"] for x in legs)
    pnl = sum(x["pnl"] for x in legs)
    hit = wins / n
    mean_px = px / n
    excess = hit - mean_px
    lo, hi = boot_ci90_cluster([(x["mkt"], x["excess"]) for x in legs])
    markets = len({x["mkt"] for x in legs})
    return {
        "dim": dim,
        "cell": key,
        "n": n,
        "distinct_markets": markets,
        "rows_per_market": round(n / markets, 2) if markets else None,
        "distinct_wallets": len({x["w"] for x in legs if x["w"]}),
        "win_pct": round(100 * hit, 2),
        "mean_entry_px": round(mean_px, 4),
        "excess_pp": round(100 * excess, 2),
        "excess_ci90_pp": [round(100 * lo, 2) if lo is not None else None,
                           round(100 * hi, 2) if hi is not None else None],
        "pnl_per_share": round(pnl, 2),          # 1 share per leg, counterfactual
        "roi_pct": round(100 * pnl / px, 2) if px else None,
        "px_from_decision_pct": round(100 * sum(x["rec"] for x in legs) / n, 1),
    }


def scan(legs, min_mkts_verdict=MIN_MKTS_VERDICT):
    """Run every axis over a leg population; return (cells, verdict_wrong, verdict_right)."""
    cells_out = {}
    wrong, right = [], []
    for dim, keyfn, min_n in AXES:
        buckets = defaultdict(list)
        for r in legs:
            buckets[keyfn(r)].append(r)
        rowsout = []
        for key, ls in buckets.items():
            if len(ls) < min_n:
                continue
            rowsout.append(summarise(dim, key, ls))
        rowsout.sort(key=lambda c: -abs(c["excess_pp"]))
        cells_out[dim] = rowsout
        for c in rowsout:
            lo, hi = c["excess_ci90_pp"]
            if c["n"] < MIN_N_VERDICT or c["distinct_markets"] < min_mkts_verdict:
                continue
            if lo is None or abs(c["excess_pp"]) < MIN_ABS_EXCESS_PP:
                continue
            if lo > 0:
                wrong.append(c)
            elif hi < 0:
                right.append(c)
    wrong.sort(key=lambda c: -c["excess_pp"])
    right.sort(key=lambda c: c["excess_pp"])
    return cells_out, wrong, right


def dedupe_candidates(legs):
    """One row per distinct CANDIDATE = (wallet, marketId, outcome), earliest refusal kept.

    The refusal population repeats a candidate every cycle the gate declines it, so a market can
    carry 100+ skip rows for the same wallet/outcome. Row-weighted excess then measures how OFTEN
    we refused, not what the class would have PAID. A lever has to be judged on distinct
    candidates; the row-weighted pass is kept only as a flow-cost read.
    """
    seen = {}
    for r in legs:
        k = (r["w"], r["mkt"], r["oc"])
        prev = seen.get(k)
        if prev is None or (r["at"] or 0) < (prev["at"] or 0):
            seen[k] = r
    return list(seen.values())


def main() -> int:
    t0 = time.time()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = con.execute(
        """
        SELECT d.decision, d.marketId, d.priceAtDecision, d.copyScore, d.ruleSetVersion,
               d.risksJson, d.alreadyDecidedAtEntry, d.createdAt,
               o.conditionId, o.outcome, o.walletAddress, o.detectedPrice,
               COALESCE(o.marketCategoryClass, o.marketCategory, 'unknown') cat
        FROM DecisionJournal d
        LEFT JOIN ObservedTrade o ON o.id = d.observedTradeId
        WHERE d.decision IN ('skip','watchlist') AND COALESCE(d.isDemo,0)=0
        """
    ).fetchall()
    con.close()
    truth = load_truth()
    funnel = {
        "refusal_rows_in_db": len(rows),
        "truth_markets_loaded": len(truth),
        "dropped_no_conditionId": 0,
        "dropped_no_truth_file": 0,
        "dropped_truth_not_decisive": 0,
        "dropped_no_usable_price": 0,
        "dropped_no_outcome_label": 0,
        "dropped_already_decided_at_entry": 0,
        "kept": 0,
    }

    legs = []
    for (dec, mkt, pad, cs, ver, rj, already, at, cid, oc, w, dpx, cat) in rows:
        cid = (cid or "").lower()
        if not cid:
            funnel["dropped_no_conditionId"] += 1
            continue
        t = truth.get(cid)
        if not t:
            funnel["dropped_no_truth_file"] += 1
            continue
        if not t["decisive"] or t["winner"] is None:
            funnel["dropped_truth_not_decisive"] += 1
            continue
        p = pad if pad is not None else dpx
        if p is None or not (0.0 < float(p) < 1.0):
            funnel["dropped_no_usable_price"] += 1
            continue
        p = float(p)
        if already:
            funnel["dropped_already_decided_at_entry"] += 1
            continue
        our = norm_outcome(oc)
        win_lbl = norm_outcome(t["winner"])
        if our is None or win_lbl is None:
            funnel["dropped_no_outcome_label"] += 1
            continue
        won = our == win_lbl
        classes, _sample = reason_classes(rj)
        reason = classes[0] if len(classes) == 1 else ("multi-gate" if classes else "unattributed")
        legs.append({
            "mkt": mkt, "px": p, "win": 1 if won else 0,
            "pnl": (1.0 - p) if won else (-p),
            "excess": (1.0 if won else 0.0) - p,
            "band": band_of(p), "score": score_bucket(cs),
            "cat": cat or "unknown", "ver": ver if ver is not None else "none",
            "reason": reason, "w": w, "oc": our, "dec": dec, "at": at,
            "drift": drift_of(rj),
            "rec": 1 if pad is not None else 0,
        })
    funnel["kept"] = len(legs)
    cand = dedupe_candidates(legs)
    funnel["distinct_candidates"] = len(cand)
    print(f"refusal rows {funnel['refusal_rows_in_db']:,} -> kept {len(legs):,} rows "
          f"-> {len(cand):,} distinct candidates (truth markets {len(truth):,})  [{time.time()-t0:.1f}s]")
    print("funnel: " + json.dumps({k: v for k, v in funnel.items() if k != 'kept'}))

    # verdicts are drawn from the DISTINCT-CANDIDATE population only: repetition must not create
    # a lever. The row-weighted cells are published alongside as a flow-cost read.
    cells_cand, verdict_wrong, verdict_right = scan(cand, MIN_MKTS_VERDICT)
    cells_rows, _, _ = scan(legs, 10 ** 9)  # min_mkts unreachable -> no verdicts from repetition

    overall = summarise("all", "all refusals (kept rows)", legs)
    overall_cand = summarise("all", "all distinct candidates", cand)
    by_dec = {}
    for d in ("skip", "watchlist"):
        sub = [x for x in legs if x["dec"] == d]
        if sub:
            by_dec[d] = summarise("decision", d, sub)
        subc = [x for x in cand if x["dec"] == d]
        if subc:
            by_dec[d + "_distinct_candidates"] = summarise("decision", d, subc)

    # coverage: is the outcome data missing at random, or is an entire price band missing?
    # (a band that is under-covered makes every cell in it a statement about the covered slice)
    cov = {}
    for (dec, mkt, pad, cs, ver, rj, already, at, cid, oc, w, dpx, cat) in rows:
        p = pad if pad is not None else dpx
        if p is None or not (0.0 < float(p) < 1.0):
            continue
        b = band_of(float(p))
        a = cov.setdefault(b, {"covered_rows": 0, "uncovered_rows": 0})
        if cid and cid.lower() in truth:
            a["covered_rows"] += 1
        else:
            a["uncovered_rows"] += 1
    tc = sum(v["covered_rows"] for v in cov.values()) or 1
    tu = sum(v["uncovered_rows"] for v in cov.values()) or 1
    coverage_by_band = [
        {"band": f"{lo:.2f}-{hi:.2f}",
         "covered_rows": cov.get(f"{lo:.2f}-{hi:.2f}", {}).get("covered_rows", 0),
         "uncovered_rows": cov.get(f"{lo:.2f}-{hi:.2f}", {}).get("uncovered_rows", 0),
         "covered_pct_of_covered": round(100 * cov.get(f"{lo:.2f}-{hi:.2f}", {}).get("covered_rows", 0) / tc, 1),
         "uncovered_pct_of_uncovered": round(100 * cov.get(f"{lo:.2f}-{hi:.2f}", {}).get("uncovered_rows", 0) / tu, 1)}
        for lo, hi in BANDS
    ]

    doc = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "generator": "scripts/skip-lever-scan.py",
        "basis": (
            "Hold-to-settlement counterfactual on REFUSED candidates: back at the entry price we "
            "recorded, pay 1 on a win else 0, per-unit PnL = (1-p)/-p. excess_pp = (hit% - mean "
            "entry price%) = price-normalised selection edge; mean price IS the break-even hit "
            "rate. Outcome truth = the venue winner flag in data/.clob-truth-raw (decisive = one "
            "winner and at least one loser), labels compared case-insensitively. NO fill, fee, "
            "spread or exit modelling: a positive cell is an UPPER BOUND on what the refusal "
            "costs, a negative cell is evidence the refusal was right."
        ),
        "method": {
            "cluster": "marketId", "draws": CLUSTER_DRAWS, "ci": 0.90,
            "min_n_cell": MIN_N_CELL, "min_n_verdict": MIN_N_VERDICT,
            "min_distinct_markets_verdict": MIN_MKTS_VERDICT,
            "min_abs_excess_pp": MIN_ABS_EXCESS_PP,
            "price_basis": "priceAtDecision if present else detectedPrice (mean |diff| 0.0003)",
            "verdict_population": "distinct candidates = one row per (wallet, marketId, outcome), earliest refusal",
            "bootstrap_impl": "numpy" if np is not None else "pure-python",
        },
        "funnel": funnel,
        "overall_rows": overall,
        "overall_distinct_candidates": overall_cand,
        "by_decision": by_dec,
        "reason_to_ruleset_field": REASON_FIELD,
        "band_to_ruleset_field": BAND_FIELD,
        "coverage_by_price_band": coverage_by_band,
        "drift_price_basis_check": drift_price_basis_check(cand),
        "verdict_wrong": verdict_wrong,
        "verdict_right": verdict_right,
        "cells_distinct_candidates": cells_cand,
        "cells_rows": cells_rows,
        "note": (
            "verdict_wrong = positive excess_pp, 90% market-clustered CI excluding zero, n>=100 and "
            ">=25 distinct markets, on DISTINCT CANDIDATES (one row per wallet/market/outcome). "
            "A verdict here is a HYPOTHESIS about a filter, not a lever: the forward read decides. "
            "cells_rows is row-weighted and therefore measures how OFTEN a gate fired, not what "
            "the class would have paid — never quote it as an edge."
        ),
    }
    with open(OUT, "w") as fh:
        json.dump(doc, fh, indent=1)

    print("[basis OUTCOME: win = venue winner flag in data/.clob-truth-raw, hold-to-settlement, "
          "refused (skip+watchlist) candidates]")

    def _print(tag, c):
        print(f"  {tag} {c['dim']:<20} {c['cell']:<44} n={c['n']:<6} mkts={c['distinct_markets']:<5} "
              f"win={c['win_pct']:<6} px={c['mean_entry_px']:<7} ex={c['excess_pp']:+6.2f}pp "
              f"CI{c['excess_ci90_pp']} pnl={c['pnl_per_share']:>9} ROI={c['roi_pct']}%")

    print()
    for nm, o in (("ROWS", overall), ("CANDIDATES", overall_cand)):
        print(f"OVERALL {nm}: n={o['n']:,} mkts={o['distinct_markets']:,} win={o['win_pct']}% "
              f"px={o['mean_entry_px']} excess={o['excess_pp']:+}pp CI{o['excess_ci90_pp']} "
              f"pnl/share={o['pnl_per_share']} ROI={o['roi_pct']}%")
    print(f"cells scanned: candidates={sum(len(v) for v in cells_cand.values())} "
          f"rows={sum(len(v) for v in cells_rows.values())}")
    print(f"WRONG-looking cells: {len(verdict_wrong)}   RIGHT-looking cells: {len(verdict_right)}")
    for c in verdict_wrong[:15]:
        _print("WRONG", c)
    for c in verdict_right[:10]:
        _print("RIGHT", c)
    print(f"\nwrote {OUT}  [{time.time()-t0:.1f}s]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
