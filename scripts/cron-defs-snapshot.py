#!/usr/bin/env python3
"""Snapshot the Hermes cron FLEET DEFINITION into the repo (self-audit 2026-12-24, Lane B).

WHY: ~/.hermes/cron/jobs.json is the only place the ~74 scheduled jobs' definitions live
(id, name, schedule, script, prompt, enabled, deliver / failure_deliver). It is not a git
repo and it is not in the backup script's REPOS list, so a disk loss or a bad edit takes the
whole fleet with nothing to restore from. The 2026-12-23 delivery-lane repair of three jobs
and the 2026-12-24 repair of nine more both landed in that file alone.

WHAT IT WRITES: the DEFINITION fields only. The per-tick state (last_run_at, last_output,
next_run_at, repeat.completed, failure_streak, last_dispatch ...) changes every run and would
make every night a ~268 KB diff; the definition is stable and changes only when a job is
edited, so the nightly git backup becomes a versioned fleet history.

CONTRACT
  unchanged -> exit 0, no output (the backup stays silent)
  changed   -> write atomically, print one line, exit 0
  unreadable / malformed jobs.json -> print one line, exit 2 (never a clean silent run)
"""
import json
import os
import sys

DEF_KEYS = (
    "id", "name", "prompt", "script", "no_agent", "schedule", "schedule_display",
    "enabled", "deliver", "failure_deliver", "origin", "skills", "skill",
    "model", "provider", "base_url", "workdir", "context_from",
    "monitor_script", "monitor_url", "enabled_toolsets", "created_at",
)


def definitions(source):
    with open(source) as fh:
        raw = json.load(fh)
    jobs = raw if isinstance(raw, list) else raw.get("jobs", raw)
    if isinstance(jobs, dict):
        jobs = list(jobs.values())
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("jobs.json carries no job list")
    out = []
    for j in jobs:
        rec = {}
        for k in DEF_KEYS:
            if k in j:
                if k == "origin" and isinstance(j.get(k), dict):
                    # keep the routing identity only (chat target), not the capturing user
                    rec[k] = {kk: j[k].get(kk) for kk in ("platform", "chat_id", "thread_id")}
                else:
                    rec[k] = j.get(k)
        rep = j.get("repeat") or {}
        if isinstance(rep, dict) and rep.get("times") is not None:
            rec["repeat_times"] = rep.get("times")
        out.append(rec)
    out.sort(key=lambda r: str(r.get("id")))
    with open(source) as fh:
        pass
    enabled = sum(1 for r in out if r.get("enabled", True))
    return {"source": "~/.hermes/cron/jobs.json", "jobs": len(out), "enabled": enabled, "defs": out}


def main(argv):
    if len(argv) != 3:
        print("usage: cron-defs-snapshot.py <jobs.json> <out.json>", file=sys.stderr)
        return 2
    src, dst = argv[1], argv[2]
    if not os.path.exists(src):
        print(f"hermes cron defs: {src} missing — the fleet definition was NOT snapshotted")
        return 2
    try:
        snap = definitions(src)
    except Exception as e:  # malformed/truncated file is an alert, not a quiet night
        print(f"hermes cron defs: cannot parse {src} ({type(e).__name__}: {e}) — NOT snapshotted")
        return 2
    body = json.dumps(snap, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    prev = None
    if os.path.exists(dst):
        with open(dst, errors="replace") as fh:
            prev = fh.read()
    if prev == body:
        return 0
    tmp = dst + ".tmp"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(tmp, "w") as fh:
        fh.write(body)
    os.replace(tmp, dst)
    old_n = None
    if prev:
        try:
            old_n = json.loads(prev).get("jobs")
        except Exception:
            old_n = "?"
    print(f"hermes cron defs: snapshot updated — {snap['jobs']} jobs "
          f"({snap['enabled']} enabled), was {old_n if old_n is not None else 'absent'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
