import { prisma } from "@/lib/db";
import { dailyPnlSeries } from "@/lib/pnl-rollup";
import { copyLegs, decisionCounts, reviewedDecisions } from "@/lib/decision-aggregates";
import { normalizeOutcomeLabel } from "@/lib/resolution";
import { scoredRows } from "@/lib/win-rate";
import { Card, Empty } from "@/components/ui";
import { LineChart, BarChart, Heatmap, Scatter } from "@/components/chart";
import { Enlargeable } from "@/components/enlargeable";
import { readFileSync } from "fs";
import { join } from "path";

export const dynamic = "force-dynamic";

const dayKey = (d: Date) => d.toISOString().slice(0, 10);
const fmt$ = (v: number) => `${v >= 0 ? "+" : ""}$${v.toFixed(0)}`;
const ET = "America/New_York";

// Hoisted formatter (same pattern as src/lib/hour-policy.ts): constructing an
// Intl.DateTimeFormat per row cost ~1-2s of server CPU here — the heatmap calls
// etParts() once per resolved trade (9.7k rows) and each construction clones an
// ICU date format. Output is unchanged (verified row-for-row).
const ET_FMT = new Intl.DateTimeFormat("en-US", {
  timeZone: ET,
  hour: "numeric",
  weekday: "short",
  hour12: false,
});
const WD_MAP: Record<string, number> = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };

function etParts(ms: number): { hour: number; weekday: number } {
  // Server-side timezone conversion via Intl (no tz lib needed).
  const parts = ET_FMT.formatToParts(new Date(ms));
  let hour = 0;
  let weekday = 0;
  for (const p of parts) {
    if (p.type === "hour") hour = parseInt(p.value, 10) % 24;
    if (p.type === "weekday") weekday = WD_MAP[p.value] ?? 0;
  }
  return { hour, weekday };
}

// GOAL POLICY v2 (2026-10-12, user-approved) — mirrors query_bankroll.js. The ladder gained
// a $250 first rung and the advance basis is now "trailing 7-day SUM >= target x 7" rather
// than "7 consecutive qualifying days"; see query_bankroll.js for the measured why (median
// settled day $0.15; best consecutive run ever 2 days at either level; rolling 7d windows
// clearing $3,500 = 0 of 61). The consecutive-day count is still returned as `streak` for the
// chart's highlight band, but it is NOT the gate.
const PHASES = [250, 500, 1000, 2000, 5000];
const PHASE_NAMES = ["Phase 1", "Phase 2", "Phase 3", "Phase 4", "Ultimate"];
const GATE_DAYS = 7;

function activePhase(daily: { day: string; pnl: number }[]): {
  goal: number;
  streak: number;
  phaseName: string;
  gateSum: number;
  gateNeed: number;
} {
  const sorted = [...daily].sort((a, b) => b.day.localeCompare(a.day));
  const window = sorted.slice(0, GATE_DAYS);
  const gateSum = window.reduce((a, d) => a + d.pnl, 0);
  let idx = 0;
  for (let i = 0; i < PHASES.length; i++) {
    if (window.length === GATE_DAYS && gateSum >= PHASES[i] * GATE_DAYS) idx = i + 1;
    else break;
  }
  idx = Math.min(idx, PHASES.length - 1);
  const goal = PHASES[idx];
  let streak = 0;
  for (const d of sorted) {
    if (d.pnl >= goal) streak++;
    else break;
  }
  return { goal, streak, phaseName: PHASE_NAMES[idx], gateSum, gateNeed: goal * GATE_DAYS };
}

function parseBaselineCsv(text: string): { price: number; total: number; winRate: number }[] {
  return text
    .trim()
    .split("\n")
    .slice(1)
    .map((l) => {
      const [price, total, , wr] = l.split(",");
      return { price: parseFloat(price), total: parseFloat(total), winRate: parseFloat(wr) / 100 };
    });
}

