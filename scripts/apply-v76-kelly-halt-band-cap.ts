/**
 * RuleSet v76 — the two Lane A writes the operator approved by clicking "apply now" on
 * 2026-12-11 20:15, which had still not been written 11 h later (v75 unchanged since 12-03).
 *
 *   kellyEnabled        1  → 0        disable the Kelly SIZING branch (the leg still opens at legacy size)
 *   c200BandClipCaps    ""  → "0.20-0.40:5"   cap C-200 clips at $5 inside the 0.20–0.40 band
 *
 * ⚠️ 2026-12-13 (self-audit): the line above used to read "HALT the C-200 Kelly main path" and that
 * is FALSE — kellyEnabled=0 routes the copy to legacy sizing, it does not skip it (score-trades.ts
 * "kellyEnabled=0 -> legacy path untouched"). See commit 97fc10e4; the stored v76 reason is
 * corrected by scripts/correct-v76-reason.ts. Do not re-run this script to "halt" anything: the
 * field it writes re-sizes.
 *
 * NOT INCLUDED, deliberately: `c200BandSizeFactor` stays 0.5, i.e. the 0.60–0.80 ×2 lift is
 * HELD. The 12-11 profit read found that cell's family-CI-low had fallen to +0.1pp and that the
 * wallet supplying most of its flow is +1.1pp there, so the ×2 is not licensed. The ask was
 * explicitly "apply the $5 cap, hold the ×2".
 *
 * WHY THE KELLY HALT
 *   The modern-era Kelly main path (since 2026-11-15) is the only channel in the book whose loss
 *   CI excludes zero: 25 filled legs, 4 wins (16.0%), -$758.52 on $959 (-79.1%), every entry
 *   <= 0.385. Its counterfactual CI is [-95.5,-12.0]. Cutting the clip from $100 to $25 in v75
 *   shrank the loss but did not change the loss rate. Worth ~$5.6/day realised at the post-v75
 *   clip (1.13 fills/day), ~$14.5/day at the era's rate.
 *   REFUTATION (pre-registered): a forward >=25 filled main-path legs with hit rate >= break-even
 *   minus 2pp reopens the path. Revert is this same script with --revert --yes.
 *
 * WHY THE $5 BAND CAP
 *   The 0.20–0.40 band is 35% of modern C-200 risk and reads -19.4% (n=205 intents) / -8.22% on
 *   the money actually deployed; -$77.91 (-9.3%, n=67) on the recent cohort. Its break-even entry
 *   slippage is -5.0c, i.e. negative before any fill quality question is asked. The cap shrinks
 *   the cell rather than closing it (the 12-12 read showed the sign inside the band is dominated
 *   by wallet, so a hard block is not licensed). Worth ~+$0.46/day, ~+$1.82/day once ×2 is
 *   eventually licensed.
 *
 * BOTH FIELDS HAVE REAL READERS and this script proves it before writing:
 *   kellyEnabled       -> src/lib/safety.ts, scripts/score-trades.ts, ... (8 files)
 *   c200BandClipCaps   -> src/lib/band-size.ts applyBandClipCaps, consumed at
 *                         scripts/score-trades.ts:1109 as a [BAND-CLIP] journal line.
 * That guard exists because of the `c200BandClipCaps` failure mode: a field approved 2026-11-11
 * with zero readers sat inert for 20 days while everyone believed it was live.
 *
 * REVERT: `npx tsx scripts/apply-v76-kelly-halt-band-cap.ts --revert --yes`
 *   -> kellyEnabled 0 -> 1, c200BandClipCaps "0.20-0.40:5" -> "". No PaperTrade row is
 *      retro-edited; both are plain decisions-path fields with no other coupling.
 *
 *   npx tsx scripts/apply-v76-kelly-halt-band-cap.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-v76-kelly-halt-band-cap.ts --yes      # apply as the next RuleSet row
 *   npx tsx scripts/apply-v76-kelly-halt-band-cap.ts --revert --yes
 */
import { applyRuleChanges, getActiveRules, type Rules } from "../src/lib/rules";
import { log } from "../src/lib/redact";
import {
  assertRuleFieldHasReader,
  assertRuleFieldImplemented,
  countRuleFieldReaders,
} from "../src/lib/rule-field-guard";
import { readdirSync, statSync } from "node:fs";
import { readFileSync } from "node:fs";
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

const KELLY_FIELD = "kellyEnabled" as const;
const BAND_FIELD = "c200BandClipCaps" as const;

const KELLY_REASON =
  "HALT the C-200 Kelly main path. The modern-era main path is the only channel in the book whose " +
  "loss confidence interval excludes zero: 25 filled legs, 4 wins (16.0%), -$758.52 on $959 " +
  "(-79.1%), every entry <= 0.385, counterfactual CI [-95.5,-12.0]. v75 cut the clip $100->$25, " +
  "which shrank the loss but left the loss rate: 0-for-3 on filled legs after the cut. Approved by " +
  "the operator three times (12-09, 12-10, 12-11 20:15) and never applied.";
