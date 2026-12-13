import { describe, it, expect } from "vitest";
import { spreadFloor, spreadClearsFloor } from "../src/lib/spread-floor";
import { quoteGate, MAKER_SAFEGUARDS } from "../src/lib/maker-safeguards";

/**
 * Tests for the two Lane A modules approved 2026-12-13 out of the Kalshi-maker audit
 * (drafts/asset-audit-kalshi-mm-20261213.md). Both are NOT WIRED; these tests pin the
 * arithmetic so the maker path cannot import a subtly different floor later.
 */
describe("spreadFloor", () => {
  it("charges a maker NOTHING and collapses the floor to minSpread + targetEdge", () => {
    const f = spreadFloor({ price: 0.5, feeRate: 0.05, targetEdge: 0.02, minSpread: 0.01, maker: true });
    expect(f.feePerLeg).toBe(0);
    expect(f.roundTripFee).toBe(0);
    expect(f.floor).toBeCloseTo(0.02, 10);
    expect(f.reason).toBe("fee_plus_edge");
    expect(f.priced).toBe(true);
  });

  it("prices a TAKER round trip under Polymarket law with NO cent rounding", () => {
    // takerFeePerShare(0.5, 0.05) = 0.0125 -> round trip 0.025
    const f = spreadFloor({ price: 0.5, feeRate: 0.05, targetEdge: 0.01, minSpread: 0.01, maker: false });
    expect(f.feePerLeg).toBeCloseTo(0.0125, 10);
    expect(f.roundTripFee).toBeCloseTo(0.025, 10);
    expect(f.floor).toBeCloseTo(0.035, 10);
  });

  it("reproduces Kalshi's ceil-to-cent artifact ONLY when asked", () => {
    // 0.07 * 0.5 * 0.5 = 0.0175 -> ceil to 0.02/leg -> 0.04 round trip
    const kalshi = spreadFloor({
      price: 0.5, feeRate: 0.07, targetEdge: 0, minSpread: 0.01,
      maker: false, roundFeeToCent: true,
    });
    expect(kalshi.feePerLeg).toBeCloseTo(0.02, 10);
    expect(kalshi.roundTripFee).toBeCloseTo(0.04, 10);
    expect(kalshi.floor).toBeCloseTo(0.04, 10);

    // Same inputs without the artifact: the floor is strictly lower.
    const poly = spreadFloor({
      price: 0.5, feeRate: 0.07, targetEdge: 0, minSpread: 0.01,
      maker: false, roundFeeToCent: false,
    });
    expect(poly.floor).toBeCloseTo(0.035, 10);
    expect(poly.floor).toBeLessThan(kalshi.floor);
  });

  it("falls back to minSpread and flags priced=false outside (0,1)", () => {
    for (const price of [0, 1, -0.1, 1.5, NaN, Infinity]) {
      const f = spreadFloor({ price, feeRate: 0.05, targetEdge: 0.01, minSpread: 0.02, maker: true });
      expect(f.priced).toBe(false);
      expect(f.floor).toBe(0.02);
    }
  });

  it("lets minSpread win when fees plus edge are cheaper", () => {
    const f = spreadFloor({ price: 0.95, feeRate: 0.01, targetEdge: 0, minSpread: 0.05, maker: false });
    expect(f.reason).toBe("min_spread");
    expect(f.floor).toBe(0.05);
  });

  it("is cheaper at high prices than near 50c for a taker", () => {
    const near50 = spreadFloor({ price: 0.5, feeRate: 0.05, targetEdge: 0, minSpread: 0, maker: false });
    const near95 = spreadFloor({ price: 0.95, feeRate: 0.05, targetEdge: 0, minSpread: 0, maker: false });
    expect(near95.floor).toBeLessThan(near50.floor);
  });

  it("spreadClearsFloor refuses a block when the price was not priced", () => {
    const unpriced = spreadFloor({ price: NaN, feeRate: 0.05, targetEdge: 0, minSpread: 0.01, maker: true });
    expect(spreadClearsFloor(1, unpriced)).toBe(false);
  });

  it("spreadClearsFloor accepts exactly the floor and rejects one tick below", () => {
    const f = spreadFloor({ price: 0.5, feeRate: 0.05, targetEdge: 0.01, minSpread: 0.01, maker: false });
    expect(spreadClearsFloor(f.floor, f)).toBe(true);
    expect(spreadClearsFloor(f.floor - 0.001, f)).toBe(false);
  });
});

