/**
 * git-store-composition — READ-ONLY: what .git is made of, and which mechanism can return it.
 *
 *   npx tsx scripts/git-store-composition.ts                 # full table
 *   npx tsx scripts/git-store-composition.ts --json          # also write data/git-store-composition.json
 *   npx tsx scripts/git-store-composition.ts --limit 10
 *   npx tsx scripts/git-store-composition.ts --mb-day 62   # durability at a given rate
 *   npx tsx scripts/git-store-composition.ts --prefix data/archive-analysis  # price a SCOPED rewrite
 *
 * It writes NOTHING to the repository history: no gc, no prune, no repack, no rewrite. It reads
 * `git rev-list --objects --all`, `git verify-pack -v`, `git ls-tree -r HEAD` and
 * `git fsck --unreachable --dangling`, then attributes each blob's size-in-pack to one of three
 * buckets — needed by HEAD, superseded version, deleted path — and prints the ceiling per
 * mechanism. Evidence for `git-backup-data-rotation`; the two-lane rule keeps the decision
 * (untrack / LFS / external store / rewrite) with the user.
 *
 * BASIS on every run: level = one blob; bytes = size-in-pack (compressed/delta), from the pack
 * file(s) named in the header; clock = the moment the four listings were taken, same run.
 */
import { execFileSync } from "child_process";
import * as fs from "fs";
import { join } from "path";
import {
  classReclaim,
  composeStore,
  parseFsckUnreachable,
  parseHeadTree,
  parseRevListObjects,
  parseVerifyPack,
  prefixReclaim,
  reclaimCeilings,
  reclaimDurability,
  rotationTargets,
} from "../src/lib/git-store-composition";

const REPO = join(__dirname, "..");
const OUT = join(REPO, "data", "git-store-composition.json");
const CEILING = 2 * 1024 ** 3;

const argv = process.argv.slice(2);
const arg = (name: string, def: string) => {
  const i = argv.indexOf(`--${name}`);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : def;
};
const LIMIT = Number(arg("limit", "12"));
const json = argv.includes("--json");
let durabilityRows: unknown = null;

/**
 * The rate the durability section is priced at. Read from the neighbouring instrument rather
 * than guessed: data/repo-growth-budget-read.json carries the median of COMPLETE UTC days on
 * the disk basis, which is the basis the ceiling and the budget are paid in. If neither that
 * file nor --mb-day is available the section is omitted and says why — a durability line on an
 * invented rate would be exactly the kind of printed number with a lying basis this repo has
 * been repairing for weeks.
 */
const GROWTH_READ = join(REPO, "data", "repo-growth-budget-read.json");
const mbDayArg = arg("mb-day", "");
let rateMbPerDay: number | null = null;
let rateBasis = "";
if (mbDayArg) {
  rateMbPerDay = Number(mbDayArg);
  rateBasis = `--mb-day ${mbDayArg} (operator-supplied, not a measurement)`;
} else if (fs.existsSync(GROWTH_READ)) {
  try {
    const g = JSON.parse(fs.readFileSync(GROWTH_READ, "utf8"));
    const median = g?.summary?.median;
    const w = g?.basis?.window;
    if (typeof median === "number" && median > 0) {
      rateMbPerDay = median / 1048576;
      const trimmed = g?.summary?.trimmedMean;
      rateBasis =
        `median ${rateMbPerDay.toFixed(1)} MiB/day of ${g?.summary?.n ?? "?"} complete UTC days ` +
        `${w?.start ?? "?"}..${w?.end ?? "?"}` +
        (typeof trimmed === "number" ? ` (trimmed mean ${(trimmed / 1048576).toFixed(1)})` : "") +
        ` from data/repo-growth-budget-read.json, disk basis, read ${g?.generatedAt ?? "?"}`;
    }
  } catch {
    rateMbPerDay = null;
  }
}

const git = (args: string[], input?: string) =>
  execFileSync("git", args, { cwd: REPO, encoding: "utf8", maxBuffer: 512 * 1024 * 1024, input });

const mib = (b: number) => `${(b / 1048576).toFixed(1)} MiB`;
const pct = (a: number, b: number) => (b > 0 ? `${((100 * a) / b).toFixed(1)}%` : "n/a");

// --- listings, same clock -----------------------------------------------------
const clock = new Date().toISOString();
const packs = git(["rev-parse", "--git-dir"])
  .trim()
  .concat("/objects/pack");
