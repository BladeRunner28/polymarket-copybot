/**
 * Roadmap card dates (2026-12-09, Lane B surface repair).
 *
 * data/roadmap.json carries `dates` in two shapes: 300 cards hold a STRING (often a whole
 * provenance sentence) and one card (monitor-fetch-fail-cycle-identity, added 2026-12-02) holds
 * an OBJECT {created, done}. /roadmap rendered `{c.dates}` straight into JSX, so that one card
 * threw "Objects are not valid as a React child (found: object with keys {created, done})" and
 * the whole board returned HTTP 500 — measured on :3013 at 2026-12-09T02:3xZ. The page had been
 * dead since the object card landed while every other page stayed green.
 *
 * Normalise here rather than rewriting the card: the object is a real two-field record and
 * flattening it in the data file would lose which date is which.
 */
export type RoadmapDates = string | { created?: string; done?: string } | null | undefined;

export function roadmapDateLabel(d: RoadmapDates): string | null {
  if (!d) return null;
  if (typeof d === "string") return d.trim() ? d : null;
  const created = typeof d.created === "string" ? d.created.trim() : "";
  const done = typeof d.done === "string" ? d.done.trim() : "";
  if (!created && !done) return null;
  if (created && done && created !== done) return `created ${created} · done ${done}`;
  return created ? `created ${created}` : `done ${done}`;
}
