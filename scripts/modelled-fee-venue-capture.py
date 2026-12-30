#!/usr/bin/env python3
"""modelled-fee-venue-capture — capture the VENUE fee schedule for every MODELLED (proxy-rate) slug.

READ-ONLY against the DB (prisma/dev.db mode=ro). Writes ONE append-only artifact,
data/modelled-fee-truth.jsonl, and NEVER data/fee-schedules.jsonl (the 2026-11-20 capture that the
training export reads as venue truth; a re-capture of that file would silently restamp ~4,389
(slug, rate) pairs at today's tiers — hazard recorded on card paper-ledger-fee-fidelity, 2026-12-28).
The output path is guarded: writing to a basename of fee-schedules.jsonl is refused.

WHY (card paper-ledger-fee-fidelity, open line 2026-12-27: "the venue-rate capture for the 718
modelled slugs (capture-fee-schedules.ts has no C-200 slug mode)"):
  A paper leg's fee stamp carries its evidence class in PaperTrade.feeBasis.
    'venue' -> rate published by the venue (data/fee-schedules.jsonl)   = OBSERVED
    'proxy' -> rate from the slug-keyword proxy in price-edge.ts        = MODELLED
    'unfilled' -> no fill, no fee
  The modelled legs are the ones whose fee number is a guess. This instrument asks the venue for
  its published feeSchedule for every modelled slug (keyless gamma, /markets/slug/<slug>), stores
  the answer with a fetchedAt clock, and prints agreement, direction and the fee delta at venue
  truth on the settled book — MEASURED, nothing restamped, no rule/size/gate/threshold touched.

BASIS printed with every number
  population : PaperTrade isDemo=0, feeBasis='proxy'; for PnL/delta the deduped settled book
               (status in closed,resolved), dedupe = first leg per (bot,wallet,market,outcome)
  level      : one deduped leg (slug-level agreement also printed)
  clock      : openedAt for legs; fetchedAt for venue reads (UTC)
  fee law    : fee = cost * rate * (1 - entryPrice)  (src/lib/fee.ts)
  ERA CAVEAT : gamma publishes the CURRENT schedule; the 2026-11-20T23:59Z cut is printed beside
               every delta because a pre-cut leg's stamp may belong to an earlier era (rec-03400ce513b2)

USAGE
  python3 scripts/modelled-fee-venue-capture.py [--selftest] [--report-only] [--refetch-errors]
                                                 [--workers 4] [--artifact path] [--json out.json]
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import datetime as dt
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DB = os.path.join(ROOT, "prisma", "dev.db")
ARTIFACT = os.path.join(ROOT, "data", "modelled-fee-truth.jsonl")
FORBIDDEN_BASENAME = "fee-schedules.jsonl"
CUT_MS = int(dt.datetime(2026, 11, 20, 23, 59, tzinfo=dt.timezone.utc).timestamp() * 1000)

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
SELECT * FROM dedup WHERE rn=1
"""


def utc(ms):
    if not ms:
        return "?"
    return dt.datetime.utcfromtimestamp(ms / 1000.0).strftime("%Y-%m-%d %H:%M")


def guard_artifact(path):
    if os.path.basename(os.path.abspath(path)) == FORBIDDEN_BASENAME:
        raise SystemExit(
            f"REFUSED: {path} is the training export's venue-truth capture; a re-capture of it "
            "would restamp historical (slug, rate) pairs at today's tiers. Use a separate file.")
    return path


def load_db(db=DB):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cur = con.execute(BASE)
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    con.close()
    return rows


def modelled_slugs(rows):
    """Every slug with at least one MODELLED leg (any status, any bot)."""
    out = {}
    for r in rows:
        if (r.get("feeBasis") or "") == "proxy":
            out.setdefault(r["marketId"], set()).add(r.get("feeRate"))
    return out


def load_artifact(path):
    """slug -> row (last write wins). Records 404/error responses too, so a resume is idempotent."""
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
            if o.get("slug"):
                out[o["slug"]] = o
    return out