const idxFiles = fs.existsSync(join(REPO, packs)) ? fs.readdirSync(join(REPO, packs)).filter((f) => f.endsWith(".idx")) : [];
if (idxFiles.length === 0) {
  console.error("git-store-composition: no pack file — nothing packed, so this read is not meaningful yet");
  process.exit(2);
}

const revList = parseRevListObjects(git(["rev-list", "--objects", "--all"]));
const headTree = parseHeadTree(git(["ls-tree", "-r", "HEAD", "--format=%(objectname) %(path)"]));
const unreachableRaw = git(["fsck", "--unreachable", "--dangling"]);
const unreachable = parseFsckUnreachable(unreachableRaw.replace(/^notice:.*$/gm, ""));

let blobCosts = new Map<string, { sha: string; rawBytes: number; inPackBytes: number }>();
let objectBytesInPack = 0;
let nonBlobObjects = 0;
let packFileBytes = 0;
for (const idx of idxFiles) {
  const vp = parseVerifyPack(git(["verify-pack", "-v", join(packs, idx)]));
  for (const [sha, c] of vp.blobs) blobCosts.set(sha, c);
  objectBytesInPack += vp.objectBytesInPack;
  nonBlobObjects += vp.nonBlobObjects;
  packFileBytes += fs.statSync(join(REPO, packs, idx.replace(/\.idx$/, ".pack"))).size;
}
const looseSizes = new Map<string, number>();
(() => {
  const dir = join(REPO, packs, "..");
  for (const d of fs.readdirSync(dir)) {
    if (d.length !== 2) continue;
    const sub = join(dir, d);
    if (!fs.statSync(sub).isDirectory()) continue;
    for (const f of fs.readdirSync(sub)) looseSizes.set(d + f, fs.statSync(join(sub, f)).size);
  }
})();
const looseBytes = [...looseSizes.values()].reduce((a, b) => a + b, 0);

const composition = composeStore(blobCosts, revList, headTree);
const mechanisms = reclaimCeilings({ unreachableCount: unreachable.count, unreachableBytesInPack: 0, composition });
const prefix = arg("prefix", "");
if (prefix) {
  const scoped = prefixReclaim(composition, prefix);
  mechanisms.push({
    mechanism: `history rewrite of ${prefix} only`,
    returnsBytes: scoped.bytes,
    measured: true,
    note: `scoped upper bound over ${scoped.paths} reclaimable paths under that prefix`,
  });
}
const total = composition.totalBlobBytes;
const storeBytes = objectBytesInPack + looseBytes;
const best = mechanisms.filter((m) => m.measured).sort((a, b) => b.returnsBytes - a.returnsBytes)[0];
const headLooseBytes = [...headTree.values()].reduce((a, sha) => a + (looseSizes.get(sha) ?? 0), 0);

