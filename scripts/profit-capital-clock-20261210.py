#!/usr/bin/env python3
"""Profit review 2026-12-10 — the capital clock: what a dollar of risk EARNS PER DAY.

Why this file exists
--------------------
The 12-09 read priced each band's edge per DOLLAR (0.60-0.80 +9.0%, 0.20-0.40 -20.0%).
Edge per dollar is only half of an expectancy: the other half is how long the dollar
stays committed. A +9% cell that resolves in 20 hours is a different business from a
-20% cell that resolves in 20 days, and a book can be right about both bands and still
allocate to the worse one because nothing in the ledger knows holding time.

This run measures, on the same population and the same cost basis as
`scripts/profit-fill-selection-20261209.py`:

  §1  capital clock  — mean/median days committed per band, and ROI per capital-day.
  §2  exit vs hold   — for FILLED legs, realised (EXIT policy) vs hold-to-settlement,
                       by band. If our exit policy is the leak, it shows up here and
                       nowhere else.
  §3  flow ceiling   — intents/day and fills/day per band, and the arithmetic of what
                       $250/day would require. This is the ladder's binding constraint
                       or it is not; the arithmetic says which.
  §4  parked capital — open legs by bot and band in dollar-days.
  §5  live state     — is the approved Kelly halt in the live RuleSet, and has the
                       main path traded since the approval?
  §6  reproduction deltas vs the 12-09 draft (CIs that MOVED), stated not buried.

Basis (identical to 12-09 unless noted):
  cost   = PaperTrade.simulatedPositionSize — DOLLARS AT RISK, never shares*price.
  hit    = OUTCOME arm: held token == OutcomeReview.finalOutcome (last review wins).
  clock  = entry vintage (openedAt, Unix ms).
  dedupe = first leg per (bot,wallet,market,outcome).
  fee    = 5% * (1-p) * dollars-at-risk (taker), netted.
  CI     = event-family bootstrap (league-home-away), 2000 draws.
  hold   = PaperTrade.resolvedAt (closedAt for early exits) minus openedAt. The
           OutcomeReview label time is the fallback when the stamp is missing; the
           count is printed so a reader knows which clock the table used.

Read-only (`mode=ro`). Writes nothing but stdout.
"""
import random
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone

DB = "/Users/xsnyde2/polymarket-copybot/prisma/dev.db"
NOW_MS = int(datetime.now(timezone.utc).timestamp() * 1000)
MODERN_START_MS = 1794749705414  # first DecisionJournal row with priceAtDecision
APPROVAL_MS = int(datetime(2026, 12, 9, 13, 49, tzinfo=timezone.utc).timestamp() * 1000)
DAY = 86_400_000
FEE_RATE = 0.05
random.seed(20261210)

con = sqlite3.connect(f"file:{DB}?mode=ro&immutable=1", uri=True)
con.row_factory = sqlite3.Row


def days(ms):
    return (NOW_MS - ms) / DAY


ROWS = con.execute("""
SELECT p.id, p.botId, p.walletAddress, p.marketId, p.outcome, p.entryPrice,
       p.simulatedPositionSize AS cost, p.realizedPnl AS pnl, p.status,
       p.openedAt, p.fillStatus, p.resolvedAt, p.closedAt,
       j.reasonsJson, j.priceAtDecision, j.createdAt AS decidedAt
FROM PaperTrade p
JOIN DecisionJournal j ON j.id = p.decisionJournalId
WHERE p.isDemo = 0 AND p.openedAt >= ?
ORDER BY p.openedAt ASC
""", (MODERN_START_MS,)).fetchall()

seen = set()
legs = []
for r in ROWS:
    k = (r["botId"], r["walletAddress"], r["marketId"], r["outcome"])
    if k in seen:
        continue
    seen.add(k)
    d = dict(r)
    rj = d.pop("reasonsJson") or ""
    d["lane"] = "short_ttr" if "Short-TTR lane" in rj else "main"
    d["fill"] = d["fillStatus"] or "NULL"
    legs.append(d)

# settlement labels: last review wins
SETTLE, LABEL_AT = {}, {}
for x in legs:
    for fin, created in con.execute(
        "SELECT finalOutcome, createdAt FROM OutcomeReview WHERE paperTradeId = ? ORDER BY createdAt",
        (x["id"],),
    ):
        if fin:
            SETTLE[x["id"]] = fin
            LABEL_AT[x["id"]] = created

