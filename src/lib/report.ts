/**
 * Daily report generator. Builds the end-of-day summary Hermes sends to
 * Discord and stores it as a DailyReport row.
 *
 * 2026-09-11 (user-requested): the report covers a LOCAL CALENDAR DAY. It used
 * to take a UTC date label over a rolling "since the previous report" window, so
 * the 22:00 CDT run on Sep 10 stamped itself `2026-09-11` while summing
 * Sep 9 22:00 → Sep 10 22:00 — a figure matching neither the day the dashboard
 * shows nor the day bucket the C-200 phase ladder grades. Verified before the
 * switch: that row stored -105.24 (its own window reproduces it exactly) while
 * calendar Sep 10 closed at -37.97 for the same 52 trades.
 *
 * Semantics now:
 *   date   — local calendar date of the day being reported (never UTC)
 *   window — [00:00, 24:00) of that day, bucketed by `closedAt ?? resolvedAt`
 *            (TR-15 early exits book at closedAt) — the same rule as the
 *            ladder's c200DayKey and the Overview PnL cards, so all three agree
 *   day    — today when the job runs at/after noon, otherwise the day that just
 *            ended, so a 23:5x or a 00:0x schedule is safe either side of midnight
 *   tail   — bookings since the previous report that landed BEFORE the reported
 *            day began. A 22:00 run cannot see its own 22:00-24:00 window, so
 *            that slice is carried into the next report rather than vanishing
 *            (measured 1-6 trades/day, up to -$70.81 on 2026-09-09).
 */

import { prisma } from "./db";
import { bookedPnl, isUnfilledLeg } from "./paper";
import { computeBenchmarks, beatBlindOnMatchedBasis } from "./benchmarks";
import { computeEdgeCostSnapshot, edgeCostLines } from "./copy-cost";
import { researchLivenessLine } from "./source-liveness-read";
import { sendDiscord } from "./discord";
import { dayWindow, reportDayOffset, rowsFinishedIn } from "./day-pnl";
import { payoffSummary, payoffCompanionText, priceExcessLine, type Payoff } from "./payoff";
import { selectionCaveatLine } from "./selection-caveat";
import { dedupeProposalText } from "./rules";
import * as fs from "fs";
import { join } from "path";

/**
 * The value written to DailyReport.openPositions (labelled "Open positions" on /reports).
 *
 * 2026-12-30 self-audit (Lane B, label only): the upsert stored `openTrades.length` — every
 * status='open' leg — while the SAME report says a fillStatus='unfilled' leg is "NOT a position"
 * and the Overview card counts positions only (+ a separate "unfilled leg(s) proven never filled"
 * sub-note). Measured on the live DB at 2026-12-30 06:5x: 271 open rows = 263 positions + 8
 * unfilled legs. Stored 2026-12-29 was 272 vs 264 positions (STANDARD 263 + C-200 1); the
 * divergence starts 2026-10-28, the day fill-aware booking went live, and every report row since
 * carries it (max +10 legs). A stored counter named openPositions must count positions.
 */
export function storedOpenPositions(rows: { fillStatus?: string | null }[]): number {
  return rows.filter((t) => !isUnfilledLeg(t)).length;
}

const SCAN_STATE_FILE = join(__dirname, "..", "..", "data", "scan-wallets-state.json");
const DRIFT_SUMMARY_FILE = join(__dirname, "..", "..", "data", "drift-shadow-summary.json");

/**
 * Drift-gate counterfactual + the pre-registered decay bar (tuning #31 rec 2,
 * approved 2026-09-20). The rec's verify line expected this value in the EOD log,
 * but the ex-dust figure is written by the hourly shadow marker into
 * copybot-shadow-longshot.log — so the number the bar is judged on never reached the
 * report. Surfaced here, read-only.
 *
 * 2026-11-17 self-audit: both arms rendered a MISSING measurement as a PASSING one.
 * `consecutiveDaysAtOrBelow ?? 0` printed "bar 0/7d" for an absent streak and
 * `tripped ? "TRIPPED" : "not tripped"` printed "not tripped" for an undefined
 * verdict — so a summary that had never computed the arm read exactly like one that
 * computed it and found the bar holding. The two arms genuinely disagree today
 * (per-poll 43 days / TRIPPED vs per-signal 0 days / not tripped), which is a
 * basis difference and is correct; but the reader has no way to tell that from
 * "this arm was never measured", so an unmeasured arm now says so and prints no
 * verdict at all. Rendering for a complete artifact is byte-identical.
 */
type DriftArm = {
  thresholdUsd?: number;
  daysRequired?: number;
  consecutiveDaysAtOrBelow?: number | null;
  cohort7d?: number | null;
  tripped?: boolean | null;
};

export type DriftSummary = {
  generatedAt?: string;
  avgPnlPerTradeExDust?: number;
  marked?: number;
  avgPnlPerTradeExDustPerSignal?: number | null;
  signalsSettled?: number;
  decayBar?: DriftArm;
  decayBarPerSignal?: DriftArm;
};

const UNMEASURED = "UNMEASURED (the arm carries no value — this is not a pass)";

/** PURE: the drift/decay line from a parsed summary. Undefined if the base figure is absent. */
export function driftDecayText(s: DriftSummary): string | undefined {
  if (typeof s.avgPnlPerTradeExDust !== "number") return undefined;
  const b = s.decayBar;
  // 2026-10-21 self-audit: this printed `${consecutiveDaysAtOrBelow}/${daysRequired}
  // days` — on live data "16/7 days", a ratio above 1 that reads as "bar met"
  // while tripped=false, with the reason (the trailing-7d COHORT gate) left off
  // the line and a stray backslash from a mis-escaped `\\)`. State the streak
  // against its requirement and name which of the two pre-registered conditions
  // is holding the bar shut.
  const barThreshold = b?.thresholdUsd ?? 0.5;
  // 2026-11-13 self-audit: this line carries TWO cohort7d values — the per-poll
  // arm's and the per-signal arm's — and both printed under the bare label
  // "cohort7d". Live text: "... per-signal ... cohort7d $-0.81) · decay bar: 39
  // consecutive days ... · cohort7d $-0.73 — TRIPPED". Two numbers, one label,
  // no way for a reader (or a scraper) to say which population a cohort7d
  // figure belongs to; the per-signal arm also printed "bar 0/7d" with no
  // verdict at all, so its tripped state was invisible. Every cohort now names
  // its arm, every arm prints its verdict, and a negative amount renders
  // "-$0.81" instead of "$-0.81".
  const usdSigned = (v: number) => `${v < 0 ? "−" : ""}$${Math.abs(v).toFixed(2)}`;
  const cohort = b?.cohort7d;
  const cohortTxt = cohort === null || cohort === undefined ? "—" : usdSigned(cohort);
  const bar = b
    ? ` · decay bar (per-poll): ` +
      (typeof b.consecutiveDaysAtOrBelow === "number"
        ? `${b.consecutiveDaysAtOrBelow} consecutive days at ≤$${barThreshold.toFixed(2)}`
        : `streak ${UNMEASURED}`) +
      ` (needs ${b.daysRequired ?? 7}) · cohort7d(per-poll) ${cohortTxt}` +
      (cohort !== null && cohort !== undefined && cohort > barThreshold
        ? ` (> bar, so the cohort gate holds it shut)`
        : "") +
      (typeof b.tripped === "boolean" ? `${b.tripped ? " — TRIPPED" : " — not tripped"}` : ` — verdict ${UNMEASURED}`)
    : "";
  // Instrument v2 (2026-10-11): the same counterfactual on its per-signal basis
  // (one row per market|outcome|wallet). The line above is a per-poll average —
  // a market that stays drifted is counted once per 10-minute tick — so quote
  // both, and never compare one against the other.
  const psa = s.decayBarPerSignal;
  const psArm = psa
    ? `, bar ` +
      (typeof psa.consecutiveDaysAtOrBelow === "number"
        ? `${psa.consecutiveDaysAtOrBelow}/${psa.daysRequired ?? 7}d`
        : UNMEASURED) +
      `, cohort7d(per-signal) ${psa.cohort7d === null || psa.cohort7d === undefined ? "—" : usdSigned(psa.cohort7d)}` +
      (typeof psa.tripped === "boolean" ? ` — ${psa.tripped ? "TRIPPED" : "not tripped"}` : ` — verdict ${UNMEASURED}`)
    : "";
  const ps =
    typeof s.avgPnlPerTradeExDustPerSignal === "number"
      ? ` · per-signal ${s.avgPnlPerTradeExDustPerSignal >= 0 ? "+" : "−"}$${Math.abs(s.avgPnlPerTradeExDustPerSignal).toFixed(2)}/trade` +
        ` ex-dust (${s.signalsSettled ?? 0} settled signals${psArm})`
      : "";
  return `• Drift gate counterfactual: ${s.avgPnlPerTradeExDust >= 0 ? "+" : "−"}$${Math.abs(s.avgPnlPerTradeExDust).toFixed(2)}/trade ex-dust per poll (${s.marked ?? 0} marked)${ps}${bar}`;
}

/**
 * The drift/decay line as it reaches the report — NEVER absent.
 *
 * 2026-11-18 self-audit: this returned `undefined` on ANY read/parse error and on a
 * summary that carried no `avgPnlPerTradeExDust`, and the report drops undefined
 * lines. So a corrupt, deleted or half-written `drift-shadow-summary.json` produced
 * a report with NO drift line at all — indistinguishable from a report generated by a
 * build that never had one, and from a lane where the counterfactual is not computed.
 * Every other read in this file was repaired in that direction ("a missing measurement
 * must never render as a clean one": sizing ranges 11-13, wallet-scan partials 10-21,
 * the decay arms 11-17) — this was the last one that removed evidence by omission.
 *
 * The summary is written by shadow:mark, so a dead writer is the realistic failure: it
 * would have silently stopped the line instead of saying the instrument went quiet.
 * A summary older than DRIFT_SUMMARY_STALE_MS is flagged in place rather than dropped.
 */
const DRIFT_SUMMARY_STALE_MS = 6 * 3_600_000;

export function driftDecayLine(file: string = DRIFT_SUMMARY_FILE, now: Date = new Date()): string {
  let s: DriftSummary;
  try {
    s = JSON.parse(fs.readFileSync(file, "utf-8")) as DriftSummary;
  } catch (e) {
    const why = (e instanceof Error ? e.message : String(e))
      .replace(/\s+/g, " ")
      .slice(0, 90);
    return `• ⚠️ Drift gate counterfactual: UNAVAILABLE — ${file.split("/").slice(-2).join("/")} unreadable (${why}); this is NOT a clean counterfactual`;
  }
  const text = driftDecayText(s);
  if (text === undefined) {
    return (
      `• ⚠️ Drift gate counterfactual: UNMEASURED — the summary carries no avgPnlPerTradeExDust` +
      ` (${s.marked ?? 0} marked); this is NOT a clean counterfactual`
    );
  }
  if (!s.generatedAt) return `${text} · ⚠️ summary UNDATED — freshness of this read cannot be established`;
  const ms = now.getTime() - new Date(s.generatedAt).getTime();
  if (!Number.isFinite(ms)) return `${text} · ⚠️ summary UNDATED — freshness of this read cannot be established`;
  if (ms <= DRIFT_SUMMARY_STALE_MS) return text;
  const age = ms < 48 * 3_600_000 ? `${(ms / 3_600_000).toFixed(1)}h` : `${(ms / 86_400_000).toFixed(1)}d`;
  return `${text} · ⚠️ summary STALE (${age} old, generated ${s.generatedAt.slice(0, 16).replace("T", " ")}Z) — shadow:mark may be dead`;
}
const SCAN_PARTIALS_FILE = join(__dirname, "..", "..", "data", "scan-partials.jsonl");