def fetch_one(slug, url_tmpl="https://gamma-api.polymarket.com/markets/slug/{slug}",
              retries=3, timeout=20):
    """Return one artifact row. A 404 is recorded as status 404 with venueRate None — an ABSENT
    market is never read as a zero rate."""
    url = url_tmpl.format(slug=urllib.parse.quote(slug, safe=""))
    err = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            raw = urllib.request.urlopen(req, timeout=timeout).read()
            d = json.loads(raw)
            sched = d.get("feeSchedule") or {}
            return {"slug": slug, "httpStatus": 200, "venueRate": sched.get("rate"),
                    "feeType": d.get("feeType"), "takerOnly": sched.get("takerOnly"),
                    "rebateRate": sched.get("rebateRate"), "exponent": sched.get("exponent"),
                    "closed": d.get("closed"), "fetchedAt": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {"slug": slug, "httpStatus": 404, "venueRate": None,
                        "fetchedAt": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}
            err = f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            err = str(e)[:120]
        if attempt < retries:
            time.sleep(1.0 + attempt * 2)
    return {"slug": slug, "httpStatus": 0, "venueRate": None, "error": err,
            "fetchedAt": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}


def capture(slugs, path, workers=4, refetch_errors=False):
    have = load_artifact(path)
    todo = []
    for s in sorted(slugs):
        prior = have.get(s)
        if prior and prior.get("httpStatus") == 200 and prior.get("venueRate") is not None:
            continue
        if prior and prior.get("httpStatus") == 404 and not refetch_errors:
            continue
        if prior and prior.get("httpStatus") == 0 and not refetch_errors:
            continue
        todo.append(s)
    print(f"capture: {len(slugs)} modelled slug(s); {len(slugs) - len(todo)} already recorded; "
          f"{len(todo)} to fetch (workers {workers})")
    if not todo:
        return 0, 0
    ok = fail = 0
    with open(path, "a") as fh, cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fetch_one, s): s for s in todo}
        for i, fut in enumerate(cf.as_completed(futs), 1):
            row = fut.result()
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            if row.get("httpStatus") == 200:
                ok += 1
            else:
                fail += 1
            if i % 100 == 0:
                print(f"  ... {i}/{len(todo)} fetched ({ok} ok, {fail} miss)")
    return ok, fail


def fee_at(rate, cost, price):
    return (cost or 0.0) * (rate or 0.0) * (1.0 - (price or 0.0))


def leg_delta(leg, venue_rate):
    """fee delta (venue_truth - booked) for one leg. Booked fee is the stamped feeUsd+feeExitUsd
    when present, else the fee law at the stamped rate."""
    booked = (leg.get("feeUsd") or 0.0) + (leg.get("feeExitUsd") or 0.0)
    if booked == 0.0 and (leg.get("feeUsd") is None and leg.get("feeExitUsd") is None):
        booked = fee_at(leg.get("feeRate"), leg.get("simulatedPositionSize"), leg.get("entryPrice"))
    new = fee_at(venue_rate, leg.get("simulatedPositionSize"), leg.get("entryPrice"))
    return new - booked


