/**
 * Research-source liveness — a source that stops, or that never starts
 * contributing, must PAGE, not vanish.
 *
 * Card `research-source-silent-death` (2026-11-15, Lane B instrument repair).
 * Measured when the card was written (population = RegulatorySignal, clock =
 * processedAt UTC, level = one source): `quiver_congress_trade` had emitted
 * nothing for 70 days and `govinfo_fr_notice` had emitted 1,210 rows whose
 * polarity is 0.0 on every one of them. Neither fact appeared anywhere: the
 * arm that consumes this layer prints ROW counts, and a row count cannot tell
 * a live feed from a dead one or from a feed that is structurally incapable of
 * moving a number. The layer's own audit (`research:source-supply-read`) also
 * could not say it, because it reports what the set CONTAINS, never whether
 * the set is still arriving.
 *
 * Three independent questions, three independent answers:
 *
 *   is it still emitting?     silence vs a policy derived from the poller's
 *                             measured cadence (see SOURCE_LIVENESS_POLICY)
 *   can it move a number?     has it EVER emitted a row with |polarity| >= the
 *                             aggregation threshold (0.3)? A feed at 0.0 forever
 *                             is neutrally-weighted by construction: zero weight
 *   therefore: page?          every state except OK and RETIRED carries a reason and pages
 *
 * Pure functions only: no DB, no clock of its own, no Discord. The script
 * `scripts/research-source-liveness-check.ts` supplies the rows and delivers
 * the page; `src/lib/report.ts` renders the same reading into the EOD report so
 * the state is visible even on a day nobody opens the dashboard.
 */

export type LivenessStatus =
  | "OK"
  | "NEVER_EMITTED"
  | "SILENT"
  | "INERT"
  | "SILENT_INERT"
  | "RETIRED"
  /**
   * 2026-12-06: a RETIRED source that is emitting INSIDE its own policy window. Without this the
   * retirement map was an unfalsifiable claim — "we switched it off" could never be contradicted by
   * the data, so a feed that got re-enabled (or that something else still writes to) would read
   * RETIRED forever and never page. It is the retirement analogue of INERT: the reading is not what
   * the label says.
   */
  | "RETIRED_EMITTING";

/** The aggregation's opinionated threshold (matches forecasting/sentiment). */
export const LIVENESS_OPINIONATED_THRESHOLD = 0.3;

/**
 * Sources that are OFF BY DECISION, not by outage.
 *
 * 2026-12-06 self-audit: this file could not tell "the feed stopped" from "we switched the feed
 * off", so both read SILENT and both paged. Once the check was actually scheduled (it had no
 * scheduler until today) that meant a Discord page every 24h about two sources the user had
 * deliberately disabled — the fastest way to teach the reader to ignore the alarm. A retired
 * source is still NAMED in every reading, with the decision date and reason, but it never pages.
 * Anything not in this map is judged on supply alone.
 */
export const RETIRED_SOURCES: Record<string, { retiredAt: string; by: string; reason: string }> = {
  quiver_congress_trade: {
    retiredAt: "2026-09-05",
    by: "user",
    reason:
      "poller call commented out after the Tier-A noise audit (57% duplicate rows, 84% sells, 45-day lag)",
  },
  reddit_trumpstrades: {
    retiredAt: "2026-12-05",
    by: "research brief",
    reason:
      "Reddit retired — 0 entries on 7 URL shapes, 18/18 runs void since 2026-11-20 (drafts/research-reddit-slots-prereg-20261203.md)",
  },
};

export interface SourcePolicy {
  /** Expected poll interval, hours — the cadence a silence is measured against. */
  cadenceHours: number;
  /** Silence beyond this is an alarm. */
  maxSilenceHours: number;
  /**
   * 2026-12-27 (Lane B): measure silence in WEEKDAY hours (Mon–Fri UTC) instead of wall hours.
   *
   * A feed whose supply only exists on Federal Register publication days cannot emit on a weekend,
   * so a 24 h wall-clock policy guarantees a false page every Sunday. Measured 2026-12-27: the
   * govinfo repoint (2026-12-25, apr-rec-7cdfb440e7c1) moved supply to per-document RULE/PRORULE
   * pulls, last emit Fri 12-25T18:23:50Z; the FR documents API returned 0 RULE/PRORULE documents
   * published 2026-12-24 … 2026-12-27 and 25 dated 2026-12-28, i.e. 42.9 h of wall silence held
   * 5.6 h of weekday time. An alarm that pages on the calendar is the SILENT ALERT class again.
   */
  businessHoursOnly?: boolean;
}

