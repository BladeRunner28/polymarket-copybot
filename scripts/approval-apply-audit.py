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
              file, the PaperTrade schema, the cron job list, a scoped grep, or a roadmap
              card's own tags. `all` composes several probes and holds only if EVERY one holds,
              so a row that needs two observations (e.g. "the card is closed" AND "the live
              RuleSet does not carry the capped value") cannot be satisfied by half of them.
              A probe that DISAGREES prints PROBE-MISMATCH and exits 1 — the map may not
              assert a state the live tree contradicts.
  age         a card that reads NOT-APPLIED with a decidedAt older than 14 days is the
              operator's to apply or explicitly drop (the card's own RE-OPEN condition).

WHAT IT NEVER DOES
------------------
No RuleSet write, no apply-v*.ts, no prisma write, no file outside --json-out. The DB is opened
`file:...?mode=ro`. Nothing about a rule, size, gate or settlement path changes here.

REVERT: delete this script, data/approval-apply-map.json and data/approval-apply-state.json.

Run:
  python3 scripts/approval-apply-audit.py                 # table
  python3 scripts/approval-apply-audit.py --json out.json # also write the artifact
  python3 scripts/approval-apply-audit.py --selftest      # fixture, 9 arms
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


def _glob(root: str, pattern: str) -> list[str]:
    import glob as _g

    return sorted(_g.glob(os.path.join(root, pattern), recursive=True))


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


def write_json(rows: list[dict], path: str, active: str) -> None:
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
        arm("age computed in days", by["c-applied"]["ageDays"] is not None and by["c-applied"]["ageDays"] >= 0)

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
    if args.json:
        write_json(rows, args.json, f"v{ver} ({when})")
        print(f"\nwrote {args.json}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