/**
 * The λ̂ sizing table's CLOCK — 2026-12-12 self-audit (Lane B, reporting only).
 *
 * data/premium-calibration.json is a SIZING input, not a report: src/lib/kelly.ts and the premium
 * overlay read its per-band λ̂ to decide size and skip, and calibrate-premium.py refits it on the
 * 1st and 15th (largest normal gap between fits: 17 days). score-trades.ts fails LOUD on a
 * missing/corrupt table, but nothing anywhere states its AGE — so a table that missed a refit is
 * consumed silently, and the only trace is a red cron row for a twice-monthly job.
 *
 * Measured 2026-12-12, level = one refit cycle: the 2026-12-01 06:00 refit died on
 * `ImportError: numpy is required for WangMLE`, so the table in use was calibrated
 * 2026-11-15T12:00Z — 27 days old, one full cycle missed — and Kelly sized on it for that whole
 * window with no line in any report saying so. A 20-day bar flags exactly that (17d cadence + 3d
 * grace) and stays silent on a healthy cycle. Reporting only: the table is NOT nulled, so sizing
 * behaviour is unchanged.
 */
const PREMIUM_CAL_FILE = join(__dirname, "..", "..", "data", "premium-calibration.json");
export const PREMIUM_CAL_STALE_DAYS = 20;

export function premiumCalibrationLine(file: string = PREMIUM_CAL_FILE, now: Date = new Date()): string {
  let cal: { calibratedAt?: string; bands?: unknown[] };
  try {
    cal = JSON.parse(fs.readFileSync(file, "utf-8")) as { calibratedAt?: string; bands?: unknown[] };
  } catch (e) {
    const why = (e instanceof Error ? e.message : String(e)).replace(/\s+/g, " ").slice(0, 90);
    return `• ⚠️ λ̂ sizing table: UNAVAILABLE — ${file.split("/").slice(-2).join("/")} unreadable (${why}); Kelly falls back to legacy sizing, this is NOT a fresh table`;
  }
  if (!Array.isArray(cal.bands) || cal.bands.length === 0) {
    return `• ⚠️ λ̂ sizing table: UNUSABLE — carries no bands; Kelly falls back to legacy sizing`;
  }
  if (!cal.calibratedAt) {
    return `• ⚠️ λ̂ sizing table: UNDATED (${cal.bands.length} bands) — freshness cannot be established; refit cadence is 1st/15th`;
  }
  const ms = now.getTime() - new Date(cal.calibratedAt).getTime();
  if (!Number.isFinite(ms)) {
    return `• ⚠️ λ̂ sizing table: UNDATED (calibratedAt "${cal.calibratedAt}" unparseable) — freshness cannot be established`;
  }
  const days = ms / 86_400_000;
  const when = cal.calibratedAt.slice(0, 10);
  const text = `• λ̂ sizing table: calibrated ${when} (${days.toFixed(0)}d old) · refit 1st/15th`;
  if (days <= PREMIUM_CAL_STALE_DAYS) return text;
  return `${text} · ⚠️ STALE — a refit cycle was missed; Kelly is sizing on this table`;
}

/** Shape of data/scan-wallets-state.json — the scan job's own summary of its last run. */
export type WalletScanState = {
  lastRunAt?: string;
  /** Written at the START of a run (2026-11-14); absent in state files older than that. */
  lastAttemptAt?: string;
  profiled?: number;
  target?: number;
};

/** Compact age. A reader must be able to see a 20 h gap at a glance. */
function scanAgeText(iso: string, now: Date): string {
  const ms = now.getTime() - new Date(iso).getTime();
  if (!Number.isFinite(ms)) return "?";
  if (ms < 0) return "in the future";
  if (ms < 3_600_000) return `${Math.max(1, Math.round(ms / 60_000))}m ago`;
  if (ms < 48 * 3_600_000) return `${(ms / 3_600_000).toFixed(1)}h ago`;
  return `${(ms / 86_400_000).toFixed(1)}d ago`;
}

/**
 * Instrument heartbeat — 2026-11-15 self-audit.
 *
 * The defect this closes: the EOD report proved exactly ONE job's liveness (the wallet
 * scan, via its state file). The four stages that actually produce the numbers the report
 * prints — monitor:trades, score:trades, paper:update-pnl, review:outcomes — had no
 * freshness line at all. On 2026-11-13 the PnL stage stopped producing rows: the last
 * mark before the outage was 09:34 and the next was 2026-11-14 06:45 — 21 h with zero
 * writes, while the hourly job logged nine consecutive
 * `breaking stale lock (>45 min) and continuing` and then hung again, each run killed at
 * the harness' 3600 s ceiling. Nothing in the report said so; the EOD printed
 * `PnL Today` and `Signals today` off a frozen book exactly as it did on a healthy day.
 * `select count(*) from PnlSnapshot where collectedAt between ...` shows the hole in one
 * query (11-13 10 → 11-14 05: no rows at all) and the fact had to be found by hand.
 *
 * BASIS, stated on the line because all three axes drift: population `isDemo=0` (the same
 * population every other figure in this report reads), clock = WRITE time of the stage's
 * own output table (not the day being reported, not openedAt), level = one row per stage.
 *
 * "last write" is deliberately NOT called "last successful run": a stage that writes some
 * rows and then dies still refreshes this clock. That is what the wallet-scan line's
 * attempt-vs-completion pair is for; this line only answers "is the plumbing moving".
 *
 * A missing measurement must never render as a clean one: an unreadable table prints
 * UNREADABLE and a table with no rows prints NEVER, never "0m ago" or a healthy 0.
 */
export type StageHeartbeat = {
  key: string;
  label: string;
  /** null = queried fine, no rows on record. */
  lastWriteAt: Date | null;
  /** The stage's own schedule, for the "N× its cadence" multiple. */
  cadenceMs: number;
  /** Threshold for calling it stale. NOT a blanket multiple of cadence — see STAGE_POLICY. */
  staleAfterMs: number;
  /** The query itself failed — the stage's freshness is UNKNOWN, not fresh. */
  unreadable?: boolean;
  /** What the age measured, for the stale clause. Defaults to the DB-write wording. */
  staleVerb?: string;
};

/**
 * Measured from `~/.hermes/cron/jobs.json` on 2026-11-15, not from HERMES.md — the two
 * disagree and the doc is the wrong one:
 *   monitor-score  schedule {"kind":"interval","minutes":10}   (HERMES.md says every 2 h)
 *   update-pnl     schedule {"kind":"interval","minutes":60}   (hourly, as documented)
 *   review         NO standalone job. `review:outcomes` runs only as a step of the 22:00
 *                  EOD chain (copybot-eod.sh line 25), so it writes at most once a day —
 *                  HERMES.md's "every 6 h" job does not exist in the fleet.
 *
 * Stale thresholds are therefore per stage, and none of them is a guessed multiple:
 *   monitor/score 45 min — the wrapper scripts' OWN stale-lock ceiling ("breaking stale
 *     lock (>45 min)"): past that, a run that has not finished is a hung run by the
 *     project's own definition. Runs are also duration-bound (~17 min effective, v37
 *     note), so a 10-min schedule does NOT mean a write every 10 min.
 *   pnl 130 min — one missed hourly cycle (120) plus the measured +1 min/hour drift.
 *   review 48 h — one full missed day of the only job that writes it. A 6 h threshold
 *     here would have flagged every afternoon, because the stage is silent by design
 *     between 22:00 runs.
 */
export const STAGE_POLICY: Record<string, { cadenceMs: number; staleAfterMs: number }> = {
  monitor: { cadenceMs: 10 * 60_000, staleAfterMs: 45 * 60_000 },
  score: { cadenceMs: 10 * 60_000, staleAfterMs: 45 * 60_000 },
  pnl: { cadenceMs: 60 * 60_000, staleAfterMs: 130 * 60_000 },
  review: { cadenceMs: 24 * 3_600_000, staleAfterMs: 48 * 3_600_000 },
};

/** The basis the healthy line prints. monitor/score are read from the wrapper's own log
 *  (2026-12-28, rec-12605a9f0031); pnl/review from their newest row. */
export const HEARTBEAT_BASIS =
  "monitor/score = last completion line in logs/cron/copybot-monitor-score.log · pnl/review = last row write, isDemo=0";

/** The monitor+score wrapper's log: `scripts/cron-scripts/copybot-monitor-score.sh` tees its
 *  stdout there and prints `=== run <local ISO> ===` on EVERY invocation, then one completion
 *  marker per stage. */
const MONITOR_SCORE_LOG = join(__dirname, "..", "..", "logs", "cron", "copybot-monitor-score.log");
/** Trailing bytes read. One run block is ~13 lines / ~1.5 KB, so 256 KB holds >100 runs
 *  (>18 h at the measured 11 min cadence) — O(1) on a 268 k-line, 30+ MB file. */
const MONITOR_SCORE_LOG_TAIL_BYTES = 262_144;

const RUN_HEADER_RE = /^=== run (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}) ===$/;

/** PURE: newest completion marker per stage inside the wrapper log tail.
 *  `=== run` timestamps are LOCAL (the wrapper's `date +%Y-%m-%dT%H:%M:%S`, no offset) — fine
 *  here because both sides are this machine's clock.
 *  monitor  -> `Trade monitor complete: ...`  (prints on 0-new-trade runs too, 530 in the log;
 *               absent only when the stage actually failed — 4 of 3,922 runs/30d)
 *  score    -> `Scoring complete: ...` OR `No unscored trades.` (score-trades exits before its
 *               summary when there is nothing to score, so the quiet-run line IS its beat)
 *  A lockfile-skipped run prints its header and nothing else -> advances neither clock. */
export function parseMonitorScoreLiveness(text: string): { monitorAt: Date | null; scoreAt: Date | null } {
  let runAt: Date | null = null;
  let monitorAt: Date | null = null;
  let scoreAt: Date | null = null;
  for (const raw of text.split("\n")) {
    const line = raw.replace(/\r$/, "");
    const m = RUN_HEADER_RE.exec(line);
    if (m) {
      const d = new Date(m[1]);
      runAt = Number.isFinite(d.getTime()) ? d : null;
      continue;
    }
    if (runAt === null) continue;
    if (line.startsWith("Trade monitor complete")) monitorAt = runAt;
    else if (line.startsWith("Scoring complete") || line.startsWith("No unscored trades")) scoreAt = runAt;
  }
  return { monitorAt, scoreAt };
}

/** Reads the tail of the wrapper log. Throws if the file is missing/unreadable (caller maps
 *  that to UNREADABLE, never to a fresh-looking age). */
export function monitorScoreLogLiveness(
  file: string = MONITOR_SCORE_LOG
): { monitorAt: Date | null; scoreAt: Date | null } {
  const fd = fs.openSync(file, "r");
  try {
    const size = fs.fstatSync(fd).size;
    const start = Math.max(0, size - MONITOR_SCORE_LOG_TAIL_BYTES);
    const buf = Buffer.alloc(size - start);
    fs.readSync(fd, buf, 0, buf.length, start);
    let text = buf.toString("utf-8");
    // A mid-file start lands inside a line: drop that (possibly truncated) first line so a
    // cut marker can never be read as a whole one.
    if (start > 0) text = text.slice(text.indexOf("\n") + 1);
    return parseMonitorScoreLiveness(text);
  } finally {
    fs.closeSync(fd);
  }
}

