#!/usr/bin/env python3
"""Rested-level (maker) fill arm on the c200-printthrough artifact — read-only.

Question it answers: if C-200 rested at a non-crossing level instead of paying the ask, how
often would that level actually trade, and is the resulting sample large enough to test the
approved item-1 bar (>=200 legs in 30 days)?

Basis
  population = every C-200 FillIntent dispatched since 2026-11-15, deduped by intentId
               (the printthrough artifact appends on every run, so the same intent appears
               many times; keep the record with the most resolved book)
  tape arm   = venue print tape via data-api (takerOnly=false), analysed by c200-printthrough:
                 reached60        = a print at/below (intent - 0.02) within 1 h
                 sellSideReached60= a SELL-side print at/below our level within 1 h  <- maker
                 tapeSilent       = no token / no prints -> excluded from rates, never a failure
  book arm   = our L2 corpus, >=50 min coverage only:
                 minAsk <= bid at cover start  (a resting bid is touched)
                 minAsk <= bid + 1c            (in a 1c book this IS the ask -> a taker order)
  cost/pnl   = PaperTrade.simulatedPositionSize (dollars at risk) / realizedPnl, joined through
               FillIntent.paperTradeId. The booked PnL shown per arm is the TAKER book's, not a
               repriced maker arm — repricing needs a size-aware fill model, which this does not do.

Read-only: opens dev.db immutable, writes nothing. Artifact: data/c200-printthrough.jsonl.
"""
from __future__ import annotations

import collections
import datetime
import json
import os
import re
import sqlite3
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "c200-printthrough.jsonl")
DB = os.path.join(ROOT, "prisma", "dev.db")
SINCE = int(datetime.datetime(2026, 11, 15, tzinfo=datetime.timezone.utc).timestamp() * 1000)
MIN_COV_MS = 50 * 60 * 1000
QUESTION = {"will", "highest", "lowest", "elon"}
ESPORTS = {"cs2", "dota2", "lol", "lec", "val"}


def vertical(market_id):
    m = re.match(r"^([a-z0-9]+)", (market_id or "").lower())
    c = m.group(1) if m else "?"
    if c in QUESTION:
        return "question"
    if c in ESPORTS:
        return "esports"
    return "sports-etc"


def load_legs(since_ms):
    legs = {}
    with open(SRC) as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            for leg in rec.get("legs", []):
                iid = leg.get("intentId")
                if not iid:
                    continue
                # prefer a record where the tape analysis SUCCEEDED (reached60 is not None),
                # then one with a resolved book: the same intent is re-analysed on every run and
                # later runs can be tape-silent after a cache expiry, so picking the book-first
                # record would silently tag a legs as "silent" on the run that happened to run last.
                score = (2 if leg.get("reached60") is not None else 0) + \
                        (1 if (leg.get("book") or {}).get("minAsk") is not None else 0)
                prev = legs.get(iid)
                if prev is None or score > prev[0]:
                    legs[iid] = (score, leg)
    return [v[1] for v in legs.values() if (v[1].get("dispatchedAt") or 0) >= since_ms]


