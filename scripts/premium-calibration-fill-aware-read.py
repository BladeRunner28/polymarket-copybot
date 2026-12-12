#!/usr/bin/env python3
"""READ-ONLY: what the premium λ̂ table becomes when the fit is restricted to POSITIONS.

Card: `fill-aware-population-sweep` (2026-12-09, Lane B measurement; the apply is Lane A).

WHY
`scripts/calibrate-premium.py` writes data/premium-calibration.json, which is a SIZING
input (src/lib/premium.ts, src/lib/kelly.ts): v51's x2.0 below 0.20 and v60's 0.5 factor in
0.60-0.80 were justified from its per-band λ̂ / z. Its fit population is
`status IN ('resolved','closed') AND realizedPnl IS NOT NULL` with NO fillStatus filter, so
the 940 C-200 legs the fill resolver proved were never positions (fillStatus='unfilled',
carrying +2,297.07 of booked PnL and a fabricated `realizedPnl > 0` label) sit inside the
fit. This script re-fits the SAME model on the SAME rows with those legs excluded and prints
both arms band by band. It rewrites NO sizing input: `data/premium-calibration.json` is never
touched — moving a sizing input is Lane A, and the decision belongs to the operator. What it DOES
write is its own read artifact, `data/premium-calibration-fill-aware-read.json` (the band table it
just printed) — corrected 2026-12-12, when this docstring still claimed "writes NOTHING" while the
code wrote that file on every run.

INTERPRETER (2026-12-12): this needs numpy AND scipy (WangMLE's optimiser), which the Hermes
`python3` and the Homebrew 3.14 do not have. Run it as `npm run --silent premium:fill-aware`, which
is bound to `./venv-calib/bin/python` with PYTHONPATH cleared — the same venv calibrate-premium.py
uses. The venv is git-ignored and untracked; recreate with
`python3.9 -m venv venv-calib && venv-calib/bin/pip install numpy==2.0.2 scipy==1.13.1`.

BASIS (printed by the run, never assumed): population = BANKROLL_200 settled Polymarket legs
with realizedPnl; level = one leg (no dedupe, exactly as the live script); clock = this run.
The label is the live script's own: 1 if realizedPnl > 0 else 0 (an EXIT label, not the
venue's settlement -- that defect has its own card).

Full population reconciliation: booked = positions + excluded, or exit 2.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import sys
import warnings
from datetime import datetime, timezone

warnings.filterwarnings("ignore", category=RuntimeWarning)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
OUT = os.path.join(ROOT, "data", "premium-calibration-fill-aware-read.json")
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
MIN_BAND_N = 20
# The two bands a live sizing multiplier was justified on (v51 x2.0 under 0.20, v60 0.5 in 0.60-0.80).
SIZING_BANDS = [(0.0, 0.2), (0.6, 0.8)]

sys.path.insert(0, os.path.join(ROOT, "scripts", "vendor", "oracle3"))
from wang_mle import WangMLE, LAMBDA_POLYMARKET  # noqa: E402


def _load(mod_name: str, rel: str):
    spec = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


POP = _load("population", "scripts/lib/population.py")


def rows(fill_aware: bool):
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    sql = ("SELECT entryPrice, realizedPnl FROM PaperTrade WHERE botId='BANKROLL_200'"
           " AND status IN ('resolved','closed') AND realizedPnl IS NOT NULL AND isDemo=0"
           " AND venue='Polymarket'")
    if fill_aware:
        sql += " AND " + POP.fill_aware_sql()
    out = con.execute(sql).fetchall()
    excl = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(realizedPnl),0) FROM PaperTrade WHERE botId='BANKROLL_200'"
        " AND status IN ('resolved','closed') AND realizedPnl IS NOT NULL AND isDemo=0"
        " AND venue='Polymarket' AND fillStatus='unfilled'").fetchone()
    booked = con.execute(
        "SELECT COUNT(*) FROM PaperTrade WHERE botId='BANKROLL_200'"
        " AND status IN ('resolved','closed') AND realizedPnl IS NOT NULL AND isDemo=0"
        " AND venue='Polymarket'").fetchone()[0]
    con.close()
    return out, {"booked": int(booked), "excluded": int(excl[0]),
                 "excludedPnl": round(float(excl[1]), 2)}


def fit_band(sel):
    if len(sel) < MIN_BAND_N:
        return None
    ps = [p for p, _ in sel]
    ys = [1 if pnl > 0 else 0 for _, pnl in sel]
    mle = WangMLE()
    r = mle.fit(prices=ps, outcomes=ys, initial_beta=[LAMBDA_POLYMARKET])
    se = r.se_robust[0] if r.se_robust else float("nan")
    return {"n": int(r.n_obs), "lambda": round(float(r.lambda_hat), 4),
            "se": round(float(se), 4) if se == se else None,
            "z": round(float(r.lambda_hat) / float(se), 2) if se and se == se else None,
            "winRate": round(sum(ys) / len(ys), 4)}


def main() -> int:
    all_rows, pop = rows(False)
    pos_rows, _ = rows(True)
    print(POP.basis_line(population="BANKROLL_200 settled Polymarket legs with realizedPnl",
                         clock="this run (status settled)",
                         level="one leg, NOT deduped (exactly the live fit)",
                         booked=pop["booked"], kept=len(pos_rows), excluded=pop["excluded"],
                         excluded_pnl=pop["excludedPnl"]))
    ok, msg = POP.reconcile(pop["booked"], len(pos_rows), pop["excluded"])
    print("  " + msg)
    if not ok:
        print("POPULATION FAILURE — refusing to fit a decomposition that does not add up")
        return 2

    out = {"generatedAt": datetime.now(timezone.utc).isoformat(),
           "population": pop, "kept": len(pos_rows), "bands": [], "sizingBands": {}}
    print("\n  [basis LAMBDA+EXIT: lambda/z = Wang MLE on the label real 1 if realizedPnl > 0 else 0 (an EXIT"
          " label, NOT the venue's settlement); win% on the same label; live arm = every booked settled leg,"
          " positions arm = the same rows minus fillStatus='unfilled']")
    print("  band        live                        positions                    dLambda  verdict")
    for lo, hi in BANDS:
        print("[basis EXIT: label = 1 if realizedPnl > 0 else 0 on BANKROLL_200 status IN ('resolved','closed') legs with realizedPnl and NO fillStatus filter -- exactly the live script's own label, not the venue's settlement; level = one leg; clock = this run.]")
        a = fit_band([(p, pnl) for p, pnl in all_rows if lo <= p < hi])
        b = fit_band([(p, pnl) for p, pnl in pos_rows if lo <= p < hi])
        if a is None or b is None:
            print(f"  {lo:.2f}-{hi:.2f}   below the n>={MIN_BAND_N} floor on at least one arm "
                  f"(live {a and a['n']}, positions {b and b['n']})")
            out["bands"].append({"lo": lo, "hi": hi, "live": a, "positions": b})
            continue
        dl = round(b["lambda"] - a["lambda"], 4)
        zs = [x for x in (a["z"], b["z"]) if x is not None]
        sign_flip = (a["z"] or 0) * (b["z"] or 0) < 0
        lost_sig = bool(zs) and any(abs(z) >= 2 for z in zs) and not (abs(b["z"] or 0) >= 2)
        gained_sig = bool(zs) and any(abs(z) >= 2 for z in zs) and (abs(b["z"] or 0) >= 2) and not (abs(a["z"] or 0) >= 2)
        verdict = ("SIGN FLIP" if sign_flip else
                   ("significance LOST" if lost_sig else
                    ("significance GAINED" if gained_sig else "unchanged in sign")))
        print(f"  {lo:.2f}-{hi:.2f} n={a['n']:>4} lam={a['lambda']:+.4f} z="
              f"{a['z'] if a['z'] is not None else 0.0:+6.2f} win%={100 * a['winRate']:5.1f} | "
              f"n={b['n']:>4} lam={b['lambda']:+.4f} z="
              f"{b['z'] if b['z'] is not None else 0.0:+6.2f} win%={100 * b['winRate']:5.1f} | "
              f"dLam={dl:+.4f} {verdict}")
        rec = {"lo": lo, "hi": hi, "live": a, "positions": b, "deltaLambda": dl,
               "verdict": verdict}
        out["bands"].append(rec)
        if (lo, hi) in SIZING_BANDS:
            out["sizingBands"][f"{lo}-{hi}"] = rec

    print("\n  UNCHANGED IS NOT THE SAME AS NO CHANGE: the multipliers were justified on λ̂'s sign and")
    print("  |z| in 0.00-0.20 and 0.60-0.80; a moved λ̂ with a surviving verdict still changes every")
    print("  q (and therefore every clip) in the band. Applying this to premium-calibration.json is")
    print("  LANE A and is not done here.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n  wrote {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
