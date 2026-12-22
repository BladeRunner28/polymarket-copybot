#!/usr/bin/env python3
"""ml-learning-curve — is the ML lane short of LABELS or short of FEATURES?

The 2026-12-22 probe (scripts/ml-probe-20261222.py) showed no model on
training_data.csv beats the price out of time (full 25-feature LGBM AUC 0.6534 vs
price-only LGBM 0.6605 vs raw entry_price 0.6913). Two explanations are still live:

  (a) the signal is in the features, but 4,772 fit rows is too few to learn it
      -> the answer is MORE DATA and the fix is patience
  (b) the features carry nothing the price does not, and the extra rows the model
      can memorise are time-identity proxies (rule_set_version / era) that do not
      survive a time split
      -> the answer is BETTER FEATURES and no amount of waiting helps

This measures which, three ways:

  1. LEARNING CURVE. Train on 10/25/50/75/100% of the train split, 5 seeds each,
     score on the SAME held-out tail (never resampled), for the full feature set,
     a leak-stripped feature set, and the 1-feature price model. If the curve is
     still climbing steeply at 4,772 rows it is (a); if it is flat, or if the
     1-feature price model trained on 10% of the rows already beats the 25-feature
     model at 100%, it is (b).
  2. EXTRAPOLATION. Fit AUC(n) = A_inf - b*n^-c (grid over c, linear for A_inf/b)
     and AUC(n) = a + b*log(n); report both + their RMSE, the marginal AUC of the
     next doubling, and the n needed for +0.01 AUC.
  3. LABEL SUPPLY. training_data.csv rows/day from data/ml-ledger.jsonl, the wider
     labelled universe in data/ml/decisions.csv, and how long 2x / 10x would take.
  4. REGIME. era base rates run 0.596 -> 0.463 -> 0.285 and the tail y-rate is 0.271
     against a train 0.570. Does the all-era model degrade on the current era, and
     does retraining on the recent era alone fix it?

Read-only. Writes data/ml-learning-curve-20261222.json. No RuleSet, no promotion,
no live path, no scripts/recommend.py.

LEAK AUDIT (done here, not inherited): a column is an outcome if it is only knowable
AFTER the position resolves.
  * OUTCOME, dropped: pnl_net_entry, pnl_gross, pnl_net_full (the label is a sign of
    pnl_net_entry, so the money columns ARE the answer), y_net_entry, y_outcome
    (labels), exit_price (the exit), terminal_at (when it terminated), legacy_was_good
    (a prior verdict on the same trade), fee_entry_usd / fee_exit_usd (settlement
    arithmetic), rule-set-era columns duplicated in `era`.
  * NOT an outcome but DROPPED IN THE "clean" VARIANT, because they identify WHEN the
    row happened rather than anything about it: rule_set_version (73 levels, median
    43 rows, y-rate 0.800 at v2 -> 0.152 at v73: it is the regime base rate wearing
    an id), era, status (terminal state: closed vs resolved, y 0.528 vs 0.420), and
    fee_rate (set by the rule version, 0.05 on 79% of rows, so it is the same proxy
    under another name — kept only in the "full" variant so the delta is visible).
  * KEPT: entry_price, detected_price, wallet_entry_price, size_usd, observed_size_usd,
    raw_spread / raw_liquidity / raw_volume, wallet_quality_score, category_fit_score,
    entry_timing_score, spread_score, liquidity_score, thesis_score, copy_score,
    horizon_to_resolution_hours, sentiment_* (as-of joins), venue, decision, bot_id.
    sentiment_* is 96.8% null — it is carried, not trusted; it cannot be a source of
    anything but noise.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "training_data.csv"
ML_DIR = ROOT / "data" / "ml"
LEDGER = ROOT / "data" / "ml-ledger.jsonl"
OUT = ROOT / "data" / "ml-learning-curve-20261222.json"

SEEDS = [0, 1, 2, 3, 4]
FRACTIONS = [0.10, 0.25, 0.50, 0.75, 1.00]

CATS = ["venue", "decision", "status", "rule_set_version", "era", "bot_id"]
OUTCOME = {
    "pnl_net_entry", "pnl_gross", "pnl_net_full", "y_net_entry", "y_outcome",
    "exit_price", "terminal_at", "legacy_was_good", "decision_id", "market_id",
    "wallet", "outcome", "fee_entry_usd", "fee_exit_usd", "fee_rate_source",
    "market_question", "fee_rate",
}
TIME_IDENTITY = ["rule_set_version", "era", "status"]


def auc(y, s):
    y = np.asarray(y, float)
    s = np.asarray(s, float)
    ok = ~np.isnan(s)
    y, s = y[ok], s[ok]
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty_like(order, float)
    ranks[order] = np.arange(1, len(s) + 1)
    n1 = y.sum()
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def brier(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(np.mean((p - y) ** 2))


def bss(y, p):
    """Brier skill vs the constant base-rate forecast (0 = no skill at all)."""
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    const = np.full_like(y, y.mean())
    return float(1.0 - np.mean((p - y) ** 2) / np.mean((const - y) ** 2))


def sub_auc(tr, te, feats, ytr, yte, seed, n_est=400, lr=0.03, leaves=31, mcs=30):
    import lightgbm as lgb
    m = lgb.LGBMClassifier(
        n_estimators=n_est, learning_rate=lr, num_leaves=leaves, min_child_samples=mcs,
        subsample=0.9, colsample_bytree=0.8, verbose=-1, random_state=seed,
    )
    m.fit(tr[feats], ytr)
    return m.predict_proba(te[feats])[:, 1]


def fit_power(n, a):
    """AUC(n) = A_inf - b * n^-c ; grid over c, linear least squares for A_inf and b."""
    n = np.asarray(n, float)
    a = np.asarray(a, float)
    best = None
    for c in np.arange(0.02, 2.0, 0.01):
        X = np.column_stack([np.ones_like(n), -n ** (-c)])
        coef, *_ = np.linalg.lstsq(X, a, rcond=None)
        pred = X @ coef
        sse = float(np.sum((a - pred) ** 2))
        if best is None or sse < best[0]:
            best = (sse, coef[0], coef[1], float(c), pred)
    sse, a_inf, b, c, pred = best
    return {
        "form": "AUC(n) = A_inf - b * n^-c",
        "A_inf": round(float(a_inf), 6), "b": round(float(b), 6), "c": round(c, 4),
        "rmse": round(float(np.sqrt(sse / len(n))), 6), "predicted": [round(float(x), 6) for x in pred],
    }


def fit_log(n, a):
    n = np.asarray(n, float)
    a = np.asarray(a, float)
    X = np.column_stack([np.ones_like(n), np.log(n)])
    coef, *_ = np.linalg.lstsq(X, a, rcond=None)
    pred = X @ coef
    return {
        "form": "AUC(n) = a + b*log(n)",
        "a": round(float(coef[0]), 6), "b_per_ln_n": round(float(coef[1]), 6),
        "b_per_doubling": round(float(coef[1] * np.log(2)), 6),
        "rmse": round(float(np.sqrt(np.mean((a - pred) ** 2))), 6),
        "predicted": [round(float(x), 6) for x in pred],
    }


def main():
    import lightgbm as lgb  # noqa: F401  (fail fast if the venv is wrong)

    df = pd.read_csv(CSV, low_memory=False)
    for c in CATS:
        if c in df:
            df[c] = df[c].astype(str).astype("category")
    df["y"] = pd.to_numeric(df["y_net_entry"], errors="coerce")
    df["entry_price"] = pd.to_numeric(df["entry_price"], errors="coerce")
    df["ts"] = pd.to_datetime(df["decision_at"], errors="coerce", utc=True).astype("int64") / 1e9
    df = df.dropna(subset=["y", "entry_price", "ts"]).copy()
    df = df.sort_values("ts").reset_index(drop=True)
    cut = int(len(df) * 0.70)
    tr, te = df.iloc[:cut].copy(), df.iloc[cut:].copy()
    ytr, yte = tr["y"].astype(int).values, te["y"].astype(int).values

    full_feats = [c for c in df.columns
                  if c not in OUTCOME and c not in ("y", "ts")
                  and df[c].dtype.kind in "ifb"] + [c for c in CATS if c in df.columns]
    clean_feats = [c for c in full_feats if c not in TIME_IDENTITY]
    VARIANTS = {
        "price_only": ["entry_price"],
        "full": full_feats,
        "clean": clean_feats,
    }

    # ---- reference points (100% of train, seed 0) --------------------------------
    ref = {
        "raw_entry_price_as_score": {
            "auc": round(auc(yte, te["entry_price"].values), 4),
            "brier": round(brier(yte, te["entry_price"].values), 4),
            "bss": round(bss(yte, te["entry_price"].values), 4),
        },
    }

    # ---- 1. learning curve -------------------------------------------------------
    curve = {v: {f: [] for f in FRACTIONS} for v in VARIANTS}
    for v, feats in VARIANTS.items():
        for f in FRACTIONS:
            n = max(50, int(round(len(tr) * f)))
            for seed in SEEDS:
                rng = np.random.RandomState(1000 + seed)
                idx = rng.choice(len(tr), size=n, replace=False)
                sub = tr.iloc[np.sort(idx)]
                ys = sub["y"].astype(int).values
                p = sub_auc(sub, te, feats, ys, yte, seed)
                k = max(1, int(len(p) * 0.20))
                top = np.argsort(-p)[:k]
                curve[v][f].append({
                    "n": int(n), "auc": round(auc(yte, p), 4), "brier": round(brier(yte, p), 4),
                    "bss": round(bss(yte, p), 4),
                    "top20_mean_pnl_net_entry": round(float(te["pnl_net_entry"].iloc[top].mean()), 4),
                })

    lc = {}
    for v in VARIANTS:
        rows = []
        for f in FRACTIONS:
            rs = curve[v][f]
            aucs = [r["auc"] for r in rs]
            rows.append({
                "fraction_of_train": f,
                "n_train": rs[0]["n"],
                "auc_mean": round(float(np.mean(aucs)), 4),
                "auc_min": round(float(np.min(aucs)), 4),
                "auc_max": round(float(np.max(aucs)), 4),
                "auc_range": round(float(np.max(aucs) - np.min(aucs)), 4),
                "auc_sd": round(float(np.std(aucs)), 4),
                "brier_mean": round(float(np.mean([r["brier"] for r in rs])), 4),
                "brier_min": round(float(np.min([r["brier"] for r in rs])), 4),
                "brier_max": round(float(np.max([r["brier"] for r in rs])), 4),
                "bss_mean": round(float(np.mean([r["bss"] for r in rs])), 4),
                "top20_mean_pnl_net_entry_mean": round(float(np.mean([r["top20_mean_pnl_net_entry"] for r in rs])), 4),
                "top20_mean_pnl_net_entry_min": round(float(np.min([r["top20_mean_pnl_net_entry"] for r in rs])), 4),
                "top20_mean_pnl_net_entry_max": round(float(np.max([r["top20_mean_pnl_net_entry"] for r in rs])), 4),
                "seeds": SEEDS,
            })
        lc[v] = rows

    # ---- 2. extrapolation --------------------------------------------------------
    extrap = {}
    n_tr = len(tr)
    for v in VARIANTS:
        ns = [r["n_train"] for r in lc[v]]
        as_ = [r["auc_mean"] for r in lc[v]]
        pow_fit = fit_power(ns, as_)
        log_fit = fit_log(ns, as_)
        a_now = as_[-1]
        target = a_now + 0.01
        d_double = as_[-1] - as_[-2]                     # last doubling inside the measured range
        d_half = as_[-1] - as_[0]                        # total climb across the 10x range
        n_double_needed = (n_tr * 2 ** (0.01 / d_double)) if d_double > 1e-6 else None
        n_log_needed = (n_tr * float(np.exp(0.01 / log_fit["b_per_ln_n"]))
                        if log_fit["b_per_ln_n"] > 1e-9 else None)
        n_pow_needed = None
        if pow_fit["A_inf"] > target and pow_fit["b"] > 0 and pow_fit["c"] > 0:
            n_pow_needed = float(((pow_fit["b"] / (pow_fit["A_inf"] - target)) ** (1.0 / pow_fit["c"])))
        extrap[v] = {
            "auc_at_full_train": round(a_now, 4),
            "auc_at_10pct_train": round(as_[0], 4),
            "climb_across_10x": round(d_half, 4),
            "marginal_auc_per_doubling_at_top": round(d_double, 4),
            "power_fit": pow_fit,
            "log_fit": log_fit,
            "still_climbing": bool(d_double > 0.001),
            "auc_at_future_n": {
                f"{int(mult)}x": {
                    "n_train": int(n_tr * mult),
                    "log_fit": round(float(log_fit["a"] + log_fit["b_per_ln_n"] * np.log(n_tr * mult)), 4),
                    "power_fit": round(float(pow_fit["A_inf"] - pow_fit["b"] * (n_tr * mult) ** (-pow_fit["c"])), 4),
                } for mult in (2, 5, 10)
            },
            "n_for_plus_0.01_auc": {
                "local_doubling": None if n_double_needed is None else int(round(n_double_needed)),
                "log_fit": None if n_log_needed is None else int(round(n_log_needed)),
                "power_fit": None if n_pow_needed is None else int(round(n_pow_needed)),
                "note": "n_train rows on the SAME 30% tail as the held-out set; None = the fitted "
                        "ceiling never reaches +0.01, i.e. unbounded",
            },
        }

    # ---- 3. label supply ---------------------------------------------------------
    supply = {
        "fit_universe_training_data_csv": {
            "rows": int(len(df)),
            "train": int(len(tr)), "test": int(len(te)),
            "distinct_markets": int(df["market_id"].nunique()),
            "distinct_wallets": int(df["wallet"].nunique()),
            "date_range": [pd.to_datetime(df["ts"].min(), unit="s", utc=True).isoformat(),
                           pd.to_datetime(df["ts"].max(), unit="s", utc=True).isoformat()],
        }
    }
    try:
        led = []
        for line in LEDGER.read_text().strip().split("\n"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("export_rows") is not None:
                led.append((d.get("at"), int(d["export_rows"])))
        led.sort()
        days = pd.to_datetime([a for a, _ in led], utc=True)
        rows = np.array([r for _, r in led], float)
        span_days = (days[-1] - days[0]).total_seconds() / 86400.0
        slope_all = float(np.polyfit(np.arange(len(rows)), rows, 1)[0])
        last14 = rows[-14:] if len(rows) >= 14 else rows
        last14_days = (days[-1] - days[-len(last14)]).total_seconds() / 86400.0
        rate_recent = float((last14[-1] - last14[0]) / last14_days) if last14_days > 0 else float("nan")
        rate_all = float((rows[-1] - rows[0]) / span_days)
        supply["ledger_export_rows"] = {
            "source": str(LEDGER),
            "entries": len(led),
            "first": {"at": led[0][0], "rows": int(rows[0])},
            "last": {"at": led[-1][0], "rows": int(rows[-1])},
            "span_days": round(span_days, 1),
            "rows_per_day_all": round(rate_all, 2),
            "rows_per_day_last14d": round(rate_recent, 2),
            "rows_per_day_per_entry_slope": round(slope_all, 2),
        }
        base = int(rows[-1])
        for label, rate in (("all_time_rate", rate_all), ("recent_14d_rate", rate_recent)):
            supply["ledger_export_rows"][f"days_to_2x_from_{int(base)}_{label}"] = (
                None if rate <= 0 else int(round(base / rate)))
            supply["ledger_export_rows"][f"days_to_10x_from_{int(base)}_{label}"] = (
                None if rate <= 0 else int(round(9 * base / rate)))
        # how long the extrapolated "+0.01 AUC" label set would actually take to exist
        tgt = extrap["clean"]["n_for_plus_0.01_auc"]["log_fit"]
        if tgt:
            supply["days_to_reach_extrapolated_target_rows"] = {
                "target_train_rows": int(tgt),
                "target_total_rows_needed_at_70pct_train": int(round(int(tgt) / 0.70)),
                "extra_rows_beyond_today": int(round(int(tgt) / 0.70)) - int(rows[-1]),
                "days_at_recent_14d_rate": (None if rate_recent <= 0 else
                                            int(round((int(round(int(tgt) / 0.70)) - int(rows[-1])) / rate_recent))),
                "days_at_all_time_rate": (None if rate_all <= 0 else
                                          int(round((int(round(int(tgt) / 0.70)) - int(rows[-1])) / rate_all))),
                "years_at_recent_14d_rate": (None if rate_recent <= 0 else
                                             round((int(round(int(tgt) / 0.70)) - int(rows[-1])) / rate_recent / 365.25, 2)),
            }
    except Exception as e:  # never let a missing ledger kill the measurement
        supply["ledger_export_rows"] = {"error": str(e)}

    dec_path = ML_DIR / "decisions.csv"
    if dec_path.exists():
        d = pd.read_csv(dec_path, low_memory=False,
                        usecols=["decision_id", "decided_at", "label_status", "y_side_win",
                                 "acted_any", "market_id", "resolved_at"])
        dt = pd.to_datetime(d["decided_at"], errors="coerce", utc=True)
        lab = d["y_side_win"].notna()
        days_span = (dt.max() - dt.min()).total_seconds() / 86400.0
        supply["wider_label_universe_data_ml"] = {
            "path": str(dec_path),
            "decisions": int(len(d)),
            "decisions_with_label_y_side_win": int(lab.sum()),
            "decisions_unlabelled": int((~lab).sum()),
            "label_rate": round(float(lab.mean()), 4),
            "labelled_base_rate_y_side_win": round(float(d.loc[lab, "y_side_win"].mean()), 4),
            "acted_any": int((d["acted_any"] > 0).sum()),
            "labelled_and_acted": int((lab & (d["acted_any"] > 0)).sum()),
            "decision_date_range": [str(dt.min()), str(dt.max())],
            "decisions_per_day_over_range": round(float(len(d) / days_span), 1),
            "label_mix": d["label_status"].value_counts().to_dict(),
            "label_is_different": "y_side_win (base rate 0.783) != the fit label y_net_entry "
                                  "(train 0.570, test 0.271): the wider universe is a DIFFERENT "
                                  "question (did the side win) than the fit label (was entry net-positive)",
            "overlap_with_fit_universe_decision_id": int(
                len(set(d["decision_id"].astype(str)) & set(df["decision_id"].astype(str)))),
            "overlap_with_fit_universe_market_id": int(
                len(set(d["market_id"].astype(str)) & set(df["market_id"].astype(str)))),
        }
        # label inflow: how many recently-decided rows are already labelled
        recent = dt >= (dt.max() - pd.Timedelta(days=30))
        old = dt < (dt.max() - pd.Timedelta(days=60))
        supply["wider_label_universe_data_ml"]["labelled_share_last_30d"] = round(
            float(lab[recent].mean()), 4)
        supply["wider_label_universe_data_ml"]["labelled_share_older_than_60d"] = round(
            float(lab[old].mean()), 4)
    else:
        supply["wider_label_universe_data_ml"] = {"error": "missing data/ml/decisions.csv"}

    for f in ("markets.csv", "report.json", "prep-baseline.json"):
        p = ML_DIR / f
        supply.setdefault("data_ml_files", {})[f] = {
            "exists": p.exists(),
            "mtime": pd.Timestamp(p.stat().st_mtime, unit="s", tz="UTC").isoformat() if p.exists() else None,
            "bytes": p.stat().st_size if p.exists() else None,
        }
    if (ML_DIR / "markets.csv").exists():
        supply["data_ml_files"]["markets_csv_rows"] = sum(
            1 for _ in open(ML_DIR / "markets.csv", "rb")) - 1

    # ---- 4. regime ---------------------------------------------------------------
    regime = {
        "base_rate_by_era": {str(k): v for k, v in
                             df.groupby(df["era"].astype(str), observed=True)["y"]
                               .agg(["count", "mean"]).round(4).to_dict(orient="index").items()},
        "base_rate_by_month": {str(k): v for k, v in
                               df.groupby(pd.to_datetime(df["decision_at"], utc=True,
                                                         errors="coerce").dt.to_period("M"))["y"]
                                 .agg(["count", "mean"]).round(4).to_dict(orient="index").items()},
        "train_y_rate": round(float(ytr.mean()), 4),
        "test_y_rate": round(float(yte.mean()), 4),
        "test_era_mix": te["era"].value_counts().to_dict(),
        "test_month_mix": pd.to_datetime(te["decision_at"], utc=True,
                                         errors="coerce").dt.to_period("M").astype(str).value_counts().to_dict(),
    }
    era_names = list(df["era"].cat.categories) if str(df["era"].dtype) == "category" else []
    # (a) all-era model, per-era AUC on the tail + on the era's own rows
    p_all_clean = sub_auc(tr, te, clean_feats, ytr, yte, 0)
    regime["all_era_model_on_tail_by_era"] = {}
    for e in te["era"].unique():
        m = (te["era"].astype(str) == e).values
        if m.sum() >= 30 and 0 < yte[m].mean() < 1:
            regime["all_era_model_on_tail_by_era"][str(e)] = {
                "n": int(m.sum()), "y_rate": round(float(yte[m].mean()), 4),
                "auc_clean_model": round(auc(yte[m], p_all_clean[m]), 4),
                "auc_raw_entry_price": round(auc(yte[m], te["entry_price"].values[m]), 4),
            }
    # (b) train on OLD eras only -> test on the CURRENT era rows (all of them, out of time)
    cur = "exposure-v58plus"
    old_mask = df["era"].astype(str) != cur
    cur_mask = ~old_mask
    tr_old, te_cur = df[old_mask], df[cur_mask]
    p_old_on_cur = sub_auc(tr_old, te_cur, clean_feats,
                           tr_old["y"].astype(int).values, te_cur["y"].astype(int).values, 0)
    y_cur = te_cur["y"].astype(int).values
    regime["old_era_model_on_current_era"] = {
        "trained_on": "all eras except " + cur, "n_train": int(len(tr_old)),
        "evaluated_on": cur, "n_test": int(len(te_cur)), "y_rate_test": round(float(y_cur.mean()), 4),
        "auc_clean_model": round(auc(y_cur, p_old_on_cur), 4),
        "brier_clean_model": round(brier(y_cur, p_old_on_cur), 4),
        "auc_price_only_lgbm": round(auc(y_cur, sub_auc(tr_old, te_cur, ["entry_price"],
                                                       tr_old["y"].astype(int).values, y_cur, 0)), 4),
        "auc_raw_entry_price": round(auc(y_cur, te_cur["entry_price"].values), 4),
    }
    # (c) retrain on the current era alone, time-split inside it (70/30)
    cur_df = df[cur_mask].reset_index(drop=True)
    ccut = int(len(cur_df) * 0.70)
    ctr, cte = cur_df.iloc[:ccut], cur_df.iloc[ccut:]
    yctr, ycte = ctr["y"].astype(int).values, cte["y"].astype(int).values
    p_cur_clean = sub_auc(ctr, cte, clean_feats, yctr, ycte, 0)
    p_cur_price = sub_auc(ctr, cte, ["entry_price"], yctr, ycte, 0)
    p_cur_allera = sub_auc(tr, cte, clean_feats, ytr, ycte, 0)  # all-era train, current-era tail
    regime["current_era_only_time_split"] = {
        "era": cur, "n_train": int(len(ctr)), "n_test": int(len(cte)),
        "train_y_rate": round(float(yctr.mean()), 4), "test_y_rate": round(float(ycte.mean()), 4),
        "auc_clean_model_retrained_on_era": round(auc(ycte, p_cur_clean), 4),
        "brier_clean_model_retrained_on_era": round(brier(ycte, p_cur_clean), 4),
        "auc_price_only_lgbm_same_era": round(auc(ycte, p_cur_price), 4),
        "brier_price_only_lgbm_same_era": round(brier(ycte, p_cur_price), 4),
        "auc_raw_entry_price": round(auc(ycte, cte["entry_price"].values), 4),
        "auc_all_era_model_on_same_rows": round(auc(ycte, p_cur_allera), 4),
        "brier_all_era_model_on_same_rows": round(brier(ycte, p_cur_allera), 4),
        "retrain_helps_auc": round(auc(ycte, p_cur_clean) - auc(ycte, p_cur_allera), 4),
        "retrain_helps_brier": round(brier(ycte, p_cur_allera) - brier(ycte, p_cur_clean), 4),
    }
    # (d) how much of the tail's loss is calibration vs ranking: refit an isotonic-free
    #     constant-rate forecast as the honest null for Brier
    regime["brier_reference"] = {
        "constant_base_rate_on_tail": round(brier(yte, np.full_like(yte, yte.mean(), dtype=float)), 4),
        "raw_entry_price": round(brier(yte, te["entry_price"].values), 4),
    }

    # ---- 5. verdict --------------------------------------------------------------
    clean_full = lc["clean"][-1]
    price_10 = lc["price_only"][0]
    climb = extrap["clean"]["climb_across_10x"]
    d_double = extrap["clean"]["marginal_auc_per_doubling_at_top"]
    beats_price = clean_full["auc_mean"] > ref["raw_entry_price_as_score"]["auc"]
    small_price_beats_big_clean = price_10["auc_mean"] > clean_full["auc_mean"]
    if climb > 0.01 and not small_price_beats_big_clean and beats_price:
        verdict = "MORE DATA"
    elif small_price_beats_big_clean or not beats_price:
        verdict = "BETTER FEATURES"
    else:
        verdict = "NEITHER"

    out = {
        "generatedAt": pd.Timestamp.utcnow().isoformat() + "Z",
        "source": str(CSV),
        "question": "does the ML lane need MORE TRAINING DATA or BETTER FEATURES?",
        "protocol": {
            "split": "time split on decision_at: first 70% train, last 30% test (same as ml-probe-20261222)",
            "train_n": int(len(tr)), "test_n": int(len(te)),
            "label": "y_net_entry",
            "model": "LightGBM binary, n_estimators=400, lr=0.03, num_leaves=31, min_child_samples=30, "
                     "subsample=0.9, colsample_bytree=0.8; ONLY the train-set size varies along the curve",
            "sizes": FRACTIONS, "seeds": SEEDS,
            "subsample": "rows drawn without replacement from the train split, per seed; the test tail is "
                         "never resampled, so every point is scored on the same 2,046 rows",
            "variants": {
                "price_only": ["entry_price"],
                "full": full_feats,
                "clean": clean_feats,
            },
            "leak_audit": {
                "dropped_outcome": sorted(OUTCOME),
                "dropped_time_identity_in_clean": TIME_IDENTITY + ["fee_rate"],
                "kept": clean_feats,
            },
        },
        "reference_100pct_seed0": ref,
        "learning_curve": lc,
        "extrapolation": extrap,
        "label_supply": supply,
        "regime": regime,
        "verdict": {
            "answer": verdict,
            "why": {
                "clean_auc_at_10pct_of_train": lc["clean"][0]["auc_mean"],
                "clean_auc_at_full_train": clean_full["auc_mean"],
                "climb_across_10x_data": round(climb, 4),
                "marginal_auc_per_doubling_at_top": round(d_double, 4),
                "raw_entry_price_auc": ref["raw_entry_price_as_score"]["auc"],
                "price_only_1feature_auc_at_10pct": price_10["auc_mean"],
                "price_only_1feature_auc_at_full": lc["price_only"][-1]["auc_mean"],
                "n_for_plus_0.01_auc_local_doubling": extrap["clean"]["n_for_plus_0.01_auc"]["local_doubling"],
                "n_for_plus_0.01_auc_log_fit": extrap["clean"]["n_for_plus_0.01_auc"]["log_fit"],
                "clean_gap_to_price_only_at_full_data": round(
                    clean_full["auc_mean"] - lc["price_only"][-1]["auc_mean"], 4),
                "clean_gap_to_raw_entry_price": round(
                    clean_full["auc_mean"] - ref["raw_entry_price_as_score"]["auc"], 4),
                "price_only_1feature_at_10pct_vs_clean_at_100pct_gap": round(
                    lc["price_only"][0]["auc_mean"] - clean_full["auc_mean"], 4),
                "bss_at_full_train_clean": clean_full["bss_mean"],
                "best_bss_any_size_clean": max(r["bss_mean"] for r in lc["clean"]),
                "bss_constant_forecast": 0.0,
            },
        },
    }
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out["verdict"], indent=1))
    print("\n--- learning curve (clean) ---")
    for r in lc["clean"]:
        print(f"  n={r['n_train']:>5}  auc {r['auc_mean']:.4f} [{r['auc_min']:.4f},{r['auc_max']:.4f}]"
              f"  brier {r['brier_mean']:.4f}  bss {r['bss_mean']:+.4f}"
              f"  top20pnl {r['top20_mean_pnl_net_entry_mean']:+.4f}"
              f"  [EXIT: label y_net_entry = pnl_net_entry>0]")
    print("--- learning curve (price_only) ---")
    for r in lc["price_only"]:
        print(f"  n={r['n_train']:>5}  auc {r['auc_mean']:.4f} [{r['auc_min']:.4f},{r['auc_max']:.4f}]"
              f"  brier {r['brier_mean']:.4f}"
              f"  [EXIT: label y_net_entry = pnl_net_entry>0]")
    print("--- learning curve (full) ---")
    for r in lc["full"]:
        print(f"  n={r['n_train']:>5}  auc {r['auc_mean']:.4f} [{r['auc_min']:.4f},{r['auc_max']:.4f}]"
              f"  brier {r['brier_mean']:.4f}"
              f"  [EXIT: label y_net_entry = pnl_net_entry>0]")
    print("\n--- extrapolation (clean) ---")
    print(json.dumps(extrap["clean"], indent=1))
    print("\n--- regime ---")
    print(json.dumps(regime, indent=1, default=str))
    print("\nwrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
