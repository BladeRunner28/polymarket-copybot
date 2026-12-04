/**
 * Pre-scoring skip journal rows — the one writer for the two arms that refuse a
 * fill BEFORE the scorer runs, so they can never again omit the rule-set era.
 *
 * WHY THIS EXISTS (Lane B, measured 2026-12-03 20:00)
 * ---------------------------------------------------
 * `scripts/score-trades.ts` writes `DecisionJournal` from three places. The
 * scoring arm stamps `ruleSetVersion: version`; the two EARLY exits — the v52
 * sweep-dedupe ("coalesced into open copy") and the v61 observe-only
 * ("wallet outside the current top-N") — did not, so those rows carry
 * `ruleSetVersion = NULL` and cannot be attributed to a rule set by any read.
 *
 * MEASURED BEFORE THE FIX (data basis: prisma/dev.db, level = one DecisionJournal
 * row, clock = row `createdAt`, read 2026-12-04T02:0xZ):
 *   - lifetime: 343,077 skip rows, of which 22,098 (6.44%) carry no era —
 *     22,031 `coalesced into open copy` (2026-09-12T16:56Z .. 2026-12-04T00:47Z)
 *     and 67 `observation-only: wallet outside the current top-25` (all inside one
 *     22-minute window on 2026-10-14).
 *   - the 24 h window the tuning review quotes (2026-12-02T13:00Z .. 12-03T13:00Z):
 *     139 of 707 skip rows (19.7%) unattributable; the review's own line
 *     "every one is a coalesced row" holds for that window but NOT for the
 *     lifetime population, where 67 observe-only rows also appear.
 *   - the cost is instrument-only: dedupe rows never book a PaperTrade, so no
 *     training/ROI population moves. What breaks is the SKIP HISTOGRAM ("which
 *     gate refuses most, by rule set") and every era split that reads
 *     `DecisionJournal.ruleSetVersion` (e.g. src/lib/shadow-read.ts (d) prints
 *     UNVERIFIABLE for a population that is unversioned).
 *
 * LANE: B. This is provenance on a row that was already written; no rule, size,
 * gate or threshold is touched and nothing decided changes — the row is still a
 * `skip` with the same reason and the same zeroed scores.
 *
 * NOT DONE ON PURPOSE: the 22,098 historical rows are NOT backfilled. The era a
 * row was scored under is not stored anywhere else, and inventing it from
 * `createdAt` would be exactly the "a printed number whose basis lies" defect
 * this module closes. The read-side must keep calling them unattributed.
 */

/** v52 option-A sweep-dedupe: the fill belongs to an already-open copy. */
export const DEDUPE_SKIP_REASON =
  "coalesced into open copy — same wallet/market/outcome already open (v52 option-A dedupe; v54 journaling)";

/** v61 observation/copy split: the wallet is outside the current tracked copy set. */
export function observeOnlySkipReason(maxTracked: number): string {
  return `observation-only: wallet outside the current top-${maxTracked} copy set (v61 observation/copy split)`;
}

export type PreScoringSkipArgs = {
  observedTradeId: string;
  walletAddress: string;
  marketId: string;
  isDemo: boolean;
  /** The active rule-set version this run scored under (`getActiveRules().version`). */
  ruleSetVersion: number | null | undefined;
  /** One of the two reasons above — kept as an argument so a new arm must name itself. */
  reason: string;
};

export type PreScoringSkipJournalData = {
  observedTradeId: string;
  walletAddress: string;
  marketId: string;
  decision: "skip";
  copyScore: number;
  confidence: number;
  reasonsJson: string;
  risksJson: string;
  ruleSetVersion: number | null;
  isDemo: boolean;
};

/**
 * Is this a usable rule-set version? A version is a positive integer by
 * construction (`RuleSet.version`), so 0, -1, 3.5 and NaN are not "unknown",
 * they are broken — and a broken value must be stored as NULL, never stamped.
 */
export function usableRuleSetVersion(v: number | null | undefined): number | null {
  return typeof v === "number" && Number.isInteger(v) && v > 0 ? v : null;
}

/**
 * The full `prisma.decisionJournal.create({ data })` payload for a pre-scoring
 * skip. Scores are 0 ON PURPOSE (nothing was scored), `reasonsJson` is "[]"
 * (the reason lives in `risksJson`, where the skip histogram reads it), and
 * `ruleSetVersion` is the era the row was written under.
 */
export function preScoringSkipJournalData(a: PreScoringSkipArgs): PreScoringSkipJournalData {
  const reason = typeof a.reason === "string" && a.reason.trim() ? a.reason.trim() : "unnamed pre-scoring skip";
  return {
    observedTradeId: a.observedTradeId,
    walletAddress: a.walletAddress,
    marketId: a.marketId,
    decision: "skip",
    copyScore: 0,
    confidence: 0,
    reasonsJson: "[]",
    risksJson: JSON.stringify([reason]),
    ruleSetVersion: usableRuleSetVersion(a.ruleSetVersion),
    isDemo: a.isDemo,
  };
}
