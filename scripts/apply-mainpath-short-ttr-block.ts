/**
 * apply:mainpath-short-ttr-block — SKIP a C-200 Kelly-path copy when the clip is >= $60 and the
 * market resolves inside 24h.
 *
 * STATUS: PROPOSED, NEVER RUN. Written by the Lane A proposal
 * drafts/profit-clip-queue-decision-20261129.md (kanban t_c9876841). The apply belongs to the
 * operator after he reads the write-up.
 *
 *   mainPathShortTtrSkipClipUsd   0  ->  60     (NEW FIELD: 0 = OFF, byte-identical to today)
 *
 * THIS SCRIPT IS ONLY HALF THE CHANGE. The field is inert until the code edits in §6.2 of the
 * write-up land (Rules interface + DEFAULT_RULES + the predicate/shadow module in src/lib + the
 * call site in scripts/score-trades.ts at the Kelly branch). The guard below refuses to write a
 * field that no module reads, so "stored but nothing reads it" is impossible.
 *
 * WHAT IT BUYS (measured, drafts/profit-clip-queue-decision-20261129.md §3-§4; instrument
 * scripts/profit-clip-queue-read.py, own SQL, DB mode=ro&immutable=1):
 *   class      C-200 carried >= $60 & ttr 2-24h: 13 legs / $1,300 / -$953.06 = -73.31% (3/13 won)
 *   same clip at ttr >= 24h, same tier:           9 legs /   $900 / +$217.41 = +24.16% (3/9 won)
 *   post-rule carried book -12.02% -> +12.80%, EX-TOP-1 -4.55% (one +$552.23 leg = 134% of the
 *   post-rule PnL). A VARIANCE STOP, not edge -- quote it as drawdown, never as expectation.
 *   flow it stops: 0.617 intents/day, $21.67/day of carried risk.
 *
 * REVERT: `npx tsx scripts/apply-mainpath-short-ttr-block.ts --revert --yes` (writes 0), or delete
 * the field. The default is 0, so a ruleset lacking it is exactly today's behaviour, and no
 * PaperTrade row is retro-edited either way.
 *
 * SAFETY: refuses to write without --yes. A bare run prints the plan and exits 0.
 *
 * Run:
 *   npx tsx scripts/apply-mainpath-short-ttr-block.ts             # dry run, writes nothing
 *   npx tsx scripts/apply-mainpath-short-ttr-block.ts --yes       # apply as the next RuleSet row
 *   npx tsx scripts/apply-mainpath-short-ttr-block.ts --revert --yes   # field back to 0
 */

import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { prisma } from "../src/lib/db";
import { applyRuleChanges, getActiveRules, type Rules } from "../src/lib/rules";
import { log } from "../src/lib/redact";
import {
  assertRuleFieldHasReader,
  assertRuleFieldImplemented,
  countRuleFieldReaders,
} from "../src/lib/rule-field-guard";

const FIELD = "mainPathShortTtrSkipClipUsd";
const TARGET = 60;
const REVERT_TO = 0;
/** The block itself: hours-to-resolution at entry, upper bound EXCLUSIVE (24.00h is NOT blocked).
 *  The measured cohort starts at 2h only because minTimeToResolutionHours=2 makes anything
 *  shorter unreachable at admission — the rule carries the upper bound only. */
const TENOR_MAX_HOURS = 24;

const REASON =
  "clip-queue decision (Lane A proposal 2026-11-29, operator-approved via the approvals inbox): " +
  "the clip queue carried four overlapping cards and none had been priced on the CARRIED population. " +
  "Priced on it, the damage is one cell: C-200 Kelly-path clips >= $60 that resolve inside 24h are " +
  "13 legs / $1,300 / -$953.06 (-73.31%), while the SAME clip at ttr >= 24h is 9 legs / $900 / " +
  "+$217.41 (+24.16%). Blocking beats capping by ~2x on the same legs (cap at $18 -> +6.95% post-rule " +
  "vs block -> +12.80%) and every cheap-band variant is a weaker instrument for the same damage " +
  "($25 band cap +2.49%, px<0.20 block +0.52%). This is a VARIANCE STOP: post-rule +12.80% with " +
  "ex-top-1 -4.55%, so it buys drawdown, not expected value.";

const EVIDENCE =
  "drafts/profit-clip-queue-decision-20261129.md sections 3-4 and 7; reproduce with " +
  "python3 scripts/profit-clip-queue-read.py (own SQL, mode=ro&immutable=1) and " +
  "python3 scripts/profit-band-report.py --v4 (E2-E3, --selftest-v4 7/7). Re-measured 2026-11-29 on " +
  "604 decided / 195 carried legs / $4,509.29, 60d, v68+, deduped, cost = simulatedPositionSize: " +
  "carried book -$542.22 = -12.02%; class 13 legs (13/13 exactly $100 = the kellyMaxSizeUsd cap, " +
  "0/13 on the short-TTR lane, 10 at px<0.20 all full losses and 3 at px>=0.20 all wins); " +
  "post-rule book +$410.84 on $3,209.29 = +12.80%, ex-top-1 -4.55%. The 24-30h boundary cell is " +
  "2 legs / -$174.51 and must stay admitted. Late-stamped legs (fillStatus unfilled with non-zero " +
  "PnL) add 3 legs / -$291.66 to the class, so the measured damage is a FLOOR.";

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

/**
 * The reader count is taken over src/ AND scripts/ on purpose: the consumer of this field is the
 * scoring loop (scripts/score-trades.ts), not a src/ module. Counting src/ alone would refuse a
 * change that IS implemented, i.e. the guard would be a false positive rather than a gate.
 */
