#!/usr/bin/env python3
"""
Odds API sports-gap detector (Phase Data-1, SHADOW ONLY).

Compares sportsbook-implied probabilities (The Odds API — free tier, key via
email at https://the-odds-api.com) against Polymarket prices for the same
events. Sports is the highest-volume market class + the short-TTR lane; when a
book says 55% and Polymarket says 48%, at least one venue is mispriced.

SHADOW ONLY: logs to data/odds-gaps.jsonl; nothing touches the live pipeline.

REPAIRED 2026-12-20 (Lane B, scripts/odds-gaps-scorecard.py's read): the logged
`gap` was NOT a same-side disagreement and NOT always a moneyline. The matcher
attached the bookmaker's HOME-team price to any Polymarket question containing
both team names, in any order and of any shape. Measured on the 567 rows the old
code wrote (data/odds-gaps.jsonl, 2026-09-02..2026-10-28, 227 markets):
  * 313 rows are `-total-` (O/U) markets and 45 are Yes/No prop variants
    ("Tied after 5 innings", "run scored in first inning") — no moneyline gap at all;
  * of the 209 moneyline rows, the PM YES token named the OTHER team in 198 and the
    same team in 11, so `gap` compared P(team A) with P(team B) for 94.7% of them
    (median logged gap +18.1pp; as a reference against the PM YES outcome it scored
    a Brier of 0.3601 vs PM's 0.2323).
The logger now (a) accepts only a plain "A vs. B" moneyline question for the
comparison (Polymarket puts every other shape behind a ":" suffix), and (b) prices
the SAME team the PM YES side names, so `gap` means what it says. `pmYesTeam` is
stored on every new row. Old rows keep their old meaning — do not pool them with
new rows without the same-side reprice in scripts/odds-gaps-scorecard.py.

Setup:
  1. Grab a free API key: https://the-odds-api.com (email signup)
  2. Add to /Users/xsnyde2/polymarket-copybot/.env:  ODDS_API_KEY=...
  3. Run: python3 scripts/odds-gaps.py

Usage:
  python3 scripts/odds-gaps.py                      # scan baseball (default)
  python3 scripts/odds-gaps.py --sport basketball   # other sports
  python3 scripts/odds-gaps.py --list-sports        # available sports
  python3 scripts/odds-gaps.py --self-test          # fixture checks, no network
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "odds-gaps.jsonl")
DB = os.path.join(ROOT, "prisma", "dev.db")

API = "https://api.the-odds-api.com/v4"
GAP_THRESHOLD = 0.10  # log |implied - pm| >= 10pp
REGIONS = "eu,uk,us"  # free tier: 1 region per key; adjust to your key's region

GENERIC = {"fc", "cf", "club", "ac", "sc", "afc", "de", "del", "the", "bk", "sk"}


def team_tokens(name: str) -> list:
    return [t for t in re.findall(r"[a-z']+", (name or "").lower()) if len(t) > 2 and t not in GENERIC]


def moneyline_yes_team(question: str):
    """The team the market's YES side names, for a PLAIN moneyline question; else None.

    Polymarket writes a moneyline as 'A vs. B' (A = the YES token, verified on all 209
    moneyline rows of the 2026-09/10 log) and puts every other shape behind a colon
    (': O/U 8.5', ': Tied after 5 innings?', ': Spread -1.5'). A colon therefore
    rejects O/U markets and prop variants; a moneyline has exactly two named teams.
    """
    q = (question or "").strip()
    if not q or ":" in q:
        return None
    m = re.match(r"^(.+?)\s+vs\.?\s+(.+)$", q)
    if not m:
        return None
    return m.group(1).strip()


def implied_for_outcome(event: dict, team_name: str, lo: float = 1.01, hi: float = 30.0):
    """Median 1/decimal across books for ONE named outcome (single side: the book's
    overround is still inside this number, it is NOT a de-vigged fair probability).
    Rejects degenerate quotes (decimal <= lo is impossible, >= hi is noise)."""
    implieds = []
    want = (team_name or "").strip().lower()
    for bk in event.get("bookmakers", []):
        for mkt in bk.get("markets", []):
            if mkt.get("key") != "h2h":
                continue
            for oc in mkt.get("outcomes", []):
                if (oc.get("name") or "").strip().lower() != want:
                    continue
                try:
                    price = float(oc["price"])
                except (TypeError, ValueError, KeyError):
                    continue
                if lo < price < hi:
                    implieds.append(1.0 / price)
    if not implieds:
        return None, 0
    implieds.sort()
    return implieds[len(implieds) // 2], len(implieds)


def self_test() -> int:
    fails = 0

    def chk(cond, name):
        nonlocal fails
        print(("  PASS  " if cond else "  FAIL  ") + name)
        if not cond:
            fails += 1
    chk(moneyline_yes_team("Milwaukee Brewers vs. Chicago Cubs") == "Milwaukee Brewers",
        "plain moneyline returns the YES-side team")
    chk(moneyline_yes_team("Milwaukee Brewers vs. Chicago Cubs: O/U 10.5") is None,
        "an O/U market is rejected")
    chk(moneyline_yes_team("New York Yankees vs. Boston Red Sox: Tied after 5 innings?") is None,
        "a Yes/No prop variant is rejected")
    chk(moneyline_yes_team("Will Arsenal beat Chelsea on 2026-09-01?") is None,
        "a long-form question is rejected")
    ev = {"home_team": "Milwaukee Brewers", "away_team": "Chicago Cubs", "bookmakers": [
        {"markets": [{"key": "h2h", "outcomes": [
            {"name": "Milwaukee Brewers", "price": 1.6}, {"name": "Chicago Cubs", "price": 2.6}]}]},
        {"markets": [{"key": "h2h", "outcomes": [
            {"name": "Milwaukee Brewers", "price": 1.7}, {"name": "Chicago Cubs", "price": 2.4}]}]},
        {"markets": [{"key": "h2h", "outcomes": [
            {"name": "Milwaukee Brewers", "price": 1.65}, {"name": "Chicago Cubs", "price": 2.5}]}]},
    ]}
    p_home, n = implied_for_outcome(ev, "Milwaukee Brewers")
    p_away, _ = implied_for_outcome(ev, "Chicago Cubs")
    chk(n == 3 and abs(p_home - 1.0 / 1.65) < 1e-9, "median implied for the named outcome")
    chk(abs(p_away - 0.4) < 1e-9, "the OTHER team gets its own price, not the home team's")
    chk(implied_for_outcome(ev, "Atlanta Braves") == (None, 0), "an unknown team gets no number")
    print("SELF-TEST", "PASS" if fails == 0 else "FAIL (%d)" % fails)
    return 0 if fails == 0 else 1


def get_json(url: str, timeout: int = 20):
    req = urllib.request.Request(url, headers={"accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def key():
    k = os.environ.get("ODDS_API_KEY")
    if not k:
        # allow .env fallback (load manually — don't import dotenv)
        env_path = os.path.join(ROOT, ".env")
        if os.path.exists(env_path):
            for line in open(env_path):
                if line.strip().startswith("ODDS_API_KEY="):
                    k = line.strip().split("=", 1)[1].strip().strip('"').strip("'")
    return k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", default="baseball_mlb")
    ap.add_argument("--list-sports", action="store_true")
    ap.add_argument("--gap", type=float, default=GAP_THRESHOLD)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        sys.exit(self_test())

    k = key()
    if not k:
        print(
            "No ODDS_API_KEY found. Grab a free key at https://the-odds-api.com "
            "(email signup) and add ODDS_API_KEY=... to polymarket-copybot/.env"
        )
        return

    if args.list_sports:
        sports = get_json(f"{API}/sports/?apiKey={k}")
        for s in sports:
            print(f"{s.get('key'):<14} {s.get('title')}")
        return

    print(f"Fetching {args.sport} odds…")
    events = get_json(
        f"{API}/sports/{urllib.parse.quote(args.sport)}/odds/"
        f"?apiKey={k}&regions={REGIONS}&oddsFormat=decimal"
    )
    print(f"Events: {len(events)}")

    # Build a lookup of Polymarket sports questions (active markets from
    # MarketSnapshot) to match event names against.
    uri = "file:{}?mode=ro".format(DB)
    con = sqlite3.connect(uri, uri=True)
    con.execute("PRAGMA busy_timeout=8000")
    pm_rows = con.execute(
        """
        SELECT m.marketId, m.question, m.yesPrice
        FROM MarketSnapshot m
        JOIN (SELECT marketId, MAX(collectedAt) AS mx FROM MarketSnapshot GROUP BY marketId) l
          ON l.marketId = m.marketId AND l.mx = m.collectedAt
        WHERE m.question != '' AND m.question NOT LIKE '[DEMO]%' AND m.isDemo = 0
          AND m.liquidity >= 500
          AND l.mx >= ?
        """,
        (int(time.time() * 1000) - 24 * 3600 * 1000,),
    ).fetchall()
    con.close()
    pm_by_lower = {}
    for mid, q, p in pm_rows:
        pm_by_lower.setdefault(q.lower().strip(), []).append((mid, p, q))
    print(f"Active Polymarket questions: {len(pm_by_lower)}")

    # The Odds API names an event's teams; Polymarket names the same game in a
    # question. Match by team-token containment, then (below) require a plain
    # moneyline shape and price the SAME team the PM YES side names.
    def find_pm_matches(home: str, away: str):
        ht, at = team_tokens(home), team_tokens(away)
        if not ht or not at:
            return []
        out = []
        for key, entries in pm_by_lower.items():
            if all(t in key for t in ht) and all(t in key for t in at):
                out.extend(entries)
                if len(out) >= 3:
                    break
        return out

    found = 0
    rows = []
    skipped_shape = 0
    compared = 0
    max_abs_gap = 0.0
    for ev in events:
        home = ev.get("home_team", "")
        away = ev.get("away_team", "")
        teams = f"{home} {away}".strip()
        if not teams:
            continue
        matches = find_pm_matches(home, away)
        if not matches:
            continue
        for mid, pm_p, q in matches[:3]:
            # Skip resolved/live-game extremes and near-extreme variant
            # markets (run-lines etc.) — untradeable noise for h2h gaps.
            if not (0.05 < pm_p < 0.95):
                continue
            yes_team = moneyline_yes_team(q)
            if not yes_team:
                # O/U or a prop variant: a moneyline book price is NOT this market's
                # reference probability, so no gap can be computed for it.
                skipped_shape += 1
                continue
            best_implied, n_books = implied_for_outcome(ev, yes_team)
            if best_implied is None:
                continue
            compared += 1
            gap = best_implied - pm_p
            max_abs_gap = max(max_abs_gap, abs(gap))
            if abs(gap) < args.gap:
                continue
            rows.append({
                "ts": datetime.now(timezone.utc).isoformat(),
                "event": ev.get("home_team", "") + " @ " + ev.get("away_team", ""),
                "sport": args.sport,
                "pmMarketId": mid,
                "pmQuestion": q,
                "pmYesTeam": yes_team,
                "pmProb": round(pm_p, 3),
                "bookImplied": round(best_implied, 3),
                "bookImpliedBasis": "single-side 1/decimal median across books for pmYesTeam (vet NOT removed)",
                "bookBooks": n_books,
                "gap": round(gap, 3),
                "commenceTime": ev.get("commence_time"),
            })
            found += 1
            print(f"  GAP {gap:+.3f}  {teams[:50]}  PM={pm_p:.3f} book={best_implied:.3f} [{yes_team}]")

    if rows:
        with open(OUT, "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    print(f"\nCompared {compared} same-side moneyline pair(s); max |gap| {max_abs_gap:.3f}; "
          f"skipped {skipped_shape} non-moneyline match(es)")
    print(f"Logged {found} new gap pair(s) -> {OUT}"
          + (f" ({skipped_shape} non-moneyline matches skipped)" if skipped_shape else ""))


if __name__ == "__main__":
    main()
