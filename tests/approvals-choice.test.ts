/**
 * Tests for pick-shaped approvals (card `approval-pick-cannot-be-answered`, 2026-12-06, Lane B).
 *
 * The arms that matter are the ones that would have caught the defect: an item that offers two
 * options and was approved with no recorded choice must NOT read as decided. The two fixtures in
 * `LIVE_20261206` are the real store rows, copied field-for-field from data/approvals.json.
 */

import { describe, it, expect } from "vitest";
import {
  approveGuard,
  choiceLabel,
  choiceVerdict,
  isPick,
  normalizeOptions,
} from "../src/lib/approvals-choice";

const LIVE_20261206 = {
  repoGrowth: {
    id: "apr-repo-growth-budget-vs-irreducible-tape",
    status: "approved",
    decidedAt: "2026-11-29T19:22:35.657Z",
    decidedVia: "approvals-inbox",
    title: "LANE A DECISION — the 40 MB/day growth budget is unreachable without touching the Kalshi tape",
    // The options the ask states in prose; recorded here because recommend.py/intake can now carry them.
    options: [
      { key: "a1", label: "raise the budget to the measured rate (62 MB/day) and the ceiling to 16,384 MiB" },
      { key: "a2", label: "cut the kalshi-1c-queue cadence (19.3 MB/day)" },
      { key: "a3", label: "leave it and accept the nightly breach" },
    ],
    choice: null,
  },
  kalshiTapes: {
    id: "apr-rec-3484cc78bf32",
    status: "approved",
    decidedAt: "2026-12-03T15:34:06.198Z",
    decidedVia: "approvals-inbox",
    title: "PICK (a) or (b) — .git is 679 MB over AND the size guard now excludes a live tape",
    options: [
      "a|untrack and rotate the kalshi tapes by class",
      "b|accept the overage and the exclusion list as the intended archive",
    ],
    choice: null,
  },
};

describe("normalizeOptions", () => {
  it("accepts bare strings, key|label strings and objects, in order", () => {
    expect(normalizeOptions(["a", "b"])).toEqual([
      { key: "a", label: "a" },
      { key: "b", label: "b" },
    ]);
    expect(normalizeOptions(["a|do the thing"])).toEqual([{ key: "a", label: "do the thing" }]);
    expect(normalizeOptions([{ key: "a", label: "A" }])).toEqual([{ key: "a", label: "A" }]);
    expect(normalizeOptions(["a|x", "b|y", "a|dup"])).toHaveLength(2);
  });

  it("drops garbage rather than guessing an option", () => {
    expect(normalizeOptions(undefined)).toEqual([]);
    expect(normalizeOptions("a|b")).toEqual([]);
    expect(normalizeOptions([null, 3, "", "  "])).toEqual([]);
  });
});

describe("the measured defect: approved with no chosen option", () => {
  it("the two live 2026-12-06 store rows read pick-missing, not decided", () => {
    expect(choiceVerdict(LIVE_20261206.repoGrowth).kind).toBe("pick-missing");
    expect(choiceVerdict(LIVE_20261206.kalshiTapes).kind).toBe("pick-missing");
    // …and neither can print as an answered pick.
    expect(choiceLabel(LIVE_20261206.repoGrowth)).toBeNull();
    expect(choiceLabel(LIVE_20261206.kalshiTapes)).toBeNull();
  });

  it("the same rows become pick-decided once a choice is recorded", () => {
    const v = choiceVerdict({ ...LIVE_20261206.kalshiTapes, choice: "b" });
    expect(v.kind).toBe("pick-decided");
    expect(choiceLabel({ ...LIVE_20261206.kalshiTapes, choice: "b" })).toBe(
      "b — accept the overage and the exclusion list as the intended archive"
    );
  });

  it("a pending pick is open, not missing — nothing is wrong until it is approved", () => {
    expect(choiceVerdict({ ...LIVE_20261206.kalshiTapes, status: "pending" }).kind).toBe("pick-open");
    expect(choiceVerdict({ ...LIVE_20261206.kalshiTapes, status: "declined" }).kind).toBe("not-a-pick");
  });

  it("a recorded choice that is not among the options is invalid, never decoded as an answer", () => {
    const v = choiceVerdict({ ...LIVE_20261206.kalshiTapes, choice: "c" });
    expect(v.kind).toBe("pick-invalid");
    expect(choiceLabel({ ...LIVE_20261206.kalshiTapes, choice: "c" })).toBeNull();
  });

  it("one option is a proposal, not a pick — the guard must not invent a second one", () => {
    expect(isPick({ options: ["a|only"] })).toBe(false);
    expect(choiceVerdict({ status: "approved", options: ["a|only"], choice: null }).kind).toBe("not-a-pick");
  });

  it("an item with no options at all is untouched (every existing store item)", () => {
    expect(choiceVerdict({ status: "approved" }).kind).toBe("not-a-pick");
    expect(approveGuard({ status: "pending" }, null)).toEqual({ ok: true, choice: null });
  });
});

describe("approveGuard — the rule the decide route applies", () => {
  it("REFUSES to approve a pick with no choice, and says which keys it accepts", () => {
    const g = approveGuard({ ...LIVE_20261206.kalshiTapes, status: "pending" }, null);
    expect(g.ok).toBe(false);
    if (g.ok) throw new Error("unreachable");
    expect(g.error).toContain("PICK REQUIRED");
    expect(g.error).toContain("a, b");
  });

  it("REFUSES an unknown choice", () => {
    const g = approveGuard({ ...LIVE_20261206.kalshiTapes, status: "pending" }, "z");
    expect(g.ok).toBe(false);
    if (g.ok) throw new Error("unreachable");
    expect(g.error).toContain('UNKNOWN OPTION "z"');
  });

  it("ACCEPTS a declared choice and records the key, not the label", () => {
    expect(approveGuard({ ...LIVE_20261206.kalshiTapes, status: "pending" }, "b")).toEqual({
      ok: true,
      choice: "b",
    });
    // A label is not a key: "accept the overage…" must not silently match.
    expect(approveGuard({ ...LIVE_20261206.kalshiTapes, status: "pending" }, "b|accept the overage and the exclusion list as the intended archive").ok).toBe(false);
  });

  it("is whitespace- and empty-tolerant, but not guess-tolerant", () => {
    expect(approveGuard({ ...LIVE_20261206.kalshiTapes, status: "pending" }, "  ").ok).toBe(false);
    expect(approveGuard({ ...LIVE_20261206.repoGrowth, status: "pending" }, " a1 ")).toEqual({ ok: true, choice: "a1" });
  });
});
