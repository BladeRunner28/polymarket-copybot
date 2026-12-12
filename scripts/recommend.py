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
# The OTHER store holding the same asks. This file used to be written blind to it, so `--list`
# could print an ask as pending that the operator had already approved on the page
# (card recommend-list-inbox-store-divergence, measured 2026-12-11).
STORE = os.path.join(ROOT, "data", "approvals.json")
DECIDED = ("approved", "declined")

VALID_LANES = {"A", "B", "R"}
# A = changes what the bot decides or how much it risks (proposal only, never auto-applied)
# B = instrument repair (fix, verify, commit, no ask)
# R = research / repo adoption / "should we run this read" — read-only investigation


def load(path: str = None) -> list[dict]:
    path = path or INBOX
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as fh:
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


def save(recs: list[dict], path: str = None) -> None:
    path = path or INBOX
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(tmp, path)


def load_store(path: str = None) -> dict:
    """The approvals store, keyed by item id. A missing store is empty; an unreadable one WARNS.

    Silence would be the wrong default here: a listing that cannot see the store would print every
    row as pending and call that reconciled.
    """
    path = path or STORE
    try:
        with open(path, encoding="utf-8") as fh:
            items = json.load(fh).get("items") or []
    except FileNotFoundError:
        return {}
    except Exception as exc:
        print(f"WARN: approvals store unreadable ({exc}) -- this listing CANNOT reconcile",
              file=sys.stderr)
        return {}
    return {str(i["id"]): i for i in items if isinstance(i, dict) and i.get("id")}


def store_twin(store: dict, rid: str):
    """The store item that carries the SAME ask as inbox row `rid`.

    Three keys, in order of strength: the store's own id namespace (`apr-<rid>`), the source id the
    intake stamps on an inbox/research item (`refId`), and the link it stamps when a roadmap card and
    an inbox raise share one ask (`inboxId`).
    """
    if not rid:
        return None
    if f"apr-{rid}" in store:
        return store[f"apr-{rid}"]
    for it in store.values():
        if str(it.get("refId") or "") == rid or str(it.get("inboxId") or "") == rid:
            return it
    return None


def reconcile_rows(inbox_path: str = None, store_path: str = None) -> list[dict]:
    """One row per inbox ask, carrying BOTH stores' states and the effective one.

    EFFECTIVE RULE: a decided ask is decided. If either store says approved/declined the answer
    exists, so it is printed decided and the stale side is named. Only an ask that is pending on
    both sides may print as pending — the probe this repair was specified with.
    """
    store = load_store(store_path)
    rows = []
    for r in load(inbox_path):
        rid = str(r.get("id") or "")
        twin = store_twin(store, rid)
        inbox_state = str(r.get("state") or "pending")
        page_state = str(twin.get("status") or "") if twin else ""
        if inbox_state in DECIDED:
            effective, witness = inbox_state, "inbox"
        elif page_state in DECIDED:
            effective, witness = page_state, "store"
        else:
            effective, witness = inbox_state, "both"
        rows.append({"rec": r, "twin": twin, "inbox": inbox_state,
                     "page": page_state or "absent", "effective": effective, "witness": witness})
    return rows


