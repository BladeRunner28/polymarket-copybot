#!/usr/bin/env python3
"""
TTR-floor RESIDUAL read -- what is left of the 2-24h band AFTER RuleSet v74?

WHY THIS FILE EXISTS
--------------------
The approved card `profit-floor-ttr-24h-standard` (approvals id
apr-profit-floor-ttr-24h-standard) prices the 2 -> 24h `minTimeToResolutionHours`
raise as "blocking the 2-24h band". Two things have since been measured that the card
does not know about:

  1. the raise is INERT -- the short-TTR lane rescue clears the very skip it adds for
     every leg in [shortTtrMinHours, shortTtrMaxHours] = [2, 72]h
     (scripts/ttr-floor-reach-probe.ts: 0 of 22,464 grid cases move, controls armed).
     So the floor's own value is exactly $0, not the band's PnL.
  2. part of the band was already addressed by a DIFFERENT field: RuleSet v74
     (applied 2026-11-30) skips C-200 Kelly-path copies with a FINAL booked clip
     >= $60 that resolve in <24h (`mainPathShortTtrSkipClipUsd`).

Therefore the only decision left in the band is the RESIDUAL: the 2-24h legs that
v74 does NOT already skip. This script measures that residual on the shadow's own
population, so any follow-on card is priced on reachable legs instead of on a band
whose largest cell is no longer admitted.

POPULATION / BASIS (identical to scripts/ttr-floor-shadow.py, so the numbers reconcile)
    PaperTrade isDemo=0, settled (closed|resolved, realizedPnl not null),
    openedAt >= 2026-10-23 (approval), deduped to one leg per bot|wallet|market|outcome.
    TTR is re-based onto the ENTRY instant from the last MarketSnapshot at/before
    entry+15m (same helper as profit-velocity.py / ttr-floor-shadow.py).
    Cost basis = simulatedPositionSize (DOLLARS AT RISK), never price x size.

v74 PREDICATE PROXY -- stated because it is a proxy, not the live code path
    The live rule reads the SIZER BRANCH (`kellySized`, set only on the C-200 main
    path) plus the final booked clip. A settled PaperTrade row does not store
    kellySized, so this read approximates it as
        botId == 'BANKROLL_200' AND admission path == main AND clip >= $60 AND ttr < 24h
    STANDARD never sets kellySized and the short-TTR lane is excluded at
    scripts/score-trades.ts:921, which is exactly what the two clauses above encode.
    The approximation can only OVER-count the class if a main-path C-200 leg was
    sized by a non-Kelly branch; the leg counts printed here are therefore an upper
    bound on what v74 removes.

READ-ONLY: opens the DB with mode=ro. Writes nothing. Changes no rule, no size.

RUN
    python3 scripts/ttr-floor-residual-read.py
    python3 scripts/ttr-floor-residual-read.py --json   # machine-readable to stdout
"""

import datetime
import json
import random
import sqlite3
import sys
from os.path import dirname, abspath, join

ROOT = dirname(dirname(abspath(__file__)))
DB = join(ROOT, "prisma", "dev.db")

APPROVAL_DATE = "2026-10-23"
BAND_LO_H, BAND_HI_H = 2.0, 24.0
V74_CLIP = 60.0
LANE_WINDOW = (2.0, 72.0)  # shortTtrMinHours, shortTtrMaxHours in live v74


def ms(date_str):
    import datetime

    dt = datetime.datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
    return int(dt.timestamp() * 1000)


# NEVER hardcode this anchor: an epoch typed by hand reads 2026-10-25, two days late,
# silently dropping the first 13 legs of the window (measured). Derive it.
APPROVAL_MS = ms(APPROVAL_DATE)


