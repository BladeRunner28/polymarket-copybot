/**
 * RuleSet v82 — PAUSE STANDARD new entries (Lane A, ask rec-734daf35013a, approved 2026-12-22 14:13Z).
 *
 *   standardMaxOpenPositions   1300  ->  263   freeze STANDARD at its current open book
 *
 * WHY (measured 2026-12-22, prisma/dev.db mode=ro, STANDARD deduped, fillStatus NULL, OUTCOME basis =
 * hit - entry price; scripts/profit-20261222.py section D):
 *   Dec (>= 2026-12-01) n=75 settled legs, hit 20.0% vs mean price 0.354 = -15.43pp CI [-23.34,-7.16],
 *   realized -$296.16 (-35.9%) over 21.6d = -$13.72/day; 30d (>= 11-22) n=120 -7.58pp CI [-14.68,-0.08],
 *   realized -$161.55 (-12.9%); ex-top-wallet -17.17pp CI [-25.83,-8.56] n=61; ex-top-2 -12.93pp n=48;
 *   16 wallets; Dec bands 0.10-0.20 -16.11pp, 0.20-0.40 -19.92pp, 0.60-0.80 -16.89pp. Lifetime and 90d
 *   are indistinguishable from zero (90d -0.73pp CI [-5.19,+3.69]), so this is a PAUSE, not a ban.
 *   STANDARD is outside both goals (C-200 $250/wk, ML $200/wk) and was still opening 3.48 legs/day.
 *
 * WHAT IT DOES: the v64 rail (score-trades.ts:868) skips a STANDARD copy when
 *   count(PaperTrade botId='STANDARD', status='open') >= standardMaxOpenPositions.
 *   Measured at apply time: 263 non-demo open legs + 18 demo open legs = 281 rows counted by that
 *   query, so the rail binds immediately and blocks every new STANDARD entry. NOTE the rail is a LIVE
 *   count: a closed/resolved leg frees one slot (median TTR on this book ~115d), so the book drifts
 *   down slowly rather than hard-stopping — that is the approved wording ("set standardMaxOpenPositions
 *   to 263 or add a lane off-switch"), chosen as the reversible option. No PaperTrade row is edited.
 *
 * REVERT: npx tsx scripts/apply-v82-standard-pause.ts --revert --yes   (263 -> 1300)
 *
 *   npx tsx scripts/apply-v82-standard-pause.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-v82-standard-pause.ts --yes      # apply as the next RuleSet row
 */
import { applyRuleChanges, getActiveRules, type Rules, type RuleChangeProposal } from "../src/lib/rules";
import { log } from "../src/lib/redact";
import {
  assertRuleFieldHasReader,
  assertRuleFieldImplemented,
  countRuleFieldReaders,
} from "../src/lib/rule-field-guard";
import { readdirSync, statSync, readFileSync } from "node:fs";
import { join } from "node:path";

const FIELD = "standardMaxOpenPositions" as const;
const CURRENT = 1300;
const NEXT = 263;

const REASON =
  "PAUSE STANDARD NEW ENTRIES. Dec (>= 2026-12-01, deduped settled legs, OUTCOME basis = hit - entry price): " +
  "n=75, hit 20.0% vs mean price 0.354 = -15.43pp CI [-23.34,-7.16], realized -$296.16 (-35.9%) over 21.6d = " +
  "-$13.72/day; 30d n=120 -7.58pp CI [-14.68,-0.08]. ex-top-wallet -17.17pp CI [-25.83,-8.56] n=61; ex-top-2 " +
  "-12.93pp n=48. Standard is outside both goals (C-200 $250/wk, ML $200/wk) and was opening 3.48 legs/day. " +
  "Freeze at the current 263-leg book; lifetime/90d read ~0 (90d -0.73pp CI [-5.19,+3.69]) so this is a pause, not a ban.";
const EVIDENCE =
  "rec-734daf35013a approved 2026-12-22T14:13:54Z; scripts/profit-20261222.py section D (prisma/dev.db mode=ro, " +
  "STANDARD deduped, fillStatus NULL, 16 wallets). Live open count at apply: 263 non-demo + 18 demo = 281 rows " +
  "counted by the score-trades.ts:868 rail.";

function readSourceTree(root: string): Array<{ path: string; text: string }> {
  const out: Array<{ path: string; text: string }> = [];
  const walk = (dir: string) => {
    let names: string[];
    try {
      names = readdirSync(dir);
    } catch {
      return;
    }
    for (const name of names) {
      if (name === "node_modules" || name.startsWith(".")) continue;
      const p = join(dir, name);
      let st: ReturnType<typeof statSync>;
      try {
        st = statSync(p);
      } catch {
        continue;
      }
      if (st.isDirectory()) {
        walk(p);
        continue;
      }
      if (!/\.(ts|tsx)$/.test(name)) continue;
      try {
        out.push({ path: p, text: readFileSync(p, "utf8") });
      } catch {
        /* unreadable: not a reader */
      }
    }
  };
  walk(root);
  return out;
}

async function main() {
  const apply = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");

  const { version, rules } = await getActiveRules();
  const cur = rules.standardMaxOpenPositions;
  const next = revert ? CURRENT : NEXT;

  log(`active rules v${version}: ${FIELD} = ${JSON.stringify(cur)}`);
  const sources = [
    ...readSourceTree(join(process.cwd(), "src")),
    ...readSourceTree(join(process.cwd(), "scripts")),
  ];
  assertRuleFieldImplemented(FIELD);
  const readers = countRuleFieldReaders(FIELD, sources);
  log(`  guard: ${FIELD} -> ${readers} reader file(s)`);
  assertRuleFieldHasReader(FIELD, readers);
  log("");
  log(`  ${FIELD}  ${JSON.stringify(cur)} -> ${JSON.stringify(next)}`);
  log(`    effect: STANDARD copies are skipped while open legs >= ${next} (the book holds 263 non-demo + 18 demo).`);
  log(`  revert: npx tsx scripts/apply-v82-standard-pause.ts --revert --yes`);
  log("");

  if (!apply) {
    log("DRY RUN — nothing written. Re-run with --yes to write the row.");
    return;
  }

  const changes: RuleChangeProposal[] = [
    {
      field: FIELD as keyof Rules,
      newValue: next,
      reason: revert ? `${REASON} | REVERT to ${CURRENT}.` : REASON,
      evidence: EVIDENCE,
    },
  ];
  const res = await applyRuleChanges(changes, "hermes");
  if (!res) {
    log("NO CHANGE WRITTEN — applyRuleChanges returned null.");
    process.exit(1);
  }
  log(`RuleSet v${res.newVersion} activated; ${FIELD} = ${JSON.stringify(next)}`);
}

main().catch((e) => {
  log(`FAILED: ${(e as Error).message}`);
  process.exit(1);
});
