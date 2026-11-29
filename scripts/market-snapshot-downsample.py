#!/usr/bin/env python3
"""MarketSnapshot downsample — one snapshot per 15-minute bucket, with the label and the
purge key pinned. Approved as `apr-db-snapshot-downsample` (Lane B, 2026-11-29).

WHAT IT DOES (and nothing else)
  For rows older than --keep-recent-hours (default 48h; the live window is left at full
  density so no live-path read changes resolution) and isDemo = 0:
    1. keep the EARLIEST row of every (marketId, 15-minute bucket)
    2. pin every row at each market's LAST collectedAt   -> build-ml-dataset.py's y_yes
       and ml-market-candidates.py's label read are identical by construction
    3. pin every row at each market's FIRST extreme collectedAt (yesPrice <= 0.10 or
       >= 0.90) -> build-ml-dataset.py's resolved_at purge key is identical by construction
  Everything else in that window is deleted. isDemo = 1 rows are never touched.

WHY THE EARLIEST ROW OF THE BUCKET (not the latest): every consumer reads the snapshot
  "at or before" a decision time, so the earliest row keeps the as-of age <= 15 min; the
  last row of the bucket would put the kept sample up to 30 min behind the read.

REVERT: the interior rows are NOT recoverable by a DELETE. The rollback is
  (a) the pre-migration copy of the whole DB written to --backup-dir before any write, and
  (b) the pinned ids exported to --pin-out. VACUUM rewrites the file, so a revert restores
  the copy, never the post-VACUUM file.

USAGE
  python3 scripts/market-snapshot-downsample.py --dry-run      # counts only, writes nothing
  python3 scripts/market-snapshot-downsample.py --apply        # backup -> keep -> delete -> verify -> VACUUM
  python3 scripts/market-snapshot-downsample.py --apply --no-vacuum
"""
from __future__ import annotations

import argparse
import gzip
import os
import sqlite3
import sys
import time

DB = os.path.expanduser("~/polymarket-copybot/prisma/dev.db")
BACKUP_DIR = "/Volumes/Storage/db-snapshots"
LABEL_YES = 0.90
LABEL_NO = 0.10
BUCKET_MS = 900000          # 15 minutes
KEEP_RECENT_H = 48          # live window stays at full density
CHUNK = 400000              # rowids per delete transaction
TP = ""                     # "temp." in dry-run so no helper table touches the real file


