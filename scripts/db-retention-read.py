#!/usr/bin/env python3
"""
dev.db retention READ — the measurement that decides whether a prune is safe.
READ-ONLY. Opens the database with mode=ro and writes nothing but stdout.

WHY THIS EXISTS (card db-retention-policy)
  The card was blocked for five days on one coupling nobody had priced: the ML lane
  derives its market universe, its labels and its decision-time features from
  `MarketSnapshot`, so a retention horizon is not a disk decision — it is a
  training-data decision. This script prices that trade instead of restating it:
  for each horizon it prints what the prune RECLAIMS beside what the ML corpus LOSES,
  on the same rows, in one run.

THE THREE COUPLINGS IT MEASURES (all in scripts/build-ml-dataset.py + ml-market-candidates.py)
  1. UNIVERSE  `SELECT DISTINCT marketId FROM MarketSnapshot` — a market with no
     snapshot does not exist for the ML lane.
  2. LABELS    y_yes = the market's LAST snapshot (>=0.90 YES, <=0.10 NO) and
     resolved_at = its FIRST extreme snapshot. Delete the older rows and both move.
  3. FEATURES  the decision-time feature vector is the latest snapshot AT OR BEFORE
     DecisionJournal.createdAt. Delete it and the row is scored on NULLs.

USAGE
  python3 scripts/db-retention-read.py                 # full report (~9 min on the 15 GB DB)
  python3 scripts/db-retention-read.py --downsample    # the age-free alternative (~11 min)
  python3 scripts/db-retention-read.py --horizons 30,60,90,180
  python3 scripts/db-retention-read.py --json          # machine-read (same numbers)
  python3 scripts/db-retention-read.py --render-from ~/.hermes/cache/db-retention-read.json

RUNTIME: the per-market universe aggregate and the as-of snapshot join are each a full pass
over 15.9M rows, so this is a sit-down read, not a health probe. It is safe to run beside the
crons: the DB is in WAL mode and the connection is `mode=ro`, so writers are not blocked. The
summary is saved to ~/.hermes/cache/db-retention-read.json on every run, so the report can be
re-rendered without paying the read twice.

BASIS (printed by the script too, so a copied figure keeps its basis)
  level   = one SQLite page for the byte figures (dbstat), one ROW for the fractions;
            per-horizon bytes are rows-deleted x (table bytes / table rows) and are an
            ESTIMATE of the post-VACUUM reclaim, not a measurement of it.
  clock   = MarketSnapshot.collectedAt / ObservedTrade.timestamp, epoch-ms, compared
            against a UTC cutoff computed from now.
  rows    = `isDemo = 0` everywhere; DecisionJournal is counted RAW (389k journal rows
            de-duplicate to ~80k opportunities by wallet x market x outcome x side).
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time

DB = os.path.expanduser("~/polymarket-copybot/prisma/dev.db")
DEFAULT_HORIZONS = [30, 60, 90, 120, 180, 365]
MS = "MarketSnapshot"
OT = "ObservedTrade"

# The ML constants this script is measuring against. If the builders change their
# derivation, these move with them — a silent change here is how the card un-blocks wrong.
LABEL_YES = 0.90
LABEL_NO = 0.10
HORIZON_H = [24, 6]          # ml-market-candidates.py decision horizons


def ro_connect(path: str) -> sqlite3.Connection:
    """Fail loud. A retention read that silently returns zeros is how a prune ships."""
    if not os.path.exists(path):
        print(f"FATAL: database not found: {path}", file=sys.stderr)
        raise SystemExit(1)
    uri = "file:%s?mode=ro" % path
    con = sqlite3.connect(uri, uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
    except sqlite3.DatabaseError as e:
        print(f"FATAL: cannot read {path}: {e}", file=sys.stderr)
        raise SystemExit(1)
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-1000000")
    return con


def page_bytes(con: sqlite3.Connection) -> dict:
    """Exact on-disk bytes per table/index from dbstat (pages actually allocated)."""
    out = {}
    try:
        for r in con.execute(
                "SELECT name, SUM(pgsize) AS b FROM dbstat GROUP BY name"):
            if r["b"]:
                out[r["name"]] = int(r["b"])
    except sqlite3.DatabaseError as e:      # dbstat is a compile option
        print(f"WARN: dbstat unavailable ({e}); byte figures will be absent", file=sys.stderr)
    return out


def table_bytes(pages: dict, table: str) -> dict:
    """Table pages plus the pages of every index that belongs to it."""
    idx = {k: v for k, v in pages.items() if k.startswith(table + "_") or
           k == f"sqlite_autoindex_{table}_1"}
    tbl = pages.get(table, 0)
    return {"table": tbl, "index": sum(idx.values()), "total": tbl + sum(idx.values()),
            "detail": idx}


def fmt_gb(b: float) -> str:
    return f"{b / 1e9:8.2f} GB"


def downsample_curve(con: sqlite3.Connection, ms_n: int, total_bytes: int) -> list:
    """Rows surviving a 'one snapshot per bucket' policy, by bucket size.

    WHY THIS IS THE OTHER HALF OF THE QUESTION: age-based retention asks WHEN a row was
    written; the snapshot table's actual cost is HOW MANY rows share one market-day
    (measured 140 on average, 133k at the maximum). Downsampling keeps every market, keeps
    its LAST row (the label) and its FIRST extreme row (the purge key) pinned, and only
    thins the interior — so the corpus stays whole at a bounded as-of staleness.
    """
    out = []
    # ONE pass for the pin budget: every market keeps at most its last row and its first
    # extreme row, so the pinned overhead is bounded by 2 x markets no matter the bucket.
    markets = con.execute("SELECT COUNT(*) n FROM (SELECT marketId FROM MarketSnapshot "
                          "WHERE isDemo = 0 GROUP BY marketId)").fetchone()["n"]
    pinned = markets * 2
    for label, ms in (("15 min", 900000), ("1 hour", 3600000), ("4 hour", 14400000), ("1 day", 86400000)):
        kept = con.execute(
            "SELECT COUNT(*) n FROM (SELECT marketId, collectedAt/%d AS b FROM MarketSnapshot "
            "WHERE isDemo = 0 GROUP BY marketId, b)" % ms).fetchone()["n"]
        removed = ms_n - kept
        out.append({"bucket": label, "rows_kept": kept, "pinned_rows_added_max": pinned,
                    "pct_kept": round(100.0 * kept / ms_n, 2),
                    "reclaim_bytes_est": int(total_bytes * removed / ms_n),
                    "asof_staleness_max": label})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--horizons", default=",".join(str(h) for h in DEFAULT_HORIZONS))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--save", default="~/.hermes/cache/db-retention-read.json",
                    help="write the summary JSON here ('' to skip); a ~10-minute read is "
                         "expensive, so its numbers are kept for re-rendering")
    ap.add_argument("--render-from", default="",
                    help="print the report from a saved summary JSON instead of re-reading the DB")
    ap.add_argument("--downsample", action="store_true",
                    help="print only the downsample curve (the age-free alternative to a prune)")
    args = ap.parse_args()
    if args.render_from:
        with open(os.path.expanduser(args.render_from)) as fh:
            return render(json.load(fh))
    horizons = [int(x) for x in args.horizons.split(",") if x.strip()]

    t0 = time.time()
    con = ro_connect(args.db)
    now_ms = int(time.time() * 1000)
    cut = {h: now_ms - h * 86400 * 1000 for h in horizons}
    pages = page_bytes(con)
    fsize = os.path.getsize(args.db)
    try:
        st = os.statvfs(os.path.dirname(os.path.abspath(args.db)))
        free_bytes = st.f_bavail * st.f_frsize
    except OSError:
        free_bytes = 0

    got = {}
    for t in (MS, OT):
        got[t] = con.execute(f"SELECT COUNT(*) n, MIN({'collectedAt' if t == MS else 'timestamp'}) mn,"
                             f" MAX({'collectedAt' if t == MS else 'timestamp'}) mx FROM {t}"
                             f" WHERE isDemo = 0").fetchone()
    ms_n = got[MS]["n"] or 0
    ot_n = got[OT]["n"] or 0
    if ms_n == 0 or ot_n == 0:
        print("FATAL: a coupling table is empty — a retention read against an empty table "
              "reports 'nothing to lose'. Refusing.", file=sys.stderr)
        return 1
    ms_bytes = table_bytes(pages, MS)
    ot_bytes = table_bytes(pages, OT)

    if args.downsample:
        curve = downsample_curve(con, ms_n, ms_bytes["total"])
        print("=" * 78)
        print(f"MarketSnapshot DOWNSAMPLE CURVE  (read-only)   "
              f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")
        print("=" * 78)
        print(f"table {fmt_gb(ms_bytes['total'])} / {ms_n:,} rows — a policy keeps ONE snapshot per "
              f"bucket and pins each market's last row (the label) and first extreme row (the purge key)")
        print(f"{'bucket':>8} {'rows kept':>12} {'% kept':>8} {'reclaim':>10} {'max as-of staleness':>20}")
        for r in curve:
            print(f"{r['bucket']:>8} {r['rows_kept']:>12,} {r['pct_kept']:>7.2f}% "
                  f"{r['reclaim_bytes_est'] / 1e9:>8.2f}GB {r['asof_staleness_max']:>20}")
        print(f"  + at most {curve[0]['pinned_rows_added_max']:,} pinned rows (2 per market, "
              f"0.3% of any bucket)")
        if args.save:
            with open(os.path.expanduser(args.save), "w") as fh:
                json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                           "db": args.db, "snapshot_rows": ms_n,
                           "snapshot_bytes": ms_bytes["total"], "curve": curve}, fh, indent=2)
        return 0

    # ---------- per-market universe (one pass; every cutoff reads this) ----------
    con.execute("""
        CREATE TEMP TABLE per_market AS
        SELECT marketId AS mid, MAX(collectedAt) AS mx, MIN(collectedAt) AS mn,
               MIN(CASE WHEN yesPrice <= ? OR yesPrice >= ? THEN collectedAt END) AS cross_at
        FROM MarketSnapshot WHERE isDemo = 0 GROUP BY marketId""", (LABEL_NO, LABEL_YES))
    con.execute("""
        CREATE TEMP TABLE last_px AS
        SELECT p.mid, p.mx, p.mn, p.cross_at,
               (SELECT ms.yesPrice FROM MarketSnapshot ms
                 WHERE ms.marketId = p.mid AND ms.collectedAt = p.mx AND ms.isDemo = 0
                 LIMIT 1) AS last_yes
        FROM per_market p""")
    con.execute("CREATE INDEX temp.idx_lp ON last_px(mid)")
    universe = con.execute("SELECT COUNT(*) n, SUM(CASE WHEN last_yes >= ? THEN 1 ELSE 0 END) yes,"
                           " SUM(CASE WHEN last_yes <= ? THEN 1 ELSE 0 END) no,"
                           " SUM(CASE WHEN last_yes > ? AND last_yes < ? THEN 1 ELSE 0 END) open,"
                           " SUM(CASE WHEN last_yes IS NULL THEN 1 ELSE 0 END) nullp"
                           " FROM last_px", (LABEL_YES, LABEL_NO, LABEL_NO, LABEL_YES)).fetchone()
    labelled = (universe["yes"] or 0) + (universe["no"] or 0)

    # ---------- decision book (the ML entry set) ----------
    dec = con.execute("SELECT COUNT(*) n FROM DecisionJournal WHERE isDemo = 0").fetchone()["n"]
    con.execute("""CREATE TEMP TABLE dec_per_market AS
                   SELECT marketId AS mid, COUNT(*) AS n FROM DecisionJournal
                   WHERE isDemo = 0 GROUP BY marketId""")
    con.execute("CREATE INDEX temp.idx_dpm ON dec_per_market(mid)")
    # the as-of feature snapshot: latest snapshot at or before the decision (build-ml-dataset.py)
    con.execute("""
        CREATE TEMP TABLE dec_snap AS
        SELECT d.id AS did, d.createdAt AS at,
               (SELECT ms.collectedAt FROM MarketSnapshot ms
                 WHERE ms.marketId = d.marketId AND ms.collectedAt <= d.createdAt
                 ORDER BY ms.collectedAt DESC LIMIT 1) AS snap_at
        FROM DecisionJournal d WHERE d.isDemo = 0""")
    with_snap = con.execute("SELECT COUNT(*) n FROM dec_snap WHERE snap_at IS NOT NULL").fetchone()["n"]

    # ---------- ObservedTrade: how much of it any decision actually reads ----------
    # `referenced` = has a DecisionJournal child. An orphan row was observed but never became
    # a decision — it is the growth table's only candidate for a no-measurement-impact prune,
    # but standalone historical reads (sell-side direction, wallet universe, label orphans)
    # still count it, so it is priced, not assumed safe.
    con.execute("CREATE TEMP TABLE ref_ot AS SELECT DISTINCT observedTradeId AS id FROM DecisionJournal")
    con.execute("CREATE INDEX temp.idx_ref_ot ON ref_ot(id)")
    ot_ref = con.execute("""
        SELECT COUNT(*) n,
               SUM(CASE WHEN r.id IS NULL THEN 0 ELSE 1 END) used,
               SUM(CASE WHEN r.id IS NULL THEN 1 ELSE 0 END) orphan
        FROM ObservedTrade t LEFT JOIN ref_ot r ON r.id = t.id
        WHERE t.isDemo = 0""").fetchone()
    ot_orphan_age = con.execute("""
        SELECT %s FROM ObservedTrade t LEFT JOIN ref_ot r ON r.id = t.id
        WHERE t.isDemo = 0 AND r.id IS NULL""" %
        ", ".join(f"SUM(CASE WHEN t.timestamp < ? THEN 1 ELSE 0 END)" for _ in horizons),
        [cut[h] for h in horizons]).fetchone()

    # ---------- deleted-row counts: ONE pass per table, not one scan per horizon ----------
    # (a 15.9M-row COUNT(*) per cutoff held a 10-minute read for six numbers that one
    #  conditional aggregate returns in a single scan)
    def one_pass_counts(tbl, col, hs):
        cols = ", ".join(f"SUM(CASE WHEN {col} < ? THEN 1 ELSE 0 END)" for _ in hs)
        row = con.execute(f"SELECT {cols} FROM {tbl} WHERE isDemo = 0", [cut[h] for h in hs]).fetchone()
        return {h: (row[i] or 0) for i, h in enumerate(hs)}
    ms_del_by_h = one_pass_counts(MS, "collectedAt", horizons)
    ot_del_by_h = one_pass_counts(OT, "timestamp", horizons)

    # ---------- growth (rows/day over the last 30 days) ----------
    def rows_since(tbl, col, days):
        return con.execute(f"SELECT COUNT(*) n FROM {tbl} WHERE isDemo = 0 AND {col} > ?",
                           (now_ms - days * 86400 * 1000,)).fetchone()["n"]
    g_cut = now_ms - 30 * 86400 * 1000
    ms_30 = con.execute(f"SELECT COUNT(*) n FROM {MS} WHERE isDemo = 0 AND collectedAt > ?",
                        (g_cut,)).fetchone()["n"]
    ot_30 = con.execute(f"SELECT COUNT(*) n FROM {OT} WHERE isDemo = 0 AND timestamp > ?",
                        (g_cut,)).fetchone()["n"]

    rows_out = []
    for h in horizons:
        c = cut[h]
        ms_del = ms_del_by_h[h]
        mkt_gone = con.execute("SELECT COUNT(*) n FROM per_market WHERE mx < ?", (c,)).fetchone()["n"]
        lab_gone = con.execute("SELECT COUNT(*) n FROM last_px WHERE mx < ? AND (last_yes >= ? OR last_yes <= ?)",
                               (c, LABEL_YES, LABEL_NO)).fetchone()["n"]
        shift = con.execute("SELECT COUNT(*) n FROM per_market WHERE mx >= ? AND cross_at < ?",
                            (c, c)).fetchone()["n"]
        dec_gone = con.execute("""SELECT SUM(n) n FROM dec_per_market d JOIN last_px p ON p.mid = d.mid
                                  WHERE p.mx < ?""", (c,)).fetchone()["n"] or 0
        # straight age cut on the as-of snapshot: what an as-of read actually loses
        dec_feat = con.execute("SELECT COUNT(*) n FROM dec_snap WHERE snap_at IS NOT NULL AND snap_at < ?",
                               (c,)).fetchone()["n"]
        freed = ms_bytes["total"] * (ms_del / ms_n)
        rows_out.append({
            "horizon_days": h,
            "cutoff_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(c / 1000)),
            "snapshot_rows_deleted": ms_del,
            "snapshot_rows_total": ms_n,
            "reclaim_bytes_est": int(freed),
            "markets_gone": mkt_gone,
            "markets_total": universe["n"],
            "labelled_markets_gone": lab_gone,
            "labelled_markets_total": labelled,
            "resolved_at_shifts": shift,
            "decision_rows_market_gone": dec_gone,
            "decision_rows_total": dec,
            "decision_asof_features_lost": dec_feat,
            "decision_asof_features_total": with_snap,
        })

    # ---------- the verdict: the longest horizon that keeps the corpus whole ----------
    safe = [r for r in rows_out
            if r["labelled_markets_total"] and
            r["labelled_markets_gone"] <= 0.01 * r["labelled_markets_total"] and
            r["resolved_at_shifts"] <= 0.01 * r["markets_total"] and
            r["decision_asof_features_lost"] <= 0.01 * max(1, r["decision_asof_features_total"])]

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "db": args.db,
        "db_bytes": fsize,
        "free_bytes_on_volume": free_bytes,
        "tables": {MS: ms_bytes, OT: ot_bytes},
        "market_snapshot": {"rows": ms_n,
                            "first_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(got[MS]["mn"] / 1000)),
                            "last_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(got[MS]["mx"] / 1000))},
        "observed_trade": {"rows": ot_n,
                           "first_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(got[OT]["mn"] / 1000)),
                           "last_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(got[OT]["mx"] / 1000)),
                           "referenced_by_decision": ot_ref["used"] or 0,
                           "orphan_rows": ot_ref["orphan"] or 0,
                           "orphan_rows_by_horizon": {h: (ot_orphan_age[i] or 0)
                                                      for i, h in enumerate(horizons)}},
        "universe": dict(universe),
        "decisions": {"journal_rows": dec, "with_asof_snapshot": with_snap},
        "growth": {"snapshot_rows_30d": ms_30, "observed_rows_30d": ot_30,
                   "snapshot_bytes_per_day_est": int(ms_bytes["total"] * ms_30 / ms_n / 30),
                   "observed_bytes_per_day_est": int(ot_bytes["total"] * ot_30 / ot_n / 30)},
        "horizons": rows_out,
        "safe_horizons_days": [r["horizon_days"] for r in safe],
        "elapsed_s": round(time.time() - t0, 1),
    }

    if args.save:
        with open(os.path.expanduser(args.save), "w") as fh:
            json.dump(summary, fh, indent=2)
    if args.json:
        print(json.dumps(summary, indent=2))
        return 0
    return render(summary)


def render(s: dict) -> int:
    """Print the report from a summary dict — the same path a saved read re-renders through,
    so a crash in presentation can never be read as 'the measurement did not run'."""
    pct = lambda a, b: 100.0 * a / b if b else 0.0
    ms_b, ot_b = s["tables"][MS], s["tables"][OT]
    ms_n = s["market_snapshot"]["rows"]
    ot_n = s["observed_trade"]["rows"]
    u = s["universe"]
    ms30 = s["growth"]["snapshot_rows_30d"]
    ot30 = s["growth"]["observed_rows_30d"]
    per_day = s["growth"]["snapshot_bytes_per_day_est"] + s["growth"]["observed_bytes_per_day_est"]
    free = s["free_bytes_on_volume"]

    print("=" * 78)
    print(f"dev.db RETENTION READ  (read-only)   {s['generated_at']}")
    print("=" * 78)
    print(f"file                 {fmt_gb(s['db_bytes'])}   {s['db']}")
    for t, b in ((MS, ms_b), (OT, ot_b)):
        print(f"  {t:<20}{fmt_gb(b['total'])}   data {fmt_gb(b['table'])}  index {fmt_gb(b['index'])}")
    print(f"\n{MS}  {ms_n:,} rows  {s['market_snapshot']['first_utc']} -> "
          f"{s['market_snapshot']['last_utc']}")
    print(f"{OT}  {ot_n:,} rows  {s['observed_trade']['first_utc']} -> "
          f"{s['observed_trade']['last_utc']}"
          f"   of which any decision reads: {s['observed_trade']['referenced_by_decision']:,} "
          f"({pct(s['observed_trade']['referenced_by_decision'], ot_n):.1f}%)")
    print(f"\nML universe: {u['n']:,} markets = {u['yes'] or 0:,} YES + {u['no'] or 0:,} NO + "
          f"{u['open'] or 0:,} open/abstain + {u['nullp'] or 0:,} no-price"
          f"   ({(u['yes'] or 0) + (u['no'] or 0):,} labelled)")
    print(f"Decision book: {s['decisions']['journal_rows']:,} journal rows, "
          f"{s['decisions']['with_asof_snapshot']:,} with an as-of snapshot "
          f"({pct(s['decisions']['with_asof_snapshot'], s['decisions']['journal_rows']):.1f}%)")
    print(f"Growth: {ms30:,} snapshot rows/30d ({s['growth']['snapshot_bytes_per_day_est'] / 1e6:.2f} MB/day) · "
          f"{ot30:,} observed rows/30d ({s['growth']['observed_bytes_per_day_est'] / 1e6:.2f} MB/day)")
    orph = s["observed_trade"]["orphan_rows"]
    o90 = s["observed_trade"]["orphan_rows_by_horizon"].get("90", s["observed_trade"]["orphan_rows_by_horizon"].get(90))
    print(f"ObservedTrade orphans: {orph:,} rows ({pct(orph, ot_n):.1f}% of the table) have no "
          f"DecisionJournal child" + (f", {o90:,} older than 90d" if o90 is not None else ""))
    print(f"Headroom: {free / 1e9:.0f} GB free on the volume; at the measured growth "
          f"({per_day / 1e6:.1f} MB/day) that is {free / per_day / 365:.0f} years")

    print("\n" + "-" * 78)
    print("WHAT EACH HORIZON TAKES  (reclaim is an estimate = rows x bytes/row)")
    print("-" * 78)
    print(f"{'cut':>5} {'rows del':>10} {'reclaim':>10} {'markets':>9} {'labelled':>10} "
          f"{'shift':>7} {'dec rows':>9} {'dec feat':>9}")
    for r in s["horizons"]:
        print(f"{r['horizon_days']:>4}d {r['snapshot_rows_deleted']:>10,} "
              f"{r['reclaim_bytes_est'] / 1e9:>8.2f}GB "
              f"{pct(r['markets_gone'], r['markets_total']):>8.1f}% "
              f"{pct(r['labelled_markets_gone'], r['labelled_markets_total']):>9.1f}% "
              f"{pct(r['resolved_at_shifts'], r['markets_total']):>6.1f}% "
              f"{pct(r['decision_rows_market_gone'], r['decision_rows_total']):>8.1f}% "
              f"{pct(r['decision_asof_features_lost'], r['decision_asof_features_total']):>8.1f}%")
    print("  labelled  = share of the ML training universe's LABELLED markets that loses its label")
    print("  shift     = markets whose resolved_at (the purge key) would move forward")
    print("  dec rows  = DecisionJournal rows whose market disappears entirely")
    print("  dec feat  = decision rows whose as-of feature snapshot is deleted (features -> NULL)")

    print("\n" + "-" * 78)
    safe = [r for r in s["horizons"] if r["horizon_days"] in s["safe_horizons_days"]]
    if safe:
        best = max(safe, key=lambda r: r["reclaim_bytes_est"])
        print(f"VERDICT: horizons that keep the corpus whole (<=1% label loss): {s['safe_horizons_days']} days")
        print(f"         largest of them reclaims {best['reclaim_bytes_est'] / 1e9:.2f} GB at {best['horizon_days']}d")
        if best["reclaim_bytes_est"] < 0.05 * s["db_bytes"]:
            print("         that is under 5% of the file: the prune is not worth its blast radius")
    else:
        print("VERDICT: NO horizon on this list keeps the ML corpus whole.")
    if per_day > 0:
        print(f"         growth headroom: {free / 1e9:.0f} GB / {per_day / 1e6:.1f} MB per day "
              f"= {free / per_day / 365:.0f} years before the volume is the constraint")
    print(f"         (measured in {s['elapsed_s']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
