/**
 * Tests for research-source liveness (card `research-source-silent-death`,
 * 2026-11-15, Lane B).
 *
 * What is pinned is the pair of failures the card was written for, because both
 * of them looked healthy on every surface the repo had:
 *   - a feed that STOPPED (measured then: quiver_congress_trade, 190 rows, 70 days quiet)
 *   - a feed that NEVER CONTRIBUTED (measured then: govinfo_fr_notice, 1,210 rows, all 0.0)
 * Both must page; a live feed must not. Plus the two ways an alarm can lie: a
 * negative silence from clock skew, and a policy inherited from a default that
 * pretends to be measured.
 *
 * 2026-12-06: the STOPPED fixtures moved to names nobody has retired. quiver_congress_trade and
 * reddit_trumpstrades became RETIRED-by-decision sources that day, so a test using them as the
 * "feed stopped" example was silently exercising the retirement branch instead of the silence
 * branch — which is exactly why this file went red when RETIRED landed: 10 arms that claimed to
 * test silence were testing the new state. Retirement has its own arms at the bottom now.
 */

import { describe, it, expect } from "vitest";
import {
  classifyAll,
  classifySource,
  livenessLine,
  SOURCE_LIVENESS_POLICY,
  DEFAULT_SOURCE_POLICY,
  planPages,
  markPaged,
  weekdayHoursBetween,
  type SourceEmission,
} from "../src/lib/source-liveness";

const NOW = new Date("2026-11-16T02:00:00Z");
const hoursAgo = (h: number) => new Date(NOW.getTime() - h * 3_600_000);

const mk = (over: Partial<SourceEmission> = {}): SourceEmission => ({
  source: "congress_gov_api",
  rows: 1_520,
  opinionatedRows: 1_520,
  windowRows: 20,
  windowOpinionated: 20,
  lastEmitAt: hoursAgo(4.2),
  ...over,
});

describe("classifySource — the live case", () => {
  it("a source emitting on cadence with opinionated rows is OK and does not page", () => {
    const r = classifySource(mk(), NOW);
    expect(r.status).toBe("OK");
    expect(r.pageRequired).toBe(false);
    expect(r.reasons).toEqual([]);
    expect(r.silentHours).toBeCloseTo(4.2, 5);
  });

  it("reports hours since the last emit and echoes the measured policy", () => {
    const r = classifySource(mk({ lastEmitAt: hoursAgo(12) }), NOW);
    expect(r.status).toBe("OK");
    expect(r.policy).toEqual(SOURCE_LIVENESS_POLICY.congress_gov_api);
    expect(r.policyMeasured).toBe(true);
    expect(r.lastEmitAt).toBe("2026-11-15T14:00:00.000Z");
  });
});

describe("classifySource — a source that STOPPED", () => {
  it("flags a dead feed's silence (70 days) and names the clock it rests on", () => {
    const r = classifySource(
      mk({
        source: "senate_lobbying_feed",
        rows: 190,
        opinionatedRows: 190,
        windowRows: 0,
        windowOpinionated: 0,
        lastEmitAt: new Date("2026-09-06T22:46:13Z"),
      }),
      NOW
    );
    expect(r.status).toBe("SILENT");
    expect(r.pageRequired).toBe(true);
    const reason = r.reasons.join();
    expect(reason).toContain("SILENT");
    expect(reason).toContain("70.");
    expect(reason).toContain("2026-09-06T22:46:13.000Z");
    expect(reason).toContain("24h");
  });

  it("treats exactly the policy threshold as OK and one tick past it as SILENT", () => {
    expect(classifySource(mk({ lastEmitAt: hoursAgo(24) }), NOW).status).toBe("OK");
    expect(classifySource(mk({ lastEmitAt: hoursAgo(24.01) }), NOW).status).toBe("SILENT");
  });

  it("a source that never emitted is NEVER_EMITTED, not a quiet zero", () => {
    const r = classifySource(mk({ source: "new_feed", rows: 0, opinionatedRows: 0, windowRows: 0, windowOpinionated: 0, lastEmitAt: null }), NOW);
    expect(r.status).toBe("NEVER_EMITTED");
    expect(r.pageRequired).toBe(true);
    expect(r.reasons[0]).toContain("never emitted");
    expect(r.silentHours).toBeNull();
  });

  it("a null lastEmit with rows present still pages instead of reading as 0h", () => {
    const r = classifySource(mk({ lastEmitAt: null }), NOW);
    expect(r.status).toBe("NEVER_EMITTED");
    expect(r.pageRequired).toBe(true);
    expect(r.silentHours).toBeNull();
  });
});

