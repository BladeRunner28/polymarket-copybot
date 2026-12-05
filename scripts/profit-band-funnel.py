#!/usr/bin/env python3
"""
WHERE IS THE FUNNEL POINTING, AND WHAT DOES THE FEE DO TO IT?

WHY THIS FILE EXISTS
  The 2026-12-04 review closed the in-book tuning surface: at a $25 clip the C-200
  book is worth ~$0/day and perfect foresight on the last 30d of flow is 45.6% of
  rung 1. The remaining question is not "which rule" but "which flow". Two things
  had never been printed together:

  1. THE FUNNEL IS INVERTED AGAINST THE SIGN. ObservedTrade holds every trade of
     ~900 wallets. We dispatched ~35k decisions in 30d and booked 934-odd legs.
     The bands we copy are the bands whose certain-fill EV is negative; the band
     whose certain-fill EV is positive (0.80-1.01) is 1.9% of our copies and 28%
     of everything we observe. Nobody has printed the ratio.

  2. THE FEE IS UNBOOKED AND BIGGER THAN THE EDGE. fee/notional = rate x (1-p),
     so the fee is a BAND TAX: ~4.9% of notional at p=0.10 and ~0.4% at p=0.90.
     Published ROIs are gross. If the tax is larger than the measured edge, every
     allocation decision since October was made on the wrong sign.

BASES (travel with every figure)
  cost  = PaperTrade.simulatedPositionSize -- DOLLARS AT RISK, never x entryPrice.
  pnl   = realizedPnl, status IN ('closed','resolved'), isDemo=0.
  dedupe= first leg per (botId, walletAddress, marketId, outcome) by openedAt.
  fee   = the committed law (src/lib/fee.ts): C*rate*p*(1-p) -> rate*(1-p) of
          notional. rate 0.05 default (politics/finance 0.04, crypto 0.07);
          both ends printed as a sensitivity. Only the ENTRY fee is charged here;
          a hold-to-resolution leg pays no exit fee.
  CI    = market-clustered bootstrap (resample MARKETS, 2000 draws, seed fixed).

THE ORDER FLOW SECTION READS ONLY ObservedTrade/DecisionJournal -- no price model,
no fill model: it is a census, and a census cannot be wrong about a ratio.

USAGE
    python3 scripts/profit-band-funnel.py             # full read (read-only)
    python3 scripts/profit-band-funnel.py --selftest  # arithmetic fixtures
    python3 scripts/profit-band-funnel.py --json
"""
import json
import random
import sqlite3
import sys

DB = "prisma/dev.db"
BANDS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)]
RUNG1_DAY = 250.0
FEE_RATE = 0.05
FEE_RATE_LO = 0.04
FEE_RATE_HI = 0.07
SEED = 20261205
DAYS = 30
SETTLE = 0   # markets fetched per band in S5; set with --settle N
SETTLE_DAYS = 150   # S5's own lookback: a market must be able to have RESOLVED
SETTLE_CACHE_MAX = 2021  # hard cap on the settlement cache: the sample is FROZEN here, so
                         # every re-run reproduces the committed table instead of drifting


def band_of(px):
    for lo, hi in BANDS:
        if lo <= px < hi:
            return f"{lo:.1f}-{min(hi, 1.0):.1f}"
    return "0.8-1.0"


def roi(pnl, cost):
    return pnl / cost if cost else 0.0


def clustered_ci(rows, draws=2000, seed=SEED):
    """rows = [(marketId, cost, pnl)] -> CI on pooled ROI, resampling MARKETS."""
    if not rows:
        return (0.0, 0.0)
    rnd = random.Random(seed)
    n = len(rows)
    out = []
    for _ in range(draws):
        c = p = 0.0
        for _ in range(n):
            _, cc, pp = rows[rnd.randrange(n)]
            c += cc
            p += pp
        out.append(p / c if c else 0.0)
    out.sort()
    return (out[int(0.025 * draws)], out[int(0.975 * draws) - 1])


def fee_of(cost, px, rate=FEE_RATE):
    """Entry taker fee in dollars for `cost` dollars at risk at price px."""
    return cost * rate * (1.0 - px)


def connect():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