def load_pnl():
    con = sqlite3.connect("file:%s?mode=ro&immutable=1" % os.path.abspath(DB), uri=True)
    con.row_factory = sqlite3.Row
    rows = {}
    q = """SELECT f.id AS intentId, p.realizedPnl, p.status, p.simulatedPositionSize, p.fillStatus
             FROM FillIntent f JOIN PaperTrade p ON p.id = f.paperTradeId"""
    for r in con.execute(q):
        rows[r["intentId"]] = r
    con.close()
    return rows


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-11-15",
                    help="entry-vintage lower bound (YYYY-MM-DD) or 'all'")
    a = ap.parse_args(argv)
    if a.since == "all":
        since_ms, days = 0, (datetime.datetime.now(datetime.timezone.utc) -
                             datetime.datetime(2026, 8, 1, tzinfo=datetime.timezone.utc)).days
    else:
        d = datetime.datetime.strptime(a.since, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
        since_ms = int(d.timestamp() * 1000)
        days = (datetime.datetime.now(datetime.timezone.utc) - d).days or 21
    legs = load_legs(since_ms)
    pnl = load_pnl()
    tape_n = tape_hit = tape_sell = silent = 0
    book_n = 0
    book_hits = collections.Counter()
    spreads = []
    vert = collections.defaultdict(collections.Counter)
    for leg in legs:
        b = leg.get("book") or {}
        q = b.get("quoteAtCoverStart") or {}
        if leg.get("tapeSilent") is True:
            silent += 1
        elif leg.get("reached60") is not None:
            tape_n += 1
            tape_hit += 1 if leg.get("reached60") else 0
            tape_sell += 1 if leg.get("sellSideReached60") else 0
            v = vertical(leg.get("marketId"))
            vert[v]["n"] += 1
            vert[v]["hit"] += 1 if leg.get("reached60") else 0
            vert[v]["sell"] += 1 if leg.get("sellSideReached60") else 0
        ma, bid, ask = b.get("minAsk"), q.get("bid"), q.get("ask")
        if ma is None or bid is None or ask is None:
            continue
        dur = (b.get("coverEndMs") or 0) - (b.get("coverStartMs") or 0)
        if dur < MIN_COV_MS:
            continue
        book_n += 1
        spreads.append(round(ask - bid, 4))
        lvl = leg.get("level")
        if ma <= lvl:
            book_hits["taker@level"] += 1
        if ma <= bid:
            book_hits["maker@bid"] += 1
        if ma <= round(bid + 0.01, 4):
            book_hits["maker@bid+1c"] += 1

    # 2026-12-06 (Lane B, label-basis census): every % column below is a FILL-PATH mark, not a
    # settlement and not our exit — "reached" means the venue tape printed at/below the level inside
    # the window. Named here so the census (and the reader) can tell this apart from a win rate.
    print("[basis MARK: population = C-200 FillIntents dispatched since %s, deduped by intentId; "
          "level = one leg; clock = intent detection ts; 'reached'/'hit' = a venue print at or below "
          "the level within 1h (tape arm) or inside the >=50min book cover (book arm) — a FILL-PATH "
          "mark, NOT a settlement and NOT our realized exit]" % a.since)
    print("dispatches since %s: %d   tape-silent: %d   tape-analysable: %d"
          % (a.since, len(legs), silent, tape_n))
    print("PRINT ARM (1h): reached %d/%d = %.1f%%   sell-side reached %d/%d = %.1f%%   all-dispatch %.1f%%"
          % (tape_hit, tape_n, 100.0 * tape_hit / max(tape_n, 1),
             tape_sell, tape_n, 100.0 * tape_sell / max(tape_n, 1),
             100.0 * tape_sell / max(len(legs), 1)))
    for v in sorted(vert):
        c = vert[v]
        print("  %-11s n=%4d reached=%5.1f%% sell-side=%5.1f%%  [MARK basis]"
              % (v, c["n"], 100.0 * c["hit"] / max(c["n"], 1), 100.0 * c["sell"] / max(c["n"], 1)))
    if spreads:
        print("BOOK ARM (>=50min coverage): n=%d  median spread %.2f  zero-spread %.1f%%"
              % (book_n, statistics.median(spreads),
                 100.0 * sum(1 for s in spreads if s <= 0) / len(spreads)))
        for k in ("taker@level", "maker@bid", "maker@bid+1c"):
            print("  %-14s hit %d/%d = %.1f%%  [MARK basis]" % (k, book_hits[k], book_n, 100.0 * book_hits[k] / book_n))
    per_day = tape_sell / float(days)
    print("sell-side fill rate %.2f legs/day -> 200 legs in %.0f days (card bar: 30)"
          % (per_day, 200.0 / per_day if per_day else float("inf")))
    print("status:", collections.Counter(
        ((pnl[l["intentId"]]["status"] if l["intentId"] in pnl else "no-row") for l in legs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
