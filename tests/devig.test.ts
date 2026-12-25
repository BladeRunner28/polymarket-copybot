/**
 * The de-vig helper (src/lib/devig.ts, approved ask `apr-rec-ad6d80024061`). These pin the three
 * properties that make a de-vigged number readable at all:
 *
 *   1. every method lands on a complete set (sum == 1 within 1e-6), so a probability can be
 *      compared across methods and across outcomes;
 *   2. power and Shin move the FAVOURITE up and the longshot down relative to multiplicative —
 *      the favourite-longshot correction both donors assert;
 *   3. the Shin VARIANT is pinned: the Julliard-Shin n-way form normalises p_i^2 by S inside the
 *      square root, and the other donor's convention (no /S) sits 1.1pp away on the same book
 *      (0.791655 vs 0.780952). A test that only asserted "sums to 1" would pass either.
 *
 * Plus the pinned edge case: a book summing at or below 1 is renormalised, not de-vigged.
 *
 * No assertion here encodes a market result — they are arithmetic.
 */
import { describe, expect, it } from "vitest";
import { booksum, devig, hold, overround } from "../src/lib/devig";

// decimal odds 1.25 / 4.20  ->  implied 0.8 / 0.238095238..., overround 3.810%
const ODDS_BOOK = [1 / 1.25, 1 / 4.2];
// a 3-way book with 5% overround
const THREE_WAY = [0.3, 0.3, 0.45];

describe("devig — the three methods agree on a complete set", () => {
  it("pins the book's margin reads", () => {
    expect(booksum(ODDS_BOOK)).toBeCloseTo(1.038095, 6);
    expect(overround(ODDS_BOOK)).toBeCloseTo(0.038095, 6);
    expect(hold(ODDS_BOOK)).toBeCloseTo(0.036697, 6);
  });

  for (const method of ["multiplicative", "power", "shin"] as const) {
    it(`${method} sums to 1 on a 2-way and a 3-way book`, () => {
      expect(booksum(devig(ODDS_BOOK, method).fair)).toBeCloseTo(1, 6);
      expect(booksum(devig(THREE_WAY, method).fair)).toBeCloseTo(1, 6);
    });
  }
});

describe("devig — the favourite-longshot direction", () => {
  const mult = devig(ODDS_BOOK, "multiplicative").fair[0];
  it("power raises the favourite", () => {
    expect(devig(ODDS_BOOK, "power").fair[0]).toBeGreaterThan(mult);
  });
  it("shin raises the favourite", () => {
    expect(devig(ODDS_BOOK, "shin").fair[0]).toBeGreaterThan(mult);
  });
});

describe("devig — the pinned numbers (variant discriminator)", () => {
  it("multiplicative favourite on 1.25/4.20", () => {
    expect(devig(ODDS_BOOK, "multiplicative").fair[0]).toBeCloseTo(0.770642, 6);
  });
  it("power favourite on 1.25/4.20", () => {
    expect(devig(ODDS_BOOK, "power").fair[0]).toBeCloseTo(0.786533, 6);
  });
  it("shin favourite on 1.25/4.20 — Julliard-Shin with S inside the sqrt, NOT the 0.791655 variant", () => {
    const p = devig(ODDS_BOOK, "shin").fair[0];
    expect(p).toBeCloseTo(0.780952, 6);
    expect(Math.abs(p - 0.791655)).toBeGreaterThan(0.005);
  });
  it("fairOdds round-trips", () => {
    const r = devig(ODDS_BOOK, "shin");
    expect(r.fairOdds[0]).toBeCloseTo(1 / r.fair[0], 9);
  });
});

describe("devig — the pinned edge case", () => {
  it("a book summing at or below 1 is renormalised identically by all three methods", () => {
    const under = [0.294, 0.278, 0.323]; // sum 0.895
    expect(booksum(under)).toBeLessThanOrEqual(1);
    const a = devig(under, "multiplicative").fair;
    const b = devig(under, "power").fair;
    const c = devig(under, "shin").fair;
    expect(booksum(a)).toBeCloseTo(1, 6);
    for (let i = 0; i < under.length; i++) {
      expect(b[i]).toBeCloseTo(a[i], 12);
      expect(c[i]).toBeCloseTo(a[i], 12);
      expect(a[i]).toBeCloseTo(under[i] / booksum(under), 12);
    }
  });

  it("refuses a one-outcome book", () => {
    expect(() => devig([0.5])).toThrow();
  });
});
