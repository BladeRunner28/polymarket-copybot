#!/usr/bin/env python3
"""
FAVOURITE-BAND ACCRUAL + REFUSAL READ  (card profit-favourite-band-taker-read, Lane B)

WHY THIS EXISTS
  The 2026-11-18 profit review (R2, drafts/profit-recs-20261118.md) made one cell a *lead*:
  band 0.80-1.01, 26 positions, +15.4% at the ask. Its decision rule was pre-registered on a
  CLOCK: "propose a band-scoped sizing uplift only at 150 settled favourite intents ...
  Today: 35 intents". Every later backlog note has carried that card as "calendar-bound".

  A clock is only a clock if the population it counts still ARRIVES. The live caps
  (c200MaxEntryPrice 0.80, v47; standardMaxEntryPrice 0.85, v44; symmetric maxEntryPrice 0.88)
  refuse the whole band for C-200 and its top for STANDARD, so the question is whether the
  150-intent bar can ever accrue. This instrument measures that, and then prices the same band
  on the population that DOES arrive: the refused candidates, hold-to-settlement against the
  venue's own winner flag.

WHAT IT PRINTS (each figure carries its basis)
  A. ACTED LEGS in the favourite band (entryPrice >= 0.80) in the regime the bar was written
     on (journal ruleSetVersion >= 68): monthly counts, the last-4 and last-8 week rate, the
     newest leg, and the ETA to the 150-intent bar at that rate.
  B. THE REFUSAL-SIDE READ: every non-copy decision with priceAtDecision in the band,
     sub-band split, joined to data/.clob-truth-raw and priced hold-to-settlement (row level
     AND distinct-bet level).
  C. CONCENTRATION: per-bet median / mean / ex-top-10 before anyone calls a cell an edge.

BASIS
  A: level = one deduped PaperTrade leg (first per botId|wallet|market|outcome); population =
     PaperTrade isDemo=0, entryPrice in [0.80, 1.01], DecisionJournal.ruleSetVersion >= 68;
     clock = openedAt.
  B: level = one refused DecisionJournal row (a distinct-bet view is printed beside it);
     clock = createdAt; label = OUTCOME (the venue's winning token,
     data/.clob-truth-raw winner flag) -- a refusal never had a leg to exit. NO fill, fee,
     spread or exit modelling: a positive edge is an upper bound on what the refusal costs, a
     negative one evidence the refusal was right.

READ-ONLY: DB mode=ro, no prisma write, no network, no RuleSet read/write.
USAGE: python3 scripts/favourite-band-accrual-read.py [--json PATH] [--selftest]
"""
import argparse
import datetime
import importlib.util
import json
import os
import sqlite3
import statistics
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "prisma", "dev.db")

# The bar this card pre-registered (drafts/profit-recs-20261118.md R2).
BAR_INTENTS = 150
# Live-era anchor of the refusal counterfactual (same literal as scripts/refusal-counterfactual.py).
LIVE_ERA_MS = 1793000000000
# The 2026-11-11T00:00:00Z ledger repair the card's cell was measured after.
REPAIR_MS = 1794355200000
# profit-taker-entry.py's regime floor (the R2 reading was taken on this regime).
MIN_RULE = 68

SUB_BANDS = (("0.80-0.85", 0.80, 0.85), ("0.85-0.90", 0.85, 0.90),
             ("0.90-0.95", 0.90, 0.95), ("0.95-1.01", 0.95, 1.01))
BAND_LO, BAND_HI = 0.80, 1.01


def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(m)
    return m


def iso_to_ms(d):
    return int(datetime.datetime.strptime(d, "%Y-%m-%d").replace(
        tzinfo=datetime.timezone.utc).timestamp() * 1000)


def day_of(ms_val):
    return datetime.datetime.utcfromtimestamp(ms_val / 1000.0).strftime("%Y-%m-%d")


def month_of(ms_val):
    return datetime.datetime.utcfromtimestamp(ms_val / 1000.0).strftime("%Y-%m")


