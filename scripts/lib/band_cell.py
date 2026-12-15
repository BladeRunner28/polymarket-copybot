#!/usr/bin/env python3
"""band_cell -- the canonical definition of a BAND x LANE x FILL-CLASS population cell.

Published 2026-12-14 with card c200-band-population-reconcile (Lane B/R, approved).
WHY: in 48h two briefs read the same C-200 0.60-0.80 cell as n=453 (-4.79pp), n=347 (+2.09pp)
and n=593 (+3.59pp). Every one of those numbers is RIGHT for its own definition; the
disagreement was four unstated axes, not the database. This module names them so a reader
can reproduce a cell from a label instead of from a script's private SQL.

THE DEFINITION (canonical, in this order):
  1. POPULATION  PaperTrade WHERE isDemo=0 AND status != 'open' AND realizedPnl IS NOT NULL
                 JOIN DecisionJournal ON id = decisionJournalId. No window, no label filter.
  2. DEDUPE      FIRST leg per (botId | walletAddress | marketId | outcome) ordered by openedAt,
                 applied across the WHOLE BOOK, BEFORE any band/lane/fill filter. A repeat copy
                 of a key whose first leg sits outside the band is NOT a leg of the band.
                 (filter-then-dedupe keeps 3 extra C-200 0.60-0.80 legs on 2026-12-14; see
                 scripts/c200-band-population-reconcile.py.)
  3. BAND        entryPrice in [lo, hi) -- half-open, the same bucketing the bot reads.
  4. LANE        'short_ttr' when the journal's reasonsJson/risksJson text carries the short-TTR
                 marker ('hort-TTR' or 'short-ttr'), else 'main'. 'all' = no lane filter.
  5. FILL CLASS  'all' (every settled leg) | 'position' (fillStatus != 'unfilled', NULL kept --
                 see scripts/lib/population.py) | 'filled' (fillStatus = 'filled').
  6. BASIS       EXIT    : won = PaperTrade.realizedPnl > 0 (the exit POLICY's sign).
                 OUTCOME : won = OutcomeReview.finalOutcome normalised == outcome (the venue's
                 resolution). Labelled legs only; ALWAYS print coverage = labelled / n.
                 The two bases disagree by construction on early exits, so one is never quoted
                 as the other.

EXCESS = hit - mean entryPrice in percentage points; for a BUY that is expected ROI only when
hit IS the resolution probability (OUTCOME basis). CI = market-clustered bootstrap.

Stdlib only. Self-test: python3 scripts/lib/band_cell.py
"""
from __future__ import annotations

import re

DEFAULT_BANDS = ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001))

DEDUPE_KEY = ("botId", "walletAddress", "marketId", "outcome")


def norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def band_label(lo: float, hi: float) -> str:
    return f"{lo:.1f}-{hi:.1f}" if hi <= 1 else "0.8-1.0"


def in_band(entry_price, lo: float, hi: float) -> bool:
    return entry_price is not None and lo <= entry_price < hi


def lane_of(row) -> str:
    s = str(row.get("rj") or "") + str(row.get("rk") or "")
    return "short_ttr" if ("hort-TTR" in s or "short-ttr" in s) else "main"


def is_filled(row) -> bool:
    return row.get("fs", row.get("fillStatus")) == "filled"


def is_position(row) -> bool:
    return (row.get("fs", row.get("fillStatus")) or "NULL") != "unfilled"


def dedupe_book(rows, key=DEDUPE_KEY):
    """First leg per key across the WHOLE book by openedAt. Order-independent of input."""
    seen, out = set(), []
    for r in sorted(rows, key=lambda x: (x.get("openedAt") is None, x.get("openedAt") or 0)):
        k = tuple(r.get(c) for c in key)
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def select(rows, lo, hi, lane="all", fill="all", dedupe="book", book=None):
    """The canonical cell. `rows` should be the WHOLE book for dedupe='book'.

    dedupe='book'   -- canonical: dedupe the whole book, then filter.
    dedupe='filter' -- the 2026-12-13 book-clock order: filter band/fill, then dedupe inside it.
    Returns (legs, lane_annotated) where every leg has 'lane' and 'band' set.
    """
    src = book if book is not None else rows
    if dedupe == "book":
        rs = dedupe_book(src)
    else:
        rs = list(rows)
    rs = [dict(r, lane=lane_of(r)) for r in rs
          if in_band(r.get("entryPrice"), lo, hi) and r.get("openedAt") is not None
          and (r.get("resolvedAt") or r.get("closedAt")) is not None]
    if lane != "all":
        rs = [r for r in rs if r["lane"] == lane]
    if fill == "position":
        rs = [r for r in rs if is_position(r)]
    elif fill == "filled":
        rs = [r for r in rs if is_filled(r)]
    elif fill != "all":
        raise ValueError("fill must be all|position|filled, got %r" % (fill,))
    if dedupe == "filter":
        rs = dedupe_book(rs)
    return rs


