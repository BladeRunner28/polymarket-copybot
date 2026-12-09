/**
 * Win-rate populations (2026-12-09 self-audit, Lane B).
 *
 * A win RATE has no ledger. The fill-aware change landed on the dashboard home, /reports and the
 * EOD report on 2026-12-07/08 (src/lib/paper.ts isUnfilledLeg), but /performance and the
 * calibration table it renders still scored legs the resolver proved were never positions. Those
 * legs carry the phantom p(fill)=1 booking, so counting them as outcomes is not a rounding story:
 * measured on prisma/dev.db at 2026-12-09T02:2xZ (level=leg, settled isDemo=0) the C-200 lane read
 * 39.0% (n=3,366) instead of 48.0% (n=2,439) and the all-time calibration excess return read
 * -0.0661 (z=-7.76, "significantly worse than its prices") instead of +0.0010 (z=+0.10).
 *
 * EXCLUDED, never zeroed: a 0-PnL non-position is still a NON-win in a `pnl > 0` test, so zeroing
 * would leave it inside the denominator and keep the lie.
 *
 * The PnL SUMS stay on the raw ledger basis on purpose -- those rows are in
 * BotBankroll.realizedPnl, i.e. in netWorth -> the exposure cap -> the drawdown gate, and moving a
 * risk input is Lane A. This module only ever filters a RATE.
 */
import { isUnfilledLeg } from "./paper";

export type WinRateRow = { botId: string; realizedPnl?: number | null; fillStatus?: string | null };

/** Rows that are legitimately an outcome to score: any leg the resolver did NOT prove unfilled. */
export function scoredRows<T extends { fillStatus?: string | null }>(rows: T[]): T[] {
  return rows.filter((r) => !isUnfilledLeg(r));
}

export interface WinRateTally {
  n: number;
  wins: number;
  winRate: number | null;
}

/** Tally over a set of already-scored rows. `winRate` is null on an empty population, never 0. */
export function winRateTally(rows: WinRateRow[]): WinRateTally {
  const n = rows.length;
  const wins = rows.reduce((a, r) => a + ((r.realizedPnl ?? 0) > 0 ? 1 : 0), 0);
  return { n, wins, winRate: n ? (wins / n) * 100 : null };
}

/** Pooled tally plus a per-lane split over the same population. */
export function winRateTallies(rows: WinRateRow[]): { pooled: WinRateTally; byLane: Map<string, WinRateTally> } {
  const byLane = new Map<string, WinRateTally>();
  for (const lane of new Set(rows.map((r) => r.botId))) {
    byLane.set(lane, winRateTally(rows.filter((r) => r.botId === lane)));
  }
  return { pooled: winRateTally(rows), byLane };
}