def dnorm(v):
    return re.sub(r"[^A-Za-z0-9]", "", v or "").upper()

for x in legs:
    x["won"] = None
    if SETTLE.get(x["id"]) and x["outcome"]:
        x["won"] = 1 if dnorm(SETTLE[x["id"]]) == dnorm(x["outcome"]) else 0
    # settlement clock: PaperTrade.resolvedAt/closedAt is the real stamp; the
    # OutcomeReview label time is a fallback (6h review cadence), counted below.
    stamp = x.get("resolvedAt") or x.get("closedAt")
    if stamp is not None:
        x["hold_d"] = (stamp - x["openedAt"]) / DAY
        x["hold_src"] = "stamp"
    elif x["id"] in LABEL_AT:
        x["hold_d"] = days(LABEL_AT[x["id"]])
        x["hold_src"] = "label"
    else:
        x["hold_d"] = None
        x["hold_src"] = None

n_stamp = sum(1 for x in legs if x["hold_src"] == "stamp")
n_label = sum(1 for x in legs if x["hold_src"] == "label")
n_none = sum(1 for x in legs if x["hold_src"] is None)
print(f"[clock] resolution stamp on {n_stamp} legs, OutcomeReview fallback on {n_label}, unknown {n_none}.")


def band(p):
    if p is None: return "?"
    if p < 0.20: return "<0.20"
    if p < 0.40: return "0.20-0.40"
    if p < 0.60: return "0.40-0.60"
    if p < 0.80: return "0.60-0.80"
    return ">=0.80"


BANDS = ["<0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", ">=0.80"]


def fee(q, cost):
    return FEE_RATE * max(0.0, 1.0 - q) * cost


def hold_pnl(x):
    """PnL if the leg were held to settlement at its RESTING price (entryPrice)."""
    q = x["entryPrice"]
    if x["won"] is None or not q or q <= 0 or q >= 1:
        return None
    gross = x["cost"] * ((1.0 - q) / q) if x["won"] else -x["cost"]
    return gross - fee(q, x["cost"])


def cf_pnl(x, q):
    if x["won"] is None or not q or q <= 0 or q >= 1:
        return None
    gross = x["cost"] * ((1.0 - q) / q) if x["won"] else -x["cost"]
    return gross - fee(q, x["cost"])


def family(mid):
    t = (mid or "").split("-")
    return "-".join(t[:3]) if len(t) >= 3 else mid


def fam_ci(sub, fn, iters=2000):
    byf = defaultdict(list)
    for x in sub:
        v = fn(x)
        if v is not None:
            byf[family(x["marketId"])].append(x)
    keys = list(byf)
    if len(keys) < 3:
        return (None, None)
    out = []
    for _ in range(iters):
        samp = [byf[random.choice(keys)] for _ in keys]
        num = sum((fn(y) or 0.0) for grp in samp for y in grp)
        den = sum(y["cost"] for grp in samp for y in grp)
        out.append(100.0 * num / den if den else 0.0)
    out.sort()
    return (out[int(0.025 * iters)], out[int(0.975 * iters) - 1])


c200 = [x for x in legs if x["botId"] == "BANKROLL_200" and x["status"] in ("closed", "resolved")]
# §1-§3 are LANE-ONLY. The Kelly main path is a separately-condemned admission
# (-79.1% booked, 25 filled legs); mixing it into a band table would attribute its
# losses to whichever band it happened to buy, which is the exact confound this
# review exists to avoid. Main is printed on its own line at the end of §2.
lane_all = [x for x in c200 if x["lane"] == "short_ttr"]
main_all = [x for x in c200 if x["lane"] == "main"]
labeled = [x for x in lane_all if x["won"] is not None]
filled = [x for x in lane_all if x["fill"] == "filled"]

print("=" * 118)
print("[basis OUTCOME: token == OutcomeReview.finalOutcome, last review wins; EXIT (realizedPnl) is used only in §2 where labelled]")
print("BASIS: cost = simulatedPositionSize (DOLLARS AT RISK); hold = PaperTrade.resolvedAt/closedAt minus openedAt (OutcomeReview label time is the fallback, counted above).")
print(f"modern era: {len(c200)} settled C-200 legs, {len(labeled)} labeled, window "
      f"{datetime.fromtimestamp(MODERN_START_MS/1000, timezone.utc):%Y-%m-%d} .. now ({days(MODERN_START_MS):.1f}d)")
print("=" * 118)

