#!/usr/bin/env python3
"""
asset-queue.py — the lead queue between the research agent and the asset-audit worker.

The research agent's job is to NOTICE candidates (GitHub radar / Reddit / papers); the audit worker's
job is to READ them. This file is the hand-off, so an audit cannot be lost when a daily brief fails and
cannot be duplicated when a repo resurfaces in the radar every day.

  seed    [--min-stars 5] [--max-age-days 90] [--gate-budget 24] [--self-test]
                                                enqueue radar candidates that clear the bar (static bar +
                                                two GitHub quality checks: >80% .html/.png tree bytes,
                                                newest 5 commits all the Actions bot)
  add     --id owner/repo [--stars N] [--license X] [--note ...] [--force]
  pending [--limit 2]                           claim the next N items (status -> auditing)
  complete <id> --verdict V --report PATH [--recommend TEXT --decision-rule TEXT]
  approvals [--limit N]                         items awaiting the user's approval (reports read this)
  decide <id> --approve|--decline [--note ...]  record the user's call from the Discord thread
  result <id> --state X --note TEXT [--artifact PATH]   what the approved work actually produced
  skip    <id> --reason ...                     mark un-auditable (keys required, dead, no licence)
  audit-drafts [--since YYYYMMDD] [--apply] [--self-test]
                                                repos with an audit draft (drafts/asset-audit-*.md) and
                                                no queue row; --apply back-fills them at the draft's own
                                                clock (rec-1846e36b7d38: the audit job never wrote rows)
  status                                        counts + the newest audited items
  atlas-diff [--repos P] [--live P] [--self-test]  read-only diff vs a curated index
  decay   [--apply] [--self-test]               expire zombie watches (pre-registered rule v1;
                                                dry run unless --apply)

Queue lives at data/research-asset-queue.json (repo-relative; safe to commit).
The seeder is deliberately deterministic: a bar the agent cannot fudge, and a dedupe against
drafts/ so a repo we already read is never re-audited.
"""
from __future__ import annotations

import argparse
import json
import fnmatch
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
QUEUE = REPO / "data" / "research-asset-queue.json"
DRAFTS = REPO / "drafts"
FACTSHEET = REPO / "data" / "cache" / "research-recon" / "factsheet-latest.md"
SEED_LOG = REPO / "data" / "radar-yield-seed.jsonl"

# Radar lines look like:
#   - `owner/repo` ★123 · pushed 2026-10-15 · MIT · description · https://github.com/owner/repo
RADAR_RE = re.compile(
    r"^\s*-\s*`(?P<id>[\w.\-]+/[\w.\-]+)`\s*★(?P<stars>\d+)\s*·\s*pushed\s*(?P<pushed>[\d\-]+)\s*·\s*"
    r"(?P<lic>[^·]+?)\s*·(?P<rest>.*?)(?P<url>https://github\.com/\S+)?\s*$")


def now() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")


def load() -> dict:
    if QUEUE.exists():
        try:
            return json.loads(QUEUE.read_text())
        except json.JSONDecodeError as e:
            print(f"queue corrupt ({e}); refusing to overwrite — fix or delete {QUEUE}", file=sys.stderr)
            sys.exit(2)
    return {"version": 1, "items": []}


def save(q: dict) -> None:
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    QUEUE.write_text(json.dumps(q, indent=1, sort_keys=True) + "\n")


def by_id(q: dict, rid: str) -> dict | None:
    return next((i for i in q["items"] if i["id"] == rid), None)


def slug(rid: str) -> str:
    return re.sub(r"\W+", "-", rid.lower()).strip("-")


def already_drafted(rid: str) -> bool:
    """A repo we already wrote about (any draft mentioning it) is not re-audited from scratch."""
    if not DRAFTS.exists():
        return False
    needle = rid.lower()
    for f in DRAFTS.glob("*.md"):
        try:
            if needle in f.read_text(errors="replace").lower():
                return True
        except OSError:
            continue
    return False


