/**
 * Isotonic regression (PAVA) for the ML-1 isotonic-price read — card
 * `research-approved-reads-execution`, item YichengYang-Ethan/oracle3-prediction-market-agent.
 *
 * WHY THIS EXISTS: the oracle3 audit (drafts/oracle3-reaudit-20261113.md, §5) found an
 * out-of-sample result on 112k markets where price-only isotonic recalibration recovered 68%
 * of the apparent model gain over the market price. Its pre-registered read for us is a
 * one-hour replay: fit a monotone map price -> y on the TRAIN legs only, score Brier on the
 * frozen 2026-08-21 test legs, and compare to raw price. The ML-1 harness had no monotone
 * calibrator, so this is it — pure, deterministic, no dependencies.
 *
 * SHAPE: the model is a list of (threshold, value) knots with values non-decreasing. Prediction
 * is LINEAR INTERPOLATION between knots, flat outside the observed range (clipped to [0,1]) —
 * the same convention scikit-learn's IsotonicRegression uses, so a number read here is
 * comparable to the published one.
 *
 * Pure metric helper: reads nothing, writes nothing, no rule or threshold is consumed.
 */

export type IsotonicModel = {
  /** Strictly increasing x knots (the pooled predictor values actually observed in train). */
  thresholds: number[];
  /** Fitted probability at each knot, non-decreasing and within [0,1]. */
  values: number[];
  /** Rows the fit was given (finite x only). */
  n: number;
};

/**
 * Fit a monotone non-decreasing map by Pool Adjacent Violators (weighted).
 *
 * Inputs are paired (x, y). Rows with non-finite x or y are dropped; equal x values are merged
 * into one block with weight = number of rows (or the caller's weight) BEFORE pooling, so the
 * fit does not depend on input order. Throws on zero usable rows rather than inventing a map.
 */
export function fitIsotonic(
  xs: readonly number[],
  ys: readonly number[],
  weights?: readonly number[]
): IsotonicModel {
  if (xs.length !== ys.length) throw new Error("fitIsotonic: xs and ys differ in length");
  if (weights && weights.length !== xs.length) throw new Error("fitIsotonic: weights differ in length");
  const rows: { x: number; y: number; w: number }[] = [];
  for (let i = 0; i < xs.length; i++) {
    const x = xs[i];
    const y = ys[i];
    const w = weights ? weights[i] : 1;
    if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(w) || w <= 0) continue;
    rows.push({ x, y, w });
  }
  if (rows.length === 0) throw new Error("fitIsotonic: no finite rows");
  rows.sort((a, b) => a.x - b.x);

  // Merge equal x values first: one knot per distinct predictor value.
  type Block = { x: number; sumWY: number; sumW: number };
  const blocks: Block[] = [];
  for (const r of rows) {
    const last = blocks[blocks.length - 1];
    if (last && last.x === r.x) {
      last.sumWY += r.w * r.y;
      last.sumW += r.w;
    } else {
      blocks.push({ x: r.x, sumWY: r.w * r.y, sumW: r.w });
    }
  }

  // PAVA: while the previous block's mean exceeds the current one, pool them.
  const pooled: Block[] = [];
  for (const b of blocks) {
    pooled.push({ ...b });
    while (pooled.length > 1) {
      const cur = pooled[pooled.length - 1];
      const prev = pooled[pooled.length - 2];
      if (prev.sumWY / prev.sumW <= cur.sumWY / cur.sumW) break;
      pooled.pop();
      pooled.pop();
      pooled.push({ x: cur.x, sumWY: prev.sumWY + cur.sumWY, sumW: prev.sumW + cur.sumW });
    }
  }

  // A pooled block covers a contiguous range of knots; every knot inside it takes its mean.
  const thresholds = blocks.map((b) => b.x);
  const values = new Array<number>(blocks.length);
  let ki = 0;
  for (const p of pooled) {
    const mean = Math.min(1, Math.max(0, p.sumWY / p.sumW));
    // number of distinct knots whose x <= p.x and not yet filled
    while (ki < thresholds.length && thresholds[ki] <= p.x) values[ki++] = mean;
  }
  return { thresholds, values, n: rows.length };
}

/** Predict at one x: linear between knots, flat outside the observed range, clipped to [0,1]. */
export function predictIsotonic(model: IsotonicModel, x: number): number {
  const { thresholds: t, values: v } = model;
  if (t.length === 0) return Number.NaN;
  if (!Number.isFinite(x)) return Number.NaN;
  if (x <= t[0]) return v[0];
  const last = t.length - 1;
  if (x >= t[last]) return v[last];
  // binary search for the bracketing knots
  let lo = 0;
  let hi = last;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (t[mid] <= x) lo = mid;
    else hi = mid;
  }
  const span = t[hi] - t[lo];
  if (span <= 0) return v[lo];
  const frac = (x - t[lo]) / span;
  return Math.min(1, Math.max(0, v[lo] + frac * (v[hi] - v[lo])));
}

/** Convenience: fit from paired arrays and return a scorer. */
export function fitIsotonicScorer(xs: readonly number[], ys: readonly number[]): (x: number) => number {
  const m = fitIsotonic(xs, ys);
  return (x: number) => predictIsotonic(m, x);
}
