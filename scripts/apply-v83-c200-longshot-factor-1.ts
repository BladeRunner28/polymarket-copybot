/**
 * RuleSet v83 — make the approved $5 sub-0.20 clip the size that BOOKS
 * (Lane A ask rec-51b9d2983c5c, approved 2026-12-25 19:29:37Z via the approvals inbox).
 *
 *   c200LongshotBandFactor   3.5  →  1.0     (<0.20 entries; the band map no longer re-inflates
 *                                             the v81 $5 band clip)
 *
 * WHY.  v81 (apr-rec-471f07be55d0) put a $5 clip on the 0.0-0.2 band in c200BandClipCaps, but the
 * clip is applied to the DECISION size in scripts/score-trades.ts (~L1143) and mapBankroll200Size
 * (src/lib/paper.ts:100) then maps that size a second time: percent=(5-0.25)/(20-0.25)=0.24051,
 * size = 0.2 + percent*19.8 = 4.962, and with c200LongshotBandFactor=3.5 that becomes
 * 4.962*3.5 = $17.37 — 3.47x the approved cap.  The 0.20-0.40 band is unaffected because its map
 * factor is 1.0, which is why 23/23 post-v81 legs there booked $4.96.
 *
 * MEASURED (prisma/dev.db mode=ro, botId='BANKROLL_200', isDemo=0, level=one leg, clock=2026-12-25
 * 20:0x CST): post-v81 (DecisionJournal.ruleSetVersion>=81) sub-0.20 legs n=5, 4 of 5 booked
 * $17.37 (cost $74.43, all unfilled so zero realised loss yet; one leg at entryPrice 0.200 booked
 * $4.96 because the band check ran at the 0.20 boundary).  Live-era (ruleSetVersion>=68)
 * fillStatus='filled' settled sub-0.20 legs: n=57, 56 booked > $5.05, cost $2,535.19,
 * realised -$811.23 — the band the $5 cap was approved to shrink.
 *
 * EFFECT: only 0.05-0.20 legs move (c200LongshotBandFloor=0.05 leaves sub-0.05 untouched, and the
 * band map's `entryPrice < 0.2 && >= longshotFloor` is the only reader in a decision path;
 * kellyEnabled=0 today, so the Kelly rail's legacyEquiv reader is inert).  A sub-0.20 leg clipped
 * to $5 now books $4.96 instead of $17.37 — the same size the 0.20-0.40 cap already books.  The
 * v81 forward read (30 filled sub-0.20 legs at the capped clip) is unchanged and now finally
 * measures at the capped clip.
 *
 * REVERT: npx tsx scripts/apply-v83-c200-longshot-factor-1.ts --revert --yes   (field back to 3.5)
 *
 *   npx tsx scripts/apply-v83-c200-longshot-factor-1.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-v83-c200-longshot-factor-1.ts --yes      # apply as the next RuleSet row
 *   npx tsx scripts/apply-v83-c200-longshot-factor-1.ts --revert --yes
 */
import { applyRuleChanges, getActiveRules, type Rules, type RuleChangeProposal } from "../src/lib/rules";
import { log } from "../src/lib/redact";
import {
  assertRuleFieldHasReader,
  assertRuleFieldImplemented,
  countRuleFieldReaders,
} from "../src/lib/rule-field-guard";
import { readdirSync, statSync } from "node:fs";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const FIELD = "c200LongshotBandFactor" as const;
const CURRENT = 3.5;
const NEXT = 1.0;

const REASON =
  "THE APPROVED $5 SUB-0.20 CLIP WAS BEING RE-INFLATED 3.47x BY THE BAND MAP. v81 clips the " +
  "decision size to $5, then mapBankroll200Size maps 5 -> 4.962 and c200LongshotBandFactor=3.5 " +
  "turns that into $17.37 booked. Set the factor to 1.0 so a clipped sub-0.20 leg books $4.96, " +
  "the same size the 0.20-0.40 cap already books. Approved 2026-12-25 19:29:37Z " +
  "(apr-rec-51b9d2983c5c).";

const EVIDENCE =
  "prisma/dev.db mode=ro, BANKROLL_200 isDemo=0, level=one leg, clock=2026-12-25 20:0x CST: " +
  "post-v81 (ruleSetVersion>=81) sub-0.20 n=5, 4 booked $17.37 (cost $74.43, 0 filled); " +
  "live-era (ruleSetVersion>=68) fillStatus='filled' settled sub-0.20 n=57, 56 booked >$5.05, " +
  "cost $2,535.19, realised -$811.23. 0.20-0.40 post-v81 books $4.96 (map factor 1.0). " +
  "Only 0.05-0.20 moves (c200LongshotBandFloor=0.05; kellyEnabled=0 so the Kelly rail is inert).";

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

function mapSub020(size: number, factor: number): number {
  const percent = (size - 0.25) / (20.0 - 0.25);
  return (0.2 + percent * (20.0 - 0.2)) * factor;
}

async function main() {
  const apply = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");

  const { version, rules } = await getActiveRules();
  const cur = Number((rules as unknown as Record<string, unknown>)[FIELD]);
  const next = revert ? CURRENT : NEXT;

  log(`active rules v${version}: ${FIELD} = ${cur}`);
  const sources = [
    ...readSourceTree(join(process.cwd(), "src")),
    ...readSourceTree(join(process.cwd(), "scripts")),
  ];
  assertRuleFieldImplemented(FIELD);
  const readers = countRuleFieldReaders(FIELD, sources);
  log(`  guard: ${FIELD} -> ${readers} reader file(s)`);
  assertRuleFieldHasReader(FIELD, readers);
  log("");
  log(`  ${FIELD}  ${cur} -> ${next}`);
  log(
    `    effect: a $5-clipped sub-0.20 leg books $${mapSub020(5, next).toFixed(2)} instead of ` +
      `$${mapSub020(5, cur).toFixed(2)} (mapBankroll200Size on the clipped decision size).`
  );
  log(`  revert: npx tsx scripts/apply-v83-c200-longshot-factor-1.ts --revert --yes`);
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
  log(`RuleSet v${res.newVersion} activated; ${FIELD} = ${next}`);
}

main().catch((e) => {
  log(`FAILED: ${(e as Error).message}`);
  process.exit(1);
});