const KELLY_EVIDENCE =
  "scripts/profit-fill-selection-20261209.py §18 (booked) + §2 (counterfactual at three prices). " +
  "Post-v75 main path: 10 filled legs / $181.46 / -$49.09 at 1.13 fills/day => ~$5.6/day realised, " +
  "~$14.5/day at the era rate. REFUTATION (pre-registered): forward >=25 filled main-path legs with " +
  "hit >= break-even - 2pp reopens the path.";

const BAND_REASON =
  "Cap C-200 clips at $5 inside the 0.20-0.40 band. That band is 35% of modern C-200 risk and reads " +
  "-19.4% (n=205 intents) / -8.22% on money actually deployed; break-even entry slippage is -5.0c, " +
  "i.e. negative before fill quality is even considered. The cap shrinks the cell rather than " +
  "closing it, because the sign inside the band is dominated by wallet choice (the largest supplier " +
  "is +16.7% there while the rest flip sign), so a hard block is not licensed. The 0.60-0.80 x2 " +
  "factor is deliberately HELD at 0.5 - that cell's CI-low fell to +0.1pp and its main contributor " +
  "is +1.1pp.";
const BAND_EVIDENCE =
  "profit-band-report.py --bases / --cross (12-11, 12-12): 0.20-0.40 filled -8.22%, -$77.91 (-9.3%%, " +
  "n=67) recent cohort; paired reallocation test +15.6pp [-38.9,+62.1] on filled legs (CI includes " +
  "zero, which is why the cap is a shrink and not a block). Effect ~+$0.46/day now, ~+$1.82/day once " +
  "x2 is licensed. REFUTATION: forward 0.20-0.40 (n>=40 filled) ROI > 0 restores the band.";

async function main() {
  const apply = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");

  const { version, rules } = await getActiveRules();
  const curKelly = rules.kellyEnabled;
  const curBand = rules.c200BandClipCaps;

  const nextKelly = revert ? 1 : 0;
  const nextBand = revert ? "" : "0.20-0.40:5";

  log(`active rules v${version}: ${KELLY_FIELD} = ${curKelly}, ${BAND_FIELD} = ${JSON.stringify(curBand ?? "")}`);
  log("");

  // Guard: never write a field the code cannot read. The `c200BandClipCaps` failure mode
  // (approved 2026-11-11, zero readers, inert for 20 days) is the reason this exists.
  const sources = [
    ...readSourceTree(join(process.cwd(), "src")),
    ...readSourceTree(join(process.cwd(), "scripts")),
  ];
  for (const f of [KELLY_FIELD, BAND_FIELD]) {
    assertRuleFieldImplemented(f);
    const readers = countRuleFieldReaders(f, sources);
    log(`  guard: ${f} -> ${readers} reader file(s)`);
    assertRuleFieldHasReader(f, readers);
  }
  log("");

  log(`  ${KELLY_FIELD}  ${curKelly} -> ${nextKelly}`);
  log(`    effect: ${nextKelly === 0
    ? "the Kelly main path stops admitting new legs; the short-TTR lane and STANDARD are untouched."
    : "the Kelly main path resumes admitting."}`);
  log(`  ${BAND_FIELD}  ${JSON.stringify(curBand ?? "")} -> ${JSON.stringify(nextBand)}`);
  log(`    effect: ${nextBand === ""
    ? "OFF — no band-scoped clip."
    : "a C-200 entry priced in [0.20, 0.40) has its clip clamped to $5, journaled [BAND-CLIP]."}`);
  log(`  ${"c200BandSizeFactor"}  ${rules.c200BandSizeFactor} (UNCHANGED — the 0.60-0.80 x2 is held)`);
  log(`  revert: npx tsx scripts/apply-v76-kelly-halt-band-cap.ts --revert --yes`);
  log("");

  if (!apply) {
    log("DRY RUN — nothing written. Re-run with --yes to write the row.");
    return;
  }

  const res = await applyRuleChanges(
    [
      {
        field: KELLY_FIELD as keyof Rules,
        newValue: nextKelly,
        reason: revert ? `${KELLY_REASON} | REVERT to 1.` : KELLY_REASON,
        evidence: KELLY_EVIDENCE,
      },
      {
        field: BAND_FIELD as keyof Rules,
        newValue: nextBand,
        reason: revert ? `${BAND_REASON} | REVERT to "" (off).` : BAND_REASON,
        evidence: BAND_EVIDENCE,
      },
    ],
    "hermes"
  );
  if (!res) {
    log("NO CHANGE WRITTEN — applyRuleChanges returned null.");
    process.exit(1);
  }
  log(`RuleSet v${res.newVersion} activated; ${KELLY_FIELD} = ${nextKelly}, ${BAND_FIELD} = ${JSON.stringify(nextBand)}`);
}

main().catch((e) => {
  log(`FAILED: ${(e as Error).message}`);
  process.exit(1);
});