console.log("git-store-composition — READ-ONLY (no gc, no prune, no repack, no rewrite)");
console.log(
  `BASIS  level=blob · bytes=size-in-pack (compressed/delta) · pack=${idxFiles.join(",")} (${mib(packFileBytes)} on disk) · clock=${clock}`,
);
console.log(
  `STORE  ${mib(storeBytes)} total = ${mib(objectBytesInPack)} in pack + ${mib(looseBytes)} loose · ${allObjects()} objects`,
);
console.log(
  `       ceiling 2048.0 MiB → over by ${mib(Math.max(0, storeBytes - CEILING))}`,
);
console.log("");
console.log(`COMPOSITION of ${mib(total)} of blob bytes in pack (${composition.blobObjects} blobs / ${composition.paths} paths)`);
console.log(`  needed by HEAD       ${mib(composition.headBytes).padStart(10)}  ${pct(composition.headBytes, total)}  (+${mib(headLooseBytes)} in loose objects)`);
console.log(`  superseded versions  ${mib(composition.supersededBytes).padStart(10)}  ${pct(composition.supersededBytes, total)}`);
console.log(
  `  deleted paths        ${mib(composition.deletedBytes).padStart(10)}  ${pct(composition.deletedBytes, total)}  (${composition.deletedPaths} paths no longer at HEAD)`,
);
if (composition.headBlobNotInPack > 0) {
  console.log(
    `  note: ${composition.headBlobNotInPack} HEAD paths carry their current blob LOOSE; their ${mib(headLooseBytes)} of on-disk loose bytes are not in the pack total above, so "needed by HEAD" is ${mib(composition.headBytes + headLooseBytes)} all-in.`,
  );
}
console.log("");
console.log("MECHANISM CEILINGS (what each could return, measured unless marked)");
for (const m of mechanisms) {
  console.log(`  ${m.measured ? "" : "UNMEASURED "}${m.mechanism}: ${mib(m.returnsBytes)} — ${m.note}`);
}
console.log("");
console.log(`TOP ROTATION TARGETS (reclaimable = superseded + deleted, size-in-pack)`);
for (const r of rotationTargets(composition, { limit: LIMIT })) {
  console.log(
    `  ${r.path.slice(0, 58).padEnd(58)} ${mib(r.reclaimableBytes).padStart(10)}  of ${mib(r.inPackBytes).padStart(10)}  ${String(r.versions).padStart(3)}v  ${r.status}  ${r.blobClass}`,
  );
}
console.log("");
console.log("RECLAIM BY CLASS");
for (const c of classReclaim(composition)) {
  console.log(`  ${c.cls.padEnd(12)} ${mib(c.bytes).padStart(10)}  ${pct(c.bytes, total).padStart(6)} of ${c.paths} paths`);
}
console.log("");
if (rateMbPerDay !== null) {
  const durability = reclaimDurability({
    storeBytes,
    mechanisms,
    bytesPerDay: rateMbPerDay * 1048576,
    ceilingBytes: CEILING,
  });
  console.log(`DURABILITY — days of ceiling each mechanism BUYS at the current write rate`);
  console.log(`  rate basis: ${rateBasis}`);
  for (const d of durability) {
    const days = d.daysOfHeadroom === null ? "n/a" : d.daysOfHeadroom >= 1 ? d.daysOfHeadroom.toFixed(1) : d.daysOfHeadroom.toFixed(2);
    console.log(
      `  ${d.measured ? "" : "UNMEASURED "}${d.mechanism}: returns ${mib(d.returnsBytes)} → store ${mib(d.storeAfterBytes)}, headroom after ${mib(d.headroomAfterBytes)} = ${days} days` +
        `${d.measured ? (d.coversAlarmWindow ? "" : " — SHORTER than the 90-day alarm window") : ""}`,
    );
  }
  const bestMeasured = durability.filter((d) => d.measured && d.returnsBytes > 0).sort((a, b) => b.daysOfHeadroom! - a.daysOfHeadroom!)[0];
  if (bestMeasured) {
    console.log(
      `  → the largest MEASURED reclaim buys ${(bestMeasured.daysOfHeadroom ?? 0).toFixed(1)} days of headroom: ` +
        (bestMeasured.coversAlarmWindow
          ? "it outlives the alarm window."
          : "it does NOT outlive the alarm window, so it postpones the decision instead of making it — the lever is the write rate, not the history."),
    );
  }
  if (json) durabilityRows = durability;
} else {
  console.log("DURABILITY  omitted — no measurable rate: data/repo-growth-budget-read.json is absent and --mb-day was not given.");
}
console.log("");
console.log(
  `VERDICT  best MEASURED mechanism: ${mib(best?.returnsBytes ?? 0)} (${pct(best?.returnsBytes ?? 0, storeBytes)} of the store) → ${mib(storeBytes - (best?.returnsBytes ?? 0))} left vs a 2048.0 MiB ceiling; ` +
    `prune alone returns 0 with ${unreachable.count} unreachable objects. ${storeBytes - (best?.returnsBytes ?? 0) > CEILING ? "Taken to that ceiling it does NOT clear the ceiling — the decision is about what stays tracked, not about reclaim." : "That clears the ceiling, but only by rewriting history, which is a decision and not a repair."}`,
);

if (json) {
  fs.writeFileSync(
    OUT,
    JSON.stringify(
      {
        generatedAt: clock,
        basis: { level: "blob", bytes: "size-in-pack", packs: idxFiles, clock },
        store: { objectBytesInPack, looseBytes, packFileBytes, ceilingBytes: CEILING, overBy: Math.max(0, storeBytes - CEILING) },
        unreachable,
        composition: { ...composition, rows: undefined },
        mechanisms,
        topReclaim: rotationTargets(composition, { limit: LIMIT }),
        durability: durabilityRows,
        byClass: classReclaim(composition),
      },
      null,
      2,
    ) + "\n",
  );
  console.log(`WROTE ${OUT}`);
}

function allObjects(): string {
  return String(composition.blobObjects + nonBlobObjects);
}