describe("classifySource — a source that NEVER CONTRIBUTES", () => {
  it("flags govinfo-shaped inertia (1,210 rows, none opinionated) even while emitting", () => {
    const r = classifySource(
      mk({ source: "govinfo_fr_notice", rows: 1_210, opinionatedRows: 0, windowRows: 13, windowOpinionated: 0, lastEmitAt: hoursAgo(4.2) }),
      NOW
    );
    expect(r.status).toBe("INERT");
    expect(r.pageRequired).toBe(true);
    expect(r.reasons.join()).toContain("1,210 rows");
    expect(r.reasons.join()).toContain("0 with |polarity| >= 0.3");
  });

  it("reports SILENT_INERT when a source is both dead and incapable", () => {
    const r = classifySource(
      mk({ source: "house_disclosure_feed", rows: 1, opinionatedRows: 0, windowRows: 0, windowOpinionated: 0, lastEmitAt: new Date("2026-10-18T21:04:49Z") }),
      NOW
    );
    expect(r.status).toBe("SILENT_INERT");
    expect(r.reasons).toHaveLength(2);
  });

  it("a quiet window on a source that HAS been opinionated is not an alarm", () => {
    const r = classifySource(mk({ windowRows: 3, windowOpinionated: 0 }), NOW);
    expect(r.status).toBe("OK");
    expect(r.pageRequired).toBe(false);
  });
});

describe("policy provenance and clock skew", () => {
  it("labels an unmeasured source as inheriting the default policy", () => {
    const r = classifySource(mk({ source: "brand_new_feed" }), NOW);
    expect(r.policy).toEqual(DEFAULT_SOURCE_POLICY);
    expect(r.policyMeasured).toBe(false);
  });

  it("a last emit in the FUTURE reads 0h, never a negative age that passes silently", () => {
    const r = classifySource(mk({ lastEmitAt: hoursAgo(-6) }), NOW);
    expect(r.silentHours).toBe(0);
    expect(r.status).toBe("OK");
  });
});

describe("classifyAll — alarm ordering", () => {
  it("puts every paging source before the healthy one, worst silence first", () => {
    const out = classifyAll(
      [
        mk(),
        mk({ source: "govinfo_fr_notice", opinionatedRows: 0 }),
        mk({ source: "senate_lobbying_feed", lastEmitAt: new Date("2026-09-06T22:46:13Z"), windowRows: 0 }),
      ],
      NOW
    );
    expect(out[0].source).toBe("senate_lobbying_feed");
    expect(out[out.length - 1].source).toBe("congress_gov_api");
    expect(out[out.length - 1].pageRequired).toBe(false);
  });
});

describe("livenessLine — the report surface", () => {
  it("names the alarm with its reason instead of printing a healthy total", () => {
    const out = classifyAll(
      [mk(), mk({ source: "senate_lobbying_feed", lastEmitAt: new Date("2026-09-06T22:46:13Z"), windowRows: 0 })],
      NOW
    );
    const line = livenessLine(out, NOW);
    // 2026-11-21: was "NOT SUPPLYING", which the alarm count no longer says on its own — an INERT
    // source is emitting and still pages. The line must name the SILENT count and the source.
    expect(line).toContain("1/2 SILENT");
    expect(line).toContain("senate_lobbying_feed");
    expect(line).toContain("SILENT");
    expect(line).toContain("clock=processedAt UTC");
  });

  it("does not call an INERT source 'not supplying' — it emits, it just cannot move a number", () => {
    // Live 2026-11-21: govinfo_fr_notice had 96 rows in the 7d window and last emitted 2.6h
    // earlier; the header said "3/4 NOT SUPPLYING" about it.
    const out = classifyAll(
      [mk(), mk({ source: "govinfo_fr_notice", opinionatedRows: 0, windowRows: 96 })],
      NOW
    );
    const line = livenessLine(out, NOW);
    expect(line).toContain("1 INERT (supplying, zero weight)");
    expect(line).not.toContain("SILENT");
    expect(line).toContain("96 in the window");
    expect(line).toContain("| OK: 1");
  });

  it("prints per-source rows/opinionated/age on a clean day, with the basis named", () => {
    const line = livenessLine(classifyAll([mk()], NOW), NOW);
    expect(line).toContain("congress_gov_api ✅");
    expect(line).toContain("20 rows/win");
    expect(line).toContain("level=source");
    expect(line).not.toContain("NOT SUPPLYING");
  });

  it("says NONE readable rather than looking clean when the read returns nothing", () => {
    expect(livenessLine([], NOW)).toContain("NONE readable");
  });
});

