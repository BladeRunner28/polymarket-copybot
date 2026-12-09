/**
 * Win-rate population (2026-12-09 self-audit).
 *
 * /performance and the calibration table it renders still scored legs the fill resolver proved
 * were never positions. Those legs carry the phantom p(fill)=1 booking; a 0-or-phantom PnL row is
 * a NON-win under `pnl > 0`, so keeping it in the denominator is the same defect the dashboard,
 * /reports and the EOD moved off on 2026-12-07/08.
 *
 * These arms pin the two ways it can come back: filtering the wrong predicate (zeroing instead of
 * excluding leaves it counted), and dropping the env opt-out that restores the p(fill)=1 book.
 */
import { describe, it, expect, vi, afterEach } from "vitest";
import { scoredRows, winRateTally, winRateTallies } from "../src/lib/win-rate";

const leg = (botId: string, realizedPnl: number | null, fillStatus: string | null) => ({ botId, realizedPnl, fillStatus });

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("win-rate population excludes never-bought legs", () => {
  it("drops an unfilled leg from n AND from wins — a phantom win is not a win", () => {
    const rows = [leg("BANKROLL_200", 12, "filled"), leg("BANKROLL_200", 589.66, "unfilled")];
    const scored = scoredRows(rows);
    expect(scored).toHaveLength(1);
    const t = winRateTally(scored);
    expect(t.n).toBe(1);
    expect(t.wins).toBe(1);
    // the pre-fix population, measured: both rows scored, win rate 100% but n inflated
    expect(winRateTally(rows).n).toBe(2);
  });

  it("drops a phantom LOSS too — this is the direction that moved the published number", () => {
    const rows = [leg("BANKROLL_200", -100, "unfilled"), leg("BANKROLL_200", 20, "filled")];
    const t = winRateTally(scoredRows(rows));
    expect(t.n).toBe(1);
    expect(t.winRate).toBe(100);
    // zeroing instead of excluding would leave n=2 and read 50%: the wrong repair
    const zeroed = rows.map((r) => ({ ...r, realizedPnl: r.fillStatus === "unfilled" ? 0 : r.realizedPnl }));
    expect(winRateTally(zeroed).winRate).toBe(50);
  });

  it("keeps unstamped (NULL) legs — unresolved is not proven unfilled", () => {
    const rows = [leg("STANDARD", 5, null), leg("STANDARD", -5, "filled")];
    const t = winRateTally(scoredRows(rows));
    expect(t.n).toBe(2);
    expect(t.winRate).toBe(50);
  });

  it("splits per lane on the same filtered population", () => {
    const rows = [
      leg("STANDARD", 5, null),
      leg("BANKROLL_200", 5, "filled"),
      leg("BANKROLL_200", -50, "unfilled"),
    ];
    const { pooled, byLane } = winRateTallies(scoredRows(rows));
    expect(pooled.n).toBe(2);
    expect(pooled.winRate).toBe(100);
    expect(byLane.get("BANKROLL_200")?.n).toBe(1);
    expect(byLane.get("STANDARD")?.n).toBe(1);
  });

  it("an empty population is null, never 0% (0/0 is not a rate)", () => {
    const t = winRateTally(scoredRows([leg("BANKROLL_200", 3, "unfilled")]));
    expect(t.n).toBe(0);
    expect(t.winRate).toBeNull();
  });

  it("FILL_AWARE_BOOKING=0 restores the p(fill)=1 book exactly (the documented opt-out)", () => {
    vi.stubEnv("FILL_AWARE_BOOKING", "0");
    const rows = [leg("BANKROLL_200", 5, "filled"), leg("BANKROLL_200", 5, "unfilled")];
    expect(scoredRows(rows)).toHaveLength(2);
  });
});
