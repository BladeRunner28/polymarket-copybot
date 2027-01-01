#!/usr/bin/env python3
"""Hermes cron health watcher — alert when a scheduled job is failing or has gone quiet.

WHY THIS EXISTS: on 2026-10-13 a load-time crash in the copybot repo (TDZ
ReferenceError in src/lib/fill-intent.ts) killed three cron jobs for 16h — 109
failed runs, 0 notifications — because all three are `deliver: local` and nothing
in the system ever read the `failure_streak` that jobs.json records for every job.
The outage was finally caught by the 07:00 tuning review, 12h late. This watcher
reads that counter every 15 minutes instead.

Silent when everything is healthy (empty stdout = nothing is delivered), which is
the Hermes watchdog convention: it only makes noise when something is wrong.

Alerts on:
  * a job reaching MIN_STREAK consecutive failures (new incident)
  * a job already alerted growing by ALERT_EVERY more failures (still down)
  * a 6-hourly reminder while a job stays down (don't let a long outage go quiet)
  * a RECOVERY line once a job returns to ok (closes the thread)

MIN_STREAK is a count of FAILED RUNS, so it is only a sane unit for a job that runs many
times a day. For a job that runs once a day or once a week, 3 failures is 3 days or 3
WEEKS: on 2026-11-12 two weekly jobs (copybot-research-weekly, ML data-feed scout) sat at
failure_streak=1 with last_status=error from the Nov 9 HTTP 402 outage and the watcher
said, verbatim, "nothing to send — 0/2 jobs ok". Their next attempt is Nov 16, so nothing
would have alerted before then. Jobs whose schedule period is >= LONG_GAP_MIN now trip at
ONE failed run. They are deduped on the failing RUN (last_run_at), not on a reminder
clock: for a job whose next dispatch is a week away there is nothing to re-remind about
and a 6-hourly timer would just repeat the same line ~28 times before the retry.

Also flags jobs that are enabled but QUIET: interval-scheduled jobs whose last run
is older than 3x their interval + grace. Scope note: quiet-detection covers
interval schedules only (the copybot core: monitor 10m, update-pnl 60m, watchdogs
5/15m); cron-expression and one-shot schedules are judged on failure_streak alone,
because guessing a cron's expected gap produces false alarms.

...and PAST DUE: any enabled job whose recorded next_run_at is more than
PAST_DUE_MIN minutes behind now. This is the one outage class the failure counter
is structurally blind to — a job the scheduler never dispatches writes no error,
keeps last_status=ok and failure_streak=0, and a cron-expression job is outside the
quiet test above. next_run_at is not a guess: the scheduler writes the exact instant
it intends to fire, so "that instant was 45+ minutes ago and nothing ran" is
evidence, not a modelled expectation.

READ-ONLY on jobs.json — this script never writes it. Its own state lives beside
it (~/.hermes/cron/cron-health-watch-state.json), outside every repo, so the
daily git backup never sees it and a lost state file costs at most one repeat
alert.

Usage:  python3 cron-health-watch.py [--verbose]
Exit:   0 always (a watchdog that fails when it cannot read its input has no way
        to tell you about it).
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

CRON_DIR = Path.home() / ".hermes" / "cron"
# CRON_HEALTH_JOBS / CRON_HEALTH_STATE let a test point this at a fixture instead
# of the live scheduler state (the only reason they exist — production uses the
# defaults, and an unset override can never change behavior).
JOBS_FILE = Path(os.environ.get("CRON_HEALTH_JOBS") or (CRON_DIR / "jobs.json"))
STATE_FILE = Path(os.environ.get("CRON_HEALTH_STATE") or (CRON_DIR / "cron-health-watch-state.json"))

MIN_STREAK = 3          # failures before a job is an incident
ALERT_EVERY = 10        # re-alert when an already-alerted job grows by this many
REMIND_HOURS = 6        # reminder cadence while a job stays down
QUIET_FACTOR = 3        # interval job is quiet if now - last_run > factor * interval
QUIET_GRACE_MIN = 20    # plus this much slack (dispatch lateness measured ~45-60s)
PAST_DUE_MIN = 45       # a next_run_at this far behind now means the job was not dispatched
PAST_DUE_LIST = 8       # names quoted per past-due line before collapsing to a count
ERR_SNIPPET = 220       # chars of the last error kept in the alert
LONG_GAP_MIN = 18 * 60  # schedule period at/over this = "runs at most once a day" (see docstring)


def load_json(path: Path, default):
    try:
        with path.open() as fh:
            return json.load(fh)
    except Exception:
        return default


def parse_ts(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / (1000 if value > 1e11 else 1), timezone.utc)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def fmt(ts: datetime | None, tzname: str | None = None) -> str:
    """Local wall time plus ITS OWN zone abbreviation.

    The label used to be the literal "CDT" for every alert, all year. America/Chicago is
    CST from 2026-11-01, so from that date every line would have read e.g. "04:30 CDT"
    for 10:30Z — an hour wrong for anyone converting back to UTC (measured: fmt of
    2026-12-15T10:30Z printed '2026-12-15 04:30 CDT'). %Z takes the abbreviation from the
    same astimezone() conversion as the hour, so the two can no longer disagree.
    """
    if ts is None:
        return "never"
    local = ts.astimezone()
    return local.strftime("%Y-%m-%d %H:%M ") + (tzname or local.strftime("%Z") or "local")


STRONG = ("referenceerror", "typeerror", "syntaxerror", "rangeerror", "error:", "cannot access",
          "cannot find", "enoent", "econnrefused", "traceback", "exception", "timed out", "timeout",
          "assertion", "not found")
WEAK = ("failed", "refused", "denied", "elided")
BOILER = ("script exited with code", "stdout:", "stderr:", "=== run",
          # 2026-12-11 self-audit (Lane B): "traceback" is in STRONG, so the traceback HEADER
          # matched it first and became the paged diagnosis. Measured on the live
          # copybot-calibrate-premium alert: the detail line read, verbatim,
          # "↳ Traceback (most recent call last):" while the informative line (the ImportError
          # that actually failed the run) sat four lines below it. The header names no error;
          # it is the same boilerplate class as "Script exited with code". Skip it so STRONG
          # lands on the line that says what broke.
          "traceback (most recent call last)")
NOISE = ("node.js v", "at ", "at object.", "^", "code:", "elided")
SKIP_HDR = ("#", "##", "**job id", "**run time", "**mode", "**status", "---")


def error_lines(text: str | None, *, allow_headers: bool = False) -> list[str]:
    out = []
    for ln in str(text or "").splitlines():
        ln = ln.strip()
        if not ln or any(ln.lower().startswith(b) for b in BOILER):
            continue
        if any(ln.lower().startswith(n) for n in NOISE):
            continue
        if not allow_headers and any(ln.lower().startswith(h) for h in SKIP_HDR):
            continue
        out.append(ln)
    return out


def first_error_line(err: str | None, job: dict | None = None) -> str:
    """The most informative single line of a job's failure.

    Hermes stores only a TRUNCATED `last_error` in jobs.json (measured: a Node stack
    trace cut to its frames, the `ReferenceError` line gone), and the on-disk run
    capture in ~/.hermes/cron/output/<job_id>/*.md is tail-truncated the same way —
    a job whose script pipes through `tail -6` can lose the error line from BOTH.
    So: prefer a line that names a concrete error, accept a vaguer failure word next,
    and otherwise say plainly that the text was not captured rather than printing a
    stack frame as if it were the diagnosis.
    """
    sources = [err, newest_output(job) if job else None]
    for wanted in (STRONG, WEAK):
        for source in sources:
            for ln in error_lines(source):
                if any(k in ln.lower() for k in wanted):
                    return ln[:ERR_SNIPPET]
    lines = error_lines(err)
    # A traceback's DIAGNOSIS is its last non-empty line — Python guarantees the
    # "ExceptionType: message" line there — while the lines above it are frames and source. The
    # "Traceback (most recent call last):" header is now boilerplate (2026-12-11), so a traceback
    # carrying no STRONG/WEAK line would otherwise fall through to a frame or to `main()`, i.e. a
    # stack line printed as if it were the diagnosis, which this function's docstring forbids.
    # Measured on a header+frames-only traceback: OLD returned the header, the frame filter alone
    # returned `main()`; the last line is the one that names the exception.
    if err and any(ln.strip().lower().startswith("traceback (most recent call last)")
                   for ln in str(err).splitlines()):
        cand = [ln.strip() for ln in str(err).splitlines() if ln.strip()]
        if cand and not cand[-1].lower().startswith('file "'):
            return cand[-1][:ERR_SNIPPET]
    if lines:
        return lines[0][:ERR_SNIPPET]
    return "(error text not captured — the run capture is tail-truncated; read the job's own log)"


def newest_output(job: dict) -> str | None:
    """Full text of a job's most recent run output, if it is on disk.

    jobs.json truncates last_error; ~/.hermes/cron/output/<job_id>/*.md has the
    whole run. Only ever called for a job that is already failing, so the read cost
    is bounded to the number of unhealthy jobs.
    """
    jid = job.get("id")
    if not jid:
        return None
    outdir = CRON_DIR / "output" / jid
    try:
        files = sorted((p for p in outdir.glob("*.md")), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            return None
        with files[0].open(errors="replace") as fh:
            return fh.read()
    except Exception:
        return None


def expected_interval_minutes(job: dict) -> int | None:
    """Only interval schedules — see the module docstring for why."""
    sched = job.get("schedule") or {}
    if sched.get("kind") == "interval" and sched.get("minutes"):
        try:
            return int(sched["minutes"])
        except Exception:
            return None
    return None


def schedule_period_minutes(job: dict) -> int | None:
    """How long one full cycle takes — the unit that makes a failure COUNT meaningful.

    Interval jobs state it. Cron-expression and one-shot jobs do not, but jobs.json
    records the two instants either side of the cycle: last_run_at → next_run_at. That
    gap is the period the scheduler itself is keeping, measured rather than modelled
    (copybot-research-weekly: 2026-11-09T08:31 → 2026-11-16T08:30 = 10,079 min).

    Returns None when the gap cannot be read (never run, no next_run_at, paused) — those
    jobs keep the old failure-count threshold, because guessing a period is how you get
    false alarms. A negative or absurd gap is also None.
    """
    iv = expected_interval_minutes(job)
    if iv is not None:
        return iv
    last = parse_ts(job.get("last_run_at"))
    nxt = parse_ts(job.get("next_run_at"))
    if last is None or nxt is None:
        return None
    gap = int((nxt - last).total_seconds() // 60)
    if gap <= 0 or gap > 400 * 24 * 60:  # 0/negative = stale clock, >400d = not a period
        return None
    return gap


def main() -> int:
    jobs_doc = load_json(JOBS_FILE, {})
    jobs = jobs_doc.get("jobs", []) if isinstance(jobs_doc, dict) else jobs_doc
    if isinstance(jobs, dict):
        jobs = list(jobs.values())
    if not jobs:
        # Unreadable/empty jobs.json is itself worth one line, but do not spam on
        # a transient read failure: report it and exit.
        print(f"⚠️ **cron-health-watch cannot read {JOBS_FILE}** — jobs.json is empty or unreadable at "
              f"{fmt(datetime.now(timezone.utc))}. No job status could be checked.")
        return 0

    now = datetime.now(timezone.utc)
    state = load_json(STATE_FILE, {})
    if not isinstance(state, dict):
        state = {}

    new_lines: list[str] = []
    recovered: list[str] = []
    still_down: list[str] = []
    quiet: list[str] = []
    past_due: list[tuple[str, int, str]] = []
    silent_delivery: list[str] = []

    for job in jobs:
        if not job.get("enabled"):
            state.pop(job.get("id", ""), None)
            continue
        jid = job.get("id") or job.get("name") or "?"
        name = job.get("name") or jid
        streak = int(job.get("failure_streak") or 0)
        status = str(job.get("last_status") or "")
        rec = state.get(jid) or {}
        period = schedule_period_minutes(job)
        long_gap = period is not None and period >= LONG_GAP_MIN
        # A once-a-week job cannot fail 3 times before it next runs, so the count-based
        # threshold is out of reach for it by construction; one failed run = one lost week.
        min_streak = 1 if long_gap else MIN_STREAK

        # SILENT-FAILURE PATH — 2027-01-01 self-audit (Lane B): a job with deliver=local (or
        # none) and no failure_deliver writes its failures to a local log nobody reads. The
        # incident this watcher was built for (2026-10-13, 109 failed runs, 0 notifications)
        # was exactly that shape, yet the watcher only judged failure_streak — so a brand-new
        # job created with deliver=local and no failure_deliver would fail forever while this
        # script printed "nothing to send". Measured on live jobs.json 2027-01-01 06:5x: 0 of
        # 74 enabled jobs are in that state (12 local rows all carry a failure_deliver), so
        # this is a guard, not a correction; it alerts once per job (deduped by state key, so
        # a static property cannot nag) and re-arms when the job is fixed or disabled.
        _deliv = job.get("deliver")
        if isinstance(_deliv, (dict, list)):
            _deliv = json.dumps(_deliv)
        _deliv = str(_deliv or "").strip().lower()
        tkey = f"nofaildeliver:{jid}"
        if _deliv in ("", "local", "none") and not job.get("failure_deliver"):
            trec = state.get(tkey) or {}
            if trec.get("alerted_at") is None:
                silent_delivery.append(str(name))
                state[tkey] = {"alerted_at": now.isoformat()}
        else:
            state.pop(tkey, None)

        if streak >= min_streak:
            since = rec.get("down_since") or job.get("last_run_at")
            last_alert = parse_ts(rec.get("alerted_at"))
            alerted_streak = int(rec.get("alerted_streak") or 0)
            if long_gap:
                # Dedupe on the RUN, not on the clock: this failure cannot be retried
                # until next_run_at, so a 6h reminder would repeat the same line for days.
                run_id = str(job.get("last_run_at"))
                due = rec.get("alerted_for") != run_id
            else:
                due = (
                    rec.get("alerted_streak") is None
                    or streak >= alerted_streak + ALERT_EVERY
                    or (last_alert is not None and now - last_alert >= timedelta(hours=REMIND_HOURS))
                )
            if due:
                head = f"🔴 `{name}` — {streak} consecutive failures"
                detail = f"   ↳ {first_error_line(job.get('last_error'), job)}"
                when = f"   ↳ last run {fmt(parse_ts(job.get('last_run_at')))} · down since {fmt(parse_ts(since))}" if since else ""
                if job.get("script"):
                    scr = str(job["script"])
                    runner = "python3" if scr.endswith(".py") else "bash"
                    rerun = f"   ↳ re-run: `{runner} ~/.hermes/scripts/{scr}`"
                else:
                    rerun = ""
                new_lines.append(head)
                new_lines.append(detail)
                if rerun:
                    new_lines.append(rerun)
                if when:
                    new_lines.append(when)
                if long_gap:
                    # Name the thing that makes this different: one failure already costs a
                    # whole cycle, and nothing retries before next_run_at.
                    new_lines.append(
                        f"   ↳ runs every ~{int(round((period or 0) / 60))}h, so ONE failed run = a whole cycle lost"
                        f" and the next attempt is {fmt(parse_ts(job.get('next_run_at')))} — this job cannot"
                        f" reach {MIN_STREAK} failures without {MIN_STREAK} dead cycles"
                    )
            else:
                still_down.append(f"`{name}` ({streak})")
            state[jid] = {
                # The reminder clock must NOT be reset by a silent tick. It used to be
                # written as now() on every pass, including the passes that emitted
                # nothing, so "now - alerted_at >= 6h" was unreachable for any job that
                # ticks more often than every 6h: a 10-minute job with a live outage
                # re-read its own alert age as ~10 minutes, forever. Measured before the
                # fix: a job 5h50m past its alert took a silent tick and its alerted_at
                # jumped 350 minutes forward (07:03 -> 12:53); the next tick still said
                # nothing. The only re-alert left was ALERT_EVERY failures, i.e. 10 more
                # runs — 100 minutes for a 10m job but 10 HOURS for the hourly one and
                # 10 DAYS for the daily EOD report. Now the stamp only moves when an
                # alert is actually sent.
                "alerted_at": now.isoformat() if due else (rec.get("alerted_at") or now.isoformat()),
                "alerted_streak": streak if due else (alerted_streak or streak),
                "down_since": rec.get("down_since") or since,
            }
            if long_gap:
                # Run identity for the once-per-failing-run dedupe above. Kept only while
                # this run is the one alerted on; a new failing run re-arms the alert.
                state[jid]["alerted_for"] = rec.get("alerted_for") if not due else str(job.get("last_run_at"))
            continue

        # healthy path — is this a recovery we already alerted on?
        if rec.get("alerted_at"):
            down_since = parse_ts(rec.get("down_since"))
            dur = ""
            if down_since:
                mins = int((now - down_since).total_seconds() // 60)
                dur = f" after {mins // 60}h {mins % 60}m down" if mins >= 60 else f" after {mins}m down"
            recovered.append(f"✅ `{name}` recovered{dur} — back to ok ({int(rec.get('alerted_streak') or 0)} failures)")
        state.pop(jid, None)

        # quiet check (interval jobs only) — deduped like the failure alerts, or it
        # would repeat the same line every 15 minutes for as long as the job is quiet
        iv = expected_interval_minutes(job)
        last = parse_ts(job.get("last_run_at"))
        qkey = f"quiet:{jid}"
        is_quiet = (
            iv is not None
            and last is not None
            and job.get("state") not in ("paused", "completed")
            and now - last > timedelta(minutes=iv * QUIET_FACTOR + QUIET_GRACE_MIN)
        )
        if is_quiet:
            qrec = state.get(qkey) or {}
            qlast = parse_ts(qrec.get("alerted_at"))
            if qlast is None or (now - qlast) >= timedelta(hours=REMIND_HOURS):
                quiet.append(
                    f"🟡 `{name}` is QUIET — last run {fmt(last)} but it is scheduled every {iv}m "
                    f"(expected within ~{iv * QUIET_FACTOR + QUIET_GRACE_MIN}m). No failure recorded, so nothing crashed: "
                    f"check the scheduler/gateway is alive."
                )
                state[qkey] = {"alerted_at": now.isoformat()}
        else:
            state.pop(qkey, None)

        # dispatch check — is the scheduler still PICKING THIS JOB UP? (any schedule kind)
        # A job that is never dispatched records no failure at all, so the failure counter
        # and the interval quiet test between them cannot see it: measured on the old
        # script, an enabled job with next_run_at 3h in the past, last_status=ok and
        # failure_streak=0 produced "all quiet — 1/1 jobs ok", and a job that had NEVER
        # run (last_run_at=null, next_run_at 5h past) produced the same line. Job b is the
        # harder case: the quiet test needs last_run_at, so "never ran" can never be quiet.
        nxt = parse_ts(job.get("next_run_at"))
        pkey = f"pastdue:{jid}"
        late_min = (
            int((now - nxt).total_seconds() // 60)
            if nxt is not None and job.get("state") not in ("paused", "completed")
            else None
        )
        if late_min is not None and late_min > PAST_DUE_MIN:
            prec = state.get(pkey) or {}
            plast = parse_ts(prec.get("alerted_at"))
            if plast is None or (now - plast) >= timedelta(hours=REMIND_HOURS):
                past_due.append((str(name), late_min, str(job.get("state"))))
                state[pkey] = {"alerted_at": now.isoformat()}
        else:
            state.pop(pkey, None)

    # persist state before printing, so a delivery failure cannot cause an alert loop
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1, sort_keys=True))
        tmp.replace(STATE_FILE)
    except Exception as exc:  # never let state IO kill the alert
        print(f"⚠️ cron-health-watch could not persist state ({exc})", file=sys.stderr)

    out: list[str] = []
    if new_lines:
        n = sum(1 for l in new_lines if l.startswith("🔴"))
        out.append(f"🚨 **Cron health — {n} job(s) failing** ({fmt(now)})")
        out.append("")
        out.extend(new_lines)
        out.append("")
        out.append("Fix path: read the job's last output in `~/.hermes/cron/output/<job_id>/`, then re-run its script "
                   "directly (`bash ~/.hermes/scripts/<job>.sh`). This watcher alerts at "
                   f"{MIN_STREAK} consecutive failures — ONE for a job that runs less than once a day, because "
                   f"a single failed run already costs a whole cycle — and reminds every {REMIND_HOURS}h while a job stays down.")
    if recovered:
        out.extend(recovered)
    if quiet:
        out.extend(quiet)
    if past_due:
        past_due.sort(key=lambda x: -x[1])
        shown = ", ".join(f"`{n}` (+{m}m)" for n, m, _ in past_due[:PAST_DUE_LIST])
        more = f" … and {len(past_due) - PAST_DUE_LIST} more" if len(past_due) > PAST_DUE_LIST else ""
        out.append(
            f"🟠 **{len(past_due)} enabled job(s) PAST DUE** — next_run_at is more than {PAST_DUE_MIN}m "
            f"behind now and nothing ran, with no failure recorded: {shown}{more}. A job the scheduler never "
            f"dispatches writes no error and keeps last_status=ok, so this is the one outage class the failure "
            f"counter cannot see. Check the gateway/scheduler is alive (the copybot interval jobs will also go "
            f"QUIET, 65m after their last run)."
        )
    if still_down and new_lines:
        out.append("")
        out.append("Still down (no new alert): " + ", ".join(still_down))
    if silent_delivery:
        out.append("")
        out.append(
            f"🔴 **{len(silent_delivery)} enabled job(s) whose FAILURES DELIVER NOWHERE** — deliver is local/none "
            f"with no failure_deliver, so a failing run writes a local log and notifies nobody: "
            f"{', '.join('`' + n + '`' for n in silent_delivery[:PAST_DUE_LIST])}"
            f"{' … and ' + str(len(silent_delivery) - PAST_DUE_LIST) + ' more' if len(silent_delivery) > PAST_DUE_LIST else ''}. "
            "Set failure_deliver (or deliver) on the job; this line is the only thing that will ever mention it."
        )

    if out:
        print("\n".join(out))
    elif "--verbose" in sys.argv:
        # 2026-12-11 self-audit (Lane B): the denominator was len(jobs), which counts DISABLED
        # jobs. Measured on a fixture built from the live jobs.json (68 rows, 67 enabled, all 67
        # ok): this line printed "67/68 jobs ok" — one job apparently unaccounted for when the
        # fleet was in fact fully green. A paused job is not part of the fleet being judged, and
        # because the alert path SKIPS disabled jobs its last_status is never cleared, so a job
        # paused while failing would print "66/68" forever with nothing able to turn it green —
        # a count that misstates what it counts, and the same shape as the empty-denominator pass
        # fixed in copybot-verify-bankroll-limits. Count the enabled fleet and name the exclusions
        # so the difference is visible rather than inferred.
        enabled = [j for j in jobs if j.get("enabled", True)]
        ok = sum(1 for j in enabled if str(j.get("last_status")) == "ok")
        skipped = len(jobs) - len(enabled)
        # This line used to end "... no streak >= 3, no quiet jobs" as a FIXED string, so it said
        # that while a job sat at 5 consecutive failures inside the reminder window. Measured:
        # a fixture with failure_streak=5 printed "0/1 jobs ok, no streak >= 3". Count it instead.
        # The threshold is per job (long-gap jobs trip at one failure), so ask each job for
        # ITS bar rather than comparing everything to MIN_STREAK — otherwise this line reports
        # "no job at or over 3 failures" while a once-a-week job sits at 1, which is exactly
        # the fixed-string lie above in a new costume.
        def _bar(j: dict) -> int:
            p = schedule_period_minutes(j)
            return 1 if (p is not None and p >= LONG_GAP_MIN) else MIN_STREAK

        at_streak = [
            str(j.get("name") or j.get("id"))
            for j in jobs
            if j.get("enabled") and int(j.get("failure_streak") or 0) >= _bar(j) > 0
        ]
        tail = (
            f"{len(at_streak)} job(s) at/over its failure bar inside the {REMIND_HOURS}h reminder window "
            f"({', '.join(at_streak[:5])}{'…' if len(at_streak) > 5 else ''})"
            if at_streak
            else "no job at or over its failure bar"
        )
        # ...and the second half was a FIXED string too ("no quiet or past-due jobs"), printing exactly
        # when a quiet or past-due job was being SUPPRESSED by the reminder window — which is the only
        # way to reach this branch with one present: a first-time or re-due alert appends to `out`, so
        # the elif above is skipped. Count the live suppression keys instead (they are popped the
        # moment the condition clears, so their presence is exactly "flagged, inside the window").
        n_quiet = sum(1 for k in state if str(k).startswith("quiet:"))
        n_pastdue = sum(1 for k in state if str(k).startswith("pastdue:"))
        n_silent = sum(1 for k in state if str(k).startswith("nofaildeliver:"))
        held = []
        if n_quiet:
            held.append(f"{n_quiet} QUIET job(s) inside the {REMIND_HOURS}h reminder window")
        if n_pastdue:
            held.append(f"{n_pastdue} PAST-DUE job(s) inside the {REMIND_HOURS}h reminder window")
        if n_silent:
            held.append(f"{n_silent} job(s) whose failures deliver nowhere (already alerted once)")
        print(
            f"cron-health-watch: nothing to send — {ok}/{len(enabled)} jobs ok"
            + (f" ({skipped} disabled row(s) not counted)" if skipped else "")
            + f", {tail}, "
            + ("; ".join(held) if held else "no quiet or past-due jobs")
            + "."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