function cadenceText(ms: number): string {
  if (ms % 3_600_000 === 0) return `${ms / 3_600_000}h`;
  return `${Math.round(ms / 60_000)}m`;
}

/** PURE: renders the heartbeat line from measured ages. Undefined only if there is nothing to say. */
export function instrumentHeartbeatText(stages: StageHeartbeat[], now: Date): string | undefined {
  if (stages.length === 0) return undefined;
  const stale: string[] = [];
  const parts: string[] = [];
  for (const s of stages) {
    if (s.unreadable) {
      parts.push(`${s.label} UNREADABLE`);
      continue;
    }
    if (s.lastWriteAt === null) {
      parts.push(`${s.label} NEVER`);
      continue;
    }
    const ageMs = now.getTime() - s.lastWriteAt.getTime();
    if (ageMs > s.staleAfterMs) {
      const mult = ageMs / s.cadenceMs;
      const age = ageMs < 3_600_000 ? `${Math.round(ageMs / 60_000)}m` : `${(ageMs / 3_600_000).toFixed(1)}h`;
      stale.push(
        `${s.label} ${s.staleVerb ?? "has written nothing for"} ${age} (${mult >= 10 ? Math.round(mult) : mult.toFixed(1)}× its ${cadenceText(s.cadenceMs)} cadence)`
      );
      continue;
    }
    parts.push(`${s.label} ${scanAgeText(s.lastWriteAt.toISOString(), now)}`);
  }
  const rest = parts.join(" · ");
  if (stale.length > 0) {
    return `• ⚠️ Instrument heartbeat: ${stale.join("; ")}${rest ? ` — other stages: ${rest}` : ""}`;
  }
  return `• Instrument heartbeat (${HEARTBEAT_BASIS}): ${rest}`;
}

/**
 * Reads each stage's newest output row. Every query here is index-backed or rowid-bounded
 * on purpose: `select max(createdAt) from ObservedTrade` has no usable index and took
 * 25 s on the live 6.7 M-row table (measured 2026-11-15), which is exactly the kind of
 * unbounded scan that turns one slow step into a killed cron run. `order by rowid desc
 * limit 1` returns the identical row in 0.00 s (same value verified against the scan).
 *
 * 2026-11-19 self-audit: the line states its basis as `isDemo=0`, and only the `score`
 * read applied it. `ObservedTrade` has carried isDemo since the demo seed and
 * `observationOnly` since v61 — rows for wallets that are NOT in the copy set, which the
 * schema says "every reader whose output feeds ... a published number must filter
 * observationOnly: false". `PnlSnapshot` and `OutcomeReview` have no demo flag of their
 * own, so their unfiltered reads silently included any demo leg. Measured live
 * (2026-11-19 12:50Z): the raw monitor read returned 12:47:12Z while the copy-set-only
 * read returned 12:25:06Z — a 22-minute gap between the age the report printed and the
 * age of the population the line claims. The pnl/review maxima agreed at that moment,
 * but only by luck of write order, not by any filter. All four now read isDemo=0, the
 * monitor additionally excludes observation-only rows, and the label says so.
 * Cost: pnl join 0.02 s, monitor filtered scan 1.8 s (dense observation-only tail) —
 * once a day, against a 3600 s ceiling.
 *
 * 2026-12-28 SUPERSEDED IN PART: monitor/score no longer read the DB at all (that scan and
 * that flow clock are gone) — they now read the wrapper log, see parseMonitorScoreLiveness.
 * Only pnl and review are still queried here, both on isDemo = 0.
 */
const toDate = (v: unknown): Date | null => {
  if (v === null || v === undefined) return null;
  if (v instanceof Date) return Number.isFinite(v.getTime()) ? v : null;
  const d = typeof v === "bigint" || typeof v === "number" ? new Date(Number(v)) : new Date(String(v));
  return Number.isFinite(d.getTime()) ? d : null;
};

async function instrumentHeartbeat(now: Date): Promise<string | undefined> {
  const newest = <T>(fn: () => Promise<T | null>): Promise<T | "unreadable" | null> =>
    fn().catch(() => "unreadable" as const);

  // 2026-12-28 (rec-12605a9f0031, approved): monitor/score used to clock the copy-ELIGIBLE
  // SUPPLY (ObservedTrade observationOnly=0 / DecisionJournal rows) — a FLOW clock, so a quiet
  // hour with no copy-eligible fill printed as a dead stage (2 false ⚠️ in 3 days: 12-25 1.1h,
  // 12-27 1.6h, both while every 11-min cycle ran and logged a completion). They now read the
  // wrapper's own completion lines. Measured on 3,923 runs (30d to 2026-12-28 20:03 local):
  // median gap 11.00m, p99 11.02m, max 57m, 2 gaps >45m for `Trade monitor complete` and
  // 0 missing score beats — thresholds unchanged. At the two false-warning EOD prints the new
  // clock reads 0.17h and 0.13h.
  const liveness: { monitorAt: Date | null; scoreAt: Date | null } | "unreadable" = (() => {
    try {
      return monitorScoreLogLiveness();
    } catch {
      return "unreadable" as const;
    }
  })();
  const monitor: Date | null | "unreadable" = liveness === "unreadable" ? "unreadable" : liveness.monitorAt;
  const score: Date | null | "unreadable" = liveness === "unreadable" ? "unreadable" : liveness.scoreAt;

  const [pnl, review] = await Promise.all([
    newest(async () => {
      const r = await prisma.$queryRaw<Array<{ at: Date | number | null }>>`
        SELECT ps.collectedAt AS at FROM PnlSnapshot ps
        JOIN PaperTrade pt ON pt.id = ps.paperTradeId
        WHERE pt.isDemo = 0
        ORDER BY ps.rowid DESC LIMIT 1`;
      return toDate(r[0]?.at);
    }),
    newest(async () => {
      const r = await prisma.$queryRaw<Array<{ at: Date | number | null }>>`
        SELECT o.createdAt AS at FROM OutcomeReview o
        JOIN DecisionJournal d ON d.id = o.decisionJournalId
        WHERE d.isDemo = 0
        ORDER BY o.rowid DESC LIMIT 1`;
      return toDate(r[0]?.at);
    }),
  ]);

  const mk = (key: string, label: string, v: Date | null | "unreadable"): StageHeartbeat => ({
    key,
    label,
    cadenceMs: STAGE_POLICY[key].cadenceMs,
    staleAfterMs: STAGE_POLICY[key].staleAfterMs,
    lastWriteAt: v === "unreadable" ? null : v,
    unreadable: v === "unreadable",
    staleVerb: key === "monitor" || key === "score" ? "has no completion line in copybot-monitor-score.log for" : undefined,
  });

  return instrumentHeartbeatText(
    [mk("monitor", "monitor", monitor), mk("score", "score", score), mk("pnl", "pnl", pnl), mk("review", "review", review)],
    now
  );
}

/**
 * Dashboard build vs dashboard sources — 2026-12-31 self-audit (Lane B instrument repair).
 *
 * The defect this closes: the dashboard on :3013 is a `next start` process serving a
 * PRE-BUILT .next, and NOTHING in the fleet said whether that build matched the code in
 * the repo. Measured 2026-12-31 06:5x CST: .next/BUILD_ID was written 2026-12-08 20:11
 * while 29 commits since then had changed src/app, src/components or src/lib. The served
 * pages were therefore showing OLD CODE against LIVE data — the data layer is
 * force-dynamic, so nothing looked broken:
 *   /analytics  "population = settled (closed|resolved, realizedPnl not null, isDemo=0,
 *               n=14,007)" — the pre-fill-aware scatter, scoring 1,089 never-filled legs
 *               as outcomes (one wallet 0x8089… read 19% at n=95 instead of 31% at n=52;
 *               the "Benchmark Cumulative PnL" curve read +$15,964 instead of +$13,899);
 *   /reports    "Open positions 265" with no basis line and no restatement note.
 * After a rebuild + restart the same pages rendered the shipped wording and the
 * fill-aware figures. A 22-day-old build was invisible on EVERY surface, including the
 * report that certifies the other instruments.
 *
 * BASIS, stated on the line: clock = FILE MTIME (BUILD_ID written at the end of
 * `npm run build`; source mtime = newest file under src/app|src/components|src/lib) —
 * not git commit time, so an uncommitted edit counts too, and a checkout that resets
 * mtimes can only make the line MORE suspicious, never quieter. level = one build.
 * A missing/unreadable build file prints UNREADABLE (never "current"): on a box where
 * the dashboard was never built, saying nothing would be the same silence this repairs.
 */
export type DashboardBuild = {
  /** mtime of .next/BUILD_ID; null when the build directory is missing. */
  builtAt: Date | null;
  /** newest dashboard source file mtime; null when no source file was found. */
  newestSourceAt: Date | null;
  newestSourceFile: string | null;
  unreadable?: boolean;
};

export const DASHBOARD_BUILD_BASIS =
  ".next/BUILD_ID mtime vs newest mtime under src/app|src/components|src/lib";

/** A source edit older than this after the build means the served page is behind the repo. */
export const DASHBOARD_BUILD_STALE_MS = 24 * 3_600_000;

const DASHBOARD_SOURCE_DIRS = ["src/app", "src/components", "src/lib"];
const DASHBOARD_SOURCE_EXT = /\.(ts|tsx|js|jsx|css)$/;

function newestMtimeUnder(dir: string): { at: Date; file: string } | null {
  let best: { at: Date; file: string } | null = null;
  let entries: fs.Dirent[];
  try {
    entries = fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return null;
  }
  for (const e of entries) {
    const p = join(dir, e.name);
    if (e.isDirectory()) {
      const sub = newestMtimeUnder(p);
      if (sub && (!best || sub.at.getTime() > best.at.getTime())) best = sub;
    } else if (e.isFile() && DASHBOARD_SOURCE_EXT.test(e.name)) {
      try {
        const st = fs.statSync(p);
        if (!best || st.mtime.getTime() > best.at.getTime()) best = { at: st.mtime, file: p };
      } catch {
        // unreadable file: skip it, the remaining files still bound the clock
      }
    }
  }
  return best;
}

/** Reads BUILD_ID mtime + newest source mtime. Throws never; sets unreadable instead. */
export function readDashboardBuild(repoRoot: string = join(__dirname, "..", "..")): DashboardBuild {
  let builtAt: Date | null = null;
  let unreadable = false;
  try {
    builtAt = fs.statSync(join(repoRoot, ".next", "BUILD_ID")).mtime;
  } catch {
    unreadable = true;
  }
  let newest: { at: Date; file: string } | null = null;
  for (const d of DASHBOARD_SOURCE_DIRS) {
    const r = newestMtimeUnder(join(repoRoot, d));
    if (r && (!newest || r.at.getTime() > newest.at.getTime())) newest = r;
  }
  if (newest === null && !unreadable) unreadable = true; // no sources found -> nothing was measured
  return {
    builtAt,
    newestSourceAt: newest?.at ?? null,
    newestSourceFile: newest ? newest.file.slice(repoRoot.length + 1) : null,
    unreadable,
  };
}

