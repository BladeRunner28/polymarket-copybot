/**
 * apply:c200-exposure-cut — two operator-approved Lane A changes in ONE RuleSet row.
 *
 * Approved 2026-12-03 (approvals inbox, in reply to the C-200 trend read). Two decisions:
 *
 *   1. kellyMaxSizeUsd  100 -> 25
 *      CUT EXPOSURE while the wallet SOURCE is rebuilt. Justification is negative expectancy and
 *      variance, NOT that a smaller clip earns more. C-200 live era, settled, filled only:
 *      221 legs / $5,008 risk / -$916.74 = -18.3%, hit 38.0% vs 41.5% break-even (-3.5pp), and the
 *      gap is present in EVERY week (W44 -3.5, W45 -11.4, W46 -3.5, W47 +8.2, W48 -2.7, W49 -17.3)
 *      -- so this is not a recent slide but a lane that never cleared break-even. By size tier all
 *      are negative ex-top-1: 1-19 -$189.62 (-9.5%) on 172 legs; 20-59 nominally +33.6% but 6
 *      winners / 19 losers and ex-top-1 -$59.49; 100+ -$935.65 (-39.0%) on 24. Whole-book ex-top-3
 *      winners = -$1,867.01 and 127 of 221 legs lose >50% of stake. Day record 8 up / 29 down.
 *      The $100 tier alone (-$935.65 on $2,400) exceeds the entire live-era loss.
 *
 *   2. c200MaxTimeToResolutionHours  0 -> 168
 *      SKIP the long-dated class. ttr >= 168h = 22 legs / $1,322 / -$285.22 (-21.6%) against +17.9%
 *      at >= 72h; the sign flips AT 168h and 168 is `staleExitHardHours`, a structural horizon, not
 *      a fitted parameter. 8 of 23 resolved vs 90.4% below it; realised -$221.45 matches
 *      mark-to-today -$221.46, so no early-exit artefact is doing the work.
 *
 * NOT included, deliberately: raising the clip ceiling (measured to multiply the -39% tier), and
 * c200BandClipCaps (dominated; the reader exists but the value stays "").
 *
 * REVERT: `npx tsx scripts/apply-c200-exposure-cut.ts --revert --yes` (kellyMaxSizeUsd -> 100,
 * c200MaxTimeToResolutionHours -> 0). Both are plain fields with no other coupling.
 *
 *   npx tsx scripts/apply-c200-exposure-cut.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-c200-exposure-cut.ts --yes      # apply as the next RuleSet row
 *   npx tsx scripts/apply-c200-exposure-cut.ts --revert --yes
 */
import { applyRuleChanges, getActiveRules, type Rules } from "../src/lib/rules";
import { log } from "../src/lib/redact";
import {
  assertRuleFieldHasReader,
  assertRuleFieldImplemented,
  countRuleFieldReaders,
} from "../src/lib/rule-field-guard";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

/** Every .ts/.tsx file under a source root, as {path,text} for the reader count. */
function readSourceTree(root: string): Array<{ path: string; text: string }> {
  const out: Array<{ path: string; text: string }> = [];
  const walk = (dir: string) => {
    for (const name of readdirSync(dir)) {
      if (name === "node_modules" || name.startsWith(".")) continue;
      const p = join(dir, name);
      const st = statSync(p);
      if (st.isDirectory()) walk(p);
      else if (/\.tsx?$/.test(name)) out.push({ path: p, text: readFileSync(p, "utf8") });
    }
  };
  walk(root);
  return out;
}

const SIZE_FIELD = "kellyMaxSizeUsd";
const SIZE_TARGET = 25;
const SIZE_REVERT = 100;

const TTR_FIELD = "c200MaxTimeToResolutionHours";
const TTR_TARGET = 168;
const TTR_REVERT = 0;

const SIZE_REASON =
  "C-200 trend read 2026-12-03 (operator-approved): cut exposure while the wallet SOURCE is rebuilt. " +
  "The lane has run -18.3% across 221 filled legs with hit 38.0% vs 41.5% break-even, a -3.5pp gap " +
  "present in EVERY live-era week, and every size tier is negative ex-top-1. This is a VARIANCE and " +
  "negative-expectancy action, not a claim that a smaller clip earns more.";

const SIZE_EVIDENCE =
  "PaperTrade, botId=BANKROLL_200, status closed|resolved, isDemo=0, fillStatus<>'unfilled', " +
  "closedAt/resolvedAt >= 2026-10-27: 221 legs / $5,008 risk / -$916.74 (-18.3%); hit 38.0% vs " +
  "41.5% break-even; ex-top-3 winners -$1,867.01; 127 of 221 legs lose >50% of stake; day record " +
  "8 up / 29 down. Size tiers: 1-19 -$189.62 on 172; 20-59 +$208.53 on 25 but ex-top-1 -$59.49; " +
  "100+ -$935.65 on 24 (-39.0%). Bigger clips were measured the same day and would multiply the " +
  "100+ tier: $200 -> ~-$1,872, $250 -> ~-$2,340.";

