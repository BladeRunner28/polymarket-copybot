/**
 * 2026-12-30 self-audit (Lane B) — DailyReport.openPositions stored open LEGS, not positions.
 *
 * The column is labelled "Open positions" on /reports while generateDailyReport wrote
 * `openTrades.length` — every status='open' row, including fillStatus='unfilled' legs the same
 * report text calls "NOT positions" and the Overview card already excludes. Measured live
 * 2026-12-30: 271 open rows = 263 positions + 8 unfilled; stored 2026-12-29 was 272 vs 264.
 * storedOpenPositions() is the single definition the upsert now writes.
 */
import { describe, it, expect } from "vitest";
import { storedOpenPositions } from "../src/lib/report";

describe("storedOpenPositions: the stored counter counts positions, not legs", () => {
  it("drops never-filled legs and keeps unresolved (fillStatus NULL) legs", () => {
    const rows = [
      { fillStatus: null },
      { fillStatus: "filled" },
      { fillStatus: "unfilled" },
      { fillStatus: "unfilled" },
    ];
    // 4 open rows -> 2 positions; a never-filled leg is not a position.
    expect(storedOpenPositions(rows)).toBe(2);
  });

  it("matches the live 2026-12-29 shape: 272 open legs = 264 positions + 8 unfilled", () => {
    const rows = [
      ...Array.from({ length: 263 }, () => ({ fillStatus: null as string | null })),
      { fillStatus: "filled" as string | null },
      ...Array.from({ length: 8 }, () => ({ fillStatus: "unfilled" as string | null })),
    ];
    expect(rows.length).toBe(272);
    expect(storedOpenPositions(rows)).toBe(264);
  });

  it("is 0 over an empty open book and never negative", () => {
    expect(storedOpenPositions([])).toBe(0);
    expect(storedOpenPositions([{ fillStatus: "unfilled" }])).toBe(0);
  });
});