/**
 * Per-source policy. BASIS for the numbers, measured 2026-11-15 over the last
 * 30 complete days of RegulatorySignal cycles (a cycle = rows separated by less
 * than 30 min): congress_gov_api 110 cycles, min gap 6.01 h, mean 6.51 h, max
 * 18.05 h; govinfo_fr_notice 118 cycles, min 6.01 h, mean 6.07 h, max 12.04 h.
 * The poller is therefore a 6 h job, and its own worst observed gap (18.05 h =
 * one missed cycle) sets the floor: 24 h = 4 cycles is above every gap this
 * source has produced in 30 days, so a 24 h alarm is a real failure, not a
 * missed cycle. A source added later inherits DEFAULT_SOURCE_POLICY and says
 * so (its cadence has not been measured, and the reading is labelled assumed).
 */
export const SOURCE_LIVENESS_POLICY: Record<string, SourcePolicy> = {
  congress_gov_api: { cadenceHours: 6, maxSilenceHours: 24 },
  // Weekday clock since the 2026-12-25 repoint (see SourcePolicy.businessHoursOnly): the poller's
  // cadence is still 6 h, but its supply only exists on Federal Register publication days.
  govinfo_fr_notice: { cadenceHours: 6, maxSilenceHours: 24, businessHoursOnly: true },
  quiver_congress_trade: { cadenceHours: 6, maxSilenceHours: 24 },
  reddit_trumpstrades: { cadenceHours: 6, maxSilenceHours: 24 },
};

export const DEFAULT_SOURCE_POLICY: SourcePolicy = { cadenceHours: 6, maxSilenceHours: 24 };

/**
 * How recent a post-decision row must be before a RETIRED source pages.
 *
 * 2026-12-07 (Lane B): this branch used the per-source SILENCE policy
 * (`maxSilenceHours`, 24 h — measured as 4x the 6 h poller cadence). That is the right clock for
 * "is supply still arriving", and the wrong clock for "we switched this feed off and it is still
 * writing": 24 h is one seventh of the reporting window, so any feed whose cadence is slower than
 * daily can write post-retirement forever and never page. Measured on the shipped code at
 * 2026-12-07T15:00Z with reddit_trumpstrades (retired 2026-12-05) and a row at 2026-12-06T12:00Z —
 * a row written AFTER the decision, 27 h old: status RETIRED, pageRequired false, silent.
 * The alarm window is therefore the reporting window (7 d), not the poller's silence policy; quiver's
 * 91-day-old 2026-09-06 row stays history and still never pages.
 */
export const RETIRED_EMIT_ALARM_HOURS = 168;

/** What one source looks like from the DB right now. */
export interface SourceEmission {
  source: string;
  /** All-time rows from this source. */
  rows: number;
  /** All-time rows with |sentimentScore| >= LIVENESS_OPINIONATED_THRESHOLD. */
  opinionatedRows: number;
  /** Rows inside the reporting window. */
  windowRows: number;
  /** Rows inside the window with |sentimentScore| >= the threshold. */
  windowOpinionated: number;
  /** Newest processedAt, or null if the source has never written. */
  lastEmitAt: Date | null;
}

export interface SourceLiveness {
  source: string;
  status: LivenessStatus;
  /** Hours since the newest emit; null when the source has never emitted. */
  silentHours: number | null;
  /**
   * Hours of silence the POLICY test used: identical to silentHours, except on a
   * businessHoursOnly source where it counts weekday (Mon–Fri UTC) hours only.
   */
  policySilenceHours: number | null;
  policy: SourcePolicy;
  /** False when the policy was inherited rather than measured for this source. */
  policyMeasured: boolean;
  rows: number;
  opinionatedRows: number;
  windowRows: number;
  windowOpinionated: number;
  lastEmitAt: string | null;
  /** Human-readable cause(s), always naming the numbers they rest on. */
  reasons: string[];
  pageRequired: boolean;
}

function hoursBetween(from: Date, to: Date): number {
  return (to.getTime() - from.getTime()) / 3_600_000;
}

/**
 * Hours between two instants that fall on a weekday (Mon–Fri, UTC).
 *
 * Same span as hoursBetween when every hour is weekday time; strictly less across a weekend.
 * Kept pure and exported so the calibration is a test, not a claim.
 */
