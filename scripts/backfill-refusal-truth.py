#!/usr/bin/env python3
"""
backfill-refusal-truth.py — fetch settlement truth for the markets we REFUSED.

THE DEFECT THIS REPAIRS
  data/.clob-truth-raw is populated only for markets the bot actually traded. Measured 2026-12-03:
  of 3,496 distinct conditionIds among live-era refusals, 3,460 had NO truth file. Consequence: the
  refusal-counterfactual could settle 18 candidates out of 14,542 rows, so no filter on this book
  has ever been measurable against the population it excludes. A filter that cannot be scored
  against its own refusals is an article of faith.

  The archived CLOB endpoint answers for closed markets and carries tokens[].winner, so the gap is
  fetchable. Probed 4/4 usable before this script was written.

BEHAVIOUR
  - Idempotent and resumable: any conditionId whose file already exists is skipped, so re-running
    after an interruption continues rather than restarting.
  - Paced, with backoff on 429/timeout. Polymarket's gamma endpoint has been aggressive about rate
    limits on this host, so failures are counted and never fabricated: a market is written only when
    the response actually parses.
  - Atomic writes (tmp + rename) so a killed run cannot leave a half-file that later reads as truth.
  - Writes data/refusal-truth-backfill.json with counts, so the result of a run is an artifact and
    not a claim in a chat message.

USAGE
  python3 scripts/backfill-refusal-truth.py                # full backfill
  python3 scripts/backfill-refusal-truth.py --limit 200    # bounded probe
  python3 scripts/backfill-refusal-truth.py --pace 0.5     # gentler on 429s
"""
import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "prisma", "dev.db")
TRUTH_DIR = os.path.join(ROOT, "data", ".clob-truth-raw")
OUT = os.path.join(ROOT, "data", "refusal-truth-backfill.json")
LIVE_ERA_MS = 1793000000000
UA = "copybot-research/1.0 (+refusal-truth-backfill)"


def missing_cids():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = con.execute(
        """SELECT DISTINCT o.conditionId cid
           FROM DecisionJournal d JOIN ObservedTrade o ON o.id = d.observedTradeId
           WHERE COALESCE(d.isDemo,0)=0 AND d.decision <> 'copy'
             AND d.priceAtDecision IS NOT NULL AND d.createdAt >= ?
             AND o.conditionId IS NOT NULL""",
        (LIVE_ERA_MS,),
    ).fetchall()
    con.close()
    have = set(os.listdir(TRUTH_DIR)) if os.path.isdir(TRUTH_DIR) else set()
    return [r[0] for r in rows if f"{r[0]}.json" not in have]


def fetch(cid, timeout=25):
    url = f"https://clob.polymarket.com/markets/{cid}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as fh:
        return json.load(fh)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pace", type=float, default=0.33)
    ap.add_argument("--max-fail", type=int, default=60)
    args = ap.parse_args()

    os.makedirs(TRUTH_DIR, exist_ok=True)
    todo = missing_cids()
    if args.limit:
        todo = todo[: args.limit]
    total = len(todo)
    print(f"to fetch: {total:,}  pace {args.pace}s  -> ~{total*args.pace/60:.0f} min", flush=True)
    if total == 0:
        print("nothing missing", flush=True)
        return 0

    t0 = time.time()
    written = failed = notclosed = 0
    consecutive_fail = 0
    failures = []

    for i, cid in enumerate(todo, 1):
        try:
            j = fetch(cid)
            if not isinstance(j, dict):
                raise ValueError("non-dict response")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                # Respect the limiter: back off hard, then retry this one once.
                time.sleep(5.0 + args.pace)
                try:
                    j = fetch(cid)
                except Exception as e2:
                    failed += 1
                    failures.append({"cid": cid, "error": f"429 then {type(e2).__name__}"})
                    consecutive_fail += 1
                    if consecutive_fail >= args.max_fail:
                        print(f"ABORT: {consecutive_fail} consecutive failures", flush=True)
                        break
                    continue
            else:
                failed += 1
                failures.append({"cid": cid, "error": f"HTTP {e.code}"})
                consecutive_fail += 1
                if consecutive_fail >= args.max_fail:
                    print(f"ABORT: {consecutive_fail} consecutive failures", flush=True)
                    break
                time.sleep(args.pace)
                continue
        except Exception as e:
            failed += 1
            failures.append({"cid": cid, "error": f"{type(e).__name__}: {e}"})
            consecutive_fail += 1
            if consecutive_fail >= args.max_fail:
                print(f"ABORT: {consecutive_fail} consecutive failures", flush=True)
                break
            time.sleep(args.pace)
            continue

        consecutive_fail = 0
        if not j.get("closed"):
            notclosed += 1
            # Still record it: an open market's truth is false today and true later, and skipping the
            # write would make the market permanently invisible to the counterfactual.
        path = os.path.join(TRUTH_DIR, f"{cid}.json")
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(j, fh)
        os.replace(tmp, path)
        written += 1

        if i % 100 == 0 or i == total:
            el = time.time() - t0
            rate = i / el if el else 0
            eta = (total - i) / rate / 60 if rate else 0
            print(f"  {i:,}/{total:,}  written={written:,} failed={failed:,} open={notclosed:,}  "
                  f"{rate:.1f}/s  eta {eta:.0f} min", flush=True)
        time.sleep(args.pace)

    payload = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generator": "scripts/backfill-refusal-truth.py",
        "reason": ("data/.clob-truth-raw covered only traded markets; 3,460 of 3,496 distinct "
                   "conditionIds among live-era refusals had no truth file, which made every "
                   "admission filter unmeasurable against the population it excludes."),
        "attempted": total,
        "written": written,
        "failed": failed,
        "written_but_not_closed": notclosed,
        "elapsed_s": round(time.time() - t0, 1),
        "failures_sample": failures[:25],
    }
    with open(OUT, "w") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    print(f"\nwrote {os.path.relpath(OUT, ROOT)}  |  written={written:,} failed={failed:,}", flush=True)
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main())
