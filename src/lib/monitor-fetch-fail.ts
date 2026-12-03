/**
 * monitor-fetch-fail — the failure-path identity for one monitor cycle.
 *
 * WHY (rec-45076ed8d5d8, approved 2026-12-02): a cycle that lost wallets printed
 * `Failures (65)` and NOTHING that says how many wallets the cycle was supposed to
 * cover, so "complete" and "fetch-fail" could not be told apart from the log. Four
 * outages (11-24, 11-25, 11-28, 12-01) self-healed, so the retry/timeout/concurrency
 * knobs stay untouched; this module only NAMES the failed cycle.
 *
 * THE RULE: a cycle is `fetch-fail` iff at least one wallet fetch failed. `total` is
 * the wallet count the cycle STARTED with — not the queue length after the workers
 * drained it, which is always 0 and would make every cycle read complete.
 */

export interface CycleOutcome {
  /** Wallets the cycle was queued to fetch, counted BEFORE the pool drains. */
  wallets: number;
  failed: number;
  newTrades: number;
  newObserved: number;
}

export type CycleStatus = "complete" | "fetch-fail";

export function cycleStatus(o: CycleOutcome): CycleStatus {
  return o.failed > 0 ? "fetch-fail" : "complete";
}

/** True when EVERY wallet fetch failed — the cycle learned nothing at all. */
export function isTotalFetchFailure(o: CycleOutcome): boolean {
  return o.wallets > 0 && o.failed >= o.wallets;
}

/**
 * The one line a failed cycle prints. Null when nothing failed, so a clean cycle
 * cannot be mistaken for a lossy one. `(no scoring)` is printed only when the cycle
 * stored no trades — with K>0 the scorer does run, and saying otherwise would be a
 * basis lie of exactly the kind this line exists to end.
 */
export function fetchFailLine(o: CycleOutcome): string | null {
  if (o.failed <= 0) return null;
  const head = `[FETCH-FAIL] ${o.failed}/${o.wallets} wallets failed, new trades this cycle ${o.newTrades}`;
  return o.newTrades + o.newObserved === 0 ? `${head} (no scoring)` : head;
}
