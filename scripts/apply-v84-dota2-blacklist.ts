/**
 * RuleSet v84 — the approved dota2 class block (Lane A ask rec-5c588ce338eb,
 * approved 2026-12-30 21:32:18Z via the approvals inbox).
 *
 *   c200Blacklist   [12 slugs]  →  [13 slugs: + "dota2"]
 *
 * WHY.  dota2 is the single worst vertical on the C-200 book and the only one of the
 * top-5 loss families still OPEN for C-200: standardBlacklist already lists dota2, the
 * v45 per-bot category gate (scripts/score-trades.ts:900) matches the observed trade's
 * marketCategory, and every dota2 leg carries marketCategory='dota2' (0 blank rows).
 * The code comment beside that gate ("dota2/elon are C-200-positive while
 * STANDARD-negative, verified 2026-09-03") is a stale measurement: dota2 was positive
 * Jul-Sep 2026 and has lost every month since October.
 *
 * MEASURED (prisma/dev.db mode=ro, BANKROLL_200, isDemo=0, status closed|resolved,
 * level=one leg, positions-only = fillStatus<>'unfilled', local Chicago days,
 * clock 2026-12-31 18:0x CST):
 *   all-time dota2: 370 legs / 299 positions / -$788.88 on $3,018.31 (-26.1%),
 *     win 42.1% vs avg entry 0.387; ex-dota2 all-time +$3,443.31.
 *   90d dota2: 276 legs / 207 positions / -$1,032.32 on $2,286.02 (-45.2%),
 *     win 31.9% vs avg entry 0.345; monthly Oct -$171.88, Nov -$623.91, Dec -$200.39.
 *   settled gate window 2026-12-22..12-28: dota2 -$139.63 of the -$136.39 window
 *     (ex-dota2 +$3.24); last 7d: dota2 -$99.23 of -$100.44 (ex-dota2 -$1.21);
 *     last 30d: dota2 -$200.39 of -$403.63 (ex-dota2 -$203.24).
 *   Approval evidence (scripts/profit-20261230.py): post-v83 dota2 = 34 filled legs,
 *     -$110.36 on $173.67 (-63.5%, CI [-94.8,-21.5]), hit 11.8% vs mean price 26.9%.
 *
 * SCOPE: ONE field. Nothing else moves — standardBlacklist is untouched (already lists
 * dota2), c200BandClipCaps / c200LongshotBandFactor / c200BandSizeFactor / every hour
 * gate stay as they are, and every other category (elon, will, …) stays open.
 *
 * REVERT: npx tsx scripts/apply-v84-dota2-blacklist.ts --revert --yes
 *         (c200Blacklist back to the 12-slug v83 list; or re-activate RuleSet v83)
 *   npx tsx scripts/apply-v84-dota2-blacklist.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-v84-dota2-blacklist.ts --yes      # apply as the next RuleSet row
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

const FIELD = "c200Blacklist" as const;
const CURRENT = [
  "cs2",
  "lol",
  "nfl",
  "val",
  "swe2",
  "clacton",
  "bitcoin",
  "sea",
  "itf",
  "mls",
  "clf",
  "nevada",
];
const NEXT = [...CURRENT, "dota2"];

const REASON =
  "dota2 IS THE LANE'S LOSS ENGINE AND THE ONLY TOP LOSS FAMILY STILL OPEN TO C-200. " +
  "All-time: 370 legs / 299 positions / -$788.88 on $3,018.31 (-26.1%), win 42.1% vs avg entry 0.387. " +
  "90d: 276 legs / 207 positions / -$1,032.32 on $2,286.02 (-45.2%), win 31.9% vs 0.345; monthly Oct " +
  "-$171.88, Nov -$623.91, Dec -$200.39. Settled gate window 2026-12-22..12-28: dota2 -$139.63 of " +
  "-$136.39 (ex-dota2 +$3.24); last 7d -$99.23 of -$100.44 (ex-dota2 -$1.21); last 30d -$200.39 of " +
  "-$403.63. Approved 2026-12-30 21:32:18Z (apr-rec-5c588ce338eb).";

const EVIDENCE =
  "scripts/profit-20261230.py + prisma/dev.db mode=ro, BANKROLL_200 isDemo=0, positions-only " +
  "(fillStatus<>'unfilled'), local Chicago days, clock 2026-12-31 18:0x CST: all-time dota2 -$788.88 " +
  "on $3,018.31 (ex-dota2 +$3,443.31); 90d -$1,032.32 on $2,286.02 (-45.2%); gate window " +
  "2026-12-22..28 dota2 -$139.63 vs window -$136.39; last 7d -$99.23 vs -$100.44. Post-v83 dota2 " +
  "(approval evidence): 34 filled legs, -$110.36 on $173.67 (-63.5%, CI [-94.8,-21.5]), hit 11.8% vs " +
  "mean price 26.9%. 39/39 post-v83 dota2 legs carry marketCategory='dota2'; v45 gate at " +
  "scripts/score-trades.ts:900 blocks on t.marketCategory.";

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

function asList(v: unknown): string[] {
  return Array.isArray(v) ? (v as string[]) : [];
}

async function main() {
  const apply = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");

  const { version, rules } = await getActiveRules();
  const cur = asList((rules as unknown as Record<string, unknown>)[FIELD]);
  const next = revert ? CURRENT : NEXT;
  const added = next.filter((s) => !cur.includes(s));
  const removed = cur.filter((s) => !next.includes(s));

  log(`active rules v${version}: ${FIELD} = ${JSON.stringify(cur)} (${cur.length} slugs)`);
  const sources = [
    ...readSourceTree(join(process.cwd(), "src")),
    ...readSourceTree(join(process.cwd(), "scripts")),
  ];
  assertRuleFieldImplemented(FIELD);
  const readers = countRuleFieldReaders(FIELD, sources);
  log(`  guard: ${FIELD} -> ${readers} reader file(s)`);
  assertRuleFieldHasReader(FIELD, readers);
  log("");
  log(`  ${FIELD}  ${cur.length} -> ${next.length} slugs`);
  log(`    added:   ${JSON.stringify(added)}`);
  log(`    removed: ${JSON.stringify(removed)}`);
  log(
    `    effect: the v45 per-bot category gate stops C-200 copies whose observed trade ` +
      `marketCategory is in the added set (standardBlacklist untouched).`
  );
  log(`  revert: npx tsx scripts/apply-v84-dota2-blacklist.ts --revert --yes`);
  log("");

  if (!apply) {
    log("DRY RUN — nothing written. Re-run with --yes to write the row.");
    return;
  }

  const changes: RuleChangeProposal[] = [
    {
      field: FIELD as keyof Rules,
      newValue: next,
      reason: revert ? `${REASON} | REVERT to the v83 list.` : REASON,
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
