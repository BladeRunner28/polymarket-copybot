import { describe, it, expect } from "vitest";
import { classifyLongDated } from "../src/lib/longdated-skip";

/**
 * Boundary tests for the approved C-200 long-dated skip (field `c200MaxTimeToResolutionHours`,
 * applied by scripts/apply-c200-exposure-cut.ts). The threshold is INCLUSIVE: at exactly 168h the
 * leg is skipped, because the measured class is "ttr >= 168h" and 168 is staleExitHardHours.
 */
describe("classifyLongDated", () => {
  it("is inert when the field is 0 (shipped default = nothing changes)", () => {
    const v = classifyLongDated({ ttrHours: 5000, maxHours: 0 });
    expect(v.skip).toBe(false);
    expect(v.inCohort).toBe(false);
  });

  it("is inert for a negative threshold", () => {
    expect(classifyLongDated({ ttrHours: 5000, maxHours: -1 }).skip).toBe(false);
  });

  it("inclusive at the boundary: exactly 168h IS skipped", () => {
    const v = classifyLongDated({ ttrHours: 168, maxHours: 168 });
    expect(v.skip).toBe(true);
    expect(v.inCohort).toBe(true);
  });

  it("one tick below the boundary is NOT skipped", () => {
    const v = classifyLongDated({ ttrHours: 167.99, maxHours: 168 });
    expect(v.skip).toBe(false);
    expect(v.inCohort).toBe(true);
  });

  it("skips the live measured class (2989h and 16960h open legs)", () => {
    expect(classifyLongDated({ ttrHours: 2989, maxHours: 168 }).skip).toBe(true);
    expect(classifyLongDated({ ttrHours: 16960, maxHours: 168 }).skip).toBe(true);
  });

  it("admits the 2-24h band the short-TTR block owns, so the two rules do not overlap", () => {
    for (const h of [2, 6, 23.9, 24]) {
      expect(classifyLongDated({ ttrHours: h, maxHours: 168 }).skip).toBe(false);
    }
  });

  it("UNKNOWN tenor is reported, never skipped (a missing input must not become a filter)", () => {
    for (const bad of [undefined, null, NaN, Infinity]) {
      const v = classifyLongDated({ ttrHours: bad as number | null | undefined, maxHours: 168 });
      expect(v.skip).toBe(false);
      expect(v.inCohort).toBe(false);
      expect(v.reason).toMatch(/UNKNOWN/);
    }
  });

  it("returns a journalable reason on every branch", () => {
    for (const opts of [
      { ttrHours: 200, maxHours: 168 },
      { ttrHours: 10, maxHours: 168 },
      { ttrHours: undefined, maxHours: 168 },
      { ttrHours: 200, maxHours: 0 },
    ]) {
      expect(classifyLongDated(opts).reason.length).toBeGreaterThan(5);
    }
  });
});