const TTR_REASON =
  "C-200 long-dated skip (operator-approved 2026-12-03; drafts/profit-recs-20261202.md §S4/S5): a " +
  "leg that cannot resolve inside the hold is priced by the spread, not by the event. Skips C-200 " +
  "entries whose hours-to-resolution at entry is >= 168 (= staleExitHardHours). Default 0 = OFF.";

const TTR_EVIDENCE =
  "Live era, filled legs: ttr >= 168h = 22 legs / $1,322 / -$285.22 (-21.6%); >= 72h reads +17.9%, " +
  "so the sign flips AT 168h and that boundary is structural (staleExitHardHours), not fitted. " +
  "8 of 23 resolved vs 90.4% below the boundary; realised -$221.45 matches mark-to-today -$221.46, " +
  "so the result is not an early-exit artefact. The instrument prints the post-v74 residual by " +
  "default (scripts/profit-cheap-cap-read.py, §S5b).";

async function main() {
  const apply = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");

  const { rules, version } = await getActiveRules();
  const curSize = Number((rules as unknown as Record<string, unknown>)[SIZE_FIELD] ?? 0);
  const curTtr = Number((rules as unknown as Record<string, unknown>)[TTR_FIELD] ?? 0);
  const nextSize = revert ? SIZE_REVERT : SIZE_TARGET;
  const nextTtr = revert ? TTR_REVERT : TTR_TARGET;

  log(`active rules v${version}: ${SIZE_FIELD} = ${curSize}, ${TTR_FIELD} = ${curTtr}`);

  // Both fields must be IMPLEMENTED and READ by real code, or this script is shipping a dead field
  // (the c200BandClipCaps failure: approved 2026-11-11, zero readers, inert for 20 days).
  // The reader count spans src/ AND scripts/ for the same reason the short-TTR apply does: the
  // consumer of these two fields is the scoring loop (scripts/score-trades.ts), not a src/ module,
  // so counting src/ alone would refuse a change that IS implemented.
  const sources = [...readSourceTree(join(__dirname, "..", "src")), ...readSourceTree(join(__dirname, "..", "scripts"))];
  for (const f of [SIZE_FIELD, TTR_FIELD]) {
    assertRuleFieldImplemented(f);
    const readers = countRuleFieldReaders(f, sources);
    log(`  guard: ${f} -> ${readers} reader file(s)`);
    assertRuleFieldHasReader(f, readers);
  }

  log("");
  log(revert ? "PLANNED REVERT (both fields):" : "PLANNED CHANGE (two fields, one row):");
  log(`  ${SIZE_FIELD}  ${curSize} -> ${nextSize}`);
  log(`    effect: the per-leg C-200 clip ceiling. Reverts to $100 on --revert.`);
  log(`  ${TTR_FIELD}  ${curTtr} -> ${nextTtr}`);
  log(`    effect: ${nextTtr === 0 ? "OFF — no long-dated skip." :
    `a C-200 entry with hours-to-resolution >= ${nextTtr} is SKIPPED, journaled ` +
    `([C200-LONGDATED]) with a legBlocks reason. STANDARD and the short-TTR lane are untouched.`}`);
  log(`  revert: npx tsx scripts/apply-c200-exposure-cut.ts --revert --yes`);
  log("");

  if (!apply) {
    log("DRY RUN — nothing written. Re-run with --yes to write the row.");
    return;
  }

  const res = await applyRuleChanges(
    [
      {
        field: SIZE_FIELD as keyof Rules,
        newValue: nextSize,
        reason: revert ? `${SIZE_REASON} | REVERT to ${SIZE_REVERT}.` : SIZE_REASON,
        evidence: SIZE_EVIDENCE,
      },
      {
        field: TTR_FIELD as keyof Rules,
        newValue: nextTtr,
        reason: revert ? `${TTR_REASON} | REVERT to 0 (off).` : TTR_REASON,
        evidence: TTR_EVIDENCE,
      },
    ],
    "hermes"
  );
  if (!res) {
    log("NO CHANGE WRITTEN — applyRuleChanges returned null.");
    process.exit(1);
  }
  log(`RuleSet v${res.newVersion} activated; ${SIZE_FIELD} = ${nextSize}, ${TTR_FIELD} = ${nextTtr}`);
}

main().catch((e) => {
  log(`FAILED: ${(e as Error).message}`);
  process.exit(1);
});