# ---------------------------------------------------------------- sections
def s1(con, out):
    print("S1  THE FUNNEL — what we observe vs what we copy, by price band (30d)")
    obs = {}
    q = f"""
      select case when walletEntryPrice<0.20 then '0.0-0.2'
                  when walletEntryPrice<0.40 then '0.2-0.4'
                  when walletEntryPrice<0.60 then '0.4-0.6'
                  when walletEntryPrice<0.80 then '0.6-0.8'
                  else '0.8-1.0' end b,
             count(*) n, count(distinct walletAddress) w, sum(size) nt
      from ObservedTrade
      where timestamp >= (strftime('%s','now')-{DAYS}*86400)*1000
      group by 1
    """
    for r in con.execute(q):
        obs[r["b"]] = dict(r)
    dec = {}
    q2 = f"""
      select case when o.walletEntryPrice<0.20 then '0.0-0.2'
                  when o.walletEntryPrice<0.40 then '0.2-0.4'
                  when o.walletEntryPrice<0.60 then '0.4-0.6'
                  when o.walletEntryPrice<0.80 then '0.6-0.8'
                  else '0.8-1.0' end b,
             sum(case when d.decision='paper_copy' then 1 else 0 end) copies,
             sum(case when d.decision='skip' then 1 else 0 end) skips,
             sum(case when d.decision='watchlist' then 1 else 0 end) watch
      from ObservedTrade o join DecisionJournal d on d.observedTradeId=o.id
      where o.timestamp >= (strftime('%s','now')-{DAYS}*86400)*1000
      group by 1
    """
    for r in con.execute(q2):
        dec[r["b"]] = dict(r)
    print(f"    {'band':<9}{'observed':>10}{'wallets':>9}{'copies':>8}{'skips':>9}"
          f"{'copy/10k':>10}{'copy share':>12}")
    tc = sum(v["copies"] or 0 for v in dec.values())
    for lo, hi in BANDS:
        b = band_of(lo + 1e-9)
        o = obs.get(b, {})
        d = dec.get(b, {})
        n = o.get("n") or 0
        c = d.get("copies") or 0
        print(f"    {b:<9}{n:>10,}{o.get('w') or 0:>9,}{c:>8,}{d.get('skips') or 0:>9,}"
              f"{(10000.0*c/n if n else 0):>10.2f}{(100.0*c/tc if tc else 0):>11.1f}%")
        out.setdefault("s1", []).append(dict(band=b, observed=n, wallets=o.get("w") or 0,
                                             copies=c, skips=d.get("skips") or 0,
                                             watch=d.get("watch") or 0))
    tot_o = sum(v.get("n") or 0 for v in obs.values())
    out["s1_total"] = dict(observed=tot_o, copies=tc,
                           copy_per_10k=round(10000.0 * tc / tot_o, 3) if tot_o else None)
    print(f"    TOTAL     {tot_o:>10,}{'':>9}{tc:>8,}{'':>9}"
          f"{(10000.0*tc/tot_o if tot_o else 0):>10.2f}")

    # why the favourite band is refused, when it IS scored
    import re
    pat = {"near-certainty ceiling": re.compile(r"near certainty"),
           "confidence<min": re.compile(r"confidence [\d.]+ < min"),
           "min-TTR": re.compile(r"resolves in .* < min"),
           "liquidity": re.compile(r"liquid"),
           "adverse drift": re.compile(r"price drifted"),
           "spread": re.compile(r"spread [\d.]+ >")}
    rows = [dict(r) for r in con.execute(f"""
        select o.walletEntryPrice p, o.walletAddress w, o.marketId m, d.risksJson rj
        from ObservedTrade o join DecisionJournal d on d.observedTradeId=o.id
        where o.timestamp >= (strftime('%s','now')-{DAYS}*86400)*1000
          and o.walletEntryPrice >= 0.80 and d.decision='skip'
    """)]
    hits = {k: 0 for k in pat}
    drift_only = 0
    drift_vals = []
    for r in rows:
        try:
            risks = json.loads(r["rj"] or "[]")
        except Exception:
            risks = []
        s = " | ".join(str(x) for x in risks)
        fired = sorted(k for k, v in pat.items() if v.search(s))
        for k in fired:
            hits[k] += 1
        if fired == ["adverse drift"]:
            drift_only += 1
        for x in risks:
            if isinstance(x, str) and x.startswith("price drifted"):
                try:
                    drift_vals.append(float(x.split()[2]))
                except Exception:
                    pass
    drift_vals.sort()
    print(f"\n    favourite (>=0.80) refusals in {DAYS}d: {len(rows):,} from "
          f"{len({r['w'] for r in rows})} wallets over {len({r['m'] for r in rows}):,} markets")
    for k, v in sorted(hits.items(), key=lambda kv: -kv[1]):
        print(f"      {k:<24}{v:>7,}  {100.0*v/len(rows) if rows else 0:>5.1f}%")
    if drift_vals:
        print(f"      drift magnitude (n={len(drift_vals):,}): median "
              f"{drift_vals[len(drift_vals)//2]:.3f} p90 {drift_vals[int(.9*len(drift_vals))]:.3f}"
              f"   | drift-ONLY refusals: {drift_only:,} ({drift_only/DAYS:.1f}/day)")
    out["s1_fav_refusals"] = dict(n=len(rows), wallets=len({r["w"] for r in rows}),
                                  markets=len({r["m"] for r in rows}), reasons=hits,
                                  drift_only=drift_only)


