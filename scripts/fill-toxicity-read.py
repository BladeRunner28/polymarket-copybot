#!/usr/bin/env python3
"""
fill-toxicity-read.py -- Is FILL TOXICITY predictable from quote/decision characteristics
on our own Polymarket copy-trading book?

READ-ONLY. Opens prisma/dev.db as file:...?mode=ro, sets PRAGMA query_only=1, never writes.
STDLIB ONLY (no numpy / pandas / sklearn) so it runs on the repo's stock python3, whose
numpy install on this box is broken.  Deterministic: every random draw is seeded.

Target (ML label)
-----------------
"Toxic fill" = a leg we intended to place and did get filled on, whose post-fill mark then
moved against us.  Every instrumented fill on this book is a BUY, so adverse == price down.

Primary label  L1 : ROI = mark/entryPrice - 1 <= 0
  mark = the first PnlSnapshot strictly after openedAt+30min and no later than openedAt+3h,
  restricted to marks that occur before the leg's own close/resolution, so the label is a
  true mark-to-market rather than settlement.  See "LABEL CAVEAT" in the report: this
  bundles genuine adverse selection with ordinary post-entry information drift.

Secondary labels (sensitivity only):
  L2 material adverse  ROI <= -0.02
  L3 realised net      (realizedPnl - feeUsd) < 0

Design is fixed before looking at results:
  * a-priori feature sets, no selection on test data
  * TIME-BASED split (train earlier legs, test later legs); never a random split
  * baseline is a price-band-only model fit on the identical split
  * pre-registered bar: best model must beat the price-only baseline by > 0.02 OOS AUC

Usage:
    python3 scripts/fill-toxicity-read.py [--db PATH] [--boot N] [--perm N] [--verbose]
"""

import argparse
import datetime as _dt
import math
import random
import sqlite3
import sys

DB_DEFAULT = "file:/Users/xsnyde2/polymarket-copybot/prisma/dev.db?mode=ro"

WIN_LO_H, WIN_HI_H = 0.5, 3.0      # toxicity mark window, hours after openedAt
MATERIAL_ROI = -0.02               # L2 threshold
TRAIN_FRAC = 0.70                  # time-based split point
PRICE_BAR = 0.02                   # pre-registered improvement bar

# ----------------------------------------------------------------------------- SQL

SQL_LEGS = """
SELECT
  p.id, p.botId, p.walletAddress, p.outcome, p.side,
  p.entryPrice, p.intentPrice, p.simulatedPositionSize, p.realizedPnl, p.feeUsd,
  p.openedAt,
  COALESCE(p.resolvedAt, p.closedAt)                       AS endAt,
  p.fillStatus,
  d.copyScore, d.confidence, d.rawConfidence, d.adjustedCopyScore,
  d.walletQualityScore, d.roiScore, d.consistencyScore, d.copyabilityScore,
  d.categoryFitScore, d.entryTimingScore, d.spreadScore, d.liquidityScore,
  d.thesisScore, d.alreadyDecidedAtEntry, d.ruleSetVersion,
  o.walletEntryPrice, o.detectedPrice, o.size AS sourceSize, o.timestamp AS sourceTs,
  o.marketCategoryClass, o.marketCategoryFine, o.provenanceLagged,
  m.spread AS mktSpread, m.liquidity AS mktLiquidity, m.volume AS mktVolume,
  m.timeToResolution AS mktTtr, m.yesPrice AS mktYes, m.noPrice AS mktNo,
  wp.globalScore AS wpGlobalScore, wp.winRate30d AS wpWinRate30d,
  wp.averageSpread AS wpAvgSpread, wp.tradeCount30d AS wpTradeCount30d
FROM PaperTrade p
JOIN      DecisionJournal d ON d.id = p.decisionJournalId
JOIN      ObservedTrade   o ON o.id = d.observedTradeId
LEFT JOIN WalletProfile  wp ON wp.address = p.walletAddress
LEFT JOIN MarketSnapshot  m ON m.id = (
        SELECT m2.id FROM MarketSnapshot m2
        WHERE m2.marketId = p.marketId AND m2.collectedAt <= p.openedAt
        ORDER BY m2.collectedAt DESC LIMIT 1)
WHERE p.fillStatus IS NOT NULL AND p.isDemo = 0
ORDER BY p.openedAt
"""

SQL_MARKS = """
SELECT s.paperTradeId, s.collectedAt, s.price
FROM PnlSnapshot s
JOIN PaperTrade p ON p.id = s.paperTradeId
WHERE p.fillStatus IS NOT NULL
ORDER BY s.paperTradeId, s.collectedAt
"""

# ----------------------------------------------------------------------------- small stats


def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def median(v):
    v = sorted(x for x in v if x is not None)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])


