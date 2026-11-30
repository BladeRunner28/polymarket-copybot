/**
 * mainPathShortTtrSkipClipUsd — the skip approved 2026-11-29 (card
 * `profit-mainpath-short-tenor-block`). Boundary arms are the point of this file: the rule
 * fires on a FINAL booked clip at a tenor boundary, so an off-by-one at 24.00h or $59.99
 * either leaks the whole class or blocks a leg the measurement never covered.
 */

import { describe, it, expect } from "vitest";
import {
  classifyMainPathShortTtr,
  shadowRecord,
  TENOR_MAX_HOURS,
  TENOR_MIN_HOURS,
  DEFAULT_SHADOW_CLIP,
} from "../src/lib/mainpath-ttr-block";
import { DEFAULT_RULES } from "../src/lib/rules";

const ON = 60;

describe("classifyMainPathShortTtr — enabled", () => {
  it("blocks the measured cohort", () => {
    const v = classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 6, skipClipUsd: ON });
    expect(v.skip).toBe(true);
    expect(v.inCohort).toBe(true);
  });

  it("clip boundary is INCLUSIVE at the threshold", () => {
    expect(classifyMainPathShortTtr({ clipUsd: 60, ttrHours: 6, skipClipUsd: ON }).skip).toBe(true);
    expect(classifyMainPathShortTtr({ clipUsd: 59.99, ttrHours: 6, skipClipUsd: ON }).skip).toBe(false);
  });

  it("tenor upper bound is EXCLUSIVE at 24.00h; below the admission floor is still in scope", () => {
    expect(TENOR_MAX_HOURS).toBe(24);
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 23.99, skipClipUsd: ON }).skip).toBe(true);
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 24.0, skipClipUsd: ON }).skip).toBe(false);
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 24.01, skipClipUsd: ON }).skip).toBe(false);
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 2.0, skipClipUsd: ON }).skip).toBe(true);
    // the measured cohort starts at 2h only because minTimeToResolutionHours=2; the card's
    // rule is "<24h", so a shorter leg is blocked rather than left in an unmeasured hole
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 1.999, skipClipUsd: ON }).skip).toBe(true);
    expect(TENOR_MIN_HOURS).toBe(2);
  });

  it("never blocks on missing data", () => {
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: undefined, skipClipUsd: ON }).skip).toBe(false);
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: null, skipClipUsd: ON }).skip).toBe(false);
    expect(classifyMainPathShortTtr({ clipUsd: 100, ttrHours: Number.NaN, skipClipUsd: ON }).skip).toBe(false);
    expect(classifyMainPathShortTtr({ clipUsd: null, ttrHours: 6, skipClipUsd: ON }).skip).toBe(false);
    expect(classifyMainPathShortTtr({ clipUsd: undefined, ttrHours: 6, skipClipUsd: ON }).skip).toBe(false);
    expect(classifyMainPathShortTtr({ clipUsd: Number.NaN, ttrHours: 6, skipClipUsd: ON }).skip).toBe(false);
  });
});

describe("classifyMainPathShortTtr — disabled (the shipped default)", () => {
  it("never skips when the field is 0, empty or malformed", () => {
    for (const f of [0, -1, Number.NaN]) {
      const v = classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 6, skipClipUsd: f });
      expect(v.skip).toBe(false);
    }
  });

  it("still recognises the cohort so the shadow can journal it", () => {
    const v = classifyMainPathShortTtr({ clipUsd: 100, ttrHours: 6, skipClipUsd: 0 });
    expect(v.skip).toBe(false);
    expect(v.inCohort).toBe(true);
    expect(v.reason).toMatch(/shadow only/);
  });

  it("does not journal a leg below the approved shadow threshold", () => {
    const v = classifyMainPathShortTtr({ clipUsd: DEFAULT_SHADOW_CLIP - 1, ttrHours: 6, skipClipUsd: 0 });
    expect(v.inCohort).toBe(false);
  });
});

describe("DEFAULT_RULES", () => {
  it("ships the field at 0 — byte-identical to v73 until the operator applies", () => {
    expect(DEFAULT_RULES.mainPathShortTtrSkipClipUsd).toBe(0);
  });
});

describe("shadowRecord", () => {
  it("rounds money and tenor and never carries a PnL claim", () => {
    const r = shadowRecord({
      marketId: "m1",
      wallet: "0xabc",
      clipUsd: 100.005,
      ttrHours: 5.678,
      entryPrice: 0.12,
      enabled: false,
      wouldSkip: false,
      at: "2026-11-30T00:00:00.000Z",
    });
    expect(r.clipUsd).toBe(100.01);
    expect(r.ttrHours).toBe(5.68);
    expect(r).not.toHaveProperty("pnl");
    expect(r.source).toBe("mainpath-ttr-block-shadow");
  });
});