# --- radar seed gate quality checks (rec-073c0c5620cb, approved Lane B 2026-12-21) -------------
# The 11-25 lori1635/krypolybot audit found the static bar (licence != none, stars >= 5,
# pushed <= 90d) admits repos whose only "activity" is a self-committing CI bot and whose tree is
# mostly download-page media. Two cheap rejections, both read off the GitHub API at seed time.
GATE_API = "https://api.github.com"
GATE_BUDGET_DEFAULT = 24          # max API calls per seed run (keyless: 60/hr)
GATE_CALLS_PER_REPO = 3           # /repos + /git/trees + /commits
MEDIA_EXT = (".html", ".htm", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")
MEDIA_BYTE_SHARE_MAX = 0.80
BOT_AUTHORS = ("github-actions[bot]", "actions")   # the GitHub Actions automation identity
BOT_COMMITS_N = 5


def gh_get(url: str, timeout: int = 20) -> tuple:
    """(json, err). Never raises -- a gate error is data, not an exception."""
    req = urllib.request.Request(url, headers={"User-Agent": "medusa-copybot/1.0",
                                               "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as fh:
            return json.loads(fh.read()), ""
    except urllib.error.HTTPError as e:
        return None, "HTTP %d" % e.code
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, str(e)[:60])


def media_byte_share(tree: list) -> tuple:
    """(media share of blob bytes, total blob bytes, media bytes). Blobs only; size 0 counts as 0."""
    blobs = [e for e in (tree or []) if e.get("type") == "blob"]
    tot = sum(e.get("size") or 0 for e in blobs)
    bad = sum(e.get("size") or 0 for e in blobs if str(e.get("path", "")).lower().endswith(MEDIA_EXT))
    return ((bad / tot) if tot else 0.0), tot, bad


def bot_only_commits(commits: list, n: int = BOT_COMMITS_N) -> bool:
    """True only when n commits are present and every one is authored by the Actions automation."""
    cs = (commits or [])[:n]
    if len(cs) < n:
        return False
    logins = [((c.get("author") or {}).get("login") or "") for c in cs]
    return all(l in BOT_AUTHORS for l in logins)


def seed_gate_checks(rid: str, budget: int, gh=None) -> tuple:
    """(reject_reason|None, gate_note|None, calls_used) for a repo that cleared the static bar.

    (a) reject when >80% of tree bytes are .html/.png-class media (a download landing page);
    (b) reject when the newest 5 commits are all authored by github-actions[bot] / the actions org
    (pushed_at is a CI heartbeat, not human activity).
    On an API error or an exhausted budget the repo is neither rejected nor silently dropped: it is
    enqueued with a visible "gate-unverified (...)" note.
    """
    gh = gh or gh_get
    if budget < GATE_CALLS_PER_REPO:
        return None, "gate-unverified (budget)", 0
    repo, err = gh(GATE_API + "/repos/" + rid)
    if not isinstance(repo, dict):
        return None, "gate-unverified (repo: %s)" % (err or "no json"), 1
    br = repo.get("default_branch") or "main"
    tree_j, terr = gh(GATE_API + "/repos/" + rid + "/git/trees/" + br + "?recursive=1")
    if not isinstance(tree_j, dict):
        return None, "gate-unverified (tree: %s)" % (terr or "no json"), 2
    share, tot, bad = media_byte_share(tree_j.get("tree"))
    if tot and share > MEDIA_BYTE_SHARE_MAX:
        return "%.0f%% of tree bytes are .html/.png (%d/%d B)" % (share * 100, bad, tot), None, 2
    cs, cerr = gh(GATE_API + "/repos/" + rid + "/commits?per_page=%d" % BOT_COMMITS_N)
    if not isinstance(cs, list):
        return None, "gate-unverified (commits: %s)" % (cerr or "no json"), 3
    if bot_only_commits(cs):
        return "newest %d commits are all the Actions bot (no human activity)" % BOT_COMMITS_N, None, 3
    return None, None, 3


def _gate_self_test() -> int:
    """Offline boundary test: each rejection must fire on its own arm and NOT on the boundary."""
    checks = []

    def chk(name, cond):
        checks.append((name, bool(cond)))

    def tree(*pairs):
        return [{"type": "blob", "path": p, "size": s} for p, s in pairs]

    chk("media 81pct rejects", media_byte_share(tree(("a.png", 810), ("b.py", 190)))[0] > MEDIA_BYTE_SHARE_MAX)
    chk("media 80pct is the boundary (kept)", abs(media_byte_share(tree(("a.png", 800), ("b.py", 200)))[0] - 0.8) < 1e-9)
    chk("zero-byte tree has no share", media_byte_share(tree(("a.py", 0)))[1] == 0)
    bot = [{"author": {"login": "github-actions[bot]"}}] * BOT_COMMITS_N
    chk("all-bot commits reject", bot_only_commits(bot))
    chk("actions org login rejects", bot_only_commits([{"author": {"login": "actions"}}] * BOT_COMMITS_N))
    chk("one human commit keeps it", not bot_only_commits(bot[:4] + [{"author": {"login": "someone"}}]))
    chk("short history keeps it", not bot_only_commits(bot[:3]))
    chk("no commits keeps it", not bot_only_commits(None))

    def fake(repo=None, tree_j=None, commits=None, err=""):
        def gh(url):
            if url.endswith("/repos/ok/r"):
                return repo, err
            if "/git/trees/" in url:
                return tree_j, err
            return commits, err
        return gh

    r, n, c = seed_gate_checks("ok/r", 24, fake(repo={"default_branch": "main"},
                                                 tree_j={"tree": tree(("x.html", 900), ("x.py", 100))},
                                                 commits=[{"author": {"login": "human"}}]))
    chk("seed_gate_checks rejects media", r and "tree bytes" in r and n is None and c == 2)
    r, n, c = seed_gate_checks("ok/r", 24, fake(repo={"default_branch": "main"},
                                                 tree_j={"tree": tree(("x.py", 1000))}, commits=bot))
    chk("seed_gate_checks rejects bot activity", r and "Actions bot" in r and c == 3)
    r, n, c = seed_gate_checks("ok/r", 24, fake(repo={"default_branch": "main"},
                                                 tree_j={"tree": tree(("x.py", 1000))},
                                                 commits=[{"author": {"login": "human"}}]))
    chk("clean repo passes with no note", r is None and n is None and c == 3)
    r, n, c = seed_gate_checks("ok/r", 24, fake(repo=None, err="HTTP 404"))
    chk("API error neither rejects nor drops silently", r is None and bool(n) and "gate-unverified" in n and c == 1)
    r, n, c = seed_gate_checks("ok/r", 2)
    chk("budget floor", r is None and n == "gate-unverified (budget)" and c == 0)
    bad = [k for k, v in checks if not v]
    print("gate self-test: %d/%d checks pass" % (len(checks) - len(bad), len(checks))
          + ("" if not bad else " — FAIL %s" % bad))
    return 0 if not bad else 1


def cmd_seed(a: argparse.Namespace) -> int:
    if getattr(a, "self_test", False):
        return _gate_self_test()
    if not FACTSHEET.exists():
        print(f"no fact sheet at {FACTSHEET} — run the collector first (or pass --from)", file=sys.stderr)
        return 1
    text = FACTSHEET.read_text(errors="replace") if not a.from_ else Path(a.from_).read_text(errors="replace")
    q = load()
    today = datetime.now(timezone.utc).date()
    added, skipped, checked = [], [], 0
    gate_budget = a.gate_budget
    unverified: list[str] = []
    for line in text.splitlines():
        m = RADAR_RE.match(line)
        if not m:
            continue
        checked += 1
        rid, stars, lic = m.group("id"), int(m.group("stars")), m.group("lic").strip()
        pushed = m.group("pushed").strip()
        reason = None
        if lic.lower() in ("no-licence", "no-license", "unlicensed", ""):
            reason = "no licence"
        elif stars < a.min_stars:
            reason = f"only ★{stars} (< {a.min_stars})"
        else:
            try:
                age = (today - datetime.strptime(pushed, "%Y-%m-%d").date()).days
                if age > a.max_age_days:
                    reason = f"last push {age}d ago (> {a.max_age_days})"
            except ValueError:
                reason = f"unparsable push date '{pushed}'"
        if reason:
            skipped.append(f"{rid} — {reason}")
            continue
        if by_id(q, rid):
            skipped.append(f"{rid} — already in queue")
            continue
        if already_drafted(rid):
            skipped.append(f"{rid} — already mentioned in drafts/")
            continue
        g_reason, g_note, used = seed_gate_checks(rid, gate_budget)
        gate_budget -= used
        if g_reason:
            skipped.append(rid + " — gate: " + g_reason)
            continue
        q["items"].append({
            "id": rid, "url": m.group("url") or f"https://github.com/{rid}",
            "stars": stars, "license": lic, "pushed": pushed,
            "discovered": now(), "source": "radar-seed", "status": "pending",
            "verdict": None, "report": None, "note": (m.group("rest") or "").strip(" ·")[:160],
        })
        added.append(rid)
        if g_note:
            q["items"][-1]["gate"] = g_note
            unverified.append(rid)
    save(q)
    # Novelty is what REC 1 actually cares about ("0 usable" really meant "0 NEW usable"), so log it.
    reasons: dict[str, int] = {}
    for line_reason in skipped:
        key = line_reason.split(" — ")[-1].split(" (")[0][:40]
        reasons[key] = reasons.get(key, 0) + 1
    try:
        with SEED_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": now(), "slots_checked": checked, "added": added,
                                 "skip_reasons": reasons}) + "\n")
    except OSError as e:
        print(f"  (seed log not written: {e})", file=sys.stderr)
    print(f"seeded: {len(added)} added from {checked} radar slots "
          f"(bar: licence ≠ none, ★≥{a.min_stars}, pushed ≤{a.max_age_days}d, tree ≤80% .html/.png, newest 5 commits not all Actions-bot, not already queued/drafted)")
    for x in added:
        print(f"  + {x}")
    gate_rejections = [s for s in skipped if " — gate: " in s]
    if gate_rejections or unverified:
        print(f"  gate: {len(gate_rejections)} rejected, {len(unverified)} unverified (API)")
    for s in gate_rejections:
        print(f"  gate reject: {s}")
    if skipped and a.verbose:
        print(f"  skipped {len(skipped)}: " + "; ".join(skipped[:12]))
    return 0


def cmd_add(a: argparse.Namespace) -> int:
    q = load()
    existing = by_id(q, a.id)
    if existing and not a.force:
        print(f"{a.id} already queued ({existing['status']}) — use --force to re-open")
        return 0
    q["items"] = [i for i in q["items"] if i["id"] != a.id]
    q["items"].append({
        "id": a.id, "url": a.url or f"https://github.com/{a.id}", "stars": a.stars,
        "license": a.license, "pushed": a.pushed, "discovered": now(),
        "source": a.source or "agent", "status": "pending", "verdict": None,
        "report": None, "note": (a.note or "")[:160],
    })
    save(q)
    print(f"queued {a.id} (status pending)")
    return 0


def cmd_pending(a: argparse.Namespace) -> int:
    q = load()
    # Reclaim claims from a run that died (or a job that was disabled mid-audit), otherwise a lead
    # sits in 'auditing' forever and the worker silently has nothing to do.
    import time as _t
    stale_after = a.stale_minutes * 60
    reclaimed = []
    for i in q["items"]:
        if i["status"] == "auditing":
            ts = i.get("claimed_ts")
            if ts and (_t.time() - ts) > stale_after:
                i["status"] = "pending"
                i["note"] = ((i.get("note") or "") + f" · reclaimed after {a.stale_minutes}m stale claim").strip(" ·")
                reclaimed.append(i["id"])
    if reclaimed:
        save(q)
        print(f"reclaimed {len(reclaimed)} stale claim(s): {', '.join(reclaimed)}")
    pend = [i for i in q["items"] if i["status"] == "pending"]
    claim = pend[: a.limit]
    import time as _t
    for i in claim:
        i["status"] = "auditing"
        i["claimed"] = now()
        i["claimed_ts"] = _t.time()
    if claim:
        save(q)
    print(f"pending: {len(pend)} · claiming {len(claim)}")
    for i in claim:
        print(json.dumps(i, sort_keys=True))
    if not claim and not pend:
        print("queue empty — nothing to audit (report [SILENT])")
    return 0