export function weekdayHoursBetween(from: Date, to: Date): number {
  if (to.getTime() <= from.getTime()) return 0;
  let total = 0;
  let cursor = from.getTime();
  const end = to.getTime();
  while (cursor < end) {
    const d = new Date(cursor);
    const dayStart = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
    const segEnd = Math.min(end, dayStart + 86_400_000);
    const dow = new Date(dayStart).getUTCDay(); // 0 = Sun … 6 = Sat
    if (dow >= 1 && dow <= 5) total += (segEnd - cursor) / 3_600_000;
    cursor = segEnd;
  }
  return total;
}

/** One source → one reading. Never throws; an unreadable input is a reason, not a crash. */
export function classifySource(
  e: SourceEmission,
  now: Date,
  policy?: SourcePolicy
): SourceLiveness {
  const measured = Object.prototype.hasOwnProperty.call(SOURCE_LIVENESS_POLICY, e.source);
  const p = policy ?? (measured ? SOURCE_LIVENESS_POLICY[e.source] : DEFAULT_SOURCE_POLICY);

  // A last emit in the future (clock skew between the poller and this host) is
  // reported as 0 hours, not as a negative age that silently passes every test.
  const silentHoursRaw = e.lastEmitAt ? hoursBetween(e.lastEmitAt, now) : null;
  const silentHours = silentHoursRaw === null ? null : Math.max(0, silentHoursRaw);
  // The policy clock: wall hours, unless this source's supply only exists on publication days.
  const policySilenceHours =
    p.businessHoursOnly && e.lastEmitAt ? weekdayHoursBetween(e.lastEmitAt, now) : silentHours;

  const reasons: string[] = [];

  // Retired-by-decision sources are reported, never paged: their silence is a decision, not a
  // supply failure, and paging on it daily is how an alarm becomes noise.
  const retired = RETIRED_SOURCES[e.source];
  if (retired) {
    reasons.push(
      `RETIRED ${retired.retiredAt} by ${retired.by} — ${retired.reason}; last row ${e.lastEmitAt ? e.lastEmitAt.toISOString() : "never"}`
    );
    // The retirement map is a CLAIM ("off by decision"), so it needs a falsifier: a row written
    // AFTER the decision date AND recent enough to be a live signal. Two conditions, both needed.
    // Date alone is history, not an alarm — quiver's one post-retirement row (2026-09-06, a day
    // after its 09-05 decision) is 90 days old today and must never page again. Window alone is a
    // false alarm on every feed retired while live, which is the normal case: its last row is
    // seconds old at the moment of the decision. Together they mean "it is writing after we said
    // it was off, and it is writing now".
    // The recency window is RETIRED_EMIT_ALARM_HOURS (7 d), NOT the per-source silence policy: a
    // 24 h window let a sub-daily feed write post-retirement without ever paging (measured
    // 2026-12-07, see that constant).
    const retiredAtMs = Date.parse(`${retired.retiredAt}T00:00:00Z`);
    const wroteAfterDecision =
      e.lastEmitAt !== null && Number.isFinite(retiredAtMs) && e.lastEmitAt.getTime() > retiredAtMs;
    const emitting =
      wroteAfterDecision && silentHours !== null && silentHours <= RETIRED_EMIT_ALARM_HOURS;
    if (emitting) {
      reasons.push(
        `EMITTING ${silentHours.toFixed(1)}h ago despite retirement — a switched-off feed should have ` +
          `no rows inside the ${RETIRED_EMIT_ALARM_HOURS}h retirement window, so either it was ` +
          `re-enabled or something is still writing to it`
      );
    }
    return {
      source: e.source,
      status: emitting ? "RETIRED_EMITTING" : "RETIRED",
      silentHours,
      policySilenceHours,
      policy: p,
      policyMeasured: measured,
      rows: e.rows,
      opinionatedRows: e.opinionatedRows,
      windowRows: e.windowRows,
      windowOpinionated: e.windowOpinionated,
      lastEmitAt: e.lastEmitAt ? e.lastEmitAt.toISOString() : null,
      reasons,
      pageRequired: emitting,
    };
  }

  const neverEmitted = e.rows === 0 || e.lastEmitAt === null;
  if (neverEmitted) {
    reasons.push(`has never emitted a row (0 rows all-time)`);
  } else if (policySilenceHours !== null && policySilenceHours > p.maxSilenceHours) {
    const days = silentHours! / 24;
    const clock = p.businessHoursOnly
      ? `; weekday clock: ${policySilenceHours.toFixed(1)}h of Mon–Fri time out of ${silentHours!.toFixed(1)}h wall`
      : "";
    reasons.push(
      `SILENT ${silentHours!.toFixed(1)}h (${days.toFixed(1)}d) since ${e.lastEmitAt!.toISOString()} ` +
        `— policy ${p.maxSilenceHours}h (${(p.maxSilenceHours / p.cadenceHours).toFixed(0)}× its ${p.cadenceHours}h cadence)` +
        clock
    );
  }

  // "can it move a number at all": the aggregation weights a row by its polarity,
  // so a source whose every row is 0.0 is in the set and worth nothing in it.
  const inert = e.rows > 0 && e.opinionatedRows === 0;
  if (inert) {
    reasons.push(
      `INERT — ${e.rows.toLocaleString("en-US")} rows all-time (${e.windowRows.toLocaleString("en-US")} in the window) and 0 with |polarity| >= ` +
        `${LIVENESS_OPINIONATED_THRESHOLD}, so it can never change the aggregated delta`
    );
  }

  let status: LivenessStatus;
  if (neverEmitted) status = "NEVER_EMITTED";
  else if (inert && reasons.length > 1) status = "SILENT_INERT";
  else if (inert) status = "INERT";
  else if (reasons.length > 0) status = "SILENT";
  else status = "OK";

  return {
    source: e.source,
    status,
    silentHours,
    policySilenceHours,
    policy: p,
    policyMeasured: measured,
    rows: e.rows,
    opinionatedRows: e.opinionatedRows,
    windowRows: e.windowRows,
    windowOpinionated: e.windowOpinionated,
    lastEmitAt: e.lastEmitAt ? e.lastEmitAt.toISOString() : null,
    reasons,
    pageRequired: status !== "OK",
  };
}