export default async function Analytics() {
  const startOfDay = new Date();
  startOfDay.setHours(0, 0, 0, 0);

  const [
    c200Resolved,
    snapshots,
    decisionStats,
    allResolved,
    trackedWallets,
    insiderScores,
    cal,
    baselineCsv,
  ] = await Promise.all([
    prisma.paperTrade.findMany({
      // 2026-12-21 self-audit (Lane B): this read omitted `isDemo: false` — every other settled
      // read in this file and in report.ts scopes on it. Live effect today: none (of the 18 demo
      // PaperTrade rows, bankroll/status query: 0 are BANKROLL_200 and 0 are settled), so this is
      // a guard, not a correction — a settled demo C-200 leg would otherwise enter the C-200 daily
      // bars and the goal-phase gate sum.
      where: { botId: "BANKROLL_200", status: { in: ["closed", "resolved"] }, realizedPnl: { not: null }, isDemo: false },
      select: { realizedPnl: true, resolvedAt: true, openedAt: true },
    }),
    // Rollup-backed (scripts/rollup-pnl-hourly.ts): was a full PnlSnapshot
    // GROUP BY scan per request.
    dailyPnlSeries(),
    // Narrow decision reads (src/lib/decision-aggregates.ts). This used to be
    // `decisionJournal.findMany({ include: { observedTrade, paperTrades,
    // outcomeReviews } })` over all 253k rows — ~10s per page load. Counts come
    // from a SQL GROUP BY; hypothetical PnL only exists for the ~688 decisions
    // with a resolved review; the bot series only needs paper_copy rows.
    Promise.all([decisionCounts(), reviewedDecisions(), copyLegs()]).then(([counts, reviewed, legs]) => ({
      counts,
      reviewed,
      legs,
    })),
    // Narrow projection (used by the heatmap, category/venue/version bars and
    // the wallet scatter). The previous `include: { decision: { include: {
    // observedTrade: true } } }` deserialised EVERY DecisionJournal text column
    // (reasonsJson/risksJson) and EVERY ObservedTrade column (rawTradeJson) for
    // 11.2k rows — 22.4 MB of JS objects, ~490 ms of this page's ~1.0 s data
    // path. The rows below touch seven fields. Same rows, same order; measured
    // 133 ms (3.7x) by perf-analytics-query-shape.ts.
    prisma.paperTrade.findMany({
      where: { status: { in: ["closed", "resolved"] }, realizedPnl: { not: null }, isDemo: false },
      select: {
        realizedPnl: true,
        resolvedAt: true,
        // fillStatus added 2026-12-21 (self-audit, Lane B): the wallet scatter's WIN RATE excluded
        // nothing, so it scored the legs the fill resolver proved were never filled. See section 9.
        fillStatus: true,
        // closedAt + marketCategoryClass added 2026-11-28 (self-audit, Lane B — label and clock
        // only, no figure, threshold or rule touched). closedAt is the realized clock for the
        // 9,060 early exits that carry resolvedAt = NULL; without it the heatmap bucketed them
        // on openedAt (see the heat section). marketCategoryClass is the coarse bucket written at
        // ingest by src/lib/market-category.ts; marketQuestion alone can only be read by the
        // regulatory taxonomy, which has no sports/esports bucket (see the category section).
        closedAt: true,
        openedAt: true,
        venue: true,
        walletAddress: true,
        decision: {
          select: {
            ruleSetVersion: true,
            observedTrade: { select: { marketQuestion: true, marketCategoryClass: true } },
          },
        },
      },
    }),
    prisma.walletProfile.findMany({ where: { status: "track" }, select: { address: true, globalScore: true } }),
    prisma.walletInsiderScore.findMany({ select: { walletAddress: true, flagged: true, watch: true } }),
    (() => {
      try {
        return JSON.parse(readFileSync(join(process.cwd(), "data", "calibration-analysis.json"), "utf8")) as {
          bands?: Array<{ band: string; winRate: number; avgEntry: number; n: number }>;
        };
      } catch {
        return null;
      }
    })(),
    (() => {
      try {
        return readFileSync(join(process.cwd(), "data", "polymarket-calibration-baseline.csv"), "utf8");
      } catch {
        return null;
      }
    })(),
  ]);

  // ---------- 1. C-200 daily PnL bars vs goal ----------
  const dailyMap = new Map<string, number>();
  for (const t of c200Resolved) {
    const d = dayKey(t.resolvedAt ?? t.openedAt);
    dailyMap.set(d, (dailyMap.get(d) ?? 0) + (t.realizedPnl ?? 0));
  }
  const daily = [...dailyMap.entries()]
    .sort((a, b) => a[0].localeCompare(b[0]))
    .slice(-21)
    .map(([day, pnl]) => ({ day: day.slice(5), pnl: Math.round(pnl * 100) / 100 }));
  const phase = activePhase(daily.map((d) => ({ day: d.day, pnl: d.pnl })));
  const streakFrom = Math.max(0, daily.length - phase.streak);
  const dailyBars = daily.map((d) => ({ x: d.day, y: d.pnl }));

  // ---------- 2. Equity curves + Oct-1 projection ----------
  const eqByBot = new Map<string, { day: string; cum: number }[]>();
  for (const s of snapshots) {
    const arr = eqByBot.get(s.botId) ?? [];
    const cum = arr.length ? arr[arr.length - 1].cum + s.total_pnl : s.total_pnl;
    arr.push({ day: s.day, cum: Math.round(cum * 100) / 100 });
    eqByBot.set(s.botId, arr);
  }
  const c200Eq = (eqByBot.get("BANKROLL_200") ?? []).map((p) => ({ x: p.day.slice(5), y: p.cum }));
  const stdEq = (eqByBot.get("STANDARD") ?? []).map((p) => ({ x: p.day.slice(5), y: p.cum }));
  // Projection: last-7d daily average realized -> linear to Dec 1.
  const last7 = daily.slice(-7);
  const avg7 = last7.length ? last7.reduce((a, d) => a + d.pnl, 0) / last7.length : 0;
  const projPoints: { x: string; y: number }[] = [];
  if (c200Eq.length > 0) {
    const start = c200Eq[c200Eq.length - 1];
    const dec1 = new Date("2026-12-01T00:00:00");
    const now = new Date();
    let cur = start.y;
    for (let d = new Date(now); d <= dec1; d.setDate(d.getDate() + 1)) {
      projPoints.push({ x: dayKey(d).slice(5), y: Math.round(cur * 100) / 100 });
      cur += avg7;
    }
  }

  // ---------- 3. Calibration curve (ours vs market-wide baseline) ----------
  let calPoints: { x: number; y: number }[] = [];
  let basePoints: { x: number; y: number }[] = [];
  if (cal?.bands && baselineCsv) {
    calPoints = cal.bands.map((b) => ({ x: b.avgEntry, y: b.winRate }));
    const rows = parseBaselineCsv(baselineCsv);
    const bandOf = (p: number) => (p < 20 ? 0 : p < 40 ? 1 : p < 60 ? 2 : p < 80 ? 3 : 4);
    const agg = new Map<number, { w: number; wt: number }>();
    for (const r of rows) {
      const b = bandOf(r.price);
      const cur = agg.get(b) ?? { w: 0, wt: 0 };
      cur.w += r.winRate * r.total;
      cur.wt += r.total;
      agg.set(b, cur);
    }
    const mids = [0.1, 0.3, 0.5, 0.7, 0.9];
    basePoints = [...agg.entries()].map(([b, v]) => ({ x: mids[b], y: v.wt ? v.w / v.wt : 0 }));
  }

  // ---------- 4. Hour x weekday heatmap ----------
  // CLOCK (2026-11-28 self-audit, Lane B). This bucketed on `resolvedAt ?? openedAt`, and
  // resolvedAt is NULL for every early exit: measured 9,060 of 13,212 settled legs are
  // status=closed with closedAt set and resolvedAt NULL, so 69% of the population was
  // attributed to the hour it OPENED rather than the hour the PnL was realized. Both clocks
  // sum to the same $14,380.95, so the total could never catch it — but 45 cells over $100
  // flip sign. Monday 07 ET read +$1,600.77 (n=25) on the old clock and -$219.83 (n=43) on
  // this one; Tuesday 17 read -$134.57 and reads +$1,694.23; Sunday 23 read +$217.25 (n=57)
  // and reads -$308.48 (n=476). Same convention as the EOD report and /performance:
  // closedAt ?? resolvedAt.
  const heat = new Map<string, { v: number; n: number }>();
  let heatEarlyExits = 0;
  for (const t of allResolved) {
    if (t.resolvedAt === null) heatEarlyExits++;
    const ms = (t.closedAt ?? t.resolvedAt ?? t.openedAt).getTime();
    const { hour, weekday } = etParts(ms);
    const k = `${weekday}-${hour}`;
    const cur = heat.get(k) ?? { v: 0, n: 0 };
    cur.v += t.realizedPnl ?? 0;
    cur.n++;
    heat.set(k, cur);
  }
  const WD = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const heatCells = [...heat.entries()].map(([k, v]) => {
    const [wd, hr] = k.split("-").map(Number);
    return { x: hr, y: wd, v: Math.round(v.v * 100) / 100, n: v.n };
  });

  // ---------- 5. Decision funnel ----------
  // Counts come from a SQL GROUP BY (was: iterate all 253k fetched rows).
  const funnelRows = ["paper_copy", "watchlist", "skip"].map((k) => ({
    key: k,
    count: decisionStats.counts.byType[k] ?? 0,
  }));
  const funnelMax = Math.max(...funnelRows.map((r) => r.count), 1);

  // ---------- 6. Benchmark cumulative curves ----------
  const HYP = 10;
  const benchSeries = new Map<string, { day: string; pnl: number }[]>();
  const pushB = (label: string, day: string, pnl: number) => {
    const arr = benchSeries.get(label) ?? [];
    arr.push({ day, pnl });
    benchSeries.set(label, arr);
  };
  // Rebuilt from the narrow reads: reviewed decisions carry the only non-null
  // hypotheticals, copies carry the bot's actuals — one point per settled LEG (a decision can
  // book one leg per lane; the old read took one arbitrary leg per decision).
  for (const d of decisionStats.reviewed) {
    const day = dayKey(d.createdAt);
    // Normalised label comparison — stored finalOutcome is API-cased ("No") and
    // stored outcomes are uppercased ("NO"), so a raw === scored every review as
    // a loss (see src/lib/resolution.ts).
    const won = normalizeOutcomeLabel(d.finalOutcome) === normalizeOutcomeLabel(d.outcome);
    const entry = d.detectedPrice;
    const hypo = HYP * (won ? 1 - entry : -entry);
    pushB("Blind copy", day, hypo);
    if (d.decision === "watchlist") pushB("Watchlist (hypo)", day, hypo);
    else if (d.decision === "skip") pushB("Skipped (hypo)", day, hypo);
  }
  for (const l of decisionStats.legs) {
    if (l.realizedPnl !== null) pushB("Bot (actual)", dayKey(l.createdAt), l.realizedPnl);
  }
  const benchLines = [...benchSeries.entries()].map(([label, rows]) => {
    const sorted = rows.sort((a, b) => a.day.localeCompare(b.day));
    let cum = 0;
    const points = sorted.map((r) => {
      cum += r.pnl;
      return { x: r.day.slice(5), y: Math.round(cum * 100) / 100 };
    });
    const colors: Record<string, string> = {
      "Bot (actual)": "#34d399",
      "Blind copy": "#f87171",
      "Watchlist (hypo)": "#fbbf24",
      "Skipped (hypo)": "#8b93a7",
    };
    return { name: label, points, strokeColor: colors[label] ?? "#3b82f6" };
  });

  // ---------- 7. Category + venue bars ----------
  // LABEL (2026-11-28 self-audit, Lane B). This read `researchCategoryFor(marketQuestion)`,
  // the REGULATORY taxonomy from src/lib/research-categories.ts, whose own header says it
  // "Returns undefined when no regulatory category applies (e.g. sports/esports)". The book is
  // mostly sports/esports, so the served card put 60% of lifetime PnL (+$8,647 of $14,381) in a
  // bar the chart truncated to "uncategorize…" and showed as the TOP row — and hid the book's
  // single largest loss inside it: esports is -$3,897.43 over 2,511 legs and appeared nowhere.
  // Grouped now on marketCategoryClass, the coarse bucket written at ingest by
  // src/lib/market-category.ts (same field /performance was repaired onto on 2026-11-27).
  // Measured on the live settled population (closed|resolved, realizedPnl not null, n=13,212):
  //   sports 4,613 / +$10,567.86 · other 2,494 / +$3,609.56 · tech 255 / +$1,881.53
  //   politics 1,045 / +$1,405.25 · weather 1,506 / +$504.00 · econ 352 / +$159.02
  //   crypto 287 / +$91.89 · culture 149 / +$59.27 · esports 2,511 / -$3,897.43
  // which sums to $14,380.95 — the same total the old card showed, redistributed.
  const byCat = new Map<string, { pnl: number; n: number }>();
  for (const t of allResolved) {
    const cat = t.decision?.observedTrade?.marketCategoryClass ?? "unclassified";
    const cur = byCat.get(cat) ?? { pnl: 0, n: 0 };
    cur.pnl += t.realizedPnl ?? 0;
    cur.n++;
    byCat.set(cat, cur);
  }
  const catBars = [...byCat.entries()]
    .sort((a, b) => b[1].pnl - a[1].pnl)
    .map(([cat, v]) => ({ x: cat.length > 12 ? cat.slice(0, 12) + "…" : cat, y: Math.round(v.pnl) }));
  const catUnclassified = (byCat.get("unclassified")?.n ?? 0);
  const byVenue = new Map<string, number>();
  for (const t of allResolved) {
    const v = t.venue ?? "Polymarket";
    byVenue.set(v, (byVenue.get(v) ?? 0) + (t.realizedPnl ?? 0));
  }
  const venueBars = [...byVenue.entries()].map(([v, pnl]) => ({ x: v, y: Math.round(pnl) }));

  // ---------- 8. Rule-version cohorts ----------
  const byVersion = new Map<string, number>();
  for (const t of allResolved) {
    const v = `v${t.decision?.ruleSetVersion ?? "?"}`;
    byVersion.set(v, (byVersion.get(v) ?? 0) + (t.realizedPnl ?? 0));
  }
  const versionBars = [...byVersion.entries()]
    .sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true }))
    .map(([v, pnl]) => ({ x: v, y: Math.round(pnl) }));

  // ---------- 9. Wallet scatter ----------
  // WIN RATE (2026-12-21 self-audit, Lane B — the same population defect fixed on /performance on
  // 2026-12-09 and never mirrored here). This scatter scored every settled leg, INCLUDING the ones
  // the fill resolver proved were never filled (fillStatus='unfilled', p(fill)=1 phantom booking).
  // A win RATE has no ledger: src/lib/win-rate.ts's rule is that a leg that was never a position
  // is not an outcome to score, so it is EXCLUDED here (never zeroed — a 0-PnL non-position would
  // stay in the denominator and keep the lie). Measured on the live book (prisma/dev.db,
  // status='track' wallets, level=leg, isDemo=0, settled, realizedPnl not null) before -> after:
  // 185 unfilled legs sit on the 15 plotted tracked wallets and 11 of the 15 points move, e.g.
  // 0x80896d05a9 18.1% -> 29.4% (+11.3pp, n 94 -> 51), 0x52b7fc8a97 18.3% -> 23.5% (+5.1pp,
  // n 131 -> 98), 0xeaac36f714 37.9% -> 42.6% (+4.7pp, n 470 -> 406). No wallet drops to 0/0.
  // The PnL bars/sums on this page stay on the RAW ledger basis on purpose (those rows are in
  // BotBankroll.realizedPnl -> netWorth -> exposure cap; moving a risk input is Lane A).
  // The old `prisma.paperTrade.groupBy(walletAddress)` here was never read (dead query) and is gone.
  const scatterRows = scoredRows(allResolved);
  const scatterUnfilled = allResolved.length - scatterRows.length;
  // The PnL sums on this page stay RAW (deliberate — see above). So the raw figure must say what
  // it carries: measured 2026-12-21, 1,045 never-filled legs book +$2,303.39 of the $14,888.79
  // raw settled sum. Stated on the captions so "raw sum" and "win rate" cannot be read as one book.
  const rawSettledPnl = allResolved.reduce((a, t) => a + (t.realizedPnl ?? 0), 0);
  const unfilledBookedPnl = rawSettledPnl - scatterRows.reduce((a, t) => a + (t.realizedPnl ?? 0), 0);
  const winByWallet = new Map<string, number>();
  for (const t of scatterRows) {
    const won = (t.realizedPnl ?? 0) > 0 ? 1 : 0;
    winByWallet.set(t.walletAddress, (winByWallet.get(t.walletAddress) ?? 0) + won);
  }
  const countByWallet = new Map<string, number>();
  for (const t of scatterRows) {
    countByWallet.set(t.walletAddress, (countByWallet.get(t.walletAddress) ?? 0) + 1);
  }
  const insiderByAddr = new Map(insiderScores.map((s) => [s.walletAddress, s]));
  // 2026-11-28 (self-audit, Lane B — label/series only, no score, rule or threshold touched):
  // `y: n ? wins/n : 0` plotted a wallet with ZERO settled legs at y=0, i.e. a 0/0 rendered as a
  // real 0% win rate, and `.filter(p => p.y > 0 || p.x > 0)` kept every one of them because
  // globalScore > 0. Measured on the live book: 9 of the 25 tracked wallets have n=0, including
  // the HIGHEST-scored one (97.6) — so the chart's most eye-catching point, top-right in x and
  // bottom in y, was an absence of data reading as "best wallet, worst win rate". Those 9 are now
  // counted and named in the caption instead of drawn.
  const scatterPoints = trackedWallets
    .map((w) => {
      const n = countByWallet.get(w.address) ?? 0;
      const wins = winByWallet.get(w.address) ?? 0;
      const ins = insiderByAddr.get(w.address);
      return {
        n,
        x: Math.round(w.globalScore * 10) / 10,
        y: n ? Math.round((wins / n) * 100) / 100 : 0,
        label: `${w.address.slice(0, 6)}… (n=${n})`,
        color: ins?.flagged ? "#f87171" : ins?.watch ? "#fbbf24" : n >= 15 ? "#34d399" : "#3b82f6",
        r: ins?.flagged ? 6 : 4,
      };
    })
    // keep a REAL 0% (n>0, lost every leg); drop the 0/0
    .filter((p) => p.n > 0)
    .map(({ n: _n, ...p }) => p);
  const scatterUnmeasured = trackedWallets.filter((w) => (countByWallet.get(w.address) ?? 0) === 0).length;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">Analytics</h1>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title={`C-200 Daily PnL vs ${phase.phaseName} Goal ($${phase.goal}/day)`}>
          <Enlargeable label={`C-200 Daily PnL vs ${phase.phaseName} Goal ($${phase.goal}/day)`}>
            <BarChart
              bars={dailyBars}
              goalLine={phase.goal}
              goalLabel={`$${phase.goal}/day`}
              highlight={phase.streak > 0 ? { label: `${phase.streak}-day streak`, from: streakFrom, to: daily.length - 1 } : undefined}
              formatY={fmt$}
            />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">
            🎯 Gate (GOAL POLICY v2, trailing {GATE_DAYS}-day SUM ≥ target × {GATE_DAYS}):{" "}
            <span className="font-mono">
              ${phase.gateSum.toLocaleString(undefined, { maximumFractionDigits: 2 })}/{phase.gateNeed.toLocaleString()}
            </span>{" "}
            {phase.gateSum >= phase.gateNeed
              ? "— ✅ MET"
              : `— short by $${(phase.gateNeed - phase.gateSum).toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
            <span className="block mt-0.5">
              This window includes today, so it is the PROVISIONAL (T+0) read on this page&rsquo;s rows
              (resolvedAt ?? openedAt); the settled rolling-7d gate in the daily report is the basis a phase advance is
              judged on.
            </span>
            <span className="block mt-0.5">
              ⏳ Reported, NOT the gate: <span className="font-mono">{phase.streak}</span> consecutive day(s) ≥ $
              {phase.goal}/day — the consecutive-day test was the OLD basis and is kept only as the day-to-day
              consistency instrument.
            </span>
          </p>
        </Card>
        <Card title="Equity Curves + Oct-1 Projection">
          <Enlargeable label="Equity Curves + Oct-1 Projection">
            <LineChart
              series={[
                { name: "BANKROLL_200", points: c200Eq, strokeColor: "#3b82f6" },
                { name: "STANDARD", points: stdEq, strokeColor: "#34d399" },
                ...(projPoints.length > 1
                  ? [{ name: "Projection (7d avg)", points: projPoints, strokeColor: "#8b93a7", dash: "4 4" }]
                  : []),
              ]}
              formatY={fmt$}
            />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">
            Dashed = linear extension of the last-7-day daily average ({fmt$(avg7)}/day) to Dec 1.
          </p>
        </Card>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Calibration: Our Entries vs Market-Wide (692M trades)">
          {calPoints.length > 0 ? (
            <Enlargeable label="Calibration: Our Entries vs Market-Wide (692M trades)">
            <svg viewBox="0 0 340 300" className="w-full">
              {[0.2, 0.4, 0.6, 0.8, 1].map((v) => (
                <g key={v}>
                  <line x1={30 + v * 280} y1={270} x2={30 + v * 280} y2={20} stroke="#1e2433" strokeWidth="0.5" />
                  <text x={30 + v * 280} y={285} fill="#8b93a7" fontSize="9" fontFamily="monospace" textAnchor="middle">
                    {v.toFixed(1)}
                  </text>
                  <line x1={30} y1={270 - v * 250} x2={310} y2={270 - v * 250} stroke="#1e2433" strokeWidth="0.5" />
                  <text x={24} y={270 - v * 250 + 3} fill="#8b93a7" fontSize="9" fontFamily="monospace" textAnchor="end">
                    {v.toFixed(1)}
                  </text>
                </g>
              ))}
              <line x1={30} y1={270} x2={310} y2={-10} stroke="#8b93a7" strokeWidth="1" strokeDasharray="4 4" />
              <text x={290} y={14} fill="#8b93a7" fontSize="9">perfect calibration</text>
              {basePoints.map((p, i) => (
                <circle key={`b${i}`} cx={30 + p.x * 280} cy={270 - p.y * 250} r={3.5} fill="#8b93a7" opacity={0.8}>
                  <title>{`market-wide @ ${p.x.toFixed(1)}: ${(p.y * 100).toFixed(1)}%`}</title>
                </circle>
              ))}
              {calPoints.map((p, i) => (
                <circle key={`c${i}`} cx={30 + p.x * 280} cy={270 - p.y * 250} r={5} fill="#34d399">
                  <title>{`ours @ ${p.x.toFixed(2)}: ${(p.y * 100).toFixed(1)}%`}</title>
                </circle>
              ))}
              <text x={30} y={18} fill="#8b93a7" fontSize="9">win rate →</text>
            </svg>
            </Enlargeable>
          ) : (
            <Empty message="Calibration data missing — run scripts/analyze-calibration.py." />
          )}
          <p className="text-xs text-dim mt-2">
             Green = our copied trades (per-band win rate on the PUBLISHED decision-level sample — one leg per
             wallet|market|outcome, first by openedAt; the every-leg RAW sample sits beside it in
             calibration-analysis.json under raw), gray = market-wide. Above the diagonal = edge over the crowd
             (the &lt;0.20 whale alpha).
          </p>
        </Card>
        <Card title="Returns Heatmap — Hour (ET) × Weekday">
          <Enlargeable label="Returns Heatmap — Hour (ET) × Weekday">
            <Heatmap xLabels={Array.from({ length: 24 }, (_, i) => `${i}`)} yLabels={WD} cells={heatCells} formatV={fmt$} />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">
            Realized PnL attributed to <span className="font-mono">closedAt ?? resolvedAt</span> (the hour the
            money was booked), level = leg, population = settled (closed|resolved, realizedPnl not null,
            isDemo=0, n={allResolved.length.toLocaleString()}); dim cells = n&lt;3 (noise). PnL is the RAW
            ledger sum and INCLUDES {scatterUnfilled.toLocaleString()} leg(s) the resolver proved were never
            filled ({fmt$(unfilledBookedPnl)} booked) — the win-rate scatter below excludes them. Before
            2026-11-28 this bucketed the {heatEarlyExits} early exits on{" "}
            <span className="font-mono">openedAt</span>, which moved 45 cells over $100 across zero.
          </p>
        </Card>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Decision Funnel">
          {funnelRows.map((r) => (
            <div key={r.key} className="flex items-center gap-3 py-1.5">
              <div className="w-24 text-xs text-dim">{r.key.replace("_", " ")}</div>
              <div className="flex-1 h-5 bg-edge/40 rounded overflow-hidden">
                <div
                  className={`h-full rounded ${r.key === "paper_copy" ? "bg-pos/70" : r.key === "watchlist" ? "bg-warn/70" : "bg-edge"}`}
                  style={{ width: `${(r.count / funnelMax) * 100}%` }}
                />
              </div>
              <div className="w-10 text-right font-mono text-xs">{r.count}</div>
            </div>
          ))}
          <p className="text-xs text-dim mt-2">
            Total decisions: {decisionStats.counts.total} · observed signals feed the scorer, copies are the green slice.
          </p>
        </Card>
        <Card title="Benchmark Cumulative PnL (per $10 decision)">
          <Enlargeable label="Benchmark Cumulative PnL (per $10 decision)">
            <LineChart series={benchLines} formatY={fmt$} />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">Bot actual vs blind copy / watchlist / skipped (hypothetical $10 flat).</p>
        </Card>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="PnL by Category">
          <Enlargeable label="PnL by Category">
            <BarChart bars={catBars} formatY={fmt$} />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">
            <span className="font-mono">marketCategoryClass</span> — the coarse bucket written at ingest, level = leg,
            population = settled (closed|resolved, isDemo=0, n={allResolved.length.toLocaleString()}), RAW
            ledger sum — includes the {scatterUnfilled.toLocaleString()} never-filled leg(s) ({fmt$(unfilledBookedPnl)} booked).
            {catUnclassified > 0 && <> {catUnclassified} leg(s) carry no class.</>}{" "}
            Before 2026-11-28 this grouped on the regulatory taxonomy, which has no sports/esports bucket: 60% of
            lifetime PnL (+$8,647) sat in one truncated &quot;uncategorize…&quot; bar and the book&apos;s largest loss
            (esports, −$3,897.43 over 2,511 legs) was invisible.
          </p>
        </Card>
        <Card title="PnL by Venue">
          <Enlargeable label="PnL by Venue">
            <BarChart bars={venueBars} formatY={fmt$} />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">The Kalshi leg story, visual.</p>
        </Card>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="PnL by Rule Version (cohorts)">
          <Enlargeable label="PnL by Rule Version (cohorts)">
            <BarChart bars={versionBars} formatY={fmt$} />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">Realized PnL of SETTLED trades (closed|resolved — early exits included) journaled under each ruleset.</p>
        </Card>
        <Card title="Tracked Wallets — Score vs Win Rate">
          <Enlargeable label="Tracked Wallets — Score vs Win Rate">
            <Scatter
              points={scatterPoints}
              xLabel="wallet globalScore →"
              yLabel="win rate"
              formatX={(v) => v.toFixed(0)}
              formatY={(v) => `${(v * 100).toFixed(0)}%`}
            />
          </Enlargeable>
          <p className="text-xs text-dim mt-2">
            win rate = settled legs EXCLUDING the legs the resolver proved were never filled
            (level=leg, isDemo=0, settled, fill-aware: fillStatus&lt;&gt;unfilled), across{" "}
            {trackedWallets.length} wallets with wallet status = track.{" "}
            {scatterUnfilled > 0 && (
              <> {scatterUnfilled.toLocaleString()} never-filled leg(s) are NOT scored here — they are not positions and not outcomes.</>
            )}{" "}
            <span className="text-pos">green</span> = proven (≥15 trades) · <span className="text-warn">amber</span> = insider-watch ·{" "}
            <span className="text-neg">red</span> = insider-flagged.
            {scatterUnmeasured > 0 && (
              <> {scatterUnmeasured} of {trackedWallets.length} tracked wallets have <strong>no settled leg</strong> and are
              NOT plotted — a 0/0 is not a 0% win rate, and the highest-scored tracked wallet is one of them.</>
            )}
          </p>
        </Card>
      </div>
    </div>
  );
}