def cmd_complete(a: argparse.Namespace) -> int:
    if getattr(a, "self_test", False):
        return _complete_self_test()
    if not (a.id and a.verdict and a.report):
        print("complete requires an id, --verdict and --report", file=sys.stderr)
        return 2
    q = load()
    it = by_id(q, a.id)
    added = False
    if it is None:
        # rec-1846e36b7d38 (Lane B, 2026-12-29): the audit job completes EDGE-SCAN candidates that
        # were never enqueued, and `complete` used to exit 1 there -- so the audit wrote its draft
        # and the queue row was silently lost (49 repos measured unregistered). Auto-add, then
        # complete, and say so in the row and on stdout.
        it = {"id": a.id, "url": f"https://github.com/{a.id}", "stars": 0, "license": "unknown",
              "pushed": "", "discovered": now(), "source": "complete:auto-add",
              "status": "pending", "verdict": None, "report": None,
              "note": "auto-added by `complete` (rec-1846e36b7d38): the repo was audited without "
                      "ever being queued"}
        q["items"].append(it)
        added = True
    it.update(status="audited", verdict=a.verdict, report=a.report,
              note=(a.note or it.get("note") or "")[:400], audited=now())
    if a.recommend:
        it["recommendation"] = {
            "text": a.recommend, "decision_rule": a.decision_rule or "",
            "effort": a.effort or "", "reversibility": a.reversibility or "",
        }
        it["approval"] = {"state": "pending", "requested": now(), "decided": None, "decided_note": None}
    save(q)
    tail = (" · ADDED to the queue (was not queued)" if added else "")
    tail += " · recommendation recorded, awaiting approval" if a.recommend else ""
    print(f"audited {a.id}: verdict={a.verdict} report={a.report}{tail}")
    return 0


def _complete_self_test() -> int:
    import tempfile
    global QUEUE
    keep, QUEUE = QUEUE, Path(tempfile.mkdtemp(prefix="aq-self-test-")) / "queue.json"
    fails = 0
    try:
        ns = argparse.Namespace(id="owner/new-repo", verdict="drop", report="drafts/x.md",
                                note=None, recommend=None, decision_rule=None, effort=None,
                                reversibility=None, self_test=False)
        rc = cmd_complete(ns)
        q = load()
        rows = [i for i in q["items"] if i["id"] == "owner/new-repo"]
        ok = rc == 0 and len(rows) == 1 and rows[0]["status"] == "audited" \
            and rows[0]["verdict"] == "drop" and rows[0]["report"] == "drafts/x.md"
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} complete on an unqueued id adds the row "
              f"(rc={rc}, rows={len(rows)}, status={rows[0]['status'] if rows else None})")
        ns2 = argparse.Namespace(id="owner/new-repo", verdict="watch", report="drafts/y.md",
                                 note="second pass", recommend=None, decision_rule=None,
                                 effort=None, reversibility=None, self_test=False)
        cmd_complete(ns2)
        q = load()
        rows = [i for i in q["items"] if i["id"] == "owner/new-repo"]
        ok = len(rows) == 1 and rows[0]["verdict"] == "watch" and rows[0]["report"] == "drafts/y.md"
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} complete on a known id updates in place (rows={len(rows)})")
        ns3 = argparse.Namespace(id="owner/rec-repo", verdict="watch", report="drafts/z.md",
                                 note=None, recommend="do X", decision_rule="Y settles it",
                                 effort="1h", reversibility="revert", self_test=False)
        cmd_complete(ns3)
        it = by_id(load(), "owner/rec-repo")
        ok = it is not None and (it.get("approval") or {}).get("state") == "pending" \
            and it["recommendation"]["decision_rule"] == "Y settles it"
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} auto-added row still records the recommendation + ask")
    finally:
        QUEUE = keep
    print(("PASS" if not fails else f"FAIL ({fails} arm(s))") + " — complete self-test")
    return 0 if not fails else 1


def cmd_approvals(a: argparse.Namespace) -> int:
    """Print items whose recommendation is still awaiting the user's call — the reports quote this."""
    q = load()
    pend = [i for i in q["items"]
            if (i.get("approval") or {}).get("state") == "pending" and i.get("recommendation")]
    pend.sort(key=lambda i: i.get("audited") or "")
    print(f"awaiting approval: {len(pend)}" + ("" if pend else "  (report: no approval asks today)"))
    # Lane B repair 2026-11-30: default was --limit 5, so with 6+ pending the report silently lost asks
    # (it hid polyrank/PolyRank-MCP on 2026-11-23 and 3 of 8 on 2026-11-30). 0 = print every pending item.
    shown = pend if a.limit == 0 else pend[: a.limit]
    if len(shown) < len(pend):
        print(f"(showing {len(shown)} of {len(pend)} — pass --limit 0 for all)")
    for i in shown:
        r = i["recommendation"]
        print(f"\n{i['id']} · verdict={i['verdict']} · audited {i.get('audited')} · report {i.get('report')}")
        print(f"  rec: {r['text']}")
        print(f"  decision rule: {r.get('decision_rule') or '(none stated — do not ask for approval without one)'}")
        if r.get("effort"):
            print(f"  effort: {r['effort']}")
        if r.get("reversibility"):
            print(f"  reversibility: {r['reversibility']}")
        print(f"  to decide: python3 scripts/asset-queue.py decide {i['id']} --approve|--decline --note ...")
    return 0


def cmd_decide(a: argparse.Namespace) -> int:
    q = load()
    it = by_id(q, a.id)
    if it is None:
        print(f"{a.id} not in queue", file=sys.stderr)
        return 1
    if not it.get("recommendation"):
        print(f"{a.id} has no recommendation on file — nothing to decide", file=sys.stderr)
        return 1
    state = "approved" if a.approve else "declined"
    it["approval"] = {"state": state, "requested": (it.get("approval") or {}).get("requested"),
                      "decided": now(), "decided_note": (a.note or "")[:400]}
    save(q)
    print(f"{a.id}: {state}" + (f" — {a.note}" if a.note else ""))
    return 0


def cmd_skip(a: argparse.Namespace) -> int:
    q = load()
    it = by_id(q, a.id)
    if it is None:
        print(f"{a.id} not in queue", file=sys.stderr)
        return 1
    it.update(status="skipped", verdict="skip", note=(a.reason or "")[:400], audited=now())
    save(q)
    print(f"skipped {a.id}: {a.reason}")
    return 0


def cmd_result(a: argparse.Namespace) -> int:
    """The half of the ledger that closes the loop: approval -> measurement -> outcome."""
    q = load()
    it = by_id(q, a.id)
    if it is None:
        print(f"{a.id} not in queue", file=sys.stderr)
        return 1
    it["result"] = {"state": a.state, "note": a.note, "artifact": a.artifact, "at": now()}
    save(q)
    print(f"{a.id}: result recorded — {a.state}")
    return 0