describe("classifySource — a source switched OFF by decision", () => {
  // Live basis (RegulatorySignal, clock=processedAt UTC, level=source, read 2026-12-06):
  // quiver_congress_trade last row 2026-09-06T22:46:13Z against a 2026-09-05 retirement (190 rows
  // all-time); reddit_trumpstrades 1 row, 2026-10-18T21:04:49Z, retired 2026-12-05.
  const retired = (over: Partial<SourceEmission> = {}): SourceEmission =>
    mk({
      source: "quiver_congress_trade",
      rows: 190,
      opinionatedRows: 190,
      windowRows: 0,
      windowOpinionated: 0,
      lastEmitAt: new Date("2026-09-06T22:46:13Z"),
      ...over,
    });

  it("reads RETIRED, names the decision date and does NOT page", () => {
    const r = classifySource(retired(), NOW);
    expect(r.status).toBe("RETIRED");
    expect(r.pageRequired).toBe(false);
    expect(r.reasons).toHaveLength(1);
    expect(r.reasons[0]).toContain("RETIRED 2026-09-05");
    expect(r.reasons[0]).toContain("by user");
  });

  it("a row written BEFORE the decision is history: retiring a live feed pages nobody", () => {
    // The normal case — the feed was live when it was switched off, so its last row precedes the
    // decision. Judged on recency alone this would page on every retirement; judged on the date it
    // does not.
    const r = classifySource(
      retired({ lastEmitAt: new Date("2026-09-04T22:00:00Z") }),
      new Date("2026-09-05T06:00:00Z")
    );
    expect(r.status).toBe("RETIRED");
    expect(r.pageRequired).toBe(false);
  });

  it("a row written ONE day after the decision pages once — the live quiver shape", () => {
    // quiver was retired 2026-09-05 and wrote again on 09-06T22:46:13Z. Read at 09-07T02:00 that is
    // inside the 24h window, so it is a contradiction worth exactly one page (planPages dedupes the
    // rest); read today it is 90 days old and reads RETIRED like any other retired source.
    const atTheTime = classifySource(retired(), new Date("2026-09-07T02:00:00Z"));
    expect(atTheTime.status).toBe("RETIRED_EMITTING");
    expect(atTheTime.pageRequired).toBe(true);
    const today = classifySource(retired(), NOW);
    expect(today.status).toBe("RETIRED");
    expect(today.pageRequired).toBe(false);
  });

  it("a retired source that is EMITTING pages — retirement is falsifiable", () => {
    const r = classifySource(retired({ lastEmitAt: hoursAgo(2) }), NOW);
    expect(r.status).toBe("RETIRED_EMITTING");
    expect(r.pageRequired).toBe(true);
    expect(r.reasons).toHaveLength(2);
    expect(r.reasons[1]).toContain("EMITTING 2.0h ago despite retirement");
    expect(r.reasons[1]).toContain("168h retirement window");
    // Still names the retirement decision, so the page cannot be read as a plain supply alarm.
    expect(r.reasons[0]).toContain("RETIRED 2026-09-05");
  });

  it("MEASURES THE PRE-FIX HOLE: a post-decision row 31h old used to read RETIRED and never page", () => {
    // The pre-2026-12-07 branch keyed recency off the per-source SILENCE policy (maxSilenceHours = 24h).
    // On the shipped code a row written AFTER the 09-05 decision and read 31h later returned
    // {status:"RETIRED", pageRequired:false} — a sub-daily feed could write post-retirement forever
    // without a page. This arm fails if the alarm window is ever narrowed back to 24h.
    const now = new Date("2026-09-08T06:00:00Z"); // 31.2h after the 09-06T22:46:13Z row
    const r = classifySource(retired(), now);
    expect(r.silentHours).toBeCloseTo(31.2, 1);
    expect(r.status).toBe("RETIRED_EMITTING");
    expect(r.pageRequired).toBe(true);
  });

  it("the retirement window is 7d inclusive and bounded — a 91-day-old row stays history", () => {
    const row = new Date("2026-09-06T22:46:13Z");
    const at168 = new Date(row.getTime() + 168 * 3_600_000);
    expect(classifySource(retired(), at168).status).toBe("RETIRED_EMITTING");
    const at169 = new Date(row.getTime() + 169 * 3_600_000);
    const quiet = classifySource(retired(), at169);
    expect(quiet.status).toBe("RETIRED");
    expect(quiet.pageRequired).toBe(false);
    // The live quiver row read today (91 days) is history, not an alarm.
    expect(classifySource(retired(), NOW).status).toBe("RETIRED");
  });

  it("does not count a retired source as healthy supply, and names the emitting one separately", () => {
    const line = livenessLine(
      classifyAll([mk(), retired(), retired({ lastEmitAt: hoursAgo(2) })], NOW),
      NOW
    );
    // One healthy source, one retired-by-decision source, one retired source that is writing.
    expect(line).toContain("| OK: 1");
    expect(line).toContain("RETIRED by decision: 1");
    expect(line).toContain("1 RETIRED-BUT-EMITTING");
    expect(line).not.toContain("SILENT (not supplying)");
  });

  it("sorts a retired-but-emitting source ahead of a healthy one (it pages)", () => {
    const out = classifyAll([mk(), retired({ lastEmitAt: hoursAgo(2) })], NOW);
    expect(out[0].source).toBe("quiver_congress_trade");
    expect(out[0].pageRequired).toBe(true);
    expect(out[out.length - 1].pageRequired).toBe(false);
  });
});

