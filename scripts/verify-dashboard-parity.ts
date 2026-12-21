/**
 * verify:dashboard-parity — proves the dashboard refactor (rollup + narrow
 * decision reads) returns the same numbers as the implementations it replaced.
 *
 * The reference implementation encodes the CURRENT contract, including the
 * 2026-09-13 normalised outcome-label comparison (raw === scored every resolved
 * review as a loss). It catches accidental drift, not deliberate semantics
 * changes — update both sides together when the contract moves.
 *
 * Run after any change to: src/lib/pnl-rollup.ts, src/lib/decision-aggregates.ts,
 * src/lib/benchmarks.ts, or the Analytics page's funnel/benchmark sections.
 * It recomputes everything the OLD way (full scans, inline JS) and the NEW way,
 * then diffs. Exit 1 on any mismatch.
 *
 *   npx tsx scripts/verify-dashboard-parity.ts
 */

import { prisma } from "../src/lib/db";
import { computeBenchmarks, type BenchmarkReport } from "../src/lib/benchmarks";
import { copyLegs, decisionCounts, reviewedDecisions } from "../src/lib/decision-aggregates";
import { dailyPnlSeries, hourlyPnlSeries } from "../src/lib/pnl-rollup";
import { computePnl, isUnfilledLeg } from "../src/lib/paper";
import { normalizeOutcomeLabel } from "../src/lib/resolution";

const HYP = 10;
const dayKey = (d: Date) => d.toISOString().slice(0, 10);
let failures = 0;

function check(label: string, ok: boolean, detail = "") {
  if (!ok) failures++;
  console.log(`${ok ? "  ok  " : "  FAIL"} ${label}${detail ? ` — ${detail}` : ""}`);
}

// ───────────────────────── OLD implementations ─────────────────────────

/**
 * The OLD full-scan read, paged.
 *
 * 2026-10-29 (self-audit): this harness could not run at all. A single unpaged
 * `findMany({ include: { observedTrade, paperTrades, outcomeReviews } })` over the whole journal
 * dies in the query engine once the table passes ~300k rows —
 * `Failed to convert rust \`String\` into napi \`string\`` (GenericFailure). DecisionJournal holds
 * 351,277 rows today (measured: take=300,000 ok, take=400,000 fails), so every check after the
 * first one threw and the parity certificate for the narrow-read refactor (05f379e) has been
 * silently unenforced. Paging by id keeps the SAME row set — the arithmetic below is
 * order-independent — without ever asking the driver for one 350k-row result set.
 */
const PARITY_PAGE = 20_000;

async function scanDecisionsOldWay() {
  const out: Awaited<ReturnType<typeof prisma.decisionJournal.findMany<{ include: { observedTrade: true; paperTrades: true; outcomeReviews: true } }>>> = [];
  let cursor: string | undefined;
  for (;;) {
    const page = await prisma.decisionJournal.findMany({
      take: PARITY_PAGE,
      ...(cursor ? { cursor: { id: cursor }, skip: 1 } : {}),
      orderBy: { id: "asc" },
      include: { observedTrade: true, paperTrades: true, outcomeReviews: true },
    });
    out.push(...page);
    if (page.length < PARITY_PAGE) break;
    cursor = page[page.length - 1].id;
  }
  return out;
}