def reconcile(inbox_path: str = None, store_path: str = None, apply: bool = True):
    """Write the store's decision back into the inbox rows it already decided.

    One direction only: the inbox may be repaired from data/approvals.json, never the reverse. The
    store is written by scripts/approvals-intake.py and decided by /approvals/decide; a CLI that
    rewrote it would be a second writer of the operator's answers.
    Returns (repaired, still_diverge).
    """
    rows = reconcile_rows(inbox_path, store_path)
    repaired, blocked = 0, []
    for row in rows:
        # The reverse shape (inbox decided, store still pending) is a divergence even though the
        # effective state already reads decided: the PAGE would keep offering an answered ask.
        if row["effective"] == row["inbox"] and not (
                row["inbox"] in DECIDED and row["page"] == "pending"):
            continue
        if row["witness"] == "store":
            if apply:
                rec = row["rec"]
                rec["state"] = row["page"]
                rec["decided"] = (row["twin"] or {}).get("decidedAt")
                rec["decided_note"] = "reconciled from data/approvals.json"
                if not rec.get("choice") and (row["twin"] or {}).get("choice"):
                    rec["choice"] = row["twin"]["choice"]
            repaired += 1
            print(f"repaired: {row['rec'].get('id')} inbox {row['inbox']} -> {row['page']} "
                  f"(approvals.json decided {(row['twin'] or {}).get('decidedAt')})")
        else:
            blocked.append(row["rec"].get("id"))
            print(f"NEEDS THE PAGE: {row['rec'].get('id')} inbox says {row['inbox']}, "
                  f"approvals.json says {row['page']} -- the store is written by "
                  f"scripts/approvals-intake.py, not from here")
    if apply and repaired:
        # Save the MUTATED row objects, not a re-read of the file: re-reading would write the
        # un-repaired state straight back over the repair.
        save([row["rec"] for row in rows], inbox_path)
    return repaired, len(blocked)