def cluster_ci(legs, reps=2000, seed=7):
    """Market-clustered bootstrap of notional-weighted ROI, in percent."""
    if not legs:
        return (None, None)
    by = {}
    for l in legs:
        by.setdefault(l["market"], []).append(l)
    keys = list(by)
    if len(keys) < 6:
        return (None, None)  # a 4-cluster CI describes which clusters were drawn
    rng = random.Random(seed)
    out = []
    for _ in range(reps):
        s_p = s_n = 0.0
        for _i in range(len(keys)):
            for l in by[keys[rng.randrange(len(keys))]]:
                s_p += l["pnl"]
                s_n += l["notional"]
        out.append(100.0 * s_p / s_n if s_n else 0.0)
    out.sort()
    return (out[int(0.025 * reps)], out[int(0.975 * reps)])


def stats(legs):
    n = len(legs)
    ntl = sum(l["notional"] for l in legs)
    p = sum(l["pnl"] for l in legs)
    markets = len({l["market"] for l in legs})
    wins = [l["pnl"] for l in legs if l["pnl"] > 0]
    losses = [l["pnl"] for l in legs if l["pnl"] <= 0]
    lo, hi = cluster_ci(legs)
    return {
        "legs": n,
        "markets": markets,
        "notional": round(ntl, 2),
        "pnl": round(p, 2),
        "roi_pct": round(100.0 * p / ntl, 2) if ntl else None,
        "ci_pct": [None if lo is None else round(lo, 1), None if hi is None else round(hi, 1)],
        "carried": sum(1 for l in legs if l["notional"] > 0),
        "win_rate_pct": round(100.0 * len(wins) / n, 1) if n else None,
        "mean_win": round(sum(wins) / len(wins), 2) if wins else None,
        "mean_loss": round(sum(losses) / len(losses), 2) if losses else None,
        "avg_entry": round(sum(l["px"] for l in legs) / n, 3) if n else None,
        "avg_clip": round(ntl / n, 2) if n else None,
    }


def geo_mean_pct(legs):
    """Geometric mean per-leg return -- the compounding check on a payoff-asymmetric arm.

    On a cheap-longshot book this is dominated by full-loss legs (a leg bought at 0.41 that
    expires worthless is -100%), so it is printed WITH the full-loss share rather than alone:
    a -100% geometric mean on a 21%-win cohort means "no leg compounds", not "the cohort loses".
    """
    rs = [l["pnl"] / l["notional"] for l in legs if l["notional"] > 0]
    if not rs:
        return None
    prod = 1.0
    for r in rs:
        prod *= 1.0 + r
        if prod <= 0:
            return -100.0
    return round((prod ** (1.0 / len(rs)) - 1.0) * 100.0, 2)


def tier(clip):
    if clip < 15:
        return "<$15"
    if clip < 30:
        return "$15-30"
    if clip < 60:
        return "$30-60"
    return ">=$60"


