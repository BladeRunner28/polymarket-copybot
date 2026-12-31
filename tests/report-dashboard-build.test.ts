import { describe, expect, it } from "vitest";
import * as fs from "fs";
import * as os from "os";
import { join } from "path";
import {
  dashboardBuildText,
  readDashboardBuild,
  DASHBOARD_BUILD_BASIS,
  DASHBOARD_BUILD_STALE_MS,
  type DashboardBuild,
} from "../src/lib/report";

/**
 * 2026-12-31 self-audit (Lane B instrument repair).
 *
 * The dashboard on :3013 is a `next start` process serving a PRE-BUILT .next. On
 * 2026-12-31 .next/BUILD_ID was dated 2026-12-08 20:11 while 29 commits since then had
 * changed src/app, src/components or src/lib — and nothing in the fleet said so. The
 * served /analytics page was the pre-fill-aware scatter (scoring 1,089 never-filled legs
 * as outcomes; one wallet read 19% at n=95 vs 31% at n=52) and /reports printed
 * "Open positions 265" with no basis line. The report below certifies every other
 * instrument; these cases pin that it now names a stale build and never calls an
 * unmeasured one clean.
 */
const NOW = new Date("2026-12-31T06:00:00-06:00");
const hrs = (n: number) => new Date(NOW.getTime() - n * 3_600_000);

const build = (builtAt: Date | null, newestSourceAt: Date | null, extra?: Partial<DashboardBuild>): DashboardBuild => ({
  builtAt,
  newestSourceAt,
  newestSourceFile: "src/lib/report.ts",
  ...extra,
});

describe("dashboard build staleness line", () => {
  it("a build newer than every dashboard source is clean and names its basis", () => {
    const line = dashboardBuildText(build(hrs(2), hrs(30)), NOW);
    expect(line).toContain(`Dashboard build (${DASHBOARD_BUILD_BASIS})`);
    expect(line).toContain("current with dashboard sources");
    expect(line).not.toContain("⚠️");
    expect(line).not.toContain("STALE");
  });

  it("the 22-day gap measured on 2026-12-31 renders as STALE with the filename and the rebuild ask", () => {
    // BUILD_ID 2026-12-08 20:11 vs src/lib/combined-market.ts 2026-12-30 20:05
    const builtAt = new Date("2026-12-08T20:11:49-06:00");
    const newest = new Date("2026-12-30T20:05:37-06:00");
    const line = dashboardBuildText(build(builtAt, newest), NOW);
    expect(line).toContain("⚠️ Dashboard build is STALE");
    expect(line).toContain("src/lib/report.ts");
    expect(line).toContain("22.0d");
    expect(line).toContain("rebuild + restart");
    expect(line).not.toContain("current with dashboard sources");
  });

  it("the threshold is a real boundary, not a formality", () => {
    // built 30h ago: 23h newer = fine, 25h newer = stale
    const justUnder = new Date(hrs(30).getTime() + (DASHBOARD_BUILD_STALE_MS - 60_000));
    const justOver = new Date(hrs(30).getTime() + (DASHBOARD_BUILD_STALE_MS + 60_000));
    expect(dashboardBuildText(build(hrs(30), justUnder), NOW)).not.toContain("⚠️");
    expect(dashboardBuildText(build(hrs(30), justOver), NOW)).toContain("⚠️ Dashboard build is STALE");
  });

  it("an unmeasured build is UNREADABLE, never clean", () => {
    for (const b of [
      build(null, hrs(1), { unreadable: true }),
      build(hrs(1), null, { unreadable: true }),
      build(null, null, { unreadable: true }),
      // even with unreadable unset: a null side is a missing measurement, not a pass
      build(null, hrs(1)),
      build(hrs(1), null),
    ]) {
      const line = dashboardBuildText(b, NOW);
      expect(line).toContain("UNREADABLE");
      expect(line).toContain("not a pass");
      expect(line).not.toContain("current with dashboard sources");
    }
  });
});

describe("readDashboardBuild on a real directory tree", () => {
  it("missing .next/BUILD_ID sets unreadable and still returns source mtimes", () => {
    const root = fs.mkdtempSync(join(os.tmpdir(), "dash-build-"));
    try {
      fs.mkdirSync(join(root, "src", "app"), { recursive: true });
      const f = join(root, "src", "app", "page.tsx");
      fs.writeFileSync(f, "export default function P() { return null; }\n");
      const b = readDashboardBuild(root);
      expect(b.unreadable).toBe(true);
      expect(b.builtAt).toBeNull();
      expect(b.newestSourceFile).toBe("src/app/page.tsx");
      expect(b.newestSourceAt).toBeInstanceOf(Date);
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  it("measures BUILD_ID mtime against the newest source under the three dashboard dirs", () => {
    const root = fs.mkdtempSync(join(os.tmpdir(), "dash-build-"));
    try {
      fs.mkdirSync(join(root, ".next"), { recursive: true });
      fs.mkdirSync(join(root, "src", "lib"), { recursive: true });
      fs.mkdirSync(join(root, "src", "app"), { recursive: true });
      const built = join(root, ".next", "BUILD_ID");
      fs.writeFileSync(built, "test-build-id\n");
      const oldSrc = join(root, "src", "lib", "a.ts");
      fs.writeFileSync(oldSrc, "export const a = 1;\n");
      // a non-source file must NOT move the clock
      const notes = join(root, "src", "app", "notes.txt");
      fs.writeFileSync(notes, "not code\n");
      const tBuild = new Date("2026-12-08T20:11:49-06:00");
      const tSource = new Date("2026-12-30T20:05:37-06:00");
      fs.utimesSync(built, tBuild, tBuild);
      fs.utimesSync(oldSrc, tSource, tSource);
      fs.utimesSync(notes, new Date("2026-12-31T05:00:00-06:00"), new Date("2026-12-31T05:00:00-06:00"));

      const b = readDashboardBuild(root);
      expect(b.unreadable).toBeFalsy();
      expect(b.builtAt?.getTime()).toBe(Math.round(tBuild.getTime() / 1000) * 1000);
      expect(b.newestSourceAt?.getTime()).toBe(Math.round(tSource.getTime() / 1000) * 1000);
      expect(b.newestSourceFile).toBe("src/lib/a.ts");
      expect(dashboardBuildText(b, NOW)).toContain("STALE");
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });
});
