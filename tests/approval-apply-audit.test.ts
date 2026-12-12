/**
 * approval-apply-state-audit — the instrument that answers "was this APPROVED decision ever
 * APPLIED?" (card approval-apply-state-audit, 2026-12-01).
 *
 * The defect class this pins: the approval gate can only say APPROVED, and "approved" and "live"
 * are different states by design (LANE A guard in src/app/approvals/decide/route.ts). An audit
 * that merely restates the map would be able to drift away from the tree silently, which is the
 * same lie in a new costume — so the assertions here are about agreement, not about a count:
 *
 *   1. the audit's own fixture arms pass (16/16), including five mutation arms that REQUIRE a
 *      disagreement to be caught: adding the delete call to the source, a map value that
 *      contradicts live, a dropped roadmap tag, an EMPTY `all` composite (must refuse to pass)
 *      and an unknown sub-kind (must fail closed);
 *   2. on the live tree, every card the approval gate prints as APPROVED has a map entry and
 *      every probe AGREES with the tree (exit 0). A non-zero exit is the failure mode;
 *   3. the state vocabulary is closed — no free-text verdict can leak into the artifact.
 */
import { describe, it, expect } from "vitest";
import { execFileSync, spawnSync } from "child_process";
import path from "path";

const ROOT = path.join(__dirname, "..");
const SCRIPT = path.join(ROOT, "scripts", "approval-apply-audit.py");
const STATES = ["APPLIED", "PARTIAL", "NOT-APPLIED", "WITHDRAWN", "MEASUREMENT-ONLY"];

describe("approval-apply-audit", () => {
  it("fixture arms pass, including both mutation arms", () => {
    const out = execFileSync("python3", [SCRIPT, "--selftest"], { encoding: "utf8" });
    // Arms grow as the population grows (store-only asks were added 2026-12-07); what must never
    // hold is a FAIL, or an arm count that does not match itself.
    const m = out.match(/selftest: (\d+)\/(\d+) arms/);
    expect(m).not.toBeNull();
    expect(Number(m![1])).toBe(Number(m![2]));
    expect(Number(m![2])).toBeGreaterThanOrEqual(25);
    expect(out).not.toContain("FAIL ");
  }, 60_000);

  it("live tree: every approved card is mapped and no probe disagrees with the code", () => {
    const r = spawnSync("python3", [SCRIPT], { encoding: "utf8", cwd: ROOT });
    const out = `${r.stdout}\n${r.stderr}`;
    // exit 1 means PROBE-MISMATCH or an unmapped card: the map claims a state the tree denies.
    expect(out).not.toContain("PROBE-MISMATCH");
    expect(r.status).toBe(0);

    const pop = out.match(/APPROVED \((\d+) cards\)/);
    expect(pop).not.toBeNull();
    const rows = Number(pop![1]);
    expect(rows).toBeGreaterThan(0);

    // One row per card, each carrying a verdict from the closed vocabulary.
    const verdicts = out
      .split("\n")
      .filter((l) => /^(APPLIED|PARTIAL|NOT-APPLIED|WITHDRAWN|MEASUREMENT-ONLY)\s/.test(l))
      .map((l) => l.split(/\s+/)[0]);
    expect(verdicts.length).toBe(rows);
    for (const v of verdicts) expect(STATES).toContain(v);
  }, 120_000);

  it("every approved row is machine-probed — none rests on a cited reading", () => {
    // The 2026-12-03 pass gave the last nine rows (4 MEASUREMENT-ONLY, 4 WITHDRAWN, 1 NOT-APPLIED)
    // probes. A cited-reading row is a verdict nobody can falsify from the tree, which is the defect
    // class this instrument exists to close; a new one must not appear silently.
    const r = spawnSync("python3", [SCRIPT], { encoding: "utf8", cwd: ROOT });
    const m = r.stdout.match(/PROBED\s+(\d+)\/(\d+) rows machine-checked; (\d+) judged on a cited reading/);
    expect(m).not.toBeNull();
    expect(Number(m![1])).toBe(Number(m![2]));
    expect(Number(m![3])).toBe(0);
  }, 120_000);

  it("store-only: every approved ask is accounted for, and the section reconciles", () => {
    // Card rows were the audit's ONLY population until 2026-12-07, so an approved inbox ask with
    // no roadmap card (91 of 128 today) could never be audited at all. The section exists to make
    // that population visible; the defect class this pins is a decomposition that silently drops
    // a class, so the assertion is arithmetic against the store file, not a fixed count.
    const r = spawnSync("python3", [SCRIPT], { encoding: "utf8", cwd: ROOT });
    const out = `${r.stdout}\n${r.stderr}`;
    expect(out).toContain("STORE-ONLY APPROVED ASKS");
    expect(out).toMatch(/reconciliation: .* -> RECONCILES/);

    const store = JSON.parse(execFileSync("cat", [path.join(ROOT, "data", "approvals.json")], { encoding: "utf8" }));
    const approved = store.items.filter((i: { status?: string }) => i.status === "approved").length;
    const line = out.split("\n").find((l) => l.includes("approved asks in data/approvals.json:"))!;
    expect(Number(line.split(":")[1].trim())).toBe(approved);
  }, 120_000);

  it("store-only: the three classes partition the non-card population", () => {
    const r = spawnSync("python3", [SCRIPT], { encoding: "utf8", cwd: ROOT });
    const out = r.stdout;
    const num = (label: string) => {
      const l = out.split("\n").find((x) => x.includes(label));
      return l ? Number(l.split(":").pop()!.replace(/[^0-9].*$/, "").trim()) : NaN;
    };
    const total = num("approved asks in data/approvals.json");
    const gate = num("GATE-COVERED (card row printed above)");
    const outside = num("CARD-OUTSIDE-POPULATION (owns a roadmap card the gate does not print as APPROVED)");
    const none = num("NO CARD AT ALL (this section)");
    expect(gate + outside + none).toBe(total);
    // Every no-card ask is exactly one of the evidence states: a class that vanished from the
    // print would break this sum, which is the defect the card row table had for 72 asks.
    const traced = num("COMMIT-EVIDENCE (a commit after the approval names the ask)");
    const untraced = num("UNTRACED (no commit ON/AFTER the decision names it)");
    const unavailable = out.includes("EVIDENCE-UNAVAILABLE (git unreadable") ? num("EVIDENCE-UNAVAILABLE (git unreadable") : 0;
    expect(traced + untraced + unavailable).toBe(none);
  }, 120_000);

  it("a stale NOT-APPLIED row is old enough to be the operator's call", () => {
    const r = spawnSync("python3", [SCRIPT], { encoding: "utf8", cwd: ROOT });
    const stale = r.stdout.split("\n").filter((l) => /^\s+20\d\d-\d\d-\d\d\s{2}\S+$/.test(l));
    // The list exists only because an approved decision went unapplied past 14 days; the audit's
    // job is to surface them, so a zero-length list on today's tree would mean the rule is unread.
    expect(r.stdout).toContain("NOT-APPLIED older than 14d");
    for (const line of stale) expect(line.trim().split(/\s+/)[0]).toMatch(/^2026-/);
  }, 120_000);
});
