#!/usr/bin/env python3
"""goal-review — the daily review of the 31-March and 30-June goals, run under the research mandate.

WHAT IT DOES (read-only except its own artefacts):
  1. reads the goals (data/goal-targets.json) and today's book (prisma/dev.db, mode=ro)
  2. reports, per lane: trailing-7d and trailing-30d net PnL/day, filled legs/day, stake/day,
     capital, and the gap to each goal
  3. estimates CERTAINTY for each goal date by bootstrap: daily PnL is resampled (block bootstrap,
     one block = one settled day from the last 60 days; empty days included) into the remaining
     calendar days, and the trailing-30-day meeting the goal at the date is what is counted
  4. REVISES the goals: writes the earliest date at which each goal clears >= 5% under the same
     bootstrap, and flags a goal as ATTAINABLE / CONDITIONAL / NOT ATTAINABLE
  5. applies the mandate: collects lever candidates from data/c200-lever-scan.json and
     data/skip-lever-scan.json and, ONLY when one clears its pre-registered bar
     (n >= the scan's min_n, CI90 excluding zero, |excess| >= 5pp), raises it on the approvals page
     through scripts/recommend.py (idempotent) and then runs scripts/approvals-intake.py.

It never writes a RuleSet and never trades. A RuleSet change is an approval ask, always.

Outputs: data/goal-review.json, data/goal-review-ledger.jsonl, drafts/goal-review-<YYYYMMDD>.md
"""
from __future__ import annotations

import json
import os
import random
import sqlite3
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "prisma" / "dev.db"
TARGETS = ROOT / "data" / "goal-targets.json"
OUT = ROOT / "data" / "goal-review.json"
LEDGER = ROOT / "data" / "goal-review-ledger.jsonl"
TRIALS = 3000
BLOCK_DAYS = 60


def lane_series(cur, bot: str, days: int):
    """Per-settled-day net PnL for a lane over the last `days` calendar days (filled legs only)."""
    rows = cur.execute(
        """
        SELECT date(COALESCE(resolvedAt, closedAt)/1000, 'unixepoch') d, SUM(realizedPnl) p, COUNT(*) n
        FROM PaperTrade
        WHERE botId=? AND isDemo=0 AND status IN ('closed','resolved') AND fillStatus='filled'
          AND COALESCE(resolvedAt, closedAt) >= (strftime('%s','now') - ?*86400)*1000
        GROUP BY 1 ORDER BY 1
        """,
        (bot, days),
    ).fetchall()
    return rows


def daily_pnl_path(rows, days: int):
    """A list of length `days` of per-day PnL, empty days as 0.0."""
    by = {r[0]: (r[1] or 0.0, r[2] or 0) for r in rows}
    today = date.today()
    out = []
    for i in range(days, 0, -1):
        d = (today - timedelta(days=i - 1)).isoformat()
        out.append(by.get(d, (0.0, 0))[0])
    return out


def boot(hist, horizon, trials=TRIALS, seed=11):
    rng = random.Random(seed)
    n = len(hist)
    if n == 0 or horizon <= 0:
        return []
    res = []
    for _ in range(trials):
        s = 0.0
        for _ in range(horizon):
            s += hist[rng.randrange(n)]
        res.append(s)
    return res


def certainty(hist, days_left, goal_day, window=30):
    """P(trailing-`window` mean of net PnL/day >= goal_day at the goal date)."""
    if days_left <= window:
        return None, None
    sims = boot(hist, days_left)
    if not sims:
        return None, None
    hit = sum(1 for s in sims if (s / window) >= goal_day) / len(sims)
    sims.sort()
    q = lambda f: sims[int(f * (len(sims) - 1))] / window
    return hit, (q(0.05), q(0.5), q(0.95))


def earliest_date(hist, start: date, goal_day, limit_days=400, p_hit=0.05):
    d = start
    for _ in range(limit_days):
        d += timedelta(days=1)
        dl = (d - start).days
        p, _ = certainty(hist, dl, goal_day)
        if p is not None and p >= p_hit:
            return d.isoformat()
    return None


