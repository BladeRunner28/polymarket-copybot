/**
 * RuleSet v77 — the two Lane A writes the operator approved on 2026-12-13 08:33Z
 * (`apr-rec-faed4a541a48`, `apr-rec-802219499b97`), applied by the review job under the
 * operator's 2026-12-13 08:32Z approval of `apr-rec-d1d9a7995515` option (a)
 * ("this review job executes an approved Lane A item on its next run").
 *
 *   c200MainPathMinEntryPrice   0 (absent→0)  → 0.20   refuse C-200 MAIN-PATH entries below 0.20
 *   c200SkipBandRange           "0.4-0.6"     → ""     C-200 stops hard-skipping the 0.40–0.60 band
 *
 * NOT INCLUDED, deliberately: `standardSkipBandRange` stays "0.4-0.6" (the flow relax is
 * C-200-only by the approval's own wording), and `c200BandSizeFactor` stays 0.5.
 *
 * WHY THE 0.20 MAIN-PATH FLOOR (faed4a541a48)
 *   100% of the 25-leg Kelly cohort's loss sits in px<0.20: 8 legs, 0 wins, -$653.04 = 86.1%
 *   of the loss on 69% of the risk, CI [-100.0,-94.2]. The filter blocks 8 legs carrying
 *   $653.04 of loss and $0.00 of gain, and retains 17 legs / 4 wins / -$105.48. The short-TTR
 *   lane books the IDENTICAL band, era and universe at +$297.78 (+78.4%, n=19), so this is a
 *   PATH problem and the lane must stay untouched: implementing it as c200SkipBandRange
 *   '0-0.2' would be lane-blind and costs the lane +$280.41. Book: -$458.01 as booked →
 *   +$137.98 under v76 → +$302.85 with v76 + this floor.
 *   This is the load-bearing change: v76's kellyEnabled=0 only RE-SIZES (see commit 97fc10e4),
 *   it leaves the band that carries 86.1% of the loss trading at legacy size.
 *   REVERT: one field back to 0 = inert. No PaperTrade row is retro-edited.
 *
 * WHY THE 0.4–0.60 RELAX (802219499b97)
 *   c200SkipBandRange 0.4-0.6 is 46% of ALL lane refusals (701 block instances / 505 wmd over
 *   30d). Lifting it for C-200 alone adds +16.8 wallet-market-days/day and +3.9 filled
 *   legs/day (3.93 → ~7.8), halving the wait for the n>=300 filled lane legs the short-TTR
 *   lane needs before ANY size increase is licensed (46 → ~23 days). The admitted population
 *   measures -1.56% ROI on n=553 lane legs, CI [-9.9%,+6.5%] (includes zero) = about -$0.04
 *   per added leg at ~$2.37 dead-zone clips; notional-weighted lane ROI dilutes +18.7% →
 *   ~+14.0%. Do NOT also loosen drift: zero sole-blocked rows at admissible score, -4.9%/leg.
 *   `c200DeadZoneBandFactor` 0.125 is unchanged, so these legs still book token size.
 *   REVERT: one field back to "0.4-0.6"; no other coupling.
 *
 * BOTH FIELDS HAVE REAL READERS and this script proves it before writing:
 *   c200MainPathMinEntryPrice -> scripts/score-trades.ts (main-path admission gate, lane-scoped)
 *   c200SkipBandRange         -> scripts/score-trades.ts:1211 (band-skip gate)
 * The guard exists because of the `c200BandClipCaps` failure mode: a field approved 2026-11-11
 * with zero readers sat inert for 20 days while everyone believed it was live.
 *
 *   npx tsx scripts/apply-v77-mainpath-floor-band-relax.ts            # dry run, writes nothing
 *   npx tsx scripts/apply-v77-mainpath-floor-band-relax.ts --yes      # apply as the next RuleSet row
 *   npx tsx scripts/apply-v77-mainpath-floor-band-relax.ts --revert --yes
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

const FLOOR_FIELD = "c200MainPathMinEntryPrice" as const;
const BAND_FIELD = "c200SkipBandRange" as const;

const FLOOR_REASON =
  "Refuse C-200 MAIN-PATH entry below 0.20. 100% of the 25-leg Kelly cohort's loss sits in " +
  "px<0.20: 8 legs, 0 wins, -$653.04 = 86.1% of the loss on 69% of the risk, CI [-100.0,-94.2]; " +
  "the filter blocks 8 legs carrying $653.04 of loss and $0.00 of gain and retains 17 legs / 4 " +
  "wins / -$105.48. Main-path-scoped because the short-TTR lane books the IDENTICAL band, era " +
  "and universe at +78.4% (n=19) - a lane-blind c200SkipBandRange '0-0.2' would cost the lane " +
  "+$280.41. Book: -$458.01 as booked -> +$137.98 under v76 -> +$302.85 with v76 + this floor. " +
  "This is the load-bearing change; v76's kellyEnabled=0 only re-sizes (commit 97fc10e4).";
const FLOOR_EVIDENCE =
  "drafts/kelly-path-forensics-20261212.md + scripts/kelly-path-forensics-20261212.py reproduce " +
  "the n=25 / 4 wins / -$758.52 on $959.42 headline exactly, then decompose it. Scales at the " +
  "33-leg cut (9 legs, -$678.04, $0 gain). Approved by the operator 2026-12-13 08:33Z " +
  "(apr-rec-faed4a541a48). REFUTATION: a forward main-path sub-0.20 cohort that clears " +
  "break-even at n>=25 reopens the floor.";

const BAND_REASON =
  "C-200 stops hard-skipping the 0.40-0.60 band. c200SkipBandRange 0.4-0.6 was 46% of all lane " +
  "refusals (701 block instances / 505 wmd over 30d); lifting it for C-200 alone adds +16.8 " +
  "wallet-market-days/day and +3.9 filled legs/day (3.93 -> ~7.8), halving the wait for the " +
  "n>=300 filled lane legs a size increase requires (46 -> ~23 days). Admitted population " +
  "measures -1.56% ROI on n=553 lane legs, CI [-9.9%,+6.5%] (includes zero) = about -$0.04 per " +
  "added leg at ~$2.37 dead-zone clips; notional-weighted lane ROI +18.7% -> ~+14.0%. " +
  "standardSkipBandRange is UNTOUCHED; c200DeadZoneBandFactor 0.125 is unchanged, so these legs " +
  "still book token size.";
const BAND_EVIDENCE =
  "drafts/c200-flow-constraint-20261212.md: 30-day window 22,708 skip rows -> 53,166 gate-block " +
  "instances, mutually-exclusive row histogram reconciles exactly " +
  "(6,655+6,251+7,789+1,155+854+4 = 22,708). 71% of refusals need >=2 gates lifted, so this is " +
  "the only clean single-gate lever on the lane. Do NOT also loosen drift: zero sole-blocked " +
  "rows at admissible score, -4.9%/leg. Approved by the operator 2026-12-13 08:33Z " +
  "(apr-rec-802219499b97). REFUTATION: forward 0.4-0.6 C-200 cohort with a market-clustered CI " +
  "excluding zero below -5% at n>=150 restores the skip.";

async function main() {
  const apply = process.argv.includes("--yes");
  const revert = process.argv.includes("--revert");
  // 2026-12-22 (apr-rec-66af948ffd79, approved 2026-12-21T16:46Z): the documented --revert wrote
  // BOTH fields, silently turning the c200MainPathMinEntryPrice 0.20 floor off as well. The
  // pre-registered stop (band-relax-prereg-20261213.md) names ONE field — c200SkipBandRange — so
  // the revert that executes the stop must be band-only and leave the floor where it is.
  const bandOnly = process.argv.includes("--band-only");

  const { version, rules } = await getActiveRules();
  const curFloor = Number((rules as unknown as Record<string, unknown>)[FLOOR_FIELD] ?? 0);
  const curBand = rules.c200SkipBandRange;

  const nextFloor = revert ? (bandOnly ? curFloor : 0) : 0.2;
  const nextBand = revert ? "0.4-0.6" : "";

  log(`active rules v${version}: ${FLOOR_FIELD} = ${curFloor}, ${BAND_FIELD} = ${JSON.stringify(curBand ?? "")}`);
  log("");

  const sources = [
    ...readSourceTree(join(process.cwd(), "src")),
    ...readSourceTree(join(process.cwd(), "scripts")),
  ];
  for (const f of [FLOOR_FIELD, BAND_FIELD]) {
    assertRuleFieldImplemented(f);
    const readers = countRuleFieldReaders(f, sources);
    log(`  guard: ${f} -> ${readers} reader file(s)`);
    assertRuleFieldHasReader(f, readers);
  }
  log("");

  log(`  ${FLOOR_FIELD}  ${curFloor} -> ${nextFloor}`);
  log(`    effect: ${nextFloor > 0
    ? "a C-200 MAIN-PATH copy priced below 0.20 is refused (journaled as a legBlock); the short-TTR lane and STANDARD are untouched."
    : "OFF — no main-path entry floor."}`);
  log(`  ${BAND_FIELD}  ${JSON.stringify(curBand ?? "")} -> ${JSON.stringify(nextBand)}`);
  log(`    effect: ${nextBand === ""
    ? "OFF — C-200 no longer hard-skips 0.40-0.60; standardSkipBandRange is unchanged."
    : "C-200 hard-skips entries priced in [0.40, 0.60)."}`);
  log(`  ${"standardSkipBandRange"}  ${JSON.stringify(rules.standardSkipBandRange)} (UNCHANGED — the relax is C-200-only)`);
  log(`  revert: npx tsx scripts/apply-v77-mainpath-floor-band-relax.ts --revert --yes`);
  log("");

  if (!apply) {
    log("DRY RUN — nothing written. Re-run with --yes to write the row.");
    return;
  }

  const changes: RuleChangeProposal[] = [];
  if (!bandOnly || nextFloor !== curFloor) {
    changes.push({
      field: FLOOR_FIELD as keyof Rules,
      newValue: nextFloor as number,
      reason: revert ? `${FLOOR_REASON} | REVERT to ${nextFloor} (${bandOnly ? "band-only revert: floor UNTOUCHED" : "off"}).` : FLOOR_REASON,
      evidence: FLOOR_EVIDENCE,
    });
  }
  changes.push({
    field: BAND_FIELD as keyof Rules,
    newValue: nextBand,
    reason: revert ? `${BAND_REASON} | REVERT to "0.4-0.6" (pre-registered stop at n=25: -19.5%, n=27: -14.7%).` : BAND_REASON,
    evidence: BAND_EVIDENCE,
  });
  const res = await applyRuleChanges(changes, "hermes");
  if (!res) {
    log("NO CHANGE WRITTEN — applyRuleChanges returned null.");
    process.exit(1);
  }
  log(`RuleSet v${res.newVersion} activated; ${FLOOR_FIELD} = ${nextFloor}, ${BAND_FIELD} = ${JSON.stringify(nextBand)}`);
}

main().catch((e) => {
  log(`FAILED: ${(e as Error).message}`);
  process.exit(1);
});
