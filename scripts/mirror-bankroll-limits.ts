/**
 * mirror:bankroll-limits — make BotBankroll's DISPLAY-ONLY size columns match the ceilings that
 * actually bind, and stop them drifting record-by-record.
 *
 * WHY THIS EXISTS
 * `BotBankroll.minPositionSize` / `maxPositionSize` are read by NOTHING that sizes a trade. They exist
 * so published reads can quote a lane's clip range (`scripts/profit-velocity.py` prints them verbatim
 * as `clip $min-$max`). The ceilings that bind live in `src/lib/safety.ts` + `rules.kellyMaxSizeUsd`.
 *
 * Those columns had no writer except a one-off hand edit, so they drifted silently every time a rule
 * moved. Measured 2026-12-10: RuleSet v75 (2026-12-03) cut `kellyMaxSizeUsd` 100 -> 25 and the
 * BANKROLL_200 row still advertised `maxPositionSize = 100`, which profit-velocity printed as
 * `clip $0.10-$100.00` against a book whose largest clip since v75 was $25.00 (measured: 136 C-200
 * legs opened after 2026-12-03T18:05:33Z, max $25.00, zero above 25). The monthly guard
 * (`copybot-verify-bankroll-limits`) would not have spoken until 2027-01-01.
 *
 * The arithmetic is NOT re-derived here: it calls `effectiveSizeLimits()` from src/lib/safety.ts, the
 * single definition, so there is no second copy to disagree with (the failure that put C-200's Kelly
 * ceiling on ML_LANE's row for 22 days).
 *
 * DISPLAY ONLY. This writes two numbers nobody enforces. It cannot change sizing, risk or booking; if
 * you want the CEILING to move, that is a RuleSet change (Lane A) applied through its own script.
 *
 *   npx tsx scripts/mirror-bankroll-limits.ts            # dry run, prints the diff, writes nothing
 *   npx tsx scripts/mirror-bankroll-limits.ts --apply    # write the mirrored values
 */
import { prisma } from "../src/lib/db";
import { effectiveSizeLimits } from "../src/lib/safety";
import { log, logError } from "../src/lib/redact";

async function main() {
  const apply = process.argv.includes("--apply");
  const rules = await prisma.ruleSet.findFirst({ where: { active: true }, orderBy: { version: "desc" } });
  const j = JSON.parse(rules?.rulesJson ?? "{}") as Record<string, unknown>;
  const kellyMaxSizeUsd = Number(j.kellyMaxSizeUsd ?? 0);
  log(`active RuleSet v${rules?.version} kellyMaxSizeUsd=${kellyMaxSizeUsd} (${apply ? "APPLY" : "dry run"})`);

  const rows = await prisma.botBankroll.findMany({ orderBy: { botId: "asc" } });
  if (rows.length === 0) {
    log("FAIL: no BotBankroll rows — nothing to mirror");
    process.exitCode = 1;
    return;
  }

  let changed = 0;
  for (const r of rows) {
    const { min, max } = effectiveSizeLimits(r.botId, kellyMaxSizeUsd);
    const same = Math.abs(r.minPositionSize - min) < 1e-9 && Math.abs(r.maxPositionSize - max) < 1e-9;
    const line = `${r.botId.padEnd(14)} ${String(r.minPositionSize).padStart(6)}-${String(r.maxPositionSize).padEnd(7)} -> ${String(min).padStart(6)}-${max}`;
    if (same) {
      log(`  ok    ${line}`);
      continue;
    }
    changed++;
    log(`  MIRROR ${line}`);
    if (apply) {
      await prisma.botBankroll.update({ where: { botId: r.botId }, data: { minPositionSize: min, maxPositionSize: max } });
    }
  }

  log(
    changed === 0
      ? "every display row already matches the enforced ceilings"
      : `${changed} row(s) ${apply ? "mirrored" : "would change (re-run with --apply)"} — DISPLAY-ONLY columns, no sizing path reads them`
  );
}

main()
  .catch((e) => {
    logError(e);
    process.exitCode = 1;
  })
  .finally(() => prisma.$disconnect());
