/**
 * calibration sample basis — pins the 2027-01-01 Lane A switch (rec-fa357f02949c
 * option a / apr-calibration-dedupe-decision): the PUBLISHED sample behind
 * data/calibration-analysis.json is decision-level dedupe B (first leg by openedAt
 * per walletAddress|marketId|outcome) and the RAW every-leg sample is carried
 * beside it under the raw key. Reporting only — no rule, size or ledger row.
 *
 * The defect class: a printed probability metric whose sample basis is unnamed or
 * contradicts itself (card calibration-dedupe-decision). These assertions are on the
 * artifact the dashboard reads and on the script default, so a silent revert to a
 * RAW-only artifact fails here.
 */
import { describe, expect, it } from "vitest";
import { readFileSync } from "fs";
import path from "path";

const ROOT = path.join(__dirname, "..");
const ART = path.join(ROOT, "data", "calibration-analysis.json");
const SCRIPT = path.join(ROOT, "scripts", "analyze-calibration.py");

type Band = { band: string; n: number; outcome?: { n: number } };
type Sample = { total: { n: number }; totalOutcome: { n: number }; bands: Band[]; hours: Array<{ n: number }> };
type Art = Sample & {
  sample?: string;
  deduped?: boolean;
  dedupedFromRows?: number | null;
  dedupedToRows?: number;
  raw?: Sample;
  labelBasis?: { level?: string };
};

const art: Art = JSON.parse(readFileSync(ART, "utf8"));
const src = readFileSync(SCRIPT, "utf8");

describe("calibration published sample (decision-level dedupe B)", () => {
  it("names its sample and carries the RAW sample beside it", () => {
    expect(art.sample).toBe("decision-dedupeB");
    expect(art.deduped).toBe(true);
    expect(art.raw).toBeTruthy();
    expect(art.raw!.total.n).toBeGreaterThanOrEqual(art.total.n);
    expect(art.raw!.totalOutcome.n).toBeGreaterThanOrEqual(art.totalOutcome.n);
  });

  it("book-keeps the collapse: the totals ARE the dedupe-B sample", () => {
    expect(art.dedupedFromRows).toBe(art.raw!.total.n);
    expect(art.dedupedToRows).toBe(art.total.n);
  });

  it("bands and hours decompose the published total on both arms", () => {
    const bandN = art.bands.reduce((s, b) => s + b.n, 0);
    expect(bandN).toBe(art.total.n);
    const bandOut = art.bands.reduce((s, b) => s + (b.outcome?.n ?? 0), 0);
    expect(bandOut).toBe(art.totalOutcome.n);
    const hourN = art.hours.reduce((s, h) => s + h.n, 0);
    expect(hourN).toBeLessThanOrEqual(art.total.n);
  });

  it("the script default is the switch, not an opt-in flag", () => {
    expect(src).toContain("outcome, walletAddress FROM PaperTrade");
    expect(src).toContain(`default="decision"`);
    expect(src).toContain("wallet_of.get(r[0]");
  });
});