describe("quoteGate", () => {
  const base = { midPrice: 0.5, minutesToSettlement: 60 * 24 * 3 };

  it("allows a plain mid-band quote with no adverse inputs", () => {
    expect(quoteGate(base).allow).toBe(true);
    expect(quoteGate(base).reason).toBe("ok");
  });

  it("blocks both sides of the price collar", () => {
    expect(quoteGate({ ...base, midPrice: 0.05 }).reason).toBe("price_collar");
    expect(quoteGate({ ...base, midPrice: 0.95 }).reason).toBe("price_collar");
    // boundary is exclusive: exactly 0.10 and exactly 0.90 are still quotable
    expect(quoteGate({ ...base, midPrice: 0.1 }).allow).toBe(true);
    expect(quoteGate({ ...base, midPrice: 0.9 }).allow).toBe(true);
  });

  it("blocks expired and non-finite settlement times", () => {
    expect(quoteGate({ ...base, minutesToSettlement: 0 }).reason).toBe("pre_settlement");
    expect(quoteGate({ ...base, minutesToSettlement: -5 }).reason).toBe("pre_settlement");
    expect(quoteGate({ ...base, minutesToSettlement: NaN }).reason).toBe("pre_settlement");
  });

  it("distinguishes the inner blackout band from plain pre-settlement", () => {
    // inside the danger band -> blackout
    expect(quoteGate({ ...base, minutesToSettlement: 30, midPrice: 0.5 }).reason)
      .toBe("expiration_blackout");
    // inside the COLLAR but below the danger band (0.10 < 0.12 < 0.15) -> blocked as
    // pre_settlement, NOT as a collar breach and NOT as a blackout
    expect(quoteGate({ ...base, minutesToSettlement: 30, midPrice: 0.12 }).reason)
      .toBe("pre_settlement");
    // above the collar entirely -> collar wins over the settlement window
    expect(quoteGate({ ...base, minutesToSettlement: 30, midPrice: 0.92 }).reason)
      .toBe("price_collar");
  });

  it("pulls quotes on a fast market in either direction", () => {
    expect(quoteGate({ ...base, recentMoveCents: 6 }).reason).toBe("fast_market");
    expect(quoteGate({ ...base, recentMoveCents: -8 }).reason).toBe("fast_market");
    expect(quoteGate({ ...base, recentMoveCents: 5.9 }).allow).toBe(true);
    // unknown velocity must not block: absence of data is not evidence of a fast market
    expect(quoteGate({ ...base, recentMoveCents: null }).allow).toBe(true);
    expect(quoteGate({ ...base, recentMoveCents: undefined }).allow).toBe(true);
  });

  it("honours the post-fill pause and stops blocking once it elapses", () => {
    expect(quoteGate({ ...base, secondsSinceLastFill: 0 }).reason).toBe("post_fill_pause");
    expect(quoteGate({ ...base, secondsSinceLastFill: 11.9 }).reason).toBe("post_fill_pause");
    expect(quoteGate({ ...base, secondsSinceLastFill: 12 }).allow).toBe(true);
    expect(quoteGate({ ...base, secondsSinceLastFill: null }).allow).toBe(true);
  });

  it("precedence: collar beats pre-settlement beats pause", () => {
    // all three firing at once -> collar wins
    expect(quoteGate({ midPrice: 0.02, minutesToSettlement: 10, secondsSinceLastFill: 0 }).reason)
      .toBe("price_collar");
    // collar clear, settlement + pause firing -> settlement wins
    expect(quoteGate({ midPrice: 0.5, minutesToSettlement: 10, secondsSinceLastFill: 0 }).reason)
      .toBe("expiration_blackout");
  });

  it("carries the audited repo defaults", () => {
    expect(MAKER_SAFEGUARDS).toMatchObject({
      priceCollarLow: 0.1,
      priceCollarHigh: 0.9,
      preSettlementMinutes: 90,
      blackoutBandLow: 0.15,
      blackoutBandHigh: 0.85,
      fastMarketMoveCents: 6,
      fastMarketWindowSeconds: 20,
      fastMarketPauseSeconds: 30,
      postFillPauseSeconds: 12,
    });
  });
});
