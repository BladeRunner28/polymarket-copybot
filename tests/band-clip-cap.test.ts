/**
 * c200BandClipCaps — the band-scoped hard clip (card profit-band-clip-rebalance, re-priced
 * 2026-12-01). Boundaries matter more than the happy path here: this clamp sits inside the
 * dispatch loop, so a boundary that disagrees with `isInBandRange` would let one price slip a
 * $100 clip past a $10 cap, and a clamp that could RAISE a size would silently increase risk.
 */
import { describe, expect, it } from "vitest";
import { applyBandClipCaps, isInBandRange, parseBandClipCaps } from "../src/lib/band-size";
import { DEFAULT_RULES } from "../src/lib/rules";

describe("parseBandClipCaps", () => {
  it("parses a single entry", () => {
    expect(parseBandClipCaps("0.0-0.2:10")).toEqual([{ lo: 0, hi: 0.2, capUsd: 10 }]);
  });

  it("parses several entries and ignores whitespace", () => {
    expect(parseBandClipCaps(" 0.0-0.2:10 , 0.8-1.0:25 ")).toEqual([
      { lo: 0, hi: 0.2, capUsd: 10 },
      { lo: 0.8, hi: 1, capUsd: 25 },
    ]);
  });

  it("fails closed on empty, malformed, inverted, or non-positive input", () => {
    for (const spec of ["", "   ", "0.0-0.2", "0.0-0.2:", "0.0-0.2:abc", "0.0-0.2:0", "0.0-0.2:-5",
                        "0.2-0.0:10", "hat:10", null, undefined]) {
      expect(parseBandClipCaps(spec as never)).toEqual([]);
    }
  });
});

describe("applyBandClipCaps", () => {
  it("clamps a clip above the cap in the band", () => {
    expect(applyBandClipCaps(100, 0.12, "0.0-0.2:10")).toBe(10);
  });

  it("leaves a clip at or below the cap untouched (min-only, never lifts)", () => {
    expect(applyBandClipCaps(10, 0.12, "0.0-0.2:10")).toBe(10);
    expect(applyBandClipCaps(9.97, 0.12, "0.0-0.2:10")).toBe(9.97);
  });

  it("does not clamp outside the band", () => {
    expect(applyBandClipCaps(100, 0.2, "0.0-0.2:10")).toBe(100);   // hi is exclusive
    expect(applyBandClipCaps(100, 0.55, "0.0-0.2:10")).toBe(100);
    expect(applyBandClipCaps(100, 0.9, "0.0-0.2:10")).toBe(100);
  });

  it("agrees with isInBandRange on both boundaries (the two mechanisms cannot disagree)", () => {
    const spec = "0.2-0.4:15";
    for (const px of [0.199, 0.2, 0.399, 0.4]) {
      const clamped = applyBandClipCaps(100, px, spec) === 15;
      expect(clamped).toBe(isInBandRange(px, "0.2-0.4"));
    }
  });

  it("takes the tightest cap when ranges overlap, regardless of string order", () => {
    expect(applyBandClipCaps(100, 0.15, "0.0-0.2:10,0.1-0.5:5")).toBe(5);
    expect(applyBandClipCaps(100, 0.15, "0.1-0.5:5,0.0-0.2:10")).toBe(5);
  });

  it("is a no-op with the shipped default and on degenerate sizes", () => {
    expect(DEFAULT_RULES.c200BandClipCaps).toBe("");
    expect(applyBandClipCaps(100, 0.12, DEFAULT_RULES.c200BandClipCaps)).toBe(100);
    expect(applyBandClipCaps(0, 0.12, "0.0-0.2:10")).toBe(0);
    expect(applyBandClipCaps(100, Number.NaN, "0.0-0.2:10")).toBe(100);
  });
});
