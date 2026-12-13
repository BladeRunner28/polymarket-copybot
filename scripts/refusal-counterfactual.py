#!/usr/bin/env python3
"""
refusal-counterfactual.py — what would the candidates we REFUSED have earned?

WHY THIS EXISTS
  Every rule we have is a filter on candidates we never trade, so no amount of analysis of the
  book can say whether a filter is right. The book only contains what survived the rules. This
  instrument settles the REFUSALS instead: take every live-era skip, find the market's actual
  outcome in data/.clob-truth-raw (17,461 CLOB snapshots, 87% carrying a decisive winner flag),
  and price the leg we would have booked.

  Basis: back the outcome at priceAtDecision, hold to settlement, pay 1 if it won else 0.
  Per-unit PnL = (1 - p) on a win, -p on a loss. Break-even hit rate for a band is its mean price.
  So `edge_pp` = hit% - mean_price% is the selection edge, independent of stake size.

WHAT THIS DELIBERATELY DOES NOT MODEL
  - Fill probability. A refused candidate we then chased might never have filled; the unfilled
    population is exactly the class this book has repeatedly mis-credited, so it is excluded from
    claims rather than modelled with a guess.
  - Fees, spread crossing, or exit timing. Hold-to-settlement is the cleanest SELECTION basis:
    it tests whether the candidate was a good bet, not whether our exit policy was good.
  - Correlation. Candidates cluster on the same market and wallet, so row counts overstate
    independence. Both row-level and distinct-market counts are reported; quote the latter.

  Therefore: a NEGATIVE result here is strong evidence a filter was right (the refusals would have
  lost). A POSITIVE result is weaker — it says the candidates would have won, not that we could
  have bought them at that price. Read it as an upper bound on what the filter costs us.

OUTPUT  data/refusal-counterfactual.json  (written only on a full pass; --dry prints and writes not)
USAGE   python3 scripts/refusal-counterfactual.py [--since 1793000000000] [--dry]
"""
import argparse
import json
import os
import sqlite3
import re
import statistics
import sys
import time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
TRUTH_DIR = os.path.join(ROOT, "data", ".clob-truth-raw")
OUT = os.path.join(ROOT, "data", "refusal-counterfactual.json")

# The live era begins 2026-10-27 (ms). Kept as a literal here so the window is explicit and greppable
# rather than hidden behind a helper that could drift.
LIVE_ERA_MS = 1793000000000

# Price bands. Edges are inclusive-low, exclusive-high, except the last which is closed.
BANDS = [(0.00, 0.05), (0.05, 0.20), (0.20, 0.40), (0.40, 0.60), (0.60, 0.80), (0.80, 0.90), (0.90, 1.01)]


def norm_outcome(x):
    """
    Canonical form for comparing OUR outcome label against the venue's winner label.

    These two vocabularies do NOT agree in case: our ObservedTrade rows carry 'YES' / 'NO' /
    'UNDER' / 'RAVENS', while the CLOB snapshot carries 'Yes' / 'No' / 'Under' / 'Luis Gurule'.
    A raw == therefore scores every settled refusal as a loss, which is what this instrument did on
    its first full run - it reported a 1.0% hit rate overall and 0.6% on legs bought at 0.94,
    i.e. a market inverted, which is impossible. Fixed here, once, so no caller re-implements it.
    """
    if x is None:
        return None
    return re.sub(r"\s+", " ", str(x)).strip().lower()


def band_of(p):
    for lo, hi in BANDS:
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return "out-of-range"


