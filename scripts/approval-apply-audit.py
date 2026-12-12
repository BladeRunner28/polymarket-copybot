#!/usr/bin/env python3
"""approval-apply-audit.py — is each APPROVED decision actually APPLIED?

WHY THIS EXISTS (card approval-apply-state-audit, 2026-12-01)
-------------------------------------------------------------
The approval gate (scripts/cron-gates/approval-queue-signature.py) resolves each roadmap ask
against data/approvals.json, so it can say APPROVED. It cannot say whether the approval ever
reached the thing it changes. The LANE A guard in src/app/approvals/decide/route.ts makes that
distinction explicit: an approval is a record, an apply is an operator step. This script closes
the gap for every card the gate prints as APPROVED.

WHAT IT DOES
------------
  population  every row the gate prints (it RUNS the gate, so the two can never disagree),
              filtered to state APPROVED. Level = one card. Clock = this run.
  verdict     looked up in data/approval-apply-map.json: APPLIED / PARTIAL / NOT-APPLIED /
              WITHDRAWN / MEASUREMENT-ONLY
  probe       the observation that must hold for that verdict, executed READ-ONLY against the
              live tree: the active RuleSet row (sqlite, mode=ro), a JSON artifact, a source
              file, the PaperTrade schema, the cron job list, a scoped grep, a roadmap
              card's own tags, or the WHERE clauses of a source file (js_where_not_contains for a
              Prisma/JS `where: {}`, sql_where_not_contains for a raw SQL string in a .py/.ts):
              a field may be selected or labelled anywhere, but may not FILTER a query). `all` composes several probes and holds only if EVERY one holds,
              so a row that needs two observations (e.g. "the card is closed" AND "the live
              RuleSet does not carry the capped value") cannot be satisfied by half of them.
              A probe that DISAGREES prints PROBE-MISMATCH and exits 1 — the map may not
              assert a state the live tree contradicts.
  age         a card that reads NOT-APPLIED with a decidedAt older than 14 days is the
              operator's to apply or explicitly drop (the card's own RE-OPEN condition).
  store-only  the card table is not the whole approved population: an approved ask with no
              roadmap card (kanbanTaskId null) had no row at all until 2026-12-07. Every approved
              ask in data/approvals.json is now classified as GATE-COVERED / CARD-OUTSIDE-
              POPULATION / one of COMMIT-EVIDENCE, UNTRACED, EVIDENCE-UNAVAILABLE, and the three
              classes must sum to the store's approved count or the run exits 2. UNTRACED means
              only that no commit ON/AFTER the ask's decision date names it — it is a coverage
              hole, never a verdict. A commit that names the ask only BEFORE that date is printed
              as a sub-count, because naming is not applying (the commit that RAISES an ask names
              it too) while work done ahead of the decision is still work.

WHAT IT NEVER DOES
------------------
No RuleSet write, no apply-v*.ts, no prisma write, no file outside --json-out. The DB is opened
`file:...?mode=ro`. Nothing about a rule, size, gate or settlement path changes here.

REVERT: delete this script, data/approval-apply-map.json and data/approval-apply-state.json.

Run:
  python3 scripts/approval-apply-audit.py                 # table
  python3 scripts/approval-apply-audit.py --json out.json # also write the artifact
  python3 scripts/approval-apply-audit.py --selftest      # fixture, 32 arms
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

STATES = ("APPLIED", "PARTIAL", "NOT-APPLIED", "WITHDRAWN", "MEASUREMENT-ONLY")
AGE_DAYS = 14


def find_root(start: str) -> str:
    p = os.path.abspath(start)
    for _ in range(8):
        if os.path.isfile(os.path.join(p, "data", "roadmap.json")):
            return p
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return os.path.dirname(os.path.dirname(os.path.abspath(start)))


ROOT = find_root(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------- population

def gate_rows(root: str, rows_file: str | None) -> list[tuple[str, str, str]]:
    """(state, card_id, title) for every row the approval gate prints."""
    if rows_file:
        text = open(rows_file, encoding="utf-8").read()
    else:
        gate = os.path.join(root, "scripts", "cron-gates", "approval-queue-signature.py")
        text = subprocess.run(
            [sys.executable, gate], cwd=root, capture_output=True, text=True, check=True
        ).stdout
    out = []
    for line in text.splitlines():
        if " | " not in line:
            continue
        state, card_id, title = line.split(" | ", 2)
        out.append((state.strip(), card_id.strip(), title.strip()))
    return out


# ---------------------------------------------------------------- probes

class Probe:
    def __init__(self, root: str, db: str, cron: str):
        self.root = root
        self.db = db
        self.cron = cron
        self._rules_cache = None
        self._rules_versions = None

    def _abs(self, path: str) -> str:
        return path if os.path.isabs(path) else os.path.join(self.root, path)

    def _rules_versions_all(self) -> list[tuple[int, str, dict, str]]:
        """(version, createdAt iso, rules dict) ascending — cached."""
        if self._rules_versions is None:
            con = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
            try:
                rows = con.execute(
                    "SELECT version, rulesJson, createdAt FROM RuleSet ORDER BY version"
                ).fetchall()
            finally:
                con.close()
            self._rules_versions = [
                (
                    int(v),
                    json.loads(rj),
                    datetime.fromtimestamp(ts / 1000, timezone.utc).strftime("%Y-%m-%d"),
                )
                for v, rj, ts in rows
            ]
        return self._rules_versions

    def _active_rules(self) -> tuple[int, dict, str]:
        if self._rules_cache is None:
            con = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
            try:
                row = con.execute(
                    "SELECT version, rulesJson, createdAt FROM RuleSet WHERE active=1"
                ).fetchone()
            finally:
                con.close()
            if row is None:
                raise SystemExit("no active RuleSet row")
            self._rules_cache = (
                int(row[0]),
                json.loads(row[1]),
                datetime.fromtimestamp(row[2] / 1000, timezone.utc).strftime("%Y-%m-%d"),
            )
        return self._rules_cache

    def run(self, spec: dict) -> tuple[bool, str]:
        kind = spec["kind"]
        if kind == "ruleset":
            ver, rules, when = self._active_rules()
            live = rules.get(spec["field"], "<ABSENT>")
            intro = ""
            prev = None
            for v, rj, d in self._rules_versions_all():
                val = rj.get(spec["field"], "<ABSENT>")
                if val == live and prev != live:
                    intro = f", introduced v{v} {d}"
                    break
                prev = val
            ok = live == spec["expect"] and not isinstance(live, bool) ^ isinstance(spec["expect"], bool)
            return ok, f"v{ver} ({when}) {spec['field']}={live!r} (expect {spec['expect']!r}){intro}"

        if kind == "ruleset_absent":
            ver, rules, when = self._active_rules()
            present = [v for v, rj, _ in self._rules_versions_all() if spec["field"] in rj]
            ok = spec["field"] not in rules and not present
            return ok, f"{spec['field']} absent from all {len(self._rules_versions_all())} versions" if ok \
                else f"{spec['field']} PRESENT in {present[:5]}"

        if kind == "sqlite":
            con = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
            try:
                got = con.execute(spec["sql"]).fetchone()[0]
            finally:
                con.close()
            return got == spec["expect"], f"{spec['sql']} -> {got} (expect {spec['expect']})"

        if kind == "schema_absent":
            con = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
            try:
                cols = [r[1] for r in con.execute(f"PRAGMA table_info({spec['table']})")]
            finally:
                con.close()
            hits = [c for c in cols if spec["column_contains"].lower() in c.lower()]
            return (not hits), f"{spec['table']} has {len(cols)} cols; matches for '{spec['column_contains']}': {hits}"

        if kind == "file_contains":
            path = self._abs(spec["path"])
            if not os.path.isfile(path):
                return False, f"{spec['path']} MISSING"
            text = open(path, encoding="utf-8", errors="replace").read()
            missing = [n for n in spec["contains"] if n not in text]
            return (not missing), f"{spec['path']}: missing {missing}" if missing else f"{spec['path']}: all {len(spec['contains'])} tokens present"

        if kind == "file_not_contains":
            path = self._abs(spec["path"])
            if not os.path.isfile(path):
                return False, f"{spec['path']} MISSING"
            text = open(path, encoding="utf-8", errors="replace").read()
            hits = [n for n in spec["not_contains"] if n in text]
            return (not hits), f"{spec['path']}: FOUND {hits}" if hits else f"{spec['path']}: none of {spec['not_contains']}"

        if kind == "js_where_not_contains":
            # Does any `where: { ... }` clause in the source FILTER on this field?
            #
            # WHY THIS EXISTS (2026-12-09): the ladder-credit-positions-only row asserted
            # `file_not_contains: ["fillStatus"]` on query_bankroll.js, i.e. it read "the token
            # appears anywhere" as "the ADVANCE SUM filters on it". Commit 97815419 then added
            # fillStatus for a LABEL (booked legs vs positions) and deliberately left the gate SUM
            # over every settled row -- a reporting change that contradicts nothing -- and the
            # probe false-fired PROBE-MISMATCH, taking the whole audit (and its vitest arm) red at
            # HEAD. A probe that cannot tell a label from a population filter is not measuring the
            # verdict it is attached to. This kind measures the population question directly: a
            # field may be selected, compared, labelled or printed anywhere in the file, but it may
            # not appear inside a WHERE clause, because that is what removes rows from the sum.
            path = self._abs(spec["path"])
            if not os.path.isfile(path):
                return False, f"{spec['path']} MISSING"
            text = open(path, encoding="utf-8", errors="replace").read()
            blocks = _where_blocks(text)
            if not blocks:
                # No WHERE clause at all is not evidence of innocence -- it is a probe that
                # measured nothing, and it must fail rather than pass silently.
                return False, f"{spec['path']}: no `where: {{...}}` clause found (probe measured nothing)"
            hits = [b for b in blocks if re.search(r"\b%s\b" % re.escape(spec["field"]), b)]
            if hits:
                snippet = re.sub(r"\s+", " ", hits[0])[:120]
                return False, (f"{spec['path']}: {len(hits)}/{len(blocks)} WHERE clause(s) test "
                               f"'{spec['field']}' -> {snippet}")
            return True, (f"{spec['path']}: {len(blocks)} WHERE clause(s), none tests "
                          f"'{spec['field']}' (may still be selected/labelled/printed)")

        if kind == "sql_where_not_contains":
            # The raw-SQL sibling of js_where_not_contains.
            #
            # WHY THIS EXISTS (2026-12-09, card fill-aware-model-inputs): the two ML exporters are a
            # .py and a .ts whose population is decided by a SQL string, so neither the Prisma shape
            # nor a token grep can measure the verdict "these exports still admit never-filled legs".
            # A token grep would also read a SELECT of fillStatus as a filter on it -- the exact
            # defect the js kind was added to stop. This kind extracts every quoted literal that
            # looks like SQL (SELECT ... WHERE), takes the text from each WHERE to the next clause
            # keyword (GROUP BY / ORDER BY / LIMIT / HAVING / UNION / RETURNING), and fails if the
            # field appears inside one. A file with no SQL WHERE at all FAILS, because a probe that
            # found nothing has measured nothing.
            path = self._abs(spec["path"])
            if not os.path.isfile(path):
                return False, f"{spec['path']} MISSING"
            text = open(path, encoding="utf-8", errors="replace").read()
            windows = _sql_where_windows(text)
            if not windows:
                return False, f"{spec['path']}: no SQL WHERE clause found (probe measured nothing)"
            hits = [w for w in windows if re.search(r"\b%s\b" % re.escape(spec["field"]), w, re.I)]
            if hits:
                snippet = re.sub(r"\s+", " ", hits[0])[:120]
                return False, (f"{spec['path']}: {len(hits)}/{len(windows)} SQL WHERE clause(s) test "
                               f"'{spec['field']}' -> {snippet}")
            return True, (f"{spec['path']}: {len(windows)} SQL WHERE clause(s), none tests "
                          f"'{spec['field']}' (may still be selected/labelled/printed)")

        if kind == "json":
            path = self._abs(spec["path"])
            if not os.path.isfile(path):
                return False, f"{spec['path']} MISSING"
            node = json.load(open(path, encoding="utf-8"))
            for part in spec["key"].split("."):
                node = node[part]
            if isinstance(node, float) and isinstance(spec["expect"], (int, float)):
                ok = abs(node - spec["expect"]) < 1e-9
            else:
                ok = node == spec["expect"]
            return ok, f"{spec['path']}:{spec['key']}={node!r} (expect {spec['expect']!r})"

        if kind == "file_mtime_before":
            path = self._abs(spec["path"])
            if not os.path.isfile(path):
                return False, f"{spec['path']} MISSING"
            st = os.path.getmtime(path)
            cutoff = datetime.strptime(spec["before"], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
            got = datetime.fromtimestamp(st, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            return st < cutoff, f"{spec['path']} mtime {got} (expect before {spec['before']})"

        if kind == "glob_absent":
            hits = _glob(self.root, spec["pattern"])
            return (not hits), f"{spec['pattern']}: {len(hits)} file(s){' ' + str(hits[:3]) if hits else ''}"

        if kind == "cron_absent":
            if not os.path.isfile(self.cron):
                return False, f"cron list MISSING at {self.cron}"
            text = open(self.cron, encoding="utf-8", errors="replace").read()
            hit = spec["needle"] in text
            return (not hit), f"cron: {spec['needle']} {'PRESENT' if hit else 'absent'}"

        if kind == "grep_count":
            n = 0
            for g in spec["globs"]:
                for f in _glob(self.root, g):
                    try:
                        text = open(f, encoding="utf-8", errors="replace").read()
                    except OSError:
                        continue
                    n += len(re.findall(spec["pattern"], text))
            return n == spec["expect"], f"grep {spec['pattern']!r} -> {n} hit(s) (expect {spec['expect']})"

        if kind == "roadmap_tags":
            path = os.path.join(self.root, "data", "roadmap.json")
            if not os.path.isfile(path):
                return False, "data/roadmap.json MISSING"
            doc = json.load(open(path, encoding="utf-8"))
            card = next((c for c in doc.get("cards", []) if c.get("id") == spec.get("card")), None)
            if card is None:
                return False, f"roadmap card {spec.get('card')} NOT FOUND"
            tags = card.get("tags") or []
            missing = [t for t in spec.get("present", []) if t not in tags]
            unexpected = [t for t in spec.get("absent", []) if t in tags]
            bits = []
            if missing:
                bits.append(f"missing {missing}")
            if unexpected:
                bits.append(f"unexpected {unexpected}")
            if bits:
                return False, f"roadmap {spec['card']}: " + "; ".join(bits)
            return True, (f"roadmap {spec['card']}: {len(tags)} tags, "
                          f"{len(spec.get('present', []))} required present")

        if kind == "all":
            subs = spec.get("probes") or []
            if not subs:
                return False, "all: no sub-probes (an empty composite must never pass)"
            details = []
            ok_all = True
            for s in subs:
                if not isinstance(s, dict) or "kind" not in s:
                    return False, f"all: malformed sub-probe {s!r}"
                ok, detail = self.run(s)
                ok_all = ok_all and ok
                details.append(("ok: " if ok else "FAILED: ") + detail)
            return ok_all, " | ".join(details)

        return False, f"UNKNOWN probe kind {kind!r}"



def _where_blocks(text: str) -> list[str]:
    """Every balanced `where: { ... }` clause in a JS/TS source, braces matched.

    The scan is deliberately textual (this module has no JS parser and must stay stdlib-only for
    the cron gate), so it errs toward OVER-inclusion: a brace inside a string literal still counts
    toward nesting. Over-inclusion can only make the probe stricter about what counts as inside a
    WHERE clause, never laxer -- and a file whose clauses cannot be read at all returns [] so the
    caller reports 'measured nothing' instead of passing.
    """
    out = []
    for m in re.finditer(r"\bwhere\s*:\s*\{", text):
        depth = 0
        for j in range(text.index("{", m.start()), len(text)):
            ch = text[j]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    out.append(text[m.start():j + 1])
                    break
    return out

_SQL_CLAUSE_END = re.compile(
    r"(?i)\b(?:GROUP\s+BY|ORDER\s+BY|LIMIT|HAVING|UNION(?:\s+ALL)?|RETURNING|ON\s+CONFLICT)\b")


def _string_literals(text: str) -> list[str]:
    """Contents of every quoted literal in a source file (triple, backtick, single-line).

    Stdlib-only and deliberately simple: a literal it cannot close is dropped rather than guessed
    at. Used only by sql_where_not_contains, which further requires SELECT + WHERE before treating
    a literal as SQL, so prose and one-word strings cannot enter the window set.
    """
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch not in "\"'`":
            i += 1
            continue
        if text[i:i + 3] in ('"""', "'''"):
            delim = text[i:i + 3]
            end = text.find(delim, i + 3)
            if end < 0:
                break
            out.append(text[i + 3:end])
            i = end + 3
            continue
        j, buf = i + 1, []
        while j < n:
            c = text[j]
            if c == "\\" and j + 1 < n:
                buf.append(text[j:j + 2])
                j += 2
                continue
            if c == ch:
                break
            if c == "\n" and ch != "`":
                # an unterminated single-line literal: end it at the newline instead of eating the
                # rest of the file
                break
            buf.append(c)
            j += 1
        out.append("".join(buf))
        i = j + 1
    return out