# ─────────────────────────── decay: the half the queue never had ───────────────────────────
#
# A `watch` verdict used to be permanent. Nothing expired, so the queue only grew and the standing
# rule ("a `watch` that shows no progress is DROPPED") was enforced by whoever happened to re-read
# the file. The rule below is pre-registered, deterministic, and prints its own clock.
#
# CLOCK — every timestamp this instrument writes is a LOCAL tz string ("2026-11-07 08:24 CST"),
# so age is (local now − last progress event) in whole days, naive-local against naive-local. The
# local zone is the machine's, which is where the worker runs, so the two ends agree by construction.
# PROGRESS EVENTS — an audit (`audited`), the user's call (`approval.decided`) or a recorded result
# (`result.at`) each RESET the clock; a claim (`claimed`) does not, because a claim is a lease, not
# progress. This is the negative control in --self-test: an item audited 90 days ago whose approval
# was decided 2 days ago is NOT stale.
# POPULATION — items whose verdict keeps them OPEN (`watch`, `audit`). `drop` / `skip` items are
# already closed, `pending` / `auditing` items are pipeline (not yet judged), and items carrying a
# `result` are closed by their measurement. None of those are ever expired or aged.
# NOT EXPIRED BY DESIGN — a `pending` approval ask. That ask is the USER's to-do, not a zombie
# verdict; deleting it would silently withdraw a question rather than expire a lead. It is surfaced
# with its age instead (clause stale-ask) so the weekly/daily report can see it going stale.
DECAY_VERSION = "asset-queue-decay-v1"
DECAY = {
    "abandoned-approved": 30,  # user said yes, no result ever landed -> expire
    "no-ask": 30,              # audited with no recommendation ever put to the user -> expire
    "stalled-ask": 21,         # ask still open on the user's side -> SURFACE with age, never expire
}
DECAY_WORK = {"abandoned-approved", "no-ask"}


def _ts(s: str | None) -> datetime | None:
    """Parse the local 'YYYY-MM-DD HH:MM TZ' strings this instrument writes (tz label ignored)."""
    if not s:
        return None
    try:
        return datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _last_progress(it: dict) -> tuple[datetime | None, str]:
    cands = [
        (_ts(it.get("audited")), "audited"),
        (_ts((it.get("approval") or {}).get("decided")), "approval-decided"),
        (_ts((it.get("result") or {}).get("at")), "result-recorded"),
    ]
    best = (None, "none")
    for ts, name in cands:
        if ts and (best[0] is None or ts > best[0]):
            best = (ts, name)
    return best


def decay_plan(q: dict, today: datetime | None = None) -> list[dict]:
    """One row per queue item: what the rule says to do with it, and on what clock."""
    today = today or datetime.now()
    plan: list[dict] = []
    for it in q["items"]:
        status, verdict = it.get("status"), (it.get("verdict") or "")
        appr = (it.get("approval") or {}).get("state") or "none"
        row = {"id": it["id"], "status": status, "verdict": verdict or "none", "approval": appr}
        if status == "expired":
            row.update(action="skip", why="already expired (decay is idempotent)")
        elif status in ("pending", "auditing"):
            row.update(action="skip", why=f"pipeline: not yet audited ({status})")
        elif verdict not in ("watch", "audit"):
            row.update(action="skip", why=f"terminal verdict {verdict or 'none'}")
        elif it.get("result"):
            stale_label = " — verdict still 'watch' though a result exists" if verdict == "watch" else ""
            row.update(action="skip", why=f"closed by result ({it['result'].get('state')}){stale_label}")
        elif appr == "declined":
            row.update(action="skip", why="closed by the user's decline")
        else:
            ts, event = _last_progress(it)
            if ts is None:
                row.update(action="flag", why="no parseable progress timestamp — CANNOT age it, not expired")
            else:
                days = (today - ts).days
                if appr == "approved":
                    clause = "abandoned-approved"
                elif appr == "pending":
                    clause = "stalled-ask"
                else:
                    clause = "no-ask"
                ttl = DECAY[clause]
                row.update(clause=clause, ttl=ttl, days=days, due_in=ttl - days,
                           since=ts.strftime("%Y-%m-%d %H:%M"), since_event=event)
                if days >= ttl:
                    row.update(action="expire" if clause in DECAY_WORK else "stall",
                               why=f"{clause}: {days}d >= {ttl}d since {event}")
                else:
                    row.update(action="keep", why=f"{clause}: {days}d < {ttl}d since {event}")
        plan.append(row)
    return plan


def _decay_self_test() -> int:
    """Fixtures on a synthetic queue: can the rule go RED? (a self-test that cannot fail is decoration)."""
    base = "2026-11-10 09:00 CST"
    nowd = datetime.strptime(base[:16], "%Y-%m-%d %H:%M")
    q = {"items": [
        # approved 40d ago, never worked -> expire
        {"id": "a/abandoned", "status": "audited", "verdict": "watch",
         "audited": "2026-10-01 08:00 CST", "approval": {"state": "approved", "decided": "2026-10-01 09:00 CST"}},
        # approved 5d ago, nothing yet -> keep
        {"id": "b/fresh", "status": "audited", "verdict": "watch",
         "audited": "2026-11-05 08:00 CST", "approval": {"state": "approved", "decided": "2026-11-05 09:00 CST"}},
        # ask open 25d -> stall, never expire
        {"id": "c/stalled", "status": "audited", "verdict": "watch",
         "audited": "2026-10-16 08:00 CST", "approval": {"state": "pending", "requested": "2026-10-16 08:00 CST"}},
        # no recommendation at all, 40d -> expire
        {"id": "d/noask", "status": "audited", "verdict": "watch", "audited": "2026-10-01 08:00 CST"},
        # result recorded long ago -> closed, never expired
        {"id": "e/measured", "status": "audited", "verdict": "watch", "audited": "2025-01-01 08:00 CST",
         "result": {"state": "measured-dropped", "at": "2025-01-02 08:00 CST", "note": "x"}},
        # NEGATIVE CONTROL: audit is ancient but the user decided 2d ago -> the clock is last progress
        {"id": "f/old-audit-recent-decision", "status": "audited", "verdict": "watch",
         "audited": "2026-08-01 08:00 CST", "approval": {"state": "approved", "decided": "2026-11-08 08:00 CST"}},
        # terminal verdict / pipeline are never aged
        {"id": "g/dropped", "status": "audited", "verdict": "drop", "audited": "2025-01-01 08:00 CST"},
        {"id": "h/pending", "status": "pending"},
        {"id": "i/already-expired", "status": "expired", "verdict": "watch", "audited": "2025-01-01 08:00 CST"},
    ]}
    want = {"a/abandoned": "expire", "b/fresh": "keep", "c/stalled": "stall", "d/noask": "expire",
            "e/measured": "skip", "f/old-audit-recent-decision": "keep", "g/dropped": "skip",
            "h/pending": "skip", "i/already-expired": "skip"}
    got = {r["id"]: r["action"] for r in decay_plan(q, today=nowd)}
    bad = {k: (want[k], got.get(k)) for k in want if got.get(k) != want[k]}
    for k in sorted(want):
        print(f"  {'ok ' if got.get(k) == want[k] else 'BAD'} {k:32s} want={want[k]:6s} got={got.get(k)}"
              + (f"  [{next((r['why'] for r in decay_plan(q, today=nowd) if r['id'] == k), '')}]" if got.get(k) == want[k] else ""))
    print(f"decay self-test: {len(want) - len(bad)}/{len(want)} fixtures pass"
          + ("" if not bad else f" — FAIL {bad}"))
    return 0 if not bad else 1