async function oldBenchmarks(): Promise<BenchmarkReport> {
  const decisions = await scanDecisionsOldWay();
  const copyRows: { pnl: number | null; cost?: number | null }[] = [];
  const watchRows: { pnl: number | null; cost?: number | null }[] = [];
  const skipRows: { pnl: number | null; cost?: number | null }[] = [];
  const blindRows: { pnl: number | null; cost?: number | null }[] = [];
  // matched-basis arm (2026-10-29): copies priced like the blind arm (hold to resolution, flat $10)
  const outRows: { pnl: number | null; cost?: number | null }[] = [];
  let missedWinners = 0, avoidedLosers = 0, badCopies = 0, goodSkips = 0, copyLegCount = 0;
  for (const d of decisions) {
    // 2026-12-21 self-audit: decisionCounts() now scopes on isDemo=0 (it counted 24 seeded demo
    // journal rows as real decisions — 18 paper_copy, 6 skip). The reference implementation has to
    // describe the SAME contract as the narrow read, so demo rows drop out of every bucket here.
    if (d.isDemo) continue;
    const review = d.outcomeReviews.find((r) => r.finalOutcome !== null);
    const entry = d.observedTrade.detectedPrice;
    let hypoPnl: number | null = null;
    if (review?.finalOutcome) {
      // normalised (post-2026-09-13 contract): API-cased stored label vs
      // uppercased stored outcome must still compare equal.
      const won = normalizeOutcomeLabel(review.finalOutcome) === normalizeOutcomeLabel(d.observedTrade.outcome);
      hypoPnl = computePnl(entry, won ? 1 : 0, HYP);
    }
    blindRows.push({ pnl: hypoPnl, cost: HYP });
    if (d.decision === "paper_copy") {
      // Leg census, matching src/lib/decision-aggregates.ts copyLegs(): every POSITION leg
      // (fillStatus<>'unfilled', 2026-12-20 self-audit), isDemo=0, and badCopies counted per
      // DECISION net (2026-11-24 self-audit — the reference implementation used to mirror the
      // first-leg-only read it was validating).
      if (!d.isDemo) copyLegCount += d.paperTrades.filter((pt) => !isUnfilledLeg(pt)).length;
      let net = 0;
      let settled = 0;
      for (const pt of d.paperTrades) {
        if (pt.realizedPnl === null) continue;
        if (isUnfilledLeg(pt)) continue;
        if (!d.isDemo) copyRows.push({ pnl: pt.realizedPnl, cost: pt.simulatedPositionSize ?? null });
        net += pt.realizedPnl;
        settled++;
      }
      outRows.push({ pnl: hypoPnl, cost: HYP });
      if (!d.isDemo && settled > 0 && net < 0) badCopies++;
    } else if (d.decision === "watchlist") {
      watchRows.push({ pnl: hypoPnl, cost: HYP });
      if (hypoPnl !== null && hypoPnl > 0) missedWinners++;
      if (hypoPnl !== null && hypoPnl < 0) avoidedLosers++;
    } else {
      skipRows.push({ pnl: hypoPnl, cost: HYP });
      if (hypoPnl !== null && hypoPnl > 0) missedWinners++;
      if (hypoPnl !== null && hypoPnl < 0) { avoidedLosers++; goodSkips++; }
    }
  }
  const bucket = (label: string, rows: { pnl: number | null; cost?: number | null }[], totalCount?: number) => {
    const resolved = rows.filter((r) => r.pnl !== null) as { pnl: number; cost?: number | null }[];
    const total = resolved.reduce((a, r) => a + r.pnl, 0);
    const cost = resolved.reduce((a, r) => a + (r.cost ?? 0), 0);
    const wins = resolved.filter((r) => r.pnl > 0).length;
    return {
      label, count: totalCount ?? rows.length, resolvedCount: resolved.length,
      totalPnl: Math.round(total * 100) / 100,
      winRate: resolved.length ? Math.round((wins / resolved.length) * 1000) / 1000 : 0,
      avgPnl: resolved.length ? Math.round((total / resolved.length) * 100) / 100 : 0,
      totalCost: Math.round(cost * 100) / 100,
      roi: cost > 0 ? Math.round((total / cost) * 10000) / 10000 : 0,
    };
  };
  return {
    botFiltered: bucket("Bot-filtered paper trades", copyRows, copyLegCount),
    botFilteredOutcome: bucket("Bot copy decisions, hold to resolution", outRows),
    blindCopy: bucket("Blind leaderboard copy", blindRows),
    watchlist: bucket("Watchlist (not copied)", watchRows),
    skipped: bucket("Skipped", skipRows),
    missedWinners, avoidedLosers, badCopies, goodSkips,
  };
}