def s2(con, out):
    print("\nS2  FILL-HONEST LEDGER — booked vs the class a fill was adjudicated on")
    print(f"    {'lane':<12}{'window':<7}{'legs':>6}{'cost':>11}{'pnl':>10}{'roi%':>8}"
          f"{'filled_n':>9}{'filled_pnl':>11}{'filled_roi%':>12}")
    for bot in ("BANKROLL_200", "STANDARD"):
        for days, lab in ((DAYS, f"{DAYS}d"), (None, "life")):
            sql = """
              select t.* from PaperTrade t
              join (select botId, walletAddress, marketId, outcome, min(openedAt) mop
                    from PaperTrade where isDemo=0 and status in ('closed','resolved')
                     and botId=? group by 1,2,3,4) f
                on t.botId=f.botId and t.walletAddress=f.walletAddress
               and t.marketId=f.marketId and t.outcome=f.outcome and t.openedAt=f.mop
              where t.isDemo=0 and t.status in ('closed','resolved') and t.botId=?
            """
            args: list = [bot, bot]
            if days:
                sql += " and t.openedAt >= (strftime('%s','now') - ?*86400)*1000"
                args.append(days)
            rows = [dict(r) for r in con.execute(sql, args)]
            for r in rows:
                r["cost"] = r["simulatedPositionSize"] or 0.0
                r["pnl"] = r["realizedPnl"] or 0.0
            c = sum(r["cost"] for r in rows)
            p = sum(r["pnl"] for r in rows)
            fl = [r for r in rows if r["fillStatus"] == "filled"]
            fc = sum(r["cost"] for r in fl)
            fp = sum(r["pnl"] for r in fl)
            print(f"    {bot:<12}{lab:<7}{len(rows):>6}{c:>11.2f}{p:>10.2f}{100*roi(p,c):>8.2f}"
                  f"{len(fl):>9}{fp:>11.2f}{(100*roi(fp,fc) if fc else 0):>12.2f}")
            out.setdefault("s2", []).append(dict(lane=bot, window=lab, legs=len(rows),
                                                 cost=round(c, 2), pnl=round(p, 2),
                                                 roi_pct=round(100 * roi(p, c), 2),
                                                 filled_legs=len(fl), filled_cost=round(fc, 2),
                                                 filled_pnl=round(fp, 2),
                                                 filled_roi_pct=round(100 * roi(fp, fc), 2)))
    print("    read: on C-200 the only adjudicated class is the losing one, and since")
    print("          2026-11-13 every settled row carries a verdict (unfilled books $0.00),")
    print("          so the recent record cannot be excused as 'phantom winners'.")


