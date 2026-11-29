/**
 * repo-growth-policy-projection — price the POLICY PAIR, not just report growth.
 *
 * WHY THIS EXISTS (2026-11-29, card repo-growth-budget-vs-irreducible-tape):
 * `scripts/repo-growth-budget.ts` answers "what did .git gain, and is it inside the
 * policy". It cannot answer the question the decision card actually asks: *which*
 * (daily-budget, ceiling) pair would stop the nightly line firing, and which ones
 * merely look like they would. That distinction matters because the verdict has TWO
 * independent ALARM arms — `median > budget` and `daysToCeiling <= alarmDays` — and
 * once `.git` is past the ceiling the second arm is permanently true, so a budget
 * change alone cannot silence the line. Reading the nightly log, that looks exactly
 * like "the raise did not work".
 *
 * WHAT IT DOES. Reads the committed instrument's own output
 * (`data/repo-growth-budget-read.json`, written by scripts/repo-growth-budget.ts) and,
 * WITHOUT re-implementing any rule, prints:
 *   1. the window split by path class and by the named contributors;
 *   2. the PROJECTED series once a re-commit defect that Lane B has since excluded
 *      stops being paid (a uniform subtraction, labelled as such — the projection is
 *      about the policy arithmetic, not about pretending to know each night);
 *   3. a truth table of candidate policy pairs evaluated through the LIVE
 *      `budgetVerdict()`, on both the observed and the projected series;
 *   4. the ceiling arithmetic: which ceilings are reachable at all, and what growth
 *      a 90-day window permits from a cleared store;
 *   5. the WINDOW ROLLOUT: the trailing-7-day median keeps pre-exclusion nights for
 *      a week, so the first night any threshold change can be observed at all is
 *      named, along with what the next three nightly medians can possibly read.
 *
 * Read-only. Writes nothing, applies nothing, exits 0.
 *
 *   npx tsx scripts/repo-growth-policy-projection.ts
 *   npx tsx scripts/repo-growth-policy-projection.ts --exclude-path data/kalshi-lip-programs.jsonl.gz
 */

import * as fs from "fs";
import { join } from "path";
import {
  budgetVerdict,
  classifyTrackedPath,
  daysToCeiling,
  summariseGrowth,
  DEFAULT_ALARM_DAYS,
  DEFAULT_CEILING_BYTES,
  DEFAULT_DAILY_BUDGET_BYTES,
} from "../src/lib/repo-growth-budget";

const REPO = join(__dirname, "..");
const READ = join(REPO, "data", "repo-growth-budget-read.json");
const MIB = 1048576;

function arg(name: string, def: string): string {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : def;
}
const EXCLUDE = arg("exclude-path", "data/kalshi-lip-programs.jsonl.gz");

if (!fs.existsSync(READ)) {
  console.error(`missing ${READ} — run: npx tsx scripts/repo-growth-budget.ts --days 7`);
  process.exit(2);
}
const read = JSON.parse(fs.readFileSync(READ, "utf8"));
const days: number = read.basis.window.days;
const daily: { date: string; disk: number }[] = read.daily;
const byPath: { path: string; raw: number; disk: number }[] = read.byPathDisk ?? [];
const gitBytes: number = read.objectStore.gitBytes;
const winStart: string = read.basis.window.start;
const winEnd: string = read.basis.window.end;

const mb = (b: number) => `${(b / MIB).toFixed(1)} MB`;
const mib = (b: number) => `${(b / MIB).toFixed(1)} MiB`;

const totalDisk = daily.reduce((a, d) => a + d.disk, 0);
const observed = summariseGrowth(daily.map((d) => d.disk));

// --- 1. the window, split -----------------------------------------------------
const byClass = new Map<string, number>();
const byDir = new Map<string, number>();
for (const r of byPath) {
  const cls = classifyTrackedPath(r.path);
  byClass.set(cls, (byClass.get(cls) ?? 0) + r.disk);
  const parts = r.path.split("/");
  const key = parts.length > 2 ? `${parts[0]}/${parts[1]}/` : r.path;
  byDir.set(key, (byDir.get(key) ?? 0) + r.disk);
}
const named = byPath.filter((r) => r.path === EXCLUDE || r.path.startsWith("data/kalshi-tape/") || r.path.startsWith("data/kalshi-1c-queue/"));
const sumNamed = (pred: (p: string) => boolean) => named.filter((r) => pred(r.path)).reduce((a, r) => a + r.disk, 0);
const tape = sumNamed((p) => p.startsWith("data/kalshi-tape/"));
const queue = sumNamed((p) => p.startsWith("data/kalshi-1c-queue/"));
const excl = sumNamed((p) => p === EXCLUDE);

