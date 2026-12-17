/**
 * RuleSet v78 — the Lane A bundle the operator approved on the approvals page:
 * `apr-rec-f22cc0090772` option (a) ("APPLY the bundle now, starting with
 * shortTtrPremiumBandFactor 2.0->4.0 via an apply-v78 script"), decided
 * 2026-12-16T19:37:00Z. This script ships item 1 of the six — the only one of
 * the bundle that is a RuleSet write:
 *
 *   shortTtrPremiumBandFactor   2.0  -> 4.0   (Lane A, apr-rec-3dee3a9b4062)
 *
 * Net clip on C-200 short-TTR 0.60-0.80 goes $9.92 -> $19.84 (the band factor is
 * lane-scoped: only the short-TTR branch reads this field — scripts/score-trades.ts
 * `bandFactors.premium`, and the main path keeps C200_BAND_DEFAULTS.premium 0.5,
 * STANDARD is untouched).
 *
 * WHY (apr-rec-3dee3a9b4062, approved 2026-12-14 15:46Z in the sweep, confirmed by
 * the operator's option (a) on rec-f22cc0090772):
 *   scripts/profit-20261214.py sections B,C,E (prisma/dev.db mode=ro; per-bet dedupe;
 *   market-clustered bootstrap). Short-TTR C-200 0.60-0.80 outcome-basis excess:
 *   30d n=208 hit 77.4% vs px 0.687 = +8.72pp CI [+2.77,+14.36]; 90d n=439 +4.58pp
 *   CI [+0.31,+8.55]; life n=593 +3.59pp CI [-0.06,+7.25]. Filled-only 30d n=56,
 *   ROI +8.46% CI [-8.84,+24.96], excess +7.95pp CI [-3.18,+18.00]. 205 markets/208
 *   bets; ex-top-wallet +12.24pp [+2.90,+20.65]. Breakeven entry = hit 77.4c vs
 *   68.7c paid (+8.7c headroom). Clip map: 0.0-0.2 $19.75 vs 0.6-0.8 $9.68.
 *   Contradiction carried on the item: 12-13 life excess -4.79pp does not reproduce;
 *   fs!='unfilled' life replication n=347 +2.09pp CI [-2.77,+6.87].
 *
 * PRE-REGISTERED REVERT BAR (on the item): 100 filled legs.
 *   REVERT: npx tsx scripts/apply-v78-shortttr-premium-netx2.ts --revert --yes
 *
 *   npx tsx scripts/apply-v78-shortttr-premium-netx2.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-v78-shortttr-premium-netx2.ts --yes      # apply as the next RuleSet row
 *   npx tsx scripts/apply-v78-shortttr-premium-netx2.ts --revert --yes
 */
import { applyRuleChanges, getActiveRules, type Rules } from "../src/lib/rules";
import { log } from "../src/lib/redact";
import {
  assertRuleFieldHasReader,
  assertRuleFieldImplemented,
  countRuleFieldReaders,
} from "../src/lib/rule-field-guard";
import { readdirSync, statSync, readFileSync } from "node:fs";
import { join } from "node:path";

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
      let st;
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
        /* unreadable file: not a reader */
      }
    }
  };
  walk(root);
  return out;
}

const FIELD = "shortTtrPremiumBandFactor" as const;

const REASON =
  "Restore net x2 on C-200 short-TTR 0.60-0.80: shortTtrPremiumBandFactor 2.0 -> 4.0. " +
  "Lane-scoped (only the short-TTR branch reads it; main path keeps C200_BAND_DEFAULTS.premium 0.5, " +
  "STANDARD untouched). Net clip on C-200 short-TTR 0.60-0.80 goes $9.92 -> $19.84. Short-TTR C-200 " +
  "0.60-0.80 outcome-basis excess: 30d n=208 hit 77.4% vs px 0.687 = +8.72pp CI [+2.77,+14.36]; " +
  "90d n=439 +4.58pp CI [+0.31,+8.55]; life n=593 +3.59pp CI [-0.06,+7.25]; filled-only 30d n=56 ROI " +
  "+8.46% CI [-8.84,+24.96]; ex-top-wallet +12.24pp [+2.90,+20.65]; clip map 0.0-0.2 $19.75 vs 0.6-0.8 $9.68.";

const EVIDENCE =
  "scripts/profit-20261214.py sections B,C,E (prisma/dev.db mode=ro; per-bet dedupe; market-clustered " +
  "bootstrap, 205 markets/208 bets). Approved 2026-12-14 15:46Z (apr-rec-3dee3a9b4062) and confirmed by " +
  "the operator 2026-12-16T19:37:00Z (apr-rec-f22cc0090772 option (a), 'APPLY the bundle now'). " +
  "REFUTATION (pre-registered revert bar): 100 filled legs. Contradiction carried on the item: 12-13 " +
  "life excess -4.79pp does not reproduce; fs!='unfilled' life replication n=347 +2.09pp CI [-2.77,+6.87].";

async function main() {
  const apply = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");

  const { version, rules } = await getActiveRules();
  const cur = (rules as unknown as Record<string, unknown>)[FIELD] ?? null;
  const next = revert ? 2.0 : 4.0;

  log(`active rules v${version}: ${FIELD} = ${cur}`);
  log("");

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
    `    effect: ${
      next === 4.0
        ? "C-200 short-TTR 0.60-0.80 clip doubles ($9.92 -> $19.84); main path and STANDARD untouched."
        : "back to the v71 value 2.0 (clip $9.92 on C-200 short-TTR 0.60-0.80)."
    }`
  );
  log(`  revert: npx tsx scripts/apply-v78-shortttr-premium-netx2.ts --revert --yes`);
  log("");

  if (!apply) {
    log("DRY RUN — nothing written. Re-run with --yes to write the row.");
    return;
  }

  const res = await applyRuleChanges(
    [
      {
        field: FIELD as keyof Rules,
        newValue: next,
        reason: revert ? `${REASON} | REVERT to 2.0.` : REASON,
        evidence: EVIDENCE,
      },
    ],
    "hermes"
  );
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
