/**
 * Data API v1 is RETIRED on the wire (2026-12-11).
 *
 * Measured by direct probe at 2026-12-11T15:1xZ: /v1/leaderboard, /activity,
 * /positions, /closed-positions and /trades ALL answer HTTP 410
 * {"error":"Data API v1 has been retired"}. The adapter used to advertise
 * "ROLLBACK IS ONE ENV VAR: DATA_API_VERSION=v1" — a footgun, because that env var now
 * points every scan at a dead route and the failure only surfaced as an AdapterError
 * from inside a pagination loop (or, in the tape scripts, as silently-unreachable legs).
 *
 * These arms pin the guard: asking for v1 throws immediately, names the retirement, and
 * never reaches the network. They must stay red if anyone restores a silent v1 fallback.
 */
import { describe, it, expect, afterEach } from "vitest";
import {
  PolymarketAdapter,
  DATA_API_V1_RETIRED_AT,
  dataApiV1Requested,
} from "../src/lib/adapters/polymarket";

const prev = process.env.DATA_API_VERSION;
afterEach(() => {
  if (prev === undefined) delete process.env.DATA_API_VERSION;
  else process.env.DATA_API_VERSION = prev;
});

describe("Data API v1 retirement guard", () => {
  it("names the retirement date the probe measured", () => {
    expect(DATA_API_V1_RETIRED_AT).toBe("2026-10-24");
  });

  it("detects the dead-version request, and only that", () => {
    process.env.DATA_API_VERSION = "v1";
    expect(dataApiV1Requested()).toBe(true);
    process.env.DATA_API_VERSION = " V1 ";
    expect(dataApiV1Requested()).toBe(true);
    process.env.DATA_API_VERSION = "v2";
    expect(dataApiV1Requested()).toBe(false);
    delete process.env.DATA_API_VERSION;
    expect(dataApiV1Requested()).toBe(false);
  });

  it("leaderboard throws an AdapterError (410) instead of building a v1 URL", async () => {
    process.env.DATA_API_VERSION = "v1";
    const a = new PolymarketAdapter();
    // No fetch stub: the guard must fire BEFORE any network call, so a network
    // attempt would surface as a TypeError/HTTP error, not this AdapterError.
    await expect(a.fetchLeaderboard(5)).rejects.toMatchObject({ name: "AdapterError", status: 410 });
  });

  it("the thrown message says v1 is retired and how to fix it", async () => {
    process.env.DATA_API_VERSION = "v1";
    const a = new PolymarketAdapter();
    let msg = "";
    try {
      await a.fetchWalletActivity("0x0000000000000000000000000000000000000001", 7);
    } catch (e) {
      msg = e instanceof Error ? e.message : String(e);
    }
    expect(msg).toMatch(/retired/i);
    expect(msg).toMatch(/DATA_API_VERSION=v1/);
    expect(msg).toMatch(/v2/);
  });
});
