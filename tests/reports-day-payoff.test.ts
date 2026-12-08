/**
 * Day-scoped payoff (2026-11-17 self-audit, /reports).
 *
 * Guards the two things that made the Reports card lie: the day rate must be
 * computed from the day's OWN settled legs (not a lifetime denominator), and the
 * bucket key must be the same local calendar day the EOD report stamps.
 */

import { describe, it, expect, afterEach } from "vitest";
import { bucketByDayAndBot, dayPayoff, localDayKey } from "../src/lib/day-pnl";

const at = (iso: string) => new Date(iso);

describe("day-scoped payoff", () => {
  it("buckets by local day AND lane, on closedAt ?? resolvedAt", () => {
    const rows = [
      // early exit: closedAt only (TR-15)
      { botId: "STANDARD", realizedPnl: 5, simulatedPositionSize: 10, closedAt: at("2026-11-16T20:00:00"), resolvedAt: null },
      // natural resolution: resolvedAt only
      { botId: "STANDARD", realizedPnl: -5, simulatedPositionSize: 10, closedAt: null, resolvedAt: at("2026-11-16T22:00:00") },
      { botId: "BANKROLL_200", realizedPnl: 1, simulatedPositionSize: 10, closedAt: at("2026-11-16T23:00:00"), resolvedAt: null },
      { botId: "STANDARD", realizedPnl: 9, simulatedPositionSize: 10, closedAt: at("2026-11-15T12:00:00"), resolvedAt: null },
      // no timestamp at all: cannot be placed in a day, must not enter one
      { botId: "STANDARD", realizedPnl: 100, simulatedPositionSize: 10, closedAt: null, resolvedAt: null },
    ];
    const b = bucketByDayAndBot(rows);
    expect(b.get("2026-11-16|STANDARD")?.length).toBe(2);
    expect(b.get("2026-11-16|BANKROLL_200")?.length).toBe(1);
    expect(b.get("2026-11-15|STANDARD")?.length).toBe(1);
    // the undated row is in NO bucket
    expect([...b.values()].reduce((n, l) => n + l.length, 0)).toBe(4);
  });

  it("day rate uses the day's denominator, not a lifetime one", () => {
    const win = { botId: "STANDARD", realizedPnl: 5, simulatedPositionSize: 10, closedAt: at("2026-11-16T10:00:00"), resolvedAt: null };
    const loss = { botId: "STANDARD", realizedPnl: -5, simulatedPositionSize: 10, closedAt: at("2026-11-16T11:00:00"), resolvedAt: null };
    const day = dayPayoff([win, loss]);
    expect(day.n).toBe(2);
    expect(day.winRate).toBe(0.5);
    expect(day.roi).toBeCloseTo(0, 10);
    // a zero-PnL leg is a NON-win, exactly as payoffSummary defines it
    const flat = { botId: "STANDARD", realizedPnl: 0, simulatedPositionSize: 10, closedAt: at("2026-11-16T12:00:00"), resolvedAt: null };
    expect(dayPayoff([win, flat]).winRate).toBe(0.5);
  });

  it("an empty day has n=0 and winRate 0 — the page must print 'no settled leg', never 0%", () => {
    const empty = dayPayoff([]);
    expect(empty.n).toBe(0);
    expect(empty.winRate).toBe(0);
  });

  it("localDayKey is the local calendar date, not the UTC one", () => {
    // 2026-11-16 20:00 local: the UTC date can differ either side of midnight,
    // which is exactly how a day bucket drifts from the report's own date label.
    expect(localDayKey(at("2026-11-16T20:00:00"))).toBe("2026-11-16");
    expect(localDayKey(at("2026-01-02T00:30:00"))).toBe("2026-01-02");
  });
});

/**
 * 2026-12-08 (self-audit) — the day population was the raw settled rows, so a leg the resolver
 * proved was never bought still entered n, the win-rate denominator and `cost`. The EOD report was
 * moved onto the fill-aware basis on 2026-12-07 and this page was not: measured live on C-200 for
 * 2026-12-07 the page read n=15 / 6.7% / ROI +2.1% where 14 of the 15 legs were never positions
 * (on the legs held: n=1 / 100% / +40.6%).
 */
describe("day-scoped payoff is fill-aware", () => {
  const ORIGINAL = process.env.FILL_AWARE_BOOKING;
  afterEach(() => {
    if (ORIGINAL === undefined) delete process.env.FILL_AWARE_BOOKING;
    else process.env.FILL_AWARE_BOOKING = ORIGINAL;
  });

  const leg = (pnl: number, stake: number, fillStatus: string | null) => ({
    botId: "BANKROLL_200",
    realizedPnl: pnl,
    simulatedPositionSize: stake,
    closedAt: at("2026-12-07T10:00:00"),
    resolvedAt: null,
    fillStatus,
  });

  it("excludes a proven-unfilled leg from n, from the rate and from cost", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const day = dayPayoff([leg(4.06, 10, "filled"), leg(0, 10, "unfilled"), leg(0, 10, "unfilled")]);
    expect(day.n).toBe(1);
    expect(day.winRate).toBe(1);
    expect(day.cost).toBe(10);
    expect(day.roi).toBeCloseTo(40.6, 1);
  });

  it("a stamped-unfilled leg with a stale p(fill)=1 realizedPnl contributes no phantom money", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    // 376 of the 922 live unfilled legs still carry a non-zero realizedPnl ($2,297.07 in total):
    // the resolver stamped them after the row was booked at p(fill)=1.
    const day = dayPayoff([leg(12.5, 20, "filled"), leg(11.11, 20, "unfilled")]);
    expect(day.n).toBe(1);
    expect(day.cost).toBe(20);
    expect(day.roi).toBeCloseTo(62.5, 10);
  });

  it("an unstamped leg (fillStatus NULL) still books exactly as before", () => {
    process.env.FILL_AWARE_BOOKING = "1";
    const day = dayPayoff([leg(5, 10, null), leg(-5, 10, null)]);
    expect(day.n).toBe(2);
    expect(day.winRate).toBe(0.5);
    expect(day.roi).toBeCloseTo(0, 10);
  });
});