def main():
    as_json = "--json" in sys.argv

    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    c.row_factory = sqlite3.Row

    rules = c.execute("SELECT version, rulesJson FROM RuleSet WHERE active=1").fetchone()
    ver = rules["version"]
    rj = json.loads(rules["rulesJson"])

    sql = """SELECT p.status, p.botId AS bot, p.marketId AS market, p.walletAddress AS wallet,
                    p.outcome AS outcome, p.entryPrice AS px,
                    p.simulatedPositionSize AS ntl, p.realizedPnl AS pnl, p.openedAt,
                    COALESCE(p.closedAt, p.resolvedAt) AS settled,
                    j.reasonsJson AS rj
             FROM PaperTrade p
             LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
             WHERE p.isDemo=0 AND p.status IN ('closed','resolved')
               AND p.realizedPnl IS NOT NULL AND p.openedAt >= ?"""

    cache = {}

    def ttr_at_entry(market_id, opened_at):
        key = (market_id, opened_at // 3_600_000)
        if key in cache:
            return cache[key]
        s = c.execute(
            """SELECT timeToResolution, collectedAt FROM MarketSnapshot
               WHERE marketId=? AND collectedAt<=? AND timeToResolution IS NOT NULL
               ORDER BY collectedAt DESC LIMIT 1""",
            (market_id, opened_at + 900_000),
        ).fetchone()
        if s is None:
            cache[key] = None
        else:
            cache[key] = s[0] + (s[1] - opened_at) / 3_600_000.0
        return cache[key]

    def load(since_ms, dedupe=True, settled_by_ms=None):
        """Deduped settled legs opened at/after since_ms, with TTR re-based onto entry.

        dedupe=False reproduces the PRE-2026-11-23 basis, which is the one the historical
        calibration (3,396 legs / -12.95%) was measured on. Keep both available: the forward
        decision basis is deduped, the calibration basis is not, and mixing them is how an
        instrument read "cannot reproduce its own study".

        settled_by_ms reconstructs an AS-OF read: legs whose close/resolve stamp is after the
        cutoff were not in the book the study saw, so including them makes the calibration
        drift with subsequent settlements instead of reproducing the study.
        """
        rows = c.execute(sql, [since_ms]).fetchall()
        out_legs = []
        seen = set()
        unclass = 0
        for r in rows:
            if not r["px"] or r["px"] <= 0 or not r["ntl"] or r["ntl"] <= 0:
                continue
            if settled_by_ms is not None:
                stamp = r["settled"]
                if stamp is None or stamp > settled_by_ms:
                    continue
            k = (r["bot"], r["wallet"], r["market"], r["outcome"])
            if dedupe:
                if k in seen:
                    continue
                seen.add(k)
            ttl = ttr_at_entry(r["market"], r["openedAt"])
            if ttl is None or ttl < 0:
                unclass += 1
                continue
            out_legs.append(
                {
                    "bot": r["bot"],
                    "market": r["market"],
                    "outcome": r["outcome"],
                    "ttl": ttl,
                    "px": float(r["px"]),
                    "notional": float(r["ntl"]),
                    "pnl": float(r["pnl"]),
                    "resolved": r["status"] == "resolved",
                    "lane": bool(r["rj"] and "Short-TTR lane" in r["rj"]),
                    "opened": r["openedAt"],
                }
            )
        return out_legs, unclass

    legs, unclassified = load(APPROVAL_MS)

    band = [l for l in legs if BAND_LO_H <= l["ttl"] < BAND_HI_H]
    kept = [l for l in legs if l["ttl"] >= BAND_HI_H]
    under = [l for l in legs if l["ttl"] < BAND_LO_H]

    def v74_catches(l):
        return l["bot"] == "BANKROLL_200" and not l["lane"] and l["notional"] >= V74_CLIP

    caught = [l for l in band if v74_catches(l)]
    residual = [l for l in band if not v74_catches(l)]

    out = {
        "generated_for": "card profit-floor-ttr-24h-standard / approvals apr-profit-floor-ttr-24h-standard",
        "ruleset_version_read": ver,
        "live_floor_h": rj.get("minTimeToResolutionHours"),
        "lane_window_h": [rj.get("shortTtrMinHours"), rj.get("shortTtrMaxHours")],
        "v74_clip_usd": rj.get("mainPathShortTtrSkipClipUsd"),
        "population": "isDemo=0, settled, openedAt>=%s, deduped bot|wallet|market|outcome"
        % APPROVAL_DATE,
        "settled_legs": len(legs),
        "unclassified_ttr": unclassified,
        "band_2_24h": stats(band),
        "kept_24h_plus": stats(kept),
        "under_live_floor_lt_2h": stats(under),
        "v74_class_removed": stats(caught),
        "residual_after_v74": stats(residual),
        "residual_geo_mean_pct": geo_mean_pct(residual),
        "residual_full_loss_share_pct": round(
            100.0
            * sum(1 for l in residual if l["notional"] > 0 and l["pnl"] / l["notional"] <= -0.95)
            / max(1, sum(1 for l in residual if l["notional"] > 0)),
            1,
        ),
        "band_geo_mean_pct": geo_mean_pct(band),
    }

    # residual by admission path, and by clip tier inside the main path
    out["residual_by_path"] = {
        "short_ttr_lane": stats([l for l in residual if l["lane"]]),
        "main_funnel": stats([l for l in residual if not l["lane"]]),
    }

    def ex_top(legs, k):
        return sorted(legs, key=lambda l: l["pnl"], reverse=True)[k:]

    out["residual_ex_top5"] = stats(ex_top(residual, 5))
    out["residual_ex_top10"] = stats(ex_top(residual, 10))
    out["residual_lane_ex_top5"] = stats(ex_top([l for l in residual if l["lane"]], 5))
    out["v74_class_ex_top5"] = stats(ex_top(caught, 5))

    out["residual_main_by_tier"] = {}
    for t in ["<$15", "$15-30", "$30-60", ">=$60"]:
        out["residual_main_by_tier"][t] = stats(
            [l for l in residual if not l["lane"] and tier(l["notional"]) == t]
        )

    # the FULL band by path x tier, before v74 is subtracted -- so a reader sees where the
    # loss actually sits instead of inferring it from the residual's zero rows
    out["band_main_by_tier"] = {}
    for t in ["<$15", "$15-30", "$30-60", ">=$60"]:
        out["band_main_by_tier"][t] = stats([l for l in band if not l["lane"] and tier(l["notional"]) == t])
    out["band_lane"] = stats([l for l in band if l["lane"]])
    out["band_share_of_settled"] = {
        "legs_pct": round(100.0 * len(band) / max(1, len(legs)), 1),
        "notional_pct": round(
            100.0 * sum(l["notional"] for l in band) / max(1.0, sum(l["notional"] for l in legs)), 1
        ),
    }


    # the lane window's own upper edge: what a shortTtrMaxHours 72 -> 24 move would cost
    lane_24_72 = [l for l in legs if l["lane"] and BAND_HI_H <= l["ttl"] <= LANE_WINDOW[1]]
    out["lane_window_24_72h"] = stats(lane_24_72)

    # --- refutation (b): the flat 0.6-1.0 cells widen to >= +10% on >=150 forward legs
    flat = [l for l in legs if 0.60 <= l["px"] <= 1.0]
    out["refutation_b_flat_0_6_1_0"] = stats(flat)

    # --- refutation (c): 3-7d ex-top-10 below 0% on a 60d read
    cutoff = int(__import__("time").time() * 1000) - 60 * 86400000
    mid = [l for l in legs if 72.0 <= l["ttl"] <= 168.0 and l["opened"] >= cutoff]
    mid_sorted = sorted(mid, key=lambda l: l["pnl"], reverse=True)
    ex10 = mid_sorted[10:]
    out["refutation_c_3_7d_60d"] = stats(mid)
    out["refutation_c_3_7d_60d_ex_top10"] = stats(ex10)

    # --- CALIBRATION ARM: the founding study, re-run on today's DB.
    # The approved card prices "38% of legs in markets resolving within 24h, -13.0% on 3,395
    # legs (CI [-21.8,-4.0])", STANDARD only, ALL TIME. Reproducing it here is what proves this
    # instrument measures the same thing the approval did -- a read that cannot reproduce the
    # study it revisits is an instrument defect, not a finding.
    all_legs, all_unclass = load(0)
    all_legs_raw, _ = load(0, dedupe=False)
    # as-of the approval date: the book the founding study actually saw
    asof_raw, _ = load(0, dedupe=False, settled_by_ms=APPROVAL_MS)
    all_band = [l for l in all_legs if BAND_LO_H <= l["ttl"] < BAND_HI_H]
    all_band_raw = [l for l in all_legs_raw if BAND_LO_H <= l["ttl"] < BAND_HI_H]
    std_band = [l for l in all_band if l["bot"] == "STANDARD"]
    std_band_raw = [l for l in all_band_raw if l["bot"] == "STANDARD"]
    std_band_asof = [
        l for l in asof_raw if BAND_LO_H <= l["ttl"] < BAND_HI_H and l["bot"] == "STANDARD"
    ]
    all_caught = [l for l in all_band if l["bot"] == "BANKROLL_200" and not l["lane"] and l["notional"] >= V74_CLIP]
    out["all_time"] = {
        "population": "isDemo=0, settled, ALL TIME, deduped bot|wallet|market|outcome",
        "settled_legs": len(all_legs),
        "unclassified_ttr": all_unclass,
        "band_2_24h": stats(all_band),
        "standard_only_band": stats(std_band),
        "v74_class_removed": stats(all_caught),
        "residual_after_v74": stats([l for l in all_band if l not in all_caught]),
        "calibration_undeduped_standard_band": stats(std_band_raw),
        "calibration_asof_standard_band": stats(std_band_asof),
        "calibration_target": "3,396 legs at -12.95% (pre-2026-11-23 undeduped basis)",
    }

    # is v74 firing at all? journal rows since the apply that carry the block reason.
    # The apply timestamp comes from the RuleSet row ITSELF -- a hand-typed epoch for
    # this read was 6h in the future and reported "0 legs opened" as a finding.
    v74row = c.execute("SELECT createdAt FROM RuleSet WHERE version=74").fetchone()
    v74_ms = v74row["createdAt"] if v74row else 0
    v74_iso = datetime.datetime.utcfromtimestamp(v74_ms / 1000.0).strftime("%Y-%m-%dT%H:%M:%SZ")
    fired = c.execute(
        """SELECT COUNT(*) FROM DecisionJournal
           WHERE createdAt >= ? AND reasonsJson LIKE '%main-path short-tenor block%'""",
        [v74_ms],
    ).fetchone()[0]
    opened_since = c.execute(
        """SELECT COUNT(*) FROM PaperTrade WHERE isDemo=0 AND openedAt >= ?""",
        [v74_ms],
    ).fetchone()[0]
    out["v74_live_window"] = {
        "since": v74_iso,
        "opened_legs": opened_since,
        "journal_rows_with_block_reason": fired,
        "shadow_file_rows": _count_lines(join(ROOT, "data", "mainpath-ttr-block-shadow.jsonl")),
    }

    if as_json:
        print(json.dumps(out, indent=2))
        return

    print("TTR-floor RESIDUAL read — active RuleSet v%s" % ver)
    print(
        "  live floor=%sh  lane window=[%s, %s]h  v74 mainPathShortTtrSkipClipUsd=%s"
        % (
            rj.get("minTimeToResolutionHours"),
            rj.get("shortTtrMinHours"),
            rj.get("shortTtrMaxHours"),
            rj.get("mainPathShortTtrSkipClipUsd"),
        )
    )
    print("  population: %s" % out["population"])
    print("  settled legs %d, unclassified ttr %d" % (len(legs), unclassified))

    def line(label, s):
        print(
            "  %-26s n=%4d mkts=%4d ntl=$%9.2f pnl=$%9.2f roi=%7s%% CI=%s avg_clip=$%6.2f"
            % (
                label,
                s["legs"],
                s["markets"],
                s["notional"],
                s["pnl"],
                "{:>7.2f}".format(s["roi_pct"]) if s["roi_pct"] is not None else "   n/a",
                s["ci_pct"],
                s["avg_clip"] or 0.0,
            )
        )

    print("\nA. THE BAND, BEFORE v74 IS CONSIDERED")
    line("2-24h band (all)", out["band_2_24h"])
    line("kept >=24h", out["kept_24h_plus"])
    line("<2h (below live floor)", out["under_live_floor_lt_2h"])

    print("\nB. WHAT v74 ALREADY SKIPS  (C-200 main path, clip >= $60, ttr < 24h)")
    line("v74 class (removed)", out["v74_class_removed"])
    line("v74 class ex-top-5", out["v74_class_ex_top5"])

    print("\nC. THE RESIDUAL — the legs a floor raise could ever be said to address")
    line("residual 2-24h", out["residual_after_v74"])
    line("residual ex-top-5", out["residual_ex_top5"])
    line("residual ex-top-10", out["residual_ex_top10"])
    line("residual lane ex-top-5", out["residual_lane_ex_top5"])
    print(
        "    payoff asymmetry: win %s%%, mean win $%s, mean loss $%s, breakeven hit rate = avg entry %s"
        % (
            out["residual_after_v74"]["win_rate_pct"],
            out["residual_after_v74"]["mean_win"],
            out["residual_after_v74"]["mean_loss"],
            out["residual_after_v74"]["avg_entry"],
        )
    )
    print(
        "    compound check: arithmetic ROI %s%% vs GEOMETRIC mean per leg %s%% "
        "(full-loss legs %s%% of the carried cohort — on a cheap-longshot book the geometric "
        "mean measures the absence of compounding, not the loss)"
        % (
            out["residual_after_v74"]["roi_pct"],
            out["residual_geo_mean_pct"],
            out["residual_full_loss_share_pct"],
        )
    )

    print("\nD. RESIDUAL BY ADMISSION PATH")
    for k in ["short_ttr_lane", "main_funnel"]:
        line(k, out["residual_by_path"][k])

    print("\nE. THE FULL BAND BY PATH x CLIP TIER  (before v74 is subtracted — where the loss sits)")
    line("band: short-TTR lane", out["band_lane"])
    for t in ["<$15", "$15-30", "$30-60", ">=$60"]:
        line("band: main " + t, out["band_main_by_tier"][t])
    print(
        "    band share of the settled book: %s%% of legs, %s%% of notional"
        % (out["band_share_of_settled"]["legs_pct"], out["band_share_of_settled"]["notional_pct"])
    )

    print("\nE2. RESIDUAL MAIN-PATH BY CLIP TIER  (the >= $60 row is EMPTY by construction — v74 took it)")
    for t in ["<$15", "$15-30", "$30-60", ">=$60"]:
        line(t, out["residual_main_by_tier"][t])

    print("\nF. THE OTHER LEVER — shortTtrMaxHours 72 -> 24 collateral (lane legs at 24-72h)")
    line("lane 24-72h", out["lane_window_24_72h"])

    print("\nG. IS v74 FIRING?  (a rule that never fires is not an outage — but it is not evidence either)")
    v = out["v74_live_window"]
    print(
        "    since %s: %d legs opened, %d journal rows carry the block reason, %d shadow rows"
        % (v["since"], v["opened_legs"], v["journal_rows_with_block_reason"], v["shadow_file_rows"])
    )

    print("\nH. THE CARD'S OTHER TWO REFUTATION CLAUSES, evaluated instead of left open")
    rb = out["refutation_b_flat_0_6_1_0"]
    print(
        "    (b) flat 0.6-1.0 cells: n=%d roi=%s%% (needs >=150 legs AND >= +10%% to refute)"
        % (rb["legs"], rb["roi_pct"])
    )
    rc = out["refutation_c_3_7d_60d"]
    rc10 = out["refutation_c_3_7d_60d_ex_top10"]
    print(
        "    (c) 3-7d, 60d window: n=%d roi=%s%%, ex-top-10 n=%d roi=%s%% (refutes if ex-top-10 < 0)"
        % (rc["legs"], rc["roi_pct"], rc10["legs"], rc10["roi_pct"])
    )
    print("\nI. CALIBRATION — the founding study re-run on today's DB (STANDARD only, ALL TIME)")
    at = out["all_time"]
    print("    settled legs all-time %d, unclassified ttr %d" % (at["settled_legs"], at["unclassified_ttr"]))
    line("all-time 2-24h (both)", at["band_2_24h"])
    line("all-time STANDARD only", at["standard_only_band"])
    line("all-time v74 class", at["v74_class_removed"])
    line("all-time residual", at["residual_after_v74"])
    line("CALIBRATION (undeduped)", at["calibration_undeduped_standard_band"])
    line("CALIBRATION (as-of 10-23)", at["calibration_asof_standard_band"])
    print("    target: %s" % at["calibration_target"])
    print(
        "    the approved card quotes 3,395 legs at -13.0%% CI [-21.8,-4.0] on STANDARD, all time —"
    )
    print("    compare with the STANDARD-only row above; a mismatch means the instrument differs, not the book.")

    print("\n  reach note: the 2->24h floor itself moves 0 of 22,464 scorer grid cases under v%d" % ver)
    print("  (npx tsx scripts/ttr-floor-reach-probe.ts). Read-only; nothing written.")


def _count_lines(path):
    try:
        with open(path) as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


if __name__ == "__main__":
    main()
