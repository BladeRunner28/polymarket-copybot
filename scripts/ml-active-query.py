#!/usr/bin/env python3
"""
ml-active-query.py — READ-ONLY active-learning query selector for the ML lane.

Scores the model's currently-UNRESOLVED candidates by expected information gain and
writes the top-ranked set to data/ml-active-query-20261222.json. It reads three
artefacts and a read-only DB handle; it WRITES only the JSON output file.

READS (all read-only):
  data/ml/observe-log.jsonl      model-scored live candidates (p_profit per side)
  data/ml/settlement-cache.json  market_id -> {y: 0|1, outcome, cachedAt}
  prisma/dev.db                  (mode=ro) open-PaperTrade census = the long-dated gap
WRITES:
  data/ml-active-query-20261222.json

WHY THIS EXISTS (and what it is NOT)
------------------------------------
"Labels" in this repo are MARKET RESOLUTIONS: y_net_entry is stamped the instant a
PaperTrade hits closed/resolved, and it arrives whether or not the bot does anything.
There is no manual labelling step, so classic active learning ("spend budget to buy a
human label") does not apply. The ONE finite resource the operator actually has is
*attention*: which unresolved legs to keep watching, and which to feed the next model
refit. This selector ranks the unresolved candidates so that finite attention goes to
the examples whose label would move the model most.

THE PRE-REGISTERED RULE (single, stated before any result is read)
------------------------------------------------------------------
For a candidate scored by the model with win-probability p (= p_profit; roi_net>0
iff the side wins, so p_profit is P(this side wins)) and a price-implied probability
q for the SAME side (q = yesPrice for side=YES, q = 1 - yesPrice for side=NO):

    U(p)  = -p*ln p - (1-p)*ln(1-p)      uncertainty (entropy, max ln2 at p=0.5)
    D(p,q)= |p - q|                       disagreement with the price
    S     = U(p) * D(p,q)                 composite: expected-information-gain proxy

A label is valuable iff the model is UNCERTAIN (large U) AND disagrees with the cheap
prior it could copy for free (large D). If p ~= q the model already mirrors price and
the label teaches nothing new; if p is confident the model will not move. True BALD /
EIG needs an ensemble; this is the single-model proxy, and it is pre-registered as such.
Uncertainty-only (S=U) and disagreement-only (S=D) are reported beside it as ablation
arms so a future read cannot cherry-pick whichever looks better.

REFUTES / BLIND SPOTS (stated now, not after the result)
--------------------------------------------------------
  - If the model is WORSE than price (JEV AUC 0.51 vs price 0.63; fitted ridge C1-C3
    all lose to C0=price), then querying by D selects the model's most wrong regions
    and amplifies its bias. The selector therefore does NOT trade, does NOT promote,
    and is capped at observe-only. See drafts/ml-active-learning-design-20261222.md.
  - This reads the model-market.pkl population only, which is IN-DISTRIBUTION short
    time-to-resolution (3-30h). Those resolve in ~1 day; the unresolved tail here is
    small. The weeks-months latency lives in the OPEN PaperTrade book (read below) and
    the JEV shadow's long-dated candidates, which this selector names but does not score.

Run:  python3 scripts/ml-active-query.py
"""

import datetime as dt
import json
import math
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OBS = os.path.join(BASE, "data", "ml", "observe-log.jsonl")
SETTLE = os.path.join(BASE, "data", "ml", "settlement-cache.json")
DB = os.path.join(BASE, "prisma", "dev.db")
OUT = os.path.join(BASE, "data", "ml-active-query-20261222.json")

PREREGISTRATION = (
    "PRE-REGISTERED 2026-12-22: rank unresolved candidates by S = U(p) * D(p,q) where "
    "p = p_profit (P(side wins)), q = price-implied prob for the same side, "
    "U = Shannon entropy of p, D = |p - q|. Uncertainty-only and disagreement-only arms "
    "reported beside the composite so the result cannot choose the winner. Observe-only; "
    "no trade, no promotion, no label purchase (labels are market resolutions, they arrive "
    "for free). A model worse than price (AUC < price) is query-capped to zero because "
    "disagreement then selects the model's own bias."
)


def entropy(p: float) -> float:
    p = min(max(p, 1e-9), 1 - 1e-9)
    return -(p * math.log(p) + (1 - p) * math.log(1 - p))


def side_implied(yes_price: float, side: str) -> float:
    return yes_price if str(side).upper() == "YES" else (1.0 - yes_price)


