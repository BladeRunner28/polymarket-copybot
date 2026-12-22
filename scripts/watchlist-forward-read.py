#!/usr/bin/env python3
"""watchlist-forward-read — the FORWARD read of the refusal classes the counterfactual says are wrong
(Lane R ask rec-5e149d6abed2, approved 2026-12-22 10:44Z).

BACKGROUND (drafts/skip-lever-scan-20261222.md, deleg_be99be88 task 1): of 387,777 refusal rows,
118,811 can be priced. All refusals were right in aggregate (excess -1.81pp, CI90 [-2.65,-0.97]).
By decision class, deduped to distinct candidates, WATCHLIST was the only class with positive
excess and a CI excluding zero: n=1,468 over 1,019 markets / 117 wallets, win 59.95% at mean entry
price 0.5744 -> +2.51pp CI90 [+0.21, +5.10], ROI +4.37%.

AMENDMENT 2026-12-22 (same day, recorded here because a bar has to be written down BEFORE the
result): the ask's bar was n>=300 watchlist candidates by 2027-02-28. Measured arrival rate of
distinct watchlist candidates: 20 in the last 30 days = 4.7/wk, i.e. n=300 needs ~1.2 years. The bar
is unreachable, so the read runs TWO pre-registered arms from 2026-12-22:

  arm  watchlist-35plus  decision='watchlist', score>=35   n>=40  by 2027-02-28  (the reachable
        version of the original read at 4.7/wk; the CI will be wide and that is the honest price)
  arm  skip-70-80        decision='skip', score 70-79       n>=300 by 2027-02-28  (~93/wk, reachable
        in ~3 weeks). Baseline for this arm measured the same day over the last 30 days: n=353,
        win 43.34% at mean price 40.00% = excess +3.35pp CI90 [-0.09, +7.18], ROI +8.36% - the score
        band just under minCopyScore (80), i.e. the refusals the bot says are almost good enough.

A bar is cleared only if, on the FORWARD cohort: n >= the arm's min_n AND excess CI90 (90% cluster
bootstrap over marketId, 400 draws) excludes zero AND excess >= +3pp AND ROI >= +3%. Clearing raises
a Lane A ask on the approvals page (this script never writes a RuleSet). Not clearing by the due
date kills the lead.

READ-ONLY on prisma/dev.db.
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "prisma" / "dev.db"
TRUTH_DIR = ROOT / "data" / ".clob-truth-raw"
OUT = ROOT / "data" / "watchlist-forward-read.json"
LEDGER = ROOT / "data" / "watchlist-forward-read.jsonl"
READ_START = datetime(2026, 12, 22, tzinfo=timezone.utc)
DUE = datetime(2027, 2, 28, tzinfo=timezone.utc)
MIN_EXCESS_PP = 3.0
MIN_ROI_PCT = 3.0
DRAWS = 400

ARMS = [
    {"name": "watchlist-35plus", "decision": "watchlist", "lo": 35, "hi": 99, "min_n": 40,
     "proposal": "Admit watchlist-scored candidates: lower watchlistScore (35 today) or add a watchlist "
                 "path beneath minCopyScore (80).",
     "revert": "Remove the watchlist path / restore watchlistScore=35."},
    {"name": "skip-70-80", "decision": "skip", "lo": 70, "hi": 80, "min_n": 300,
     "proposal": "Lower minCopyScore 80 -> 70 (admit the 70-79 skip band as a paper-copy candidate).",
     "revert": "Restore minCopyScore=80."},
]


def load_truth():
    truth = {}
    if not TRUTH_DIR.is_dir():
        return truth
    for name in os.listdir(TRUTH_DIR):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(TRUTH_DIR, name)) as fh:
                j = json.load(fh)
        except Exception:
            continue
        toks = j.get("tokens") or []
        winners = [t.get("outcome") for t in toks if t.get("winner") is True]
        losers = [t.get("outcome") for t in toks if t.get("winner") is False]
        truth[name[:-5].lower()] = {
            "winner": winners[0] if len(winners) == 1 else None,
            "decisive": bool(winners) and bool(losers),
        }
    return truth


def boot_ci(pairs, draws=DRAWS, seed=5):
    """Market-clustered 90% bootstrap CI of the mean excess: pairs = [(marketId, excess), ...]."""
    if not pairs:
        return (None, None)
    by = {}
    for mkt, ex in pairs:
        by.setdefault(mkt, []).append(ex)
    keys = list(by)
    n = len(pairs)
    rng = random.Random(seed)
    means = []
    for _ in range(draws):
        tot = 0.0
        for _k in range(len(keys)):
            tot += sum(by[rng.choice(keys)])
        means.append(tot / n)
    means.sort()
    return (means[int(0.05 * draws)], means[int(0.95 * draws) - 1])


def read_arm(cur, truth, arm):
    start_ms = int(READ_START.timestamp() * 1000)
    rows = cur.execute(
        """
        SELECT DJ.walletAddress, OT.conditionId, OT.marketId, OT.outcome, OT.detectedPrice,
               OT.marketCategory, MAX(DJ.copyScore), MIN(DJ.createdAt)
        FROM DecisionJournal DJ
        JOIN ObservedTrade OT ON OT.id = DJ.observedTradeId
        WHERE DJ.isDemo=0 AND DJ.decision=? AND DJ.createdAt >= ?
          AND DJ.copyScore >= ? AND DJ.copyScore < ?
        GROUP BY DJ.walletAddress, OT.conditionId, OT.outcome
        """,
        (arm["decision"], start_ms, arm["lo"], arm["hi"]),
    ).fetchall()

    priced = []
    for _wallet, cid, mkt, outcome, px, _cat, _score, _first in rows:
        t = truth.get((cid or "").lower())
        if not t or not t.get("decisive") or t.get("winner") is None:
            continue
        if px is None or not (0 < px < 1) or not outcome:
            continue
        win = 1.0 if str(outcome).strip().lower() == str(t["winner"]).strip().lower() else 0.0
        priced.append((mkt, win - px, win, px))

    n = len(rows)
    pn = len(priced)
    out = {"arm": arm["name"], "decision": arm["decision"], "scoreBand": [arm["lo"], arm["hi"]],
           "candidates": n, "priced": pn, "min_n": arm["min_n"],
           "truthCoveragePct": round(100 * pn / n, 1) if n else None,
           "needMore": max(0, arm["min_n"] - pn), "cleared": False}
    if pn:
        wins = sum(x[2] for x in priced)
        mean_px = sum(x[3] for x in priced) / pn
        win_rate = wins / pn
        cost = sum(x[3] for x in priced)
        pnl = sum(x[1] for x in priced)
        lo, hi = boot_ci([(x[0], x[1]) for x in priced])
        out.update({
            "winRatePct": round(100 * win_rate, 2), "meanPricePct": round(100 * mean_px, 2),
            "excessPp": round(100 * (win_rate - mean_px), 2),
            "excessCi90Pp": [None if lo is None else round(100 * lo, 2),
                             None if hi is None else round(100 * hi, 2)],
            "roiPct": round(100 * pnl / cost, 2) if cost else None, "pnlPerShare": round(pnl, 3),
        })
        out["cleared"] = bool(
            pn >= arm["min_n"] and lo is not None and lo > 0
            and out["excessPp"] >= MIN_EXCESS_PP and (out["roiPct"] or 0) >= MIN_ROI_PCT
        )
    return out


def recompute():
    truth = load_truth()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = con.cursor()
    arms = [read_arm(cur, truth, a) for a in ARMS]
    out = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "readStart": READ_START.isoformat(), "due": DUE.isoformat(),
        "daysLeft": (DUE - datetime.now(timezone.utc)).days,
        "bar": {"min_excess_pp": MIN_EXCESS_PP, "min_roi_pct": MIN_ROI_PCT,
                "ci": f"90% cluster bootstrap over marketId, {DRAWS} draws"},
        "arms": arms,
        "cleared": [a["arm"] for a in arms if a["cleared"]],
        "amendment": "2026-12-22: original n>=300 watchlist bar unreachable at 4.7/wk (n=300 ~1.2yr); "
                     "watchlist arm restated to n>=40 and skip 70-79 arm added (n>=300, ~93/wk).",
    }
    OUT.write_text(json.dumps(out, indent=1))
    with LEDGER.open("a") as fh:
        fh.write(json.dumps({"at": out["generatedAt"], "arms": [
            {k: a.get(k) for k in ("arm", "candidates", "priced", "winRatePct", "meanPricePct",
                                   "excessPp", "excessCi90Pp", "roiPct", "cleared")} for a in arms]}) + "\n")
    return out


def main() -> int:
    o = recompute()
    quiet = "--quiet" in sys.argv
    lines = []
    for a in o["arms"]:
        head = (f"  {a['arm']:<18} n={a['priced']:<4}/{a['min_n']:<4} "
                f"(cand {a['candidates']}, truth {a['truthCoveragePct']}%)")
        if a["priced"]:
            head += (f"  win {a['winRatePct']}% vs px {a['meanPricePct']}% = {a['excessPp']:+.2f}pp "
                     f"CI90 {a['excessCi90Pp']}  ROI {a['roiPct']}%  " + ("CLEARED" if a["cleared"] else "need %d more" % a["needMore"]))
        lines.append(head)
    if o["cleared"] or not quiet:
        print(f"WATCHLIST FORWARD READ (since {o['readStart'][:10]}, due {o['due'][:10]}, {o['daysLeft']}d left)")
        print("\n".join(lines))
    for a in o["arms"]:
        if a["cleared"]:
            arm = next(x for x in ARMS if x["name"] == a["arm"])
            r = subprocess.run(
                ["python3", "scripts/recommend.py", "--source", "copybot-watchlist-forward-read",
                 "--lane", "A",
                 "--title", f"FORWARD READ CLEARED ({a['arm']}) — {arm['proposal']}",
                 "--proposal", arm["proposal"],
                 "--evidence", json.dumps({k: a.get(k) for k in ("arm", "priced", "candidates", "winRatePct",
                                                                 "meanPricePct", "excessPp", "excessCi90Pp",
                                                                 "roiPct")} | {"generatedAt": o["generatedAt"]}),
                 "--revert", arm["revert"], "--ref", f"data/watchlist-forward-read.json#{a['arm']}"],
                cwd=ROOT, capture_output=True, text=True)
            print("  raised:", (r.stdout or r.stderr).strip()[:200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