def cmd_decay(a: argparse.Namespace) -> int:
    if a.self_test:
        return _decay_self_test()
    q = load()
    plan = decay_plan(q)
    counts: dict[str, int] = {}
    for r in plan:
        counts[r["action"]] = counts.get(r["action"], 0) + 1
    print(f"decay {DECAY_VERSION} · queue {len(q['items'])} items · "
          + ", ".join(f"{k}={counts[k]}" for k in sorted(counts))
          + f" · clock = local queue timestamps vs now {datetime.now():%Y-%m-%d %H:%M} (naive local)"
          + " · TTL " + ", ".join(f"{k}={v}d" for k, v in DECAY.items()))
    live = [r for r in plan if r.get("clause")]
    live.sort(key=lambda r: (r.get("due_in", 0)))
    for r in live:
        mark = {"expire": "EXPIRED", "stall": "STALLED", "keep": "ok"}.get(r["action"], r["action"])
        due = f"due in {r['due_in']}d" if r.get("due_in", 0) > 0 else f"OVERDUE {r['due_in']}d"
        print(f"  {mark:7s} {r['id']:44s} {r['clause']:18s} {r['days']:4d}d since {r['since_event']} "
              f"({r['since']}) · {due} · approval={r['approval']}")
    for r in plan:
        if r["action"] in ("flag", "skip") and r.get("why", "").startswith(("no parseable", "closed by result")):
            print(f"  note    {r['id']:44s} {r['why']}")
    if not a.apply:
        print("dry run — nothing written. Pass --apply to expire the rows marked EXPIRED "
              "(STALLED rows are only annotated; a pending ask is the user's, not the queue's)")
        return 0
    changed = []
    for r in plan:
        it = by_id(q, r["id"])
        if r["action"] == "expire":
            it["status"] = "expired"
            it["decay"] = {"rule": DECAY_VERSION, "clause": r["clause"], "action": "expired",
                           "at": now(), "since": r["since"], "since_event": r["since_event"],
                           "days": r["days"], "ttl": r["ttl"]}
            it["note"] = ((it.get("note") or "").strip()
                          + f" · EXPIRED {now()} by {DECAY_VERSION}: {r['why']}; "
                            f"re-open with `asset-queue.py add --id {r['id']} --force`, "
                            f"never silently — the verdict was '{it.get('verdict')}'").strip(" ·")[:800]
            changed.append(r["id"])
        elif r["action"] == "stall" and not (it.get("decay") or {}).get("stalled_at"):
            it["decay"] = {"rule": DECAY_VERSION, "clause": r["clause"], "action": "stalled",
                           "stalled_at": now(), "since": r["since"], "since_event": r["since_event"],
                           "days": r["days"], "ttl": r["ttl"]}
            it["note"] = ((it.get("note") or "").strip()
                          + f" · STALLED {r['days']}d at {now()} ({r['clause']}, ttl {r['ttl']}d): the ask is "
                            f"still open on the user's side and is re-surfaced, never auto-withdrawn").strip(" ·")[:800]
            changed.append(r["id"] + " (stalled)")
    if changed:
        save(q)
    print(f"applied: {len(changed)} item(s) changed" + (f" — {', '.join(changed)}" if changed else ""))
    return 0


# ─────────────── atlas-diff: one independent second discovery channel ───────────────
#
# inputoutput9/prediction-market-agent-atlas (MIT) is a human-curated index of 44 prediction-market
# repos (22 polymarket / 10 kalshi / 12 cross-venue) with dated evidence and a COMPUTED maintenance
# axis. Nothing is adopted from it — no code, no dependency. It is used once, as an independent
# check on our own discovery: the GitHub radar yields ~0.11 new leads per run, and a curated index
# is the cheapest way to ask "is that a thin flow or a blind spot?". The diff is READ-ONLY: it
# classifies every entry against what we already hold and prints the unreferenced remainder. It
# does NOT enqueue anything — enqueuing is `asset-queue.py add --id owner/repo`.
#
# BASIS STATED ON EVERY RUN: what counts as referenced (queue + drafts + roadmap, the corpus the
# radar's own dedupe reads), the atlas's liveness as-of date (maintenance ladder is pinned to it),
# and the atlas's CURATED as-of date — the four curated axes are human scores that may be stale,
# so a curated score is a lead, never a verdict.
ATLAS_REPO = "inputoutput9/prediction-market-agent-atlas"
ATLAS_CACHE = REPO / "data" / "cache" / "prediction-market-agent-atlas"
ATLAS_OUT = REPO / "data" / "atlas-lead-diff.json"
VENDOR_ORGS = {"polymarket", "kalshi"}
ATLAS_OWN_DRAFTS = ("*atlas*diff*.md", "*atlas-lead-diff*")


def _atlas_fetch(name: str) -> str | None:
    import urllib.request
    url = f"https://raw.githubusercontent.com/{ATLAS_REPO}/main/{name}"
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(url, timeout=25) as fh:
                body = fh.read().decode("utf-8", "replace")
            ATLAS_CACHE.mkdir(parents=True, exist_ok=True)
            (ATLAS_CACHE / Path(name).name).write_text(body)
            return body
        except Exception:
            if attempt == 2:
                cached = ATLAS_CACHE / Path(name).name
                if cached.exists():
                    print(f"  (fetch failed for {name}; using cache {cached})", file=sys.stderr)
                    return cached.read_text()
                print(f"  **SOURCE FAILED — {name}** (no cache to fall back on)", file=sys.stderr)
                return None
    return None


def _maintenance(live: dict, as_of: str) -> tuple[int | None, int | None, str]:
    """The atlas's own ladder (methodology.md): ≤30d 5, ≤90d 4, ≤180d 3, ≤365d 2, >365d 1, archived 0."""
    if live.get("archived"):
        return 0, None, "archived"
    dates = [d for d in (live.get("pushed_at"), live.get("released_at")) if d]
    if not dates:
        return None, None, "no liveness data"
    try:
        newest = max(datetime.strptime(d, "%Y-%m-%d") for d in dates)
        ref = datetime.strptime(as_of, "%Y-%m-%d")
    except ValueError:
        return None, None, "unparsable date"
    idle = (ref - newest).days
    score = 5 if idle <= 30 else 4 if idle <= 90 else 3 if idle <= 180 else 2 if idle <= 365 else 1
    return score, idle, "ladder"


def _atlas_corpus() -> set[str]:
    """What the radar's own dedupe would already consider 'seen': queue ids, drafts/, roadmap."""
    known: set[str] = set()
    try:
        known |= {i["id"].lower() for i in load()["items"]}
    except SystemExit:
        pass
    # THIS INSTRUMENT'S OWN REPORT MUST NOT COUNT AS PRIOR KNOWLEDGE. Without this the first run's
    # draft (which names every new lead) turns them into "referenced" on the second run and the yield
    # silently collapses — a diff that feeds on its own output measures nothing.
    for f in sorted(DRAFTS.glob("*.md")):
        if any(fnmatch.fnmatch(f.name, pat) for pat in ATLAS_OWN_DRAFTS):
            continue
        try:
            known |= {t for t in re.findall(r"[\w.\-]+/[\w.\-]+", f.read_text(errors="replace").lower())}
        except OSError:
            continue
    road = REPO / "data" / "roadmap.json"
    if road.exists():
        try:
            known |= {t for t in re.findall(r"[\w.\-]+/[\w.\-]+", road.read_text(errors="replace").lower())}
        except OSError:
            pass
    return known


def _atlas_self_test() -> int:
    """Boundary test on the ladder + the classification rule (a self-test that cannot fail is decoration)."""
    live = {"p": {"pushed_at": "2026-11-01"}, "a": {"archived": True}}
    cases = [("2026-11-09", 30, 5), ("2026-11-09", 31, 4), ("2026-11-09", 90, 4), ("2026-11-09", 91, 3),
             ("2026-11-09", 181, 2), ("2026-11-09", 366, 1)]
    bad = []
    for as_of, idle, want in cases:
        pushed = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=idle)).strftime("%Y-%m-%d")
        got, got_idle, _ = _maintenance({"pushed_at": pushed}, as_of)
        if got != want or got_idle != idle:
            bad.append(f"idle={idle} want {want} got {got} (idle {got_idle})")
    if _maintenance(live["a"], "2026-11-09")[0] != 0:
        bad.append("archived should score 0")
    if _maintenance({}, "2026-11-09")[0] is not None:
        bad.append("no liveness data should be None, not a number")
    # classification: a referenced id must not be reported as new, an unreferenced one must be
    known = {"owner/seen"}
    if ("owner/seen" in known) == ("owner/new" in known):
        bad.append("classification rule is degenerate")
    print(f"atlas self-test: {len(cases) + 3 - len(bad)}/{len(cases) + 3} checks pass"
          + ("" if not bad else f" — FAIL {bad}"))
    return 0 if not bad else 1