# 2026-12-13 (profit review): the band table answers "which PRICES do we refuse"; it cannot answer
# "which FILTER is expensive", and every gate change so far has been argued from the book (survivors)
# rather than from the refusals. This maps a risk string to the gate that produced it so the same
# hold-to-settlement counterfactual can be read per filter.
REASON_RULES = [
    ("drift gate (moved against us)", ("drifted", "too late")),
    ("time-to-resolution floor", ("resolves in", "< min")),
    ("band skip (STANDARD 0.4-0.6)", ("band skip",)),
    ("category blacklist", ("blacklist",)),
    ("liquidity floor", ("liquidity",)),
    ("confidence floor", ("confidence", "< min")),
    ("dedupe / coalesce", ("coalesced", "dedupe")),
    ("spread cap", ("spread",)),
    ("hour blackout", ("hour blackout",)),
    ("mean-reversion risk", ("mean reversion",)),
    ("open-position cap", ("open-position cap",)),
    ("category position cap", ("category cap", "per-category")),
    ("wallet daily copy cap", ("wallet daily copy cap",)),
    ("exposure cap", ("exposure cap",)),
    ("near-certainty price", ("near certainty",)),
    ("market notional cap", ("market notional",)),
]


def reason_class(text):
    t = (text or "").lower()
    for label, keys in REASON_RULES:
        if all(k in t for k in keys):
            return label
    return "other"


