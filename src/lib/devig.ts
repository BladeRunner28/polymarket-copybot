/**
 * DE-VIGGING — turn a multi-outcome booksum into probabilities (Lane A, approved ask
 * `apr-rec-ad6d80024061`, approved 2026-12-24T09:39:54Z; amendment 2026-12-24 recorded in
 * drafts/asset-audit-betterplacebet-20261224.md).
 *
 * STATUS: NOT WIRED. Nothing in the live path imports this module. It exists for the
 * pre-registered measurement its approval names (below): score each de-vigged probability
 * against resolved outcomes on Brier + log loss versus the raw price-implied baseline, and
 * adopt a method as a feature ONLY if it beats price-only on the SAME rows. Until that runs
 * and wins, this file is an instrument, not a signal source.
 *
 * WHY THREE METHODS AND NOT ONE — "de-vig" is not a specification
 *   Two independent MIT/unlicensed donors implement "Shin" and disagree by 1.1pp on the
 *   favourite of a 3.81% overround book (0.780952 vs 0.791655 on prices 0.8 / 0.2381): the
 *   Julliard-Shin n-way form normalises p_i^2 by S = sum(p) INSIDE the square root, the other
 *   omits it. On a 5.24% overround book the gap is 2.2pp. The variants are pinned here so a
 *   number we print is reproducible:
 *     - multiplicative / proportional: p_i / S
 *     - power:      solve sum(p_i^k) = 1 for k > 1 (bisection on [1,20], upper bound doubled
 *                   to 200 if the book is extreme), then p_i^k
 *     - shin:       pi_i = (sqrt(z^2 + 4(1-z)p_i^2/S) - z) / (2(1-z)), S inside the sqrt,
 *                   bisecting z on [0, 0.9999]   [Julliard-Shin 2008 n-way]
 *   EDGE CASE PINNED: when a complete-set book sums BELOW 1 (S <= 1) the methods are not applied
 *   at all — the vector is renormalised by S. (Donor divergence: one renormalises, the other
 *   returns z = 0 and an unnormalised vector summing to 0.894 on prices 0.294/0.278/0.323.)
 *
 * WHAT THIS IS NOT: a fee or an edge. Prices in, probabilities out; no fee law lives here
 * (src/lib/fee.ts owns that), no sizing (src/lib/kelly.ts), no gate.
 *
 * Sources of record: drafts/asset-audit-prediction-market-quant-20261224.md (MIT donor:
 * StaRKCrypto/prediction-market-quant, overround + proportional + Shin), and
 * drafts/asset-audit-betterplacebet-20261224.md (unlicensed donor: furious-developer/BetterPlaceBet,
 * DevigEngine.kt — power method + the variant disagreement; NOTHING was vendored from it, the
 * published definitions were reimplemented and the numbers re-derived independently).
 */

export type DevigMethod = "multiplicative" | "power" | "shin";

export interface DevigResult {
  /** de-vigged probabilities, summing to 1 */
  fair: number[];
  /** 1 / fair[i] — decimal odds, the form the donors print */
  fairOdds: number[];
  /** the raw prices as passed in */
  implied: number[];
  /** S - 1 (log of the book's margin over a complete set) */
  overround: number;
  /** 1 - 1/S: the book's hold as a fraction of turnover */
  hold: number;
  method: DevigMethod;
}

const EPS = 1e-12;

/** S = sum of the implied probabilities. A complete set sums to 1; a vigged book sums above 1. */
export function booksum(prices: number[]): number {
  return prices.reduce((a, b) => a + b, 0);
}

export function overround(prices: number[]): number {
  return booksum(prices) - 1;
}

export function hold(prices: number[]): number {
  const s = booksum(prices);
  return s > 0 ? 1 - 1 / s : 0;
}

function renormalise(probs: number[]): number[] {
  const s = probs.reduce((a, b) => a + b, 0);
  if (s <= 0) return probs.slice();
  return probs.map((p) => Math.min(Math.max(p / s, EPS), 1 - EPS));
}

function devigPower(raw: number[]): number[] {
  const f = (k: number) => raw.reduce((a, p) => a + Math.pow(p, k), 0) - 1;
  let lo = 1;
  let hi = 20;
  while (f(hi) > 0 && hi < 200) hi *= 2;
  for (let i = 0; i < 100; i++) {
    const mid = (lo + hi) / 2;
    const v = f(mid);
    if (Math.abs(v) < EPS) return raw.map((p) => Math.pow(p, mid));
    if (v > 0) lo = mid;
    else hi = mid;
  }
  return raw.map((p) => Math.pow(p, (lo + hi) / 2));
}

function devigShin(raw: number[], sum: number): number[] {
  const shinProb = (p: number, z: number) => {
    const inside = z * z + (4 * (1 - z) * p * p) / sum;
    return (Math.sqrt(inside) - z) / (2 * (1 - z));
  };
  const g = (z: number) => raw.reduce((a, p) => a + shinProb(p, z), 0) - 1;
  let lo = 0;
  let hi = 0.9999;
  for (let i = 0; i < 100; i++) {
    const mid = (lo + hi) / 2;
    const v = g(mid);
    if (Math.abs(v) < EPS) return raw.map((p) => shinProb(p, mid));
    if (v > 0) lo = mid;
    else hi = mid;
  }
  const z = (lo + hi) / 2;
  return raw.map((p) => shinProb(p, z));
}

/**
 * De-vig a set of implied probabilities (prices in (0,1], one per mutually exclusive outcome).
 * Requires at least 2 outcomes. Never throws on prices: values are floored to EPS.
 */
export function devig(prices: number[], method: DevigMethod = "multiplicative"): DevigResult {
  if (prices.length < 2) throw new Error("de-vig needs at least 2 outcomes");
  const implied = prices.map((p) => Math.min(Math.max(p, EPS), 1));
  const sum = booksum(implied);

  let fair: number[];
  if (sum <= 1.000001) {
    // pinned edge case: a complete set at or below 1 is renormalised, no model applied
    fair = renormalise(implied);
  } else if (method === "power") {
    fair = renormalise(devigPower(implied));
  } else if (method === "shin") {
    fair = renormalise(devigShin(implied, sum));
  } else {
    fair = renormalise(implied);
  }

  return {
    fair,
    fairOdds: fair.map((p) => 1 / p),
    implied,
    overround: sum - 1,
    hold: sum > 0 ? 1 - 1 / sum : 0,
    method,
  };
}