/** Analytics funnel + benchmark cumulative curves, old full-scan way (paged — see scanDecisionsOldWay). */
async function oldAnalytics() {
  const decisions = await scanDecisionsOldWay();
  const funnel = new Map<string, number>();
  let totalNonDemo = 0;
  for (const d of decisions) {
    if (d.isDemo) continue; // decisionCounts() scopes on isDemo=0 (2026-12-21 self-audit)
    totalNonDemo++;
    funnel.set(d.decision, (funnel.get(d.decision) ?? 0) + 1);
  }

  const bench = new Map<string, { day: string; pnl: number }[]>();
  const pushB = (label: string, day: string, pnl: number) => {
    const arr = bench.get(label) ?? [];
    arr.push({ day, pnl });
    bench.set(label, arr);
  };
  for (const d of decisions) {
    const day = dayKey(d.createdAt);
    const review = d.outcomeReviews.find((r) => r.finalOutcome !== null);
    let hypo: number | null = null;
    if (review?.finalOutcome && d.observedTrade) {
      const won = normalizeOutcomeLabel(review.finalOutcome) === normalizeOutcomeLabel(d.observedTrade.outcome);
      const entry = d.observedTrade.detectedPrice;
      hypo = HYP * (won ? 1 - entry : -entry);
    }
    if (hypo !== null) pushB("Blind copy", day, hypo);
    if (d.decision === "paper_copy") {
      // one point per settled POSITION leg (see src/lib/decision-aggregates.ts copyLegs())
      for (const pt of d.paperTrades) {
        if (isUnfilledLeg(pt)) continue;
        if (pt.realizedPnl !== null) pushB("Bot (actual)", day, pt.realizedPnl);
      }
    } else if (d.decision === "watchlist" && hypo !== null) pushB("Watchlist (hypo)", day, hypo);
    else if (d.decision === "skip" && hypo !== null) pushB("Skipped (hypo)", day, hypo);
  }
  const finals = new Map<string, number>();
  for (const [label, rows] of bench.entries()) {
    const sorted = rows.sort((a, b) => a.day.localeCompare(b.day));
    let cum = 0;
    for (const r of sorted) cum += r.pnl;
    finals.set(label, Math.round(cum * 100) / 100);
  }
  return { total: totalNonDemo, funnel, finals };
}

/** Analytics funnel + cumulative curves, new narrow-read way. */
async function newAnalytics() {
  const [counts, reviewed, legs] = await Promise.all([decisionCounts(), reviewedDecisions(), copyLegs()]);
  const bench = new Map<string, { day: string; pnl: number }[]>();
  const pushB = (label: string, day: string, pnl: number) => {
    const arr = bench.get(label) ?? [];
    arr.push({ day, pnl });
    bench.set(label, arr);
  };
  for (const d of reviewed) {
    const day = dayKey(d.createdAt);
    const won = normalizeOutcomeLabel(d.finalOutcome) === normalizeOutcomeLabel(d.outcome);
    const hypo = HYP * (won ? 1 - d.detectedPrice : -d.detectedPrice);
    pushB("Blind copy", day, hypo);
    if (d.decision === "watchlist") pushB("Watchlist (hypo)", day, hypo);
    else if (d.decision === "skip") pushB("Skipped (hypo)", day, hypo);
  }
  for (const l of legs) {
    if (l.realizedPnl !== null) pushB("Bot (actual)", dayKey(l.createdAt), l.realizedPnl);
  }
  const finals = new Map<string, number>();
  for (const [label, rows] of bench.entries()) {
    const sorted = rows.sort((a, b) => a.day.localeCompare(b.day));
    let cum = 0;
    for (const r of sorted) cum += r.pnl;
    finals.set(label, Math.round(cum * 100) / 100);
  }
  return { total: counts.total, byType: counts.byType, finals };
}

