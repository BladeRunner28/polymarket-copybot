#!/usr/bin/env python3
"""Significance-tested calibration + hourly-returns analysis on the copybot's
own finished paper trades (port of the jon-becker/prediction-market-analysis
excess-return pattern, MIT).

For each entry-price band and each hour-of-day (ET), computes:
  win_rate, excess_return (win_rate - mean entry price), z-stat (two-sided),
  p-value, N, and realized PnL -- computed TWICE, on two named bases:
    EXIT basis    (realizedPnl > 0): the book. Depends on the exit policy under test.
    OUTCOME basis (did the token win): OutcomeReview.finalOutcome vs the trade outcome.
  The excess-return framing below is a CALIBRATION quantity, so the OUTCOME arm is the
  one it describes; the EXIT arm is the book and is not a probability read.
  p-value, N, and realized PnL.

Excess-return framing: a binary contract bought at price p pays $1 on win, so
per-contract edge = E[won] - p = win_rate - p. se = sqrt(wr(1-wr)/N) under the
null (fair pricing). |z| >= 2 marks a bucket whose edge is unlikely to be noise
-- the significance layer the daily PnL buckets don't have.

Output: console table + data/calibration-analysis.json (for the dashboard /
daily report). No new dependencies -- stdlib sqlite3 + math only.

Usage (project root):  python3 scripts/analyze-calibration.py [--bot BANKROLL_200]
                          [--since YYYY-MM-DD]   # regime filter (ET midnight):
                                                  # only trades opened >= date.
                                                  # Writes data/calibration-analysis-since-<date>.json
                                                  # instead of the canonical file (which the daily
                                                  # report owns). v52 additive observability tooling.
"""
import argparse
import json
import math
import os
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
OUT = os.path.join(ROOT, "data", "calibration-analysis.json")
MIN_BAND_N = 20

# Same bands as calibrate-premium.py / the daily report.
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]


def two_sided_p(z: float) -> float:
    """p = 2*(1 - Phi(|z|)) via math.erf (no scipy needed)."""
    return 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(z) / math.sqrt(2.0))))


def finish_time_ms(row) -> int:
    """openedAt/resolvedAt are Unix-ms ints in dev.db (or ISO strings)."""
    v = row
    if isinstance(v, str):
        try:
            return int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp() * 1000)
        except ValueError:
            return 0
    return int(v or 0)


def dnorm(value) -> str:
    """Comparison key for a token label: alphanumerics only, uppercased.

    Same contract as normalizeOutcomeLabel in src/lib/resolution.ts: the venue writes
    "Yes"/"No", dev.db stores "YES"/"NO", and team markets carry real names.
    """
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()




