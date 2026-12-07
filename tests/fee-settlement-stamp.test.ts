import { describe, it, expect } from "vitest";
import * as fs from "fs";
import * as path from "path";
import { bookedFee, feeColumnsFor, loadVenueFeeRates, needsFeeStamp } from "../src/lib/fee";

/**
 * The four fee columns were, until this fix, written by ONE caller: the manual
 * backfill (scripts/backfill-fee-usd.ts). Nothing in the settlement path stamped
 * them, so every leg that resolved after the backfill carried NULL and the net
 * figure silently fell back to gross. These arms pin the stamp itself; the source
 * guard at the bottom pins the two call sites that make it continuous.
 */
const VENUE = new Map([["nba-bos-nyk-2026-12-06", 0.04]]);

describe("feeColumnsFor — the settlement stamp", () => {
  it("prices a resolved leg on the entry side only (held to settlement = no sell)", () => {
    const c = feeColumnsFor(
      { entryPrice: 0.5, simulatedPositionSize: 100, realizedPnl: 100, status: "resolved", marketId: "nba-bos-nyk-2026-12-06" },
      { venueRates: VENUE }
    );
    // fee = size * rate * (1 - p) = 100 * 0.04 * 0.5
    expect(c.feeUsd).toBeCloseTo(2.0, 2);
    expect(c.feeExitUsd).toBe(0);
    expect(c.feeRate).toBe(0.04);
    expect(c.feeBasis).toBe("venue");
  });

  it("charges the exit fee on a real sell (status closed) and only there", () => {
    const leg = {
      entryPrice: 0.5,
      simulatedPositionSize: 100,
      realizedPnl: 20,
      marketId: "nba-bos-nyk-2026-12-06",
    };
    const closed = feeColumnsFor({ ...leg, status: "closed" }, { venueRates: VENUE });
    const resolved = feeColumnsFor({ ...leg, status: "resolved" }, { venueRates: VENUE });
    expect(closed.feeExitUsd).toBeGreaterThan(0);
    expect(resolved.feeExitUsd).toBe(0);
    // and the exit fee agrees with the law on the same implied exit price
    const ref = bookedFee({ ...leg, status: "closed" }, { venueRates: VENUE });
    expect(closed.feeExitUsd).toBeCloseTo(ref.exit, 2);
    expect(closed.feeUsd).toBeCloseTo(ref.entry, 2);
  });

  it("books ZERO for a leg the resolver proved was never a position", () => {
    const c = feeColumnsFor(
      {
        entryPrice: 0.5,
        simulatedPositionSize: 100,
        realizedPnl: 0,
        status: "resolved",
        marketId: "nba-bos-nyk-2026-12-06",
        fillStatus: "unfilled",
      },
      { venueRates: VENUE }
    );
    expect(c.feeUsd).toBe(0);
    expect(c.feeExitUsd).toBe(0);
    expect(c.feeBasis).toBe("unfilled");
    // ...while the same leg priced as filled pays its entry fee, so the arm
    // cannot pass on a leg that is simply unpriced
    const filled = feeColumnsFor(
      {
        entryPrice: 0.5,
        simulatedPositionSize: 100,
        realizedPnl: 0,
        status: "resolved",
        marketId: "nba-bos-nyk-2026-12-06",
        fillStatus: "filled",
      },
      { venueRates: VENUE }
    );
    expect(filled.feeUsd).toBeCloseTo(2.0, 2);
    expect(filled.feeBasis).toBe("venue");
  });

  it("says which rate priced the row: venue when captured, proxy when not", () => {
    const hit = feeColumnsFor({ entryPrice: 0.5, simulatedPositionSize: 100, status: "resolved", marketId: "nba-bos-nyk-2026-12-06" }, { venueRates: VENUE });
    const miss = feeColumnsFor({ entryPrice: 0.5, simulatedPositionSize: 100, status: "resolved", marketId: "some-uncaptured-slug" }, { venueRates: VENUE });
    expect(hit.feeBasis).toBe("venue");
    expect(miss.feeBasis).toBe("proxy");
    expect(miss.feeRate).toBe(0.05);
  });

  it("is not a PnL mutation — realizedPnl never enters the entry fee", () => {
    const a = feeColumnsFor({ entryPrice: 0.3, simulatedPositionSize: 50, realizedPnl: 500, status: "resolved", marketId: "x" }, { venueRates: VENUE });
    const b = feeColumnsFor({ entryPrice: 0.3, simulatedPositionSize: 50, realizedPnl: -500, status: "resolved", marketId: "x" }, { venueRates: VENUE });
    expect(a.feeUsd).toBe(b.feeUsd);
  });
});

