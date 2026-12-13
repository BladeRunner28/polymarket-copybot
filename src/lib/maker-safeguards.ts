/**
 * MAKER SAFEGUARDS — the quote-time guard parameter set (Lane A, APPROVED 2026-12-13).
 *
 * STATUS: NOT WIRED. Nothing in the live path imports this module; the maker path it
 * protects does not exist yet. Every constant below is defaulted to the value from
 * kel-reid/Kalshi-Trading-Bot (drafts/asset-audit-kalshi-mm-20261213.md), copied
 * because those numbers encode losses the author already paid for.
 *
 * WHY A MODULE AND NOT JUST NUMBERS IN THE MAKER
 *   These five guards interact (a fill pauses quoting; a pause is irrelevant if the
 *   price collar already forbids the band; the blackout only matters inside the
 *   collar). Putting them behind one `quoteGate()` makes the precedence explicit and
 *   makes each guard individually testable, so the maker path cannot silently drop one.
 *
 * HONEST LIMIT — THE POST-FILL PAUSE CANNOT BE VALIDATED YET
 *   Measured 2026-12-13 against our own book: of 418 filled legs, only **5** had a
 *   follow-on fill in the same market-outcome within 12s (and the same 5 within 60s and
 *   within 5 minutes; median legs per market cell = 1). We do not rest quotes, so we
 *   do not get hit repeatedly while quoting, which is the exact phenomenon
 *   `postFillPauseSeconds` defends against. The guard is therefore carried for the
 *   maker path where it becomes reachable, and its value is UNTESTED here. Do not cite
 *   it as evidence-backed on this venue.
 *
 *   The fast-market pull has the same shape of problem: we have no recorded quote-level
 *   price velocity, so `fastMarketMoveCents` is also a copied constant, not a fitted one.
 */

export interface MakerSafeguards {
  /** Below this price, quoting is disabled entirely (deep longshot). */
  priceCollarLow: number;
  /** Above this price, quoting is disabled entirely (near-certain). */
  priceCollarHigh: number;
  /** No quoting this close to settlement (minutes). */
  preSettlementMinutes: number;
  /** Inside the pre-settlement window, quotes are pulled if mid is inside this band. */
  blackoutBandLow: number;
  blackoutBandHigh: number;
  /** A mid move of at least this many cents inside `fastMarketWindowSeconds` is a fast market. */
  fastMarketMoveCents: number;
  fastMarketWindowSeconds: number;
  /** How long to stay out after a fast market is detected. */
  fastMarketPauseSeconds: number;
  /** How long to stay out after any fill, so the book can settle. */
  postFillPauseSeconds: number;
}

export const MAKER_SAFEGUARDS: MakerSafeguards = {
  priceCollarLow: 0.1,
  priceCollarHigh: 0.9,
  preSettlementMinutes: 90,
  blackoutBandLow: 0.15,
  blackoutBandHigh: 0.85,
  fastMarketMoveCents: 6,
  fastMarketWindowSeconds: 20,
  fastMarketPauseSeconds: 30,
  postFillPauseSeconds: 12,
};

export type QuoteBlockReason =
  | "ok"
  | "price_collar"
  | "pre_settlement"
  | "expiration_blackout"
  | "fast_market"
  | "post_fill_pause";

export interface QuoteGateInput {
  /** Current mid price in price units (0..1). */
  midPrice: number;
  /** Minutes until market settlement. Negative/0 means expired. */
  minutesToSettlement: number;
  /** Absolute mid move observed inside the fast-market window, in cents. Omit if unknown. */
  recentMoveCents?: number | null;
  /** Seconds since our last fill in this market. Omit if we have never filled. */
  secondsSinceLastFill?: number | null;
}

export interface QuoteGateResult {
  allow: boolean;
  reason: QuoteBlockReason;
  /** Human-readable explanation for the log line. */
  detail: string;
}

/**
 * Decide whether a resting quote may be placed or kept right now.
 *
 * Precedence (cheapest and most terminal first): collar -> pre-settlement ->
 * blackout -> fast market -> post-fill pause. Collar is first because it is a pure
 * band test and a price outside it makes every later check moot.
 */
export function quoteGate(
  input: QuoteGateInput,
  cfg: MakerSafeguards = MAKER_SAFEGUARDS,
): QuoteGateResult {
  const { midPrice, minutesToSettlement } = input;

  if (!Number.isFinite(midPrice) || midPrice <= 0 || midPrice >= 1) {
    return { allow: false, reason: "price_collar", detail: `mid ${midPrice} is not a tradable price` };
  }

  if (midPrice < cfg.priceCollarLow || midPrice > cfg.priceCollarHigh) {
    return {
      allow: false,
      reason: "price_collar",
      detail: `mid ${midPrice.toFixed(3)} outside collar ${cfg.priceCollarLow}-${cfg.priceCollarHigh}`,
    };
  }

  if (!Number.isFinite(minutesToSettlement) || minutesToSettlement <= 0) {
    return { allow: false, reason: "pre_settlement", detail: `expired (${minutesToSettlement} min)` };
  }

  if (minutesToSettlement <= cfg.preSettlementMinutes) {
    const insideBand = midPrice >= cfg.blackoutBandLow && midPrice <= cfg.blackoutBandHigh;
    if (insideBand) {
      return {
        allow: false,
        reason: "expiration_blackout",
        detail:
          `${minutesToSettlement.toFixed(0)} min to settlement and mid ` +
          `${midPrice.toFixed(3)} inside danger band ${cfg.blackoutBandLow}-${cfg.blackoutBandHigh}`,
      };
    }
    return {
      allow: false,
      reason: "pre_settlement",
      detail: `${minutesToSettlement.toFixed(0)} min <= pre-settlement ${cfg.preSettlementMinutes}`,
    };
  }

  const move = input.recentMoveCents;
  if (move != null && Number.isFinite(move) && Math.abs(move) >= cfg.fastMarketMoveCents) {
    return {
      allow: false,
      reason: "fast_market",
      detail: `mid moved ${Math.abs(move).toFixed(1)}c in ${cfg.fastMarketWindowSeconds}s ` +
        `>= ${cfg.fastMarketMoveCents}c; out for ${cfg.fastMarketPauseSeconds}s`,
    };
  }

  const since = input.secondsSinceLastFill;
  if (since != null && Number.isFinite(since) && since >= 0 && since < cfg.postFillPauseSeconds) {
    return {
      allow: false,
      reason: "post_fill_pause",
      detail: `filled ${since.toFixed(1)}s ago; pause is ${cfg.postFillPauseSeconds}s`,
    };
  }

  return { allow: true, reason: "ok", detail: "clears collar, settlement, velocity and pause" };
}
