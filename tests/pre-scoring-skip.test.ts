/**
 * Pre-scoring skip journal rows must carry the rule-set era.
 *
 * THE DEFECT THIS CLOSES (measured 2026-12-04T02:0xZ): `scripts/score-trades.ts`
 * journaled its two early exits — the v52 sweep-dedupe ("coalesced into open
 * copy") and the v61 observe-only arm — WITHOUT `ruleSetVersion`, while the
 * scoring arm stamped it. Population: DecisionJournal skip rows, level = one row,
 * clock = row createdAt. Lifetime 343,077 skips of which 22,098 (6.44%) had no
 * era: 22,031 dedupe (since 2026-09-12) + 67 observe-only (2026-10-14). In the
 * tuning review's 24 h window (2026-12-02T13:00Z..12-03T13:00Z) it was 139 of 707
 * = 19.7%. Nothing decided moved — those rows never book a leg — but every
 * "which gate refuses most, by rule set" read was silently short.
 */
import { describe, it, expect } from "vitest";
import * as fs from "fs";
import * as path from "path";
import {
  preScoringSkipJournalData,
  usableRuleSetVersion,
  DEDUPE_SKIP_REASON,
  observeOnlySkipReason,
} from "../src/lib/pre-scoring-skip";

const base = {
  observedTradeId: "obs_1",
  walletAddress: "0xabc",
  marketId: "mkt-1",
  isDemo: false,
  ruleSetVersion: 74 as number | null | undefined,
  reason: DEDUPE_SKIP_REASON,
};

describe("usableRuleSetVersion", () => {
  it("accepts a positive integer version", () => {
    expect(usableRuleSetVersion(74)).toBe(74);
    expect(usableRuleSetVersion(1)).toBe(1);
  });

  it("refuses every non-version: null, undefined, 0, negatives, fractions, NaN, Infinity", () => {
    for (const bad of [null, undefined, 0, -1, 3.5, NaN, Infinity]) {
      expect(usableRuleSetVersion(bad as number)).toBeNull();
    }
  });
});

describe("preScoringSkipJournalData", () => {
  it("stamps the era the row was written under", () => {
    expect(preScoringSkipJournalData(base).ruleSetVersion).toBe(74);
  });

  it("writes a skip with zeroed scores and the reason in risksJson (histogram basis)", () => {
    const d = preScoringSkipJournalData(base);
    expect(d.decision).toBe("skip");
    expect(d.copyScore).toBe(0);
    expect(d.confidence).toBe(0);
    expect(d.reasonsJson).toBe("[]");
    expect(JSON.parse(d.risksJson)).toEqual([DEDUPE_SKIP_REASON]);
  });

  it("carries exactly the journal columns it claims and nothing that could size or decide", () => {
    expect(Object.keys(preScoringSkipJournalData(base)).sort()).toEqual(
      [
        "confidence",
        "copyScore",
        "decision",
        "isDemo",
        "marketId",
        "observedTradeId",
        "reasonsJson",
        "risksJson",
        "ruleSetVersion",
        "walletAddress",
      ].sort()
    );
  });

  it("stores a broken version as NULL rather than stamping it", () => {
    expect(preScoringSkipJournalData({ ...base, ruleSetVersion: 0 }).ruleSetVersion).toBeNull();
    expect(preScoringSkipJournalData({ ...base, ruleSetVersion: null }).ruleSetVersion).toBeNull();
  });

  it("never emits an empty reason — an unnamed skip must say so", () => {
    const d = preScoringSkipJournalData({ ...base, reason: "   " });
    expect(JSON.parse(d.risksJson)).toEqual(["unnamed pre-scoring skip"]);
  });

  it("the two pre-scoring classes stay distinguishable in the histogram", () => {
    expect(DEDUPE_SKIP_REASON).not.toBe(observeOnlySkipReason(25));
    expect(observeOnlySkipReason(25)).toContain("top-25");
    expect(observeOnlySkipReason(30)).not.toBe(observeOnlySkipReason(25));
  });

  it("pins the dedupe reason text (a reword would split the historical class)", () => {
    expect(DEDUPE_SKIP_REASON).toBe(
      "coalesced into open copy — same wallet/market/outcome already open (v52 option-A dedupe; v54 journaling)"
    );
  });
});

/**
 * Source guard: no arm of score-trades may journal a skip with an inline payload
 * again. Two things must hold, and both are checkable on a fixture, so the guard
 * itself is falsifiable rather than a restatement of the current file.
 */
function journalWriterDefects(source: string): string[] {
  const defects: string[] = [];
  const inline = [
    "coalesced into open copy — same wallet/market/outcome already open",
    "observation-only: wallet outside the current top-",
  ];
  for (const literal of inline) {
    if (source.includes(literal)) defects.push(`inline skip payload survived: ${literal.slice(0, 40)}…`);
  }
  const builders = (source.match(/preScoringSkipJournalData\(/g) ?? []).length;
  const writers = (source.match(/decisionJournal\.create\(/g) ?? []).length;
  if (builders !== 2) defects.push(`expected 2 pre-scoring builder calls, found ${builders}`);
  if (writers !== 3) defects.push(`expected 3 decisionJournal.create sites, found ${writers}`);
  if (builders + 1 !== writers) defects.push(`every decisionJournal.create except the scoring arm must route through the builder`);
  return defects;
}

describe("score-trades journal writer guard", () => {
  const file = path.join(__dirname, "..", "scripts", "score-trades.ts");
  const source = fs.readFileSync(file, "utf8");

  it("passes on the live file", () => {
    expect(journalWriterDefects(source)).toEqual([]);
  });

  it("FLAGS a reintroduced inline dedupe payload (negative control)", () => {
    const regressed = source.replace(
      "reason: DEDUPE_SKIP_REASON,",
      'reason: "coalesced into open copy — same wallet/market/outcome already open (v52 option-A dedupe; v54 journaling)",'
    );
    expect(journalWriterDefects(regressed).length).toBeGreaterThan(0);
  });

  it("FLAGS a dropped builder call (negative control)", () => {
    const regressed = source.replace(/preScoringSkipJournalData\(\{/, "skipJournalDataUnstamped({");
    expect(journalWriterDefects(regressed).some((d) => d.includes("builder calls"))).toBe(true);
  });
});