def s3(con, out):
    print("\nS3  THE FEE — a band tax nobody books (30d deduped book, both lanes)")
    print(f"    rate {FEE_RATE:.2f} of notional x (1-p); sensitivity: "
          f"{FEE_RATE_LO:.2f} / {FEE_RATE_HI:.2f} printed at the bottom")
    print(f"    {'band':<9}{'legs':>6}{'cost':>10}{'pnl':>10}{'gross%':>8}"
          f"{'fee$':>9}{'fee%':>7}{'net%':>8}{'net$':>9}")
    agg = {}
    for bot in ("BANKROLL_200", "STANDARD"):
        sql = """
          select t.marketId, t.entryPrice, t.simulatedPositionSize cost,
                 coalesce(t.realizedPnl,0) pnl from PaperTrade t
          join (select botId, walletAddress, marketId, outcome, min(openedAt) mop
                from PaperTrade where isDemo=0 and status in ('closed','resolved')
                 and botId=? group by 1,2,3,4) f
            on t.botId=f.botId and t.walletAddress=f.walletAddress
           and t.marketId=f.marketId and t.outcome=f.outcome and t.openedAt=f.mop
          where t.isDemo=0 and t.status in ('closed','resolved') and t.botId=?
            and t.openedAt >= (strftime('%s','now') - ?*86400)*1000
        """
        for r in con.execute(sql, [bot, bot, DAYS]):
            a = agg.setdefault(band_of(r["entryPrice"]), [0, 0.0, 0.0, 0.0])
            a[0] += 1
            a[1] += r["cost"] or 0.0
            a[2] += r["pnl"] or 0.0
            a[3] += fee_of(r["cost"] or 0.0, r["entryPrice"])
    tot = [0, 0.0, 0.0, 0.0]
    for b in sorted(agg):
        n, c, p, f = agg[b]
        tot = [tot[0] + n, tot[1] + c, tot[2] + p, tot[3] + f]
        print(f"    {b:<9}{n:>6}{c:>10.2f}{p:>10.2f}{100*roi(p,c):>8.2f}"
              f"{f:>9.2f}{100*f/c if c else 0:>7.2f}{100*roi(p-f,c):>8.2f}{p-f:>9.2f}")
        out.setdefault("s3", []).append(dict(band=b, legs=n, cost=round(c, 2), pnl=round(p, 2),
                                             gross_roi_pct=round(100 * roi(p, c), 2),
                                             fee=round(f, 2), fee_pct=round(100 * f / c, 2),
                                             net_pnl=round(p - f, 2),
                                             net_roi_pct=round(100 * roi(p - f, c), 2)))
    n, c, p, f = tot
    print(f"    {'TOTAL':<9}{n:>6}{c:>10.2f}{p:>10.2f}{100*roi(p,c):>8.2f}"
          f"{f:>9.2f}{100*f/c if c else 0:>7.2f}{100*roi(p-f,c):>8.2f}{p-f:>9.2f}")
    print(f"    fee bill ${f:.2f} / {DAYS}d = ${f/DAYS:.2f}/day; "
          f"at rate {FEE_RATE_LO:.2f} ${f*FEE_RATE_LO/FEE_RATE:.2f}, "
          f"at rate {FEE_RATE_HI:.2f} ${f*FEE_RATE_HI/FEE_RATE:.2f}")
    out["s3_total"] = dict(legs=n, cost=round(c, 2), pnl=round(p, 2), fee=round(f, 2),
                           net_pnl=round(p - f, 2), fee_per_day=round(f / DAYS, 2))
    print("    band tax: fee/notional = rate x (1-p), so the cheap bands pay ~10x the")
    print("    rate the favourite band pays for the same dollar at risk.")


