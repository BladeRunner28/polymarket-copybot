import { describe, it, expect } from "vitest";
import { priceExcess, priceExcessLine } from "../src/lib/payoff";

/**
 * 2026-12-23 (self-audit) — the break-even line ran on closed|resolved together.
 *
 * "Break-even win rate = the price paid" is an identity only where the payoff is 0/1 (a leg held to
 * settlement). An early exit that sells above entry is counted as a win without settling, so mixing
 * the two populations turned the printed excess into a function of the exit mix: on live data the
 * line read STANDARD +2.0pp (n=10,289) / C-200 -0.3pp (n=2,564) while the settled-at-expiry legs
 * read +11.0pp (n=2,920) / +8.5pp (n=1,001). The caller now passes resolved legs only; these tests
 * pin the arithmetic and the exclusion note so a future edit cannot quietly restore the mix.
 */

// A cheap claim that settled YES (win) and an expensive claim that settled NO (loss).
const settled = [
  { pnl: +18, entryPrice: 0.1 },
  { pnl: -10, entryPrice: 0.9 },
];

describe("priceExcess: settled-at-expiry arithmetic", () => {
  it("computes win rate, mean price and excess on the rows it is given", () => {
    const r = priceExcess(settled);
    expect(r.overall).not.toBeNull();
    expect(r.overall!.n).toBe(2);
    expect(r.overall!.winRate).toBeCloseTo(0.5, 10);
    expect(r.overall!.meanPrice).toBeCloseTo(0.5, 10);
    expect(r.overall!.excessPp).toBeCloseTo(0, 10);
  });

  it("a zero-PnL leg is a NON-win, so the rate cannot be lifted by flat legs", () => {
    const r = priceExcess([...settled, { pnl: 0, entryPrice: 0.5 }]);
    expect(r.overall!.winRate).toBeCloseTo(1 / 3, 10);
  });

  it("mixAdjustedWinRate weights only the bands that have legs", () => {
    const r = priceExcess(settled); // two bands present: 0.00-0.20 (1/1) and 0.60-1.00 (0/1)
    expect(r.mixAdjustedWinRate).toBeCloseTo(0.5, 10);
  });

  it("names the population and the count of excluded early exits it was told about", () => {
    const line = priceExcessLine(settled, "STANDARD break-even check", 7369);
    expect(line).toContain("HOLD-TO-SETTLEMENT legs only");
    expect(line).toContain("7,369 early-exit leg(s) EXCLUDED");
    expect(line).toContain("n=2");
  });

  it("says nothing about exits when none were excluded", () => {
    const line = priceExcessLine(settled, "C-200 break-even check");
    expect(line).toContain("HOLD-TO-SETTLEMENT legs only");
    expect(line).not.toContain("EXCLUDED");
  });

  it("an empty sample is reported, not printed as 0%", () => {
    expect(priceExcessLine([], "C-200 break-even check")).toContain("no settled leg");
  });
});