export function classifyAll(
  emissions: SourceEmission[],
  now: Date,
  policies: Record<string, SourcePolicy> = SOURCE_LIVENESS_POLICY
): SourceLiveness[] {
  return emissions
    .map((e) => {
      const p = Object.prototype.hasOwnProperty.call(policies, e.source)
        ? policies[e.source]
        : undefined;
      return classifySource(e, now, p);
    })
    .sort((a, b) => {
      // Alarm first, then by silence (worst first) so the reader sees the problem
      // before the healthy line.
      if (a.pageRequired !== b.pageRequired) return a.pageRequired ? -1 : 1;
      return (b.silentHours ?? Number.MAX_SAFE_INTEGER) - (a.silentHours ?? Number.MAX_SAFE_INTEGER);
    });
}

function ageText(h: number | null): string {
  if (h === null) return "never";
  if (h < 1) return `${Math.round(h * 60)}m ago`;
  if (h < 48) return `${h.toFixed(1)}h ago`;
  return `${(h / 24).toFixed(1)}d ago`;
}

/**
 * The one-line reading for a report. Named bases, per HERMES.md: population,
 * clock and level are all in the text, and a paging source is named rather
 * than averaged into a healthy-looking total.
 */
export function livenessLine(readings: SourceLiveness[], now: Date): string {
  void now;
  if (readings.length === 0) {
    return `• ⚠️ Research sources (RegulatorySignal, clock=processedAt UTC, level=source): NONE readable — the layer's supply cannot be judged`;
  }
  const parts = readings.map((r) => {
    const head =
      r.status === "OK"
        ? `${r.source} ✅`
        : r.status === "RETIRED"
          ? `${r.source} ⏸ RETIRED`
          : `${r.source} ⚠️ ${r.status}`;
    return (
      `${head} (${r.windowRows} rows/win, ${r.opinionatedRows.toLocaleString("en-US")} opinionated ` +
      `all-time, last ${ageText(r.silentHours)})`
    );
  });
  const alarms = readings.filter((r) => r.pageRequired);
  if (alarms.length === 0) {
    return `• Research sources (RegulatorySignal, clock=processedAt UTC, level=source): ${parts.join(" · ")}`;
  }
  // The reason is the page: a status word alone would be the same silent label
  // the card exists to kill.
  const why = alarms.map((r) => `${r.source}: ${r.reasons.join("; ")}`).join(" | ");
  // 2026-11-21 self-audit: the header read `${alarms.length}/${readings.length} NOT SUPPLYING`,
  // and `alarms` includes INERT — a source that IS emitting on schedule but whose every row has
  // zero weight. Live that day: govinfo_fr_notice had written 96 rows in the 7d window and last
  // emitted 2.6h earlier, and the EOD said "3/4 NOT SUPPLYING" about it. Two different faults
  // (stopped emitting, cannot move a number) with one label is the same lie in a new costume;
  // each is counted and named separately here, and the INERT reason now prints its window rows so
  // "supplying but worth nothing" can be read off the line.
  // A RETIRED-BUT-EMITTING source is not "not supplying" (it is supplying) and not inert (that is a
  // statement about polarity) — it is the retirement contradiction, counted on its own line.
  const silentAlarms = alarms.filter((r) => r.status !== "INERT" && r.status !== "RETIRED_EMITTING");
  const inertAlarms = alarms.filter((r) => r.status === "INERT");
  const retiredActiveAlarms = alarms.filter((r) => r.status === "RETIRED_EMITTING");
  const retiredN = readings.filter((r) => r.status === "RETIRED").length;
  const head: string[] = [];
  if (silentAlarms.length > 0) {
    head.push(`${silentAlarms.length}/${readings.length} SILENT (not supplying)`);
  }
  if (inertAlarms.length > 0) {
    head.push(`${inertAlarms.length} INERT (supplying, zero weight)`);
  }
  if (retiredActiveAlarms.length > 0) {
    head.push(`${retiredActiveAlarms.length} RETIRED-BUT-EMITTING (a disabled feed is still writing)`);
  }
  // 2026-12-06: `ok` used to be readings-alarms, so two sources switched off by decision were
  // counted in the healthy total ("OK: 3" on a 4-source layer where 2 were retired). Retired is
  // named, never counted as supply.
  const ok = readings.length - alarms.length - retiredN;
  return (
    `• ⚠️ Research sources — ${head.join(" + ")} ` +
    `(RegulatorySignal, clock=processedAt UTC, level=source): ${why}` +
    (ok > 0 ? ` | OK: ${ok}` : "") +
    (retiredN > 0 ? ` | RETIRED by decision: ${retiredN}` : "")
  );
}