def s4(con, out):
    print("\nS4  LEARNING RATE — can this book ever resolve a band question?")
    print("    half-width of the market-clustered 95% CI at the CURRENT n, and the n")
    print("    needed to reach +/-5pp (width scales ~ 1/sqrt(n))")
    sql = """
      select t.marketId, t.entryPrice, t.simulatedPositionSize cost,
             coalesce(t.realizedPnl,0) pnl from PaperTrade t
      join (select botId, walletAddress, marketId, outcome, min(openedAt) mop
            from PaperTrade where isDemo=0 and status in ('closed','resolved')
            group by 1,2,3,4) f
        on t.botId=f.botId and t.walletAddress=f.walletAddress
       and t.marketId=f.marketId and t.outcome=f.outcome and t.openedAt=f.mop
      where t.isDemo=0 and t.status in ('closed','resolved')
        and t.openedAt >= (strftime('%s','now') - 90*86400)*1000
    """
    by = {}
    for r in con.execute(sql):
        by.setdefault(band_of(r["entryPrice"]), []).append(
            (r["marketId"], r["cost"] or 0.0, r["pnl"] or 0.0))
    print(f"    {'band':<9}{'legs/90d':>9}{'per day':>8}{'CI half-width':>15}{'n for +-5pp':>13}")
    for b in sorted(by):
        rows = by[b]
        lo, hi = clustered_ci(rows)
        hw = 100 * (hi - lo) / 2
        n_need = int(len(rows) * (hw / 5.0) ** 2) if hw > 0 else 0
        print(f"    {b:<9}{len(rows):>9}{len(rows)/90.0:>8.1f}{hw:>14.1f}pp{n_need:>13,}")
        out.setdefault("s4", []).append(dict(band=b, legs=len(rows), per_day=round(len(rows)/90.0, 1),
                                             ci_half_width_pp=round(hw, 1), n_for_5pp=n_need))
    print("    read: at ~24 settled legs/day the book needs months per band to answer a")
    print("    question the observation pool already contains, unpriced.")