describe("loadVenueFeeRates — the live rate map", () => {
  it("never throws on a missing capture file and degrades to an empty map", () => {
    const m = loadVenueFeeRates(path.join(__dirname, "fixtures", "does-not-exist.jsonl"));
    expect(m.size).toBe(0);
  });

  it("skips malformed lines instead of aborting the map", () => {
    const tmp = path.join(__dirname, "fixtures", `feerates-${process.pid}.jsonl`);
    fs.writeFileSync(tmp, '{"broken\n{"slug":"a","resolvedRate":0.03}\n{"slug":"b","feeSchedule":{"rate":0.07}}\n');
    try {
      const m = loadVenueFeeRates(tmp);
      expect(m.get("a")).toBe(0.03);
      expect(m.get("b")).toBe(0.07);
    } finally {
      fs.unlinkSync(tmp);
    }
  });

  it("reads the real capture file the backfill used", () => {
    const m = loadVenueFeeRates(path.join(__dirname, "..", "data", "fee-schedules.jsonl"));
    expect(m.size).toBeGreaterThan(50);
    for (const r of m.values()) expect(r).toBeGreaterThanOrEqual(0);
  });
});

describe("both settlement sites carry the stamp (source guard)", () => {
  const src = fs.readFileSync(path.join(__dirname, "..", "src", "lib", "paper.ts"), "utf8");

  it("writes all four columns at exactly the two settlement updates", () => {
    const cols = src.match(/feeUsd: fee\.feeUsd,\s*\n\s*feeExitUsd: fee\.feeExitUsd,\s*\n\s*feeRate: fee\.feeRate,\s*\n\s*feeBasis: fee\.feeBasis,/g) ?? [];
    expect(cols.length).toBe(2);
    expect(src.match(/feeColumnsFor\(\{/g)?.length).toBe(2);
  });

  it("prices resolve with status resolved and close with status closed", () => {
    const calls = src.split("feeColumnsFor({").slice(1);
    expect(calls.length).toBe(2);
    expect(calls[0]).toContain('status: "resolved"');
    expect(calls[1]).toContain('status: "closed"');
    for (const c of calls) expect(c).toContain("fillStatus: trade.fillStatus");
  });
});

describe("needsFeeStamp — the --only-null population", () => {
  it("is true for a settled leg without a fee, false once priced", () => {
    expect(needsFeeStamp({ status: "resolved", feeUsd: null })).toBe(true);
    expect(needsFeeStamp({ status: "closed", feeUsd: null })).toBe(true);
    expect(needsFeeStamp({ status: "resolved", feeUsd: 0 })).toBe(false);
    expect(needsFeeStamp({ status: "closed", feeUsd: 1.23 })).toBe(false);
  });

  it("refuses an OPEN leg — its price and size can still move", () => {
    expect(needsFeeStamp({ status: "open", feeUsd: null })).toBe(false);
  });
});

describe("the gap-fill cannot restamp a priced row (source guard)", () => {
  const src = fs.readFileSync(path.join(__dirname, "..", "scripts", "backfill-fee-usd.ts"), "utf8");

  it("filters the narrow population through the shared predicate", () => {
    expect(src).toContain("rows.filter((r) => needsFeeStamp(r))");
    // and never a looser inline status test that would sweep in priced rows
    expect(src).not.toContain('feeUsd === null)');
  });

  it("prints the gap as its own falsifier and exits non-zero while it remains", () => {
    expect(src).toContain("settled legs still without a fee");
    expect(src).toContain("if (left !== 0) process.exitCode = 1;");
  });
});
