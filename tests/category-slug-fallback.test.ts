import { describe, it, expect, vi, afterEach } from "vitest";
import { PolymarketAdapter } from "../src/lib/adapters/polymarket";

/**
 * The v45 category-token fallback (apr-rec-2b422f2634b5, Lane A, approved
 * 2026-12-26T22:17:34Z; operator).
 *
 * WHY: `categoryFields()` derived `marketCategory` ONLY from the venue event
 * slug. On 2026-12-25 20:00:01 CDT one copy-eligible activity row for
 * `cs2-lvg-mornin-2026-12-25` carried NO `eventSlug`, so the row stored `''`
 * and score-trades' guard (`if (t.marketCategory && botBlacklist.includes(...))`)
 * silently skipped BOTH the v45 blacklist and the v45 per-slug cap — the cs2
 * leg booked at $17.37 and settled −$17.37, while the same market had been
 * refused as `v45 blacklist category "cs2"` twice earlier that day.
 *
 * The fallback is the market slug's own first segment, guarded so a
 * conditionId (hex, no dash) never becomes a slug family.
 */
const ADDR = "0x111f73e91f85b6fe4de1ddec3de2fe32122e355b";
const NOW_S = Math.floor(Date.now() / 1000);

function row(over: Record<string, unknown> = {}) {
  return {
    type: "TRADE",
    timestamp: NOW_S - 60,
    price: 0.5,
    usdcSize: 10,
    size: 20,
    slug: "cs2-lvg-mornin-2026-12-25",
    conditionId: "0xabc",
    outcome: "Yes",
    side: "BUY",
    ...over,
  };
}

function stubRows(rows: Record<string, unknown>[]) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (!String(url).includes("/activity?")) throw new Error(`unexpected request: ${url}`);
      return new Response(JSON.stringify({ data: rows, pagination: { next_cursor: null } }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    })
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("v45 category token — eventSlug fallback", () => {
  it("eventSlug present: unchanged (first segment of the EVENT slug)", async () => {
    stubRows([row({ slug: "some-market-2026-12-25", eventSlug: "nba-lal-bos" })]);
    const trades = await new PolymarketAdapter().fetchWalletActivity(ADDR, 1);
    expect(trades[0].marketCategory).toBe("nba");
  });

  it("eventSlug ABSENT: falls back to the market slug's first segment", async () => {
    stubRows([row()]);
    const trades = await new PolymarketAdapter().fetchWalletActivity(ADDR, 1);
    expect(trades[0].marketCategory).toBe("cs2");
  });

  it("eventSlug empty string is treated as absent", async () => {
    stubRows([row({ eventSlug: "" })]);
    const trades = await new PolymarketAdapter().fetchWalletActivity(ADDR, 1);
    expect(trades[0].marketCategory).toBe("cs2");
  });

  it("a conditionId-shaped slug (hex, no dash) never becomes a slug family", async () => {
    stubRows([row({ slug: "0x8f3a2c1d4e5f60718293a4b5c6d7e8f901234567", eventSlug: undefined })]);
    const trades = await new PolymarketAdapter().fetchWalletActivity(ADDR, 1);
    expect(trades[0].marketCategory).toBeUndefined();
  });
});
