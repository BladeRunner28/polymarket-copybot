/**
 * /roadmap date rendering (2026-12-09).
 *
 * The board returned HTTP 500 from the day one card's `dates` became an object: React refuses an
 * object as a child. These arms pin that a label is always a string or null, and that the two
 * shapes carry their meaning through.
 */
import { describe, it, expect } from "vitest";
import { roadmapDateLabel } from "../src/lib/roadmap-dates";

describe("roadmap date label", () => {
  it("the shape that crashed the board renders as a string", () => {
    const label = roadmapDateLabel({ created: "2026-12-02", done: "2026-12-02" });
    expect(typeof label).toBe("string");
    expect(label).toBe("created 2026-12-02");
  });

  it("an object with two distinct dates names both", () => {
    expect(roadmapDateLabel({ created: "2026-12-02", done: "2026-12-05" })).toBe("created 2026-12-02 · done 2026-12-05");
  });

  it("the 300 string cards pass through verbatim", () => {
    expect(roadmapDateLabel("Carded 2026-11-29 · awaiting a pick")).toBe("Carded 2026-11-29 · awaiting a pick");
  });

  it("null / undefined / empty never become the string 'undefined'", () => {
    expect(roadmapDateLabel(undefined)).toBeNull();
    expect(roadmapDateLabel(null)).toBeNull();
    expect(roadmapDateLabel("")).toBeNull();
    expect(roadmapDateLabel({})).toBeNull();
  });
});
