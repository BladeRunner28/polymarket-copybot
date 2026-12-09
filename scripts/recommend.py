#!/usr/bin/env python3
"""recommend.py — the single entry point ANY job uses to raise a recommendation.

Every producer (cron agent jobs, research briefs, audits, manual work) calls this instead of
putting an ask in prose. `approvals-intake.py` reads the inbox it writes, so anything raised here
appears on http://<host>:3013/approvals and is decidable there.

  raise:  recommend.py --source copybot-btc-convergence-read --lane R \
              --title "..." --proposal "..." [--evidence ".."] [--revert ".."] [--ref ".."] \
              [--option "a|do X" --option "b|do Y"]

A PICK-shaped ask (an answer that is one of N options, e.g. "PICK (a) or (b)") MUST declare its
options with --option, one flag per option. Without them the approvals page can only offer a single
Approve, and a click records "approved" for a question nobody answered — the store is sticky, so the
ask is then dead-ended (measured 2026-12-06: two such items had been dead since 11-29 and 12-03).
With them the page renders one button per option and src/app/approvals/decide refuses an approval
that names none. Bare string options are also accepted (key = label).

  list:   recommend.py --list [--state pending]

Idempotent: the id is derived from (source, title, ref), so re-raising the same ask is a no-op and
a job that runs hourly cannot flood the queue. Re-raising a DECIDED item never reopens it.

Storage: data/recommendation-inbox.jsonl (one JSON object per line, UTF-8, append-mostly).
The decide route in src/app/approvals rewrites lines in place under an atomic temp+rename.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import os
import sys
import tempfile
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INBOX = os.path.join(ROOT, "data", "recommendation-inbox.jsonl")

VALID_LANES = {"A", "B", "R"}
# A = changes what the bot decides or how much it risks (proposal only, never auto-applied)
# B = instrument repair (fix, verify, commit, no ask)
# R = research / repo adoption / "should we run this read" — read-only investigation


def load() -> list[dict]:
    if not os.path.exists(INBOX):
        return []
    out = []
    with open(INBOX, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                # A corrupt line must not take the queue down; skip it and keep the rest.
                continue
    return out


def save(recs: list[dict]) -> None:
    os.makedirs(os.path.dirname(INBOX), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(INBOX))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(tmp, INBOX)


def stable_id(source: str, title: str, ref: str) -> str:
    h = hashlib.sha256(f"{source}\x00{title}\x00{ref}".encode()).hexdigest()
    return "rec-" + h[:12]


def main() -> int:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--source", help="producing job or component, e.g. copybot-tuning-review-daily")
    ap.add_argument("--lane", default="R", help="A | B | R (default R)")
    ap.add_argument("--title", help="one-line ask, shown in the queue")
    ap.add_argument("--proposal", help="what would be done")
    ap.add_argument("--evidence", default="", help="measured basis: population, clock, level")
    ap.add_argument("--revert", default="", help="how to undo")
    ap.add_argument("--ref", default="", help="pointer to a card/draft/artifact")
    ap.add_argument(
        "--rec-id",
        default="",
        help="override the derived id. Use the ROADMAP CARD id when the ask is that card's: the "
             "approval gate matches a card to a store item only by id (apr-<card-id>) or by an "
             "18-char shared prefix, so a hash id leaves the ask printed on the queue with NO "
             "buttons to answer it (PENDING-NO-ITEM, 2026-12-09).",
    )
    ap.add_argument(
        "--option",
        action="append",
        default=[],
        metavar="KEY|LABEL",
        help="repeatable: declares this ask a PICK. One per option, e.g. --option 'a|raise the budget'",
    )
    ap.add_argument("--list", action="store_true", help="list inbox contents")
    ap.add_argument("--state", default="", help="with --list: filter by state")
    args = ap.parse_args()

    if args.list:
        recs = load()
        if args.state:
            recs = [r for r in recs if str(r.get("state")) == args.state]
        if not recs:
            print("inbox: empty" + (f" (state={args.state})" if args.state else ""))
            return 0
        for r in recs:
            print(f"[{r.get('state')}] {r.get('id')} {r.get('lane')} {r.get('title')}")
            print(f"        source: {r.get('source')}  requested: {r.get('requested')}")
        print(f"\n{len(recs)} item(s)")
        return 0

    missing = [f for f in ("source", "title", "proposal") if not getattr(args, f)]
    if missing:
        print(f"recommend.py: missing required --{' --'.join(missing)}", file=sys.stderr)
        return 2
    if args.lane not in VALID_LANES:
        print(f"recommend.py: --lane must be one of {sorted(VALID_LANES)}", file=sys.stderr)
        return 2

    recs = load()
    rid = args.rec_id.strip() or stable_id(args.source, args.title, args.ref)
    if args.rec_id:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,60}", rid):
            print("recommend.py: --rec-id must be a lowercase slug (a-z, 0-9, -)", file=sys.stderr)
            return 2
        if any(r.get("id") == rid and r.get("title") != args.title for r in recs):
            print(f"recommend.py: --rec-id {rid} is already used by another ask", file=sys.stderr)
            return 2
    for r in recs:
        if r.get("id") == rid:
            # Never reopen a decided item; never duplicate a pending one.
            if args.option and r.get("state") == "pending" and not r.get("options"):
                # A PENDING ask gaining its option list is not a reopened decision — its state is
                # unchanged. Without this the first raise (prose only) could never become
                # answerable, which is the defect --option exists to fix.
                r["options"] = list(args.option)
                save(recs)
                print(f"updated: {rid} (state=pending, options now declared)")
                return 0
            print(f"unchanged: {rid} (state={r.get('state')})")
            return 0

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    recs.append({
        "id": rid,
        "source": args.source,
        "lane": args.lane,
        "title": args.title,
        "proposal": args.proposal,
        "evidence": args.evidence,
        "revert": args.revert,
        "ref": args.ref,
        "state": "pending",
        "requested": now,
        "decided": None,
        "decided_note": None,
        "attempt": 0,
        "options": list(args.option),
    })
    save(recs)
    print(f"raised: {rid} ({args.lane}) {args.title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