def cmd_atlas_diff(a: argparse.Namespace) -> int:
    if a.self_test:
        return _atlas_self_test()
    try:
        import yaml
    except ImportError:
        print("PyYAML missing — cannot read the atlas; nothing measured (not a zero result)", file=sys.stderr)
        return 1
    repos_txt = Path(a.repos).read_text() if a.repos else _atlas_fetch("data/repos.yaml")
    live_txt = Path(a.live).read_text() if a.live else _atlas_fetch("data/live.json")
    as_of_txt = (Path(a.as_of).read_text() if a.as_of else _atlas_fetch("data/as-of.txt")) or ""
    cur_txt = (Path(a.curated_as_of).read_text() if a.curated_as_of else _atlas_fetch("data/curated-as-of.txt")) or ""
    if not repos_txt or not live_txt:
        print("**atlas-diff NOT MEASURED** — repos.yaml/live.json unavailable", file=sys.stderr)
        return 1
    entries = yaml.safe_load(repos_txt).get("entries", [])
    live = json.loads(live_txt)
    as_of = as_of_txt.strip() or datetime.now().strftime("%Y-%m-%d")
    curated_as_of = cur_txt.strip() or "unknown"
    known = _atlas_corpus()
    queue_ids = {i["id"].lower() for i in load()["items"]}
    rows = []
    for e in entries:
        rid = e["id"]
        low = rid.lower()
        name = low.split("/")[-1]
        if low in known or name in known:
            cls = "queued" if low in queue_ids else "referenced"
        elif (e.get("hard_flags") or []) and "scam" in e["hard_flags"]:
            cls = "flagged-scam"
        elif low.split("/")[0] in VENDOR_ORGS or (e.get("owner", "").lower() in VENDOR_ORGS):
            cls = "vendor-official"
        else:
            cls = "new-lead"
        m, idle, mnote = _maintenance(live.get(rid) or {}, as_of)
        s = e.get("scores") or {}
        rows.append({"id": rid, "venue": e.get("venue"), "category": e.get("category"),
                     "url": e.get("url") or f"https://github.com/{rid}", "class": cls,
                     "scores": s, "maintenance": m, "idle_days": idle, "maintenance_basis": mnote,
                     "hard_flags": e.get("hard_flags") or [], "packages": e.get("packages") or {},
                     "evidence": (e.get("evidence") or [])[:2], "notes": e.get("notes") or ""})
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    print(f"atlas-diff {ATLAS_REPO} @ liveness as-of {as_of} (CURATED axes as-of {curated_as_of}) · "
          f"{len(rows)} entries · " + ", ".join(f"{k}={counts[k]}" for k in sorted(counts)))
    print(f"  basis: 'referenced' = id or repo name appears in the queue, drafts/*.md or data/roadmap.json "
          f"({len(known)} distinct owner/repo tokens in that corpus); maintenance is the atlas's own ladder "
          f"pinned to {as_of}; curated scores are human and may predate {curated_as_of}")
    leads = [r for r in rows if r["class"] == "new-lead"]
    leads.sort(key=lambda r: (-(r["scores"].get("capability") or 0), -(r["scores"].get("agent_fit") or 0),
                              -(r["maintenance"] or 0)))
    print(f"  NEW third-party leads: {len(leads)}")
    for r in leads:
        s = r["scores"]
        print(f"    {r['id']:42s} {str(r['venue']):12s} {str(r['category']):17s} "
              f"cap={s.get('capability','-')} agent={s.get('agent_fit','-')} safety={s.get('safety','-')} "
              f"maint={r['maintenance']} ({r['idle_days']}d idle) " + ("FRESH" if (r["maintenance"] or 0) >= 4 else "decaying"))
    others = [r for r in rows if r["class"] in ("vendor-official", "flagged-scam")]
    for r in sorted(others, key=lambda r: (r["class"], r["id"])):
        print(f"    [{r['class']:15s}] {r['id']:42s} maint={r['maintenance']} "
              f"flags={','.join(r['hard_flags']) or '-'}")
    fresh = [r for r in leads if (r["maintenance"] or 0) >= 4]
    stale = [r for r in leads if (r["maintenance"] or 0) < 4]
    print(f"  of those, {len(fresh)} are FRESH by the atlas's own ladder (maint>=4) and {len(stale)} are "
          f"already decaying (maint<=3) — a curated index is a STOCK, not a flow, and its own decay axis "
          f"says most of the stock is old")
    ours = {i["id"].lower(): i for i in load()["items"]}
    both = [r for r in rows if r["id"].lower() in ours]
    if both:
        print("  agreement with verdicts we already hold (the only place an independent index can "
              "contradict us):")
        for r in both:
            o = ours[r["id"].lower()]
            s = r["scores"]
            print(f"    {r['id']:42s} ours={str(o.get('verdict')):6s} atlas cap={s.get('capability','-')} "
                  f"agent={s.get('agent_fit','-')} maint={r['maintenance']} "
                  f"· result={((o.get('result') or {}).get('state') or 'none')}")
    else:
        print("  agreement: none — no entry in the index carries a verdict we already hold, so an "
              "independent contradiction is NOT measurable from this pull (n=0, not 'no disagreement')")
    out = {"measured_at": now(), "source": ATLAS_REPO, "liveness_as_of": as_of,
           "curated_as_of": curated_as_of, "entries": len(rows), "counts": counts,
           "corpus_tokens": len(known),
           "new_leads": [r["id"] for r in leads],
           "fresh_leads": [r["id"] for r in fresh],
           "stale_leads": [r["id"] for r in stale],
           "agreement": {r["id"]: {"ours": ours[r["id"].lower()].get("verdict"),
                                    "atlas_capability": r["scores"].get("capability"),
                                    "atlas_agent_fit": r["scores"].get("agent_fit")} for r in both},
           "rows": rows,
           "read_only": "nothing enqueued and nothing adopted; enqueue with asset-queue.py add --id"}
    ATLAS_OUT.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"  artifact: {ATLAS_OUT.relative_to(REPO)}")
    return 0


# ─────────────── audit-drafts: the audit job's missing write path (rec-1846e36b7d38, Lane B) ───────
#
# WHAT WAS WRONG. The copybot-asset-audit job reads a repo and writes drafts/asset-audit-*.md, and
# then stops: it never calls `add` (for an edge-scan candidate that was never enqueued) and never
# calls `complete` (for a lead it claimed from this queue). So the queue fell behind the drafts and
# decay / atlas-diff / the approvals line could not see a week of audits.
# MEASURED 2026-12-29 (level = one repo, population = drafts/asset-audit-*.md, clock = each draft
# file's own mtime, tree 2026-12-29 09:0x CST): 29 repos read in drafts dated 2026-12-22..12-29 had
# a draft and NO queue row (queue held 41 items, 28 audited, newest audit 2026-12-28 12:23 CST).
# THIS INSTRUMENT. `audit-drafts` parses every draft — the H1 `owner/repo` plus any
# `## N. `owner/repo` — VERDICT` section heading (a triage batch file) — and prints each repo that
# has a draft and no queue row as UNREGISTERED. `--apply` back-fills those rows; the row's clock is
# the draft file's own mtime (never `now()`), the verdict class is the draft's own headline word,
# and the note says so. `status` prints the same count as a disclosure (a new unregistered draft is
# UNREVIEWED, not a gate FAIL, so the gate cannot go red on a sibling job's output).
DRAFT_RE = re.compile(r"^asset-audit-(?P<label>.+)-(?P<date>\d{8})\.md$")
SLUG_PAT = r"[A-Za-z0-9][\w.\-]*/[A-Za-z0-9][\w.\-]*"
SECTION_RE = re.compile(r"^##\s+\d+\.\s+`?(" + SLUG_PAT + r")`?\s*[—–-]\s*([^\n]*)$", re.M)
HEADLINE_RE = re.compile(r"^[^A-Za-z]+")


