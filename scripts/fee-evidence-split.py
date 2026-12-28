#!/usr/bin/env python3
"""fee-evidence-split — does the C-200 fee number rest on an OBSERVED rate or a MODELLED one?

READ-ONLY. Opens prisma/dev.db with mode=ro. Writes nothing, changes no rule, gate,
threshold, fee input or settlement call site. (Rec `rec-30732f35195a`, approved
2026-12-27T06:29Z, lane R.)

WHY THIS EXISTS
    Every PaperTrade row carries a fee stamp (feeUsd / feeExitUsd / feeRate /
    feeBasis). `feeBasis` already encodes the evidence bit the rec asked for:
      'venue'  -> the rate came from the venue's own published fee schedule
                  (data/fee-schedules.jsonl, slug -> feeSchedule.rate)  = OBSERVED
      'proxy'  -> the rate came from the slug-keyword proxy in
                  src/lib/scoring/price-edge.ts                        = MODELLED
      'unfilled' -> no fill, no fee
    So the stamp exists; what no instrument printed is the SPLIT. Every headline
    C-200 fee figure today is one blended number over two populations whose bases
    are not the same claim: a fee computed from a published 0.05 is observed, a fee
    computed from a keyword default is a guess that happens to be expressed in
    dollars. This script prints the hurdle, net PnL and leg count for the two
    populations SEPARATELY and never blends them into one line.

BASIS (printed with every number)
    population : PaperTrade, isDemo=0, status in (closed,resolved), dedupe = first leg
                 per (botId, walletAddress, marketId, outcome) by openedAt
    level      : one deduped leg
    clock      : openedAt (UTC)
    cost       : simulatedPositionSize (DOLLARS at risk, never shares)
    gross      : realizedPnl; fee = COALESCE(feeUsd,0)+COALESCE(feeExitUsd,0)
    net        : gross - fee; fee/notional = fee / cost; net ROI = net / cost
    feeRate    : the stamped rate (0.05 default, 0.04 politics/finance, 0.07 crypto,
                 venue rate where observed)

SECTIONS
  A  C-200 fee-evidence split: observed (venue) vs modelled (proxy) vs unfilled vs null
  A2 C-200 same split by rule-set era (the model-rate population is NOT spread evenly)
  B  STANDARD, same split (context: STANDARD is where the venue capture landed)
  C  fill-confirmed only (fillStatus='filled'), same split
  D  basis integrity: venue-stamped legs whose rate cannot be re-verified from the
     committed capture file; modelled legs a venue capture COULD upgrade today
  E  --sample N: seeded random sample of distinct modelled slugs, fetched keyless from
     the venue (gamma /markets/slug/<slug>), agreement with the modelled rate and the
     fee delta if the modelled population were re-priced at venue truth (MEASURED,
     nothing written). Without --sample this section prints SKIPPED.

USAGE
  python3 scripts/fee-evidence-split.py [--sample 60] [--selftest] [--json out.json]
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import random
import sqlite3
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
SCHED = os.path.join(ROOT, "data", "fee-schedules.jsonl")

BASE = """
WITH legs AS (
  SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
         p.realizedPnl, p.simulatedPositionSize, p.fillStatus, p.openedAt,
         p.status, p.feeUsd, p.feeExitUsd, p.feeRate, p.feeBasis,
         j.ruleSetVersion AS rv
  FROM PaperTrade p LEFT JOIN DecisionJournal j ON j.id = p.decisionJournalId
  WHERE p.isDemo = 0
), dedup AS (
  SELECT *, ROW_NUMBER() OVER (
      PARTITION BY botId, walletAddress, marketId, outcome ORDER BY openedAt) rn
  FROM legs
)
SELECT * FROM dedup WHERE rn=1 AND status IN ('closed','resolved') ORDER BY openedAt
"""

CLASSES = ["venue", "proxy", "unfilled", "null"]
LABEL = {"venue": "OBSERVED (venue)", "proxy": "MODELLED (proxy)", "unfilled": "unfilled (no fee)", "null": "NULL basis"}


def fmt_ms(x):
    if not x:
        return "?"
    return dt.datetime.utcfromtimestamp(x / 1000.0).strftime("%Y-%m-%d %H:%M")


def era_of(rv):
    if rv is None or rv <= 0:
        return "no-era"
    if rv >= 81:
        return "v81+"
    if rv >= 68:
        return "v68-80"
    if rv >= 49:
        return "v49-67"
    return "<v49"


def load_sched(path=SCHED):
    """slug -> venue rate. Only rows the venue actually published a rate for."""
    out = {}
    if not os.path.exists(path):
        return out
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            slug = o.get("slug")
            sched = o.get("feeSchedule") or {}
            rate = sched.get("rate")
            if slug is not None and rate is not None:
                out[slug] = rate
    return out


def classify(row, venue_rates):
    """The evidence class of one leg. 'unverifiable-venue' is venue-stamped but its
    rate is not in the committed capture file -> the OBSERVED claim cannot be re-checked."""
    b = (row.get("feeBasis") or "null").strip() or "null"
    if b == "venue" and row.get("marketId") not in venue_rates:
        return "venue-unverifiable"
    if b in ("venue", "proxy", "unfilled"):
        return b
    return "null"


def leg_fee(r):
    return (r.get("feeUsd") or 0.0) + (r.get("feeExitUsd") or 0.0)


def agg(rows):
    cost = sum(r.get("simulatedPositionSize") or 0.0 for r in rows)
    gross = sum(r.get("realizedPnl") or 0.0 for r in rows)
    fee = sum(leg_fee(r) for r in rows)
    net = gross - fee
    nets = sorted(((r.get("realizedPnl") or 0.0) - leg_fee(r) for r in rows))
    med = nets[len(nets) // 2] if nets else 0.0
    ex10 = sum(nets[:-10]) if len(nets) > 10 else None
    return {
        "n": len(rows),
        "cost": round(cost, 2),
        "gross": round(gross, 2),
        "fee": round(fee, 2),
        "net": round(net, 2),
        "fee_pct_notional": round(100.0 * fee / cost, 2) if cost else None,
        "net_roi_pct": round(100.0 * net / cost, 1) if cost else None,
        "net_median": round(med, 2) if nets else None,
        "net_ex_top10": round(ex10, 2) if ex10 is not None else None,
        "net_top1": round(nets[-1], 2) if nets else None,
        "slugs": len({r.get("marketId") for r in rows}),
    }


def split(rows, venue_rates):
    out = collections.OrderedDict((c, []) for c in CLASSES)
    unver = []
    for r in rows:
        c = classify(r, venue_rates)
        if c == "venue-unverifiable":
            out["venue"].append(r)
            unver.append(r)
        else:
            out[c].append(r)
    return out, unver


def print_split(title, rows, venue_rates, extra=""):
    parts, unver = split(rows, venue_rates)
    total_fee = sum(leg_fee(r) for r in rows) or 0.0
    print(f"\n{title}{(' — ' + extra) if extra else ''}")
    print(f"  {'basis':<17} {'legs':>6} {'%legs':>6} {'notional':>11} {'gross':>10} {'fee $':>9} "
          f"{'fee/not%':>8} {'net':>10} {'netROI%':>8} {'feeShare%':>9} {'medianNet':>10} {'exTop10':>10}")
    for c in CLASSES:
        v = parts[c]
        if not v:
            continue
        a = agg(v)
        share = round(100.0 * a["fee"] / total_fee, 1) if total_fee else 0.0
        print(f"  {LABEL[c]:<17} {a['n']:>6,} {100.0 * a['n'] / len(rows):>5.1f}% {a['cost']:>11,.2f} "
              f"{a['gross']:>10,.2f} {a['fee']:>9,.2f} {a['fee_pct_notional']:>8.2f} {a['net']:>10,.2f} "
              f"{a['net_roi_pct']:>8.1f} {share:>9.1f} {a['net_median']:>10,.2f} "
              f"{(a['net_ex_top10'] if a['net_ex_top10'] is not None else float('nan')):>10,.2f}")
    print(f"  basis note: observed = rate published by the venue (data/fee-schedules.jsonl); "
          f"modelled = slug-keyword proxy; fee/not% = booked fee / notional at risk; "
          f"net = gross - fee; level = one deduped leg; clock = openedAt")
    if unver:
        rates = collections.Counter(r.get("feeRate") for r in unver)
        print(f"  ATTN {len(unver)} venue-stamped leg(s) on {len({r['marketId'] for r in unver})} slug(s) are NOT in the "
              f"committed capture file -> OBSERVED claim NOT re-verifiable from the artifact (rates {dict(rates)}, "
              f"fee ${sum(leg_fee(r) for r in unver):,.2f})")
    return parts, unver


def sample_venue(slugs, n, seed=7, sleep=0.5, retries=2):
    """Fetch the venue's feeSchedule.rate for a seeded random sample of slugs (keyless)."""
    pool = sorted(slugs)
    rng = random.Random(seed)
    pick = rng.sample(pool, min(n, len(pool)))
    got, errs = {}, []
    for s in pick:
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(
                    f"https://gamma-api.polymarket.com/markets/slug/{s}",
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                d = json.loads(urllib.request.urlopen(req, timeout=20).read())
                sched = d.get("feeSchedule") or {}
                got[s] = {"rate": sched.get("rate"), "feeType": d.get("feeType"),
                          "takerOnly": sched.get("takerOnly"), "rebateRate": sched.get("rebateRate")}
                break
            except Exception as e:  # noqa: BLE001
                if attempt == retries:
                    errs.append((s, str(e)[:80]))
                else:
                    time.sleep(1.0 + attempt)
        time.sleep(sleep)
    return pick, got, errs


def section_e(rows, venue_rates, n):
    print(f"\nE. VENUE-TRUTH SAMPLE on the MODELLED population (--sample {n})")
    if n <= 0:
        print("  SKIPPED (pass --sample N to fetch venue fee schedules keyless)")
        return {}
    modelled = [r for r in rows if classify(r, venue_rates) == "proxy"]
    by_slug = collections.defaultdict(list)
    for r in modelled:
        by_slug[r["marketId"]].append(r)
    pick, got, errs = sample_venue(list(by_slug), n, seed=7)
    agree = dis = 0
    delta_fee = 0.0
    dis_rows = []
    seen_legs = [r for s0 in got for r in by_slug.get(s0, [])]
    booked_sampled_fee = sum(leg_fee(r) for r in seen_legs)
    for s, info in got.items():
        vr = info.get("rate")
        legs = by_slug[s]
        mr = legs[0].get("feeRate")
        if vr is None:
            continue
        # fee law: fee = cost * rate * (1 - p)
        old = sum((r.get("simulatedPositionSize") or 0.0) * (mr or 0.0) * (1 - (r.get("entryPrice") or 0.0)) for r in legs)
        new = sum((r.get("simulatedPositionSize") or 0.0) * vr * (1 - (r.get("entryPrice") or 0.0)) for r in legs)
        if abs(vr - (mr or 0.0)) < 1e-9:
            agree += 1
        else:
            dis += 1
            delta_fee += new - old
            dis_rows.append({"slug": s, "modelled_rate": mr, "venue_rate": vr, "legs": len(legs),
                             "fee_delta": round(new - old, 2), "feeType": info.get("feeType")})
    bots_in_pick = collections.Counter(r["botId"] for s0 in pick for r in by_slug.get(s0, []))
    print(f"  population sampled : distinct MODELLED slugs {len(by_slug)} of {len(modelled)} modelled legs "
          f"(sampled legs by bot: {dict(bots_in_pick)}); "
          f"requested {len(pick)}, answered {len(got)}, errors {len(errs)}")
    print(f"  clock              : sample fetched {dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')} (keyless gamma)")
    if got:
        print(f"  agreement          : {agree}/{len(got)} responded slugs carry a venue rate EQUAL to the modelled rate "
              f"({100.0 * agree / len(got):.1f}%); {dis} disagree")
        ftypes = collections.Counter(i.get("feeType") for i in got.values() if i.get("feeType"))
        print(f"  venue feeType      : {dict(ftypes)}")
        print(f"  re-price delta     : ${delta_fee:,.2f} on {len(seen_legs)} sampled leg(s) carrying "
              f"${booked_sampled_fee:,.2f} booked fee "
              f"({(100.0 * delta_fee / booked_sampled_fee) if booked_sampled_fee else 0.0:+.2f}%) if priced at "
              f"venue truth (MEASURED, nothing written)")
        for d in dis_rows[:10]:
            print(f"    DISAGREE {d['slug']} modelled {d['modelled_rate']} venue {d['venue_rate']} "
                  f"({d['feeType']}) legs {d['legs']} fee delta ${d['fee_delta']:+,.2f}")
    if errs:
        for s, e in errs[:5]:
            print(f"    FETCH-FAIL {s}: {e}")
    return {"requested": len(pick), "answered": len(got), "agree": agree, "disagree": dis,
            "delta_fee": round(delta_fee, 2), "errors": len(errs), "disagreements": dis_rows[:20]}


def selftest():
    """Fixture arms: the split must sum to the population and the basis detectors must fire."""
    vr = {"v-slug": 0.04, "m-slug": 0.05}
    rows = [
        {"botId": "BANKROLL_200", "marketId": "v-slug", "feeBasis": "venue", "feeRate": 0.04,
         "feeUsd": 0.40, "feeExitUsd": 0.0, "simulatedPositionSize": 10.0, "realizedPnl": 5.0, "entryPrice": 0.5},
        {"botId": "BANKROLL_200", "marketId": "m-slug", "feeBasis": "proxy", "feeRate": 0.05,
         "feeUsd": 0.50, "feeExitUsd": 0.10, "simulatedPositionSize": 10.0, "realizedPnl": -10.0, "entryPrice": 0.5},
        {"botId": "BANKROLL_200", "marketId": "u-slug", "feeBasis": "unfilled", "feeRate": 0.05,
         "feeUsd": 0.0, "feeExitUsd": 0.0, "simulatedPositionSize": 10.0, "realizedPnl": 0.0, "entryPrice": 0.5},
        {"botId": "BANKROLL_200", "marketId": "z-slug", "feeBasis": "venue", "feeRate": 0.0,
         "feeUsd": 0.0, "feeExitUsd": 0.0, "simulatedPositionSize": 10.0, "realizedPnl": 2.0, "entryPrice": 0.5},
        {"botId": "BANKROLL_200", "marketId": "n-slug", "feeBasis": None, "feeRate": None,
         "feeUsd": None, "feeExitUsd": None, "simulatedPositionSize": 10.0, "realizedPnl": 1.0, "entryPrice": 0.5},
    ]
    parts, unver = split(rows, vr)
    ok = True
    # arm 1: every leg lands in exactly one class
    if sum(len(v) for v in parts.values()) != len(rows):
        print("FAIL arm1: split does not cover the population"); ok = False
    # arm 2: a venue leg whose rate is NOT in the capture is flagged unverifiable, not silently observed
    if [r["marketId"] for r in unver] != ["z-slug"]:
        print("FAIL arm2: unverifiable venue leg not detected"); ok = False
    # arm 3: a modelled leg is NOT counted as observed
    if len(parts["proxy"]) != 1 or parts["proxy"][0]["marketId"] != "m-slug":
        print("FAIL arm3: modelled leg misclassified"); ok = False
    # arm 4: a null basis is its own class, never folded into model or observed
    if len(parts["null"]) != 1:
        print("FAIL arm4: null basis not isolated"); ok = False
    # arm 5: fee/net arithmetic
    a = agg(parts["proxy"])
    if a["fee"] != 0.6 or a["net"] != -10.6 or a["fee_pct_notional"] != 6.0:
        print("FAIL arm5: fee/net arithmetic", a); ok = False
    # arm 6: a venue leg IN the capture is observed even when the rate is 0.0 (zero_fee is a real published rate)
    if len(parts["venue"]) != 2:
        print("FAIL arm6: zero-rate venue leg dropped"); ok = False
    # arm 7: the venue-truth sample must detect a disagreeing rate and price the delta
    got = {"m-slug": {"rate": 0.03, "feeType": "x"}}
    by_slug = {"m-slug": [rows[1]]}
    dis = 0
    delta = 0.0
    for s, info in got.items():
        legs = by_slug[s]; vr_ = info["rate"]; mr = legs[0]["feeRate"]
        if abs(vr_ - mr) > 1e-9:
            dis += 1
            old = sum((r["simulatedPositionSize"]) * mr * (1 - r["entryPrice"]) for r in legs)
            new = sum((r["simulatedPositionSize"]) * vr_ * (1 - r["entryPrice"]) for r in legs)
            delta += new - old
    if dis != 1 or abs(delta - (-0.1)) > 1e-9:
        print("FAIL arm7: sample delta arithmetic", dis, delta); ok = False
    # arm 8: era bucketing
    if [era_of(v) for v in (None, 0, 48, 49, 68, 80, 81)] != ["no-era", "no-era", "<v49", "v49-67", "v68-80", "v68-80", "v81+"]:
        print("FAIL arm8: era bucket"); ok = False
    # arm 9: concentration guard — one huge leg must NOT read as a population edge
    big = [{"feeBasis": "proxy", "feeUsd": 0.0, "feeExitUsd": 0.0, "simulatedPositionSize": 10.0,
            "realizedPnl": 1000.0}] + [
        {"feeBasis": "proxy", "feeUsd": 0.0, "feeExitUsd": 0.0, "simulatedPositionSize": 10.0, "realizedPnl": -1.0}
        for _ in range(20)]
    a = agg(big)
    if a["net_ex_top10"] is None or a["net_ex_top10"] > 0:
        print("FAIL arm9: ex-top-10 guard", a); ok = False
    print("SELFTEST: PASS (9/9 arms)" if ok else "SELFTEST: FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--sched", default=SCHED)
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    if args.selftest:
        return selftest()

    venue_rates = load_sched(args.sched)
    con = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    cur = con.execute(BASE)
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    con.close()
    if not rows:
        print("NO POPULATION — 0 deduped settled legs; nothing to measure")
        return 1

    print("FEE EVIDENCE SPLIT — is the booked fee an OBSERVED venue rate or a MODELLED proxy?")
    print(f"basis: population = PaperTrade isDemo=0 closed+resolved, dedupe first leg per "
          f"(bot,wallet,market,outcome); level = one leg; clock = openedAt; db read-only (mode=ro)")
    print(f"committed venue capture: {len(venue_rates):,} slug(s) with a published feeSchedule.rate "
          f"({os.path.basename(args.sched)})")
    print(f"population: {len(rows):,} deduped settled legs, opened {fmt_ms(rows[0]['openedAt'])} .. "
          f"{fmt_ms(rows[-1]['openedAt'])} (UTC)")

    c200 = [r for r in rows if r["botId"] == "BANKROLL_200"]
    std = [r for r in rows if r["botId"] == "STANDARD"]
    summary = {}

    parts, unver = print_split("A. C-200 (BANKROLL_200) fee-evidence split", c200, venue_rates)
    a = {c: agg(v) for c, v in parts.items() if v}
    summary["c200"] = {"n": len(c200), "classes": a,
                       "unverifiable_venue_legs": len(unver)}

    # A2: the model-rate population is concentrated in one era -> print it, do not hide it
    print("\nA2. C-200 same split by rule-set era (era = DecisionJournal.ruleSetVersion of the leg)")
    era_tab = collections.defaultdict(lambda: collections.Counter())
    for r in c200:
        era_tab[era_of(r.get("rv"))][classify(r, venue_rates)] += 1
    eras = sorted(era_tab, key=lambda e: (e == "no-era", e))
    print(f"  {'era':<8} {'OBSERVED':>9} {'MODELLED':>9} {'unfilled':>9} {'null':>5} {'legs':>6}")
    for e in eras:
        cc = era_tab[e]
        tot = sum(cc.values())
        print(f"  {e:<8} {cc.get('venue', 0) + cc.get('venue-unverifiable', 0):>9,} {cc.get('proxy', 0):>9,} "
              f"{cc.get('unfilled', 0):>9,} {cc.get('null', 0):>5,} {tot:>6,}")

    parts_s, unver_s = print_split("B. STANDARD fee-evidence split (context)", std, venue_rates)
    summary["standard"] = {"n": len(std), "classes": {c: agg(v) for c, v in parts_s.items() if v},
                           "unverifiable_venue_legs": len(unver_s)}

    filled = [r for r in c200 if (r.get("fillStatus") or "") == "filled"]
    pf, _ = print_split("C. C-200 FILL-CONFIRMED only (fillStatus='filled')", filled, venue_rates)
    summary["c200_filled"] = {"n": len(filled), "classes": {c: agg(v) for c, v in pf.items() if v}}

    # D. basis integrity
    print("\nD. BASIS INTEGRITY")
    unver_all = unver + unver_s
    print(f"  venue-stamped legs not re-verifiable from the committed capture: {len(unver_all)} of "
          f"{sum(1 for r in rows if (r.get('feeBasis') or '') == 'venue'):,} venue legs "
          f"({len({r['marketId'] for r in unver_all})} distinct slugs); "
          f"fee on them ${sum(leg_fee(r) for r in unver_all):,.2f}; "
          f"rates {dict(collections.Counter(r.get('feeRate') for r in unver_all))}")
    upgradeable = [r for r in rows if (r.get("feeBasis") or "") == "proxy" and r.get("marketId") in venue_rates]
    print(f"  modelled legs a venue capture COULD upgrade today from the committed file: {len(upgradeable)} of "
          f"{sum(1 for r in rows if (r.get('feeBasis') or '') == 'proxy'):,} modelled legs")
    summary["unverifiable_venue"] = len(unver_all)
    summary["upgradeable_modelled"] = len(upgradeable)

    e_out = section_e(rows, venue_rates, args.sample)
    summary["sample"] = e_out

    if args.json:
        with open(args.json, "w") as fh:
            json.dump(summary, fh, indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
