#!/usr/bin/env python3
"""Forum change-detection for the prediction-market research lane.

WHAT THIS IS
  A CHANGE DETECTOR, never evidence. It answers one question per run: "is there anything
  new to read on r/Polymarket, r/Kalshi, r/algotrading?" A claim found here still needs a
  transfer review (population, exclusion filters, fill model) before it can support a rule.

WHY IT FAILS LOUDLY
  On 2026-11-30 reddit.com's Atom feed returned an empty body and the web UI returned
  "You've been blocked by network security", while the api.pullpush.io mirror answered
  normally -- with a newest post from 2026-10-13, i.e. 48 days stale. That mirror response
  is shaped exactly like success: HTTP 200, valid JSON, 40 posts. Reading it as "today's
  forum" would have turned six-week-old threads into change detection. So this script
  hard-fails (exit 3, STALE) when the newest item is older than --max-age-hours, and
  prints the source and its newest timestamp on every run.

SOURCES (first one that yields a parseable body with a usable timestamp wins; all are tried
and reported so a partial outage is visible)
  1. reddit Atom   https://www.reddit.com/r/<sub>/new/.rss
  2. pullpush.io   https://api.pullpush.io/reddit/search/submission/?subreddit=<sub>&size=100

Read-only, stdlib only. Writes data/forum-change-<date>.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "hermes-research/1.0 (+prediction-market microstructure research)"
SUBS = ("Polymarket", "Kalshi", "algotrading")


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as fh:
        return fh.read().decode("utf-8", "replace")


def parse_atom(txt):
    """Return [(ts_utc, title, score)] from an Atom feed. Empty feed / block page -> []."""
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", txt, re.S):
        t = re.search(r"<title>(.*?)</title>", entry, re.S)
        u = re.search(r"<updated>(.*?)</updated>", entry, re.S) or \
            re.search(r"<published>(.*?)</published>", entry, re.S)
        if not (t and u):
            continue
        try:
            ts = dt.datetime.strptime(u.group(1).strip()[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            continue
        out.append((ts, re.sub(r"\s+", " ", t.group(1)).strip(), None))
    return out


def parse_pullpush(txt):
    try:
        d = json.loads(txt)
    except ValueError:
        return []
    out = []
    for p in d.get("data") or []:
        if not p.get("created_utc"):
            continue
        out.append((dt.datetime.utcfromtimestamp(p["created_utc"]),
                    re.sub(r"\s+", " ", p.get("title") or "").strip(),
                    p.get("score")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-age-hours", type=float, default=48.0,
                    help="newest item must be younger than this or the run FAILS (default 48)")
    ap.add_argument("--window-hours", type=float, default=48.0,
                    help="how far back to list titles (default 48)")
    ap.add_argument("--subs", default=",".join(SUBS))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    subs = [s.strip() for s in args.subs.split(",") if s.strip()]
    now = dt.datetime.utcnow()
    report = {"run_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "subs": {}, "usable": [],
              "max_age_hours": args.max_age_hours, "window_hours": args.window_hours}

    for sub in subs:
        attempts = []
        for label, url, parser in (
            ("reddit_atom", "https://www.reddit.com/r/%s/new/.rss" % sub, parse_atom),
            ("pullpush", "https://api.pullpush.io/reddit/search/submission/"
                         "?subreddit=%s&size=100&sort=desc" % sub, parse_pullpush),
        ):
            try:
                body = fetch(url)
                items = parser(body)
                newest = max((i[0] for i in items), default=None)
                age_h = ((now - newest).total_seconds() / 3600.0) if newest else None
                attempts.append({"source": label, "items": len(items),
                                 "newest": newest.strftime("%Y-%m-%dT%H:%M:%SZ") if newest else None,
                                 "age_hours": round(age_h, 1) if age_h is not None else None,
                                 "_items": items})
            except Exception as exc:  # noqa: BLE001 - a source outage is data, not a crash
                attempts.append({"source": label, "error": "%s: %s" % (type(exc).__name__, exc)})
        # Prefer the FRESHEST source; keep every attempt on the record.
        live = [a for a in attempts if a.get("age_hours") is not None]
        best = min(live, key=lambda a: a["age_hours"]) if live else None
        report["subs"][sub] = {"attempts": [{k: v for k, v in a.items() if k != "_items"}
                                            for a in attempts]}
        if best and best["age_hours"] <= args.max_age_hours:
            cutoff = now - dt.timedelta(hours=args.window_hours)
            fresh = sorted([i for i in best["_items"] if i[0] >= cutoff], reverse=True)
            report["subs"][sub]["source"] = best["source"]
            report["subs"][sub]["fresh_items"] = [
                {"utc": i[0].strftime("%Y-%m-%dT%H:%M:%SZ"), "title": i[1], "score": i[2]}
                for i in fresh]
            report["usable"].append(sub)

    print("=== FORUM CHANGE DETECTION (change detection only -- never evidence) ===")
    for sub, d in report["subs"].items():
        for a in d["attempts"]:
            if a.get("error"):
                print("  %-11s %-12s ERROR %s" % (sub, a["source"], a["error"]))
            else:
                print("  %-11s %-12s items=%-3s newest=%-20s age=%sh"
                      % (sub, a["source"], a["items"], a["newest"], a["age_hours"]))
        for it in d.get("fresh_items", []):
            print("     %s  %s" % (it["utc"], it["title"][:100]))

    stale = [s for s in subs if s not in report["usable"]]
    out = args.out or os.path.join(ROOT, "data", "forum-change-%s.json" % now.strftime("%Y%m%d"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    report["stale_or_unreadable"] = stale
    with open(out, "w") as fh:
        json.dump(report, fh, indent=1, default=str)
    print("artifact -> %s" % os.path.relpath(out))

    if stale:
        print("VERDICT: STALE — no readable source younger than %gh for: %s"
              % (args.max_age_hours, ", ".join(stale)))
        print("         No forum claim is admissible this run. Do not read these as 'today'.")
        return 3
    print("VERDICT: FRESH — %d of %d subs have items inside the window"
          % (len(report["usable"]), len(subs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