/** PURE: renders the dashboard build line. Never returns a clean line for an unmeasured build. */
export function dashboardBuildText(b: DashboardBuild, now: Date): string {
  if (b.unreadable || b.builtAt === null || b.newestSourceAt === null) {
    return `• ⚠️ Dashboard build: ${DASHBOARD_BUILD_BASIS} — UNREADABLE (the served dashboard's build cannot be compared with the repo; this is not a pass)`;
  }
  const builtTxt = scanAgeText(b.builtAt.toISOString(), now);
  const behindMs = b.newestSourceAt.getTime() - b.builtAt.getTime();
  if (behindMs > DASHBOARD_BUILD_STALE_MS) {
    const behindH = behindMs / 3_600_000;
    const behindTxt = behindH >= 48 ? `${(behindH / 24).toFixed(1)}d` : `${behindH.toFixed(1)}h`;
    return `• ⚠️ Dashboard build is STALE: built ${builtTxt} but ${b.newestSourceFile} changed ${behindTxt} after it — :3013 is serving OLD code against live data (basis: ${DASHBOARD_BUILD_BASIS}); rebuild + restart the dashboard process to clear this`;
  }
  return `• Dashboard build (${DASHBOARD_BUILD_BASIS}): built ${builtTxt}, current with dashboard sources`;
}


/**
 * A bare HH:MM is only readable if the reader knows it is TODAY. The old line printed
 * `last run (11:08)` for a run 20 h old (2026-11-13 11:08, read on 11-14), which is the
 * same "figure with no clock" defect the 2026-11-13 audit repaired elsewhere: it made a
 * dead job look like a fresh one. Off-day stamps carry MM-DD.
 */
function scanStampText(iso: string, now: Date): string {
  const d = new Date(iso);
  if (!Number.isFinite(d.getTime())) return "?";
  const hhmm = d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false });
  if (d.toDateString() === now.toDateString()) return hhmm;
  const mmdd = `${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  return `${mmdd} ${hhmm}`;
}

/**
 * Wallet-scan line, PURE (2026-11-14 self-audit).
 *
 * The defect this closes: `lastRunAt` is written only when a run REACHES ITS END, so a
 * run killed at the harness ceiling left the report pointing at the last good run with
 * no date on it. Between 2026-11-13 11:08 and 2026-11-14 05:17 ten scheduled runs were
 * killed and the daily line still read `25 profiled last run (11:08)` — i.e. a job that
 * had profiled nothing for 20 h rendered as a job that had just finished. The state file
 * now carries `lastAttemptAt` (written before the first fetch), so an attempt that never
 * completed is a THIRD state with its own string, never a clean quiet cycle.
 *
 * The warning has a FLOOR (SCAN_ATTEMPT_SILENT_MS = the harness' 3600 s ceiling): a run
 * that is simply in progress (the scan legitimately takes ~9 min) must not print
 * "did NOT complete" — that would be the mirror-image lie. An attempt older than the
 * ceiling can only be one that was killed.
 */
export const SCAN_ATTEMPT_SILENT_MS = 60 * 60_000;

export function walletScanLineText(
  state: WalletScanState,
  opts: { pool: number; stale7d: number; partials: string; now: Date }
): string | undefined {
  const { pool, stale7d, partials, now } = opts;
  const hasFigures = typeof state.profiled === "number";
  const hasAttempt = typeof state.lastAttemptAt === "string" && state.lastAttemptAt.length > 0;
  if (!hasFigures && !hasAttempt) return undefined;

  const completedAt = state.lastRunAt ? new Date(state.lastRunAt) : null;
  const attemptAt = hasAttempt ? new Date(state.lastAttemptAt as string) : null;
  // "did not complete" = an attempt started AFTER the last completion finished AND it is
  // older than the harness ceiling, i.e. it cannot still be running.
  const attemptIncomplete =
    attemptAt !== null &&
    now.getTime() - attemptAt.getTime() > SCAN_ATTEMPT_SILENT_MS &&
    (!completedAt || attemptAt.getTime() > completedAt.getTime());

  const poolTxt = pool ? ` · pool ${pool.toLocaleString("en-US")}, ${stale7d} stale >7d` : " · pool count UNAVAILABLE";
  const short = hasFigures && typeof state.target === "number" && (state.profiled as number) < state.target;

  if (attemptIncomplete) {
    const attemptTxt = `${scanStampText(state.lastAttemptAt as string, now)} (${scanAgeText(state.lastAttemptAt as string, now)})`;
    const lastTxt = state.lastRunAt
      ? `last completion ${scanStampText(state.lastRunAt, now)} (${scanAgeText(state.lastRunAt, now)})`
      : "no completed run on record";
    return `• Wallet scan: ⚠️ last attempt ${attemptTxt} did NOT complete — ${lastTxt}${poolTxt} · ${partials}`;
  }

  const when = state.lastRunAt ? scanStampText(state.lastRunAt, now) : "?";
  const age = state.lastRunAt ? ` (${scanAgeText(state.lastRunAt, now)})` : "";
  return `• Wallet scan: ${short ? "⚠️ " : ""}${state.profiled} profiled last run ${when}${age}${
    short ? ` of ${state.target} attempted` : ""
  }${poolTxt} · ${partials}`;
}

/**
 * Wallet-scan coverage line (2026-09-20 tuning review #31 rec 3, user-approved).
 *
 * A partial profile run is silent otherwise: the scan job still prints a normal
 * completion line, so a report reader cannot tell a quiet cycle from 2 wallets
 * that stopped being profiled. Reads the scan job's own state file (latest run)
 * and event log (one row per partial) — measurement only, no behavior change.
 *
 * 2026-11-18 self-audit: an unreadable state file returned undefined and the report
 * DROPPED the line — so the whole wallet-scan coverage row disappeared, which reads as
 * "this build has no scan row", not "the scan cannot be judged". The file is written
 * non-atomically at the START of every run (`fs.writeFileSync`, scripts/scan-wallets.ts
 * line ~70), so a run killed mid-write leaves a truncated JSON — and 2026-11-13 already
 * proved runs here do get killed at the harness ceiling (10 in a row). The failure path
 * is therefore reachable by an event that has happened. Absent vs unreadable are named
 * separately: ENOENT means no completed run is on record, a parse error means the
 * record is damaged.
 */
const relDataPath = (p: string) => p.split("/").slice(-2).join("/");

export async function walletScanLine(now: Date, file: string = SCAN_STATE_FILE): Promise<string> {
  let raw: string;
  try {
    raw = fs.readFileSync(file, "utf-8");
  } catch (e) {
    const code = (e as NodeJS.ErrnoException)?.code;
    const where = relDataPath(file);
    if (code === "ENOENT") {
      return `• ⚠️ Wallet scan: NO STATE ON RECORD — ${where} does not exist, so no scan run has ever completed; this is NOT a quiet cycle`;
    }
    const why = (e instanceof Error ? e.message : String(e)).replace(/\s+/g, " ").slice(0, 90);
    return `• ⚠️ Wallet scan: UNAVAILABLE — ${where} unreadable (${why}); the scan's coverage cannot be judged this run`;
  }
  let state: WalletScanState | null;
  try {
    state = JSON.parse(raw) as WalletScanState;
  } catch (e) {
    // a truncated write from a killed run lands here
    const why = (e instanceof Error ? e.message : String(e)).replace(/\s+/g, " ").slice(0, 90);
    return `• ⚠️ Wallet scan: UNAVAILABLE — ${relDataPath(file)} is damaged (${why}); the last run cannot be established — this is NOT a quiet cycle`;
  }
  if (!state) {
    return `• ⚠️ Wallet scan: UNAVAILABLE — ${relDataPath(file)} is empty; the last run cannot be established`;
  }
  // 2026-10-21 self-audit: this used to print `${profiled}/${target}` — but target
  // IS WALLET_SCAN_LIMIT (the per-run batch cap), not the pool the scan rotates
  // through. On live data that rendered "25/25 profiled", which reads as "every
  // wallet is profiled" while the pool is 3,540 wallets and the scan only ever
  // takes 25 an hour. The denominator was the batch, so the line could not show a
  // backlog at all. Print the batch, the pool and the >7d-stale count instead — a
  // rotating scan is honest about what it has NOT reached.
  let pool = 0;
  let stale7d = 0;
  try {
    const cutoff = new Date(now.getTime() - 7 * 86400000);
    [pool, stale7d] = await Promise.all([
      prisma.walletProfile.count({ where: { isDemo: false } }),
      prisma.walletProfile.count({
        where: { isDemo: false, OR: [{ lastScannedAt: null }, { lastScannedAt: { lt: cutoff } }] },
      }),
    ]);
  } catch {
    pool = 0;
  }
  // A reader must be able to tell "no partials" from "the partials log could not be
  // read" — the old `catch { partials7d = 0 }` printed a clean 0 either way.
  let partials: string;
  try {
    const cutoff = Date.now() - 7 * 86400000;
    const n = fs
      .readFileSync(SCAN_PARTIALS_FILE, "utf-8")
      .split("\n")
      .filter((l) => l.trim().length > 0)
      .map((l) => JSON.parse(l) as { ts?: string })
      .filter((r) => r.ts && new Date(r.ts).getTime() >= cutoff).length;
    partials = `${n} partial${n === 1 ? "" : "s"} in 7d`;
  } catch {
    partials = "partials log UNREADABLE";
  }
  return (
    walletScanLineText(state, { pool, stale7d, partials, now }) ??
    `• ⚠️ Wallet scan: UNMEASURED — ${relDataPath(file)} carries neither a profiled count nor an attempt stamp; the scan cannot be judged this run (this is NOT a quiet cycle)`
  );
}

/**
 * Sizing range AS SIZED, per bot — 2026-10-21 self-audit.
 *
 * The report used to print two HARDCODED strings: STANDARD "$0.25 - $20.00" and
 * BANKROLL_200 "$0.10 - $10.00". Both were the safety clamp in safety.ts
 * BOT_LIMITS, not what the lanes size, and both were false against the live book:
 * every STANDARD trade opened in the 14 days to 2026-10-21 was exactly $18.00
 * (rules.highScoreCapUsd/sweetSpotSizeUsd = 18), and C-200 opened up to $100.00
 * — ten times the printed ceiling. A hardcoded range also cannot follow a rule
 * change, which is how it drifted. Derived from the opened book instead; the
 * window and n are printed so the number can be re-queried.
 */
const SIZING_RANGE_DAYS = 7;

/**
 * `failed` is carried OUT of the read, not swallowed.
 *
 * 2026-11-13 self-audit: this returned an empty map on any error, and
 * sizingRangeLine renders an empty map as "no <BOT> trade opened in the last
 * 7d" — so a failed aggregate read printed as a CLEAN ZERO, visibly identical
 * to a quiet week. The neighbouring wallet-scan read was fixed for exactly this
 * on 2026-10-21 ("the old `catch { partials7d = 0 }` printed a clean 0 either
 * way"); this one kept the defect. Live on 2026-11-13 the line reads
 * "$4.00–$20.00 (opened last 7d, n=56)", so the happy path is exercised — the
 * failure path is what had no denominator.
 */
type SizingRanges = {
  ranges: Map<string, { min: number; max: number; n: number }>;
  failed: boolean;
  error?: string;
};

async function observedSizingRanges(now: Date): Promise<SizingRanges> {
  const since = new Date(now.getTime() - SIZING_RANGE_DAYS * 86400000);
  const out = new Map<string, { min: number; max: number; n: number }>();
  try {
    const rows = await prisma.paperTrade.groupBy({
      by: ["botId"],
      where: { isDemo: false, openedAt: { gte: since } },
      _min: { simulatedPositionSize: true },
      _max: { simulatedPositionSize: true },
      _count: { _all: true },
    });
    for (const r of rows) {
      const min = r._min.simulatedPositionSize;
      const max = r._max.simulatedPositionSize;
      if (min === null || max === null || r._count._all === 0) continue;
      out.set(r.botId, { min, max, n: r._count._all });
    }
  } catch (e) {
    return { ranges: out, failed: true, error: e instanceof Error ? e.message : String(e) };
  }
  return { ranges: out, failed: false };
}