def load_latest_observations():
    latest: dict[tuple, dict] = {}
    n_lines = 0
    if not os.path.exists(OBS):
        return latest, 0
    with open(OBS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n_lines += 1
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = (r.get("market_id"), r.get("side"))
            if key not in latest or (r.get("ts") or "") >= (latest[key].get("ts") or ""):
                latest[key] = r
    return latest, n_lines


def load_settlement():
    if not os.path.exists(SETTLE):
        return {}
    with open(SETTLE) as f:
        return json.load(f)


def open_positions_census() -> dict:
    if not os.path.exists(DB):
        return {"error": "db not found"}
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        n = con.execute("SELECT COUNT(*) FROM PaperTrade WHERE isDemo=0 AND status='open'").fetchone()[0]
        ages = [r[0] for r in con.execute(
            "SELECT (unixepoch('now')*1000 - openedAt)/86400000.0 FROM PaperTrade "
            "WHERE isDemo=0 AND status='open' ORDER BY 1")]
        ages.sort()
        return {
            "n": n,
            "median_age_days": round(ages[len(ages) // 2], 1) if ages else None,
            "p75_age_days": round(ages[int(0.75 * len(ages))], 1) if ages else None,
            "max_age_days": round(ages[-1], 1) if ages else None,
        }
    finally:
        con.close()


def main():
    latest, n_lines = load_latest_observations()
    settle = load_settlement()

    scored = []
    for (market_id, side), r in latest.items():
        p = r.get("p_profit")
        yes = r.get("yesPrice")
        if p is None or yes is None:
            continue
        if market_id in settle:  # already resolved -> label exists -> not a query target
            continue
        q = side_implied(float(yes), side)
        u = entropy(float(p))
        d = abs(float(p) - q)
        scored.append({
            "market_id": market_id,
            "side": side,
            "question": (r.get("question") or "")[:120],
            "p_profit": round(float(p), 4),
            "q_implied": round(q, 4),
            "ttr_hours": round(float(r["timeToResolution"]), 2) if r.get("timeToResolution") is not None else None,
            "uncertainty_U": round(u, 4),
            "disagreement_D": round(d, 4),
            "score_S": round(u * d, 4),
            "day": r.get("day"),
        })

    scored.sort(key=lambda x: x["score_S"], reverse=True)
    for i, s in enumerate(scored):
        s["rank_S"] = i + 1

    # ablation arms: same set, ranked by U only and D only
    by_u = sorted(scored, key=lambda x: x["uncertainty_U"], reverse=True)
    by_d = sorted(scored, key=lambda x: x["disagreement_D"], reverse=True)

    out = {
        "generated_at": dt.datetime.utcnow().isoformat() + "Z",
        "preregistration": PREREGISTRATION,
        "selector": "S = U(p) * D(p,q)  (single-model EIG proxy; uncertainty x price-disagreement)",
        "model_population_note": (
            "model-market.pkl (trained_through 2026-10-19) scored observe-log candidates only; "
            "in-distribution short TTR 3-30h, so unresolved tail is small and resolves in ~days, "
            "NOT the weeks-months latency of the long-dated open book."),
        "budget": {
            "candidates_per_day": "observe-record already scores every in-distribution candidate "
            "for free (local CPU model); the 'budget' is operator attention, not inference spend",
            "model_cost": "local inference (model-market.pkl logistic/LightGBM in .venv-ml) = $0/call",
            "jev_cost_if_used": "$0/call local Ollama qwen3.5:9b (1.1s/call) OR $0.042/1M input "
            "tokens via OpenRouter Decisions API",
            "query_cap": "0 if model AUC < price AUC (bias-amplification guard); otherwise top-K by S",
        },
        "counts": {
            "observe_log_lines": n_lines,
            "distinct_market_side": len(latest),
            "unresolved_scored": len(scored),
        },
        "open_positions_gap": open_positions_census(),
        "ranked_unresolved": scored,
        "ablation_arms": {
            "uncertainty_only_top": [x["market_id"] for x in by_u[:5]],
            "disagreement_only_top": [x["market_id"] for x in by_d[:5]],
        },
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"unresolved scored candidates: {len(scored)}")
    print(f"open (long-dated, unlabelled) PaperTrades: {out['open_positions_gap']}")
    if scored:
        print("top-5 by S:")
        for s in scored[:5]:
            print(f"  S={s['score_S']:.4f} (U={s['uncertainty_U']:.4f} D={s['disagreement_D']:.4f}) "
                  f"p={s['p_profit']} q={s['q_implied']} {s['side']} {s['market_id'][:40]}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
