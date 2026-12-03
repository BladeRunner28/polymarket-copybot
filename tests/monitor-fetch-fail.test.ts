import { describe, it, expect } from "vitest";
import {
  cycleStatus,
  fetchFailLine,
  isTotalFetchFailure,
  type CycleOutcome,
} from "../src/lib/monitor-fetch-fail";

const base: CycleOutcome = { wallets: 65, failed: 0, newTrades: 3, newObserved: 1 };

describe("monitor-fetch-fail", () => {
  it("a clean cycle prints nothing and reads complete", () => {
    expect(fetchFailLine(base)).toBeNull();
    expect(cycleStatus(base)).toBe("complete");
    expect(isTotalFetchFailure(base)).toBe(false);
  });

  it("names the failed count against the wallet count the cycle started with", () => {
    const line = fetchFailLine({ ...base, failed: 3, wallets: 65 });
    expect(line).toBe("[FETCH-FAIL] 3/65 wallets failed, new trades this cycle 3");
    expect(cycleStatus({ ...base, failed: 3 })).toBe("fetch-fail");
  });

  it("says (no scoring) only when the cycle stored nothing", () => {
    expect(fetchFailLine({ wallets: 65, failed: 65, newTrades: 0, newObserved: 0 })).toBe(
      "[FETCH-FAIL] 65/65 wallets failed, new trades this cycle 0 (no scoring)"
    );
    // observation-only rows still mean the pipeline ran: no (no scoring) claim.
    expect(fetchFailLine({ wallets: 65, failed: 2, newTrades: 0, newObserved: 4 })).toBe(
      "[FETCH-FAIL] 2/65 wallets failed, new trades this cycle 0"
    );
  });

  it("a total failure is distinguishable from a partial one", () => {
    expect(isTotalFetchFailure({ ...base, failed: 65 })).toBe(true);
    expect(isTotalFetchFailure({ ...base, failed: 64 })).toBe(false);
  });

  it("MUTATION: a zero-wallet cycle can never read as a total failure", () => {
    // The defect this pins: comparing against the queue length AFTER the pool drains
    // (always 0) makes 0 >= 0 true and 65 >= 0 true — both cycles would "pass".
    expect(isTotalFetchFailure({ ...base, wallets: 0, failed: 0 })).toBe(false);
    expect(isTotalFetchFailure({ ...base, wallets: 65, failed: 65 })).toBe(true);
  });
});
