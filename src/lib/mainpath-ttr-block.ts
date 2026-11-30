/**
 * LANE A SCAFFOLD — main-path short-tenor clip block (card `profit-mainpath-short-tenor-block`,
 * approvals `apr-profit-mainpath-short-tenor-block`).
 *
 * APPROVED INTENT (2026-11-29, drafts/profit-mainpath-short-tenor-block-20261129.md): stop
 * dispatching a C-200 Kelly-path copy when its FINAL booked clip is >= $60 and the market
 * resolves inside 24h. The class is the book's only measured leak that clears its own
 * confidence interval: measured fill-aware 2026-11-30, 37 legs / $3,700 / -$953.06 (-25.8%)
 * over 33 days, and 14 legs / $1,400 / -$600.00 (-42.9%) over the last 14. Everything else in
 * the book earned +5.9% (33d) / +8.3% (14d) on the same clock.
 *
 * WHY A SKIP AND NOT A CAP: the cap curve is monotone to the block (scripts/profit-mainpath-
 * block-read.py §S6) — a cap at $10 still spends the same leg slots and still loses. The class
 * is a variance stop, NOT a measured negative edge: 0 wins in 12 carried cheap legs has
 * P=0.19 under fair pricing (same instrument §S9), so the honest claim is dollars of drawdown
 * removed, not dollars of expectancy added.
 *
 * WHY THIS FILE EXISTS AS CODE AND NOT AS A PROPOSAL: the field has been approved since
 * 2026-11-29 and scripts/apply-mainpath-short-ttr-block.ts refuses to write it because no
 * module reads it (src/lib/rule-field-guard.ts counts reader files). A default of 0 keeps this
 * module a no-op: nothing is blocked, no decision changes, until the operator runs the apply.
 *
 * SCOPE IS THE SIZER BRANCH, NEVER THE PRICE. The caller passes `kellySized`, which is set only
 * on the C-200 main path (scripts/score-trades.ts:921 excludes lane=short_ttr, and STANDARD
 * never sets it). STANDARD and the $10 short-TTR channel are untouched by construction.
 *
 * SHADOW: when the field is 0 the caller journals what the rule WOULD have blocked to
 * data/mainpath-ttr-block-shadow.jsonl, so the approval stays falsifiable forward instead of
 * being unfalsifiable the moment it ships (the proposal's own objection, §7).
 */

import { appendFileSync } from "node:fs";
import { join } from "node:path";

/**
 * The block's tenor test is the card's: resolves inside 24h, upper bound EXCLUSIVE.
 *
 * The measured cohort starts at 2h, but only because `minTimeToResolutionHours` = 2 in the
 * live RuleSet — a main-path leg below 2h is unreachable at admission, not exempt from the
 * rule. The predicate therefore carries the upper bound only: if the admission floor ever
 * moves, the block still covers the class it was approved for instead of leaving a hole
 * nobody measured. TENOR_MIN_HOURS is kept to DOCUMENT where the evidence starts.
 */
export const TENOR_MIN_HOURS = 2;
export const TENOR_MAX_HOURS = 24;

export type MainPathShortTtrInput = {
  /** FINAL booked clip in dollars, after the Kelly rail, the ET hour haircut and the band factor. */
  clipUsd: number | null | undefined;
  /** Hours to resolution at entry (MarketSnapshot maturity, as passed to the scorer). */
  ttrHours: number | null | undefined;
  /** RuleSet field. 0 = disabled (the approved default). */
  skipClipUsd: number;
};

export type MainPathShortTtrVerdict = {
  /** True only when the rule is enabled AND the leg is in the measured cohort. */
  skip: boolean;
  /** True when the leg is in the cohort regardless of whether the rule is enabled (shadow). */
  inCohort: boolean;
  reason: string;
};

/**
 * Pure predicate. A malformed/zero field or a missing tenor is a NO-OP — the caller must never
 * block on missing data, because `ttrHours` is undefined for a market with no fresh snapshot
 * and blocking those would be a different (unmeasured) rule.
 */
export function classifyMainPathShortTtr(input: MainPathShortTtrInput): MainPathShortTtrVerdict {
  const { clipUsd, ttrHours, skipClipUsd } = input;
  const enabled = Number.isFinite(skipClipUsd) && skipClipUsd > 0;
  if (ttrHours === null || ttrHours === undefined || !Number.isFinite(ttrHours)) {
    return { skip: false, inCohort: false, reason: "no tenor — not in scope" };
  }
  if (clipUsd === null || clipUsd === undefined || !Number.isFinite(clipUsd)) {
    return { skip: false, inCohort: false, reason: "no clip — not in scope" };
  }
  const inTenor = ttrHours >= 0 && ttrHours < TENOR_MAX_HOURS;
  if (!inTenor) {
    return { skip: false, inCohort: false, reason: `ttr ${ttrHours.toFixed(2)}h outside <24h` };
  }
  // Disabled: the shadow classifies against the APPROVED value, so a ruleset with the field
  // at 0 still measures the cohort the rule would act on.
  const threshold = enabled ? skipClipUsd : DEFAULT_SHADOW_CLIP;
  if (clipUsd < threshold) {
    return { skip: false, inCohort: false, reason: `clip $${clipUsd.toFixed(2)} below $${threshold}` };
  }
  if (!enabled) {
    // Shadow only: the field is 0, so nothing is blocked but the candidate is journaled.
    return { skip: false, inCohort: true, reason: "would block (field disabled — shadow only)" };
  }
  return {
    skip: true,
    inCohort: true,
    reason: `main-path short-tenor block: clip $${clipUsd.toFixed(2)} >= $${skipClipUsd} and ttr ${ttrHours.toFixed(2)}h < 24h`,
  };
}

/** The approved value, used for shadow classification while the field is disabled. */
export const DEFAULT_SHADOW_CLIP = 60;

/** One JSONL row per cohort candidate the shadow sees. Machine-readable, append-only. */
export function shadowRecord(input: {
  marketId: string;
  wallet: string;
  clipUsd: number;
  ttrHours: number;
  entryPrice: number;
  enabled: boolean;
  wouldSkip: boolean;
  at?: string;
}): Record<string, unknown> {
  return {
    at: input.at ?? new Date().toISOString(),
    marketId: input.marketId,
    wallet: input.wallet,
    clipUsd: Math.round(input.clipUsd * 100) / 100,
    ttrHours: Math.round(input.ttrHours * 100) / 100,
    entryPrice: input.entryPrice,
    enabled: input.enabled,
    wouldSkip: input.wouldSkip,
    source: "mainpath-ttr-block-shadow",
  };
}

/**
 * Append one shadow row. Write-only instrumentation: nothing reads this file except the
 * review that decides whether the approval still holds. A write failure must never break the
 * scoring cycle, so it is swallowed and logged — losing a shadow row is cheaper than losing
 * the cycle.
 */
export function appendMainPathShortTtrShadow(row: Record<string, unknown>): void {
  try {
    appendFileSync(SHADOW_FILE, JSON.stringify(row) + "\n");
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e);
    // eslint-disable-next-line no-console
    console.warn(`[mainpath-ttr-shadow] append failed: ${msg}`);
  }
}

export const SHADOW_FILE = join(__dirname, "..", "..", "data", "mainpath-ttr-block-shadow.jsonl");