def selftest() -> int:
    """Falsify the two directions on throwaway files. Card recommend-list-inbox-store-divergence.

    The failure this proves is narrow and was live: a pending inbox line for an ask the store had
    already approved. The reverse (inbox decided, page pending) is the dangerous one and is asserted
    to be REPORTED, never silently repaired into either store.
    """
    import shutil

    tmp = tempfile.mkdtemp(prefix="rec-selftest-")
    inbox = os.path.join(tmp, "inbox.jsonl")
    store = os.path.join(tmp, "approvals.json")
    fails = []

    def check(name, cond, detail=""):
        print(("PASS " if cond else "FAIL ") + name + (f" -- {detail}" if detail and not cond else ""))
        if not cond:
            fails.append(name)

    rows = [
        # 1. store decided, inbox stale pending  (the measured live shape)
        {"id": "stale", "state": "pending", "lane": "A", "title": "t", "source": "s", "requested": "r"},
        # 2. inbox decided, store still pending  (the dangerous reverse)
        {"id": "reverse", "state": "approved", "lane": "A", "title": "t", "source": "s", "requested": "r"},
        # 3. pending on both sides -> may print pending
        {"id": "live", "state": "pending", "lane": "B", "title": "t", "source": "s", "requested": "r"},
        # 4. linked by inboxId to a store item under a DIFFERENT store id
        {"id": "linked", "state": "pending", "lane": "A", "title": "t", "source": "s", "requested": "r"},
        # 5. no store item at all
        {"id": "orphan", "state": "pending", "lane": "R", "title": "t", "source": "s", "requested": "r"},
    ]
    with open(inbox, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    with open(store, "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "items": [
            {"id": "apr-stale", "status": "approved", "decidedAt": "2026-12-09T15:24:07.349Z",
             "source": "roadmap:stale", "choice": "a"},
            {"id": "apr-reverse", "status": "pending", "source": "roadmap:reverse"},
            {"id": "apr-live", "status": "pending", "source": "roadmap:live"},
            {"id": "apr-linked", "status": "approved", "decidedAt": "2026-12-10T00:00:00Z",
             "source": "roadmap:linked", "inboxId": "linked"},
        ]}, fh)

    got = {x["rec"]["id"]: x for x in reconcile_rows(inbox, store)}
    check("stale inbox line reads the store's decision, not pending",
          got["stale"]["effective"] == "approved" and got["stale"]["witness"] == "store",
          str(got["stale"]))
    check("reverse shape reads decided (inbox), never pending",
          got["reverse"]["effective"] == "approved" and got["reverse"]["witness"] == "inbox")
    check("an ask pending on both sides still prints pending", got["live"]["effective"] == "pending")
    check("inboxId link is followed when the store id differs",
          got["linked"]["effective"] == "approved" and (got["linked"]["twin"] or {}).get("id") == "apr-linked")
    check("an ask with no store item is not invented", got["orphan"]["page"] == "absent")
    check("--state pending filter excludes every decided ask",
          sorted(x["rec"]["id"] for x in reconcile_rows(inbox, store) if x["effective"] == "pending")
          == ["live", "orphan"])

    repaired, blocked = reconcile(inbox, store, apply=True)
    check("reconcile repairs exactly the store-decided line", repaired == 2, f"repaired={repaired}")
    check("reconcile refuses to write the store and says so", blocked == 1, f"blocked={blocked}")
    after = {r["id"]: r for r in load(inbox)}
    check("repaired line is DECIDED on disk", after["stale"]["state"] == "approved")
    check("repaired line carries the store's clock and choice",
          after["stale"]["decided"] == "2026-12-09T15:24:07.349Z" and after["stale"]["choice"] == "a")
    check("reverse line was NOT silently rewritten", after["reverse"]["state"] == "approved")
    check("pending line untouched", after["live"]["state"] == "pending")
    check("reconcile is idempotent", reconcile(inbox, store, apply=True) == (0, 1))
    shutil.rmtree(tmp, ignore_errors=True)

    print(f"\nselftest: {len(fails)} failing")
    return 1 if fails else 0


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
    ap.add_argument("--list", action="store_true",
                    help="list inbox contents, reconciled against data/approvals.json")
    ap.add_argument("--state", default="",
                    help="with --list: filter by EFFECTIVE state (pending|approved|declined)")
    ap.add_argument("--reconcile", action="store_true",
                    help="repair inbox lines the approvals store has already decided (exit 3 if a "
                         "divergence survives); never writes the store")
    ap.add_argument("--selftest", action="store_true",
                    help="prove the reconciliation in both directions on throwaway fixtures")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    if args.list:
        rows = reconcile_rows()
        if args.state:
            rows = [x for x in rows if x["effective"] == args.state]
        if not rows:
            print("inbox: empty" + (f" (state={args.state})" if args.state else ""))
            return 0
        for x in rows:
            r = x["rec"]
            print(f"[{x['effective']}] {r.get('id')} {r.get('lane')} {r.get('title')}")
            print(f"        source: {r.get('source')}  requested: {r.get('requested')}")
            if x["inbox"] == "pending" and x["page"] in DECIDED:
                twin = x["twin"] or {}
                when = twin.get("decidedAt") or "unknown"
                print(f"        STORES DIVERGE: approvals.json says {x['page']} at {when}; this inbox "
                      f"line is STALE -> recommend.py --reconcile")
            elif x["inbox"] in DECIDED and x["page"] == "pending":
                print("        STORES DIVERGE: the inbox row is decided but the approvals PAGE still "
                      "shows it pending (decided outside the page) -- decide it there or the page "
                      "keeps offering it")
            elif x["inbox"] in DECIDED and x["page"] == "absent":
                print("        note: no store item carries this ask (source-only decision)")
        inbox_pending = sum(1 for x in rows if x["inbox"] == "pending")
        store_pending = sum(1 for x in rows if x["page"] == "pending")
        eff_pending = sum(1 for x in rows if x["effective"] == "pending")
        diverge = sum(1 for x in rows if x["effective"] != x["inbox"]
                      or (x["inbox"] in DECIDED and x["page"] == "pending"))
        verdict = "RECONCILES" if diverge == 0 else f"DIVERGES ({diverge})"
        print(f"\n{len(rows)} item(s)")
        print(f"reconcile: inbox says {inbox_pending} pending / approvals.json says {store_pending} "
              f"pending over these {len(rows)} asks / effective {eff_pending} pending -> {verdict}")
        return 0

    if args.reconcile:
        repaired, blocked = reconcile()
        print(f"reconcile: {repaired} inbox line(s) repaired, {blocked} awaiting the page's own writer")
        # Exit 3 while a divergence survives, so a caller can gate on it; 0 when the two stores agree.
        return 3 if blocked else 0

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