function readers(): number {
  return countRuleFieldReaders(FIELD, [...readSourceTree("src"), ...readSourceTree("scripts")]);
}

/**
 * Raw preflight (NOT deduped, NOT the authoritative read — that is the python instrument). It exists
 * so the operator sees the class as it stands at the moment of the apply instead of trusting a
 * write-up written days earlier.
 */
async function preflight(rules: Rules) {
  const rows = await prisma.$queryRawUnsafe<
    Array<{ n: bigint | number; ntl: number | null; pnl: number | null }>
  >(
    `SELECT COUNT(*) AS n,
            SUM(p.simulatedPositionSize) AS ntl,
            SUM(p.realizedPnl) AS pnl
       FROM PaperTrade p
       JOIN DecisionJournal j ON p.decisionJournalId = j.id
      WHERE p.isDemo = 0 AND p.status IN ('closed','resolved') AND p.realizedPnl IS NOT NULL
        AND p.botId = 'BANKROLL_200' AND p.entryPrice > 0
        AND j.ruleSetVersion >= 68
        AND p.openedAt >= ?1
        AND COALESCE(p.fillStatus,'') <> 'unfilled'
        AND p.simulatedPositionSize >= ?2
        AND (SELECT s.timeToResolution FROM MarketSnapshot s
              WHERE s.marketId = p.marketId AND s.collectedAt <= p.openedAt
                AND s.timeToResolution IS NOT NULL
              ORDER BY s.collectedAt DESC LIMIT 1) >= ?3
        AND (SELECT s.timeToResolution FROM MarketSnapshot s
              WHERE s.marketId = p.marketId AND s.collectedAt <= p.openedAt
                AND s.timeToResolution IS NOT NULL
              ORDER BY s.collectedAt DESC LIMIT 1) < ?4`,
    Date.now() - 60 * 86400 * 1000,
    TARGET,
    rules.minTimeToResolutionHours,
    TENOR_MAX_HOURS
  );
  const r = rows[0];
  const n = Number(r?.n ?? 0);
  const ntl = Number(r?.ntl ?? 0);
  const pnl = Number(r?.pnl ?? 0);
  log(
    `  raw preflight (undeduped): ${n} legs in the class, $${ntl.toFixed(2)} at risk, ` +
      `PnL $${pnl.toFixed(2)}` +
      (ntl > 0 ? ` = ${((100 * pnl) / ntl).toFixed(2)}%` : "")
  );
  log(
    `  bounds in force: kellyEnabled=${rules.kellyEnabled} kellyMaxSizeUsd=${rules.kellyMaxSizeUsd} ` +
      `minTimeToResolutionHours=${rules.minTimeToResolutionHours} ` +
      `premiumOverlayEnabled=${rules.premiumOverlayEnabled}`
  );
}

async function main() {
  const argv = process.argv.slice(2);
  const apply = argv.includes("--yes");
  const revert = argv.includes("--revert");
  const target = revert ? REVERT_TO : TARGET;

  // INTERLOCK — refuses in dry run too: a plan for a no-op write is worse than no plan.
  assertRuleFieldImplemented(FIELD);
  assertRuleFieldHasReader(FIELD, readers());

  const active = await getActiveRules();
  const current = active.rules[FIELD as keyof Rules] as unknown as number;
  log(`active rules v${active.version}: ${FIELD} = ${current}`);
  await preflight(active.rules);
  log(`the write below creates RuleSet v${active.version + 1} (the DB assigns the number).`);

  if (current === target) {
    log(`already ${target} — nothing to do.`);
    return;
  }

  log("");
  log("PLANNED CHANGE (one field):");
  log(`  ${FIELD}  ${current} -> ${target}`);
  log("  effect: a C-200 copy on the KELLY sizer branch (params.kelly) whose FINAL booked clip");
  log(`          (after the Kelly rail, the ET hour haircut and the band factor) is >= $${target}`);
  log(`          and whose time-to-resolution at entry is below ${TENOR_MAX_HOURS}h is`);
  log("          SKIPPED, with the reason journaled and a shadow row written so the block stays");
  log("          falsifiable. The STANDARD leg of the same decision and the short-TTR lane are");
  log("          untouched; no booking, PnL, exit or band path changes.");
  log(`  revert: set ${FIELD} = ${revert ? TARGET : REVERT_TO} (default 0 = off)`);
  log("");

  if (!apply) {
    log(`DRY RUN — nothing written. Re-run with --yes to write the row (v${active.version + 1}).`);
    return;
  }

  const result = await applyRuleChanges(
    [
      {
        field: FIELD as keyof Rules,
        newValue: target,
        reason: revert ? `${REASON} | REVERT to 0 (off) — byte-identical to pre-change.` : REASON,
        evidence: EVIDENCE,
      },
    ],
    revert ? "hermes-mainpath-ttr-block-revert" : "hermes-mainpath-ttr-block"
  );
  if (!result) {
    log("no changes applied.");
    return;
  }
  // Verify through the same loader the scorer uses, not the row we just wrote.
  const after = await getActiveRules();
  const eff = after.rules[FIELD as keyof Rules] as unknown as number;
  log(`RuleSet v${result.newVersion} activated; effective ${FIELD} = ${eff}`);
  if (eff !== target) {
    throw new Error(`post-apply read-back is ${eff}, expected ${target}`);
  }
  log(
    "next: one live cycle must show a $100 main-path 2-24h leg skipped, a $100 25-48h leg booked, " +
      "and the short-TTR lane's $10 legs untouched (write-up section 6.3)."
  );
}

main()
  .catch((e) => {
    log(`FAILED: ${e instanceof Error ? e.message : e}`);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
