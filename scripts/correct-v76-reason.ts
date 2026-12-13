/**
 * correct-v76-reason.ts — make the v76 rule description state what v76 actually does.
 *
 * WHY (self-audit 2026-12-13, Lane B — a label that lies)
 *   RuleChange v76's `reason` begins "HALT the C-200 Kelly main path." It does not halt anything:
 *   scripts/score-trades.ts:927 gates `isKellyCandidate` on `rules.kellyEnabled === 1`, and with
 *   kellyEnabled=0 the leg FALLS THROUGH to legacy sizing and still opens ("kellyEnabled=0 ->
 *   legacy path untouched"). That was established in commit 97fc10e4 ("correction: v76 re-sizes, it
 *   does not halt") and the description was never fixed, so src/lib/report.ts:1112 has printed a
 *   false claim into every EOD report since 2026-12-12 — the operator reads "halted" and believes
 *   the risk stopped while the 0.20-0.40 band keeps trading at legacy size.
 *   The same sentence also said the change was "never applied" because it was written before it was
 *   applied; RuleSet v76 has been active since 2026-12-12T22:54 CT.
 *
 * WHAT IT DOES
 *   Appends a dated, explicitly-marked correction to the stored reason. The original text is kept
 *   verbatim (no erasure of the error record), and the correction is idempotent: a second run is a
 *   no-op. Nothing about `rulesJson`, RuleSet rows, sizing or admission changes — this script only
 *   edits the prose that the daily report renders.
 *
 * REVERT: delete the appended paragraph (it is the text between the marker "CORRECTION 2026-12-13"
 *   and the end of the string) — or re-run with --revert, which strips it.
 *
 * Run:
 *   npx tsx scripts/correct-v76-reason.ts            # dry run, prints before/after, writes nothing
 *   npx tsx scripts/correct-v76-reason.ts --yes      # apply
 *   npx tsx scripts/correct-v76-reason.ts --revert --yes
 */

import { prisma } from "../src/lib/db";

const VERSION = 76;
const MARKER = "CORRECTION 2026-12-13 (self-audit, Lane B)";
// Delimited with guillemets so the block can be stripped exactly on --revert regardless of where
// it sits (it is PREFIXED, so the first thing a reader of the EOD line sees is the correction and
// not the false claim it corrects — the report renders the stored reason verbatim, longest-first).
const CORRECTION =
  `«${MARKER}: this change does NOT halt the C-200 Kelly main path. ` +
  `scripts/score-trades.ts gates the Kelly branch on rules.kellyEnabled === 1, so with kellyEnabled=0 ` +
  `the copy falls through to LEGACY sizing and still opens, at legacy size; the band it was aimed at ` +
  `keeps trading. What v76 actually does is (a) clip C-200 to $5 inside the 0.20-0.40 band and ` +
  `(b) hold the 0.60-0.80 factor at 0.5. "Never applied" was true when this text was written; the ` +
  `change was applied as RuleSet v76 on 2026-12-12 22:54 CT. Anything that BLOCKS the loss is a ` +
  `separate change (rec-faed4a541a48, entry floor 0.20). See commit 97fc10e4.» `;
const BLOCK_RE = /«CORRECTION 2026-12-13[^»]*»\s*/;
// The first application of this fix appended an un-delimited copy of the same paragraph; recognise
// and drop it too so this script normalises either shape instead of stacking corrections.
const LEGACY_RE = /\s*CORRECTION 2026-12-13 \(self-audit, Lane B\): this change does NOT halt[\s\S]*$/;

async function main() {
  const yes = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");

  const rs = await prisma.ruleSet.findUnique({ where: { version: VERSION } });
  if (!rs) throw new Error(`RuleSet v${VERSION} not found`);
  const rc = await prisma.ruleChange.findFirst({
    where: { newRuleSetId: rs.id },
    orderBy: { createdAt: "desc" },
  });
  if (!rc) throw new Error(`no RuleChange row points at RuleSet v${VERSION}`);

  const before = rc.reason;
  const has = before.includes(MARKER);
  const stripped = before.replace(BLOCK_RE, "").replace(LEGACY_RE, "").replace(/\s+$/, "");
  const after = revert ? stripped : CORRECTION + stripped;

  console.log(`RuleChange ${rc.id} (v${VERSION}, created ${rc.createdAt.toISOString()})`);
  console.log(`starts with: ${JSON.stringify(before.slice(0, 60))}`);
  console.log(`contains correction already: ${has}`);
  console.log(`before ${before.length} chars -> after ${after.length} chars`);
  if (after === before) {
    console.log("nothing to do.");
    return;
  }
  console.log("\n--- appended text ---\n" + (revert ? "(stripped)" : CORRECTION.trim()));
  if (!yes) {
    console.log("\nDRY RUN — pass --yes to write.");
    return;
  }
  await prisma.ruleChange.update({ where: { id: rc.id }, data: { reason: after } });
  const check = await prisma.ruleChange.findUnique({ where: { id: rc.id }, select: { reason: true } });
  console.log(`\nwritten. stored reason now ${check!.reason.length} chars, has marker: ${check!.reason.includes(MARKER)}`);
}

main()
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  })
  .finally(() => prisma.$disconnect());