def _sql_where_windows(text: str) -> list[str]:
    """Every SQL WHERE region in a source file: WHERE .. next clause keyword (or end of literal).

    The window starts AT the WHERE, so a SELECT list that names the field is not evidence of a
    filter -- the same label-vs-population distinction js_where_not_contains draws.
    """
    windows = []
    for lit in _string_literals(text):
        up = lit.upper()
        if "SELECT" not in up or "WHERE" not in up:
            continue
        for m in re.finditer(r"\bWHERE\b", lit, re.I):
            rest = lit[m.end():]
            end = _SQL_CLAUSE_END.search(rest)
            windows.append(rest[:end.start()] if end else rest)
    return windows


def _glob(root: str, pattern: str) -> list[str]:
    import glob as _g

    return sorted(_g.glob(os.path.join(root, pattern), recursive=True))


# ---------------------------------------------------------------- store-only population
# The gate prints PENDING store asks as `store:<id>` rows but keeps DECIDED store-only items OFF
# its list (they are not asks any more). The audit used to inherit that blindness: an inbox ask
# approved with kanbanTaskId null had no card row, so it could never be audited at all
# (apr-rec-a31dac8c4c15, step 2). This section accounts for every approved ask that the card table
# above does NOT already cover, in three classes, so nothing approved can be silently dropped:
#
#   GATE-COVERED            its card is printed above as APPROVED (already probed there)
#   CARD-OUTSIDE-POPULATION it owns a roadmap card, but the gate prints no APPROVED row for it
#                           (card is Done / Backlog / awaiting-approval) — audited by its card, not
#                           by an apply verdict, and NOT a stale ask
#   STORE-ONLY              no roadmap card at all. The one machine-checkable evidence available
#                           without a per-ask probe is a commit made AFTER the approval whose
#                           message names the ask. Absence is never read as 'unapplied': no naming
#                           commit prints UNTRACED, which is a coverage hole, not a verdict.


