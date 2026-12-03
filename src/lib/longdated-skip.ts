/**
 * C-200 long-dated skip — the predicate behind `c200MaxTimeToResolutionHours`.
 *
 * APPROVED (2026-12-03, operator, via the approvals inbox in reply to the C-200 trend read;
 * evidence drafts/profit-recs-20261202.md §S4/S5). A C-200 entry whose hours-to-resolution at entry
 * is at or above the threshold is SKIPPED, journaled, and recorded as a leg block.
 *
 * WHY A SKIP AND NOT A CLIP: a leg that cannot resolve inside the hold is priced by the spread
 * rather than by the event it is a bet on. Measured live era, filled legs only:
 *   ttr >= 168h -> 22 legs / $1,322 / -$285.22 = -21.6%
 *   ttr >=  72h -> +17.9%
 * The sign flips AT 168h, and 168 is `staleExitHardHours` — a structural horizon, not a fitted
 * parameter. 8 of 23 resolved against 90.4% below the boundary, and the realised result (-$221.45)
 * matches mark-to-today (-$221.46), so no early-exit artefact is doing the work.
 *
 * FIELD 0 = OFF. Nothing is skipped until the operator runs scripts/apply-c200-exposure-cut.ts.
 *
 * SCOPE IS THE C-200 LANE ONLY. The caller gates on `botId === "BANKROLL_200"`, so STANDARD and the
 * short-TTR lane are untouched by construction.
 *
 * UNKNOWN TENOR NEVER BLOCKS. If the market carries no resolvable end date, `ttrHours` is undefined
 * and this returns `skip: false` — refusing a copy because the tenor could not be read would turn a
 * missing input into a silent admission filter, which is the exact defect class the census gates
 * exist to catch. The caller journals that case instead.
 */

export interface LongDatedVerdict {
  /** True when the rule is armed AND the tenor is known. */
  inCohort: boolean;
  /** True when the leg must be skipped. Always false when the rule is off. */
  skip: boolean;
  /** Human-readable basis, journaled verbatim. */
  reason: string;
}

/**
 * @param ttrHours hours-to-resolution at entry. `undefined`/`null` = unknown, never skipped.
 * @param maxHours the configured threshold; `<= 0` disables the rule.
 */
export function classifyLongDated(opts: {
  ttrHours?: number | null;
  maxHours: number;
}): LongDatedVerdict {
  const { ttrHours, maxHours } = opts;

  if (!(maxHours > 0)) {
    return { inCohort: false, skip: false, reason: "long-dated skip is OFF (maxHours <= 0)" };
  }
  if (typeof ttrHours !== "number" || !Number.isFinite(ttrHours)) {
    // Unknown tenor: report it, do not act on it.
    return {
      inCohort: false,
      skip: false,
      reason: `tenor UNKNOWN (ttr=${String(ttrHours)}) — not skipped, threshold ${maxHours}h`,
    };
  }
  if (ttrHours >= maxHours) {
    return {
      inCohort: true,
      skip: true,
      reason: `long-dated skip (ttr ${ttrHours.toFixed(1)}h >= ${maxHours}h)`,
    };
  }
  return {
    inCohort: true,
    skip: false,
    reason: `tenor ok (ttr ${ttrHours.toFixed(1)}h < ${maxHours}h)`,
  };
}