export function sizingRangeLine(botId: string, r: SizingRanges): string {
  if (r.failed) {
    const why = (r.error ?? "unknown").replace(/\s+/g, " ").slice(0, 90);
    return `• Sizing Range: UNAVAILABLE — the opened-window read FAILED (${why}); this is NOT "no trades"`;
  }
  const s = r.ranges.get(botId);
  if (!s) return `• Sizing Range: no ${botId} trade opened in the last ${SIZING_RANGE_DAYS}d`;
  const span = s.min === s.max ? `$${s.min.toFixed(2)}` : `$${s.min.toFixed(2)}–$${s.max.toFixed(2)}`;
  return `• Sizing Range: ${span} (opened last ${SIZING_RANGE_DAYS}d, n=${s.n})`;
}

/** Dollar figure for a balance. Sign LEADS on a negative — the same rule `fmt` follows since 2026-11-13. */
const usdBalance = (n: number) => `${n < 0 ? "−" : ""}$${Math.abs(n).toFixed(2)}`;

/**
 * The C-200 cash/net-worth line, PURE (2026-11-19 self-audit).
 *
 * The defect this closes: the line was
 *   `$${cmpBankroll ? Math.max(0, cmpBankroll.cashBalance).toFixed(2) : "0.00"} | … $${totalCmpCapital.toFixed(2)}`
 * with `totalCmpCapital = cmpBankroll ? principal + pnl : 0`. Two lies came out of that:
 *
 *  (a) NO ROW printed "$0.00 | $0.00". `bankrolls.find(botId === "BANKROLL_200")` returning
 *      nothing (a renamed/absent bot id — the fleet already carries a third row, ML_LANE)
 *      rendered the compounding book as an empty account, which is the one reading a
 *      reader must never get from a missing measurement. Every other line in this file
 *      says UNMEASURED / UNAVAILABLE / NEVER in that case; this one said zero.
 *  (b) NEGATIVE CASH printed "$0.00". `Math.max(0, …)` clamped an overdrawn ledger to
 *      flat. That is precisely the state the ledger invariant above exists to catch, and
 *      it cannot be caught downstream: the note compares cashBalance against
 *      principal + realized − open notional, which goes negative with it, so the gap
 *      stays small while the printed cash says $0.00. An overdraft and a closed account
 *      read identically.
 *
 * Live 2026-11-19 12:50Z the healthy path renders byte-identically: `Available Cash:
 * $6993.96 | Current Net Worth: $7023.94`. The two failure paths are pinned by tests.
 */
export type BankrollSnapshot = { cashBalance: number; principal: number };

export function bankrollLine(b: BankrollSnapshot | undefined, totalPnl: number, basisNote = ""): string {
  if (!b) {
    return (
      "• ⚠️ Available Cash: UNMEASURED — no BotBankroll row for BANKROLL_200 (this is NOT a $0.00 balance)" +
      " | Current Net Worth: UNAVAILABLE for the same reason"
    );
  }
  const net = b.principal + totalPnl;
  if (b.cashBalance < 0) {
    return (
      `• ⚠️ Available Cash: ${usdBalance(b.cashBalance)} — NEGATIVE: the paper ledger is overdrawn (not a $0.00 balance)` +
      ` | Current Net Worth: ${usdBalance(net)}${basisNote}`
    );
  }
  return `• Available Cash: ${usdBalance(b.cashBalance)} | Current Net Worth: ${usdBalance(net)}${basisNote}`;
}

/** Local calendar date (YYYY-MM-DD) — the label is the day the report covers. */
function localDate(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/**
 * Local HH:MM. A count that is only true up to the moment it ran has to say so — the report's
 * header names a calendar day (00:00 → 24:00), and the 22:00 run can never contain the last two
 * hours of it. Measured 2026-10-28: the day closed with 1,011 decisions but the 22:00 report could
 * only see 976 of them, with nothing on the line to say which window the number described.
 */
function localHm(d: Date): string {
  return d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false });
}

/**
 * One rule decision, one sentence — on the READ side.
 *
 * The writer stopped storing a reason once per field it touched on 2026-10-28 (05836b2), but the
 * rows written before that still hold the repeats, and this report trusts whatever string it finds.
 * Live: v69 stored its reason twice (583 chars), v68 five times (1,477), v29 twenty (2,577). The
 * 10-28 report printed v69's sentence in the "Rule changes" bullet AND again in "Top lesson" —
 * 1,166 of ~4,100 characters — because both lines read `c.reason` verbatim.
 *
 * Collapse exact duplicate " | "-separated segments here rather than rewriting history: every
 * distinct reason survives, in first-seen order, and the text itself is untouched.
 */
export function oneReason(reason: string): string {
  return dedupeProposalText(String(reason ?? "").split(" | "));
}

/**
 * Drop a rule reason's OWN leading version token, because the caller already prints one.
 *
 * 2026-11-04 (self-audit): the "Rule changes" bullet renders `v${version}: ${reason}` — but 14 of
 * the 70 stored reasons already open with their own version ("v71: the band map was lane-blind",
 * "v64 (user-approved 2026-10-20): give STANDARD the open-position..."), so the bullet printed the
 * version twice. Live on the 11-03 dry run: "v71: v71: the band map was lane-blind". The token is
 * stripped ONLY when it names the row's own version: v69's reason opens "v68 gave the same 1.5x
 * up-weight" and v70's opens "v66's standard stale exit recycles capital" — those are references to
 * an EARLIER version and must survive verbatim, so a version-blind regex would corrupt them.
 */
export function withoutOwnVersion(reason: string, version: number | string): string {
  const text = String(reason ?? "");
  const stripped = text.replace(new RegExp(`^\\s*v${String(version)}(?![0-9])\\s*:?\\s*`), "");
  // Never hand back an empty reason (a bare "v71:" row would otherwise erase the sentence).
  return stripped.trim().length > 0 ? stripped : text;
}

export type { Payoff } from "./payoff";

/**
 * 2026-10-28 (self-audit, prereg Part C): the EOD report printed "Win Rate: 63.5%" with no
 * population, no clock and no payoff companions, directly under a header that says the report covers
 * one calendar day — so a LIFETIME figure read as today's. That is the exact reporting defect that
 * turned a deliberate shift toward higher-payoff positions into "a large drop in wins": win rate fell
 * 71.7% (Jul) -> 41.2% (Oct) while ROI rose to the best month in the series, because average win went
 * $6.67 -> $23.30 against average loss -$9.05 -> -$12.80.
 *
 * 2026-11-03 (winrate-payoff-companion-reporting): the companions are no longer a SECOND line that a
 * reader could skip. They ride on the win-rate line itself via payoffCompanionText, and the
 * arithmetic moved to src/lib/payoff.ts — the same function the dashboard home, the rule-change
 * evidence and the fact sheet use, so the four surfaces cannot drift into different populations.
 */
export function payoffStats(
  rows: {
    realizedPnl: number | null;
    simulatedPositionSize: number;
    closedAt: Date | null;
    resolvedAt: Date | null;
    // 2026-12-06 (Phase 0b of the two-$1,500-lane plan): payoff and win-rate must be fill-aware.
    // bookedPnl() returns 0 for a leg the resolver proved was never a position; without this the
    // EOD's win rate and payoff companions counted legs we never bought as if they were outcomes.
    fillStatus?: string | null;
  }[]
): Payoff {
  // 2026-12-07 (self-audit): EXCLUDE legs the resolver proved were never positions, rather than
  // scoring them at 0. The 2026-12-06 Phase 0b fix changed the numerator (bookedPnl) but left the
  // POPULATION intact, and payoffSummary counts a 0-PnL row as a NON-win and charges its stake to
  // `cost` — so 908 never-bought C-200 legs turned into 908 losses and $14,059.85 of phantom cost.
  // Measured on live data: win rate 39.23% (raw) -> 34.96% (zeroed) -> 47.99% (excluded, the
  // population that is actually "settled legs we held"); ROI 12.84% -> 7.92% -> 12.84%.
  const kept = rows.filter((t) => !isUnfilledLeg(t));
  return payoffSummary(
    kept.map((t) => ({
      pnl: bookedPnl(t, t.realizedPnl ?? 0),
      stake: t.simulatedPositionSize ?? 0,
      at: t.closedAt ?? t.resolvedAt,
    }))
  );
}

/**
 * The win rate WITH its clock, population, level and payoff companions, on ONE line (prereg Part C).
 * A caller cannot print the rate without them, because this is the only thing that renders one.
 */
export function winRateLine(
  p: Payoff,
  openCount: number,
  excludedUnfilled = 0,
  openUnfilled = 0,
  noVerdict = 0
): string {
  const rate = p.n ? `• Win Rate: ${(p.winRate * 100).toFixed(1)}%` : "• Win Rate: undefined";
  const basis = payoffCompanionText(p, localDate);
  // 2026-12-07: a fill-aware population is not the whole settled book, so say which legs are absent
  // rather than letting a reader assume n is every leg that settled.
  const excl = excludedUnfilled > 0
    ? ` | ${excludedUnfilled.toLocaleString("en-US")} settled leg(s) EXCLUDED — resolved as never filled, so not a position and not an outcome`
    : "";
  // 2027-01-01 self-audit (Lane B — printed population only, no number hidden): the clause above
  // names the legs the resolver PROVED never filled, which invites the reader to assume every
  // leg left inside n was resolved as filled. It was not. isUnfilledLeg() excludes only
  // fillStatus === 'unfilled', so a leg with fillStatus NULL — the resolver never saw it, because
  // it only adjudicates intents present in data/c200-printthrough.jsonl (started 2026-10-28) —
  // is counted as a position by default. Measured on the live DB 2027-01-01 06:5x: C-200 settled
  // legs = 1,092 unfilled (excluded) + 579 filled + 2,047 with NO fill verdict, against a printed
  // n of 2,626 — i.e. 78% of the population the win rate is computed on carries no verdict at
  // all. The note prints only when the lane HAS verdicts (p.n - noVerdict > 0 or an exclusion
  // was made): a lane where nothing is stamped (STANDARD, 10,352/10,352 unstamped by design —
  // the STANDARD fill-aware booking is a deferred Lane A, drafts/standard-fill-aware-booking-
  // 20261112.md) is not misread as fill-adjudicated, and printing it there would be a daily
  // restatement of that deferral rather than a label repair.
  const noVerdictNote = noVerdict > 0 && (p.n - noVerdict > 0 || excludedUnfilled > 0)
    ? ` | of the ${p.n.toLocaleString("en-US")} counted, ${noVerdict.toLocaleString("en-US")} carry NO fill verdict (fillStatus null — the resolver never saw the leg) and are counted as positions by default`
    : "";
  // 2026-12-18 self-audit (Lane B — printed population only, no number hidden): `openCount` is now
  // POSITIONS (fillStatus <> 'unfilled'), because this very line calls an unfilled leg "not a
  // position". The unfilled open legs are still printed beside it so the booked open book stays
  // visible: live 2026-12-18 06:5x C-200 read 10 status='open' rows of which 6 ($42.17 of $59.33
  // open notional, incl. the $20 dota2 leg) were proven never filled.
  const openExcl = openUnfilled > 0
    ? ` (+${openUnfilled} open leg(s) proven never filled — NOT positions)`
    : "";
  return (
    `${rate} (${basis})${excl}${noVerdictNote} | Open Positions: ${openCount}${openExcl}` +
    ` — win rate alone cannot separate payoff from decay; the three beside it can`
  );
}