def dedupe_legs(rows):
    seen = set()
    out = []
    for r in rows:
        k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def sub_band_of(p):
    for name, lo, hi in SUB_BANDS:
        if lo <= p < hi:
            return name
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None, help="write the artifact to this path")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row

    acted_rows = con.execute(
        """
        SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
               p.simulatedPositionSize, p.status, p.openedAt, d.ruleSetVersion rv
        FROM PaperTrade p
        LEFT JOIN DecisionJournal d ON d.id = p.decisionJournalId
        WHERE COALESCE(p.isDemo,0)=0 AND p.entryPrice >= ? AND p.entryPrice <= ?
        ORDER BY p.openedAt ASC
        """,
        (BAND_LO, BAND_HI),
    ).fetchall()
    all_acted = dedupe_legs(acted_rows)
    acted = [r for r in all_acted if (r["rv"] or 0) >= MIN_RULE]

    now_ms = int(time.time() * 1000)
    by_month = defaultdict(int)
    by_lane = defaultdict(int)
    for r in acted:
        by_month[month_of(r["openedAt"])] += 1
        by_lane[r["botId"]] += 1

    last_leg = acted[-1] if acted else None
    since_repair = [r for r in acted if r["openedAt"] >= REPAIR_MS]
    W4 = 28 * 86400 * 1000
    W8 = 56 * 86400 * 1000
    last4 = [r for r in acted if r["openedAt"] >= now_ms - W4]
    last8 = [r for r in acted if r["openedAt"] >= now_ms - W8]
    rate4 = len(last4) / 4.0
    rate8 = len(last8) / 8.0
    remaining = max(0, BAR_INTENTS - len(acted))

    print("=" * 92)
    print("A. THE BAR'S OWN POPULATION -- acted favourite-band legs (entryPrice 0.80-1.01), regime v68+")
    print("=" * 92)
    print("[basis ACTED: population = PaperTrade isDemo=0, entryPrice in [0.80,1.01], "
          "DecisionJournal.ruleSetVersion >= 68, dedupe first leg per botId|wallet|market|outcome; "
          "clock = openedAt; level = one deduped leg]")
    print(f"  acted legs, all time (pre-v68 context): {len(all_acted)} | in regime v68+: "
          f"{len(acted)}  | by lane: "
          + ", ".join(f"{k} {v}" for k, v in sorted(by_lane.items())))
    print(f"  the R2 bar is {BAR_INTENTS} settled favourite intents -> {remaining} short")
    print("  monthly counts (regime v68+):")
    for m in sorted(by_month):
        print(f"    {m}: {by_month[m]}")
    print(f"  since the 2026-11-11 ledger repair: {len(since_repair)} legs")
    print(f"  last 4 weeks (28d, clock {day_of(now_ms)}): {len(last4)} legs -> {rate4:.2f} legs/week")
    print(f"  last 8 weeks (56d, clock {day_of(now_ms)}): {len(last8)} legs -> {rate8:.2f} legs/week")
    if last_leg:
        print(f"  newest acted leg: {day_of(last_leg['openedAt'])} "
              f"({last_leg['botId']}, entry {last_leg['entryPrice']:.3f})")
    if rate4 > 0:
        print(f"  ETA to the bar at the 4-week rate: {remaining / rate4:.0f} weeks "
              f"(~{remaining / rate4 / 52.0:.1f} years)")
    else:
        print("  ETA to the bar at the 4-week rate: NEVER (zero acted legs in the last 4 weeks)")
    if rate8 > 0:
        print(f"  ETA to the bar at the 8-week rate: {remaining / rate8:.0f} weeks "
              f"(~{remaining / rate8 / 52.0:.1f} years)")

    refused_flow = con.execute(
        """
        SELECT COUNT(*) FROM DecisionJournal
        WHERE COALESCE(isDemo,0)=0 AND priceAtDecision >= ? AND priceAtDecision <= 1.01
          AND decision <> 'copy' AND createdAt >= ?
        """,
        (BAND_LO, LIVE_ERA_MS),
    ).fetchone()[0]
    print(f"  candidate flow REFUSED in the band since the live-era anchor (2026-10-27): "
          f"{refused_flow:,} decisions")

    rc = _mod("refusal_counterfactual", os.path.join(HERE, "refusal-counterfactual.py"))
    truth = rc.load_truth()

    rows = con.execute(
        """
        SELECT d.marketId, d.priceAtDecision p, o.conditionId cid, o.outcome oc,
               o.walletAddress w, d.reasonsJson rj
        FROM DecisionJournal d
        LEFT JOIN ObservedTrade o ON o.id = d.observedTradeId
        WHERE COALESCE(d.isDemo,0)=0
          AND d.decision <> 'copy'
          AND d.priceAtDecision IS NOT NULL AND d.priceAtDecision >= ? AND d.priceAtDecision <= 1.01
          AND d.createdAt >= ?
        """,
        (BAND_LO, LIVE_ERA_MS),
    ).fetchall()
    con.close()

    cells = {}
    for name, _, _ in SUB_BANDS:
        cells[name] = {"n": 0, "w": 0, "pnl": 0.0, "px": [], "markets": set(),
                       "wallets": set(),
                       "bets": defaultdict(lambda: {"n": 0, "w": 0, "pnl": 0.0, "px": []})}
    no_truth = undecided = unmatched = reason_blank = 0
    skipped_price = skipped_outcome = 0

    for r in rows:
        try:
            if not json.loads(r["rj"] or "[]"):
                reason_blank += 1
        except Exception:
            reason_blank += 1
        cid = (r["cid"] or "").lower()
        if not cid:
            unmatched += 1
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
            skipped_price += 1
            continue
        our_out = rc.norm_outcome(r["oc"])
        win_out = rc.norm_outcome(t["winner"])
        if our_out is None or win_out is None:
            skipped_outcome += 1
            continue
        won = (our_out == win_out)
        pnl = (1.0 - p) if won else (-p)
        b = sub_band_of(p)
        if b is None:
            continue
        c = cells[b]
        c["n"] += 1
        c["w"] += 1 if won else 0
        c["pnl"] += pnl
        c["px"].append(p)
        c["markets"].add(r["marketId"])
        if r["w"]:
            c["wallets"].add(r["w"])
        bk = c["bets"][(str(r["marketId"] or ""), our_out)]
        bk["n"] += 1
        bk["w"] += 1 if won else 0
        bk["pnl"] += pnl
        bk["px"].append(p)

    print()
    print("=" * 92)
    print("B. THE REFUSAL SIDE -- the same band on the candidates the caps REFUSE")
    print("=" * 92)
    print("[basis OUTCOME: hit% = share of REFUSED candidates whose held token is the venue's "
          "winning token (data/.clob-truth-raw winner flag); pay% = mean priceAtDecision, the "
          "break-even hit rate; edge_pp = hit% - pay%. Hold-to-settlement, no fill/fee/spread/"
          "exit modelling. population = DecisionJournal non-copy decisions, isDemo=0, "
          "priceAtDecision in the band, clock = createdAt >= 2026-10-27; level = one refused row]")
    print(f"  refusal rows in band: {len(rows):,} | joined to a decisive venue winner: "
          f"{sum(c['n'] for c in cells.values()):,} | no truth file {no_truth:,} | "
          f"not decisive {undecided:,} | no conditionId {unmatched:,}")
    print(f"  excluded: price = 1.00 exactly {skipped_price:,} (no odds: a leg booked at 1.00 pays "
          f"0), unreadable outcome label {skipped_outcome:,}")
    print(f"  reasonsJson empty on {reason_blank:,} of {len(rows):,} rows -- the refusal is "
          f"PRICE-conditional, not cap-attributed")
    print(f"  {'sub-band':10s} {'rows':>6s} {'mkts':>5s} {'wallet':>6s} {'hit%':>6s} {'pay%':>6s} "
          f"{'edge_pp':>8s} {'pnl/$1':>8s} | {'bets':>5s} {'hit%':>6s} {'pay%':>6s} {'edge_pp':>8s}")
    print("  " + "-" * 92)
    out_b = {}
    for name, _, _ in SUB_BANDS:
        c = cells[name]
        if c["n"] == 0:
            print(f"  {name:10s} {0:6d}   (empty)")
            continue
        hit = c["w"] / c["n"] * 100.0
        pay = statistics.mean(c["px"]) * 100.0
        edge = hit - pay
        pnl_per = c["pnl"] / c["n"]
        bets = c["bets"]
        bn = len(bets)
        bwon = sum(1 for v in bets.values() if v["w"] > 0)
        bhit = (bwon / bn * 100.0) if bn else float("nan")
        bpay = (statistics.mean([statistics.mean(v["px"]) for v in bets.values()]) * 100.0
                if bn else float("nan"))
        bpnl = sum(v["pnl"] for v in bets.values()) / bn if bn else float("nan")
        print(f"  {name:10s} {c['n']:6,d} {len(c['markets']):5,d} {len(c['wallets']):6,d} "
              f"{hit:6.1f} {pay:6.1f} {edge:+8.1f} {pnl_per:+8.4f} | {bn:5,d} {bhit:6.1f} "
              f"{bpay:6.1f} {bhit - bpay:+8.1f}")
        out_b[name] = {"rows": c["n"], "markets": len(c["markets"]), "wallets": len(c["wallets"]),
                       "hit_pct": round(hit, 2), "pay_pct": round(pay, 2),
                       "edge_pp": round(edge, 2), "pnl_per_unit": round(pnl_per, 5),
                       "bets": bn, "bet_hit_pct": round(bhit, 2), "bet_pay_pct": round(bpay, 2),
                       "bet_edge_pp": round(bhit - bpay, 2),
                       "bet_pnl_per_unit": round(bpnl, 5)}

    print()
    print("=" * 92)
    print("C. CONCENTRATION -- is any positive cell a tail?")
    print("=" * 92)
    print("[basis OUTCOME: per-bet pnl/$1 across distinct (marketId, outcome) bets; level = one "
          "bet; population = same refused rows as B]")
    out_c = {}
    for name, _, _ in SUB_BANDS:
        bets = cells[name]["bets"]
        if not bets:
            continue
        per_bet = sorted(v["pnl"] / v["n"] for v in bets.values())
        med = statistics.median(per_bet)
        total = sum(per_bet)
        ex10 = total - sum(per_bet[-10:]) if len(per_bet) > 10 else None
        print(f"  {name:10s} bets {len(per_bet):4,d}  median bet pnl/$1 {med:+.4f}  "
              f"mean {total / len(per_bet):+.4f}  "
              + (f"ex-top-10 sum {ex10:+.4f}" if ex10 is not None
                 else "ex-top-10 n/a (<10 bets)"))
        out_c[name] = {"bets": len(per_bet), "median_bet_pnl_per_unit": round(med, 5),
                       "ex_top10_sum_bet_pnl": None if ex10 is None else round(ex10, 4)}

    if a.json:
        art = {
            "generated_at_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bar_intents": BAR_INTENTS,
            "acted_regime_v68": {
                "n": len(acted), "all_time_pre_v68_context": len(all_acted),
                "by_month": dict(sorted(by_month.items())),
                "since_repair_2026_11_11": len(since_repair), "last4w": len(last4),
                "last8w": len(last8), "rate_per_week_4w": round(rate4, 4),
                "rate_per_week_8w": round(rate8, 4),
                "newest_leg": day_of(last_leg["openedAt"]) if last_leg else None,
                "eta_weeks_at_4w_rate": None if rate4 == 0 else round(remaining / rate4, 1),
                "eta_weeks_at_8w_rate": None if rate8 == 0 else round(remaining / rate8, 1),
            },
            "refused_flow_since_2026_10_27": refused_flow,
            "refusal_rows": len(rows),
            "refusal_reason_blank": reason_blank,
            "refusal_excluded_price_1_0": skipped_price,
            "refusal_excluded_outcome_label": skipped_outcome,
            "sub_bands": out_b,
            "concentration": out_c,
        }
        with open(a.json, "w") as fh:
            json.dump(art, fh, indent=2, sort_keys=True)
        print(f"\n  wrote {a.json}")
    return 0