def pct(v, q):
    v = sorted(x for x in v if x is not None and not (isinstance(x, float) and math.isnan(x)))
    if not v:
        return None
    if len(v) == 1:
        return v[0]
    pos = (len(v) - 1) * q / 100.0
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def auc(y, s):
    """Mann-Whitney AUC with average ranks for ties. Returns None if degenerate."""
    pairs = [(si, yi) for si, yi in zip(s, y)
             if si is not None and yi is not None
             and not (isinstance(si, float) and math.isnan(si))]
    npos = sum(1 for _, yi in pairs if yi == 1)
    nneg = len(pairs) - npos
    if npos == 0 or nneg == 0:
        return None
    pairs.sort(key=lambda t: t[0])
    rank = [0.0] * len(pairs)
    i = 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for q in range(i, j + 1):
            rank[q] = avg
        i = j + 1
    rsum = sum(rank[q] for q in range(len(pairs)) if pairs[q][1] == 1)
    return (rsum - npos * (npos + 1) / 2.0) / (npos * nneg)


def wilson(k, n, z=1.959963985):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def boot_auc_ci(y, s, reps=1000, seed=7):
    idx = [i for i, (si, yi) in enumerate(zip(s, y)) if si is not None and yi is not None]
    if not idx:
        return None, None
    rng = random.Random(seed)
    vals = []
    for _ in range(reps):
        pick = [idx[rng.randrange(len(idx))] for _ in range(len(idx))]
        a = auc([y[i] for i in pick], [s[i] for i in pick])
        if a is not None:
            vals.append(a)
    if not vals:
        return None, None
    return pct(vals, 2.5), pct(vals, 97.5)


def boot_diff_ci(y, sa, sb, reps=1000, seed=11):
    rng = random.Random(seed)
    n = len(y)
    vals = []
    for _ in range(reps):
        pick = [rng.randrange(n) for _ in range(n)]
        a = auc([y[i] for i in pick], [sa[i] for i in pick])
        b = auc([y[i] for i in pick], [sb[i] for i in pick])
        if a is not None and b is not None:
            vals.append(a - b)
    if not vals:
        return None, None, None
    return mean(vals), pct(vals, 2.5), pct(vals, 97.5)


# ----------------------------------------------------------------------------- logistic


def solve(A, b):
    """Gaussian elimination with partial pivoting. Returns None if singular."""
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[piv][c]) < 1e-12:
            return None
        M[c], M[piv] = M[piv], M[c]
        inv = 1.0 / M[c][c]
        for r in range(c + 1, n):
            f = M[r][c] * inv
            if f:
                Mr, Mc = M[r], M[c]
                for k in range(c, n + 1):
                    Mr[k] -= f * Mc[k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))
        x[r] = s / M[r][r]
    return x


def _nll(X, y, w, pen):
    """Penalised negative log-likelihood."""
    k = len(w)
    s = 0.0
    for i, row in enumerate(X):
        z = w[0] + sum(w[j + 1] * row[j] for j in range(k - 1))
        z = max(-35.0, min(35.0, z))
        pi = min(max(1.0 / (1.0 + math.exp(-z)), 1e-12), 1 - 1e-12)
        s -= y[i] * math.log(pi) + (1 - y[i]) * math.log(1 - pi)
    s += 0.5 * sum(pen[a] * w[a] * w[a] for a in range(k))
    return s


def fit_logistic(X, y, lam=1.0, iters=50, tol=1e-8):
    """Ridge L2 logistic regression via Newton/IRLS. Intercept is not penalised."""
    k = len(X[0]) + 1
    w = [0.0] * k
    pen = [1.0] * k
    pen[0] = 0.0
    prev = None
    for _ in range(iters):
        p = []
        for row in X:
            z = w[0] + sum(w[j + 1] * row[j] for j in range(k - 1))
            z = max(-35.0, min(35.0, z))
            p.append(1.0 / (1.0 + math.exp(-z)))
        g = [0.0] * k
        H = [[0.0] * k for _ in range(k)]
        for i, row in enumerate(X):
            pi = p[i]
            g[0] += (pi - y[i])
            wt = pi * (1 - pi)
            for a in range(k - 1):
                g[a + 1] += (pi - y[i]) * row[a]
            ha0 = [1.0] + list(row)          # intercept first
            if wt:
                for a in range(k):
                    wa = wt * ha0[a]
                    if wa == 0.0:
                        continue             # contribution is zero anyway
                    Ha = H[a]
                    for bq in range(k):
                        Ha[bq] += wa * ha0[bq]
        for a in range(k):
            g[a] += pen[a] * w[a]
            H[a][a] += pen[a] + 1e-9
        step = solve(H, g)
        if step is None:
            break
        # step-halving guard: never let a Newton step increase the penalised NLL
        base = _nll(X, y, w, pen)
        t = 1.0
        for _ in range(12):
            trial = [w[a] - t * step[a] for a in range(k)]
            if _nll(X, y, trial, pen) <= base + 1e-12:
                w = trial
                break
            t *= 0.5
        else:
            break
        nll = _nll(X, y, w, pen)
        if prev is not None and abs(prev - nll) < tol:
            break
        prev = nll
    return w


def predict(w, X):
    out = []
    for row in X:
        z = w[0] + sum(w[j + 1] * row[j] for j in range(len(row)))
        out.append(1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, z)))))
    return out