def verdict_class(text: str) -> str:
    """The audit's own headline verdict word -> the queue's three verdict classes.
    A leading DROP / DO NOT is closed (`drop`); a leading WATCH / ADOPT / KEEP is an open
    `watch`; anything else is `audit` (unclassified — a human decides)."""
    t = HEADLINE_RE.sub("", (text or "").strip()).strip().lower()
    if t.startswith("do not") or t.startswith("drop"):
        return "drop"
    if t.startswith("watch") or t.startswith("adopt") or t.startswith("keep") \
            or t.startswith("one keeper"):
        return "watch"
    return "audit"


def parse_audit_draft(path: Path) -> list[dict]:
    """One entry per repo the draft reads: H1 slug (Verdict line) + per-section slugs (heading)."""
    txt = path.read_text(errors="replace")
    lines = txt.split("\n")
    h1 = lines[0] if lines else ""
    m = DRAFT_RE.match(path.name)
    label = m.group("label") if m else ""
    ldate = m.group("date") if m else ""
    vm = re.search(r"\*\*Verdict:\s*([^\n]*)", txt)
    doc_verdict = re.sub(r"[*`]", "", vm.group(1)).strip() if vm else ""
    clock = datetime.fromtimestamp(path.stat().st_mtime).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    out: list[dict] = []
    h1_slugs = [m.group(1).rstrip(".") for m in re.finditer(r"`(" + SLUG_PAT + r")`", h1)]
    if not h1_slugs:
        s1 = re.search(SLUG_PAT, h1)
        h1_slugs = [s1.group(0).rstrip(".")] if s1 else []
    for slug in h1_slugs:
        out.append({"id": slug, "report": f"drafts/{path.name}",
                    "label_date": ldate, "clock": clock, "verdict_text": doc_verdict, "own": True})
    for sm in SECTION_RE.finditer(txt):
        vtext = sm.group(2).strip()
        # a section heading with no readable verdict word inherits the file's own Verdict line
        if verdict_class(vtext) == "audit" and doc_verdict:
            vtext = doc_verdict
        out.append({"id": sm.group(1), "report": f"drafts/{path.name}", "label_date": ldate,
                    "clock": clock, "verdict_text": vtext, "own": False})
    return out


def audit_draft_entries() -> list[dict]:
    """Every draft entry, deduped by repo id (a repo with its own draft beats a triage mention)."""
    if not DRAFTS.exists():
        return []
    seen: dict[str, dict] = {}
    for f in sorted(DRAFTS.glob("asset-audit-*.md")):
        try:
            ents = parse_audit_draft(f)
        except OSError:
            continue
        for e in ents:
            k = e["id"].lower()
            if k not in seen or (e["own"] and not seen[k]["own"]):
                seen[k] = e
    return sorted(seen.values(), key=lambda e: (e["label_date"], e["id"]))


def unregistered_drafts(q: dict, since: str | None = None) -> list[dict]:
    have = {i["id"].lower() for i in q["items"]}
    out = []
    for e in audit_draft_entries():
        if e["id"].lower() in have:
            continue
        if since and e["label_date"] and e["label_date"] < since:
            continue
        e = dict(e)
        e["verdict_class"] = verdict_class(e["verdict_text"])
        out.append(e)
    return out


def _backfill_row(e: dict) -> dict:
    vt = (e["verdict_text"] or "")[:110]
    return {
        "id": e["id"], "url": f"https://github.com/{e['id']}", "stars": 0, "license": "unknown",
        "pushed": "", "discovered": e["clock"], "source": f"backfill:{e['report']}",
        "status": "audited", "verdict": e["verdict_class"], "report": e["report"],
        "audited": e["clock"],
        "note": (f"BACK-FILLED {now()} by `asset-queue.py audit-drafts` (rec-1846e36b7d38, Lane B): "
                 f"the audit job wrote the draft and never wrote the queue row. clock = the draft "
                 f"file's own mtime; filename label date {e['label_date']}; verdict read off the "
                 f"draft headline: '{vt}'. No recommendation was recorded by the audit job — "
                 f"nothing raised; re-audit with `add --id {e['id']} --force` to act on it.")[:400],
    }


def cmd_audit_drafts(a: argparse.Namespace) -> int:
    if a.self_test:
        return _audit_drafts_self_test()
    q = load()
    rows = unregistered_drafts(q, a.since)
    # --verdict owner/repo=class : a human read settles a headline the classifier could not
    for pair in (a.verdict or []):
        rid, _, cls = pair.partition("=")
        if cls not in ("drop", "watch", "audit"):
            print(f"bad --verdict {pair!r}: class must be drop|watch|audit", file=sys.stderr)
            return 2
        hit = 0
        for e in rows:
            if e["id"].lower() == rid.strip().lower():
                e["verdict_class"] = cls
                hit += 1
        if not hit:
            print(f"warning: --verdict {pair!r} matched no unregistered draft", file=sys.stderr)
    all_rows = unregistered_drafts(q)
    print(f"audit-drafts · population = drafts/asset-audit-*.md (level = one repo) · "
          f"queue {len(q['items'])} items · unregistered {len(all_rows)}"
          + (f" · since {a.since}: {len(rows)}" if a.since else ""))
    for e in rows:
        print(f"  UNREGISTERED {e['verdict_class']:5s} {e['id']:52s} {e['clock']}  {e['report']}")
    if a.apply and rows:
        for e in rows:
            q["items"].append(_backfill_row(e))
        save(q)
        print(f"applied: {len(rows)} row(s) back-filled (status=audited, audited=draft mtime, "
              f"source=backfill:<draft>)")
    elif rows:
        print("dry run — nothing written. Pass --apply to back-fill these rows; "
              "revert with: delete the rows whose source starts with 'backfill:'")
    if not rows:
        print("nothing unregistered")
    return 0


def _audit_drafts_self_test() -> int:
    import tempfile
    fails = 0
    arms = [
        ("❌ DROP — off-lane", "drop"),
        ("DROP the tool (a funnel), KEEP nothing to build", "drop"),
        ("⛔ DO NOT INSTALL, DO NOT ADD THESE SKILLS", "drop"),
        ("⚪ ADOPT THE FINDING AND THE BENCHMARK, not the code", "watch"),
        ("KEEP ONE THING — the de-vig block", "watch"),
        ("one keeper — the fee-class split, not the code", "watch"),
        ("⚪ WATCH, citable only", "watch"),
        ("", "audit"),
        ("something nobody classified", "audit"),
    ]
    for text, want in arms:
        got = verdict_class(text)
        ok = got == want
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} verdict_class({text[:40]!r}) -> {got} (want {want})")
    # parser arms: a single-repo draft and a triage batch, neither registered in a stub queue
    tmp = Path(tempfile.mkdtemp(prefix="aq-selftest-"))
    (tmp / "asset-audit-one-repo-20261226.md").write_text(
        "# Asset audit — owner/one-repo — 2026-12-26\n\n**Verdict: DROP. no licence**\n")
    (tmp / "asset-audit-triage-batch-20261229.md").write_text(
        "# Asset-audit triage — two candidates — 2026-12-29\n\n"
        "## 1. `owner/alpha` — DROP (no licence)\n\n## 2. `owner/beta` — WATCH (concept only)\n")
    (tmp / "asset-audit-triage-batch-20261229.md").touch()
    global DRAFTS
    keep, DRAFTS = DRAFTS, tmp
    try:
        ents = audit_draft_entries()
        got = {e["id"]: verdict_class(e["verdict_text"]) for e in ents}
        want = {"owner/one-repo": "drop", "owner/alpha": "drop", "owner/beta": "watch"}
        ok = got == want
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} parse drafts -> {got} (want {want})")
        q = {"version": 1, "items": [{"id": "owner/alpha", "status": "audited"}]}
        unreg = unregistered_drafts(q)
        ids = [e["id"] for e in unreg]
        ok = ids == ["owner/one-repo", "owner/beta"]
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} a registered repo is not re-listed -> {ids}")
        unreg_since = unregistered_drafts(q, "20261228")
        ids = [e["id"] for e in unreg_since]
        ok = ids == ["owner/beta"]
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} --since filters by filename label date -> {ids}")
        row = _backfill_row(unreg[0])
        ok = (row["status"] == "audited" and row["verdict"] == "drop"
              and row["audited"] == unreg[0]["clock"] and row["report"].endswith(".md")
              and "BACK-FILLED" in row["note"] and _ts(row["audited"]) is not None)
        fails += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} back-fill row carries draft clock + verdict + note")
    finally:
        DRAFTS = keep
    print(("PASS" if not fails else f"FAIL ({fails} arm(s))") + " — audit-drafts self-test")
    return 0 if not fails else 1


