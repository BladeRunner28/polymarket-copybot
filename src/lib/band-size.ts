/**
 * Band-scoped size factor (2026-09-20 C-200 daily report change 1, user-approved).
 *
 * APPROVED INTENT: halve the size of new C-200 copies entering the 0.60–0.80 band —
 * the one significant NEGATIVE band (excess −0.0995, z=−3.96 on N=382) that produced
 * essentially nothing (+$2.66 over 30d on $1,015 of flow) while absorbing a third of
 * the day's new positions.
 *
 * WHY THIS IS NOT THE PREMIUM OVERLAY FLAG. The rec named `premiumOverlayEnabled
 * 0 → 1`, but that overlay resizes only copies with `!kellySized && lane !==
 * "short_ttr"` — and every 0.60–0.80 copy in the book is a short-TTR LANE copy
 * (84 of the last 87 opens booked at exactly $4.99 = the fixed lane size × the 0.5
 * band map; zero Kelly admits, because Kelly refuses λ̂>0 bands). Flipping the flag
 * is therefore a provable NO-OP for the band the change targets, and it would
 * instead resize non-lane/non-Kelly copies in OTHER bands. It is also inexpressible
 * as "scoped to 0.60–0.80": the overlay is band-driven by construction and would
 * BOOST the <0.20 band by 1.39× (λ̂=−0.789), the exact tail-variance increase the
 * same report argues against ("prefer count over size there").
 *
 * So the delta is implemented where it can actually bind: one band-scoped factor on
 * the FINAL size, whatever lane booked it. Pure and unit-tested; the caller owns the
 * ruleset values.
 */

/** Parse a "lo-hi" range (e.g. "0.6-0.8"). Empty/invalid → null (disabled). */
export function parseBandRange(range: string): { lo: number; hi: number } | null {
  if (!range) return null;
  const m = range.trim().match(/^(\d*\.?\d+)\s*-\s*(\d*\.?\d+)$/);
  if (!m) return null;
  const lo = Number(m[1]);
  const hi = Number(m[2]);
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || hi <= lo) return null;
  return { lo, hi };
}

/**
 * Apply the factor when the entry price is inside the range. 0/empty factor or an
 * unparseable range = no change (legacy semantics), so a rule revert is one field.
 */
export function applyBandSizeFactor(sizeUsd: number, price: number, factor: number, range: string): number {
  if (!(factor > 0) || factor === 1) return sizeUsd;
  const parsed = parseBandRange(range);
  if (!parsed) return sizeUsd;
  if (price < parsed.lo || price >= parsed.hi) return sizeUsd;
  return sizeUsd * factor;
}

/**
 * v62 (2026-10-11 C-200 daily report change 2, user-approved): is this entry price inside
 * a band we HARD-SKIP?
 *
 * Why a skip and not a smaller factor: the 0.40–0.60 band is all-time −7.4% ROI over 1,048
 * legs, and the size levers there are exhausted — `c200DeadZoneBandFactor` is already 0.125
 * and `clampPaperSize` floors a size at $0.25–$1.25, so a factor of 0 would not remove the
 * leg, it would book a token clip that still consumes `maxCopiesPerCycle`,
 * `maxCopiesPerWalletPerDay` and `maxOpenPositions` — the levers the +EV bands need.
 *
 * Semantics are the SAME as `applyBandSizeFactor` (lo inclusive, hi exclusive) so the two
 * band mechanisms cannot disagree about which side of a boundary a price sits on. Empty,
 * malformed or inverted range → false (disabled), so a revert is one field.
 */
export function isInBandRange(price: number, range: string): boolean {
  const parsed = parseBandRange(range);
  if (!parsed) return false;
  if (!Number.isFinite(price)) return false;
  return price >= parsed.lo && price < parsed.hi;
}

/**
 * `c200BandClipCaps` — BAND-SCOPED HARD CLIP, the reader for the rule approved on 2026-11-11
 * (card `profit-band-clip-rebalance`; draft `drafts/profit-band-clip-rebalance-20261112.md`,
 * re-priced in `drafts/profit-recs-20261201.md` §R1). Without this reader the field could not be
 * applied at all: `apply-v73-c200-cheap-band-clip.ts` refuses to write a field that `DEFAULT_RULES`
 * does not carry, so an operator "yes" had no executable form for 20 days (v74 fixed the same
 * defect class for `mainPathShortTtrSkipClipUsd` on 2026-11-30).
 *
 * SPEC: comma-separated `lo-hi:capUsd` entries, e.g. `"0.0-0.2:10"` or `"0.0-0.2:10,0.8-1.0:25"`.
 *   - band edges are the SAME as every other band mechanism in this file (lo inclusive, hi
 *     exclusive) so the two cannot disagree about a boundary price;
 *   - the cap is a MINIMUM-only clamp: a size at or below the cap is untouched, so this can never
 *     LIFT a clip — that is what keeps it a risk rail rather than a silent size increase;
 *   - empty / malformed / non-positive entry => that entry is skipped (disabled), so a revert is
 *     one rule field and a typo can only ever fail closed;
 *   - the tightest matching entry wins when ranges overlap (min of caps), so ordering in the
 *     string cannot change the result.
 *
 * NOT a factor: `c200BandSizeFactor` multiplies, this clamps. They compose (factor first, then
 * cap) and the call site orders them that way.
 */
export interface BandClipCap {
  lo: number;
  hi: number;
  capUsd: number;
}

export function parseBandClipCaps(spec: string | null | undefined): BandClipCap[] {
  if (!spec || typeof spec !== "string") return [];
  const out: BandClipCap[] = [];
  for (const raw of spec.split(",")) {
    const part = raw.trim();
    if (!part) continue;
    const idx = part.lastIndexOf(":");
    if (idx <= 0) continue;
    const range = parseBandRange(part.slice(0, idx));
    if (!range) continue;
    const capUsd = Number(part.slice(idx + 1));
    if (!Number.isFinite(capUsd) || capUsd <= 0) continue;
    out.push({ lo: range.lo, hi: range.hi, capUsd });
  }
  return out;
}

/** Clamp `sizeUsd` to the tightest cap whose band contains `price`. No match / empty spec = unchanged. */
export function applyBandClipCaps(sizeUsd: number, price: number, spec: string | null | undefined): number {
  if (!Number.isFinite(sizeUsd) || sizeUsd <= 0) return sizeUsd;
  if (!Number.isFinite(price)) return sizeUsd;
  let cap: number | null = null;
  for (const c of parseBandClipCaps(spec)) {
    if (price < c.lo || price >= c.hi) continue;
    cap = cap === null ? c.capUsd : Math.min(cap, c.capUsd);
  }
  if (cap === null) return sizeUsd;
  return Math.min(sizeUsd, cap);
}