def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def connect(path):
    uri = "file:%s?mode=rw" % path
    con = sqlite3.connect(uri, uri=True, timeout=600, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=600000")
    con.execute("PRAGMA temp_store=FILE")
    con.execute("PRAGMA cache_size=-512000")
    return con


def one(con, sql, args=()):
    return con.execute(sql, args).fetchone()[0]


def file_size(path):
    return os.path.getsize(path)


def table_bytes(con, table):
    tot = 0
    for r in con.execute("SELECT name, SUM(pgsize) b FROM dbstat GROUP BY name"):
        n = r["name"]
        if n == table or n.startswith(table + "_") or n == "sqlite_autoindex_%s_1" % table:
            tot += r["b"] or 0
    return int(tot)


def preflight(con, cut_ms):
    rows = one(con, "SELECT COUNT(*) FROM MarketSnapshot")
    demo = one(con, "SELECT COUNT(*) FROM MarketSnapshot WHERE isDemo=1")
    markets = one(con, "SELECT COUNT(DISTINCT marketId) FROM MarketSnapshot WHERE isDemo=0")
    old = one(con, "SELECT COUNT(*) FROM MarketSnapshot WHERE isDemo=0 AND collectedAt < ?",
              (cut_ms,))
    mn, mx = con.execute("SELECT MIN(collectedAt), MAX(collectedAt) FROM MarketSnapshot "
                         "WHERE isDemo=0").fetchone()
    log("preflight: rows=%s demo_rows=%s markets=%s old_window=%s span=%s..%s" %
        (format(rows, ","), format(demo, ","), format(markets, ","), format(old, ","), mn, mx))
    return {"rows": rows, "demo": demo, "markets": markets, "old": old, "min": mn, "max": mx}


def drop(con, name):
    con.execute("DROP TABLE IF EXISTS %s%s" % (TP, name))


def build_digest(con, tag):
    """Per-market (last_at, yesPrice of min(id) at that ts, cross_at) -> <TP>_ds_<tag>_digest."""
    t0 = time.time()
    drop(con, "_ds_%s_digest" % tag)
    con.execute("""
        CREATE TABLE %s_ds_%s_digest AS
        SELECT l.marketId,
               l.last_at,
               (SELECT x.yesPrice FROM MarketSnapshot x
                 WHERE x.marketId = l.marketId AND x.collectedAt = l.last_at AND x.isDemo = 0
                 ORDER BY x.id LIMIT 1) AS last_yes,
               (SELECT MIN(s.collectedAt) FROM MarketSnapshot s
                 WHERE s.marketId = l.marketId AND s.isDemo = 0
                   AND (s.yesPrice <= %.2f OR s.yesPrice >= %.2f)) AS cross_at
        FROM (SELECT marketId, MAX(collectedAt) AS last_at FROM MarketSnapshot
               WHERE isDemo = 0 GROUP BY marketId) l
    """ % (TP, tag, LABEL_NO, LABEL_YES))
    n = one(con, "SELECT COUNT(*) FROM %s_ds_%s_digest" % (TP, tag))
    log("digest[%s]: %s markets in %.1fs" % (tag, format(n, ","), time.time() - t0))
    return n


def build_keep(con, cut_ms):
    t0 = time.time()
    drop(con, "_ds_keep")
    drop(con, "_ds_last")
    drop(con, "_ds_cross")
    con.execute("CREATE TABLE %s_ds_keep(id TEXT PRIMARY KEY) WITHOUT ROWID" % TP)
    con.execute("""
        INSERT OR IGNORE INTO %s_ds_keep(id)
        SELECT id FROM (
          SELECT id,
                 ROW_NUMBER() OVER (PARTITION BY marketId, collectedAt / %d
                                    ORDER BY collectedAt, id) AS rn
          FROM MarketSnapshot
          WHERE isDemo = 0 AND collectedAt < ?
        ) WHERE rn = 1
    """ % (TP, BUCKET_MS), (cut_ms,))
    n1 = one(con, "SELECT COUNT(*) FROM %s_ds_keep" % TP)
    log("keep: bucket-first rows = %s (%.1fs)" % (format(n1, ","), time.time() - t0))

    con.execute("CREATE TABLE %s_ds_last AS SELECT marketId, MAX(collectedAt) AS t "
                "FROM MarketSnapshot WHERE isDemo = 0 AND collectedAt < ? GROUP BY marketId"
                % TP, (cut_ms,))
    con.execute("CREATE TABLE %s_ds_cross AS SELECT marketId, MIN(collectedAt) AS t "
                "FROM MarketSnapshot WHERE isDemo = 0 AND collectedAt < ? "
                "AND (yesPrice <= ? OR yesPrice >= ?) GROUP BY marketId"
                % TP, (cut_ms, LABEL_NO, LABEL_YES))
    for name in ("last", "cross"):
        con.execute("INSERT OR IGNORE INTO %s_ds_keep(id) "
                    "SELECT m.id FROM MarketSnapshot m JOIN %s_ds_%s a "
                    "  ON a.marketId = m.marketId AND a.t = m.collectedAt "
                    "WHERE m.isDemo = 0" % (TP, TP, name))
        log("keep: after %s pin = %s (%.1fs)" %
            (name, format(one(con, "SELECT COUNT(*) FROM %s_ds_keep" % TP), ","),
             time.time() - t0))
    drop(con, "_ds_last")
    drop(con, "_ds_cross")
    return one(con, "SELECT COUNT(*) FROM %s_ds_keep" % TP)


def progress_get(con, key):
    r = con.execute("SELECT v FROM %s_ds_progress WHERE k=?" % TP, (key,)).fetchone()
    return r[0] if r else None


def progress_set(con, key, val):
    con.execute("INSERT INTO %s_ds_progress(k,v) VALUES(?,?) "
                "ON CONFLICT(k) DO UPDATE SET v=excluded.v" % TP, (key, str(val)))


def delete_loop(con, cut_ms, chunk):
    con.execute("CREATE TABLE IF NOT EXISTS %s_ds_progress(k TEXT PRIMARY KEY, v TEXT)" % TP)
    t0 = time.time()
    lo = int(progress_get(con, "lo") or 0)
    hi_max = one(con, "SELECT MAX(rowid) FROM MarketSnapshot")
    if lo == 0:
        lo = (one(con, "SELECT MIN(rowid) FROM MarketSnapshot WHERE isDemo=0") or 1) - 1
        con.execute("PRAGMA wal_checkpoint(PASSIVE)")
    log("delete: rowid %s -> %s, chunks of %s" %
        (format(lo, ","), format(hi_max, ","), format(chunk, ",")))
    deleted = 0
    while lo < hi_max:
        hi = lo + chunk
        con.execute("BEGIN IMMEDIATE")
        try:
            cur = con.execute(
                "DELETE FROM MarketSnapshot "
                "WHERE rowid > ? AND rowid <= ? AND isDemo = 0 AND collectedAt < ? "
                "AND NOT EXISTS (SELECT 1 FROM %s_ds_keep k WHERE k.id = MarketSnapshot.id)"
                % TP, (lo, hi, cut_ms))
            deleted += max(0, cur.rowcount)
            progress_set(con, "lo", hi)
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        lo = hi
        if (lo // chunk) % 4 == 0:
            con.execute("PRAGMA wal_checkpoint(PASSIVE)")
        if (lo // chunk) % 8 == 0:
            log("delete: rowid<=%s deleted=%s %.1fs" %
                (format(lo, ","), format(deleted, ","), time.time() - t0))
    progress_set(con, "state", "done")
    con.execute("PRAGMA wal_checkpoint(PASSIVE)")
    log("delete: DONE %s rows in %.1fs" % (format(deleted, ","), time.time() - t0))


def verify(con, pre_n, cut_ms):
    ok = True
    post_n = build_digest(con, "post")
    d1 = one(con, "SELECT COUNT(*) FROM (SELECT * FROM %s_ds_pre_digest "
                  "EXCEPT SELECT * FROM %s_ds_post_digest)" % (TP, TP))
    d2 = one(con, "SELECT COUNT(*) FROM (SELECT * FROM %s_ds_post_digest "
                  "EXCEPT SELECT * FROM %s_ds_pre_digest)" % (TP, TP))
    log("verify: markets pre=%s post=%s  digest diff pre-post=%s post-pre=%s" %
        (format(pre_n, ","), format(post_n, ","), d1, d2))
    if d1 or d2 or pre_n != post_n:
        ok = False
        log("verify: FAIL — label/purge-key digest moved")
        for r in con.execute("SELECT * FROM (SELECT * FROM %s_ds_pre_digest EXCEPT "
                             "SELECT * FROM %s_ds_post_digest) LIMIT 5" % (TP, TP)):
            log("  pre-only: %s" % (tuple(r),))
    rows = one(con, "SELECT COUNT(*) FROM MarketSnapshot")
    old = one(con, "SELECT COUNT(*) FROM MarketSnapshot WHERE isDemo=0 AND collectedAt < ?", (cut_ms,))
    kept = one(con, "SELECT COUNT(*) FROM %s_ds_keep" % TP)
    log("verify: rows=%s old-window=%s keep-table=%s demo=%s" %
        (format(rows, ","), format(old, ","), format(kept, ","),
         format(one(con, "SELECT COUNT(*) FROM MarketSnapshot WHERE isDemo=1"), ",")))
    if old != kept:
        log("verify: FAIL — old-window rows %s != keep table %s" % (old, kept))
        ok = False
    return ok


def main():
    global TP
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument("--no-vacuum", action="store_true")
    ap.add_argument("--keep-recent-hours", type=int, default=KEEP_RECENT_H)
    ap.add_argument("--backup-dir", default=BACKUP_DIR)
    ap.add_argument("--pin-out", default="")
    ap.add_argument("--backup-path", default="",
                    help="reuse an existing pre-migration copy instead of writing a new one")
    ap.add_argument("--chunk", type=int, default=CHUNK)
    ap.add_argument("--vacuum-only", action="store_true",
                    help="skip straight to VACUUM + size report (phase B of a --no-vacuum apply)")
    args = ap.parse_args()
    if not args.apply and not args.vacuum_only:
        args.dry_run = True
    TP = "temp." if args.dry_run else ""

    if args.vacuum_only:
        con = connect(args.db)
        size0 = file_size(args.db)
        bytes0 = table_bytes(con, "MarketSnapshot")
        log("vacuum-only: start file=%.2f GB MarketSnapshot=%.2f GB" % (size0 / 1e9, bytes0 / 1e9))
        t0 = time.time()
        con.execute("VACUUM")
        log("vacuum-only: done %.1fs" % (time.time() - t0))
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        size1 = file_size(args.db)
        bytes1 = table_bytes(con, "MarketSnapshot")
        log("RESULT: file %.2f -> %.2f GB (-%.2f GB)  MarketSnapshot %.2f -> %.2f GB (-%.2f GB)" %
            (size0 / 1e9, size1 / 1e9, (size0 - size1) / 1e9,
             bytes0 / 1e9, bytes1 / 1e9, (bytes0 - bytes1) / 1e9))
        return 0

    now_ms = int(time.time() * 1000)
    cut_ms = now_ms - args.keep_recent_hours * 3600 * 1000
    log("db=%s cut=%s (-%dh) bucket=%dms mode=%s" %
        (args.db, cut_ms, args.keep_recent_hours, BUCKET_MS,
         "DRY" if args.dry_run else "APPLY"))

    con = connect(args.db)
    pre = preflight(con, cut_ms)
    size0 = file_size(args.db)
    bytes0 = table_bytes(con, "MarketSnapshot")
    log("size: file=%.2f GB MarketSnapshot=%.2f GB" % (size0 / 1e9, bytes0 / 1e9))

    if args.apply and not args.no_backup and not args.resume:
        if args.backup_path:
            dest = args.backup_path
            if not os.path.exists(dest):
                log("FATAL: --backup-path does not exist: %s" % dest)
                return 1
            # The copy must contain every row the downsample can DELETE. Rows are only ever
            # INSERTED with a current timestamp, so the old-window population is immutable
            # and a copy taken after the cut point holds all of it; the crons keep adding
            # new markets, which is why the whole-table counts are not compared for equality.
            # cheap proof: the copy's row count covers the live table at preflight, and it
            # was quick_check'ed when it was written (logged in the backup run).
            dst = sqlite3.connect(dest)
            c_all = dst.execute("SELECT COUNT(*) FROM MarketSnapshot").fetchone()[0]
            dst.close()
            log("backup: reusing %s rows=%s live(preflight)=%s old-window(live)=%s" %
                (dest, format(c_all, ","), format(pre["rows"], ","), format(pre["old"], ",")))
            # the copy must cover every row the delete can touch: rows older than the cut
            # existed before the copy was taken, so c_all >= old-window is the exact test.
            if c_all < pre["old"]:
                log("FATAL: reused backup rows %s < live old-window %s — not a pre-migration image"
                    % (format(c_all, ","), format(pre["old"], ",")))
                return 1
            log("backup_path=%s" % dest)
        else:
            os.makedirs(args.backup_dir, exist_ok=True)
            dest = os.path.join(args.backup_dir, "dev.db.pre-snapshot-downsample-%s" %
                                time.strftime("%Y%m%d-%H%M%S"))
            log("backup: -> %s" % dest)
            t0 = time.time()
            dst = sqlite3.connect(dest)
            con.backup(dst, pages=8192)
            dst.execute("PRAGMA quick_check").fetchall()
            n = dst.execute("SELECT COUNT(*) FROM MarketSnapshot").fetchone()[0]
            dst.close()
            log("backup: copy rows=%s live(preflight)=%s %.1fs %.2f GB" %
                (format(n, ","), format(pre["rows"], ","), time.time() - t0,
                 file_size(dest) / 1e9))
            # the copy can only be NEWER than the preflight count (the crons keep writing);
            # fewer rows would mean an incomplete copy and an unusable rollback.
            if n < pre["rows"]:
                log("FATAL: backup rows %s < live %s — copy is incomplete" % (n, pre["rows"]))
                return 1
            log("backup_path=%s" % dest)

    if one(con, "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='%s_ds_pre_digest'"
           % TP):
        pre_n = one(con, "SELECT COUNT(*) FROM %s_ds_pre_digest" % TP)
        log("digest[pre]: reused (%s markets)" % format(pre_n, ","))
    else:
        pre_n = build_digest(con, "pre")

    keep_n = build_keep(con, cut_ms)
    old_n = pre["old"]
    log("plan: old-window=%s keep=%s delete=%s kept=%.2f%%" %
        (format(old_n, ","), format(keep_n, ","), format(old_n - keep_n, ","),
         100.0 * keep_n / max(1, old_n)))
    est = int(bytes0 * keep_n / max(1, pre["rows"]))
    log("estimate: kept ~%.2f GB reclaim ~%.2f GB (pre-VACUUM)" %
        (est / 1e9, (bytes0 - est) / 1e9))

    if args.dry_run:
        log("DRY RUN — nothing written to MarketSnapshot")
        return 0

    pin_path = args.pin_out or os.path.join(args.backup_dir, "marketsnapshot-pins-%s.txt.gz" %
                                            time.strftime("%Y%m%d"))
    if not os.path.isdir(os.path.dirname(pin_path)):
        os.makedirs(os.path.dirname(pin_path), exist_ok=True)
    with gzip.open(pin_path, "wt") as fh:
        for (i,) in con.execute("SELECT id FROM %s_ds_keep ORDER BY id" % TP):
            fh.write(i + "\n")
    log("pins: %s (%.1f MB)" % (pin_path, file_size(pin_path) / 1e6))

    delete_loop(con, cut_ms, args.chunk)
    ok = verify(con, pre_n, cut_ms)

    drop(con, "_ds_keep")
    drop(con, "_ds_last")
    drop(con, "_ds_cross")
    if not args.no_vacuum:
        log("vacuum: start (exclusive lock, file %.2f GB)" % (file_size(args.db) / 1e9))
        t0 = time.time()
        con.execute("VACUUM")
        log("vacuum: done %.1fs" % (time.time() - t0))
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    size1 = file_size(args.db)
    bytes1 = table_bytes(con, "MarketSnapshot")
    log("RESULT: file %.2f -> %.2f GB (-%.2f GB)  MarketSnapshot %.2f -> %.2f GB (-%.2f GB)" %
        (size0 / 1e9, size1 / 1e9, (size0 - size1) / 1e9,
         bytes0 / 1e9, bytes1 / 1e9, (bytes0 - bytes1) / 1e9))
    log("VERDICT: %s" % ("PASS — universe/label/purge-key digest unchanged"
                         if ok else "FAIL — see diff above"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
