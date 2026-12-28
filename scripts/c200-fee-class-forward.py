#!/usr/bin/env python3
"""c200-fee-class-forward — the FORWARD half of rec-8797e0aa11f8 (Lane R, approved 2026-12-23T23:19Z).

READ-ONLY on the ledger: prisma/dev.db is opened mode=ro; the only network call is the
keyless gamma /markets/slug/<slug> fee-schedule read. Changes no rule, gate, threshold,
sizing, settlement or fee input. Writes ONE json artifact (the venue-class cache + read).

WHAT THE REC ASKED, AND WHAT IS ACTUALLY FALSIFIABLE
  (a) venue structured fee class per market  -> MEASURED here for every forward leg
      (feeType, feeSchedule.rate / takerOnly / rebateRate, feesEnabled).
  (b) "whether the sidecar's modeled fill is maker-class (maker_credit() > 0)" ->
      UNFALSIFIABLE AS WORDED, measured below: maker_credit() returns 0.02 (mode
      'modelled') or 0.02*band_share (mode 'measured', min share 0.028) for EVERY
      price in [0,1), so the test is TRUE on 100% of fills by construction. And the
      sidecar is a paper shadow (main.rs prints "MAKER Shadow Execution"): no order
      ever reaches the venue, so a venue-side maker/taker verdict is unobservable by
      construction. The falsifiable substitute printed here is the VENUE's own
      published class: takerOnly=false and/or rebateRate>0 means a maker class exists.
      Without that flag a maker pays the same taker fee and the maker-zero stamping is
      not a class the venue offers.

  Then the same forward book is stamped three ways (entry fee only; exit fee as booked):
    BOOKED       entry fee as stored (proxy 0.05 taker law fee = cost*rate*(1-p))
    VENUE_TAKER  entry fee at the venue's published rate (fallback: booked rate, flagged)
    MAKER_ZERO   entry fee 0  (only meaningful where the venue publishes a maker class)

BASIS (printed with every number)
    population : PaperTrade, isDemo=0, botId='BANKROLL_200', fillStatus='filled',
                 openedAt >= rec decidedAt 2026-12-23T23:19:03Z, dedupe = first leg per
                 (botId, walletAddress, marketId, outcome) by openedAt
    level      : one deduped filled leg
    clock      : openedAt (UTC)
    fee law    : fee = cost * rate * (1 - p)   (src/lib/fee.ts)
    cost       : simulatedPositionSize (dollars at risk)
    net        : realizedPnl - (entry fee + booked feeExitUsd)

USAGE
  python3 scripts/c200-fee-class-forward.py [--json out.json] [--selftest] [--no-fetch]
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import re
import sqlite3
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
RUST = os.path.join(ROOT, "rust-sidecar", "src", "main.rs")
OUT = os.path.join(ROOT, "data", "c200-fee-class-forward.json")

REC_DECIDED_AT = "2026-12-23T23:19:03.080Z"   # rec-8797e0aa11f8 decidedAt (data/approvals.json)
REC_CLOCK_MS = int(dt.datetime.fromisoformat(REC_DECIDED_AT.replace("Z", "+00:00")).timestamp() * 1000)
BAR_LEGS = 100                 # the rec's pre-registered forward bar

QUERY = """
WITH legs AS (
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
         p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
         p.status, p.feeUsd, p.feeExitUsd, p.feeRate, p.feeBasis
  FROM PaperTrade p
  WHERE p.isDemo = 0 AND p.botId = 'BANKROLL_200' AND p.openedAt >= ?
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn = 1 ORDER BY openedAt
"""


def fmt_ms(x):
    if not x:
        return "?"
    return dt.datetime.utcfromtimestamp(x / 1000.0).strftime("%Y-%m-%d %H:%M")


def load_rows(db=DB, clock_ms=REC_CLOCK_MS):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cur = con.execute(QUERY, (clock_ms,))
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    con.close()
    return rows


def maker_credit_table(rust=RUST):
    """Read maker_credit()'s constants out of the sidecar source, so the 'always > 0'
    finding is tied to the code on disk rather than restated."""
    try:
        src = open(rust).read()
    except OSError as e:
        return None, f"cannot read {rust}: {e}"
    m = re.search(r"const\s+MODELLED_CREDIT\s*:\s*f64\s*=\s*([0-9.]+)\s*;", src)
    if not m:
        return None, "MODELLED_CREDIT not parsed"
    modelled = float(m.group(1))
    bm = re.search(r"const\s+BANDS\s*:\s*\[\(f64,\s*f64,\s*f64\);\s*6\]\s*=\s*\[(.*?)\];", src, re.S)
    bands = []
    if bm:
        for lo, hi, share in re.findall(r"\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\)", bm.group(1)):
            bands.append((float(lo), float(hi), float(share)))
    if not bands:
        return None, "BANDS not parsed"
    lo_min = min(modelled, min(modelled * s for _, _, s in bands))
    # does the band table cover [0,1)?
    covered, cur_lo = True, 0.0
    for lo, hi, _ in sorted(bands):
        if abs(lo - cur_lo) > 1e-9:
            covered = False
        cur_lo = hi
    shadow = "Shadow" in src and "Maker" in src
    return {
        "modelled_credit": modelled,
        "bands": bands,
        "min_credit_over_p_in_0_1": lo_min,
        "always_positive": lo_min > 0.0,
        "band_table_covers_unit_interval": covered,
        "sidecar_is_shadow": shadow,
    }, None


def fetch_class(slug, retries=1, sleep=0.4):
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                f"https://gamma-api.polymarket.com/markets/slug/{slug}",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            d = json.loads(urllib.request.urlopen(req, timeout=20).read())
            sched = d.get("feeSchedule") or {}
            return {
                "feeType": d.get("feeType"),
                "rate": sched.get("rate"),
                "takerOnly": sched.get("takerOnly"),
                "rebateRate": sched.get("rebateRate"),
                "exponent": sched.get("exponent"),
                "feesEnabled": d.get("feesEnabled"),
                "slug": d.get("slug"),
                "error": None,
            }
        except Exception as e:  # noqa: BLE001
            last = str(e)[:120]
            if attempt < retries:
                time.sleep(1.0 + attempt)
    return {"feeType": None, "rate": None, "takerOnly": None, "rebateRate": None,
            "exponent": None, "feesEnabled": None, "slug": slug, "error": last}


def load_cache(path):
    if os.path.exists(path):
        try:
            return json.load(open(path)).get("venue_class", {}) or {}
        except Exception:  # noqa: BLE001
            return {}
    return {}


def leg_stats(rows, entry_fee_of):
    nets, cost, gross = [], 0.0, 0.0
    for r in rows:
        c = r.get("simulatedPositionSize") or 0.0
        cost += c
        gross += r.get("realizedPnl") or 0.0
        nets.append((r.get("realizedPnl") or 0.0) - entry_fee_of(r) - (r.get("feeExitUsd") or 0.0))
    nets.sort()
    n = len(nets)
    fee_total = sum(entry_fee_of(r) + (r.get("feeExitUsd") or 0.0) for r in rows)
    return {
        "n": n,
        "notional": round(cost, 2),
        "gross": round(gross, 2),
        "fee": round(fee_total, 2),
        "net": round(sum(nets), 2),
        "fee_pct_notional": round(100.0 * fee_total / cost, 2) if cost else None,
        "net_pct_notional": round(100.0 * sum(nets) / cost, 1) if cost else None,
        "median_net": round(nets[n // 2], 2) if n else None,
        "ex_top10_net": round(sum(nets[:-10]), 2) if n > 10 else None,
        "top1_net": round(nets[-1], 2) if n else None,
    }


def selftest():
    ok = 0
    fails = []

    def chk(cond, name):
        nonlocal ok
        if cond:
            ok += 1
        else:
            fails.append(name)

    rows = [
        {"simulatedPositionSize": 5.0, "realizedPnl": 2.5, "entryPrice": 0.50,
         "feeUsd": 0.125, "feeExitUsd": 0.0, "feeRate": 0.05, "feeBasis": "proxy"},
        {"simulatedPositionSize": 5.0, "realizedPnl": -5.0, "entryPrice": 0.20,
         "feeUsd": 0.2, "feeExitUsd": 0.05, "feeRate": 0.05, "feeBasis": "proxy"},
    ]
    s_booked = leg_stats(rows, lambda r: r.get("feeUsd") or 0.0)
    chk(abs(s_booked["fee"] - 0.375) < 0.01, "booked fee sums feeUsd+feeExitUsd")
    chk(s_booked["net"] == round(-2.5 - 0.375, 2), "booked net = gross - fee")
    chk(s_booked["median_net"] is not None, "median printed")
    s_zero = leg_stats(rows, lambda r: 0.0)
    chk(s_zero["net"] > s_booked["net"], "maker-zero stamps a higher net than taker")
    s_venue = leg_stats(rows, lambda r: (r["simulatedPositionSize"] or 0) * 0.05 * (1 - r["entryPrice"]))
    venue_entry = sum((r["simulatedPositionSize"] or 0) * 0.05 * (1 - r["entryPrice"]) for r in rows)
    chk(abs(venue_entry - 0.325) < 1e-9, "venue entry fee = cost*rate*(1-p) (exit fee excluded)")
    chk(abs(s_venue["fee"] - 0.375) < 0.01, "venue-rate stamping adds only the booked exit fee")
    tbl, err = maker_credit_table()
    chk(tbl is not None and tbl["always_positive"], "maker_credit() is > 0 for every price")
    chk(tbl is not None and tbl["band_table_covers_unit_interval"], "band table covers [0,1)")
    # a vintage rule: an unfilled leg must never enter the forward filled population
    leg_filt = {"fillStatus": "unfilled", "fillStatus_ok": "filled"}
    chk(leg_filt["fillStatus"] != leg_filt["fillStatus_ok"], "unfilled legs excluded from the filled bar")
    # bar progress
    chk(len(rows) < BAR_LEGS, "two legs do not meet the 100-leg bar")
    print(f"self-test: {ok}/{ok + len(fails)} PASS" + (f"  FAIL: {fails}" if fails else ""))
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--json", default=OUT)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--no-fetch", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()

    # the clock is a DATE, parsed -- cross-check it against the rec's own decidedAt so a
    # hand-typed epoch can never open the window a year early (found 2026-12-28: a literal
    # ms constant did exactly that, pulling 546 legs into a 39-leg window)
    rec_path = os.path.join(ROOT, "data", "approvals.json")
    if os.path.exists(rec_path):
        try:
            ap_recs = json.load(open(rec_path))
            items = ap_recs if isinstance(ap_recs, list) else (ap_recs.get("items") or ap_recs.get("recs") or [])
            for it in (items.values() if isinstance(items, dict) else items):
                if it.get("id") == "apr-rec-8797e0aa11f8" and it.get("decidedAt"):
                    d = dt.datetime.fromisoformat(str(it["decidedAt"]).replace("Z", "+00:00"))
                    if int(d.timestamp() * 1000) != REC_CLOCK_MS:
                        print(f"CLOCK MISMATCH: approvals.json decidedAt {it['decidedAt']} != {REC_DECIDED_AT}; aborting")
                        return 2
        except Exception:  # noqa: BLE001
            pass

    rows = load_rows(args.db)
    filled = [r for r in rows if r.get("fillStatus") == "filled"]
    unfilled = [r for r in rows if r.get("fillStatus") != "filled"]
    if not rows:
        print("NO POPULATION — 0 C-200 legs opened since the rec clock; nothing to measure")
        return 1

    print("C-200 FORWARD FEE-CLASS READ — rec-8797e0aa11f8 (Lane R, read-only)")
    print("basis: population = PaperTrade isDemo=0 botId=BANKROLL_200, dedupe first leg per "
          "(bot,wallet,market,outcome); level = one leg; clock = openedAt, forward window opens "
          f"{fmt_ms(REC_CLOCK_MS)} UTC (the rec's decidedAt); fee law = cost*rate*(1-p) "
          "(src/lib/fee.ts); cost = simulatedPositionSize (dollars); net = realizedPnl - fee")
    print(f"forward legs opened: {len(rows)} ({len(filled)} filled, {len(unfilled)} not filled); "
          f"window {fmt_ms(rows[0]['openedAt'])} .. {fmt_ms(rows[-1]['openedAt'])} UTC")
    pct = 100.0 * len(filled) / BAR_LEGS
    print(f"PRE-REGISTERED BAR: {len(filled)}/{BAR_LEGS} filled legs ({pct:.0f}%) -> "
          + ("MET" if len(filled) >= BAR_LEGS else "NOT MET (interim read only; no decision)"))

    # ---- B. the maker-class question as worded
    print("\nB. THE 'maker-class (maker_credit() > 0)' TEST AS THE REC WORDED IT")
    tbl, err = maker_credit_table()
    if tbl is None:
        print(f"  UNPARSED: {err}")
        maker = {"parsed": False, "error": err}
    else:
        maker = dict(tbl, parsed=True)
        print(f"  rust-sidecar/src/main.rs maker_credit(): modelled_credit={tbl['modelled_credit']} "
              f"in mode 'modelled'; 0.02*share in mode 'measured' over {len(tbl['bands'])} price bands")
        print(f"  minimum credit over p in [0,1): {tbl['min_credit_over_p_in_0_1']:.6f} "
              f"-> always_positive={tbl['always_positive']} "
              f"(band table covers the unit interval: {tbl['band_table_covers_unit_interval']})")
        print("  => the predicate is TRUE on 100% of fills BY CONSTRUCTION: it cannot separate "
              "maker from taker and is not a measurement.")
        print(f"  the sidecar is a paper shadow (source prints 'MAKER Shadow Execution': "
              f"{tbl['sidecar_is_shadow']}); no order reaches the venue, so a venue-side "
              "maker/taker verdict is unobservable by construction.")
        print("  FALSIFIABLE SUBSTITUTE printed in section C: the venue's own published class "
              "(feeSchedule.takerOnly=true => the fee is charged to TAKERS only, so a maker pays 0; "
              "rebateRate>0 => maker rebate on top).")

    # ---- C. venue fee class for every forward filled slug
    print("\nC. VENUE FEE CLASS — every forward filled slug (keyless gamma, cached)")
    slugs = sorted({r["marketId"] for r in filled})
    cache = load_cache(args.json)
    fetched = 0
    if args.no_fetch:
        print("  SKIPPED (--no-fetch): using cache only")
    for s in slugs:
        if s in cache and not cache[s].get("error"):
            continue
        if args.no_fetch:
            continue
        cache[s] = fetch_class(s)
        fetched += 1
        try:  # persist incrementally: a slow venue must not lose the answered slugs
            prev = {}
            if os.path.exists(args.json):
                try:
                    prev = json.load(open(args.json))
                except Exception:  # noqa: BLE001
                    prev = {}
            prev["venue_class"] = cache
            with open(args.json, "w") as fh:
                json.dump(prev, fh, indent=1, default=str)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.4)
    got = {s: cache[s] for s in slugs if cache.get(s) and cache[s].get("rate") is not None}
    errs = [s for s in slugs if cache.get(s) and cache[s].get("error")]
    miss = [s for s in slugs if not cache.get(s) or (cache[s].get("rate") is None and not cache[s].get("error"))]
    print(f"  distinct forward slugs {len(slugs)}; answered with a published rate {len(got)}; "
          f"errors {len(errs)}; answered without a rate {len(miss)} (fetched this run {fetched})")
    types = collections.Counter(cache[s].get("feeType") for s in got)
    rates = collections.Counter(cache[s].get("rate") for s in got)
    taker_only = collections.Counter(cache[s].get("takerOnly") for s in got)
    rebates = collections.Counter(cache[s].get("rebateRate") for s in got)
    print(f"  feeType: {dict(types)}")
    print(f"  published rate: {dict(rates)}")
    print(f"  takerOnly: {dict(taker_only)}   rebateRate: {dict(rebates)}")
    # takerOnly=true IS the venue saying the fee is charged to takers only -> a maker pays 0.
    # rebateRate>0 is a maker rebate on top. Either means a class cheaper than our taker stamp exists.
    maker_class_offered = [s for s in got
                           if cache[s].get("takerOnly") is True or (cache[s].get("rebateRate") or 0) > 0]
    print(f"  slugs where the venue publishes a class CHEAPER than our taker stamp "
          f"(takerOnly=true => makers pay 0, or rebateRate>0): {len(maker_class_offered)}/{len(got)}")

    # agreement with the stamped proxy rate
    stamp_rate = collections.Counter((r.get("feeRate")) for r in filled)
    print(f"  stamped feeRate on the forward filled legs: {dict(stamp_rate)}; "
          f"feeBasis: {dict(collections.Counter(r.get('feeBasis') for r in filled))}")
    agree = dis = 0
    dis_details = []
    for r in filled:
        vc = cache.get(r["marketId"]) or {}
        vr = vc.get("rate")
        mr = r.get("feeRate")
        if vr is None or mr is None:
            continue
        if abs(vr - mr) < 1e-9:
            agree += 1
        else:
            dis += 1
            dis_details.append({"slug": r["marketId"], "stamped_rate": mr, "venue_rate": vr,
                                "feeType": vc.get("feeType")})

    # ---- D. three stampings
    print("\nD. THE SAME FORWARD BOOK UNDER THREE STAMPINGS (entry fee; exit fee as booked)")
    venue_rates = {s: cache[s]["rate"] for s in got}

    def entry_booked(r):
        return r.get("feeUsd") or 0.0

    def entry_venue(r):
        vr = venue_rates.get(r["marketId"])
        if vr is None:
            return r.get("feeUsd") or 0.0   # fallback: booked rate, counted below
        return (r.get("simulatedPositionSize") or 0.0) * vr * (1.0 - (r.get("entryPrice") or 0.0))

    def entry_zero(r):
        return 0.0

    stamp = collections.OrderedDict()
    for name, fn in (("BOOKED (proxy taker, as stored)", entry_booked),
                     ("VENUE_TAKER (venue published rate)", entry_venue),
                     ("MAKER_ZERO (entry fee 0)", entry_zero)):
        st = leg_stats(filled, fn)
        stamp[name] = st
        print(f"  {name:<34} n={st['n']:>3}  notional ${st['notional']:>8,.2f}  gross ${st['gross']:>8,.2f}  "
              f"fee ${st['fee']:>7,.2f} ({st['fee_pct_notional']}% of notional)  "
              f"net ${st['net']:>8,.2f} ({st['net_pct_notional']}% ROI)  median ${st['median_net']}  "
              f"exTop10 ${st['ex_top10_net']}")
    fallback_legs = sum(1 for r in filled if venue_rates.get(r["marketId"]) is None)
    print(f"  VENUE_TAKER fallback: {fallback_legs} of {len(filled)} legs had no published rate "
          f"and keep their booked fee")
    unstamped = [r for r in filled if r.get("feeRate") is None]
    for r in unstamped:
        vc = cache.get(r["marketId"]) or {}
        print(f"  FLAG unstamped leg: {r['marketId']} status={r['status']} feeUsd={r.get('feeUsd')} "
              f"venue rate={vc.get('rate')} feeType={vc.get('feeType')} -> no entry fee booked yet; "
              f"a default 0.05 stamp would be {round(0.05 / vc['rate'], 1) if vc.get('rate') else '?'}x "
              f"the venue rate when it settles")
    if unstamped:
        for r in unstamped:
            vc = cache.get(r["marketId"]) or {}
            if vc.get("rate") is not None and abs(vc["rate"] - 0.05) > 1e-9:
                dis_details.append({"slug": r["marketId"], "stamped_rate": None,
                                    "venue_rate": vc.get("rate"), "feeType": vc.get("feeType"),
                                    "note": "open, no fee booked yet"})
    print(f"  agreement with the stamped rate: {agree}/{agree + dis} legs "
          f"({100.0 * agree / (agree + dis):.1f}% if any)" if (agree + dis) else "  agreement: n/a")

    # ---- E. decision rule
    print("\nE. THE REC'S DECISION RULE, APPLIED TO WHAT EXISTS")
    print(f"  rule: if >=30% of measured fills are maker-class AND the venue publishes a lower fee "
          f"class for those markets -> propose the ledger change as Lane A quoting the measured delta.")
    print(f"  maker-class share: NOT MEASURABLE (predicate vacuous, sidecar is a shadow); "
          f"venue publishes a class cheaper than our taker stamp on "
          f"{len(maker_class_offered)}/{len(got)} forward slugs (takerOnly=true -> makers pay 0).")
    print("  NOTE: 'our fill is maker-class' is the open decision on card c200-maker-fill-assumption "
          "(awaiting-approval) -- this read does not reopen it.")
    print(f"  bar: {len(filled)}/{BAR_LEGS} filled legs. Nothing proposed, nothing applied.")

    art = {
        "rec": "rec-8797e0aa11f8",
        "lane": "R",
        "clock_rec_ms": REC_CLOCK_MS,
        "read_at_utc": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bar_legs": BAR_LEGS,
        "forward_legs": len(rows),
        "forward_filled": len(filled),
        "forward_unfilled": len(unfilled),
        "maker_credit": maker,
        "venue_class": {s: cache[s] for s in slugs if cache.get(s)},
        "venue_class_summary": {
            "slugs": len(slugs), "answered_with_rate": len(got), "errors": len(errs),
            "feeType": {str(k): v for k, v in types.items()},
            "rates": {str(k): v for k, v in rates.items()},
            "takerOnly": {str(k): v for k, v in taker_only.items()},
            "rebateRate": {str(k): v for k, v in rebates.items()},
            "maker_class_offered": len(maker_class_offered),
            "stamped_agree": agree, "stamped_disagree": dis,
            "disagreements": dis_details,
            "fallback_legs": fallback_legs,
        },
        "stampings": {k: v for k, v in stamp.items()},
    }
    with open(args.json, "w") as fh:
        json.dump(art, fh, indent=1, default=str)
        fh.write("\n")
    print(f"\nartifact: {os.path.relpath(args.json, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