console.log("repo growth POLICY projection — (card repo-growth-budget-vs-irreducible-tape)");
console.log(`  source: data/repo-growth-budget-read.json generated ${read.generatedAt}`);
console.log(`  window: ${days} complete UTC days ${winStart}..${winEnd} · .git ${mib(gitBytes)} on disk`);
console.log(`  window total ${mb(totalDisk)} disk · median ${mb(observed.median)}/day · p90 ${mb(observed.p90)} · max ${mb(observed.max)}`);
console.log("  by class (disk bytes, the unit the budget is paid in):");
for (const [k, v] of [...byClass.entries()].sort((a, b) => b[1] - a[1])) {
  console.log(`    ${(100 * v / totalDisk).toFixed(1).padStart(5)}%  ${mb(v).padStart(9)}  ${k}`);
}
console.log("  the three named contributors:");
for (const [label, v] of [["data/kalshi-tape/", tape], ["data/kalshi-1c-queue/", queue], [EXCLUDE, excl]] as [string, number][]) {
  console.log(`    ${(100 * v / totalDisk).toFixed(1).padStart(5)}%  ${mb(v).padStart(9)}  ${mb(v / days).padStart(9)}/day  ${label}`);
}

// --- 2. the projected series --------------------------------------------------
const perDayExcl = excl / days;
const projectedSeries = daily.map((d) => Math.max(0, d.disk - perDayExcl));
const projected = summariseGrowth(projectedSeries);
console.log("");
console.log(`  PROJECTION — subtract the excluded path uniformly (${mb(perDayExcl)}/night; a uniform`);
console.log("  subtraction, NOT a per-day measurement: the nightly blob size varies):");
for (let i = 0; i < daily.length; i++) {
  console.log(`    ${daily[i].date}  observed ${mb(daily[i].disk).padStart(8)}  projected ${mb(projectedSeries[i]).padStart(8)}`);
}
console.log(`    median ${mb(observed.median)} -> ${mb(projected.median)}/day · p90 ${mb(observed.p90)} -> ${mb(projected.p90)}`);

// --- 3. the policy truth table -----------------------------------------------
const CEILINGS = [2048, 4096, 8192, 16384].map((n) => n * MIB);
const BUDGETS = [40, 50, 55, 64, 70];
console.log("");
console.log("  TRUTH TABLE — the LIVE budgetVerdict() on each candidate pair");
console.log("  (observed = this window; projected = the same window once the excluded path is gone)");
console.log(`  ${"budget".padStart(7)} ${"ceiling".padStart(8)}  ${"observed".padEnd(26)} projected`);
for (const b of BUDGETS) {
  for (const c of CEILINGS) {
    const arms = (series: number[]) => {
      const v = budgetVerdict({ currentGitBytes: gitBytes, daily: series, ceilingBytes: c, dailyBudgetBytes: b * MIB, alarmDaysToCeiling: DEFAULT_ALARM_DAYS });
      if (v.level === "ok") return "OK";
      const budgetArm = v.reasons.some((r) => /budget/.test(r) && !/inside budget/.test(r));
      const ceilArm = v.reasons.some((r) => /ceiling/.test(r) && !/not in sight/.test(r));
      return `${v.level.toUpperCase()}${budgetArm ? " budget" : ""}${ceilArm ? " ceiling" : ""}`;
    };
    console.log(`  ${String(b).padStart(6)}M ${String(c / MIB).padStart(7)}M  ${arms(daily.map((d) => d.disk)).padEnd(26)} ${arms(projectedSeries)}`);
  }
}