describe("planPages — the page is a state machine, not a hope", () => {
  const deadEmission = (over: Partial<SourceEmission> = {}): SourceEmission => ({
    source: "senate_lobbying_feed",
    rows: 190,
    opinionatedRows: 190,
    windowRows: 0,
    windowOpinionated: 0,
    lastEmitAt: new Date("2026-09-06T22:46:13Z"),
    ...over,
  });

  it("pages on entry, with no prior state", () => {
    const { pages } = planPages(classifyAll([deadEmission()], NOW), {}, NOW);
    expect(pages).toHaveLength(1);
    expect(pages[0].send).toBe(true);
    expect(pages[0].why).toBe("new alarm");
    expect(pages[0].reason).toContain("SILENT");
  });

  it("suppresses a repeat inside the window and says it was suppressed", () => {
    const readings = classifyAll([deadEmission()], NOW);
    const first = planPages(readings, {}, NOW);
    const paged = markPaged(first.nextState, "senate_lobbying_feed", NOW);
    const again = planPages(readings, paged, new Date(NOW.getTime() + 3 * 3_600_000));
    expect(again.pages[0].send).toBe(false);
    expect(again.pages[0].why).toContain("suppressed");
    expect(again.pages[0].why).toContain("3.0h");
  });

  it("re-pages once the window has elapsed", () => {
    const readings = classifyAll([deadEmission()], NOW);
    const paged = markPaged(planPages(readings, {}, NOW).nextState, "senate_lobbying_feed", NOW);
    const later = planPages(readings, paged, new Date(NOW.getTime() + 25 * 3_600_000));
    expect(later.pages[0].send).toBe(true);
    expect(later.pages[0].why).toContain("re-page");
  });

  it("pages again immediately when the state CHANGES (SILENT becomes SILENT_INERT)", () => {
    const silent = classifyAll([deadEmission()], NOW);
    const paged = markPaged(planPages(silent, {}, NOW).nextState, "senate_lobbying_feed", NOW);
    // Same source, now also incapable of moving a number.
    const both = classifyAll([deadEmission({ opinionatedRows: 0 })], NOW);
    const out = planPages(both, paged, new Date(NOW.getTime() + 60_000));
    expect(out.pages[0].send).toBe(true);
    expect(out.pages[0].why).toContain("state changed");
  });

  it("drops the entry on recovery, so a relapse is a NEW alarm and not a suppressed repeat", () => {
    const paged = markPaged(
      planPages(classifyAll([deadEmission()], NOW), {}, NOW).nextState,
      "senate_lobbying_feed",
      NOW
    );
    const ok = { ...deadEmission(), lastEmitAt: hoursAgo(2), windowRows: 3, windowOpinionated: 3 };
    const recovered = planPages(classifyAll([ok], NOW), paged, NOW);
    expect(recovered.pages).toEqual([]);
    expect(recovered.nextState).toEqual({});
    // relapse a minute later
    const relapse = planPages(classifyAll([deadEmission()], NOW), recovered.nextState, new Date(NOW.getTime() + 60_000));
    expect(relapse.pages[0].send).toBe(true);
    expect(relapse.pages[0].why).toBe("new alarm");
  });

  it("never marks a page delivered — only markPaged does", () => {
    const first = planPages(classifyAll([deadEmission()], NOW), {}, NOW);
    expect(first.nextState.senate_lobbying_feed.lastPagedAt).toBeNull();
    expect(markPaged(first.nextState, "senate_lobbying_feed", NOW).senate_lobbying_feed.lastPagedAt).toBe(
      NOW.toISOString()
    );
    // Marking a source that is not in the state is a no-op, not a phantom entry.
    expect(markPaged({}, "ghost", NOW)).toEqual({});
  });
});