def s5(con, out):
    """Settle a SAMPLE of observed wallet trades against venue truth (CLOB).

    This is the only way to price the 99.99% of observed flow we never copy: it
    asks "if we had taken this wallet's trade at the price we detected it, and
    held to settlement, what would it have paid?" -- gross and net of the fee.
    Every market is fetched once and cached in data/observed-settle-sample.jsonl,
    which is committed, so a re-run reproduces the table without the network.
    """
    import os
    import urllib.request
    cache_path = "data/observed-settle-sample.jsonl"
    cache = {}
    if os.path.exists(cache_path):
        for line in open(cache_path):
            try:
                r = json.loads(line)
                cache[r["conditionId"]] = r
            except Exception:
                pass
    want = SETTLE
    q = f"""
      select conditionId, marketId, walletAddress, outcome, side,
             walletEntryPrice wp, detectedPrice dp, min(timestamp) ts
      from ObservedTrade
      where timestamp >= (strftime('%s','now')-{SETTLE_DAYS}*86400)*1000
        and upper(side)='BUY' and detectedPrice is not null
      group by conditionId, marketId, walletAddress, outcome
    """
    trades = [dict(r) for r in con.execute(q)]
    byband = {}
    for t in trades:
        px = t["dp"] if t["dp"] is not None else t["wp"]
        if px is None:
            continue
        t["p"] = px
        byband.setdefault(band_of(px), []).append(t)

    need = []
    if len(cache) < SETTLE_CACHE_MAX:
        for b, rs in byband.items():
            have = {r["conditionId"] for r in rs if r["conditionId"] in cache}
            budget = max(0, min(want - len(have), SETTLE_CACHE_MAX - len(cache) - len(need)))
            seen = []
            for r in sorted(rs, key=lambda x: x["ts"]):
                cid = r["conditionId"]
                if cid in cache:
                    continue
                if cid not in seen:
                    seen.append(cid)
                if len(seen) >= budget:
                    break
            need += seen

    added = 0
    for i, cid in enumerate(need):
        if not cid or not cid.startswith("0x"):
            continue
        try:
            req = urllib.request.Request(f"https://clob.polymarket.com/markets/{cid}",
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as fh:
                d = json.load(fh)
            rec = dict(conditionId=cid, closed=bool(d.get("closed")),
                       tokens={str(t.get("outcome", "")).strip().lower(): bool(t.get("winner"))
                               for t in (d.get("tokens") or [])})
        except Exception:
            continue          # do not cache a failure: it must be retried, not frozen
        cache[cid] = rec
        added += 1
    if added:
        with open(cache_path, "w") as fh:
            for v in cache.values():
                fh.write(json.dumps(v) + "\n")

    print(f"\nS5  THE OBSERVATION COHORT, SETTLED — a sample priced at the WALLET's own "
          f"entry price (settle={want}/band)")
    print(f"    venue truth: clob.polymarket.com/markets/<conditionId> tokens[].winner; "
          f"cache {cache_path} ({len(cache)} markets)")
    tracked = {r["walletAddress"] for r in con.execute(
        "select distinct walletAddress from DecisionJournal where decision='paper_copy'")}

    def ev(rs, sel, lo=None, hi=None):
        used = []
        for t in rs:
            if not sel(t):
                continue
            c = cache.get(t["conditionId"])
            if not c or c.get("closed") is not True:
                continue
            k = str(t["outcome"] or "").strip().lower()
            if k not in c["tokens"]:
                continue
            p = t["p"]
            if p is None or p < (lo if lo is not None else 0.0) or p >= (hi if hi else 1.01):
                continue
            p = max(1e-6, min(0.999, p))
            won = c["tokens"][k]
            gross = (1.0 - p) / p if won else -1.0
            used.append((t["marketId"], p, won, gross, gross - FEE_RATE * (1.0 - p)))
        if len(used) < 20:
            return None
        n = len(used)
        g = sum(u[3] for u in used) / n
        ne = sum(u[4] for u in used) / n
        srt = sorted(u[4] for u in used)
        med = srt[n // 2] if n % 2 else 0.5 * (srt[n // 2 - 1] + srt[n // 2])
        lo_ci, hi_ci = clustered_ci([(u[0], 1.0, u[4]) for u in used])
        return dict(n=n, markets=len({u[0] for u in used}),
                    win_pct=round(100.0 * sum(1 for u in used if u[2]) / n, 1),
                    mean_p=round(sum(u[1] for u in used) / n, 4),
                    gross_ev_pct=round(100 * g, 2), net_ev_pct=round(100 * ne, 2),
                    median_net_pct=round(100 * med, 2),
                    net_ci=[round(100 * lo_ci, 1), round(100 * hi_ci, 1)])

    # 2026-12-05 (Lane B, label-basis census): the three S5 tables below print `win%` and none of
    # them said what the win WAS. It is the venue's settlement of the token the wallet bought --
    # NOT the sign of a realized exit, because no leg in this observation cohort was ever sold.
    # Declared here so the census attaches a basis to all three headers instead of reading them
    # as UNNAMED, and so a reader cannot mistake the column for our own exit book.
    print("    [basis OUTCOME: win% = share of settled WALLET legs whose venue token winner "
          "(tokens[].winner) matched the outcome that wallet bought; level = one observed BUY "
          "deduped per conditionId+wallet+outcome, held to settlement at the wallet's detected "
          "price; clock = detection ts inside the settle window; n>=20 per cell. NOT an exit "
          "basis -- nothing in this cohort was sold]")
    print(f"    {'band':<9}{'pop':<9}{'legs':>6}{'mkts':>6}{'win%':>7}{'mean p':>8}"
          f"{'gross EV':>10}{'net EV':>9}{'median':>9}{'net CI':>18}")
    for lo, hi in BANDS:
        b = band_of(lo + 1e-9)
        rs = byband.get(b, [])
        for tag, sel in (("all", lambda t: True), ("tracked", lambda t: t["walletAddress"] in tracked)):
            r = ev(rs, sel, lo, hi)
            if not r:
                print(f"    {b:<9}{tag:<9}{'—':>6}   too thin "
                      f"(sampled markets {len(rs)})")
                continue
            print(f"    {b:<9}{tag:<9}{r['n']:>6}{r['markets']:>6}{r['win_pct']:>7.1f}"
                  f"{r['mean_p']:>8.3f}{r['gross_ev_pct']:>+10.2f}{r['net_ev_pct']:>+9.2f}"
                  f"{r['median_net_pct']:>+9.2f}"
                  f"   [{r['net_ci'][0]:+.1f}, {r['net_ci'][1]:+.1f}]")
            out.setdefault("s5", []).append(dict(band=b, pop=tag, **r))

    print(f"\n    THE FAVOURITE TAIL, sub-band by sub-band (tracked wallets only — the "
          f"population a favourite lane would copy)")
    print(f"    {'sub-band':<12}{'legs':>6}{'win%':>7}{'mean p':>8}{'gross EV':>10}"
          f"{'net EV':>9}{'median':>9}{'net CI':>18}")
    rs = byband.get("0.8-1.0", [])
    for lo, hi in [(0.78, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.99), (0.99, 1.01)]:
        r = ev(rs, lambda t: t["walletAddress"] in tracked, lo, hi)
        if not r:
            print(f"    {lo:.2f}-{hi:.2f}    too thin")
            continue
        print(f"    {lo:.2f}-{hi:.2f}{'':<4}{r['n']:>6}{r['win_pct']:>7.1f}{r['mean_p']:>8.3f}"
              f"{r['gross_ev_pct']:>+10.2f}{r['net_ev_pct']:>+9.2f}{r['median_net_pct']:>+9.2f}"
              f"   [{r['net_ci'][0]:+.1f}, {r['net_ci'][1]:+.1f}]")
        out.setdefault("s5_tail", []).append(dict(lo=lo, hi=hi, **r))

    print(f"\n    IS THE COPIED EDGE DECAYING? same wallets, same method, by entry vintage")
    print(f"    {'vintage':<14}{'legs':>6}{'win%':>7}{'mean p':>8}{'net EV':>9}"
          f"{'median':>9}{'net CI':>18}")
    import time as _t
    now_ms = _t.time() * 1000
    cuts = [(">120d", SETTLE_DAYS, 120), ("90-120d", 120, 90), ("60-90d", 90, 60),
            ("30-60d", 60, 30), ("<30d", 30, 0)]
    for lab, older, newer in cuts:
        sub = [t for t in trades if t["walletAddress"] in tracked
               and now_ms - newer * 86400000 > t["ts"] >= now_ms - older * 86400000]
        tmp = {}
        for t in sub:
            px = t["p"]
            if px is None:
                continue
            tmp.setdefault(band_of(px), []).append(t)
        allsub = [t for t in sub if t["p"] is not None]
        r = ev(allsub, lambda t: True)
        if not r:
            print(f"    {lab:<14}{'—':>6}   too thin")
            continue
        print(f"    {lab:<14}{r['n']:>6}{r['win_pct']:>7.1f}{r['mean_p']:>8.3f}"
              f"{r['net_ev_pct']:>+9.2f}{r['median_net_pct']:>+9.2f}"
              f"   [{r['net_ci'][0]:+.1f}, {r['net_ci'][1]:+.1f}]")
        out.setdefault("s5_vintage", []).append(dict(vintage=lab, **r))
    print("    read: a BUY at p pays (1-p)/p on a win and -1 on a loss, so the gross EV")
    print("          column IS the answer to 'is this wallet flow worth copying at all'.")


def main():
    global SETTLE
    for i, a in enumerate(sys.argv):
        if a == "--settle" and i + 1 < len(sys.argv):
            SETTLE = int(sys.argv[i + 1])
    con = connect()
    out = {"generated": "live", "days": DAYS, "fee_rate": FEE_RATE,
           "rung1_day": RUNG1_DAY}
    print("=" * 96)
    print("PROFIT — BAND FUNNEL & FEE TAX")
    print("=" * 96)
    s1(con, out)
    s2(con, out)
    s3(con, out)
    s4(con, out)
    if SETTLE:
        s5(con, out)
    if "--json" in sys.argv:
        print(json.dumps(out, indent=2))
    return 0


def selftest():
    assert band_of(0.0) == "0.0-0.2" and band_of(0.19) == "0.0-0.2"
    assert band_of(0.8) == "0.8-1.0" and band_of(0.999) == "0.8-1.0"
    assert abs(fee_of(100.0, 0.10) - 4.5) < 1e-9       # 5% x (1-0.10) x 100
    assert abs(fee_of(100.0, 0.90) - 0.5) < 1e-9
    assert fee_of(100.0, 0.95) < fee_of(100.0, 0.50)   # fee vanishes at both ends
    assert abs(roi(10.0, 100.0) - 0.1) < 1e-12
    rows = [("m1", 50.0, 5.0), ("m2", 50.0, -5.0)]
    lo, hi = clustered_ci(rows, draws=200)
    assert lo <= 0.0 <= hi                              # symmetric fixtures straddle 0
    print("selftest OK (band map, fee law both ends, roi, CI symmetry)")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        sys.exit(main())