def concentration(deltas):
    """Guard against one slug/leg carrying the number (repo convention)."""
    if not deltas:
        return {"median": None, "ex_top10": None, "top10_share": None}
    s = sorted(deltas)
    med = s[len(s) // 2]
    ex10 = sum(s[:-10]) if len(s) > 10 else None
    abs_total = sum(abs(x) for x in deltas)
    top10 = sum(sorted((abs(x) for x in deltas), reverse=True)[:10])
    return {"median": round(med, 4), "ex_top10": None if ex10 is None else round(ex10, 2),
            "top10_share": round(100.0 * top10 / abs_total, 1) if abs_total else None}


def report(rows, art, title="MODELLED FEE vs VENUE TRUTH"):
    """Print the agreed/disagreed/delta read. Pure function of rows + artifact rows, so the
    selftest can drive it with fixtures."""
    modelled = [r for r in rows if (r.get("feeBasis") or "") == "proxy"]
    settled = [r for r in modelled if r.get("status") in ("closed", "resolved")]
    by_slug = collections.defaultdict(list)
    for r in settled:
        by_slug[r["marketId"]].append(r)

    slugs = {s for s in by_slug if (s or "").strip()}
    blank = [r for r in settled if not (r.get("marketId") or "").strip()]
    answered = {s: a for s, a in art.items()
                if s in slugs and a.get("httpStatus") == 200 and a.get("venueRate") is not None}
    no_rate = [s for s in slugs if s in art and art[s].get("httpStatus") == 200
               and art[s].get("venueRate") is None]
    missing_404 = [s for s in slugs if s in art and art[s].get("httpStatus") == 404]
    errored = [s for s in slugs if s in art and art[s].get("httpStatus") == 0]
    unqueried = [s for s in slugs if s not in art]

    agree = dis = 0
    rate_moves = collections.Counter()
    legs_agree = legs_dis = 0
    deltas = []
    slug_delta = collections.defaultdict(float)
    era_delta = collections.defaultdict(float)
    era_legs = collections.Counter()
    move_era = collections.Counter()
    move_era_delta = collections.defaultdict(float)
    dis_rows = []
    booked_modelled = 0.0
    for s, legs in by_slug.items():
        mr = legs[0].get("feeRate")
        a = answered.get(s)
        for lg in legs:
            booked_modelled += (lg.get("feeUsd") or 0.0) + (lg.get("feeExitUsd") or 0.0)
        if a is None:
            continue
        vr = a.get("venueRate")
        if abs((vr or 0.0) - (mr or 0.0)) < 1e-9:
            agree += 1
            legs_agree += len(legs)
        else:
            dis += 1
            legs_dis += len(legs)
            rate_moves[(mr, vr)] += 1
            d_sum = 0.0
            for lg in legs:
                d = leg_delta(lg, vr)
                deltas.append(d)
                d_sum += d
                era = "pre-2026-11-20" if (lg.get("openedAt") or 0) < CUT_MS else "post-2026-11-20"
                era_delta[era] += d
                era_legs[era] += 1
                move_era[(mr, vr, era)] += 1
                move_era_delta[(mr, vr, era)] += d
            slug_delta[s] += d_sum
            dis_rows.append({"slug": s, "modelled_rate": mr, "venue_rate": vr,
                             "feeType": a.get("feeType"), "legs": len(legs),
                             "fee_delta": round(d_sum, 2)})

    n_answered = len(answered)
    total_delta = sum(deltas)
    print(f"\n{title}")
    print(f"  basis: population = C-200+STANDARD PaperTrade isDemo=0, settled (closed/resolved), deduped "
          f"first leg per (bot,wallet,market,outcome), feeBasis='proxy'; level = one leg "
          f"(slug-level agreement beside it); clock = openedAt for legs, fetchedAt for venue reads; "
          f"fee law fee = cost * rate * (1 - p); read {dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')}")
    print(f"  modelled book      : {len(settled):,} settled legs on {len(slugs):,} slug(s); "
          f"booked fee ${booked_modelled:,.2f}"
          + (f"; ATTN {len(blank)} leg(s) have an EMPTY marketId and can never be joined to a venue "
             f"schedule (fee ${sum((r.get('feeUsd') or 0.0) + (r.get('feeExitUsd') or 0.0) for r in blank):,.2f})"
             if blank else ""))
    print(f"  venue answers      : {n_answered:,} slug(s) answered WITH a published rate; "
          f"{len(no_rate)} answered 200 with NO feeSchedule (unknown, NOT zero); "
          f"404 {len(missing_404)} (market gone, NOT a zero rate); fetch-error {len(errored)}; "
          f"not yet queried {len(unqueried)}  [sums to {n_answered + len(no_rate) + len(missing_404) + len(errored) + len(unqueried)} of {len(slugs)} settled modelled slugs]")
    if not n_answered:
        print("  NO VENUE ANSWERS on the settled modelled slugs -> nothing measured")
        return {"answered": 0}
    print(f"  slug agreement     : {agree}/{n_answered} = {100.0 * agree / n_answered:.1f}% of answered slugs carry a venue "
          f"rate EQUAL to the stamped modelled rate; {dis} disagree "
          f"(legs: {legs_agree:,} equal / {legs_dis:,} disagree)")
    if rate_moves:
        moves = ", ".join(f"{a}->{b} x{n}" for (a, b), n in rate_moves.most_common(8))
        print(f"  rate moves (stamped->venue): {moves}")
    print(f"  fee delta at venue truth : ${total_delta:+,.2f} on {len(deltas):,} disagreeing leg(s) "
          f"({(100.0 * total_delta / booked_modelled) if booked_modelled else 0.0:+.2f}% of the "
          f"${booked_modelled:,.2f} booked modelled fee); "
          f"median leg ${concentration(deltas)['median']}, ex-top-10 ${concentration(deltas)['ex_top10']}, "
          f"top-10 legs carry {concentration(deltas)['top10_share']}% of |delta|")
    if era_delta:
        parts = ", ".join(f"{k}: ${v:+,.2f} on {era_legs[k]} leg(s)" for k, v in sorted(era_delta.items()))
        print(f"  by era (cut 2026-11-20T23:59Z) : {parts}  [gamma publishes TODAY's schedule; a pre-cut "
              f"leg's stamp may belong to an earlier era]")
        print("  disagreement by (stamped->venue, era):")
        for (mr_, vr_, era_), n_ in sorted(move_era.items(), key=lambda kv: -abs(move_era_delta[kv[0]])):
            print(f"    {mr_}->{vr_} {era_:<15} legs {n_:>3}  fee delta ${move_era_delta[(mr_, vr_, era_)]:+,.2f}")
    if slug_delta:
        top = sorted(slug_delta.items(), key=lambda kv: abs(kv[1]), reverse=True)[:5]
        print("  largest slug deltas : " + ", ".join(f"{s} ${d:+,.2f}" for s, d in top))
    for d in sorted(dis_rows, key=lambda x: abs(x["fee_delta"]), reverse=True)[:10]:
        print(f"    DISAGREE {d['slug'][:64]} stamped {d['modelled_rate']} venue {d['venue_rate']} "
              f"({d['feeType']}) legs {d['legs']} delta ${d['fee_delta']:+,.2f}")
    print("  NOTHING APPLIED: no ledger row, rule, size, gate or training-export input touched")
    return {"answered": n_answered, "agree_slugs": agree, "disagree_slugs": dis,
            "agree_legs": legs_agree, "disagree_legs": legs_dis,
            "delta_fee": round(total_delta, 2), "booked_fee": round(booked_modelled, 2),
            "concentration": concentration(deltas),
            "era": {k: round(v, 2) for k, v in era_delta.items()}}


def selftest():
    ok = True

    def chk(name, cond, detail=""):
        nonlocal ok
        if not cond:
            print(f"FAIL {name} {detail}")
            ok = False

    def leg(slug, mr, cost, price, opened, bot="BANKROLL_200"):
        fee = fee_at(mr, cost, price)
        return {"botId": bot, "marketId": slug, "feeBasis": "proxy", "feeRate": mr,
                "feeUsd": round(fee, 6), "feeExitUsd": 0.0, "simulatedPositionSize": cost,
                "entryPrice": price, "openedAt": opened, "status": "resolved", "realizedPnl": 0.0}

    art = {"eq-slug": {"httpStatus": 200, "venueRate": 0.05, "feeType": "sports_fees_v3"},
           "z-slug": {"httpStatus": 200, "venueRate": 0.0, "feeType": "zero_fees"},
           "lo-slug": {"httpStatus": 200, "venueRate": 0.01, "feeType": "culture_fees"},
           "gone-slug": {"httpStatus": 404, "venueRate": None},
           "nr-slug": {"httpStatus": 200, "venueRate": None}}
    rows = [
        leg("eq-slug", 0.05, 10.0, 0.5, CUT_MS + 1000),
        leg("z-slug", 0.05, 100.0, 0.5, CUT_MS - 1000),
        leg("lo-slug", 0.05, 10.0, 0.5, CUT_MS + 1000),
        leg("gone-slug", 0.05, 10.0, 0.5, CUT_MS + 1000),
        leg("unqueried-slug", 0.05, 10.0, 0.5, CUT_MS + 1000),
        leg("nr-slug", 0.05, 10.0, 0.5, CUT_MS + 1000),
        leg("", 0.05, 10.0, 0.5, CUT_MS + 1000),
    ]
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        out = report(rows, art)
    chk("arm1 agreement", out.get("agree_slugs") == 1 and out.get("disagree_slugs") == 2, out)
    z_delta = leg_delta(rows[1], 0.0)
    chk("arm2 zero-fee delta", abs(z_delta - (-2.5)) < 1e-6, z_delta)
    chk("arm3 404 excluded", out.get("answered") == 3, out.get("answered"))
    chk("arm4 denominator", out.get("agree_slugs", 0) + out.get("disagree_slugs", 0) == 3, out)
    chk("arm5 delta arithmetic", abs(leg_delta(rows[2], 0.01) - (-0.2)) < 1e-6, leg_delta(rows[2], 0.01))
    c = concentration([100.0] + [-1.0] * 20)
    chk("arm6 concentration", c["ex_top10"] is not None and c["ex_top10"] < 0 and c["top10_share"] > 80, c)
    chk("arm7 era split", out.get("era", {}).get("pre-2026-11-20") == -2.5, out.get("era"))
    try:
        guard_artifact("/tmp/fee-schedules.jsonl")
        chk("arm8 path guard", False, "not refused")
    except SystemExit:
        pass
    chk("arm9 path guard allows another name", guard_artifact("/tmp/modelled-fee-truth.jsonl").endswith("modelled-fee-truth.jsonl"))
    chk("arm10 unqueried isolated", out.get("answered") == 3 and "unqueried-slug" not in art, out)
    # arm 11: a 200-with-NO-feeSchedule slug and a BLANK-slug leg are both excluded from agreement
    chk("arm11 no-rate + blank slug excluded", out.get("answered") == 3 and out.get("agree_slugs") == 1,
        out)
    print("SELFTEST: PASS (11/11 arms)" if ok else "SELFTEST: FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--artifact", default=ARTIFACT)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--refetch-errors", action="store_true")
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    path = guard_artifact(args.artifact)
    rows = load_db(args.db)
    slugs = modelled_slugs(rows)
    if not slugs:
        print("NO POPULATION — 0 modelled legs; nothing to capture")
        return 1
    if not args.report_only:
        ok, fail = capture(slugs, path, workers=args.workers, refetch_errors=args.refetch_errors)
        print(f"capture done: {ok} answered, {fail} not answered -> {path}")
    art = load_artifact(path)
    out = report(rows, art)
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(out, fh, indent=1)
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
