/**
 * RuleSet v81 — the sub-0.20 clip cap (Lane A ask rec-471f07be55d0, approved 2026-12-22 10:15Z).
 *
 *   c200BandClipCaps   "0.20-0.40:5"  →  "0.0-0.2:5,0.20-0.40:5"
 *
 * WHY (measured 2026-12-22, prisma/dev.db mode=ro, C-200, isDemo=0, closed|resolved, fillStatus='filled'):
 *   The sub-0.20 band is 75 filled legs, $3,412.51 of cost, PnL -$868.91 (ROI -25.5%, win 10.7% against a
 *   12.8% price) — 87% of the lane's lifetime filled loss of -$1,003.78. Excluding it the lane is -$134.87
 *   (ROI -4.0%, win 45.4%). Inside the band the loss is SIZE, not truth: by copy score 70-80 is -$305.32
 *   (14 legs, avg size $73.9) and 80+ is -$746.49 (19 legs, avg size $81.9), while <60 is +$87.48 (34 legs).
 *   The ask said "cap at a probe size (~$5) or block outright"; a $5 cap is the reversible choice — it keeps
 *   observing the band (the forward read needs legs) and clamps the size, not the admission.
 *
 * FORWARD READ (pre-registered on the ask): 30 filled sub-0.20 legs at the capped clip; decision rule = keep
 * the cap only if the followed cohort's price-normalised excess is negative with a market-clustered CI
 * excluding zero, else revert. Nothing else in the cut changes: the $5 0.20-0.40 cap stays as it is.
 *
 *   npx tsx scripts/apply-v81-c200-sub20-clip-cap.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-v81-c200-sub20-clip-cap.ts --yes      # apply as the next RuleSet row
 *   npx tsx scripts/apply-v81-c200-sub20-clip-cap.ts --revert --yes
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

const FIELD = "c200BandClipCaps" as const;
const CURRENT = "0.20-0.40:5";
const NEXT = "0.0-0.2:5,0.20-0.40:5";

const REASON =
  "THE SUB-0.20 BAND IS THE LANE'S LOSS ENGINE. Filled lifetime: 75 legs, $3,412.51 cost, -$868.91 " +
  "(-25.5% ROI, win 10.7% vs a 12.8% price) = 87% of the lane's -$1,003.78 filled loss; ex it the lane is " +
  "-$134.87 (-4.0%). The loss is size: score 70-80 -$305.32 (14 legs, avg $73.9), 80+ -$746.49 (19 legs, avg " +
  "$81.9). A $5 clip is the reversible half of the approved ask (cap at a probe size vs block) - it clamps the " +
  "size, not the admission, so the pre-registered forward read still sees legs.";
const EVIDENCE =
  "drafts/c200-winrate-research-20261222.md + drafts/c200-ml-probe-and-lever-scan-20261222.md (prisma/dev.db " +
  "mode=ro, botId='BANKROLL_200', isDemo=0, status IN ('closed','resolved'), fillStatus='filled'): band <0.20 " +
  "n=75 cost $3,412.51 pnl -$868.91 ROI -25.5% win 10.7% price 12.8%; 0.20-0.40 n=215 -$156.26 (-6.9%); " +
  "0.40-0.60 n=109 -$3.90; 0.60-0.80 n=112 +$25.29. By era: v68-v76 sub-0.20 n=50 -$789.73 (avg $48.2, max " +
  "$100); v77 n=2 +$78.50; v78 n=4 -$80.00 at $20 clips. Forward read: 30 filled sub-0.20 legs at the capped " +
  "clip; keep only if the cohort's clustered excess CI excludes zero, else revert.";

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
  const cur = String((rules as unknown as Record<string, unknown>)[FIELD] ?? "");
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
  log(`    effect: a C-200 entry priced in [0.0, 0.20) has its clip clamped to $5 (journaled [BAND-CLIP]); the $5 cap on 0.20-0.40 stays.`);
  log(`  revert: npx tsx scripts/apply-v81-c200-sub20-clip-cap.ts --revert --yes`);
  log("");

  if (!apply) {
    log("DRY RUN — nothing written. Re-run with --yes to write the row.");
    return;
  }

  const changes: RuleChangeProposal[] = [
    {
      field: FIELD as keyof Rules,
      newValue: next,
      reason: revert
        ? `${REASON} | REVERT to "${CURRENT}".`
        : REASON,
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
