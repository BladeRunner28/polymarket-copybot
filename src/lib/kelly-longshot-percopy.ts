/**
 * kelly-longshot-percopy — the SECOND (still open) reading of roadmap card
 * `kelly-oct15-lambda-refit-capture`: does the <0.20 per-copy edge that carried the
 * Kelly window survive at the live $100 cap?
 *
 * WHY THE CARD EXISTS. `kelly-cap-trim-oct13-decision` continued Kelly on the strength of
 * the window's long-shot leg: <0.20 realized $3,615 on n=53 = $68.21 per copy, against a
 * pre-Kelly baseline of $6.04 (n=77). The trim it declined would have removed 41% of the
 * window's profit. The card therefore carried a WATCH ITEM: if that per-copy edge decays,
 * the lever is the sizer (λ̂) or kellyFraction — not a cap trim. The first reading of that
 * card (does λ̂(<0.20) rise toward 0) is table arithmetic and is answered in the script's
 * λ̂ series; this module answers the second.
 *
 * THIS MODULE IS ARITHMETIC AND LABELS ONLY. It reads nothing, writes nothing. Nothing it
 * returns may be applied to a rule: a sizer/λ̂/cap response is Lane A and must be proposed.
 *
 * BASIS (must travel with every printed number):
 *   population = settled main-lane C-200 copies, entryPrice < 0.20, journaled ruleSetVersion >= 49
 *   level      = one copy
 *   clock      = the copy's open time (cohort basis), split at the Kelly window close
 *                (2026-10-08T23:59Z); settled-basis PnL is what is summed
 *   PnL basis  = BOOKED (fillStatus-agnostic, as every published C-200 figure is): a leg the
 *                market may never have reached is still booked. `c200-fill-resolution.ts` says
 *                the reach is a small fraction of booked intents, so a POSITIVE booked figure is
 *                an upper bound. This caveat is stated, never resolved, here.
 *
 * PRE-REGISTERED RULE, fixed 2026-12-03 BEFORE the band / ex-top-10 read, and DISCLOSED
 * NON-BLIND: the monthly aggregate sign was already visible when the rule was written
 * (Oct <0.20 main-lane +$212, Nov −$831, on the same filter). What this rule therefore
 * decides is MAGNITUDE and CONCENTRATION, never direction:
 *   - n < 40 settled post-window copies -> INSUFFICIENT_DATA (no verdict, mirrors the n<40
 *     bar card `kelly-window-020-040-unresolved` used);
 *   - SURVIVES  iff post per-copy >= 0.5 x the window per-copy on the SAME code path AND
 *     ex-top-10 per-copy > 0;
 *   - DECAYED   iff post per-copy <= 0 OR ex-top-10 per-copy <= 0;
 *   - INDETERMINATE otherwise (it cleared half the bar but only on its winners, or vice versa).
 * REFUTATION of a DECAYED verdict: on a doubled post-window population (>=80 settled copies)
 * a re-read returns per-copy >= half the window figure with ex-top-10 positive. Refutation of
 * SURVIVES: either clause fails on a re-read of the same basis.
 */

/** Kelly window close (official Phase-B read window, 2026-10-08 23:59Z). */
export const KELLY_WINDOW_END_MS = Date.UTC(2026, 9, 8, 23, 59);

/** Long-shot band upper edge (exclusive), the band the card's watch item names. */
export const LONGSHOT_HI = 0.2;

/** Pre-registered minimum settled copies for any post-window verdict. */
export const MIN_LEGS = 40;

/** Fraction trimmed from EACH tail when the trimmed mean is printed. */
export const TRIM_FRAC = 0.1;

/** How many biggest winners are removed for the ex-top-10 read. */
export const EX_TOP = 10;

export type Era = "WINDOW" | "POST";

export interface Leg {
  pnl: number;
  openedAtMs: number;
  market: string;
  wallet: string;
}

export function eraOf(openedAtMs: number): Era {
  return openedAtMs < KELLY_WINDOW_END_MS ? "WINDOW" : "POST";
}