// ---------------------------------------------------------------------------
// Paging decision — pure, so "did the page go out?" is a test and not a hope.
//
// The defect class this closes is the SILENT ALERT: an alarm that fires once,
// gets read past, and never repeats is indistinguishable from no alarm, and an
// alarm that repeats every run is noise nobody reads. The rule here is: page on
// ENTRY to a paging state, on CHANGE of state, and then repeat at most once per
// window. Recovery removes the entry, so a source that dies again pages again
// immediately.
// ---------------------------------------------------------------------------

export interface AlarmStateEntry {
  status: LivenessStatus;
  /** When this source was first seen in this status. */
  firstSeenAt: string;
  /** When a page for this status was last actually DELIVERED (null = never). */
  lastPagedAt: string | null;
}

export type AlarmState = Record<string, AlarmStateEntry>;

export interface PageDecision {
  source: string;
  status: LivenessStatus;
  reason: string;
  /** True when this run must deliver a page. */
  send: boolean;
  /** Why — printed either way, so a suppressed page is visible as suppressed. */
  why: string;
}

export const DEFAULT_RE_PAGE_HOURS = 24;

export function planPages(
  readings: SourceLiveness[],
  state: AlarmState,
  now: Date,
  rePageHours = DEFAULT_RE_PAGE_HOURS
): { pages: PageDecision[]; nextState: AlarmState } {
  const pages: PageDecision[] = [];
  const nextState: AlarmState = {};

  for (const r of readings) {
    const prev = state[r.source];
    if (!r.pageRequired) {
      // Recovered (or never alarmed): the entry is dropped so a relapse is a NEW
      // alarm, not a suppressed repeat of an old one.
      continue;
    }
    const reason = r.reasons.join("; ");
    const firstSeenAt = prev && prev.status === r.status ? prev.firstSeenAt : now.toISOString();
    let send = false;
    let why: string;
    if (!prev) {
      send = true;
      why = "new alarm";
    } else if (prev.status !== r.status) {
      send = true;
      why = `state changed ${prev.status} -> ${r.status}`;
    } else if (!prev.lastPagedAt) {
      send = true;
      why = "never delivered";
    } else {
      const sinceH = (now.getTime() - new Date(prev.lastPagedAt).getTime()) / 3_600_000;
      if (sinceH >= rePageHours) {
        send = true;
        why = `re-page after ${sinceH.toFixed(1)}h`;
      } else {
        why = `suppressed — paged ${sinceH.toFixed(1)}h ago, window ${rePageHours}h`;
      }
    }
    nextState[r.source] = { status: r.status, firstSeenAt, lastPagedAt: prev?.lastPagedAt ?? null };
    pages.push({ source: r.source, status: r.status, reason, send, why });
  }

  return { pages, nextState };
}

/** Records a DELIVERED page. Call only after the transport returned success. */
export function markPaged(state: AlarmState, source: string, now: Date): AlarmState {
  const entry = state[source];
  if (!entry) return state;
  return { ...state, [source]: { ...entry, lastPagedAt: now.toISOString() } };
}