def annotate_labels(rows, labels: dict, outcome_key="outcome", pnl_key="pnl"):
    """Attach won (EXIT sign) and wonOut (OUTCOME vs venue label) to each leg.

    `labels` maps PaperTrade.id -> OutcomeReview.finalOutcome (None/absent = unlabelled).
    """
    out = []
    for r in rows:
        d = dict(r)
        d["won"] = 1 if (d.get(pnl_key) or 0) > 0 else 0
        lab = labels.get(d.get("id"))
        d["wonOut"] = (1 if norm(lab) == norm(d.get(outcome_key)) else 0) if lab else None
        out.append(d)
    return out


def self_test() -> int:
    fails, arms = 0, 0

    def arm(name, cond, detail=""):
        nonlocal fails, arms
        arms += 1
        if not cond:
            fails += 1
        print("  " + ("PASS" if cond else "FAIL") + "  " + name + ((" -- " + detail) if detail and not cond else ""))

    rm = {"botId": "B", "walletAddress": "w", "marketId": "m", "outcome": "Yes",
          "entryPrice": 0.70, "openedAt": 10, "closedAt": 20, "fs": "filled", "rj": "[short-TTR]", "pnl": 1.0}
    # 1. band is half-open: 0.60 in, 0.80 out
    arm("0.60 is inside [0.60,0.80)", in_band(0.60, 0.6, 0.8))
    arm("0.80 is outside [0.60,0.80)", not in_band(0.80, 0.6, 0.8))
    # 2. dedupe is per key and keeps the EARLIEST leg regardless of input order
    a = dict(rm, id="a", entryPrice=0.50, openedAt=1)
    b = dict(rm, id="b", entryPrice=0.70, openedAt=2)
    got = dedupe_book([b, a])
    arm("dedupe keeps the earliest leg per key", [x["id"] for x in got] == ["a"])
    # 3. canonical dedupe-book drops a repeat copy whose first leg is in another band;
    #    filter-then-dedupe keeps it (the 2026-12-13 book-clock order)
    book = [a, b]
    canon = select(book, 0.6, 0.8, lane="all", fill="position", dedupe="book")
    filt = select(book, 0.6, 0.8, lane="all", fill="position", dedupe="filter")
    arm("canonical (dedupe-then-filter) drops the out-of-band repeat copy", len(canon) == 0)
    arm("filter-then-dedupe keeps it (the 3-leg delta, reproduced in miniature)", len(filt) == 1)
    # 4. fill class: 'position' keeps NULL, excludes 'unfilled'; 'filled' is filled only
    u = dict(b, id="u", marketId="m2", fs="unfilled")
    n = dict(b, id="n", marketId="m3", fs=None)
    arm("position class excludes unfilled", len(select([u], 0.6, 0.8, fill="position")) == 0)
    arm("position class keeps NULL (unadjudicated is not unfilled)", len(select([n], 0.6, 0.8, fill="position")) == 1)
    arm("filled class keeps only filled", len(select([n, b], 0.6, 0.8, fill="filled")) == 1)
    # 5. lane marker
    arm("short-TTR marker -> short_ttr lane", lane_of({"rj": '["short-TTR"]'}) == "short_ttr")
    arm("no marker -> main lane", lane_of({"rj": "[]", "rk": "{}"}) == "main")
    # 6. the two bases are different on an early exit that later won
    ex = annotate_labels([dict(b, pnl=-1.0, outcome="Yes")], {"b": "Yes"})[0]
    arm("EXIT sign and OUTCOME label disagree on an early exit that won",
        ex["won"] == 0 and ex["wonOut"] == 1)
    # 7. normalisation joins punctuation/case variants
    arm("outcome text normalises punctuation", norm("Yes, by 2%") == norm("yes by 2"))
    # 8. unlabelled leg carries None, not 0 (a 0 would depress the OUTCOME denominator)
    arm("unlabelled leg has wonOut None", annotate_labels([b], {})[0]["wonOut"] is None)
    print("-- %d/%d self-test arms green" % (arms - fails, arms))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(self_test())