/** Same band edges as `kelly-window-report.ts`, so the two readers cannot disagree. */
export function bandOf(price: number): string {
  if (price < 0.2) return "<0.20";
  if (price < 0.4) return "0.20-0.40";
  if (price < 0.6) return "0.40-0.60";
  if (price < 0.8) return "0.60-0.80";
  return ">=0.80";
}

export interface Stats {
  n: number;
  sum: number;
  mean: number;
  median: number;
  trimmedMean: number | null;
  trimmedN: number;
  exTopMean: number | null;
  exTopSum: number | null;
  exTopN: number;
  positiveShare: number;
  absSum: number;
  /** Share of absolute PnL carried by the 10 legs with the largest |pnl|. */
  top10AbsShare: number | null;
  biggest: number;
  topMarket: string | null;
  topMarketShare: number;
  topWallet: string | null;
  topWalletShare: number;
}

function medianOf(sorted: number[]): number {
  const n = sorted.length;
  if (n === 0) return 0;
  const mid = Math.floor(n / 2);
  return n % 2 === 1 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

/**
 * Group the largest shares of absolute PnL by a key. Concentration is measured on |pnl| so the
 * share stays meaningful on a loss-heavy book (a share of a negative sum would not).
 */
function topShare(legs: Leg[], key: (l: Leg) => string): { top: string | null; share: number } {
  const absSum = legs.reduce((a, l) => a + Math.abs(l.pnl), 0);
  if (absSum === 0 || legs.length === 0) return { top: null, share: 0 };
  const by = new Map<string, number>();
  for (const l of legs) by.set(key(l), (by.get(key(l)) ?? 0) + Math.abs(l.pnl));
  let top: string | null = null;
  let best = -1;
  for (const [k, v] of by) {
    if (v > best) { best = v; top = k; }
  }
  return { top, share: best / absSum };
}

/**
 * One eras' worth of statistics. `exTopMean` removes the EX_TOP largest SIGNED pnl legs (the
 * winners), which is the standard "is this one leg" test the queue notes use. `top10AbsShare`
 * is the complementary read: how much of the absolute book sits in ten legs, winners or losers.
 */
export function summarise(legs: Leg[]): Stats {
  const n = legs.length;
  const pnls = legs.map((l) => l.pnl);
  const sorted = [...pnls].sort((a, b) => a - b);
  const sum = pnls.reduce((a, b) => a + b, 0);
  const absSum = pnls.reduce((a, b) => a + Math.abs(b), 0);

  const cut = Math.floor(n * TRIM_FRAC);
  const trimmed = cut > 0 ? sorted.slice(cut, n - cut) : sorted;
  const trimmedMean = trimmed.length >= 10 ? trimmed.reduce((a, b) => a + b, 0) / trimmed.length : null;

  const bySigned = [...pnls].sort((a, b) => b - a);
  const keep = n > EX_TOP ? bySigned.slice(EX_TOP) : [];
  const exTopSum = n > EX_TOP ? keep.reduce((a, b) => a + b, 0) : null;
  const exTopMean = n > EX_TOP ? exTopSum! / keep.length : null;

  const byAbs = [...pnls].sort((a, b) => Math.abs(b) - Math.abs(a)).slice(0, EX_TOP);
  const top10AbsShare = absSum > 0 && n > 0 ? byAbs.reduce((a, b) => a + Math.abs(b), 0) / absSum : null;

  const market = topShare(legs, (l) => l.market);
  const wallet = topShare(legs, (l) => l.wallet);

  return {
    n,
    sum,
    mean: n ? sum / n : 0,
    median: medianOf(sorted),
    trimmedMean,
    trimmedN: trimmed.length,
    exTopMean,
    exTopSum,
    exTopN: keep.length,
    positiveShare: n ? pnls.filter((p) => p > 0).length / n : 0,
    absSum,
    top10AbsShare,
    biggest: n ? Math.max(...pnls) : 0,
    topMarket: market.top,
    topMarketShare: market.share,
    topWallet: wallet.top,
    topWalletShare: wallet.share,
  };
}

export type Verdict = "SURVIVES" | "DECAYED" | "INDETERMINATE" | "INSUFFICIENT_DATA";

export interface VerdictRead {
  verdict: Verdict;
  halfBar: number;
  reason: string;
}

/**
 * The pre-registered rule in the header, executed. `refPerCopy` must be measured on the SAME
 * code path as `post` (never the card's literal), because a population that has drifted makes a
 * quoted reference incomparable with the live read.
 */
export function longshotSurvivalVerdict(refPerCopy: number, refN: number, post: Stats): VerdictRead {
  const halfBar = 0.5 * refPerCopy;
  if (post.n < MIN_LEGS) {
    return {
      verdict: "INSUFFICIENT_DATA",
      halfBar,
      reason: `${post.n} settled post-window copies < ${MIN_LEGS}; no verdict is readable on this population`,
    };
  }
  const exOk = post.exTopMean === null ? post.mean > 0 : post.exTopMean > 0;
  if (post.mean >= halfBar && exOk) {
    return {
      verdict: "SURVIVES",
      halfBar,
      reason: `per-copy $${post.mean.toFixed(2)} >= half-bar $${halfBar.toFixed(2)} (window $${refPerCopy.toFixed(2)} on n=${refN}) and ex-top-${EX_TOP} per-copy ${post.exTopMean === null ? "n/a" : `$${post.exTopMean.toFixed(2)}`} > 0`,
    };
  }
  if (post.mean <= 0 || (post.exTopMean !== null && post.exTopMean <= 0)) {
    return {
      verdict: "DECAYED",
      halfBar,
      reason: `per-copy $${post.mean.toFixed(2)} and ex-top-${EX_TOP} per-copy ${post.exTopMean === null ? "n/a" : `$${post.exTopMean.toFixed(2)}`} against half-bar $${halfBar.toFixed(2)} (window $${refPerCopy.toFixed(2)} on n=${refN})`,
    };
  }
  return {
    verdict: "INDETERMINATE",
    halfBar,
    reason: `per-copy $${post.mean.toFixed(2)} sits above zero but below half-bar $${halfBar.toFixed(2)}, or the edge is only in its winners`,
  };
}

/** One band's λ̂ row as stored in `data/premium-calibration.json`. */
export interface BandLambda {
  lo: number;
  hi: number;
  lambda: number;
  n: number;
}

export interface LambdaMove {
  band: string;
  from: number;
  to: number;
  delta: number;
  /** |λ̂| shrank = the implied edge/size factor moved TOWARD a coin flip. */
  absShrank: boolean;
  nFrom: number;
  nTo: number;
}

function bandKey(b: BandLambda): string {
  return `${b.lo.toFixed(2)}-${b.hi.toFixed(2)}`;
}

/**
 * Per-band λ̂ moves between two stored tables. Returns null when the two tables do not carry the
 * same band edges — a refit that re-cut the bands is not a delta and must not be printed as one.
 *
 * SIGN CONVENTION (recorded because it reads as an inversion otherwise): the consumer computes
 * q = Φ(Φ⁻¹(p) − λ̂), so a NEGATIVE λ̂ RAISES the fair probability and therefore the edge. λ̂ moving
 * toward zero means a SMALLER long-shot edge and a smaller Kelly size factor — which is exactly
 * the card's reading (1).
 */
export function lambdaMoves(from: BandLambda[], to: BandLambda[]): LambdaMove[] | null {
  const keyed = new Map<string, BandLambda>();
  for (const b of to) keyed.set(bandKey(b), b);
  const out: LambdaMove[] = [];
  for (const b of from) {
    const other = keyed.get(bandKey(b));
    if (!other) return null;
    out.push({
      band: bandKey(b),
      from: b.lambda,
      to: other.lambda,
      delta: other.lambda - b.lambda,
      absShrank: Math.abs(other.lambda) < Math.abs(b.lambda),
      nFrom: b.n,
      nTo: other.n,
    });
  }
  return out.length === from.length && from.length === to.length ? out : null;
}

export function usd(x: number | null): string {
  if (x === null || !Number.isFinite(x)) return "n/a";
  const s = Math.abs(x).toFixed(2);
  return `${x < 0 ? "-" : "+"}$${s}`;
}

export function pct(x: number | null): string {
  if (x === null || !Number.isFinite(x)) return "n/a";
  return `${(x * 100).toFixed(1)}%`;
}