def truth_load_smoke():
    rc = _mod("refusal_counterfactual", os.path.join(HERE, "refusal-counterfactual.py"))
    t = rc.load_truth()
    assert isinstance(t, dict), "load_truth must return a dict"
    for k, v in list(t.items())[:200]:
        assert "winner" in v and "decisive" in v, "truth entry shape"
    return t


def selftest():
    rows = [
        {"botId": "BANKROLL_200", "walletAddress": "w1", "marketId": "m1", "outcome": "YES"},
        {"botId": "BANKROLL_200", "walletAddress": "w1", "marketId": "m1", "outcome": "YES"},
        {"botId": "STANDARD", "walletAddress": "w1", "marketId": "m1", "outcome": "YES"},
    ]
    assert len(dedupe_legs(rows)) == 2, "dedupe keeps one leg per bot|wallet|market|outcome"
    assert dedupe_legs([]) == [], "empty in, empty out"
    for p, expect in ((0.80, "0.80-0.85"), (0.8499, "0.80-0.85"), (0.85, "0.85-0.90"),
                      (0.9499, "0.90-0.95"), (0.95, "0.95-1.01"), (1.0, "0.95-1.01")):
        assert sub_band_of(p) == expect, f"band of {p} = {sub_band_of(p)}, wanted {expect}"
    assert sub_band_of(0.79) is None and sub_band_of(1.01) is None, "out-of-band must be None"
    assert iso_to_ms("2026-11-11") == REPAIR_MS, "repair anchor must equal 2026-11-11T00:00Z"
    assert iso_to_ms("2026-10-27") >= LIVE_ERA_MS - 86400000, "live-era anchor sanity"
    truth_load_smoke()
    print("selftest PASS: 8/8 arms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