// --- 4. ceiling arithmetic ----------------------------------------------------
console.log("");
console.log("  CEILING ARITHMETIC — what a 90-day alarm window permits:");
const WRITTEN_OFF = 615.1 * MIB; // data/-only history rewrite upper bound measured on 2026-11-29
for (const [label, current] of [["as-is", gitBytes], ["after a 615.1 MiB data/ rewrite", Math.max(0, gitBytes - WRITTEN_OFF)]] as [string, number][]) {
  const maxGrowth = (DEFAULT_CEILING_BYTES - current) / DEFAULT_ALARM_DAYS;
  console.log(
    `    ${label.padEnd(32)} .git ${mib(current).padStart(10)} · the 2048 MiB ceiling permits ${maxGrowth > 0 ? mb(maxGrowth) : "NO"} growth/day ` +
    `(${(maxGrowth / MIB).toFixed(1)} MB/day)`
  );
}
for (const c of CEILINGS) {
  const d = daysToCeiling(gitBytes, projected.median, c);
  console.log(`    at ${mb(projected.median)}/day, ceiling ${String(c / MIB).padStart(5)} MiB is crossed in ${d === 0 ? "0 days (ALREADY EXCEEDED)" : `${d} days`}`);
}
// The verdict WARNs (and --quiet still PRINTS a WARN line, so the nightly Discord
// message keeps arriving) when the median exceeds 75% of the budget. Silence —
// level "ok" — therefore requires budget >= median / 0.75, not budget > median.
const minSilentBudget = projected.median / 0.75;
console.log(
  `    the budget that makes the line SILENT at ${mb(projected.median)}/day: ` +
  `${mb(minSilentBudget)}/day (median / 0.75, because 75% is the WARN threshold and WARN still prints)`
);

// --- 5. window rollout --------------------------------------------------------
const REC_BUDGET = 70 * MIB;
const REC_CEILING = 8192 * MIB;
console.log("");
console.log(`  RECOMMENDED PAIR (budget ${REC_BUDGET / MIB} MB/day, ceiling ${REC_CEILING / MIB} MiB) — when it re-arms:`);
console.log(`    WARN budget  when the 7-day median exceeds ${mb(REC_BUDGET * 0.75)}/day (now ${mb(projected.median)})`);
console.log(`    ALARM budget when the 7-day median exceeds ${mb(REC_BUDGET)}/day`);
const warnCeilAt = REC_CEILING - DEFAULT_ALARM_DAYS * projected.median;
console.log(
  `    WARN ceiling when .git reaches ${mib(warnCeilAt)} (ceiling - 90 days x ${mb(projected.median)}), i.e. ` +
  `in ${((warnCeilAt - gitBytes) / projected.median).toFixed(1)} nights at the projected median`
);

function addDays(iso: string, n: number): string {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
// The night of date D judges the last `days` complete dates ending D-1, and the
// excluded-path nights are those <= the exclusion date (today, 2026-11-29 is the
// first night the path stops being paid).
const EXCLUSION_START = arg("exclusion-start", addDays(winEnd, 1));
const nights: string[] = [];
for (let i = 1; i <= days + 1; i++) nights.push(addDays(winEnd, i));
console.log("");
console.log(`  WINDOW ROLLOUT — the trailing ${days}-day median cannot show the exclusion until the`);
console.log("  pre-exclusion nights age out (post-exclusion nights start " + EXCLUSION_START + "):");
for (const night of nights) {
  const windowDates: string[] = [];
  for (let i = days; i >= 1; i--) windowDates.push(addDays(night, -i));
  const post = windowDates.filter((d) => d >= EXCLUSION_START);
  const series = windowDates.map((d) => {
    const obs = daily.find((x) => x.date === d);
    if (obs) return d >= EXCLUSION_START ? Math.max(0, obs.disk - perDayExcl) : obs.disk;
    return d >= EXCLUSION_START ? projected.median : observed.median; // future nights: assume the projection
  });
  const s = summariseGrowth(series);
  const floorIfZeroCapture = summariseGrowth(windowDates.map((d, i) => (d >= EXCLUSION_START ? 0 : series[i]))).median;
  console.log(
    `    night ${night}: window ${windowDates[0]}..${windowDates[windowDates.length - 1]}  ` +
    `post-exclusion nights ${String(post.length).padStart(2)}/${days}  median ${mb(s.median).padStart(8)}  ` +
    `(absolute floor with zero capture on those nights: ${mb(floorIfZeroCapture)})`
  );
}
