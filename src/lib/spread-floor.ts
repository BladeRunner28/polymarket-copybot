/**
 * MAKER SPREAD FLOOR — the fee-derived minimum quote width (Lane A, APPROVED 2026-12-13).
 *
 * STATUS: NOT WIRED. Nothing in the live path imports this module yet, because the
 * wide-book maker path it guards does not exist. It is the precondition for that path
 * (rec-04115cb4435b), and it exists so the eventual maker cannot quote a spread that is
 * negative-EV by construction.
 *
 * ORIGIN
 *   Ported from kel-reid/Kalshi-Trading-Bot `calculate_spread_floor_cents()`
 *   (drafts/asset-audit-kalshi-mm-20261213.md). Their form is
 *       floor = max(MIN_SPREAD, ceil(2 * ceil(Fee(S)) + TargetEdge))
 *   Two corrections are applied here for OUR venue, and both are load-bearing:
 *
 *   1. NO CEIL-TO-CENT. Kalshi rounds fees up to the integer cent per fill leg, so at
 *      50c their fee is ceil(0.07*50*50/100) = ceil(1.75) = 2c and their round trip is
 *      4c. That artifact is what makes sub-4c spreads near 50c negative EV *for them*.
 *      Polymarket bills a percentage with no per-leg rounding, so `roundFeeToCent` is
 *      false by default and the floor is correspondingly lower.
 *
 *   2. MAKER PAYS ZERO. Polymarket charges the TAKER. A resting quote that is filled
 *      pays no fee, so for a maker the whole fee term collapses and the floor reduces
 *      to `max(minSpread, targetEdge)`. This is why the Phase 1 maker is EASIER than
 *      the plan assumed, not harder. Set `maker: false` to price a taker entry.
 *
 * THE LAW IS IMPORTED, NEVER RE-IMPLEMENTED
 *   `takerFeePerShare` from src/lib/scoring/price-edge.ts, which fee.ts names as the
 *   source of record. Do not add a fourth copy of C*rate*p*(1-p).
 *
 * WHAT THIS DOES *NOT* DO
 *   It does not make a losing strategy profitable. It stops a maker from quoting so
 *   tight that the fee eats the spread. A taker whose selection edge is negative stays
 *   negative no matter how wide the book is — our filled legs run -14.1%/leg, and that
 *   is a selection problem this module cannot touch.
 */

import { takerFeePerShare } from "./scoring/price-edge";

export interface SpreadFloorInput {
  /** Quote midpoint / entry price in price units (0..1), e.g. 0.42. */
  price: number;
  /** Venue taker fee rate for this market: 0.05 | 0.04 | 0.07 | 0.01 | 0. */
  feeRate: number;
  /** Edge we require on top of fees, in price units (0.01 = 1 cent). */
  targetEdge: number;
  /** Absolute floor regardless of fees, in price units. */
  minSpread: number;
  /** true = resting quote (pays no fee on Polymarket). false = taker entry. */
  maker: boolean;
  /** true only for venues that round fees up to the integer cent per leg (Kalshi). */
  roundFeeToCent?: boolean;
}

export interface SpreadFloor {
  /** Minimum viable quote width, in price units. */
  floor: number;
  /** Fee paid per leg, in price units. */
  feePerLeg: number;
  /** Fee paid on a full round trip (entry + exit), in price units. */
  roundTripFee: number;
  /** Which term set the floor. */
  reason: "min_spread" | "fee_plus_edge";
  /** False when the input could not be priced (floor falls back to minSpread). */
  priced: boolean;
}

const EPS = 1e-9;

/** Round a price-unit amount up to the next whole cent. */
function ceilToCent(x: number): number {
  return Math.ceil(x * 100 - EPS) / 100;
}

/**
 * The minimum spread a quote may use and still clear fees plus a target edge.
 *
 * Returns a floor in price units. `priced: false` means the price was outside (0,1)
 * and the floor degraded to `minSpread` — callers should treat that as "do not quote"
 * rather than "quote at the floor".
 */
export function spreadFloor(input: SpreadFloorInput): SpreadFloor {
  const { price, feeRate, targetEdge, minSpread } = input;
  const roundFeeToCent = input.roundFeeToCent ?? false;
  const minSpreadSafe = Math.max(0, minSpread || 0);
  const targetEdgeSafe = Math.max(0, targetEdge || 0);

  // A price of 0 or 1 has no spread to quote around, and a negative/NaN price is a bug.
  if (!Number.isFinite(price) || price <= 0 || price >= 1) {
    return {
      floor: minSpreadSafe,
      feePerLeg: 0,
      roundTripFee: 0,
      reason: "min_spread",
      priced: false,
    };
  }

  const rateSafe = Number.isFinite(feeRate) ? Math.max(0, feeRate) : 0;
  // Maker pays nothing on Polymarket; a taker pays perleg, twice for a round trip.
  const rawPerLeg = input.maker ? 0 : takerFeePerShare(price, rateSafe);
  const feePerLeg = roundFeeToCent ? ceilToCent(rawPerLeg) : rawPerLeg;
  const roundTripFee = 2 * feePerLeg;

  const feePlusEdge = roundTripFee + targetEdgeSafe;
  const floor = Math.max(minSpreadSafe, roundFeeToCent ? ceilToCent(feePlusEdge) : feePlusEdge);

  return {
    floor,
    feePerLeg,
    roundTripFee,
    reason: feePlusEdge > minSpreadSafe + EPS ? "fee_plus_edge" : "min_spread",
    priced: true,
  };
}

/** Convenience: does a proposed quote width clear the floor? */
export function spreadClearsFloor(width: number, floor: SpreadFloor): boolean {
  if (!floor.priced) return false;
  return Number.isFinite(width) && width + EPS >= floor.floor;
}