def band_stats(rows):
    """rows: [(entryPrice, won, realizedPnl)]. Returns band stats dict."""
    n = len(rows)
    wr = sum(1 for _, w, _ in rows if w) / n if n else 0.0
    avg_p = sum(p for p, _, _ in rows) / n if n else 0.0
    excess = wr - avg_p
    se = math.sqrt(wr * (1 - wr) / n) if n else 0.0
    z = excess / se if se > 0 else 0.0
    pnl = sum(pnl for _, _, pnl in rows)
    return {
        "n": n,
        "winRate": round(wr, 4),
        "avgEntry": round(avg_p, 4),
        "excessReturn": round(excess, 4),
        "z": round(z, 3),
        "p": round(two_sided_p(z), 6),
        "significant": abs(z) >= 2.0,
        "realizedPnl": round(pnl, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default="BANKROLL_200")
    ap.add_argument("--since", default=None, help="regime filter: only trades opened >= YYYY-MM-DD (ET midnight)")
    ap.add_argument("--sample", choices=["decision", "raw"], default="decision",
                    help="PUBLISHED sample. Default decision = dedupe B: one leg per walletAddress|marketId|outcome, "
                         "first by openedAt (approved 2027-01-01, rec-fa357f02949c option a). Duplicate accumulation "
                         "rows are pseudo-replication -- they count one bet N times and inflate every z-stat. The RAW "
                         "sample is always computed and printed beside it (artifact key raw). --sample raw writes "
                         "calibration-analysis-raw.json and never the canonical file.")
    ap.add_argument("--dedupe", action="store_true",
                    help="DEPRECATED alias for --sample decision (the pre-2027-01-01 flag; its old key marketId|outcome "
                         "was retracted 2026-12-31 -- it silently deleted 128 other wallets decisions)")

    ap.add_argument("--out", default=None, help="write the artifact here instead of the canonical path (a probe run must not overwrite a published file)")
    args = ap.parse_args()

    since_ms = None
    if args.since:
        since_ms = int(
            datetime.fromisoformat(args.since + "T00:00:00")
            .replace(tzinfo=ZoneInfo("America/New_York"))
            .timestamp()
            * 1000
        )

    con = sqlite3.connect(DB)
    # v48 (2026-09-04 daily report, approved): exclude the phantom-priced
    # legacy Kalshi leg until kalshi-reprice-92 lands — its 0.52-stub rows
    # distorted the 23:00 ET hour stats (85% of that "drain" was Kalshi).
    sql = """SELECT id, entryPrice, realizedPnl, openedAt, marketId, outcome, walletAddress FROM PaperTrade
          WHERE botId=? AND status IN ('resolved','closed')
            AND realizedPnl IS NOT NULL AND isDemo=0
            AND venue != 'Kalshi'
            AND fillStatus IS NOT 'unfilled'"""
    params: list = [args.bot]
    if since_ms is not None:
        sql += " AND openedAt >= ?"
        params.append(since_ms)
    rows = con.execute(sql, params).fetchall()

    # 2026-11-23 self-audit (Lane B, label only -- no query, sample or statistic changed):
    # the venue exclusion above was explained in a code comment and NOWHERE in the output.
    # The printed header said "all-time" and N=2,890 while the EOD report's lifetime settled
    # leg count for the same bot is 2,983; the 93-leg gap is exactly the Kalshi rows this
    # query drops, so a reader cross-checking the two surfaces saw an unexplained over-count
    # in the report (or an unexplained under-count here). The excluded count is now measured
    # and printed, and the hour block names its clock -- `by_hour` is keyed on openedAt, i.e.
    # the ENTRY hour, while "Returns by hour (ET)" read like the settlement hour.
    kalshi_sql = """SELECT COUNT(*) FROM PaperTrade
                    WHERE botId=? AND status IN ('resolved','closed')
                      AND realizedPnl IS NOT NULL AND isDemo=0
                      AND venue = 'Kalshi'"""
    kalshi_params: list = [args.bot]
    if since_ms is not None:
        kalshi_sql += " AND openedAt >= ?"
        kalshi_params.append(since_ms)
    kalshi_excluded = con.execute(kalshi_sql, kalshi_params).fetchone()[0]

    # FILL-AWARE POPULATION (2026-12-09, Lane B reporting repair; no query, sample or
    # statistic changed other than removing rows that were never positions).
    # `fillStatus='unfilled'` means the resolver held positive evidence that the maker
    # level never reached: the leg was never a position, and its realizedPnl is the
    # phantom p(fill)=1 booking (src/lib/paper.ts bookedPnl/isUnfilledLeg). A 0-or-phantom
    # PnL row is NOT a loss signal, so keeping it inside a win-rate denominator is the
    # same defect the dashboard (/), /reports and the EOD moved off on 2026-12-07/08.
    # Measured 2026-12-09: 927 of the 3,273 in-query C-200 legs are unfilled and carry
    # $2,297.07 of phantom PnL (143 phantom wins / 233 phantom losses / 551 zeros), so the
    # published ALL excess return read -0.0923 (z=-9.59, "significantly worse than its
    # prices") where the legs we actually held read -0.0068 (z=-0.54, not significant).
    unfilled_sql = """SELECT COUNT(*) FROM PaperTrade
                       WHERE botId=? AND status IN ('resolved','closed')
                         AND realizedPnl IS NOT NULL AND isDemo=0
                         AND venue != 'Kalshi' AND fillStatus IS 'unfilled'"""
    unfilled_params: list = [args.bot]
    if since_ms is not None:
        unfilled_sql += " AND openedAt >= ?"
        unfilled_params.append(since_ms)
    unfilled_excluded = con.execute(unfilled_sql, unfilled_params).fetchone()[0]

    # Reconciliation denominator: every finished leg of this bot, no row filter at all.
    total_sql = """SELECT COUNT(*) FROM PaperTrade
                    WHERE botId=? AND status IN ('resolved','closed') AND isDemo=0"""
    total_params: list = [args.bot]
    if since_ms is not None:
        total_sql += " AND openedAt >= ?"
        total_params.append(since_ms)
    finished_total = con.execute(total_sql, total_params).fetchone()[0]


    # SETTLEMENT BASIS (2026-10-29, label-integrity-probability-arms).
    # This script declares a PROBABILITY quantity (excess_return = win_rate - mean
    # entry price, the calibration edge of a binary contract) and then computed
    # `won` from OUR EXIT SIGN (`pnl > 0`), i.e. from the exit policy under test.
    # Both arms are now computed on the same population and printed side by side:
    #   EXIT    = realizedPnl > 0            (the book; every leg)
    #   OUTCOME = did this token actually win (OutcomeReview.finalOutcome vs the
    #             trade outcome, normalised) -- only on settlement-knowable legs.
    # The OUTCOME arm is the one the declared metric is about; its cost is
    # coverage, which is printed with it and never extrapolated.
    settlement: dict = {}
    if rows:
        ids = [r[0] for r in rows]
        for i in range(0, len(ids), 400):
            chunk = ids[i : i + 400]
            q = (
                "SELECT paperTradeId, finalOutcome FROM OutcomeReview "
                "WHERE paperTradeId IN (%s) ORDER BY createdAt" % ",".join("?" * len(chunk))
            )
            for ptid, final in con.execute(q, chunk):
                if ptid and final:
                    settlement[ptid] = final  # last review wins (ORDER BY createdAt ASC)
    con.close()

    deduped_from = None

    # SAMPLE SWITCH (2027-01-01, Lane A approved: rec-fa357f02949c option a / apr-calibration-dedupe-decision).
    # Published sample = decision-level dedupe B: first leg by openedAt per
    # walletAddress|marketId|outcome. RAW (every finished leg) is computed beside it and
    # written under the raw key, so neither read can be mistaken for the other.
    # Reporting only: no rule, size, gate, threshold, settlement or book row is touched.
    if args.dedupe:
        args.sample = "decision"  # deprecated alias for the pre-2027-01-01 flag
    wallet_of = {r[0]: (r[6] or "") for r in rows}  # r[6] = walletAddress (appended column)
    if args.sample == "decision":
        seen = {}
        # dedupe B key = wallet|market|outcome (NOT market|outcome: 128 distinct-wallet
        # groups / 423 rows / +$1,651.15 were deleted by that key, measured 2026-12-31)
        for r in sorted(rows, key=lambda x: finish_time_ms(x[3])):
            seen.setdefault((wallet_of.get(r[0], ""), r[4] or "", r[5] or ""), r)
        published_rows = list(seen.values())
        deduped_from = len(rows)
    else:
        published_rows = list(rows)
    raw_rows = [(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows]
    pub_rows = [(r[0], r[1], r[2], r[3], r[4], r[5]) for r in published_rows]

    def compute_sample(rows_in, settlement_map):
        et = ZoneInfo("America/New_York")
        by_band = defaultdict(list)
        by_hour = defaultdict(list)
        by_band_out = defaultdict(list)
        by_hour_out = defaultdict(list)
        outcome_unknown = 0
        for tid, p, pnl, opened, _mid, outcome in rows_in:
            won = pnl > 0  # EXIT basis
            by_band[None].append((p, won, pnl))
            for lo, hi in BANDS:
                if lo <= p < hi:
                    by_band[(lo, hi)].append((p, won, pnl))
            ms = finish_time_ms(opened)
            hour = None
            if ms:
                hour = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).astimezone(et).hour
                by_hour[hour].append((p, won, pnl))
            # OUTCOME basis: the winning token label the review recorded, compared to the
            # token we bought. Anything else (no review, empty label) is UNKNOWN and stays
            # out of the probability arm instead of being counted as a loss.
            final = settlement_map.get(tid)
            won_out = None
            if final:
                won_out = dnorm(final) == dnorm(outcome)
            if won_out is None:
                outcome_unknown += 1
            else:
                by_band_out[None].append((p, won_out, pnl))
                for lo, hi in BANDS:
                    if lo <= p < hi:
                        by_band_out[(lo, hi)].append((p, won_out, pnl))
                if hour is not None:
                    by_hour_out[hour].append((p, won_out, pnl))
        bands_out = []
        lines = []
        all_rows = by_band.pop(None)
        all_rows_out = by_band_out.pop(None)
        total = band_stats(all_rows)  # EXIT basis
        total_out = band_stats(all_rows_out)  # OUTCOME basis
        t_n = total_out["n"]
        t_wr = total_out["winRate"]
        t_ex = total_out["excessReturn"]
        t_z = total_out["z"]
        t_pnl = total_out["realizedPnl"]
        out_lines = [
            f"  ALL:  N={t_n:>5}  win%={t_wr*100:5.1f}  excess={t_ex:+.4f}  (z={t_z:+.2f})  PnL=${t_pnl:+.2f}"
            f"  [basis OUTCOME: did the token win]"
        ]
        e_n = total["n"]
        e_wr = total["winRate"]
        e_ex = total["excessReturn"]
        e_z = total["z"]
        e_pnl = total["realizedPnl"]
        lines.append(
            f"  ALL:  N={e_n:>5}  win%={e_wr*100:5.1f}  excess={e_ex:+.4f}  (z={e_z:+.2f})  PnL=${e_pnl:+.2f}"
            f"  [basis EXIT: realizedPnl>0]"
        )
        for lo, hi in BANDS:
            b = by_band.get((lo, hi), [])
            s = band_stats(b)
            s["band"] = f"{lo:.2f}-{hi:.2f}"
            s["basis"] = "exit"
            s_out = band_stats(by_band_out.get((lo, hi), []))
            s_out["band"] = s["band"]
            s_out["basis"] = "outcome"
            s["outcome"] = s_out
            o_n = s_out["n"]
            o_wr = s_out["winRate"]
            o_ex = s_out["excessReturn"]
            o_z = s_out["z"]
            o_p = s_out["p"]
            o_pnl = s_out["realizedPnl"]
            out_lines.append(
                f"  entry {lo:.2f}-{hi:.2f}: N={o_n:>5}  win%={o_wr*100:5.1f}  excess={o_ex:+.4f}  "
                f"(z={o_z:+.2f}, p={o_p:.4f})  PnL=${o_pnl:+.2f}" + (" **" if s_out["significant"] else "")
                + "  [basis OUTCOME: did the token win]"
            )
            bands_out.append(s)
            flag = " **" if s["significant"] else ""
            q_n = s["n"]
            q_wr = s["winRate"]
            q_ex = s["excessReturn"]
            q_z = s["z"]
            q_p = s["p"]
            q_pnl = s["realizedPnl"]
            lines.append(
                f"  entry {lo:.2f}-{hi:.2f}: N={q_n:>5}  win%={q_wr*100:5.1f}  excess={q_ex:+.4f}  "
                f"(z={q_z:+.2f}, p={q_p:.4f})  PnL=${q_pnl:+.2f}{flag}  [basis EXIT: realizedPnl>0]"
            )
        hours_out = []
        hlines = []
        for h in range(24):
            s = band_stats(by_hour.get(h, []))
            if s["n"] == 0:
                continue
            s["hour"] = h
            s["basis"] = "exit"
            s_out = band_stats(by_hour_out.get(h, []))
            s_out["hour"] = h
            s_out["basis"] = "outcome"
            s["outcome"] = s_out
            hours_out.append(s)
            flag = " **" if s["significant"] else ""
            h_n = s["n"]
            h_wr = s["winRate"]
            h_ex = s["excessReturn"]
            h_z = s["z"]
            h_pnl = s["realizedPnl"]
            hlines.append(
                f"  {h:02d}:00 ET  N={h_n:>4}  win%={h_wr*100:5.1f}  excess={h_ex:+.4f}  (z={h_z:+.2f})  PnL=${h_pnl:+.2f}{flag}  [basis EXIT: realizedPnl>0]"
            )
        return {
            "n": len(rows_in),
            "total": total,
            "totalOutcome": total_out,
            "outcomeCoverage": round(total_out["n"] / max(len(rows_in), 1), 4),
            "outcomeUnknownLegs": outcome_unknown,
            "bands": bands_out,
            "hours": hours_out,
            "lines": lines,
            "out_lines": out_lines,
            "hlines": hlines,
        }
    raw_stats = compute_sample(raw_rows, settlement)
    pub_stats = raw_stats if args.sample == "raw" else compute_sample(pub_rows, settlement)
    total = pub_stats["total"]
    total_out = pub_stats["totalOutcome"]
    t_n = total_out["n"]
    pub_n = pub_stats["n"]
    bands_out = pub_stats["bands"]
    hours_out = pub_stats["hours"]
    lines = pub_stats["lines"]
    out_lines = pub_stats["out_lines"]
    hlines = pub_stats["hlines"]
    outcome_unknown = pub_stats["outcomeUnknownLegs"]
    out = {
        "analyzedAt": datetime.now(timezone.utc).isoformat(),
        "bot": args.bot,
        "since": args.since,
        "sample": "decision-dedupeB" if args.sample == "decision" else "raw",
        "sampleKey": "walletAddress|marketId|outcome, first leg by openedAt (dedupe B)" if args.sample == "decision" else None,
        "deduped": args.sample == "decision",
        "dedupedFromRows": deduped_from,
        "dedupedToRows": len(pub_rows),
        "method": "excess return = win_rate - mean entry price; se=sqrt(wr(1-wr)/N); |z|>=2 significant (port of jon-becker/prediction-market-analysis, MIT)",
        "total": total,
        "totalOutcome": total_out,
        "outcomeCoverage": pub_stats["outcomeCoverage"],
        "outcomeUnknownLegs": outcome_unknown,
        "labelBasis": {
            "sample": "PUBLISHED sample = decision-level dedupe B (one leg per walletAddress|marketId|outcome, first by openedAt), approved 2027-01-01 rec-fa357f02949c option (a); the RAW sample (every finished leg) is written beside it under the raw key and printed below",
            "arm_total_bands_hours": "EXIT = realizedPnl > 0 (the book, every finished leg)",
            "arm_totalOutcome_band_outcome": "OUTCOME = OutcomeReview.finalOutcome vs the trade outcome (settlement-knowable legs only)",
            "why": "the declared quantity (excess_return = win_rate - mean entry price) is a calibration read, so it belongs on the OUTCOME arm; until 2026-10-29 it was computed on the exit sign -- the exit policy under test",
            "rule": "an unknown outcome is excluded, never counted as a loss",
            "population": "PaperTrade botId=" + args.bot + ", status in (resolved,closed), realizedPnl not null, isDemo=0, venue != Kalshi (excluded), fillStatus != unfilled (excluded)",
            "fill_aware": "a leg the fill resolver proved was never a position (fillStatus=unfilled) is EXCLUDED, never counted as a loss; its realizedPnl is the phantom p(fill)=1 booking. " + str(unfilled_excluded) + " such leg(s) excluded on this read",
            "venue": "Polymarket-only: venue=Kalshi legs are excluded (v48 phantom-price stub); " + str(kalshi_excluded) + " such leg(s) exist for the same filters and are NOT in N",
            "clock_hours": "entry hour = openedAt converted to America/New_York, NOT the settlement hour",
            "level": "one wallet-decision (dedupe B): first leg by openedAt per walletAddress|marketId|outcome; the raw block is level=one leg",
        },
        "venueExcludedKalshiLegs": kalshi_excluded,
        "fillExcludedUnfilledLegs": unfilled_excluded,
        "finishedLegsTotal": finished_total,
        "bands": bands_out,
        "hours": hours_out,
    }
    if args.sample == "decision":
        out["raw"] = {
            "total": raw_stats["total"],
            "totalOutcome": raw_stats["totalOutcome"],
            "outcomeCoverage": raw_stats["outcomeCoverage"],
            "outcomeUnknownLegs": raw_stats["outcomeUnknownLegs"],
            "bands": raw_stats["bands"],
            "hours": raw_stats["hours"],
        }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    write_path = OUT
    if args.bot != "BANKROLL_200" or args.since or args.sample == "raw":
        parts = ["calibration-analysis"]
        if args.bot != "BANKROLL_200":
            parts.append(args.bot)
        if args.since:
            parts.append(f"since-{args.since}")
        if args.sample == "raw":
            parts.append("raw")
        write_path = os.path.join(ROOT, "data", "-".join(parts) + ".json")
    if args.out:
        write_path = args.out
    with open(write_path, "w") as f:
        json.dump(out, f, indent=2)

    rows_raw = len(raw_rows)
    label = f"since {args.since}" if args.since else "all-time"
    if args.sample == "decision":
        label += f", PUBLISHED sample = DECISION-LEVEL dedupe B (from {deduped_from} raw rows; RAW printed beside)"
    else:
        label += ", RAW sample (every finished leg)"
    print(f"Calibration analysis ({args.bot}, Polymarket-only, {label}, N={pub_n}) — ** = |z|>=2 significant")
    print(
        f"  basis: EXIT arm = every finished leg that was a POSITION; population = isDemo=0, status resolved|closed, "
        f"realizedPnl not null, venue != Kalshi, fillStatus != unfilled; "
        f"{kalshi_excluded} Kalshi-venue leg(s) excluded (NOT in N — the EOD LIFETIME settled line includes them); "
        f"{unfilled_excluded} unfilled leg(s) excluded (the resolver proved they were never positions — their p(fill)=1 "
        f"PnL is phantom)"
    )
    print(
        f"  reconciliation: {finished_total} finished legs = {kalshi_excluded} Kalshi + {unfilled_excluded} unfilled + "
        f" {rows_raw} scored (every leg, before dedupe)"
    )
    if finished_total != kalshi_excluded + unfilled_excluded + rows_raw:
        print("  RECONCILIATION FAILED: a finished leg is in no bucket (new venue/fillStatus value?) — read is NOT trustworthy")
        sys.exit(2)
    if args.sample == "decision":
        print(
            f"  sample: PUBLISHED = decision-level dedupe B (one leg per walletAddress|marketId|outcome, first by openedAt): "
            f"N={len(pub_rows)} of {rows_raw} raw legs ({rows_raw - len(pub_rows)} duplicate legs collapsed; level=one wallet-decision). "
            f"RAW sample (level=one leg, all {rows_raw} legs) is printed below and stored under the raw key."
        )
    print("Price bands [PUBLISHED sample] — ** = |z|>=2 significant:")
    print("\n".join(lines))
    print("Returns by ENTRY hour (openedAt -> ET; not the settlement hour) [PUBLISHED sample]:")
    print("\n".join(hlines))
    cov = out["outcomeCoverage"]
    print(f"  coverage {t_n}/{pub_n} legs = {cov*100:.1f}% settlement-knowable; {outcome_unknown} excluded (unknown is never a loss)")
    print("OUTCOME basis (did the token win; settlement-knowable legs only) [PUBLISHED sample]:")
    print("\n".join(out_lines))
    if args.sample == "decision":
        rto = raw_stats["totalOutcome"]
        r_n = rto["n"]
        r_wr = rto["winRate"]
        r_ex = rto["excessReturn"]
        r_z = rto["z"]
        r_pnl = rto["realizedPnl"]
        print("RAW sample beside (level=one leg, every finished leg; NOT the published sample):")
        print("\n".join(raw_stats["lines"]))
        print(f"  RAW OUTCOME ALL: N={r_n:>5}  win%={r_wr*100:5.1f}  excess={r_ex:+.4f}  (z={r_z:+.2f})  PnL=${r_pnl:+.2f}  [basis OUTCOME: did the token win]")
    print(f"\nWrote {write_path}")

if __name__ == "__main__":
    main()
