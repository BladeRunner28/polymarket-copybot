/**
 * 2027-01-01 (self-audit, Lane B — watchdog coverage gap): this watcher exists because of the
 * 2026-10-13 outage (109 failed runs, 0 notifications) — jobs whose failures go to a local log.
 * It judged failure_streak, quiet and past-due, but never asked the one question that would have
 * named that outage's SHAPE: does this job's failure deliver anywhere at all? A job with
 * deliver=local and failure_deliver null can fail forever while this script prints
 * "nothing to send". Measured on the live jobs.json at 2027-01-01 06:5x: 0 of 74 enabled jobs are
 * in that state (all 12 local rows carry a failure_deliver), so this is a guard, not a correction.
 */
import { describe, it, expect } from "vitest";
import { execFileSync } from "child_process";
import fs from "fs";
import os from "os";
import path from "path";

const SCRIPT = path.join(__dirname, "..", "scripts", "cron-scripts", "cron-health-watch.py");

function job(over: Record<string, unknown> = {}) {
  return {
    id: "job-a",
    name: "demo-job",
    script: "demo.sh",
    schedule: { kind: "interval", minutes: 60, display: "every 60m" },
    enabled: true,
    state: "scheduled",
    failure_streak: 0,
    last_status: "ok",
    last_run_at: new Date().toISOString(),
    next_run_at: new Date(Date.now() + 3_600_000).toISOString(),
    deliver: "local",
    failure_deliver: "discord",
    ...over,
  };
}

function run(jobs: unknown[], state: Record<string, unknown>) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "chw-silent-"));
  const jf = path.join(dir, "jobs.json");
  const sf = path.join(dir, "state.json");
  fs.writeFileSync(jf, JSON.stringify({ jobs }));
  fs.writeFileSync(sf, JSON.stringify(state));
  const out = execFileSync("python3", [SCRIPT, "--verbose"], {
    encoding: "utf8",
    env: { ...process.env, CRON_HEALTH_JOBS: jf, CRON_HEALTH_STATE: sf },
  });
  return { out, state: JSON.parse(fs.readFileSync(sf, "utf8")) };
}

describe("cron-health-watch: a job whose failures deliver nowhere is named", () => {
  it("alerts on a healthy job with deliver=local and no failure_deliver", () => {
    const { out, state } = run([job({ failure_deliver: null })], {});
    expect(out).toContain("FAILURES DELIVER NOWHERE");
    expect(out).toContain("demo-job");
    expect(state["nofaildeliver:job-a"]).toBeTruthy();
  });

  it("alerts once and then names the suppressed job in the verbose line (no false 'nothing')", () => {
    const first = run([job({ failure_deliver: null })], {});
    const second = run([job({ failure_deliver: null })], first.state);
    expect(second.out).not.toContain("FAILURES DELIVER NOWHERE");
    expect(second.out).toContain("1 job(s) whose failures deliver nowhere");
  });

  it("is silent for a local job that carries a failure_deliver, and re-arms when the gap is fixed", () => {
    const clean = run([job()], {});
    expect(clean.out).not.toContain("FAILURES DELIVER NOWHERE");
    // once fixed, the state key is dropped so a relapse alerts again
    const after = run([job()], { "nofaildeliver:job-a": { alerted_at: new Date().toISOString() } });
    expect(after.state["nofaildeliver:job-a"]).toBeUndefined();
  });
});