describe("businessHoursOnly — a publication-day feed cannot emit on a weekend (2026-12-27)", () => {
  // Measured live that Sunday: govinfo_fr_notice last wrote Fri 2026-12-25T18:23:50Z and the
  // Federal Register documents API had 0 RULE/PRORULE documents dated 2026-12-24 … 2026-12-27
  // (25 dated 2026-12-28). Wall silence 42.9 h, weekday silence 5.6 h.
  const liveNow = new Date("2026-12-27T13:15:00Z");
  const liveLast = new Date("2026-12-25T18:23:50Z");
  const gov = (lastEmitAt: Date | null): SourceEmission => ({
    source: "govinfo_fr_notice",
    rows: 1_819,
    opinionatedRows: 1,
    windowRows: 41,
    windowOpinionated: 1,
    lastEmitAt,
  });

  it("weekdayHoursBetween counts Mon–Fri hours only", () => {
    // Fri 18:23:50Z → Sat 00:00Z = 5.6 h; the weekend contributes nothing.
    expect(weekdayHoursBetween(liveLast, liveNow)).toBeCloseTo(5.6, 1);
    // A full Mon–Fri week is unchanged: 120 h of weekday time between two Mondays.
    const mon = new Date("2026-12-21T00:00:00Z");
    const nextMon = new Date("2026-12-28T00:00:00Z");
    expect(weekdayHoursBetween(mon, nextMon)).toBeCloseTo(120, 5);
    // Backwards and equal spans are zero, never negative.
    expect(weekdayHoursBetween(liveNow, liveLast)).toBe(0);
    expect(weekdayHoursBetween(liveNow, liveNow)).toBe(0);
  });

  it("the live Sunday case no longer pages — 42.9h wall is 5.6h of weekday time", () => {
    const r = classifySource(gov(liveLast), liveNow);
    expect(r.silentHours).toBeCloseTo(42.9, 1);
    expect(r.policySilenceHours).toBeCloseTo(5.6, 1);
    expect(r.status).toBe("OK");
    expect(r.pageRequired).toBe(false);
  });

  it("a weekend alone can never trip the 24h policy, though it can on the wall clock", () => {
    const fri20 = new Date("2026-12-25T20:00:00Z");
    const sat23 = new Date("2026-12-26T23:00:00Z"); // 27 h wall, 4 h weekday
    const r = classifySource(gov(fri20), sat23);
    expect(r.silentHours).toBeCloseTo(27, 5);
    expect(r.policySilenceHours).toBeCloseTo(4, 5);
    expect(r.status).toBe("OK");
  });

  it("a genuinely dead weekday feed still pages, and the reason names the weekday clock", () => {
    // Last emit Fri 12-18 18:00Z, read Mon 12-28 13:00Z: 6 h + 120 h + 13 h = 139 h weekday time.
    const r = classifySource(gov(new Date("2026-12-18T18:00:00Z")), new Date("2026-12-28T14:00:00Z"));
    expect(r.status).toBe("SILENT");
    expect(r.pageRequired).toBe(true);
    expect(r.reasons.join(" ")).toContain("weekday clock");
    expect(r.policySilenceHours!).toBeGreaterThan(24);
  });

  it("a source on the wall clock is untouched by the weekday helper", () => {
    // congress_gov_api keeps the wall clock: 27 h over a weekend still pages.
    const r = classifySource(
      { ...mk(), lastEmitAt: new Date("2026-12-25T20:00:00Z") },
      new Date("2026-12-26T23:00:00Z")
    );
    expect(r.policySilenceHours).toBeCloseTo(27, 5);
    expect(r.status).toBe("SILENT");
  });
});