def _load_gate(root: str):
    """The gate module itself, so 'is this ask card-owned?' cannot drift from the gate's answer."""
    import importlib.util

    path = os.path.join(root, "scripts", "cron-gates", "approval-queue-signature.py")
    spec = importlib.util.spec_from_file_location("approval_queue_gate", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git_commits(root: str):
    """(commits, error). commits is None when git cannot be read — UNKNOWN, never 'no commit'.

    2026-12-12 (self-audit, Lane B): this read only `%s` — the SUBJECT — while this repo puts its
    audit trail in the commit BODY. Measured on the live store: 6 asks traced by subject vs 25 by
    full message, i.e. 19 approved asks were printed as "UNTRACED (nothing names it — neither
    applied nor disproven)" while a commit body named them, including rec-d58c555ea75b (the census
    caller, bd42a4a8), rec-3b23582bf28f (the mirror, f811e01c) and rec-d010939f601d (ae795827).
    A detector that cannot see the evidence is the same defect class as an unscheduled gate: the
    operator was being asked to "apply or drop" work that had shipped. The message keeps the
    subject first, so the printed `commit` column still leads with it.
    """
    cmd = ["git", "log", "--pretty=%H%x09%ad%x09%B%x00", "--date=short"]
    try:
        p = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    except OSError as exc:
        return None, f"git not runnable: {exc}"
    if p.returncode != 0:
        return None, (p.stderr or "").strip()[:200] or f"git exit {p.returncode}"
    out = []
    for rec in p.stdout.split("\x00"):
        rec = rec.strip("\n")
        if not rec:
            continue
        parts = rec.split("\t", 2)
        if len(parts) >= 3:
            msg = " ".join(parts[2].split())
            out.append((parts[0], parts[1], msg))
    return out, None


def _ask_tokens(ask_id: str) -> list[str]:
    a = (ask_id or "").lower()
    toks = {a}
    if a.startswith("apr-"):
        toks.add(a[4:])
    tail = a.rsplit("-", 1)[-1]
    if len(tail) >= 8:
        toks.add(tail)
    return sorted(t for t in toks if t)


def _commit_naming(commits, ask_id: str, since: str | None = None):
    """First commit whose MESSAGE names the ask, ignoring commits before the approval date.

    2026-12-12: `since` (YYYY-MM-DD, the ask's decidedAt) is the clock the label already claimed —
    the printed arm has always said "a commit AFTER the approval names the ask", but the code
    matched the whole history, so an ask merely DISCUSSED in a pre-approval commit read as
    evidence of having been applied. Day granularity on purpose: an ask approved at 20:16 whose
    work committed at 19:00 the same day is still that decision being carried out.
    """
    toks = _ask_tokens(ask_id)
    for sha, date, msg in commits:
        if since and date < since:
            continue
        s = msg.lower()
        if any(t in s for t in toks):
            return (sha, date, msg)
    return None


def store_only_rows(root: str, card_ids: list[str], commits, git_err: str | None, gate=None):
    """Classify every approved ask. Returns (rows, covered_ids, other_card_ids, approved_ids)."""
    path = os.path.join(root, "data", "approvals.json")
    doc = json.load(open(path, encoding="utf-8"))
    items = doc.get("items") or []
    if gate is None:
        gate = _load_gate(root)
    board = json.load(open(os.path.join(root, "data", "roadmap.json"), encoding="utf-8"))
    column_of = {c.get("id"): c.get("column") for c in board.get("cards", []) if c.get("id")}
    approved = [i for i in items if (i.get("status") or "").lower() == "approved"]

    covered: list[str] = []
    elsewhere: list[str] = []
    rows: list[dict] = []
    for item in sorted(approved, key=lambda x: str(x.get("decidedAt") or "")):
        iid = item.get("id") or ""
        task = item.get("kanbanTaskId") or ""
        if any(gate._item_matches_card(iid, c) for c in card_ids if c) or (task and task in card_ids):
            covered.append(iid)
            continue
        own_card = next((c for c in column_of if gate._item_matches_card(iid, c)), None)
        if own_card is None and task in column_of:
            own_card = task
        decided = str(item.get("decidedAt") or "")[:10]
        if own_card is not None:
            elsewhere.append(iid)
            rows.append({
                "id": iid, "lane": item.get("lane"),
                "title": (item.get("title") or "")[:160],
                "decidedAt": decided, "ageDays": age_days(decided),
                "state": "CARD-OUTSIDE-POPULATION",
                "card": own_card, "column": column_of.get(own_card),
                "commit": None, "gitError": None,
            })
            continue
        hit = _commit_naming(commits, iid, decided) if commits is not None else None
        pre = _commit_naming(commits, iid, None) if (commits is not None and hit is None) else None
        state = "COMMIT-EVIDENCE" if hit else ("EVIDENCE-UNAVAILABLE" if commits is None else "UNTRACED")
        rows.append({
            "id": iid, "lane": item.get("lane"),
            "title": (item.get("title") or "")[:160],
            "decidedAt": decided, "ageDays": age_days(decided),
            "state": state, "card": None, "column": None,
            "commit": (f"{hit[0][:8]} {hit[1]} {hit[2][:90]}" if hit else None),
            "preApprovalNaming": (f"{pre[0][:8]} {pre[1]}" if pre else None),
            "gitError": git_err,
        })
    return rows, covered, elsewhere, [i.get("id") for i in approved]


def print_store_section(rows: list[dict], covered: list[str], elsewhere: list[str],
                        approved_n: int) -> int:
    """Print the non-card population. Returns the reconciliation shortfall (0 = reconciles)."""
    only = [r for r in rows if r["state"] != "CARD-OUTSIDE-POPULATION"]
    traced = [r for r in only if r["state"] == "COMMIT-EVIDENCE"]
    unavailable = [r for r in only if r["state"] == "EVIDENCE-UNAVAILABLE"]
    untraced = [r for r in only if r["state"] == "UNTRACED"]
    stale = [r for r in untraced if (r["ageDays"] or 0) > AGE_DAYS]
    print()
    print(f"STORE-ONLY APPROVED ASKS — level: one approved ask; clock: read {iso_now()}.")
    print(f"  approved asks in data/approvals.json: {approved_n}")
    print(f"  GATE-COVERED (card row printed above): {len(covered)}")
    print(f"  CARD-OUTSIDE-POPULATION (owns a roadmap card the gate does not print as APPROVED): "
          f"{len(elsewhere)}")
    print(f"  NO CARD AT ALL (this section): {len(only)}")
    print(f"    COMMIT-EVIDENCE (a commit after the approval names the ask): {len(traced)}")
    print(f"    UNTRACED (no commit ON/AFTER the decision names it): {len(untraced)}; "
          f"of those older than {AGE_DAYS}d -> operator applies or drops: {len(stale)}")
    pre_only = [r for r in untraced if r.get("preApprovalNaming")]
    if pre_only:
        print(f"      of those, {len(pre_only)} are named ONLY by a PRE-decision commit "
              f"(work that predates the approval — not counted as evidence of applying it)")
        for r in pre_only[:5]:
            print(f"        {r['decidedAt']}  {r['id']}  pre-decision commit {r['preApprovalNaming']}")
    if unavailable:
        print(f"    EVIDENCE-UNAVAILABLE (git unreadable, so UNTRACED cannot be claimed): "
              f"{len(unavailable)}  {unavailable[0].get('gitError') or ''}")
    for r in stale:
        print(f"      {r['decidedAt']}  age {r['ageDays']:>3}d  {r['lane'] or '?'}  {r['id']}  "
              f"{r['title'][:80]}")
    shortfall = approved_n - len(covered) - len(elsewhere) - len(only)
    print(f"  reconciliation: {len(covered)} gate-covered + {len(elsewhere)} card-outside + "
          f"{len(only)} no-card = {len(covered) + len(elsewhere) + len(only)} vs {approved_n} approved"
          f" -> {'RECONCILES' if shortfall == 0 else f'DOES NOT RECONCILE ({shortfall} unattributed)'}")
    return shortfall


# ---------------------------------------------------------------- report

def iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def age_days(decided: str) -> int | None:
    try:
        d = datetime.strptime(decided, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return int((datetime.now(timezone.utc) - d).days)


def audit(root: str, rows_file: str | None, map_path: str, db: str, cron: str) -> tuple[list[dict], int]:
    mapping = json.load(open(map_path, encoding="utf-8"))["rows"]
    probe = Probe(root, db, cron)
    out: list[dict] = []
    bad = 0

    for state, card_id, title in gate_rows(root, rows_file):
        if not state.startswith("APPROVED"):
            continue
        decided = state.split(":", 1)[1] if ":" in state else ""
        entry = mapping.get(card_id)
        row = {
            "card": card_id,
            "title": title,
            "decidedAt": decided,
            "ageDays": age_days(decided),
            "state": None,
            "change": None,
            "evidence": None,
            "probe": None,
            "probeOk": None,
        }
        if entry is None:
            row["state"] = "UNMAPPED"
            bad += 1
            out.append(row)
            continue
        row.update(state=entry["state"], change=entry.get("change"), evidence=entry.get("evidence"))
        if entry["state"] not in STATES:
            row["state"] = "BAD-STATE"
            bad += 1
        if "probe" in entry:
            ok, detail = probe.run(entry["probe"])
            row["probeOk"] = ok
            row["probe"] = detail
            if not ok:
                bad += 1
        out.append(row)
    return out, bad


def print_table(rows: list[dict], active: str) -> None:
    print(f"approval-apply-audit — population: gate rows with state APPROVED ({len(rows)} cards); "
          f"level: one card; clock: read {iso_now()}; RuleSet: {active}")
    print("  (card rows ONLY — approved asks with no roadmap card are counted in the STORE-ONLY "
          "section below, apr-rec-a31dac8c4c15)")
    print(f"{'STATE':<17}{'DECIDED':<12}{'AGE':>4}  CARD")
    for r in rows:
        flag = "" if r["probeOk"] in (None, True) else "  <-- PROBE-MISMATCH"
        print(f"{(r['state'] or '?'):<17}{r['decidedAt']:<12}{(r['ageDays'] if r['ageDays'] is not None else -1):>4}  {r['card']}{flag}")
    print()
    counts = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    print("COUNTS  " + "  ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    probed = sum(1 for r in rows if r["probeOk"] is not None)
    stale = [r for r in rows if r["state"] == "NOT-APPLIED" and (r["ageDays"] or 0) > AGE_DAYS]
    print(f"PROBED  {probed}/{len(rows)} rows machine-checked; {len(rows) - probed} judged on a cited reading (no probe)")
    print(f"STALE   {len(stale)} NOT-APPLIED older than {AGE_DAYS}d -> operator applies or drops:")
    for r in stale:
        print(f"        {r['decidedAt']}  {r['card']}")
    print()
    for r in rows:
        print(f"{r['card']}: {r['state']} — {r['change']}")
        print(f"    evidence: {r['evidence']}")
        if r["probe"]:
            print(f"    probe:    {'ok' if r['probeOk'] else 'MISMATCH'} — {r['probe']}")


def write_json(rows: list[dict], path: str, active: str, store_rows: list[dict] | None = None,
               covered: list[str] | None = None, approved: int | None = None,
               elsewhere: list[str] | None = None) -> None:
    doc = {
        "generatedAt": iso_now(),
        "card": "approval-apply-state-audit",
        "basis": {
            "population": "every row scripts/cron-gates/approval-queue-signature.py prints, filtered to APPROVED",
            "level": "one roadmap card",
            "clock": "this run",
            "ruleset": active,
        },
        "counts": {s: sum(1 for r in rows if r["state"] == s) for s in STATES},
        "rows": rows,
    }
    if store_rows is not None:
        doc["storeOnly"] = {
            "basis": {
                "population": "data/approvals.json items with status=approved that no gate-printed card owns",
                "level": "one approved ask",
                "clock": "this run",
                "evidence": "a git commit made after the approval whose message names the ask id",
            },
            "approvedAskTotal": approved,
            "gateCovered": len(covered or []),
            "cardOutsidePopulation": len(elsewhere or []),
            "counts": {s: sum(1 for r in store_rows if r["state"] == s)
                       for s in ("CARD-OUTSIDE-POPULATION", "COMMIT-EVIDENCE", "UNTRACED",
                                 "EVIDENCE-UNAVAILABLE")},
            "rows": store_rows,
        }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1)
    os.replace(tmp, path)


# ---------------------------------------------------------------- selftest

def selftest() -> int:
    """Fixture: 5 cards, one per state plus a mutation arm. Prints PASS/FAIL per arm."""
    fails = 0
    arms = 0

    def arm(name: str, cond: bool, detail: str = "") -> None:
        nonlocal fails, arms
        arms += 1
        if not cond:
            fails += 1
        print(f"  {'PASS' if cond else 'FAIL'}  {name}{(' — ' + detail) if detail and not cond else ''}")

    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "data"))
        os.makedirs(os.path.join(d, "src"))
        os.makedirs(os.path.join(d, "scripts"))
        os.makedirs(os.path.join(d, "prisma"))
        db = os.path.join(d, "prisma", "dev.db")
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE RuleSet (version INT, active INT, rulesJson TEXT, createdAt INT)")
        con.execute("INSERT INTO RuleSet VALUES (1,0,?,0)", (json.dumps({"minTimeToResolutionHours": 2}),))
        con.execute("INSERT INTO RuleSet VALUES (2,1,?,0)", (json.dumps({"minTimeToResolutionHours": 2, "blk": 60}),))
        con.execute("CREATE TABLE T (mid TEXT)")
        con.execute("INSERT INTO T VALUES (NULL)")
        con.commit()
        con.close()
        open(os.path.join(d, "src", "a.ts"), "w").write("x = 1\n")
        open(os.path.join(d, "src", "b.ts"), "w").write("c200MarketLegs.set(k, 1)\n")
        # js_where_not_contains fixture: a reporting LABEL and a select on the field, but no
        # filter in the WHERE clause (the shape query_bankroll.js has after 97815419).
        open(os.path.join(d, "src", "gate_ok.js"), "w").write(
            "const rows = await prisma.paperTrade.findMany({\n"
            "  where: { botId: 'B', status: { in: ['closed', 'resolved'] } },\n"
            "  select: { realizedPnl: true, fillStatus: true },\n"
            "});\n"
            "if (r.fillStatus === 'unfilled') { x = 1; }\n"
        )
        # Same file with the population ACTUALLY filtered -- the probe must catch this.
        open(os.path.join(d, "src", "gate_filtered.js"), "w").write(
            "const rows = await prisma.paperTrade.findMany({\n"
            "  where: { botId: 'B', fillStatus: { not: 'unfilled' } },\n"
            "  select: { realizedPnl: true },\n"
            "});\n"
        )
        open(os.path.join(d, "src", "gate_nowhere.js"), "w").write("x = 1\n")
        # sql_where_not_contains fixtures: raw SQL inside a string literal. sql_ok.py SELECTs the
        # field (a label) but does not filter on it -- the shape both ML exporters have today.
        open(os.path.join(d, "scripts", "sql_ok.py"), "w").write(
            'q = """\n'
            " SELECT pt.id, pt.fillStatus FROM PaperTrade pt\n"
            " WHERE pt.status IN ('resolved','closed') AND pt.isDemo = 0\n"
            " ORDER BY pt.openedAt ASC\n"
            '"""\n'
        )
        # the same query with the population ACTUALLY filtered -- this must fail the probe
        open(os.path.join(d, "scripts", "sql_filtered.py"), "w").write(
            'q = """\n'
            " SELECT pt.id FROM PaperTrade pt\n"
            " WHERE pt.status IN ('resolved','closed') AND pt.fillStatus <> 'unfilled'\n"
            " ORDER BY pt.openedAt ASC\n"
            '"""\n'
        )
        # a .ts template literal carrying the same shape, and a file with no SQL at all
        open(os.path.join(d, "scripts", "sql_ok.ts"), "w").write(
            "const raw = db.$queryRaw(`\n"
            "  SELECT pt.id, pt.fillStatus FROM PaperTrade pt\n"
            "  WHERE pt.status IN ('closed','resolved')\n"
            "  ORDER BY pt.openedAt ASC\n"
            "`);\n"
        )
        open(os.path.join(d, "scripts", "sql_nowhere.py"), "w").write('q = "SELECT 1"\n')

        open(os.path.join(d, "data", "art.json"), "w").write(json.dumps({"pe": 7987.32}))
        open(os.path.join(d, "cron.json"), "w").write("[]")
        json.dump({"cards": [
            {"id": "c-closed", "column": "Done", "title": "t",
             "tags": ["lane-a", "closed-2026-11-29", "cap-on-a-winning-cell"]},
        ]}, open(os.path.join(d, "data", "roadmap.json"), "w"))

        rows_file = os.path.join(d, "rows.txt")
        open(rows_file, "w").write(
            "APPROVED:2026-11-20 | c-applied | t\n"
            "APPROVED:2026-11-20 | c-absent | t\n"
            "APPROVED:2026-11-20 | c-old | t\n"
            "APPROVED:2026-11-20 | c-art | t\n"
            "APPROVED:2026-11-20 | c-unmapped | t\n"
            "APPROVED:2026-11-20 | c-tagged | t\n"
            "APPROVED:2026-11-20 | c-composite | t\n"
            "CLOSED-STORE-EXCLUDED | c-skip | t\n"
        )
        map_path = os.path.join(d, "map.json")
        json.dump({"rows": {
            "c-applied": {"state": "APPLIED", "change": "", "evidence": "", "probe": {"kind": "ruleset", "field": "blk", "expect": 60}},
            "c-absent": {"state": "NOT-APPLIED", "change": "", "evidence": "", "probe": {"kind": "grep_count", "globs": ["src/*.ts"], "pattern": "c200MarketLegs.delete", "expect": 0}},
            "c-old": {"state": "MEASUREMENT-ONLY", "change": "", "evidence": ""},
            "c-art": {"state": "APPLIED", "change": "", "evidence": "", "probe": {"kind": "json", "path": "data/art.json", "key": "pe", "expect": 7987.32}},
            "c-tagged": {"state": "WITHDRAWN", "change": "", "evidence": "", "probe": {"kind": "roadmap_tags", "card": "c-closed", "present": ["closed-2026-11-29"], "absent": ["reopened"]}},
            "c-composite": {"state": "WITHDRAWN", "change": "", "evidence": "", "probe": {"kind": "all", "probes": [{"kind": "roadmap_tags", "card": "c-closed", "present": ["closed-2026-11-29"]}, {"kind": "ruleset", "field": "blk", "expect": 60}]}},
        }}, open(map_path, "w"))

        rows, bad = audit(d, rows_file, map_path, db, os.path.join(d, "cron.json"))
        by = {r["card"]: r for r in rows}

        arm("population excludes non-APPROVED rows", "c-skip" not in by)
        arm("ruleset probe finds the live value on the ACTIVE version", by["c-applied"]["probeOk"] is True, by["c-applied"]["probe"])
        arm("ruleset probe names the introducing version", "introduced v2" in (by["c-applied"]["probe"] or ""), by["c-applied"]["probe"])
        arm("grep_count probe confirms an absent symbol", by["c-absent"]["probeOk"] is True, by["c-absent"]["probe"])
        arm("json probe matches a float exactly", by["c-art"]["probeOk"] is True, by["c-art"]["probe"])
        arm("unmapped card is UNMAPPED and counts as bad", by["c-unmapped"]["state"] == "UNMAPPED" and bad >= 1)
        arm("measurement-only row carries no probe", by["c-old"]["probeOk"] is None)
        arm("roadmap_tags probe matches tags on the live board", by["c-tagged"]["probeOk"] is True, by["c-tagged"]["probe"])
        arm("all: a composite passes when every sub-probe holds", by["c-composite"]["probeOk"] is True, by["c-composite"]["probe"])
        arm("all: the composite reports each sub-probe", "ok: " in (by["c-composite"]["probe"] or ""), by["c-composite"]["probe"])
        _probe = Probe(d, db, os.path.join(d, "cron.json"))
        ok_lbl, det_lbl = _probe.run({"kind": "js_where_not_contains", "path": "src/gate_ok.js", "field": "fillStatus"})
        arm("js_where_not_contains: a select/label on the field is NOT a population filter", ok_lbl, det_lbl)
        ok_flt, det_flt = _probe.run({"kind": "js_where_not_contains", "path": "src/gate_filtered.js", "field": "fillStatus"})
        arm("js_where_not_contains: the same field INSIDE the WHERE clause fails the probe",
            (not ok_flt) and "1/1 WHERE clause" in det_flt, det_flt)
        ok_none, det_none = _probe.run({"kind": "js_where_not_contains", "path": "src/gate_nowhere.js", "field": "fillStatus"})
        arm("js_where_not_contains: a file with no WHERE clause reads 'measured nothing', never PASS",
            (not ok_none) and "measured nothing" in det_none, det_none)
        ok_sql_lbl, det_sql_lbl = _probe.run({"kind": "sql_where_not_contains", "path": "scripts/sql_ok.py", "field": "fillStatus"})
        arm("sql_where_not_contains: a SELECT of the field is NOT a population filter", ok_sql_lbl, det_sql_lbl)
        ok_sql_ts, det_sql_ts = _probe.run({"kind": "sql_where_not_contains", "path": "scripts/sql_ok.ts", "field": "fillStatus"})
        arm("sql_where_not_contains: reads a .ts template-literal query too", ok_sql_ts, det_sql_ts)
        ok_sql_flt, det_sql_flt = _probe.run({"kind": "sql_where_not_contains", "path": "scripts/sql_filtered.py", "field": "fillStatus"})
        arm("sql_where_not_contains: the field INSIDE the SQL WHERE clause fails the probe",
            (not ok_sql_flt) and "1/1 SQL WHERE clause" in det_sql_flt, det_sql_flt)
        ok_sql_none, det_sql_none = _probe.run({"kind": "sql_where_not_contains", "path": "scripts/sql_nowhere.py", "field": "fillStatus"})
        arm("sql_where_not_contains: a file with no SQL WHERE reads 'measured nothing', never PASS",
            (not ok_sql_none) and "measured nothing" in det_sql_none, det_sql_none)
        arm("age computed in days", by["c-applied"]["ageDays"] is not None and by["c-applied"]["ageDays"] >= 0)

        # ---- store-only population: every approved ask is accounted for, in a closed vocabulary.
        json.dump({"items": [
            {"id": "apr-c-applied", "status": "approved", "decidedAt": "2026-11-20T00:00:00Z", "lane": "A"},
            {"id": "apr-c-closed", "status": "approved", "decidedAt": "2026-11-20T00:00:00Z", "lane": "A"},
            {"id": "apr-rec-deadbeef0001", "status": "approved", "decidedAt": "2026-11-20T00:00:00Z", "lane": "B"},
            {"id": "apr-rec-deadbeef0002", "status": "approved", "decidedAt": "2026-09-01T00:00:00Z", "lane": "B"},
            {"id": "apr-rec-deadbeef0003", "status": "declined", "decidedAt": "2026-11-20T00:00:00Z", "lane": "B"},
        ]}, open(os.path.join(d, "data", "approvals.json"), "w"))
        real_gate = _load_gate(ROOT)
        fake_commits = [("a" * 40, "2026-11-21", "worker: shipped apr-rec-deadbeef0001 (fixture)")]
        srows, scovered, selse, sapproved = store_only_rows(
            d, ["c-applied"], fake_commits, None, gate=real_gate)
        sby = {r["id"]: r for r in srows}
        arm("store-only: a declined ask is not in the approved population", "apr-rec-deadbeef0003" not in sapproved)
        arm("store-only: an ask its printed card owns is GATE-COVERED, not listed",
            "apr-c-applied" in scovered and "apr-c-applied" not in sby)
        arm("store-only: an ask owning an unprinted card is CARD-OUTSIDE-POPULATION",
            sby["apr-c-closed"]["state"] == "CARD-OUTSIDE-POPULATION", sby["apr-c-closed"]["state"])
        arm("store-only: a naming commit after approval reads COMMIT-EVIDENCE",
            sby["apr-rec-deadbeef0001"]["state"] == "COMMIT-EVIDENCE", sby["apr-rec-deadbeef0001"]["state"])
        # The label has always said AFTER the approval; before 2026-12-12 the code never checked.
        early_commits = [("b" * 40, "2026-10-01", "worker: discussed apr-rec-deadbeef0001 before it was approved")]
        erows, _ec, _ee, _ea = store_only_rows(d, ["c-applied"], early_commits, None, gate=real_gate)
        eby = {r["id"]: r for r in erows}
        arm("store-only: a naming commit BEFORE the approval is NOT evidence",
            eby["apr-rec-deadbeef0001"]["state"] == "UNTRACED", eby["apr-rec-deadbeef0001"]["state"])
        arm("store-only: an unnamed ask reads UNTRACED, never APPLIED",
            sby["apr-rec-deadbeef0002"]["state"] == "UNTRACED", sby["apr-rec-deadbeef0002"]["state"])
        arm("store-only: the store vocabulary is disjoint from the card vocabulary",
            not any(r["state"] in STATES for r in srows))
        arm("store-only: 2 card-owned + 1 card-outside + 2 no-card = 5 approved -> reconciles",
            print_store_section(srows, scovered, selse, len(sapproved)) == 0)
        urows, _uc, _ue, _ua = store_only_rows(
            d, ["c-applied"], None, "git unreadable (fixture)", gate=real_gate)
        arm("store-only: unreadable git reads EVIDENCE-UNAVAILABLE, never UNTRACED",
            {r["state"] for r in urows} >= {"EVIDENCE-UNAVAILABLE"}
            and "UNTRACED" not in {r["state"] for r in urows})
        json.dump({"items": [
            {"id": "apr-rec-only", "status": "approved", "decidedAt": "2026-11-20T00:00:00Z"},
        ]}, open(os.path.join(d, "data", "approvals.json"), "w"))
        json.dump({"cards": []}, open(os.path.join(d, "data", "roadmap.json"), "w"))
        # reconciliation is arithmetic over the three classes, so a dropped class is caught by
        # mutating the input, not by trusting the print: an ask that matches nothing must appear.
        bad_rows, _b1, _b2, bad_ids = store_only_rows(
            d, ["c-applied"], fake_commits, None, gate=real_gate)
        arm("mutation: an ask matching no card lands in the store-only class",
            [r["id"] for r in bad_rows] == ["apr-rec-only"])

        # MUTATION: the code gains the delete call -> the NOT-APPLIED verdict must break.
        open(os.path.join(d, "src", "b.ts"), "w").write("c200MarketLegs.set(k, 1)\nc200MarketLegs.delete(k)\n")
        rows2, bad2 = audit(d, rows_file, map_path, db, os.path.join(d, "cron.json"))
        by2 = {r["card"]: r for r in rows2}
        arm("mutation: adding the delete call flips the probe to MISMATCH", by2["c-absent"]["probeOk"] is False and bad2 > bad)

        # MUTATION: a wrong expected value on the RuleSet arm must also fail.
        json.dump({"rows": {"c-applied": {"state": "APPLIED", "change": "", "evidence": "", "probe": {"kind": "ruleset", "field": "blk", "expect": 25}}}}, open(map_path, "w"))
        rows3, bad3 = audit(d, rows_file, map_path, db, os.path.join(d, "cron.json"))
        by3 = {r["card"]: r for r in rows3}
        arm("mutation: a map claiming 25 while live reads 60 MISMATCHes", by3["c-applied"]["probeOk"] is False)

        # MUTATION: dropping a required roadmap tag must flip its probe (and the composite).
        # The ruleset mutation above replaced the map, so restore the two rows this arm reads.
        json.dump({"rows": {
            "c-tagged": {"state": "WITHDRAWN", "change": "", "evidence": "", "probe": {"kind": "roadmap_tags", "card": "c-closed", "present": ["closed-2026-11-29"]}},
            "c-composite": {"state": "WITHDRAWN", "change": "", "evidence": "", "probe": {"kind": "all", "probes": [{"kind": "roadmap_tags", "card": "c-closed", "present": ["closed-2026-11-29"]}, {"kind": "ruleset", "field": "blk", "expect": 60}]}},
        }}, open(map_path, "w"))
        json.dump({"cards": [{"id": "c-closed", "column": "Backlog", "title": "t", "tags": ["lane-a"]}]},
                  open(os.path.join(d, "data", "roadmap.json"), "w"))
        rows4, bad4 = audit(d, rows_file, map_path, db, os.path.join(d, "cron.json"))
        by4 = {r["card"]: r for r in rows4}
        arm("mutation: a dropped roadmap tag MISMATCHes", by4["c-tagged"]["probeOk"] is False, by4["c-tagged"]["probe"])

        # MUTATION: an empty composite must never pass, and an unknown sub-kind must fail closed.
        probe = Probe(d, db, os.path.join(d, "cron.json"))
        ok_empty, det_empty = probe.run({"kind": "all", "probes": []})
        arm("mutation: an empty 'all' refuses to pass", ok_empty is False, det_empty)
        ok_unk, det_unk = probe.run({"kind": "all", "probes": [{"kind": "nonsense"}]})
        arm("mutation: an unknown sub-kind fails closed", ok_unk is False, det_unk)

    print(f"selftest: {arms - fails}/{arms} arms")
    return 0 if fails == 0 else 1


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--rows-file", default=None)
    ap.add_argument("--map", default=None)
    ap.add_argument("--db", default=None)
    ap.add_argument("--cron", default=os.path.expanduser("~/.hermes/cron/jobs.json"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    root = args.root
    map_path = args.map or os.path.join(root, "data", "approval-apply-map.json")
    db = args.db or os.path.join(root, "prisma", "dev.db")

    rows, bad = audit(root, args.rows_file, map_path, db, args.cron)
    ver, _, when = Probe(root, db, args.cron)._active_rules()
    print_table(rows, f"v{ver} ({when})")

    card_ids = [r["card"] for r in rows]
    commits, git_err = _git_commits(root)
    store_rows, covered, elsewhere, approved_ids = store_only_rows(root, card_ids, commits, git_err)
    shortfall = print_store_section(store_rows, covered, elsewhere, len(approved_ids))

    if args.json:
        write_json(rows, args.json, f"v{ver} ({when})", store_rows=store_rows,
                   covered=covered, approved=len(approved_ids), elsewhere=elsewhere)
        print(f"\nwrote {args.json}")
    if bad:
        return 1
    # A DOCTRINE fence, not a data verdict: if an approved ask is neither card-owned nor listed,
    # the audit's own decomposition is incomplete and must say so loudly instead of reading clean.
    return 2 if shortfall else 0


if __name__ == "__main__":
    sys.exit(main())