async function main() {
  console.log("== 1. hourly/daily PnL series: rollup vs inline GROUP BY ==");
  const rawHourly = await prisma.$queryRaw<Array<{ hour: string; botId: string; total_pnl: number }>>`
    SELECT strftime('%Y-%m-%d %H:00:00', s.collectedAt / 1000, 'unixepoch') as hour, t.botId, SUM(s.pnl) as total_pnl
    FROM PnlSnapshot s JOIN PaperTrade t ON s.paperTradeId = t.id GROUP BY hour, t.botId ORDER BY hour ASC`;
  const newHourly = await hourlyPnlSeries();
  const curHour = new Date(Math.floor(Date.now() / 3_600_000) * 3_600_000).toISOString().slice(0, 19).replace("T", " ");
  const keyH = (r: { hour: string; botId: string }) => `${r.hour}|${r.botId}`;
  const mapNew = new Map(newHourly.map((r) => [keyH(r), r.total_pnl]));
  let worst = 0, missing = 0, settledDiff = 0, inProgressMissing = 0, inProgressDiff = 0;
  for (const r of rawHourly) {
    const v = mapNew.get(keyH(r));
    if (v === undefined) {
      // The in-progress hour is added/refreshed by the rollup cron every 10 min;
      // a row that exists in the raw data but not yet in the rollup for the
      // current hour is lag, not drift.
      if (r.hour === curHour) inProgressMissing++;
      else missing++;
      continue;
    }
    const d = Math.abs(v - r.total_pnl);
    if (r.hour === curHour) { if (d > 1e-6) inProgressDiff++; continue; }
    if (d > worst) worst = d;
    if (d > 1e-6) settledDiff++;
  }
  check(`hourly rows covered (raw=${rawHourly.length} rollup=${newHourly.length}, missing=${missing})`, missing === 0);
  check(`hourly settled hours identical (max abs diff=${worst.toExponential(2)}, settled mismatches=${settledDiff})`, settledDiff === 0);
  if (inProgressMissing || inProgressDiff)
    console.log(`  info in-progress hour (not drift): new=${inProgressMissing} stale=${inProgressDiff} — rollup cron refreshes it every 10 min`);

  const rawDaily = await prisma.$queryRaw<Array<{ day: string; botId: string; total_pnl: number }>>`
    SELECT strftime('%Y-%m-%d', s.collectedAt / 1000, 'unixepoch') as day, t.botId, SUM(s.pnl) as total_pnl
    FROM PnlSnapshot s JOIN PaperTrade t ON s.paperTradeId = t.id GROUP BY day, t.botId ORDER BY day ASC`;
  const newDaily = await dailyPnlSeries();
  const keyD = (r: { day: string; botId: string }) => `${r.day}|${r.botId}`;
  const mapD = new Map(newDaily.map((r) => [keyD(r), r.total_pnl]));
  let worstD = 0, missingD = 0, settledD = 0;
  const today = new Date().toISOString().slice(0, 10);
  for (const r of rawDaily) {
    const v = mapD.get(keyD(r));
    if (v === undefined) { missingD++; continue; }
    const d = Math.abs(v - r.total_pnl);
    if (d > worstD) worstD = d;
    if (d > 1e-6 && r.day !== today) settledD++;
  }
  check(`daily rows covered (raw=${rawDaily.length} rollup=${newDaily.length}, missing=${missingD})`, missingD === 0);
  check(`daily settled days identical (max abs diff=${worstD.toExponential(2)}, settled mismatches=${settledD})`, settledD === 0);

  console.log("\n== 2. computeBenchmarks: old full-scan vs new narrow reads ==");
  const [oldB, newB] = await Promise.all([oldBenchmarks(), computeBenchmarks()]);
  for (const k of ["botFiltered", "botFilteredOutcome", "blindCopy", "watchlist", "skipped"] as const) {
    const a = oldB[k], b = newB[k];
    const same = a.count === b.count && a.resolvedCount === b.resolvedCount &&
      Math.abs(a.totalPnl - b.totalPnl) < 1e-9 && a.winRate === b.winRate && a.avgPnl === b.avgPnl &&
      Math.abs(a.totalCost - b.totalCost) < 1e-6 && a.roi === b.roi;
    check(`${k}: count=${b.count} resolved=${b.resolvedCount} total=${b.totalPnl} winRate=${b.winRate} avg=${b.avgPnl}`, same,
      same ? "" : `old: count=${a.count} resolved=${a.resolvedCount} total=${a.totalPnl} winRate=${a.winRate} avg=${a.avgPnl}`);
  }
  for (const k of ["missedWinners", "avoidedLosers", "badCopies", "goodSkips"] as const) {
    check(`${k}: ${newB[k]}`, oldB[k] === newB[k], oldB[k] === newB[k] ? "" : `old=${oldB[k]}`);
  }

  console.log("\n== 3. Analytics: funnel + benchmark cumulative curves ==");
  const [oldA, newA] = await Promise.all([oldAnalytics(), newAnalytics()]);
  check(`total decisions: ${newA.total}`, oldA.total === newA.total, oldA.total === newA.total ? "" : `old=${oldA.total}`);
  for (const k of ["paper_copy", "watchlist", "skip"]) {
    const o = oldA.funnel.get(k) ?? 0;
    const n = newA.byType[k] ?? 0;
    check(`funnel ${k}: ${n}`, o === n, o === n ? "" : `old=${o}`);
  }
  for (const label of ["Blind copy", "Bot (actual)", "Watchlist (hypo)", "Skipped (hypo)"]) {
    const o = oldA.finals.get(label) ?? 0;
    const n = newA.finals.get(label) ?? 0;
    check(`curve final "${label}": ${n}`, Math.abs(o - n) < 0.005, Math.abs(o - n) < 0.005 ? "" : `old=${o}`);
  }

  console.log(`\n${failures === 0 ? "ALL PARITY CHECKS PASSED" : `${failures} PARITY CHECK(S) FAILED`}`);
  await prisma.$disconnect();
  process.exit(failures === 0 ? 0 : 1);
}

main().catch(async (e) => {
  console.error(e);
  await prisma.$disconnect().catch(() => {});
  process.exit(1);
});