export async function generateDailyReport(
  opts: { dryRun?: boolean } = {}
): Promise<{ id: string; summary: string; sent: boolean }> {
  const now = new Date();
  const dayOffset = reportDayOffset(now);
  const { start: dayStart, end: dayEnd } = dayWindow(dayOffset, now);
  const date = localDate(dayStart);
  // False on the normal 22:00 run: the reported day still has its last hours to come, so every
  // count scoped to [dayStart, dayEnd) is a partial day and says so on the line.
  const dayElapsed = now >= dayEnd;

  // Carry-over slice of the previous day that ran after its own report:
  // [previous report, dayStart). No previous report ⇒ nothing to carry.
  const prevReport = await prisma.dailyReport.findFirst({ orderBy: { createdAt: "desc" } });
  const tailStart =
    prevReport?.createdAt && prevReport.createdAt < dayStart ? prevReport.createdAt : dayStart;

  const [openTrades, finishedFetched, decisionsToday, ruleChangesToday, allFinished, bankrolls] =
    await Promise.all([
      // 2026-10-28 (self-audit): isDemo=false. Without it the printed "Open Positions" counted 18
      // seeded demo rows (487 shown, 469 real), and any demo row would have entered lifetime PnL and
      // win rate. Every other read script in the repo already scopes on isDemo=0; the EOD report was
      // the only instrument that did not.
      prisma.paperTrade.findMany({ where: { status: "open", isDemo: false } }),
      // Fetched from tailStart so one query serves both the reported day and the
      // carry-over slice; bucketing happens in JS because Prisma cannot express
      // `closedAt ?? resolvedAt` in a where clause.
      prisma.paperTrade.findMany({
        where: {
          status: { in: ["closed", "resolved"] },
          // 2026-11-20 self-audit: this read — the one behind `PnL Today`, the day's
          // resolved count and the carry-over tail — carried NO population filter, while
          // every sibling read in this Promise.all (open positions, lifetime totals,
          // decisions) scopes on isDemo=false. A demo row settling on a reported day
          // would therefore enter the day's PnL and the "best of N resolved today" count
          // with nothing on the line to say so. Live effect today: none — measured
          // 2026-11-20, `select isDemo,count(*) from PaperTrade group by isDemo` returns
          // one row (isDemo=0, 13,332), so this is a guard, not a correction. It is the
          // same class the 2026-10-28 note above measured on Open Positions (487 shown /
          // 469 real, 18 seeded demo rows), and the two reads must not disagree about
          // which book they describe.
          isDemo: false,
          // TR-15 (2026-09-03): include early-exit trades — realized PnL books
          // at closedAt (resolvedAt NULL), so a resolvedAt-only filter under-
          // stated "today" for both bots on exit-bleed days.
          OR: [{ resolvedAt: { gte: tailStart } }, { closedAt: { gte: tailStart } }],
        },
      }),
      // 2026-10-29 (self-audit): the day's own CEILING. Both of these reads carried `gte: dayStart`
      // alone, so "today" was really "midnight onward": a run after midnight swept the next day's
      // rows into the reported day, and the same rows were then counted AGAIN in their own day's
      // report. Measured on the 10-28 dry run at 06:50 on 10-29: "Signals today: 1071 (copy 16 /
      // watch 0 / skip 1055)" against 1011 decisions that actually fall inside 10-28 (copy 11 /
      // watch 0 / skip 1000) — 60 phantom rows, all of 10-29. The catch-up chain
      // (copybot-eod-catchup.sh) re-runs report:daily by design, so this was not hypothetical.
      // isDemo: false on the journal for the same reason the open-position read needed it — 24
      // seeded demo decisions exist and none of them are signals we acted on.
      prisma.decisionJournal.findMany({
        where: { createdAt: { gte: dayStart, lt: dayEnd }, isDemo: false },
      }),
      prisma.ruleChange.findMany({
        where: { createdAt: { gte: dayStart, lt: dayEnd } },
        include: { newRuleSet: true },
      }),
      // v52 (tuning review #19 rec 3, user-approved 2026-09-08): lifetime
      // totals must include early-exit 'closed' rows — realized PnL books at
      // closedAt (resolvedAt NULL), so a resolved-only filter overstated C-200
      // EOD net worth (~$960: its closed-at-a-loss early exits were missing)
      // and understated STANDARD (~$1,082: its closed winners were missing).
      prisma.paperTrade.findMany({ where: { status: { in: ["resolved", "closed"] }, isDemo: false } }),
      prisma.botBankroll.findMany(),
    ]);

  // Calendar-day bucket and the carry-over tail, both on the ladder's rule
  // (closedAt ?? resolvedAt). Nothing later in this report may re-window them.
  const resolvedToday = rowsFinishedIn(finishedFetched, dayStart, dayEnd);
  const tailRows = tailStart < dayStart ? rowsFinishedIn(finishedFetched, tailStart, dayStart) : [];

  const standardOpen = openTrades.filter((t) => t.botId === "STANDARD");
  // kalshi-reprice-92 (2026-09-05, approved): legacy Kalshi rows re-priced off
  // the phantom 0.52 stub (kalshiRealized −$50.70 → −$37.99, breaker floor −$50
  // cleared) — TR-17 venue exclusion lifted, Kalshi re-joins C-200 PnL.
  const compoundOpen = openTrades.filter((t) => t.botId === "BANKROLL_200");

  const stdResolvedToday = resolvedToday.filter((t) => t.botId === "STANDARD");
  const cmpResolvedToday = resolvedToday.filter((t) => t.botId === "BANKROLL_200");

  const stdFinished = allFinished.filter((t) => t.botId === "STANDARD");
  const cmpFinished = allFinished.filter((t) => t.botId === "BANKROLL_200");

  const stdPnlToday = stdResolvedToday.reduce((a, t) => a + bookedPnl(t, t.realizedPnl ?? 0), 0);
  // 2026-11-16 self-audit: this was one anonymous sum of settled realized PLUS the
  // mark-to-market on every open leg, printed as "Total PnL" one line above a Win Rate
  // line whose ROI is realized-only on settled legs. The two cannot be reconciled:
  // live 2026-11-15, STANDARD printed "Total PnL +$8960.15" beside "ROI +8.0% on
  // $115,224" (8.0% x 115,224 = $9,218). The $258 gap is exactly the open-book MTM
  // (-$265.06) — a reader checking the arithmetic had no way to find it. Split the
  // components and name them so both bases are visible on the same line.
  const stdRealized = stdFinished.reduce((a, t) => a + bookedPnl(t, t.realizedPnl ?? 0), 0);
  const stdOpenMtm = standardOpen.reduce((a, t) => a + t.unrealizedPnl, 0);
  const stdTotalPnl = stdRealized + stdOpenMtm;
  // 2026-12-18 self-audit (Lane B): the open-book COUNTS below were `standardOpen.length` /
  // `compoundOpen.length` = every status='open' row, while the same report calls a leg the
  // resolver stamped fillStatus='unfilled' "not a position and not an outcome" (settled side).
  // Split positions from never-filled legs so "Open Positions" cannot count a leg it just said
  // is not one. Live 2026-12-18 06:5x: C-200 10 open rows = 4 positions ($17.16) + 6 unfilled
  // ($42.17); STANDARD 291 = 291 positions + 0 unfilled.
  const stdOpenUnfilled = standardOpen.filter((t) => isUnfilledLeg(t)).length;
  const cmpOpenUnfilled = compoundOpen.filter((t) => isUnfilledLeg(t)).length;
  const stdOpenPositions = standardOpen.length - stdOpenUnfilled;
  const cmpOpenPositions = compoundOpen.length - cmpOpenUnfilled;
  const stdPayoff = payoffStats(stdFinished);
  const cmpPayoff = payoffStats(cmpFinished);
  // Win rate and its companions now share one source, so the printed rate cannot drift from the
  // payoff printed beside it (prereg Part C, 2026-10-28).
  const stdWinRate = stdPayoff.winRate;

  const cmpPnlToday = cmpResolvedToday.reduce((a, t) => a + bookedPnl(t, t.realizedPnl ?? 0), 0);
  const cmpRealized = cmpFinished.reduce((a, t) => a + bookedPnl(t, t.realizedPnl ?? 0), 0);
  const cmpOpenMtm = compoundOpen.reduce((a, t) => a + t.unrealizedPnl, 0);
  const cmpTotalPnl = cmpRealized + cmpOpenMtm;
  // 2026-12-13 self-audit (Lane B — basis, no number changed): `cmpRealized` books 0 for every leg
  // the resolver proved never filled (bookedPnl), and the copy-cost block in the SAME report sums
  // RAW realizedPnl and calls it "lifetime C-200 PnL" (src/lib/copy-cost.ts:299 -> :426). Measured
  // on the live book: raw $5,141.02 vs booked $2,843.95 over the identical settled population, the
  // gap being 974 unfilled legs carrying +$2,297.07 — i.e. 45% of the larger figure is PnL on
  // positions that never existed, and neither line said which basis it was on. Both are legitimate
  // reads (unfilled legs are not positions; the raw sum is the ledger as booked), so the fix states
  // the difference instead of moving either number.
  const cmpRawRealized = cmpFinished.reduce((a, t) => a + (t.realizedPnl ?? 0), 0);
  const cmpUnfilledLegs = cmpFinished.filter((t) => isUnfilledLeg(t));
  const cmpUnfilledPnl = cmpUnfilledLegs.reduce((a, t) => a + (t.realizedPnl ?? 0), 0);
  const cmpWinRate = cmpPayoff.winRate;

  // Tail totals reported separately so the two bots' day figures stay clean.
  const tailCmp = tailRows.filter((t) => t.botId === "BANKROLL_200").reduce((a, t) => a + bookedPnl(t, t.realizedPnl ?? 0), 0);
  const tailStd = tailRows.filter((t) => t.botId === "STANDARD").reduce((a, t) => a + bookedPnl(t, t.realizedPnl ?? 0), 0);

  const cmpBankroll = bankrolls.find((b) => b.botId === "BANKROLL_200");

  // Bankroll ledger invariant: cash should equal principal + realized − open
  // notional. Surface drift so accounting bugs show up in the daily report.
  let ledgerNote: string | undefined;
  if (cmpBankroll) {
    const openNotional = compoundOpen.reduce((a, t) => a + t.simulatedPositionSize, 0);
    const expectedCash = cmpBankroll.principal + (cmpBankroll.realizedPnl ?? 0) - openNotional;
    const cashGap = Math.round((cmpBankroll.cashBalance - expectedCash) * 100) / 100;
    if (Math.abs(cashGap) > 5) {
      ledgerNote = `• ⚠️ BANKROLL_200 cash ledger off by $${cashGap.toFixed(2)} vs paper-trade ledger (run reconcile-bankroll)`;
    }
  }

  const copied = decisionsToday.filter((d) => d.decision === "paper_copy").length;
  const watched = decisionsToday.filter((d) => d.decision === "watchlist").length;
  const skipped = decisionsToday.filter((d) => d.decision === "skip").length;

  // 2026-09-15 tuning review #26 rec 5 (user-approved): STANDARD's book is 73.3%
  // of open rows / 69.1% of open cost in legacy duplicate stacks — a
  // (wallet, market, outcome) group can hold a dozen rows from the July
  // accumulation era, so one stack can look like edge. Report the day both ways
  // and name the biggest stack when it dominates. A day row counts as "stacked"
  // when its key holds more than one row in the STANDARD book (open or finished)
  // — the group, not an "open twin", is what makes it a stack; the review's
  // verify line reconciles against whichever figure is printed (day − stacked).
  const stackKey = (t: { walletAddress: string; marketId: string; outcome: string }) =>
    `${t.walletAddress}|${t.marketId}|${t.outcome}`;
  const bookKeyCounts = new Map<string, number>();
  for (const t of [...standardOpen, ...stdFinished]) {
    const k = stackKey(t);
    bookKeyCounts.set(k, (bookKeyCounts.get(k) ?? 0) + 1);
  }
  const isStack = (t: { walletAddress: string; marketId: string; outcome: string }) =>
    (bookKeyCounts.get(stackKey(t)) ?? 0) > 1;
  const stackedDayRows = stdResolvedToday.filter(isStack);
  const stackedDayPnl = stackedDayRows.reduce((a, t) => a + bookedPnl(t, t.realizedPnl ?? 0), 0);
  const stdNetOfStacks = stdPnlToday - stackedDayPnl;
  const byStackKey = new Map<string, number>();
  for (const t of stdResolvedToday.filter(isStack)) {
    const k = stackKey(t);
    byStackKey.set(k, (byStackKey.get(k) ?? 0) + bookedPnl(t, t.realizedPnl ?? 0));
  }
  const largestStack = [...byStackKey.entries()].sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))[0];
  const largestStackShare = largestStack && stdPnlToday !== 0 ? Math.abs(largestStack[1] / stdPnlToday) : 0;

  const best = [...stdResolvedToday].sort((a, b) => bookedPnl(b, b.realizedPnl ?? 0) - bookedPnl(a, a.realizedPnl ?? 0))[0];
  // 2026-12-29 self-audit (Lane B — label only). The populated branch names its lane
  // ("STANDARD, best of N resolved today"); the EMPTY branch said "Best trade: none
  // resolved today", dropping the lane AND the other lane. Live 2026-12-28: STANDARD
  // had 0 resolved and C-200 had 13 (best +$6.58, filled NBA RAPTORS leg), so the EOD
  // printed "none resolved today" on a day with 13 resolutions. Say the lane and count
  // the other one.
  const bestCmp = [...cmpResolvedToday].sort((a, b) => bookedPnl(b, b.realizedPnl ?? 0) - bookedPnl(a, a.realizedPnl ?? 0))[0];
  // (a `worst` twin was computed here and never printed anywhere — removed
  // 2026-11-13 so the line a reader trusts is not sitting next to dead code)

  // Wallet performance today (Standard strategy used for benchmarks)
  const byWallet = new Map<string, number>();
  for (const t of stdResolvedToday) {
    byWallet.set(t.walletAddress, (byWallet.get(t.walletAddress) ?? 0) + bookedPnl(t, t.realizedPnl ?? 0));
  }
  const walletsSorted = [...byWallet.entries()].sort((a, b) => b[1] - a[1]);
  const bestWallets = walletsSorted.slice(0, 3).map(([a, p]) => ({ address: a, pnl: p }));
  const worstWallets = walletsSorted.slice(-3).reverse().map(([a, p]) => ({ address: a, pnl: p }));

  const bench = await computeBenchmarks();
  // MATCHED BASIS (2026-10-29, label-integrity-bot-vs-blind-bases): the verdict compares
  // like with like -- the copy decisions priced hold-to-resolution (OUTCOME) against blind
  // copy on the same formula and the same flat stake. The exit book is printed below,
  // labelled, and is NOT part of this verdict: it answers a different question (what our
  // exits earned).
  const beatBlind = beatBlindOnMatchedBasis(bench);

  // polycopy-edge-cost-pair (2026-09-23): the report quoted realized PnL as if
  // our modelled fill were free. It is not — the booked entry is a QUOTE read at
  // scoring time and lands BELOW the wallet's own fill on C-200 (measured
  // −3.03%/leg lifetime, 2026-09-23), the opposite sign a real copier sees. Both
  // numbers are printed on the same legs so neither can be read alone.
  // Measurement only: no threshold, rule, sizing or gate consumes this.
  const edgeCost = await computeEdgeCostSnapshot(now);
  const edgeBlock = edgeCostLines(edgeCost);

  // 2026-11-04 (self-audit): the lesson used to BE the rule reason — `oneReason(c.reason)` — so a
  // day with a rule change printed the same 245-char sentence twice, once under "Rule changes" and
  // again under "Top lesson" (the exact defect the 10-28 note above describes, which only collapsed
  // repeats WITHIN one string). The rule bullet is the place that sentence lives; this line points
  // at it. Filter read is unchanged and still printed on days with no rule change.
  const lesson =
    ruleChangesToday.length > 0
      ? `the rule change above (v${ruleChangesToday[0].newRuleSet.version}) is the day's lesson — its evidence is on that line, not restated here`
      : bench.avoidedLosers > bench.missedWinners
        ? "Filtering is avoiding more losers than it misses winners — filters are earning their keep"
        : "Watch for missed winners — filters may be too strict";

  // 2026-11-13 self-audit: `fmt` printed the sign AFTER the dollar sign — live
  // 2026-11-12 report read "PnL Today: $-9.00" and "Best trade: ... $-9.00" — so
  // the one number a reader parses at a glance was malformed on every losing
  // lane. Sign now leads: "−$9.00". Zero still prints without a sign.
  const fmt = (n: number) => `${n > 0 ? "+" : n < 0 ? "−" : ""}$${Math.abs(n).toFixed(2)}`;
  // A value printed AFTER a literal "−" must not carry its own sign: `fmt(-24.4)` there read
  // "day +$93.22 − $-24.40" (2026-11-11 report), a double negative in an arithmetic line the
  // reader is invited to check. Parenthesise, don't strip, so the sign of the subtracted term
  // stays visible: "− (−$24.40)".
  const fmtSub = (n: number) => (n < 0 ? `(−$${Math.abs(n).toFixed(2)})` : fmt(n));
  // A stake is not a signed number: `fmt` would print "$121,712.42 staked" as "+$121712.42 staked".
  const usd = (n: number) => `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const short = (a: string) => `${a.slice(0, 6)}…${a.slice(-4)}`;
  // Built here, not beside its inputs (~line 910), because fmt/fmtSub are declared in this block.
  const cmpBasisNote =
    cmpUnfilledLegs.length > 0 && Math.abs(cmpRawRealized - cmpRealized) >= 0.005
      ? ` — settled realized is FILL-AWARE: ${fmt(cmpUnfilledPnl)} booked on ${cmpUnfilledLegs.length.toLocaleString("en-US")} leg(s) the resolver proved never filled is NOT in it (raw ledger sum ${fmt(cmpRawRealized)} — the figure the edge block below quotes as lifetime PnL)`
      : "";
  // 2026-12-16 self-audit (Lane B — basis/label only, no number or ledger write touched).
  // The bankroll line printed `Available Cash: $7065.76 | Current Net Worth: $4800.41` — cash
  // ABOVE net worth by $2,297.07, with no explanation. The stored cashBalance is the RAW ledger
  // balance (principal 1900 + raw realized 5197.14 − open notional 58.90 = 7038.24, verified on
  // live DB 2026-12-16), i.e. it carries the $2,297.07 booked on 987 settled legs the resolver
  // proved never filled; Current Net Worth is principal + fill-aware totalPnl (excludes them).
  // Both bases are legitimate; printing them side by side unlabelled reads as an impossible
  // account. Name the basis the same way the PnL line above already does (cmpBasisNote).
  const cmpCashBasisNote =
    cmpUnfilledLegs.length > 0 && Math.abs(cmpRawRealized - cmpRealized) >= 0.005
      ? ` — Available Cash is the stored ledger balance (RAW realized basis, carries ${fmt(cmpUnfilledPnl)} booked on ` +
        `${cmpUnfilledLegs.length.toLocaleString("en-US")} leg(s) the resolver proved never filled); Current Net Worth is fill-aware`
      : "";
  // Derived, not hardcoded (2026-10-21 self-audit — see observedSizingRanges).
  const sizingRanges = await observedSizingRanges(now);
  const walletScan = await walletScanLine(now);
  const heartbeat = await instrumentHeartbeat(now);
  // 2026-12-31 self-audit: the dashboard build on :3013 vs the repo's dashboard sources.
  const dashboardBuild = dashboardBuildText(readDashboardBuild(), now);
  // 2026-11-15 (card research-source-silent-death): the sentiment layer's supply had no
  // liveness surface at all. `quiver_congress_trade` had been silent 70 days and
  // `govinfo_fr_notice` had written 1,210 rows of pure 0.0 — both invisible, because every
  // surface printed ROW counts. This line answers "is it still arriving, and can it move a
  // number at all", and it prints a LOUD failure if the read itself fails.
  const researchSupply = await researchLivenessLine(now);

  // Day-scoped figures carry the cut themselves, not only in the header: on 2026-11-24 the 22:00
  // "PnL Today -$49.77" read as a settled day while the day's remaining 2h later added -$9.92.
  const dayCut = dayElapsed ? "" : ` — ⚠️ day-to-date to ${localHm(now)}`;

  const summary = [
    `**📊 CopyBot Comparative EOD Report — ${date}**`,
    // 2026-11-25 self-audit (Lane B — label only, no figure, window or rule touched).
    //
    // The 2026-10-28 repair admitted the cut on the SIGNALS line and left the header asserting a
    // full day, so the two lines in the SAME report disagreed: the top said "00:00 → 24:00" while
    // one line 20 rows lower said "counted 00:00→22:00". The scheduled run is 22:00, i.e. always
    // dayOffset=0 and dayElapsed=false, so this is the NORMAL path, not an edge case.
    //
    // MEASURED (same date, same code, two runs — the stored 2026-11-24 row written at 22:00 vs a
    // complete-day read at 2026-11-25 06:5x): C-200 `PnL Today` -$49.77 -> -$59.69, open legs
    // 12 -> 24, STANDARD open legs 381 -> 384, signals 611 -> 669, copies 33 -> 36. STANDARD PnL
    // happened to land on the same -$9.71, which is exactly why one comparison is not evidence:
    // the seed numbers moved on 3 of 5 and the stored row keeps the 22:00 values forever (the
    // upsert would correct it, but only a pre-noon run does, and there is none on schedule).
    // So the cut is stated where the window is stated.
    dayElapsed
      ? `_${date} 00:00 → 24:00 local · calendar day (closedAt ?? resolvedAt)${dayOffset < 0 ? " — day that just ended" : ""}_`
      : `_${date} 00:00 → ${localHm(now)} local — ⚠️ REPORTED AT ${localHm(now)}, BEFORE THE DAY ENDED: every figure scoped to this day (PnL Today, open legs, resolved-today counts, signals) is DAY-TO-DATE, and the rest of ${date} is NOT in it · calendar day (closedAt ?? resolvedAt)_`,
    ``, 
    `**🤖 STANDARD Bot (Infinite Pool):**`,
    `• PnL Today: ${fmt(stdPnlToday)} | Total PnL: ${fmt(stdTotalPnl)} = settled realized ${fmt(stdRealized)} + open MTM ${fmt(stdOpenMtm)} (${standardOpen.length} open legs; the ROI below is realized-only, so Total PnL is NOT ROI x cost)${dayCut}`,
    winRateLine(stdPayoff, stdOpenPositions, stdFinished.filter((t) => isUnfilledLeg(t)).length, stdOpenUnfilled, stdFinished.filter((t) => !isUnfilledLeg(t) && !t.fillStatus).length),
    // 2026-12-22 (rec-fec1bfe73fd5, Lane B): the win rate printed above is a MIX statistic - it falls
    // when the book simply buys cheaper claims (mean entry price 0.527 -> 0.427 while excess stayed
    // inside +/-3pp). This line prints the rate against the price paid, per band, plus an equal-weight
    // band-mix comparator, so the number cannot be read without its break-even.
    // 2026-12-23 (self-audit, Lane B): HOLD-TO-SETTLEMENT legs only. The first cut ran on
    // closed|resolved together, and 7,369 of STANDARD's 10,289 legs (1,563 of C-200's 2,564) are
    // early exits where a win is a profitable sale, not a 0/1 settlement: C-200's closed legs read
    // -7.9pp excess yet book +$1,569.53. Printed excess was therefore a function of the exit mix -
    // it read STANDARD +2.0pp / C-200 -0.3pp against +11.0pp / +8.5pp on the settled population.
    priceExcessLine(stdFinished.filter((t) => t.status === "resolved" && !isUnfilledLeg(t)).map((t) => ({ pnl: bookedPnl(t, t.realizedPnl ?? 0), entryPrice: t.entryPrice })), "STANDARD break-even check", stdFinished.filter((t) => t.status === "closed" && !isUnfilledLeg(t)).length),
    sizingRangeLine("STANDARD", sizingRanges),
    `• Net of legacy duplicate stacks: ${fmt(stdNetOfStacks)} (day ${fmt(stdPnlToday)} − ${fmtSub(stackedDayPnl)} from ${stackedDayRows.length} stacked row${stackedDayRows.length === 1 ? "" : "s"}; stack = key with >1 row in the book)`,
    largestStack && largestStackShare > 0.5
      ? `• ⚠️ Largest single stack ${fmt(largestStack[1])} = ${(largestStackShare * 100).toFixed(0)}% of the day's STANDARD PnL (${largestStack[0].split("|")[1]}) — do not read it as edge`
      : undefined,
    ``,
    `**⚖️ BANKROLL_200 Bot (Compounding Pool):**`,
    `• PnL Today: ${fmt(cmpPnlToday)} | Total PnL: ${fmt(cmpTotalPnl)} = settled realized ${fmt(cmpRealized)} + open MTM ${fmt(cmpOpenMtm)} (${compoundOpen.length} open leg(s): ${cmpOpenPositions} position(s) + ${cmpOpenUnfilled} unfilled, proven never filled)${cmpBasisNote}${dayCut}`,
    winRateLine(cmpPayoff, cmpOpenPositions, cmpFinished.filter((t) => isUnfilledLeg(t)).length, cmpOpenUnfilled, cmpFinished.filter((t) => !isUnfilledLeg(t) && !t.fillStatus).length),
    priceExcessLine(cmpFinished.filter((t) => t.status === "resolved" && !isUnfilledLeg(t)).map((t) => ({ pnl: bookedPnl(t, t.realizedPnl ?? 0), entryPrice: t.entryPrice })), "C-200 break-even check", cmpFinished.filter((t) => t.status === "closed" && !isUnfilledLeg(t)).length),
    sizingRangeLine("BANKROLL_200", sizingRanges),
    bankrollLine(cmpBankroll, cmpTotalPnl, cmpCashBasisNote),
    ledgerNote,
    ...(edgeBlock.length ? [``, ...edgeBlock] : []),
    ``,
    `**System Activity:**`,
    // 2026-11-22 self-audit (Lane B, label only — no number, rule or threshold touched): the
    // bucket printed as "watch" is the journal's `watchlist` decision, and that word means two
    // different things in this report family. `watchlist` is a SCORE BAND, not a wallet status:
    // src/lib/scoring/trade.ts:417 sets it when `copyScore >= rules.watchlistScore` but under the
    // copy bar (reasons: "Interesting but below copy threshold"), and scripts/score-trades.ts
    // additionally RE-LABELS a would-be paper_copy as watchlist when a cap or risk gate refuses it.
    // The bar is the ACTIVE RuleSet's value, which is not the 45 in src/lib/rules.ts defaults:
    // measured v73 = 35 (DB RuleSet.rulesJson), so the printed line names the bar's SOURCE rather
    // than a number that would go stale the next time the threshold moves.
    // Measured on the live DB. The 2026-11-21 report (local calendar day, isDemo=0) printed
    // "copy 50 / watch 2 / skip 1114", and the journal for that same window returns:
    //   watchlist rows                     2   — BOTH from wallets whose STATUS is track
    //   decisions by watch-STATUS wallets  168 — every one journaled `skip`
    // so the number printed as "watch" was 2 rows that had nothing to do with watched wallets,
    // while 168 signals actually came from them. 7d (isDemo=0, to 2026-11-22 07:20) the same
    // asymmetry holds: watchlist rows 26 (18 watch-status wallets, 8 track), decisions by
    // watch-status wallets 2,724 (skip 2,680 / watchlist 18 / paper_copy 26).
    // The same report's edge/copy-cost block already uses "watch" for the wallet status, so one
    // word carried two populations on consecutive lines. Renamed to "near-miss" with the basis
    // stated on the following line.
    `• Signals today: ${decisionsToday.length} (copy ${copied} / near-miss ${watched} / skip ${skipped})${dayElapsed ? "" : ` — counted 00:00→${localHm(now)} local; the rest of the day is not in this count`}`,
    `  ↳ near-miss = the journal's \`watchlist\` rows: copyScore at/above the active RuleSet's watchlist bar but under the copy bar, plus copy-intended rows a cap or risk gate refused — NOT the count of watch-status wallets`,

    // 2026-11-13 self-audit: this read "Best trade: 0x885f…8ed9 $-9.00" on 2026-11-12 —
    // the day's best STANDARD trade was a LOSS, because the day had exactly ONE
    // resolved STANDARD trade. "Best" over a sample of one is arithmetically right and
    // reads as a winner; the population and the lane were both unstated. Name them.
    best
      ? `• Best trade (STANDARD, best of ${stdResolvedToday.length} resolved today): ${short(best.walletAddress)} ${fmt(best.realizedPnl ?? 0)} on ${best.marketId}`
      : `• Best trade: no STANDARD trade resolved today` +
        (bestCmp
          ? ` (C-200 resolved ${cmpResolvedToday.length} today — best ${short(bestCmp.walletAddress)} ${fmt(bookedPnl(bestCmp, bestCmp.realizedPnl ?? 0))} on ${bestCmp.marketId})`
          : ` (C-200 resolved none either)`),
    `• Bot vs blind copy (matched basis: hold to resolution, flat $10 both sides): ${beatBlind ? "✅ bot beat blind copying" : "⚠️ blind copy did better"} per dollar staked — copied decisions ${(bench.botFilteredOutcome.roi * 100).toFixed(2)}% of ${usd(bench.botFilteredOutcome.totalCost)} (n=${bench.botFilteredOutcome.resolvedCount} reviewed copies of ${bench.botFilteredOutcome.count}; unreviewed copies are not imputed) vs blind ${(bench.blindCopy.roi * 100).toFixed(2)}% of ${usd(bench.blindCopy.totalCost)} (n=${bench.blindCopy.resolvedCount} of ${bench.blindCopy.count} signals — the reviewed ones)`,
    // 2026-11-24 self-audit: this arm used to be ONE ARBITRARY LEG PER DECISION printed as
    // "settled legs" (11,778 / $129,230.07 / 8.85%) while the book's own census is
    // 13,055 legs / $147,011.65 / 9.88%. Level is now stated on the line (src/lib/decision-aggregates.ts copyLegs).
    // 2026-12-20 self-audit: the population was still RAW — it included the 1,027 never-filled
    // legs (+$2,303.39 phantom, $15,330.76 stake) the same report calls "not a position and not
    // an outcome". copyLegs() now returns POSITIONS only; the line says so (13,841 -> 12,814 legs,
    // 9.51% -> 8.92%).
    `• Book on its own basis (EXIT: early exits count; level=leg, isDemo=0, clock=settled, fill-aware: fillStatus<>'unfilled'): ${(bench.botFiltered.roi * 100).toFixed(2)}% of ${usd(bench.botFiltered.totalCost)} staked, n=${bench.botFiltered.resolvedCount} settled legs — NOT comparable to the blind arm above`,
    // tradememory-deflated-sharpe (APPROVED 2026-10-21, Lane B): the pre-registered
    // decision rule says p >= 0.05 => every ladder/phase claim carries the
    // "not distinguishable from selection" caveat in the report itself. Read from
    // the measured artifact, and say NOT MEASURED if it is missing -- a missing
    // measurement must not read as a clean verdict.
    selectionCaveatLine(),
    ruleChangesToday.length
      ? `• Rule changes: ${ruleChangesToday.length} — ${ruleChangesToday.map((c) => `v${c.newRuleSet.version}: ${withoutOwnVersion(oneReason(c.reason), c.newRuleSet.version)}`).join("; ")}`
      : `• Rule changes: none`,
    `• Top lesson: ${lesson}`,
    walletScan,
    heartbeat,
    dashboardBuild,
    researchSupply,
    driftDecayLine(),
    premiumCalibrationLine(),
    tailRows.length > 0
      ? `• Late tail carried from ${localDate(tailStart)} (booked after its previous report): C-200 ${fmt(tailCmp)} / STANDARD ${fmt(tailStd)} — ${tailRows.length} trades`
      : undefined,
  ]
    .filter((line) => line !== undefined && line !== null)
    .join("\n");

  // Dry run (report-daily.ts --dry-run): build and print the report but touch
  // neither Discord nor the DailyReport table.
  if (opts.dryRun) {
    return { id: "dry-run", summary, sent: false };
  }

  const sent = await sendDiscord(summary);

  const report = await prisma.dailyReport.upsert({
    where: { date },
    create: {
      date,
      paperPnl: Math.round(stdPnlToday * 100) / 100,
      winRate: Math.round(stdWinRate * 1000) / 1000,
      compoundingPnl: Math.round(cmpPnlToday * 100) / 100,
      compoundingWinRate: Math.round(cmpWinRate * 1000) / 1000,
      openPositions: storedOpenPositions(openTrades),
      newSignals: decisionsToday.length,
      copiedSignals: copied,
      watchedSignals: watched,
      skippedSignals: skipped,
      bestWalletsJson: JSON.stringify(bestWallets),
      worstWalletsJson: JSON.stringify(worstWallets),
      ruleChangesJson: JSON.stringify(
        ruleChangesToday.map((c) => ({ version: c.newRuleSet.version, reason: c.reason }))
      ),
      summary,
      sentToDiscord: sent,
    },
    update: {
      paperPnl: Math.round(stdPnlToday * 100) / 100,
      winRate: Math.round(stdWinRate * 1000) / 1000,
      compoundingPnl: Math.round(cmpPnlToday * 100) / 100,
      compoundingWinRate: Math.round(cmpWinRate * 1000) / 1000,
      openPositions: storedOpenPositions(openTrades),
      newSignals: decisionsToday.length,
      copiedSignals: copied,
      watchedSignals: watched,
      skippedSignals: skipped,
      summary,
      sentToDiscord: sent,
    },
  });

  return { id: report.id, summary, sent };
}
