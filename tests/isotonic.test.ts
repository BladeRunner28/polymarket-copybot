/**
 * Tests for the isotonic (PAVA) calibrator used by the ML-1 isotonic-price read
 * (card `research-approved-reads-execution`, oracle3 asset).
 *
 * The properties that matter: fitted values are non-decreasing in x (monotonicity is the
 * whole point of the model), pooling matches hand-computed PAVA on small cases, prediction
 * interpolates linearly between knots and clamps outside the observed range, the fit is
 * order-independent, and an empty input throws instead of inventing a map.
 */

import { describe, it, expect } from "vitest";
import { fitIsotonic, predictIsotonic, fitIsotonicScorer } from "../src/lib/isotonic";

describe("fitIsotonic", () => {
  it("reproduces an already-monotone relation exactly", () => {
    const m = fitIsotonic([0, 1, 2, 3], [0, 0, 1, 1]);
    expect(m.values).toEqual([0, 0, 1, 1]);
    expect(m.thresholds).toEqual([0, 1, 2, 3]);
    expect(m.n).toBe(4);
  });

  it("pools a decreasing pair to their mean (PAVA)", () => {
    const m = fitIsotonic([1, 2], [1, 0]);
    expect(m.values).toEqual([0.5, 0.5]);
  });

  it("pools the classic [1,0,1,0] sequence to a constant 0.5", () => {
    const m = fitIsotonic([1, 2, 3, 4], [1, 0, 1, 0]);
    expect(m.values).toEqual([0.5, 0.5, 0.5, 0.5]);
  });

  it("merges equal x values into one weighted knot before pooling", () => {
    const m = fitIsotonic([0, 0, 0, 1], [1, 1, 0, 0]);
    // x=0 mean 2/3, x=1 mean 0 -> pooled over both knots: 2/4 = 0.5
    expect(m.thresholds).toEqual([0, 1]);
    expect(m.values).toEqual([0.5, 0.5]);
  });

  it("is order-independent", () => {
    const a = fitIsotonic([0.1, 0.4, 0.4, 0.9], [1, 0, 1, 1]);
    const b = fitIsotonic([0.9, 0.4, 0.1, 0.4], [1, 1, 1, 0]);
    expect(a).toEqual(b);
  });

  it("drops non-finite rows and throws when none remain", () => {
    const m = fitIsotonic([0, NaN, 1], [1, 1, 0]);
    expect(m.n).toBe(2);
    expect(() => fitIsotonic([], [])).toThrow(/no finite rows/);
    expect(() => fitIsotonic([NaN], [1])).toThrow(/no finite rows/);
  });

  it("can never produce a decreasing or out-of-range value", () => {
    const xs = Array.from({ length: 200 }, (_, i) => i / 200);
    const ys = xs.map((x, i) => ((i * 37) % 11 === 0 ? 1 : 0));
    const m = fitIsotonic(xs, ys);
    for (let i = 1; i < m.values.length; i++) expect(m.values[i]).toBeGreaterThanOrEqual(m.values[i - 1]);
    for (const v of m.values) {
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1);
    }
  });
});

describe("predictIsotonic", () => {
  it("returns the knot value at each knot", () => {
    const m = fitIsotonic([0, 1, 2], [0, 1, 1]);
    expect(predictIsotonic(m, 0)).toBe(0);
    expect(predictIsotonic(m, 1)).toBe(1);
    expect(predictIsotonic(m, 2)).toBe(1);
  });

  it("interpolates linearly between knots", () => {
    const m = fitIsotonic([0, 1], [0, 1]);
    expect(predictIsotonic(m, 0.25)).toBeCloseTo(0.25, 12);
    expect(predictIsotonic(m, 0.5)).toBeCloseTo(0.5, 12);
  });

  it("clamps flat outside the observed range", () => {
    const m = fitIsotonic([0.2, 0.8], [0.1, 0.9]);
    expect(predictIsotonic(m, 0.0)).toBe(0.1);
    expect(predictIsotonic(m, 0.99)).toBe(0.9);
  });

  it("returns NaN for a non-finite x", () => {
    const m = fitIsotonic([0, 1], [0, 1]);
    expect(Number.isNaN(predictIsotonic(m, NaN))).toBe(true);
  });

  it("fitIsotonicScorer composes fit and predict", () => {
    const f = fitIsotonicScorer([0, 1], [0, 1]);
    expect(f(0.5)).toBeCloseTo(0.5, 12);
  });
});