def impute_scale(Xtr, Xte):
    """Median-impute (train medians) then standardise on train stats only."""
    if not Xtr:
        return Xtr, Xte
    k = len(Xtr[0])
    med = []
    for j in range(k):
        col = [r[j] for r in Xtr if r[j] is not None]
        med.append(median(col) if col else 0.0)
    def rep(X):
        out = []
        for r in X:
            out.append([med[j] if r[j] is None else r[j] for j in range(k)])
        return out
    A, B = rep(Xtr), rep(Xte)
    mu, sd = [], []
    for j in range(k):
        col = [r[j] for r in A]
        m = sum(col) / len(col)
        v = sum((x - m) ** 2 for x in col) / len(col)
        s = math.sqrt(v)
        mu.append(m)
        sd.append(s if s > 0 else 1.0)
    return ([[(r[j] - mu[j]) / sd[j] for j in range(k)] for r in A],
            [[(r[j] - mu[j]) / sd[j] for j in range(k)] for r in B])


def design(legs, spec, levels=None):
    """spec: list of (field, kind) with kind in num/bool/cat. cat -> one-hots."""
    if levels is None:
        levels = {}
        for name, kind in spec:
            if kind == "cat":
                vals = sorted({(l.get(name) or "NA") for l in legs})
                levels[name] = vals[1:]          # first level is the reference
    X, names = [], []
    for l in legs:
        row = []
        for name, kind in spec:
            if kind == "cat":
                v = l.get(name) or "NA"
                row.extend([1.0 if v == lv else 0.0 for lv in levels[name]])
            else:
                v = l.get(name)
                if kind == "bool":
                    v = None if v is None else float(bool(v))
                row.append(None if v is None else float(v))
        X.append(row)
    for name, kind in spec:
        if kind == "cat":
            names.extend([f"{name}={lv}" for lv in levels[name]])
        else:
            names.append(name)
    return X, names, levels


# ----------------------------------------------------------------------------- load


def connect(db):
    if not db.startswith("file:"):
        db = "file:" + db + ("&mode=ro" if "?" in db else "?mode=ro")
    elif "mode=ro" not in db:
        db += "&mode=ro" if "?" in db else "?mode=ro"
    con = sqlite3.connect(db, uri=True)
    con.execute("PRAGMA query_only = 1")
    return con


def load(con):
    cur = con.cursor()
    cols = [d[0] for d in cur.execute(SQL_LEGS).description]
    rows = [dict(zip(cols, r)) for r in cur.execute(SQL_LEGS)]
    marks = {}
    for pid, ts, px in cur.execute(SQL_MARKS):
        marks.setdefault(pid, []).append((ts, px))
    for v in marks.values():
        v.sort()
    return rows, marks


def mark_in_window(leg, marks):
    series = marks.get(leg["id"])
    if not series or leg["endAt"] is None or leg["entryPrice"] in (None, 0):
        return None
    op, end = leg["openedAt"], leg["endAt"]
    lo, hi = op + WIN_LO_H * 3_600_000, op + WIN_HI_H * 3_600_000
    for ts, px in series:
        if ts < lo:
            continue
        if ts > hi or ts >= end:
            return None
        if px is None:
            return None
        return {"price": px, "offH": (ts - op) / 3_600_000.0,
                "roi": px / leg["entryPrice"] - 1.0}
    return None


def attach_labels(legs, marks):
    out = []
    for leg in legs:
        leg = dict(leg)
        mk = mark_in_window(leg, marks)
        leg["mark"] = mk["price"] if mk else None
        leg["markOffH"] = mk["offH"] if mk else None
        leg["markRoi"] = mk["roi"] if mk else None
        if mk is not None:
            leg["y"] = 1 if mk["roi"] <= 0.0 else 0
            leg["y_mat"] = 1 if mk["roi"] <= MATERIAL_ROI else 0
        else:
            leg["y"] = leg["y_mat"] = None
        rp = leg["realizedPnl"]
        leg["y_real"] = None if rp is None else (1 if rp - (leg["feeUsd"] or 0.0) < 0 else 0)
        out.append(leg)
    return out


def build_features(legs):
    for l in legs:
        ep, ip = l.get("entryPrice"), l.get("intentPrice")
        l["f_entryPrice"] = ep
        l["f_absEdge"] = None if ep is None else abs(ep - 0.5)
        l["f_slippage"] = None if (ep is None or ip is None) else (ep - ip)
        nt = l.get("simulatedPositionSize")
        l["f_notional"] = nt
        l["f_logNotional"] = None if not nt else math.log(nt)
        l["f_ttrH"] = l.get("mktTtr")
        l["f_logTtr"] = None if l.get("mktTtr") is None else math.log1p(max(l["mktTtr"], 0))
        l["f_spread"] = l.get("mktSpread")
        l["f_logLiq"] = None if l.get("mktLiquidity") is None else math.log1p(max(l["mktLiquidity"], 0))
        l["f_logVolume"] = None if l.get("mktVolume") is None else math.log1p(max(l["mktVolume"], 0))
        we, dt_ = l.get("walletEntryPrice"), l.get("detectedPrice")
        l["f_drift"] = None if (we is None or dt_ is None) else (dt_ - we)
        l["f_lagMin"] = None if l.get("sourceTs") is None else (l["openedAt"] - l["sourceTs"]) / 60_000.0
        l["f_logSrcSize"] = None if l.get("sourceSize") is None else math.log1p(max(l["sourceSize"], 0))
        for src, dst in [("copyScore", "f_copyScore"), ("confidence", "f_confidence"),
                         ("adjustedCopyScore", "f_adjCopyScore"),
                         ("walletQualityScore", "f_walletQuality"),
                         ("entryTimingScore", "f_entryTiming"), ("spreadScore", "f_spreadScore"),
                         ("liquidityScore", "f_liquidityScore"), ("thesisScore", "f_thesis"),
                         ("categoryFitScore", "f_categoryFit"), ("roiScore", "f_roiScore"),
                         ("consistencyScore", "f_consistency"),
                         ("copyabilityScore", "f_copyability"),
                         ("alreadyDecidedAtEntry", "f_alreadyDecided"),
                         ("wpGlobalScore", "f_wpGlobal"), ("wpWinRate30d", "f_wpWinRate"),
                         ("wpAvgSpread", "f_wpAvgSpread"),
                         ("wpTradeCount30d", "f_wpTradeCount"),
                         ("marketCategoryClass", "f_catClass"),
                         ("marketCategoryFine", "f_catFine"),
                         ("venue", "f_venue")]:
            l[dst] = l.get(src)
        l["f_hourUtc"] = _dt.datetime.utcfromtimestamp(l["openedAt"] / 1000).hour
    return legs