# ---------------------------------------------------------------- §1
print("\n=== §1 CAPITAL CLOCK — FILLED legs, by band: days committed and edge per capital-day ===")
print("  (edge/day = net OUTCOME ROI at the resting price / mean days. A +9% cell held 1 day")
print("   beats a +20% cell held 10 days by 2x, and no table in the repo has ever shown this.)")
for b in BANDS:
    ss = [x for x in filled if band(x["entryPrice"]) == b and x["won"] is not None]
    if not ss:
        continue
    holds = [x["hold_d"] for x in ss if x["hold_d"] is not None]
    pnl = sum((hold_pnl(x) or 0.0) for x in ss)
    cost = sum(x["cost"] for x in ss)
    roi = 100.0 * pnl / cost
    meanh = sum(holds) / len(holds) if holds else float("nan")
    medh = sorted(holds)[len(holds) // 2] if holds else float("nan")
    print(f"  {b:10s} n={len(ss):3d} risk=${cost:8.2f}  hold mean={meanh:5.1f}d med={medh:5.1f}d  "
          f"hold-to-settle ROI={roi:+7.2f}%  edge/capital-day={roi/meanh:+6.3f}%")

print("\n  -- same clock on UNFILLED intents (they commit no capital but they ARE the flow) --")
for b in BANDS:
    ss = [x for x in c200 if band(x["priceAtDecision"]) == b and x["fill"] == "unfilled" and x["won"] is not None]
    if not ss:
        continue
    holds = [x["hold_d"] for x in ss if x["hold_d"] is not None]
    pnl = sum((cf_pnl(x, x["priceAtDecision"]) or 0.0) for x in ss)
    cost = sum(x["cost"] for x in ss)
    meanh = sum(holds) / len(holds) if holds else float("nan")
    print(f"  {b:10s} n={len(ss):3d} cf-risk=${cost:8.2f}  hold mean={meanh:5.1f}d  "
          f"cf ROI={100.0*pnl/cost:+7.2f}%  edge/capital-day={100.0*pnl/cost/meanh:+6.3f}%")

# ---------------------------------------------------------------- §2
print("\n=== §2 EXIT vs HOLD — FILLED legs: what our exit realised vs what settlement paid ===")
print("  gap = hold-to-settle minus realised. Negative gap = the exit policy DESTROYED value")
print("  on that band (we sold before the settlement that would have paid).")
for b in BANDS:
    ss = [x for x in filled if band(x["entryPrice"]) == b and x["won"] is not None]
    if not ss:
        continue
    cost = sum(x["cost"] for x in ss)
    holdp = sum((hold_pnl(x) or 0.0) for x in ss)
    real = sum(x["pnl"] or 0.0 for x in ss)
    lo, hi = fam_ci(ss, lambda x: (hold_pnl(x) or 0.0) - (x["pnl"] or 0.0))
    print(f"  {b:10s} n={len(ss):3d} risk=${cost:8.2f}  realised={100.0*real/cost:+7.2f}%  "
          f"hold-to-settle={100.0*holdp/cost:+7.2f}%  GAP={100.0*(holdp-real)/cost:+7.2f}pp  "
          f"famCI[{lo:+.1f},{hi:+.1f}]")

print("\n  -- the Kelly MAIN path for contrast (excluded from §1-§3 on purpose) --")
mf = [x for x in main_all if x["fill"] == "filled" and x["won"] is not None]
if mf:
    cost = sum(x["cost"] for x in mf)
    real = sum(x["pnl"] or 0.0 for x in mf)
    hp = sum((hold_pnl(x) or 0.0) for x in mf)
    wins = sum(x["won"] for x in mf)
    print(f"  main filled  n={len(mf)} wins={wins} risk=${cost:.2f} realised={100.0*real/cost:+.2f}% "
          f"hold-to-settle={100.0*hp/cost:+.2f}%  -> the exit policy cannot rescue an admission.")

# ---------------------------------------------------------------- §3
print("\n=== §3 FLOW CEILING — what the live lane can pay per day, and what $250/day needs ===")
span = days(MODERN_START_MS)
for b in BANDS:
    ss = [x for x in labeled if band(x["priceAtDecision"]) == b]
    if not ss:
        continue
    n_fill = sum(1 for x in ss if x["fill"] == "filled")
    pnl = sum((cf_pnl(x, x["priceAtDecision"]) or 0.0) for x in ss)
    print(f"  {b:10s} intents/day={len(ss)/span:5.2f}  fills/day={n_fill/span:5.2f}  "
          f"net $/day at decision price={pnl/span:+7.2f}")

lane = [x for x in labeled if x["lane"] == "short_ttr"]
lf = [x for x in lane if x["fill"] == "filled"]
if lf:
    pnl = sum(hold_pnl(x) for x in lf)
    cost = sum(x["cost"] for x in lf)
    fills_day = len(lf) / span
    mean_clip = cost / len(lf)
    day_pnl = pnl / span
    print(f"\n  short-TTR filled: {fills_day:.2f} fills/day, mean clip ${mean_clip:.2f}, "
          f"net ${day_pnl:+.2f}/day at hold-to-settle.")
    print(f"  -> $250/day needs {250.0/max(day_pnl/fills_day, 1e-9):.0f}x today's fills at the same clip, "
          f"or a ${250.0/max(fills_day,1e-9):.2f} clip at today's fill rate.")

# ---------------------------------------------------------------- §4
print("\n=== §4 PARKED CAPITAL — open legs in dollar-days (risk x age) ===")
OPEN = con.execute("""
SELECT botId, entryPrice, simulatedPositionSize AS cost, openedAt
FROM PaperTrade WHERE isDemo = 0 AND status = 'open'
""").fetchall()
bygroup = defaultdict(lambda: [0, 0.0, 0.0])
for r in OPEN:
    g = (r["botId"], band(r["entryPrice"]))
    bygroup[g][0] += 1
    bygroup[g][1] += r["cost"]
    bygroup[g][2] += r["cost"] * days(r["openedAt"])
for (bot, b), (n, cost, cd) in sorted(bygroup.items(), key=lambda t: -t[1][2]):
    print(f"  {bot:12s} {b:10s} n={n:3d} risk=${cost:8.2f}  capital-days={cd:9,.0f}  "
          f"mean age={cd/cost:5.1f}d")
tot_cost = sum(v[1] for v in bygroup.values())
tot_cd = sum(v[2] for v in bygroup.values())
print(f"  TOTAL open risk ${tot_cost:,.2f} in {tot_cd:,.0f} dollar-days.")

# ---------------------------------------------------------------- §5
print("\n=== §5 LIVE STATE — is the approved Kelly halt in the RuleSet? ===")
row = con.execute("SELECT version, rulesJson FROM RuleSet WHERE active = 1").fetchone()
import json
rules = json.loads(row["rulesJson"])
print(f"  active RuleSet v{row['version']}: kellyEnabled={rules.get('kellyEnabled')} "
      f"kellyMaxSizeUsd={rules.get('kellyMaxSizeUsd')} "
      f"c200BandSizeFactor={rules.get('c200BandSizeFactor')}({rules.get('c200BandSizeFactorRange')}) "
      f"c200BandClipCaps={rules.get('c200BandClipCaps')!r}")
mains = con.execute("""
SELECT d.createdAt, d.simulatedPositionSize, d.priceAtDecision, d.marketId
FROM DecisionJournal d
WHERE d.decision = 'paper_copy' AND d.createdAt > ? AND d.reasonsJson NOT LIKE '%Short-TTR%'
ORDER BY d.createdAt
""", (APPROVAL_MS,)).fetchall()
print(f"  main-path copies since the 12-09 approval: {len(mains)}")
for r in mains:
    print(f"    {datetime.fromtimestamp(r['createdAt']/1000, timezone.utc):%Y-%m-%d %H:%M}Z "
          f"size=${r['simulatedPositionSize']:.2f} p={r['priceAtDecision']} {r['marketId'][:38]}")

for label, win_ms in (("24h", DAY), ("7d", 7 * DAY)):
    s = con.execute(
        "SELECT COALESCE(SUM(realizedPnl),0.0) FROM PaperTrade "
        "WHERE botId='BANKROLL_200' AND isDemo=0 AND COALESCE(resolvedAt,closedAt) > ?",
        (NOW_MS - win_ms,),
    ).fetchone()[0]
    print(f"  C-200 settled {label} sum = ${s:+.2f}  (rung $250/day needs $1,750 on the 7d clock)")

# ---------------------------------------------------------------- §6
print("\n=== §6 REPRODUCTION DELTAS vs the 12-09 draft (CIs that MOVED since the run) ===")
for b in ["0.20-0.40", "0.60-0.80"]:
    ss = [x for x in labeled if band(x["priceAtDecision"]) == b]
    pnl = sum((cf_pnl(x, x["priceAtDecision"]) or 0.0) for x in ss)
    cost = sum(x["cost"] for x in ss)
    lo, hi = fam_ci(ss, lambda x: cf_pnl(x, x["priceAtDecision"]))
    print(f"  {b:10s} n={len(ss):3d} cf ROI={100.0*pnl/cost:+7.2f}%  event-family CI[{lo:+.1f},{hi:+.1f}]")
print("  12-09 draft printed: 0.20-0.40 -19.38% CI[-39.0,+1.3]; 0.60-0.80 +10.39% CI[+0.5,+19.3].")
print("  Any difference above is new legs/labels since 12-09, not a changed method — same query, same seed role.")

# ---------------------------------------------------------------- §7
print("\n=== §7 IS THE FILLED LONGSHOT CELL REAL? — robustness of the <0.20 FILLED arm ===")
lo20 = [x for x in filled if band(x["entryPrice"]) == "<0.20" and x["won"] is not None]
if lo20:
    wins = sum(x["won"] for x in lo20)
    cost = sum(x["cost"] for x in lo20)
    pnl = sum((hold_pnl(x) or 0.0) for x in lo20)
    print(f"  n={len(lo20)} wins={wins} ({100*wins/len(lo20):.1f}%) risk=${cost:.2f} "
          f"hold-to-settle=${pnl:+.2f} ({100*pnl/cost:+.2f}%)")
    order = sorted(lo20, key=lambda x: -(hold_pnl(x) or 0.0))
    for k in (1, 2, 3):
        keep = sum((hold_pnl(x) or 0.0) for x in order[k:])
        print(f"  ex-top{k}: ${keep:+.2f} ({100*keep/cost:+.2f}%)")
    lo, hi = fam_ci(lo20, hold_pnl)
    print(f"  event-family CI on hold-to-settle: [{lo:+.1f},{hi:+.1f}]")
    byw = defaultdict(lambda: [0, 0.0, 0.0])
    for x in lo20:
        g = byw[x["walletAddress"][:8]]
        g[0] += 1
        g[1] += x["cost"]
        g[2] += (hold_pnl(x) or 0.0)
    print("  by wallet: " + "  ".join(
        f"{w}:n={v[0]} ${v[2]:+.0f}/{v[1]:.0f}" for w, v in sorted(byw.items(), key=lambda t: -t[1][2])))
    pr = sorted(x["entryPrice"] for x in lo20)
    print(f"  entry price p10={pr[len(pr)//10]:.3f} med={pr[len(pr)//2]:.3f} p90={pr[9*len(pr)//10]:.3f}")
    # break-even slippage: how much worse than our fill before it is zero
    win_gross = sum((x["cost"] * (1 - x["entryPrice"]) / x["entryPrice"]) for x in lo20 if x["won"])
    print(f"  gross win dollars=${win_gross:.2f}; the cell is {wins} wins from being flat at "
          f"${-pnl:.2f} of net — i.e. it survives losing the smallest win only if that win < {(-pnl):.2f}.")

# ---------------------------------------------------------------- §8
print("\n=== §8 THE LANE'S PROFIT WITHOUT ITS BEST LEGS (filled, hold-to-settle) ===")
lab = [x for x in filled if x["won"] is not None]
tot_cost = sum(x["cost"] for x in lab)
tot = sum((hold_pnl(x) or 0.0) for x in lab)
order = sorted(lab, key=lambda x: -(hold_pnl(x) or 0.0))
print(f"  full lane filled: n={len(lab)} risk=${tot_cost:.2f} hold-to-settle=${tot:+.2f} ({100*tot/tot_cost:+.2f}%)")
for k in (1, 2, 3, 5):
    keep = sum((hold_pnl(x) or 0.0) for x in order[k:])
    print(f"  ex-top{k}: ${keep:+.2f} ({100*keep/tot_cost:+.2f}%)   dropped bands: "
          + ",".join(band(x["entryPrice"]) for x in order[:k]))
real_tot = sum(x["pnl"] or 0.0 for x in lab)
print(f"  realised (EXIT sign) full lane: ${real_tot:+.2f} ({100*real_tot/tot_cost:+.2f}%)")
real_ex = sum(x["pnl"] or 0.0 for x in order[2:])
print(f"  realised ex-top2:               ${real_ex:+.2f} ({100*real_ex/tot_cost:+.2f}%)")