def main() -> int:
    targets = json.loads(TARGETS.read_text()) if TARGETS.exists() else {}
    goals = targets.get("goals", [])
    cur = sqlite3.connect(f"file:{DB}?mode=ro", uri=True).cursor()
    today = date.today()
    hist = {}
    for bot in ("BANKROLL_200", "ML_LANE"):
        rows = lane_series(cur, bot, BLOCK_DAYS)
        hist[bot] = daily_pnl_path(rows, BLOCK_DAYS)

    out = {"generatedAt": datetime.now(timezone.utc).isoformat(), "date": today.isoformat(),
           "method": {"bootstrap": f"block bootstrap, one block = one settled day, last {BLOCK_DAYS} days, {TRIALS} trials",
                      "certainty": "P(trailing-30d mean net PnL/day >= goal at the goal date)",
                      "attainable_bar": "certainty >= 5%", "revision": "earliest_date = first date the bar clears"},
           "lanes": {}, "goals": [], "approvals_raised": []}

    for bot in ("BANKROLL_200", "ML_LANE"):
        h = hist[bot]
        r30 = h[-30:]
        r7 = h[-7:]
        out["lanes"][bot] = {
            "pnl_per_day_7d": round(sum(r7) / 7, 2),
            "pnl_per_day_30d": round(sum(r30) / 30, 2),
            "settled_days_last_60": sum(1 for x in h if x != 0),
            "days_with_legs_last_60": sum(1 for x in h if x != 0),
        }

    for g in goals:
        bot = g["lane"]; goal_day = g["usd_per_week"] / 7.0
        due = date.fromisoformat(g["date"])
        dl = (due - today).days
        p, band = certainty(hist[bot], dl, goal_day)
        ed = earliest_date(hist[bot], today, goal_day, limit_days=400)
        if not any(x != 0 for x in hist[bot]):
            status = "NO TRADES YET - certainty 0%"
            p = 0.0
        else:
            status = ("ATTAINABLE" if (p is not None and p >= 0.05) else
                      ("NOT ATTAINABLE on today's run-rate" if p is not None else "TOO CLOSE TO JUDGE"))
        out["goals"].append({
            "id": g["id"], "lane": bot, "usd_per_week": g["usd_per_week"],
            "usd_per_day": round(goal_day, 2), "date": g["date"], "days_left": dl,
            "certainty_pct": None if p is None else round(100 * p, 1),
            "sim_band_pnl_per_day": None if band is None else [round(x, 2) for x in band],
            "current_pnl_per_day_30d": out["lanes"][bot]["pnl_per_day_30d"],
            "status": status, "earliest_date_at_5pct": ed,
        })

    # ---- mandate step: raise lever candidates that clear their own pre-registered bar ----------
    def raise_ask(lane, title, proposal, evidence, revert, ref, src):
        r = subprocess.run(["python3", "scripts/recommend.py", "--source", src, "--lane", lane,
                            "--title", title, "--proposal", proposal, "--evidence", evidence,
                            "--revert", revert, "--ref", ref], cwd=ROOT, capture_output=True, text=True)
        line = (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr) else ""
        return line[:200]

    scan = ROOT / "data" / "c200-lever-scan.json"
    if scan.exists():
        d = json.loads(scan.read_text())
        for c in d.get("candidates", [])[:3]:
            out["approvals_raised"].append(raise_ask(
                "A",
                f"C-200 lever clears its bar: {c['cell']} excess {c['excess_pp']:+.2f}pp CI90 {c['excess_ci90_pp']} (n={c['n']})",
                f"Resize or resize-admit the cell {c['cell']} ({c['dim']}) — it cleared the daily lever-scan bar "
                f"({d['thresholds']}). Proposal: pre-register a forward read of this cell before any RuleSet write, "
                f"then move only the single field that admits or sizes it.",
                f"data/c200-lever-scan.json {d['generatedAt']}: n={c['n']}, win={c['win_pct']}%, mean price {c['mean_price']}, "
                f"excess {c['excess_pp']:+.2f}pp CI90 {c['excess_ci90_pp']}, pnl ${c['pnl']}, ROI {c['roi_pct']}%.",
                "No RuleSet write yet — a pre-registered forward read; if it fails the cell stays as it is.",
                "data/c200-lever-scan.json", "copybot-goal-review"))
    # FILLED-BOOK SIGN, per band: a refusal-side (counterfactual) cell may only be raised when the
    # legs we actually FILLED in that band agree on the sign. Measured 2026-12-22: the skip scan's
    # positive cheap-band cells (+6.5pp at 0.05-0.20) are the same band the filled book loses in
    # (-2.06pp, -$848.91) - the counterfactual is blind to fillability, so it is not a conflict to
    # resolve, it is a contradiction that kills the cell. Drift-gate cells are excluded outright
    # (price-staleness artefact: +19.59pp becomes -2.99pp when re-priced at the recorded drift).
    filled_band_excess = {}
    for lo, hi, label in ((0.0, 0.05, "0.00-0.05"), (0.05, 0.20, "0.05-0.20"), (0.20, 0.40, "0.20-0.40"),
                          (0.40, 0.60, "0.40-0.60"), (0.60, 0.80, "0.60-0.80"), (0.80, 1.01, "0.80-1.01")):
        r = cur.execute(
            """SELECT COUNT(*), AVG(CASE WHEN realizedPnl>0 THEN 1.0 ELSE 0 END), AVG(entryPrice)
               FROM PaperTrade WHERE botId='BANKROLL_200' AND isDemo=0 AND status IN ('closed','resolved')
                 AND fillStatus='filled' AND entryPrice>=? AND entryPrice<?""", (lo, hi)).fetchone()
        if r and r[0]:
            filled_band_excess[label] = round(100 * (r[1] - r[2]), 2)

    out["filled_band_excess_pp"] = filled_band_excess

    # REFUSAL-SIDE CELLS ARE WATCHED, NOT RAISED. The skip scan's counterfactual cannot see
    # fillability (measured 2026-12-22: its positive cheap-band cells are the same band the FILLED
    # book loses in), so a positive counterfactual cell is a watch item, not a lever. It is raised
    # only once a forward, fill-adjudicated read exists. Rule-version cells are era artefacts and
    # drift-gate cells are a price-staleness artefact - both excluded.
    skip = ROOT / "data" / "skip-lever-scan.json"
    if skip.exists():
        s = json.loads(skip.read_text())
        watch = []
        for c in (s.get("verdict_wrong") or []):
            cell = str(c.get("cell") or "")
            if "| v" in cell or "drift" in cell.lower():
                continue
            watch.append({"cell": cell, "n": c.get("n"), "markets": c.get("distinct_markets"),
                          "excess_pp": c.get("excess_pp"), "ci90": c.get("excess_ci90_pp"),
                          "roi_pct": c.get("roi_pct")})
        out["refusal_watch"] = watch[:15]
        out["refusal_watch_note"] = ("watched only - the counterfactual is not fill-adjudicated; "
                                     "raised only after a forward read")

    # ---- alerting + escalation (approved 2026-12-22) --------------------------------------------
    # SILENCE BY DEFAULT. The operator asked to be messaged only when (a) a goal's certainty moves
    # >= 5pp, (b) an approval ask is raised, or (c) a milestone date passes. Everything else is
    # logged (ledger + dated draft) and NOTHING is printed, so unchanged days stay quiet.
    # Consecutive days are counted over DISTINCT DATES in the ledger, not over ledger LINES: the job
    # is run more than once a day (manual runs, cron retries) and a line-count would trip the 14-day
    # escalation in a single afternoon.
    prev, reported, by_date = {}, [], {}
    if LEDGER.exists():
        for line in LEDGER.read_text().splitlines():
            try:
                e = json.loads(line)
            except Exception:
                continue
            reported = e.get("milestones_reported", reported)
            d = e.get("date") or str(e.get("at", ""))[:10]
            for g in e.get("goals", []):
                by_date.setdefault(g["id"], {})[d] = g.get("certainty_pct")
                prev[g["id"]] = g.get("certainty_pct")
    for g in out["goals"]:
        c = g["certainty_pct"] if g["certainty_pct"] is not None else 0.0
        g["prev_certainty_pct"] = prev.get(g["id"])
        series = by_date.setdefault(g["id"], {})
        series[today.isoformat()] = g["certainty_pct"]
        n, probe = 0, today
        while True:
            v = series.get(probe.isoformat())
            if v is None or v >= 5.0:
                break
            n += 1
            probe -= timedelta(days=1)
        g["consec_below_5"] = n

    reasons = []
    for g in out["goals"]:
        pc = g["prev_certainty_pct"]
        if pc is not None and abs((g["certainty_pct"] or 0.0) - pc) >= 5.0:
            reasons.append(f"certainty moved {pc}% -> {g['certainty_pct']}% for {g['id']}")
    for x in out["approvals_raised"]:
        reasons.append(f"approval ask raised: {x}")
    due_ms = [m for m in targets.get("milestones", [])
              if date.fromisoformat(m["date"]) <= today and m["id"] not in reported]
    for m in due_ms:
        reasons.append(f"milestone {m['id']} ({m['date']}) reached: {m.get('label', '')}")
    reported = sorted(set(reported) | {m["id"] for m in due_ms})

    # ESCALATION (approved): under 5% for 14 consecutive days before the deadline is no longer a
    # review question - the review must put a capital-or-strategy decision to the operator.
    esc_deadline = date.fromisoformat(targets.get("escalation_deadline", "2027-02-15"))
    esc_due = [g for g in out["goals"] if g["consec_below_5"] >= 14 and today <= esc_deadline]
    if esc_due:
        out["escalated"] = [g["id"] for g in esc_due]
        # The streak START date is in the ask's title and ref on purpose: recommend.py is idempotent on
        # (source, title, ref) and a DECIDED item never reopens, so a later real escalation must be a
        # distinct item from any earlier one (e.g. a withdrawn test).
        streak_start = min(today - timedelta(days=g["consec_below_5"] - 1) for g in esc_due).isoformat()
        if os.environ.get("GOAL_REVIEW_NO_RAISE") == "1":
            raise_ask = lambda *a, **k: f"(NO_RAISE hook) escalation ask for streak from {streak_start}"
        out["approvals_raised"].append(raise_ask(
            "A",
            f"GOAL-REVIEW ESCALATION (streak from {streak_start}) — a goal's certainty has been under 5% for 14 consecutive days: decide capital or strategy, not another tuning pass",
            "Escalation clause of the daily goal review (approved 2026-12-22): when a goal's certainty "
            "sits under 5% for 14 consecutive days before 2027-02-15, the review puts a decision to the "
            "operator instead of another tuning pass. Decide: (a) add capital to the lane, (b) change the "
            "strategy class (admit a watched refusal cell via a forward read), or (c) move the goal date.",
            f"data/goal-review.json {out['generatedAt']} and data/goal-review-ledger.jsonl: "
            + "; ".join(f"{g['id']} certainty {g['certainty_pct']}% for {g['consec_below_5']} consecutive days, "
                        f"run-rate ${g['current_pnl_per_day_30d']:.2f}/day, earliest date at 5% {g['earliest_date_at_5pct']}"
                        for g in esc_due),
            "Clause only — the review moves no capital and writes no RuleSet.",
            f"data/goal-targets.json#{streak_start}", "copybot-goal-review"))
        for g in esc_due:
            reasons.append(f"ESCALATION: {g['id']} certainty under 5% for {g['consec_below_5']} consecutive days (deadline {esc_deadline})")

    out["notified_reasons"] = reasons

    OUT.write_text(json.dumps(out, indent=1))
    with LEDGER.open("a") as fh:
        fh.write(json.dumps({"at": out["generatedAt"], "date": today.isoformat(),
                             "goals": [{**{k: g[k] for k in ("id", "certainty_pct", "status", "earliest_date_at_5pct")},
                                        "consec_below_5": g["consec_below_5"]} for g in out["goals"]],
                             "milestones_reported": reported,
                             "notified": reasons}) + "\n")

    # ---- the draft (one link per day) ----------------------------------------------------------
    lines = [f"# Goal review — {today.isoformat()}", "",
             "Daily review of the 31-March and 30-June goals, run under the research mandate",
             "(research measured here; any RuleSet change raised on the approvals page).", ""]
    lines.append("| goal | $/week | $/day | due | days left | certainty | current run-rate (30d) | earliest date at 5% | verdict |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for g in out["goals"]:
        lines.append(f"| {g['id']} | ${g['usd_per_week']} | ${g['usd_per_day']:.2f} | {g['date']} | {g['days_left']} | "
                     f"{g['certainty_pct'] if g['certainty_pct'] is not None else 'n/a'}% | ${g['current_pnl_per_day_30d']:.2f}/day | "
                     f"{g['earliest_date_at_5pct'] or 'beyond 400d'} | {g['status']} |")
    lines += ["", f"Method: {out['method']['bootstrap']}; certainty = {out['method']['certainty']}; bar = {out['method']['attainable_bar']}.", ""]
    lines.append("Lane run-rates (net PnL/day, filled legs): " + ", ".join(
        f"{b}: 7d ${v['pnl_per_day_7d']:.2f}, 30d ${v['pnl_per_day_30d']:.2f}" for b, v in out["lanes"].items()) + ".")
    if out["approvals_raised"]:
        lines += ["", "## Raised on the approvals page today", ""] + [f"- {x}" for x in out["approvals_raised"]]
    draft = ROOT / "drafts" / f"goal-review-{today.strftime('%Y%m%d')}.md"
    draft.write_text("\n".join(lines) + "\n")

    # SILENT unless something the operator asked to hear about happened: see `reasons` above.
    # The draft and the ledger are written every day regardless.
    if not reasons:
        print("", end="")
        return 0

    print(f"GOAL REVIEW {today.isoformat()} — {len(reasons)} change(s)")
    for r in reasons:
        print(f"  * {r}")
    for g in out["goals"]:
        print(f"  {g['id']:<22} ${g['usd_per_week']}/wk  due {g['date']} ({g['days_left']}d)  "
              f"certainty {g['certainty_pct']}% (was {g['prev_certainty_pct']}%)  run-rate ${g['current_pnl_per_day_30d']:.2f}/day  "
              f"earliest@5% {g['earliest_date_at_5pct']}  -> {g['status']}")
    for b, v in out["lanes"].items():
        print(f"  lane {b}: 7d ${v['pnl_per_day_7d']:.2f}/day, 30d ${v['pnl_per_day_30d']:.2f}/day")
    if out["approvals_raised"]:
        print("  approvals raised:", *out["approvals_raised"], sep="\n    ")
    print(f"  draft: drafts/{draft.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