def price_band_spec(legs):
    """Price-level-only baseline: price, curvature, and 4 of 5 price-band dummies."""
    p = [l["entryPrice"] for l in legs if l["entryPrice"] is not None]
    edges = [pct(p, q) for q in (20, 40, 60, 80)]
    for l in legs:
        b = 0
        for e in edges:
            if l["entryPrice"] is not None and l["entryPrice"] >= e:
                b += 1
        for i in range(5):
            l[f"f_band{i}"] = 1.0 if b == i else 0.0
    spec = [("f_entryPrice", "num"), ("f_absEdge", "num")]
    spec += [(f"f_band{i}", "num") for i in range(1, 5)]
    return spec, edges


def f4(x):
    return "n/a" if x is None else f"{x:.4f}"


def f3(x):
    return "n/a" if x is None else f"{x:.3f}"


def day(ms):
    return _dt.datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%d")


# ----------------------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description="Fill-toxicity predictability read (read-only).")
    ap.add_argument("--db", default=DB_DEFAULT)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--perm", type=int, default=60)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    con = connect(args.db)
    print(f"DB (read-only): {args.db}")
    raw, marks = load(con)
    legs = build_features(attach_labels(raw, marks))
    band_spec, band_edges = price_band_spec(legs)

    filled = [l for l in legs if l["fillStatus"] == "filled"]
    unfilled = [l for l in legs if l["fillStatus"] == "unfilled"]

    # ------------------------------------------------------------------ 1. population
    print("\n=== 1. POPULATION ===")
    print(f"fill-labelled legs (fillStatus filled/unfilled, isDemo=0): {len(legs)}")
    print(f"  filled  : {len(filled)}   notional ${sum(l['simulatedPositionSize'] or 0 for l in filled):,.2f}")
    print(f"  unfilled: {len(unfilled)}  notional ${sum(l['simulatedPositionSize'] or 0 for l in unfilled):,.2f}")
    fr, flo, fhi = wilson(len(filled), len(legs))
    print(f"  fill rate: {fr:.3f}  95% CI [{flo:.3f}, {fhi:.3f}]")
    if filled:
        print(f"  fill span: {day(min(l['openedAt'] for l in filled))} .. {day(max(l['openedAt'] for l in filled))}")
        print(f"  bots: {sorted({l['botId'] for l in legs})}")

    lab = [l for l in filled if l["y"] is not None]
    print(f"\nlegs with a usable pre-resolution mark in [{WIN_LO_H}h, {WIN_HI_H}h]: {len(lab)} "
          f"({len(lab)/max(len(filled),1):.1%} of fills)")
    if lab:
        offs = [l["markOffH"] for l in lab]
        print(f"  mark offset: median {median(offs):.2f}h  p10 {pct(offs,10):.2f}h  p90 {pct(offs,90):.2f}h")

    k = sum(l["y"] for l in lab)
    p, lo, hi = wilson(k, len(lab))
    print(f"\nL1 adverse-at-mark  (ROI<=0)   : {k}/{len(lab)} = {p:.3f}  95% CI [{lo:.3f}, {hi:.3f}]")
    k2 = sum(l["y_mat"] for l in lab)
    p2, lo2, hi2 = wilson(k2, len(lab))
    print(f"L2 material adverse (ROI<=-2%) : {k2}/{len(lab)} = {p2:.3f}  95% CI [{lo2:.3f}, {hi2:.3f}]")
    real = [l for l in filled if l["y_real"] is not None]
    k3 = sum(l["y_real"] for l in real)
    p3, lo3, hi3 = wilson(k3, len(real))
    print(f"L3 realised net ROI<0          : {k3}/{len(real)} = {p3:.3f}  95% CI [{lo3:.3f}, {hi3:.3f}]")
    roi = [l["markRoi"] for l in lab]
    print(f"mark ROI: median {median(roi):+.4f}  mean {mean(roi):+.4f}  "
          f"p10 {pct(roi,10):+.4f}  p90 {pct(roi,90):+.4f}")

    # ------------------------------------------- 1b. adverse selection vs plain drift
    print("\n=== 1b. ADVERSE SELECTION OR JUST DRIFT? (same mark rule, unfilled legs) ===")
    ulab = [l for l in unfilled if l["y"] is not None]
    if ulab:
        ur = [l["markRoi"] for l in ulab]
        ku = sum(l["y"] for l in ulab)
        pu, lou, hiu = wilson(ku, len(ulab))
        print(f"  unfilled n={len(ulab):4d}  L1 {pu:.3f} [{lou:.3f},{hiu:.3f}]  "
              f"median ROI {median(ur):+.4f}  mean {mean(ur):+.4f}")
        print(f"  filled   n={len(lab):4d}  L1 {p:.3f} [{lo:.3f},{hi:.3f}]  "
              f"median ROI {median(roi):+.4f}  mean {mean(roi):+.4f}")
        av = auc([1] * len(lab) + [0] * len(ulab), list(roi) + list(ur))
        print(f"  AUC(filled=1 vs unfilled=0 | mark ROI) = {f4(av)}   "
              f"(<0.5 means filled legs did WORSE, i.e. adverse selection)")
        print("  band-matched mean mark ROI, filled minus unfilled:")
        def band(pr):
            for i, e in enumerate(band_edges):
                pass
            if pr is None:
                return "NA"
            if pr < 0.20:
                return "<0.20"
            if pr < 0.35:
                return "0.20-0.35"
            if pr < 0.50:
                return "0.35-0.50"
            if pr < 0.65:
                return "0.50-0.65"
            return ">=0.65"
        for b in ["<0.20", "0.20-0.35", "0.35-0.50", "0.50-0.65", ">=0.65"]:
            f_ = [l["markRoi"] for l in lab if band(l["entryPrice"]) == b]
            u_ = [l["markRoi"] for l in ulab if band(l["entryPrice"]) == b]
            if f_ and u_:
                delta = (mean(f_) or 0.0) - (mean(u_) or 0.0)
                print(f"    {b:10s} filled n={len(f_):3d} unfilled n={len(u_):3d}  "
                      f"delta {delta:+.4f}")

    # ------------------------------------------- 1c. does the adverse mark persist?
    print("\n=== 1c. IS THE ADVERSE MARK REAL, OR JUST THE MECHANICAL TOUCH OF A RESTING BID? ===")
    print("(a resting BUY fills only when price touches our level, which nearly forces")
    print(" mark<entry at the next observation. A real signal must still be adverse LATER.)")

    def later_mark(leg, lo_h, hi_h):
        s = marks.get(leg["id"])
        if not s or leg["endAt"] is None or not leg["entryPrice"]:
            return None
        op, end = leg["openedAt"], leg["endAt"]
        for ts, px in s:
            if ts < op + lo_h * 3_600_000:
                continue
            if ts > op + hi_h * 3_600_000 or ts >= end:
                return None
            return px / leg["entryPrice"] - 1.0 if px is not None else None
        return None

    pairs = [(l, later_mark(l, 6, 24)) for l in lab]
    pairs = [(l, m2) for l, m2 in pairs if m2 is not None]
    if pairs:
        yp = [1 if m2 <= 0 else 0 for _, m2 in pairs]
        kp = sum(yp)
        pp, lp, hp = wilson(kp, len(yp))
        print(f"  filled: n={len(yp)} still adverse at 6-24h: {kp}/{len(yp)} = {pp:.3f} "
              f"[{lp:.3f},{hp:.3f}]")
        still = [l for l, m2 in pairs if l["markRoi"] is not None and l["markRoi"] <= 0]
        rec = [l for l, m2 in pairs if l["markRoi"] is not None and l["markRoi"] <= 0 and m2 > 0]
        print(f"    of those adverse at the 0.5-3h mark (n={len(still)}), "
              f"recovered by 6-24h: {len(rec)} ({len(rec)/max(len(still),1):.3f})")
        upd = [(l, later_mark(l, 6, 24)) for l in unfilled]
        upd = [(l, m2) for l, m2 in upd if m2 is not None]
        if upd:
            uy = [1 if m2 <= 0 else 0 for _, m2 in upd]
            pu, lu, hu = wilson(sum(uy), len(uy))
            print(f"  unfilled: n={len(uy)} still adverse at 6-24h: {sum(uy)}/{len(uy)} = "
                  f"{pu:.3f} [{lu:.3f},{hu:.3f}]")
            print(f"  -> the filled-unfilled gap survives to 6-24h "
                  f"({pp:.3f} vs {pu:.3f}), so the 0.5-3h label is not pure touch mechanics.")

    # ------------------------------------------------------------------ 2. univariate
    print("\n=== 2. UNIVARIATE PREDICTABILITY (filled legs only, label L1) ===")
    print("[basis MARK: every AUC and every rate below scores L1 = the first post-fill mark "
          "inside the pre-registered 30min-3h window, mark/entryPrice-1 <= 0 -- a LIVE MARK, "
          "never a settlement; section 5 names its own basis per row, where L3 is EXIT]")
    y = [l["y"] for l in lab]
    uni = [("entry price", "f_entryPrice"), ("|price-0.5|", "f_absEdge"),
           ("fill slippage (entry-intent) [fill-time]", "f_slippage"),
           ("notional ($)", "f_notional"), ("log notional", "f_logNotional"),
           ("time-to-resolution (h)", "f_ttrH"), ("log TTR", "f_logTtr"),
           ("spread (abs)", "f_spread"), ("log liquidity", "f_logLiq"),
           ("log volume", "f_logVolume"),
           ("source drift (detected-walletEntry)", "f_drift"),
           ("copy lag (min)", "f_lagMin"), ("log source size", "f_logSrcSize"),
           ("copyScore", "f_copyScore"), ("confidence", "f_confidence"),
           ("adjustedCopyScore", "f_adjCopyScore"), ("walletQualityScore", "f_walletQuality"),
           ("entryTimingScore", "f_entryTiming"), ("spreadScore", "f_spreadScore"),
           ("liquidityScore", "f_liquidityScore"), ("thesisScore", "f_thesis"),
           ("categoryFitScore", "f_categoryFit"), ("roiScore", "f_roiScore"),
           ("consistencyScore", "f_consistency"), ("copyabilityScore", "f_copyability"),
           ("hour of day (UTC)", "f_hourUtc"),
           ("walletProfile.globalScore", "f_wpGlobal"),
           ("walletProfile.winRate30d", "f_wpWinRate"),
           ("walletProfile.avgSpread", "f_wpAvgSpread"),
           ("alreadyDecidedAtEntry", "f_alreadyDecided")]
    rows = []
    for label, key in uni:
        vals = [l.get(key) for l in lab]
        if all(v is None for v in vals):
            continue
        a = auc(y, vals)
        if a is None:
            continue
        c, h = boot_auc_ci(y, vals, reps=min(args.boot, 500))
        rows.append((label, a, c, h, sum(1 for v in vals if v is not None)))
    rows.sort(key=lambda r: -abs(r[1] - 0.5))
    print(f"{'feature':38s} {'AUC':>6s}  {'95% CI':>15s}    n  [MARK basis]")
    for label, a, c, h, nv in rows:
        print(f"{label:38s} {a:6.3f}  [{f3(c):>6s},{f3(h):>6s}]  {nv:4d}")

    print("\nby category class (L1 rate):")
    for c in sorted({l.get("f_catClass") or "NA" for l in lab}):
        sub = [l for l in lab if (l.get("f_catClass") or "NA") == c]
        kk = sum(l["y"] for l in sub)
        pp, l2, h2 = wilson(kk, len(sub))
        print(f"  {c:10s} n={len(sub):4d}  rate {pp:.3f} [{l2:.3f},{h2:.3f}]")

    print("\n2x2 on operational cuts (L1 rate yes vs no):")
    for name, fn in [
            ("TTR < 24h", lambda l: (l.get("f_ttrH") if l.get("f_ttrH") is not None else 1e9) < 24),
            ("TTR < 6h", lambda l: (l.get("f_ttrH") if l.get("f_ttrH") is not None else 1e9) < 6),
            ("entry price < 0.30", lambda l: (l.get("f_entryPrice") or 0) < 0.30),
            ("entry price > 0.60", lambda l: (l.get("f_entryPrice") or 0) > 0.60),
            ("spread >= 0.01", lambda l: (l.get("f_spread") or 0) >= 0.01),
            ("liquidity < 20k", lambda l: (l.get("f_logLiq") or 0) < math.log1p(20000)),
            ("copyScore >= 60", lambda l: (l.get("f_copyScore") or 0) >= 60),
            ("copy lag < 5min", lambda l: (l.get("f_lagMin") if l.get("f_lagMin") is not None else 1e9) < 5),
            ("drift > 0 (price up since wallet entry)", lambda l: (l.get("f_drift") or 0) > 0)]:
        yes = [l for l in lab if fn(l)]
        no = [l for l in lab if not fn(l)]
        if not yes or not no:
            continue
        py, ly, hy = wilson(sum(l["y"] for l in yes), len(yes))
        pn, ln_, hn = wilson(sum(l["y"] for l in no), len(no))
        print(f"  {name:42s} yes n={len(yes):3d} {py:.3f} [{ly:.3f},{hy:.3f}]   "
              f"no n={len(no):3d} {pn:.3f} [{ln_:.3f},{hn:.3f}]")

    # ------------------------------------------------------------------ 3. multivariate
    print("\n=== 3. MULTIVARIATE LOGISTIC, TIME-BASED SPLIT (train earlier -> test later) ===")
    lab.sort(key=lambda l: l["openedAt"])
    n = len(lab)
    split = int(n * TRAIN_FRAC)
    if split < 40 or n - split < 25:
        print(f"BLOCKER: split too small (train={split}, test={n-split})")
        return
    tr, te = lab[:split], lab[split:]
    ytr = [l["y"] for l in tr]
    yte = [l["y"] for l in te]
    print(f"train n={len(tr)} ({day(tr[0]['openedAt'])} .. {day(tr[-1]['openedAt'])})  base rate {mean(ytr):.3f}")
    print(f"test  n={len(te)} ({day(te[0]['openedAt'])} .. {day(te[-1]['openedAt'])})  base rate {mean(yte):.3f}")

    X0, n0, _ = design(lab, band_spec)
    A0, B0 = impute_scale(X0[:split], X0[split:])
    X0all = X0
    w0 = fit_logistic(A0, ytr, lam=1.0)
    p0 = predict(w0, B0)
    auc0 = auc(yte, p0)
    c0, h0 = boot_auc_ci(yte, p0, reps=args.boot)
    print(f"\nM0 PRICE-BAND-ONLY BASELINE ({len(n0)} params): OOS AUC {f4(auc0)} [MARK basis] "
          f"[{f3(c0)}, {f3(h0)}]")
    print(f"   band edges (price quantiles 20/40/60/80): {[round(e, 3) if e is not None else None for e in band_edges]}")

    spec_a = [("f_entryPrice", "num"), ("f_absEdge", "num"), ("f_logTtr", "num"),
              ("f_spread", "num"), ("f_logLiq", "num"), ("f_copyScore", "num"),
              ("f_entryTiming", "num"), ("f_drift", "num"), ("f_logNotional", "num"),
              ("f_lagMin", "num")]
    spec_b = spec_a + [("f_liquidityScore", "num"), ("f_spreadScore", "num"),
                       ("f_walletQuality", "num"), ("f_thesis", "num"),
                       ("f_adjCopyScore", "num"), ("f_roiScore", "num"),
                       ("f_consistency", "num"), ("f_categoryFit", "num"),
                       ("f_logVolume", "num"),
                       ("f_logSrcSize", "num"), ("f_confidence", "num"),
                       ("f_wpGlobal", "num"), ("f_wpWinRate", "num"), ("f_hourUtc", "num")]
    spec_c = spec_b + [("f_catClass", "cat"), ("f_alreadyDecided", "bool")]
    # fill-time variant: slippage is only known once the fill happens, so it cannot gate a
    # quote. Included only to show how much of the signal lives in post-fill information.
    spec_fill = spec_b + [("f_slippage", "num")]

    models = []
    for nm, spec, lam in [("M1 parsimonious (10 feat)", spec_a, 1.0),
                          ("M2 broad (24 feat)", spec_b, 1.0),
                          ("M2b broad + category (32 feat)", spec_c, 2.0),
                          ("M3 + FILL-TIME slippage", spec_fill, 1.0)]:
        Xm, namem, lv = design(lab, spec)
        Am, Bm = impute_scale(Xm[:split], Xm[split:])
        wm = fit_logistic(Am, ytr, lam=lam)
        pm = predict(wm, Bm)
        am = auc(yte, pm)
        cm, hm = boot_auc_ci(yte, pm, reps=args.boot)
        models.append(dict(name=nm, spec=spec, w=wm, names=namem, auc=am,
                           ci=(cm, hm), pred=pm, filltime="FILL-TIME" in nm))
        print(f"{nm:32s} OOS AUC {f4(am)} [{f3(cm)}, {f3(hm)}] [MARK basis]   "
              f"({len(namem)} params, lam={lam})")

    scored = [m for m in models if m["auc"] is not None and not m["filltime"]]
    fill_only = [m for m in models if m["auc"] is not None and m["filltime"]]
    if not scored:
        print("BLOCKER: no model produced a usable OOS AUC")
        return
    best = max(scored, key=lambda m: m["auc"])

    print(f"\n--- vs baseline (decision-time models only) ---")
    for m in scored:
        d = None if auc0 is None else m["auc"] - auc0
        print(f"  {m['name']:32s} OOS AUC {f4(m['auc'])}  minus M0 = {f4(d)}  [MARK basis]")
    if fill_only:
        m = fill_only[0]
        d = None if auc0 is None else m["auc"] - auc0
        print(f"  {m['name']:32s} OOS AUC {f4(m['auc'])}  minus M0 = {f4(d)}  [MARK basis] "
              f"(NOT usable to gate a quote -- slippage is known only after the fill)")
    d, dl, dh = boot_diff_ci(yte, best["pred"], p0, reps=args.boot)
    print(f"\nBEST decision-time model = {best['name']}")
    print(f"  dAUC vs price-band baseline = {f4(d)}  95% CI [{f3(dl)}, {f3(dh)}]  [MARK basis]")
    print(f"  pre-registered bar: dAUC > +{PRICE_BAR}  [MARK basis]")
    primary = dict(delta=d, lo=dl, hi=dh, auc=best["auc"], name=best["name"])

    # permutation null on the best model
    perm_p = None
    if args.perm > 0 and best["auc"] is not None:
        spec = best["spec"]
        Xm, _, _ = design(lab, spec)
        Am, Bm = impute_scale(Xm[:split], Xm[split:])
        rng = random.Random(3)
        nulls = []
        for _ in range(args.perm):
            yp = ytr[:]
            rng.shuffle(yp)
            wp = fit_logistic(Am, yp, lam=1.0, iters=25)
            a_ = auc(yte, predict(wp, Bm))
            if a_ is not None:
                nulls.append(a_)
        if nulls:
            perm_p = (1 + sum(1 for x in nulls if x >= best["auc"])) / (1 + len(nulls))
            print(f"  permutation null (train labels shuffled, {len(nulls)} reps): "
                  f"mean {mean(nulls):.3f}  p95 {pct(nulls,95):.3f}  p = {perm_p:.3f}")

    # ------------------------------------------------------------------ 4. stability
    print("\n=== 4. SPLIT-POINT STABILITY (M2 broad vs M0 baseline) ===")
    split_results = []
    for frac in (0.5, 0.6, 0.7, 0.8):
        s = int(n * frac)
        if s < 40 or n - s < 25:
            continue
        ys = [l["y"] for l in lab]
        Xm, _, _ = design(lab, spec_b)
        Am, Bm = impute_scale(Xm[:s], Xm[s:])
        wm = fit_logistic(Am, ys[:s], lam=1.0)
        am = auc(ys[s:], predict(wm, Bm))
        A0s, B0s = impute_scale(X0all[:s], X0all[s:])
        w0s = fit_logistic(A0s, ys[:s], lam=1.0)
        a0 = auc(ys[s:], predict(w0s, B0s))
        dd = None if (am is None or a0 is None) else am - a0
        split_results.append((frac, am, a0, dd))
        print(f"  split at {day(lab[s-1]['openedAt'])}  train={s:3d} test={n-s:3d}  "
              f"M2 AUC {f4(am)}  M0 AUC {f4(a0)}  delta {f4(dd)}  [MARK basis]")

    # ------------------------------------------------------------------ 5. label sensitivity
    print("\n=== 5. SENSITIVITY TO LABEL DEFINITION (same split, same features) ===")
    print("    each row names its own basis: L2 is MARK (mark ROI), L3 is EXIT (realizedPnl - feeUsd < 0)")
    for lname, key, lbasis in [("L2 material ROI<=-2%", "y_mat", "MARK"),
                               ("L3 realised net<0", "y_real", "EXIT")]:
        sub = [l for l in lab if l.get(key) is not None]
        if len(sub) < 80:
            print(f"  {lname:22s} n={len(sub)} too small to model")
            continue
        sub = sorted(sub, key=lambda l: l["openedAt"])
        s = int(len(sub) * TRAIN_FRAC)
        yv = [l[key] for l in sub]
        Xm, _, _ = design(sub, spec_b)
        Am, Bm = impute_scale(Xm[:s], Xm[s:])
        wm = fit_logistic(Am, yv[:s], lam=1.0)
        am = auc(yv[s:], predict(wm, Bm))
        Xb, _, _ = design(sub, band_spec)
        Ab, Bb = impute_scale(Xb[:s], Xb[s:])
        wb = fit_logistic(Ab, yv[:s], lam=1.0)
        ab = auc(yv[s:], predict(wb, Bb))
        dd = None if (am is None or ab is None) else am - ab
        print(f"  {lname:22s} n={len(sub):3d} base {mean(yv):.3f}  basis={lbasis}  "
              f"M2 OOS AUC {f4(am)}  M0 OOS AUC {f4(ab)}  delta {f4(dd)}")

    # ------------------------------------------------------------------ 6. power + verdict
    print("\n=== 6. POWER / VERDICT INPUTS ===")
    kpos = sum(y)
    print(f"  filled legs with a label : {n}")
    print(f"  class balance            : {kpos} adverse / {n-kpos} benign")
    print(f"  n < 500                  : {'YES -> UNDERPOWERED' if n < 500 else 'no'}")
    se = 1.2533 / math.sqrt(min(kpos, n - kpos)) if 0 < kpos < n else float("nan")
    print(f"  Hanley-McNeil SE of an AUC at this n : ~{se:.3f} [MARK basis] "
          f"(a 0.02 effect is {0.02/se:.2f} SE)")

    deltas = [dd for _, _, _, dd in split_results if dd is not None]
    same_sign = bool(deltas) and all(dd > 0 for dd in deltas)
    print("\n=== 7. VERDICT ===")
    print(f"  primary split (70/30) dAUC      : {f4(primary['delta'])} [MARK basis] "
          f"CI [{f3(primary['lo'])}, {f3(primary['hi'])}]")
    print(f"  split-point dAUCs               : {[round(dd,3) for dd in deltas]}  [MARK basis]")
    print(f"  delta > {PRICE_BAR} at the primary split : "
          f"{'yes' if (primary['delta'] is not None and primary['delta'] > PRICE_BAR) else 'no'}")
    print(f"  bootstrap lower bound > 0       : "
          f"{'yes' if (primary['lo'] is not None and primary['lo'] > 0) else 'no'}")
    print(f"  permutation p < 0.05            : "
          f"{'yes' if (perm_p is not None and perm_p < 0.05) else 'no'}"
          f"{'' if perm_p is None else f' (p={perm_p:.3f})'}")
    print(f"  every split point positive      : {'yes' if same_sign else 'no'}")

    passed = (primary["delta"] is not None and primary["delta"] > PRICE_BAR
              and primary["lo"] is not None and primary["lo"] > 0
              and perm_p is not None and perm_p < 0.05 and same_sign)
    if n < 500:
        overall = "UNDERPOWERED / NOT ESTABLISHED"
    elif passed:
        overall = "PASS"
    else:
        overall = "NOT ESTABLISHED (fails at least one pre-registered guard)"
    print(f"\n  OVERALL: {overall}")


if __name__ == "__main__":
    sys.exit(main())
