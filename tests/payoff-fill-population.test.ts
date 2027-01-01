import { describe, it, expect, afterEach } from "vitest";
import { payoffStats, winRateLine } from "../src/lib/report";
import { isUnfilledLeg } from "../src/lib/paper";

/**
 * 2026-12-07 (self-audit) — the fill-aware EOD fix changed the NUMERATOR and left the POPULATION.
 *
 * The 2026-12-06 Phase 0b change made every sum in report.ts call bookedPnl(), which returns 0 for a
 * leg the resolver proved never filled. That is right for a SUM and wrong for every figure that is
 * COUNTED rather than added: payoffSummary() treats a 0-PnL row as a NON-win and charges its stake to
 * `cost`, so a leg we never bought became a loss AND a phantom cost.
 *
 * Measured on the live C-200 book before the fix below:
 *   raw realizedPnl        n=3,344 win rate 39.23% ROI +14.18%
 *   bookedPnl, same n      n=3,344 win rate 34.96% ROI  +7.92%   <- what the EOD would have printed
 *   exclude the 908 never-filled legs   n=2,436 win rate 47.99% ROI +12.84%
 *
 * A leg that was never a position is not a settled outcome. It is excluded, and the line says how
 * many were excluded so a reader can see the population is not the whole settled book.
 */

const ORIGINAL = process.env.FILL_AWARE_BOOKING;
afterEach(() => {
  if (ORIGINAL === undefined) delete process.env.FILL_AWARE_BOOKING;
  else process.env.FILL_AWARE_BOOKING = ORIGINAL;
});

function leg(pnl: number, stake: number, fillStatus: string | null) {
  return { realizedPnl: pnl, simulatedPositionSize: stake, closedAt: new Date("2026-12-01"), resolvedAt: null, fillStatus };
}

describe("payoffStats: the population is legs we actually held", () => {
  it("excludes a proven-unfilled leg entirely — it is neither a win nor a loss nor cost", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const rows = [
      leg(+10, 20, "filled"),
      leg(-6, 20, "filled"),
      leg(+15, 20, "unfilled"), // never a position: must not enter n, wins or cost
      leg(-9, 20, "unfilled"),
    ];
    const p = payoffStats(rows);
    expect(p.n).toBe(2);
    expect(p.wins).toBe(1);
    expect(p.winRate).toBeCloseTo(0.5, 10);
    expect(p.cost).toBe(40); // 2 x $20, not 4 x $20
    expect(p.avgLoss).toBeCloseTo(-6, 10); // the -9 unfilled leg must not dilute it
  });

  it("keeps an UNRESOLVED leg (fillStatus null) — unknown is not the same as never filled", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const p = payoffStats([leg(+10, 20, "filled"), leg(-5, 20, null)]);
    expect(p.n).toBe(2);
    expect(p.winRate).toBeCloseTo(0.5, 10);
    expect(p.cost).toBe(40);
  });

  it("with the flag OFF, nothing is excluded — legacy behaviour is byte-identical", () => {
    process.env.FILL_AWARE_BOOKING = "0";
    const rows = [leg(+10, 20, "filled"), leg(+15, 20, "unfilled")];
    const p = payoffStats(rows);
    expect(p.n).toBe(2);
    expect(p.winRate).toBe(1);
    expect(p.cost).toBe(40);
  });

  it("isUnfilledLeg respects the flag, so a disabled flip cannot change the population", () => {
    process.env.FILL_AWARE_BOOKING = "0";
    expect(isUnfilledLeg({ fillStatus: "unfilled" })).toBe(false);
    process.env.FILL_AWARE_BOOKING = "1";
    expect(isUnfilledLeg({ fillStatus: "unfilled" })).toBe(true);
    expect(isUnfilledLeg({ fillStatus: "filled" })).toBe(false);
    expect(isUnfilledLeg({ fillStatus: null })).toBe(false);
  });
});

describe("winRateLine: the excluded legs are stated, not hidden", () => {
  it("names the excluded count when any leg was dropped", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const p = payoffStats([leg(+10, 20, "filled")]);
    const line = winRateLine(p, 3, 908);
    expect(line).toContain("908 settled leg(s) EXCLUDED");
    expect(line).toContain("never filled");
  });

  it("says nothing extra when the population is complete", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const p = payoffStats([leg(+10, 20, "filled")]);
    const line = winRateLine(p, 3, 0);
    expect(line).not.toContain("EXCLUDED");
  });
});

/**
 * 2027-01-01 (self-audit, Lane B — printed population only): the EXCLUDED clause named the legs the
 * resolver PROVED never filled, which invites the reader to assume the rest of n was resolved as
 * filled. It was not: isUnfilledLeg() only drops fillStatus === 'unfilled', so a leg the resolver
 * never saw (fillStatus null — the print-through artifact only holds intents since 2026-10-28) sits
 * inside n as a position by default. Measured on the live DB at 2027-01-01 06:5x: C-200 settled
 * 1,092 unfilled + 579 filled + 2,047 with no verdict against a printed n of 2,626 (78% unadjudicated).
 */
describe("winRateLine: legs counted with NO fill verdict are stated, not implied filled", () => {
  it("names the unadjudicated count when the lane carries fill verdicts", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const p = payoffStats([leg(+10, 20, "filled"), leg(-5, 20, null)]);
    const line = winRateLine(p, 3, 1092, 0, 2047);
    expect(line).toContain("of the 2 counted, 2,047 carry NO fill verdict");
    expect(line).not.toMatch(/of the [0-9,]+ counted, 0 carry/);
  });

  it("stays silent for a lane where nothing is stamped at all (STANDARD: no verdicts by design)", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const p = payoffStats([leg(+10, 20, null), leg(-5, 20, null)]);
    const line = winRateLine(p, 3, 0, 0, 2);
    expect(line).not.toContain("NO fill verdict");
  });

  it("omits the clause by default so existing callers render byte-identically", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const p = payoffStats([leg(+10, 20, "filled")]);
    expect(winRateLine(p, 3)).not.toContain("NO fill verdict");
  });
});
