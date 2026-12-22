#!/usr/bin/env python3
"""ml-probe-20261222 — does ANY model on the current training_data.csv beat the price?

The ML lane's gate is strict (AUC(jev) > AUC(entryPrice) AND Brier better AND n>=50). The JEV
model fails it badly (AUC 0.5109 vs 0.6334). This probe asks the prior question: is the SIGNAL
there at all in the exported features, or is the honest answer that the price already contains
everything the export carries?

Read-only. Writes data/ml-probe-20261222.json. No RuleSet, no promotion, no live path.

Method:
  * label      y_net_entry (1 = net-positive entry) as shipped by export-training-data.ts
  * baseline   entry_price as the score (this is the thing to beat, not a coin flip)
  * model      LightGBM binary, features = everything non-leaky numeric/categorical
  * split      time split on decision_at: train on the first 70%, test on the last 30%
               (a random split would leak across a market's legs and inflate everything)
  * metrics    AUC + Brier on the held-out tail, plus mean pnl_net_entry of the top-20% ranked
               by model vs ranked by entry_price (what a lever would actually have to move)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "training_data.csv"
OUT = ROOT / "data" / "ml-probe-20261222.json"

LEAKY = {
    "pnl_net_entry", "pnl_gross", "pnl_net_full", "y_net_entry", "y_outcome",
    "exit_price", "terminal_at", "legacy_was_good", "review_id", "decision_id",
    "paper_trade_id", "market_question", "market_id", "wallet", "outcome",
    "fee_entry_usd", "fee_exit_usd", "fee_rate", "fee_rate_source",
}
CATS = ["venue", "decision", "status", "rule_set_version", "era", "bot_id"]


def auc(y, s):
    y = np.asarray(y, float); s = np.asarray(s, float)
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty_like(order, float)
    ranks[order] = np.arange(1, len(s) + 1)
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def brier(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(np.mean((p - y) ** 2))


def main():
    df = pd.read_csv(CSV, low_memory=False)
    for c in CATS:
        if c in df:
            df[c] = df[c].astype(str).astype("category")
    df["y"] = pd.to_numeric(df["y_net_entry"], errors="coerce")
    df["entry_price"] = pd.to_numeric(df["entry_price"], errors="coerce")
    df["decision_at"] = pd.to_datetime(df["decision_at"], errors="coerce", utc=True)
    df["decision_at"] = df["decision_at"].astype("int64") / 1e9
    df = df.dropna(subset=["y", "entry_price", "decision_at"]).copy()
    df = df.sort_values("decision_at").reset_index(drop=True)
    cut = int(len(df) * 0.70)
    tr, te = df.iloc[:cut].copy(), df.iloc[cut:].copy()

    feats = [c for c in df.columns
             if c not in LEAKY and c != "y" and c != "decision_at"
             and df[c].dtype.kind in "ifb"]
    feats += [c for c in CATS if c in df.columns]

    import lightgbm as lgb
    Xtr, Xte = tr[feats], te[feats]
    ytr, yte = tr["y"].astype(int), te["y"].astype(int)
    # The price-only model: a 1-feature LGBM on entry_price, same split — that is what the gate
    # compares against, and it is NOT the same as ranking by raw entry_price.
    price_model = lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15,
                                     min_child_samples=40, verbose=-1)
    price_model.fit(Xtr[[ "entry_price" ]], ytr)
    full_model = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31,
                                    min_child_samples=30, subsample=0.9, colsample_bytree=0.8,
                                    verbose=-1)
    full_model.fit(Xtr, ytr)

    p_price = price_model.predict_proba(Xte[["entry_price"]])[:, 1]
    p_full = full_model.predict_proba(Xte)[:, 1]
    yte_np = yte.values

    def top_slice(score, frac=0.20):
        k = max(1, int(len(score) * frac))
        idx = np.argsort(-np.asarray(score))[:k]
        return float(te["pnl_net_entry"].iloc[idx].mean())

    out = {
        "generatedAt": pd.Timestamp.utcnow().isoformat() + "Z",
        "source": str(CSV),
        "split": {"train_n": int(len(tr)), "test_n": int(len(te)),
                  "train_y_rate": float(ytr.mean()), "test_y_rate": float(yte.mean()),
                  "split_on": "decision_at (first 70% train, last 30% test)"},
        "features": feats,
        "baseline_raw_entry_price": {
            "auc": auc(yte_np, te["entry_price"].values),
            "brier_of_price_as_prob": brier(yte_np, te["entry_price"].values),
        },
        "price_only_lgbm": {"auc": auc(yte_np, p_price), "brier": brier(yte_np, p_price)},
        "full_lgbm": {"auc": auc(yte_np, p_full), "brier": brier(yte_np, p_full)},
        "top20_mean_pnl_net_entry": {
            "ranked_by_full_model": top_slice(p_full),
            "ranked_by_price_only_model": top_slice(p_price),
            "ranked_by_raw_entry_price": top_slice(te["entry_price"].values),
            "all_test_rows": float(te["pnl_net_entry"].mean()),
        },
        "verdict": None,
    }
    d_auc = out["full_lgbm"]["auc"] - out["price_only_lgbm"]["auc"]
    out["verdict"] = {
        "auc_gain_over_price_only": round(d_auc, 4),
        "bar": "a feature set is worth a pre-registered shadow only if AUC(full) > AUC(price_only) by >= 0.01 AND top-20% mean net PnL beats the price-only ranking",
        "passes": bool(d_auc >= 0.01 and out["top20_mean_pnl_net_entry"]["ranked_by_full_model"] >
                       out["top20_mean_pnl_net_entry"]["ranked_by_price_only_model"]),
    }
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main())