def load_truth():
    """condition_id -> {'winner': outcome name or None, 'closed': bool, 'end': iso}"""
    truth = {}
    if not os.path.isdir(TRUTH_DIR):
        return truth
    for name in os.listdir(TRUTH_DIR):
        if not name.endswith(".json"):
            continue
        cid = name[:-5]
        try:
            with open(os.path.join(TRUTH_DIR, name)) as fh:
                j = json.load(fh)
        except Exception:
            continue
        toks = j.get("tokens") or []
        winners = [t.get("outcome") for t in toks if t.get("winner") is True]
        losers = [t.get("outcome") for t in toks if t.get("winner") is False]
        truth[cid.lower()] = {
            "winner": winners[0] if len(winners) == 1 else None,
            "decisive": bool(winners) and bool(losers),
            "closed": bool(j.get("closed")),
            "end": j.get("end_date_iso"),
        }
    return truth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=LIVE_ERA_MS)
    ap.add_argument("--dry", action="store_true", help="print the report, write no artifact")
    ap.add_argument("--by-reason", action="store_true",
                    help="also price the refusals by the FILTER that produced them "
                         "(sole-reason rows for clean attribution, plus any-reason rows)")
    args = ap.parse_args()

    t0 = time.time()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        """
        SELECT d.marketId, d.priceAtDecision p, d.confidence c, d.ruleSetVersion v,
               o.conditionId cid, o.outcome oc, o.walletAddress w, d.reasonsJson rj, d.risksJson rk,
               d.createdAt at
        FROM DecisionJournal d
        LEFT JOIN ObservedTrade o ON o.id = d.observedTradeId
        WHERE COALESCE(d.isDemo,0)=0
          AND d.decision <> 'copy'
          AND d.priceAtDecision IS NOT NULL
          AND d.createdAt >= ?
        """,
        (args.since,),
    ).fetchall()
    con.close()
    truth = load_truth()

    print(f"refusal rows: {len(rows):,}   truth markets loaded: {len(truth):,}   ({time.time()-t0:.1f}s)")

    cells = defaultdict(lambda: {"n": 0, "w": 0, "pnl": 0.0, "px": [], "markets": set(), "wallets": set()})
    rcells_any = defaultdict(lambda: {"n": 0, "w": 0, "pnl": 0.0, "px": [], "markets": set()})
    rcells_sole = defaultdict(lambda: {"n": 0, "w": 0, "pnl": 0.0, "px": [], "markets": set()})
    ttr_rows = []
    unmatched_cid = 0
    no_truth = 0
    undecided = 0

    for r in rows:
        cid = (r["cid"] or "").lower()
        if not cid:
            unmatched_cid += 1
            continue
        t = truth.get(cid)
        if not t:
            no_truth += 1
            continue
        if not t["decisive"] or t["winner"] is None:
            undecided += 1
            continue
        p = float(r["p"])
        if not (0.0 < p < 1.0):
            continue
        our_out = norm_outcome(r["oc"])
        win_out = norm_outcome(t["winner"])
        if our_out is None or win_out is None:
            continue
        won = (our_out == win_out)
        pnl = (1.0 - p) if won else (-p)
        b = band_of(p)
        c = cells[b]
        c["n"] += 1
        c["w"] += 1 if won else 0
        c["pnl"] += pnl
        c["px"].append(p)
        c["markets"].add(r["marketId"])
        if r["w"]:
            c["wallets"].add(r["w"])

        if args.by_reason:
            try:
                risks = json.loads(r["rk"] or "[]")
            except Exception:
                risks = []
            classes = sorted({reason_class(x) for x in risks})
            if not classes:
                classes = ["other"]
            for cls in classes:  # any-reason: a leg refused for 2 gates counts under both
                rc = rcells_any[cls]
                rc["n"] += 1
                rc["w"] += 1 if won else 0
                rc["pnl"] += pnl
                rc["px"].append(p)
                rc["markets"].add(r["marketId"])
            if len(classes) == 1:  # sole-reason: clean attribution of the filter's own cohort
                rc = rcells_sole[classes[0]]
                rc["n"] += 1
                rc["w"] += 1 if won else 0
                rc["pnl"] += pnl
                rc["px"].append(p)
                rc["markets"].add(r["marketId"])
                if classes[0] == "time-to-resolution floor":
                    ttr_rows.append({"at": r["at"], "p": p, "won": won, "pnl": pnl,
                                     "mid": r["marketId"], "w": r["w"], "risks": risks})

    settled = sum(c["n"] for c in cells.values())
    print(f"settled refusals: {settled:,}   no join to ObservedTrade: {unmatched_cid:,}   "
          f"no truth file: {no_truth:,}   truth not decisive: {undecided:,}")
    print()
    # label-basis-census (2026-12-03, Lane B): this table's two probability columns were
    # printed without a basis, which is the exact class card label-integrity-stdout-basis
    # closed (the census gates every arm below a banner). The basis is the venue's own
    # winner label, NOT our exit sign: a refusal never had a leg to exit.
    print(
        "[basis OUTCOME: hit% = share of REFUSED candidates whose held token is the venue's winning "
        "token (data/.clob-truth-raw winner flag); pay% = mean priceAtDecision, i.e. the break-even hit "
        "rate; edge_pp = hit% - pay%. Hold-to-settlement, no fill/fee/spread/exit modelling.]"
    )
    print(f"{'band':10s} {'n':>7s} {'mkts':>6s} {'hit%':>7s} {'pay%':>7s} {'edge_pp':>8s} {'pnl/$1':>9s} {'verdict':>12s}")
    print("-" * 74)

    out_cells = []
    for lo, hi in BANDS:
        b = f"{lo:.2f}-{hi:.2f}"
        c = cells.get(b)
        if not c or c["n"] == 0:
            continue
        n, w = c["n"], c["w"]
        hit = w / n * 100.0
        pay = statistics.mean(c["px"]) * 100.0
        edge = hit - pay
        pnl_per = c["pnl"] / n
        verdict = "EDGE" if edge > 1.0 else ("cost" if edge < -1.0 else "flat")
        print(f"{b:10s} {n:7,d} {len(c['markets']):6,d} {hit:6.1f}% {pay:6.1f}% {edge:+7.1f} "
              f"{pnl_per:+8.4f} {verdict:>12s}")
        out_cells.append({
            "band": b, "n": n, "distinct_markets": len(c["markets"]),
            "distinct_wallets": len(c["wallets"]),
            "hit_rate": round(hit, 2), "mean_price": round(pay, 2),
            "edge_pp": round(edge, 2), "pnl_per_unit": round(pnl_per, 5),
            "verdict": verdict,
        })

    total_n = sum(c["n"] for c in cells.values())
    total_pnl = sum(c["pnl"] for c in cells.values())
    total_px = statistics.mean([p for c in cells.values() for p in c["px"]]) if total_n else 0
    total_hit = sum(c["w"] for c in cells.values()) / total_n * 100 if total_n else 0
    print("-" * 74)
    print(f"{'ALL':10s} {total_n:7,d} {'':>6s} {total_hit:6.1f}% {total_px*100:6.1f}% "
          f"{total_hit - total_px*100:+7.1f} {total_pnl/total_n:+8.4f}")

    reason_payload = None
    if args.by_reason:
        def _table(title, store):
            print()
            print(title)
            print(f"{'filter':34s} {'n':>7s} {'mkts':>6s} {'hit%':>7s} {'pay%':>7s} {'edge_pp':>8s} {'pnl/$1':>9s}")
            print("-" * 82)
            outr = []
            for cls, c in sorted(store.items(), key=lambda kv: -kv[1]["n"]):
                if c["n"] < 15:
                    continue
                n, w = c["n"], c["w"]
                hit = w / n * 100.0
                pay = statistics.mean(c["px"]) * 100.0
                edge = hit - pay
                print(f"{cls:34s} {n:7,d} {len(c['markets']):6,d} {hit:6.1f}% {pay:6.1f}% "
                      f"{edge:+7.1f} {c['pnl'] / n:+8.4f}")
                outr.append({"filter": cls, "n": n, "distinct_markets": len(c["markets"]),
                             "hit_rate": round(hit, 2), "mean_price": round(pay, 2),
                             "edge_pp": round(edge, 2), "pnl_per_unit": round(c["pnl"] / n, 5)})
            return outr

        print()
        print("[basis SAME as bands: hold-to-settlement at priceAtDecision, venue winner label. "
              "positive edge_pp = the filter REFUSED candidates that would have paid, i.e. its cost; "
              "negative = the filter was right.]")
        sole = _table("SOLE-REASON refusals (this filter was the ONLY refusal on the row)", rcells_sole)
        anyr = _table("ANY-REASON refusals (filter present among several)", rcells_any)
        reason_payload = {"sole": sole, "any": anyr}

        # ---- TTR-floor stress: era stability, price band, concentration, cadence.
        if ttr_rows:
            import re as _re
            now_ms = int(time.time() * 1000)

            def _cell(rows):
                n = len(rows)
                if not n:
                    return None
                hit = sum(1 for x in rows if x["won"]) / n * 100.0
                pay = statistics.mean([x["p"] for x in rows]) * 100.0
                return {"n": n, "mkts": len({x["mid"] for x in rows}),
                        "hit": round(hit, 2), "pay": round(pay, 2),
                        "edge": round(hit - pay, 2),
                        "pnl_per": round(sum(x["pnl"] for x in rows) / n, 5)}

            def _print(label, rows, indent=0):
                c = _cell(rows)
                if not c:
                    return
                print(f"{'  ' * indent}{label:26s} {c['n']:6,d} {c['mkts']:6,d} "
                      f"{c['hit']:6.1f}% {c['pay']:6.1f}% {c['edge']:+7.1f} {c['pnl_per']:+8.4f}")

            print()
            print("TTR-FLOOR STRESS (sole-reason rows only)")
            print(f"{'':28s} {'n':>6s} {'mkts':>6s} {'hit%':>7s} {'pay%':>7s} {'edge_pp':>8s} {'pnl/$1':>9s}")
            print("-" * 78)
            _print("all", ttr_rows)
            for label, lo, hi in (("era <=30d", 0, 30), ("era 31-60d", 30, 60), ("era >60d", 60, 10000)):
                _print(label, [x for x in ttr_rows if lo <= (now_ms - x["at"]) / 86400000.0 < hi], 1)
            for label, lo, hi in (("px 0.00-0.20", 0.0, 0.20), ("px 0.20-0.40", 0.20, 0.40),
                                  ("px 0.40-0.60", 0.40, 0.60), ("px 0.60-0.80", 0.60, 0.80),
                                  ("px 0.80-1.00", 0.80, 1.01)):
                _print(label, [x for x in ttr_rows if lo <= x["p"] < hi], 1)
            # cadence + concentration
            span_days = max(1.0, (max(x["at"] for x in ttr_rows) - min(x["at"] for x in ttr_rows)) / 86400000.0)
            bym = defaultdict(float)
            for x in ttr_rows:
                bym[x["mid"]] += x["pnl"]
            byw = defaultdict(float)
            for x in ttr_rows:
                byw[x["w"]] += x["pnl"]
            tot = sum(x["pnl"] for x in ttr_rows)
            print(f"  cadence: {len(ttr_rows) / span_days:5.1f} sole-reason refusals/day over {span_days:.0f}d")
            # The multiple-testing guard (axis 4): a 30-wallet cohort will always show a winner.
            # Price the cell WITHOUT its top wallet and without its top 5, same basis.
            top_wallet = max(byw, key=lambda k: byw[k]) if byw else None
            top5 = {k for k, _ in sorted(byw.items(), key=lambda kv: -kv[1])[:5]}
            _print("ex-top wallet", [x for x in ttr_rows if x["w"] != top_wallet], 1)
            _print("ex-top 5 wallets", [x for x in ttr_rows if x["w"] not in top5], 1)
            # the 0.4-0.6 cell is the one with enough n to act on: does it survive ex-top-wallet too?
            mid = [x for x in ttr_rows if 0.40 <= x["p"] < 0.60]
            _print("0.4-0.6 cell, ex-top", [x for x in mid if x["w"] != top_wallet], 1)
            _print("0.4-0.6 cell, ex-top5", [x for x in mid if x["w"] not in top5], 1)
            cand = [x for x in mid if x["w"] != top_wallet]
            mid_ex_top = _cell(cand) if cand else None
            mid_ex_top5 = _cell([x for x in mid if x["w"] not in top5])
            print(f"  concentration: top market {max(bym.values()):+.1f} of total {tot:+.1f} "
                  f"({100 * max(bym.values()) / tot if tot else 0:+.0f}%); "
                  f"top wallet {max(byw.values()):+.1f}")
            print(f"  distinct wallets: {len(byw)}")
            reason_payload["ttr_stress"] = {
                "all": _cell(ttr_rows),
                "cadence_per_day": round(len(ttr_rows) / span_days, 2),
                "span_days": round(span_days, 1),
                "top_market_pnl": round(max(bym.values()), 2),
                "top_wallet_pnl": round(max(byw.values()), 2),
                "total_pnl": round(tot, 2),
                "distinct_wallets": len(byw),
                "mid_ex_top": mid_ex_top,
                "mid_ex_top5": mid_ex_top5,
            }

    payload = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generator": "scripts/refusal-counterfactual.py",
        "basis": ("Back each refused candidate at priceAtDecision, hold to settlement, pay 1 on a win "
                  "else 0. Per-unit PnL = (1-p) win / -p loss. Break-even hit = mean price. "
                  "NO fill-probability, fee, spread, or exit-timing modelling — read a positive "
                  "result as an upper bound on what the filter costs, and a negative one as "
                  "evidence the filter was right. Outcome labels are compared case-insensitively "
                  "(our YES/NO/team-name vs the venue's Yes/No/team-name) - a raw comparison scores "
                  "every leg as a loss."),
        "since_ms": args.since,
        "refusal_rows": len(rows),
        "settled_refusals": total_n,
        "unjoined_rows": unmatched_cid,
        "no_truth_file": no_truth,
        "truth_not_decisive": undecided,
        "truth_markets_loaded": len(truth),
        "bands": out_cells,
        "by_reason": reason_payload,
        "all": {
            "n": total_n,
            "hit_rate": round(total_hit, 2),
            "mean_price": round(total_px * 100, 2),
            "edge_pp": round(total_hit - total_px * 100, 2),
            "pnl_per_unit": round(total_pnl / total_n, 5) if total_n else None,
        },
    }
    if args.dry:
        print("\nDRY — artifact not written.")
    else:
        with open(OUT, "w") as fh:
            json.dump(payload, fh, indent=2)
            fh.write("\n")
        print(f"\nwrote {os.path.relpath(OUT, ROOT)}")
    print(f"elapsed {time.time()-t0:.1f}s")


if __name__ == "__main__":
    sys.exit(main())