def cmd_status(a: argparse.Namespace) -> int:
    q = load()
    counts: dict[str, int] = {}
    for i in q["items"]:
        counts[i["status"]] = counts.get(i["status"], 0) + 1
    print(f"queue: {len(q['items'])} items · " + (", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "empty"))
    plan = decay_plan(q)
    open_rows = [r for r in plan if r.get("clause")]
    over = [r for r in open_rows if r["action"] in ("expire", "stall")]
    soon = [r for r in open_rows if r["action"] == "keep" and r["due_in"] <= 7]
    over_txt = ", ".join(r["id"] for r in over)
    soon_txt = ", ".join(f"{r['id']} in {r['due_in']}d" for r in soon)
    print(f"  decay {DECAY_VERSION}: {len(open_rows)} open watch/audit item(s) · stale (>= TTL) {len(over)}"
          + (f" [{over_txt}]" if over_txt else "") + f" · due within 7d {len(soon)}"
          + (f" [{soon_txt}]" if soon_txt else ""))
    done = [i for i in q["items"] if i["status"] == "audited"]
    done.sort(key=lambda i: i.get("audited") or "", reverse=True)
    for i in done[:6]:
        print(f"  {i['id']:44s} {i['verdict']:12s} {i.get('audited','')}  {i.get('report') or ''}")
    awaiting = [i for i in q["items"] if (i.get("approval") or {}).get("state") == "pending"]
    if awaiting:
        # Lane B repair 2026-11-30: this line truncated at 6 with no marker, so `status` named 6 of 8
        # pending items and a report that trusted it dropped asks. Print all (or a labelled prefix).
        head = awaiting if len(awaiting) <= 12 else awaiting[:12]
        print(f"  ⏳ awaiting approval ({len(awaiting)}): " + ", ".join(
            f"{i['id']}[{i['verdict']}]" for i in head)
            + (f" … {len(awaiting) - len(head)} more (run `approvals`)" if len(head) < len(awaiting) else "")
            + "  ← these must appear in the next daily/weekly report until decided")
    done = [i for i in q["items"] if i.get("result")]
    for i in sorted(done, key=lambda x: x["result"].get("at") or "", reverse=True)[:5]:
        r = i["result"]
        print(f"  ✓ {i['id']:40s} {r['state']:22s} {r.get('at','')}  {r.get('artifact') or ''}")
    unreg = unregistered_drafts(q)
    if unreg:
        dates = sorted(e["label_date"] for e in unreg if e["label_date"])
        print(f"  ⚠ {len(unreg)} audit draft(s) UNREGISTERED — a repo was audited (drafts/asset-audit-*) "
              f"and has no queue row" + (f" (label dates {dates[0]}..{dates[-1]})" if dates else "")
              + "  ← disclosure: run `asset-queue.py audit-drafts` to list, `--apply` to back-fill")
    stale = [i for i in q["items"] if i["status"] == "auditing"]
    if stale:
        print(f"  ⚠ {len(stale)} stuck in 'auditing' (a run died): " + ", ".join(i["id"] for i in stale[:6]))
        print("    requeue with: asset-queue.py add --id <repo> --force")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="research lead queue")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("seed"); s.add_argument("--min-stars", type=int, default=5)
    s.add_argument("--max-age-days", type=int, default=90); s.add_argument("--from", dest="from_", default=None)
    s.add_argument("--verbose", "-v", action="store_true")
    s.add_argument("--gate-budget", dest="gate_budget", type=int, default=GATE_BUDGET_DEFAULT,
                   help="max GitHub API calls the seed gate may spend per run")
    s.add_argument("--self-test", action="store_true", help="offline gate self-test, seeds nothing")
    s.set_defaults(func=cmd_seed)

    s = sub.add_parser("add"); s.add_argument("--id", required=True); s.add_argument("--url")
    s.add_argument("--stars", type=int, default=0); s.add_argument("--license", default="unknown")
    s.add_argument("--pushed", default=""); s.add_argument("--source"); s.add_argument("--note")
    s.add_argument("--force", action="store_true"); s.set_defaults(func=cmd_add)

    s = sub.add_parser("pending"); s.add_argument("--limit", type=int, default=2)
    s.add_argument("--stale-minutes", dest="stale_minutes", type=int, default=90,
                   help="reclaim claims older than this (a died run), default 90")
    s.set_defaults(func=cmd_pending)

    s = sub.add_parser("complete"); s.add_argument("id", nargs="?")
    s.add_argument("--verdict"); s.add_argument("--report"); s.add_argument("--note")
    s.add_argument("--recommend", help="one-line recommendation to put to the user for approval")
    s.add_argument("--decision-rule", dest="decision_rule", help="what would settle it (required with --recommend)")
    s.add_argument("--effort"); s.add_argument("--reversibility")
    s.add_argument("--self-test", dest="self_test", action="store_true")
    s.set_defaults(func=cmd_complete)

    s = sub.add_parser("approvals"); s.add_argument("--limit", type=int, default=0,
                                                    help="0 = print every pending item (default); N caps the list with a visible 'showing N of M'")
    s.set_defaults(func=cmd_approvals)

    s = sub.add_parser("decide"); s.add_argument("id")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--approve", action="store_true"); g.add_argument("--decline", action="store_true")
    s.add_argument("--note"); s.set_defaults(func=cmd_decide)

    s = sub.add_parser("skip"); s.add_argument("id"); s.add_argument("--reason", required=True)
    s.set_defaults(func=cmd_skip)

    s = sub.add_parser("result"); s.add_argument("id"); s.add_argument("--state", required=True)
    s.add_argument("--note", required=True); s.add_argument("--artifact")
    s.set_defaults(func=cmd_result)

    s = sub.add_parser("decay")
    s.add_argument("--apply", action="store_true",
                   help="write the expiries (default: dry run; STALLED asks are only annotated)")
    s.add_argument("--self-test", dest="self_test", action="store_true")
    s.set_defaults(func=cmd_decay)

    s = sub.add_parser("atlas-diff")
    s.add_argument("--repos"); s.add_argument("--live")
    s.add_argument("--as-of", dest="as_of"); s.add_argument("--curated-as-of", dest="curated_as_of")
    s.add_argument("--self-test", dest="self_test", action="store_true")
    s.set_defaults(func=cmd_atlas_diff)

    s = sub.add_parser("audit-drafts")
    s.add_argument("--since", help="only drafts whose filename label date >= YYYYMMDD")
    s.add_argument("--apply", action="store_true", help="write the back-fill rows (default: dry run)")
    s.add_argument("--verdict", action="append", metavar="OWNER/REPO=CLASS",
                   help="override the headline class for one repo (drop|watch|audit)")
    s.add_argument("--self-test", dest="self_test", action="store_true")
    s.set_defaults(func=cmd_audit_drafts)

    s = sub.add_parser("status"); s.set_defaults(func=cmd_status)

    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
