/**
 * WHICH INBOX ROWS A DECISION MUST REACH — card recommend-list-inbox-store-divergence (Lane B).
 *
 * Measured 2026-12-11 before the fix: `recommend.py --list --state pending` printed
 * `fill-aware-model-inputs` as PENDING while `data/approvals.json` carried the same ask as
 * apr-fill-aware-model-inputs, approved 2026-12-09T15:24:07.349Z. The ask had been raised twice —
 * once by the roadmap card, once through recommend.py with `--rec-id` = the card id, which is what
 * the intake's matcher requires — and the write-back path only understood `origin: inbox`, so the
 * page's decision never reached the inbox row.
 *
 * The derivation is worth its own arms because getting it WRONG is invisible: the store would still
 * say approved and the only symptom is a listing that lies.
 */
import { describe, it, expect } from "vitest";
import { inboxRowIds, inboxRowIdFromStoreId } from "../src/lib/approvals-inbox-link";

describe("inboxRowIds", () => {
  it("an origin-inbox item writes back to its source row", () => {
    expect(inboxRowIds({ id: "rec-abc123def456", origin: "inbox", refId: "rec-abc123def456" }))
      .toEqual(["rec-abc123def456"]);
  });

  it("an origin-inbox item with no refId falls back to the store id minus the apr- prefix", () => {
    expect(inboxRowIds({ id: "apr-card-1", origin: "inbox" })).toEqual(["card-1"]);
  });

  it("a LINKED roadmap item writes back through inboxId, whatever its origin says", () => {
    // This is the live shape: the store item came from the roadmap card, so origin is undefined and
    // approving it must still create the board task — but the inbox row it shares an ask with must
    // hear about the decision too.
    expect(inboxRowIds({ id: "apr-fill-aware-model-inputs", inboxId: "fill-aware-model-inputs" }))
      .toEqual(["fill-aware-model-inputs"]);
  });

  it("a pure roadmap item (no link) writes to no inbox row", () => {
    expect(inboxRowIds({ id: "apr-plain-card" })).toEqual([]);
  });

  it("a research item is excluded: it lives in data/research-asset-queue.json", () => {
    expect(inboxRowIds({ id: "apr-research-x", origin: "research", refId: "x", inboxId: "y" })).toEqual([]);
  });

  it("both keys present -> one write per row, no duplicates", () => {
    expect(inboxRowIds({ id: "apr-a", origin: "inbox", refId: "a", inboxId: "a" })).toEqual(["a"]);
    expect(inboxRowIds({ id: "apr-a", origin: "inbox", refId: "a", inboxId: "b" })).toEqual(["b", "a"]);
  });

  it("blank / missing fields never produce an empty-string row id", () => {
    expect(inboxRowIds({ inboxId: "   ", origin: "inbox", refId: "" })).toEqual([]);
    expect(inboxRowIds(null)).toEqual([]);
  });

  it("store namespace stripping is exact, not a substring", () => {
    expect(inboxRowIdFromStoreId("apr-x")).toBe("x");
    expect(inboxRowIdFromStoreId("aprx")).toBe("aprx");
  });
});
