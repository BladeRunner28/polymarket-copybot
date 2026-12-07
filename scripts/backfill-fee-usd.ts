/**
 * backfill:fee — stamp the modelled taker fee onto PaperTrade rows (Lane A apply step).
 *
 * CARD `fee-booking-net-ledger`. This script is the APPLY half of the proposal in
 * drafts/fee-booking-net-ledger-20261112.md. It is DRY RUN BY DEFAULT: with no
 * flags it reads the book, prices every leg, prints the before/after table and
 * writes nothing.
 *
 * WHAT IT WRITES (only with --apply)
 *   feeUsd      entry taker fee in dollars  = size * rate * (1 - entryPrice)
 *   feeExitUsd  exit taker fee, only on status='closed' (a real sell), else 0
 *   feeRate     the rate used
 *   feeBasis    'proxy:<category>' | 'venue'  — which rate source priced this row
 *   NOTHING ELSE. `realizedPnl` is never touched: every historical figure, the PnL
 *   rollup and the cumulative series stay byte-identical. The net figure is derived
 *   at read time behind FEE_NET_LEDGER (see src/lib/fee.ts).
 *
 * PREREQUISITE (the operator's step — additive DDL, O(1) in SQLite):
 *   ALTER TABLE PaperTrade ADD COLUMN feeUsd REAL;
 *   ALTER TABLE PaperTrade ADD COLUMN feeExitUsd REAL;
 *   ALTER TABLE PaperTrade ADD COLUMN feeRate REAL;
 *   ALTER TABLE PaperTrade ADD COLUMN feeBasis TEXT;
 * or, equivalently, the four fields in prisma/schema.prisma + `npm run db:push`.
 * The script checks for the columns and refuses with that text if they are missing.
 *
 * USAGE
 *   npx tsx scripts/backfill-fee-usd.ts                       # dry run (default)
 *   npx tsx scripts/backfill-fee-usd.ts --basis=entry          # dry run, entry fee only
 *   npx tsx scripts/backfill-fee-usd.ts --apply --dump=data/backfill-fee-<date>.json
 *   npx tsx scripts/backfill-fee-usd.ts --revert --apply       # NULL every fee column
 *
 * BACKUP: --apply --dump=<path> writes every affected row (id, before, after) so the
 * write can be diffed or reversed row for row. --revert is the one-command undo.
 *
 * READ-ONLY NOTE: the dry run uses only SELECTs. Verified by printing the row count
 * and the SUM before/after in the same run.
 */

import * as fs from "fs";
import { prisma } from "../src/lib/db";
import { bookedFee, feeColumnsFor, needsFeeStamp, type FeeBasis } from "../src/lib/fee";

const APPLY = process.argv.includes("--apply");
const REVERT = process.argv.includes("--revert");
const basisArg = process.argv.find((a) => a.startsWith("--basis="));
const BASIS: FeeBasis = basisArg && basisArg.split("=")[1] === "entry" ? "entry" : "two";
const dumpArg = process.argv.find((a) => a.startsWith("--dump="));
const DUMP_PATH = dumpArg ? dumpArg.split("=")[1] : null;
const BATCH = 500;
/**
 * --only-null fills the gap the LIVE stamp cannot reach: rows that settled BEFORE
 * src/lib/paper.ts started writing the fee columns (2026-12-06). It is deliberately
 * narrow -- settled rows whose feeUsd is still NULL -- so it can never restamp a row
 * that already carries a newer reading, and it prices with `feeColumnsFor`, the law
 * the settlement path now uses (including the fill-aware zero for a leg the resolver
 * proved was never a position), so a gap-fill and a live settlement agree.
 * The default (no flag) run keeps its original whole-book, backfill-era semantics.
 */
const ONLY_NULL = process.argv.includes("--only-null");
/**
 * --zero-unfilled restates the class the fill resolver proved was never a position.
 *
 * WHY: the fee columns were first priced by a whole-book backfill, which charges every row;
 * the live law (`feeColumnsFor`) books 0/0 on `fillStatus='unfilled'`. So the historical rows
 * carry a fee for legs we never held. Measured 2026-12-07 (scripts/profit-fee-net.py §FN.9,
 * 30d, C-200 settled): 485 unfilled legs carry $348.75 = 66.4% of the whole fee bill and 10.3%
 * of the filled notional, which is exactly what a naive net-of-fee surface would charge.
 *
 * SCOPE IS DELIBERATELY NARROW: `fillStatus='unfilled' AND realizedPnl = 0` — the class
 * `bookedPnl()` already voids in the read path. The late-stamped class (unfilled stamp but
 * non-zero PnL) keeps its fee because it booked a result and may have filled late.
 * DRY RUN by default; `--apply` writes 0/0 with basis `unfilled` (rate kept) and prints the
 * before/after sums in the same run.
 */
const ZERO_UNFILLED = process.argv.includes("--zero-unfilled");

interface Row {
  id: string;
  botId: string;
  marketId: string;
  status: string;
  entryPrice: number;
  simulatedPositionSize: number;
  realizedPnl: number | null;
  feeUsd: number | null;
  feeExitUsd: number | null;
  fillStatus?: string | null;
}

function venueRateMap(): Map<string, number> {
  const out = new Map<string, number>();
  const p = "data/fee-schedules.jsonl";
  if (!fs.existsSync(p)) return out;
  for (const ln of fs.readFileSync(p, "utf8").split("\n")) {
    if (!ln.trim()) continue;
    try {
      const row = JSON.parse(ln);
      const r = row.resolvedRate ?? row.feeSchedule?.rate;
      if (row.slug && typeof r === "number") out.set(String(row.slug), r);
    } catch {
      /* a malformed capture line must not abort a backfill */
    }
  }
  return out;
}

async function columns(): Promise<Set<string>> {
  const rows = await prisma.$queryRawUnsafe<Array<{ name: string }>>(
    `SELECT name FROM pragma_table_info('PaperTrade')`
  );
  return new Set(rows.map((r) => r.name));
}

async function main() {
  const cols = await columns();
  const missing = ["feeUsd", "feeExitUsd", "feeRate", "feeBasis"].filter((c) => !cols.has(c));
  if (missing.length && !REVERT) {
    console.error(`COLUMNS MISSING on PaperTrade: ${missing.join(", ")}`);
    console.error("Apply the additive DDL first (O(1), NULL-safe), then re-run:");
    console.error("  ALTER TABLE PaperTrade ADD COLUMN feeUsd REAL;");
    console.error("  ALTER TABLE PaperTrade ADD COLUMN feeExitUsd REAL;");
    console.error("  ALTER TABLE PaperTrade ADD COLUMN feeRate REAL;");
    console.error("  ALTER TABLE PaperTrade ADD COLUMN feeBasis TEXT;");
    console.error("  (or add the fields to prisma/schema.prisma and run `npm run db:push`)");
    process.exitCode = 2;
    return;
  }

  if (ZERO_UNFILLED) {
    const where =
      `isDemo=0 AND fillStatus='unfilled' AND COALESCE(realizedPnl,0)=0` +
      ` AND status IN ('closed','resolved') AND (COALESCE(feeUsd,0)>0 OR COALESCE(feeExitUsd,0)>0)`;
    const agg = await prisma.$queryRawUnsafe<Array<{ n: number; ntl: number; fe: number; ne: number }>>(
      `SELECT COUNT(*) n, COALESCE(SUM(simulatedPositionSize),0) ntl,
              COALESCE(SUM(feeUsd),0) fe, COALESCE(SUM(feeExitUsd),0) ne
         FROM PaperTrade WHERE ${where}`
    );
    const r = agg[0] ?? { n: 0, ntl: 0, fe: 0, ne: 0 };
    const before = Number(r.fe) + Number(r.ne);
    console.log(`backfill:fee --zero-unfilled — ${APPLY ? "APPLY" : "DRY RUN"}`);
    console.log(
      `population: settled (closed|resolved) rows the fill resolver stamped unfilled with $0 booked PnL`
    );
    console.log(`  legs          ${Number(r.n)}`);
    console.log(`  notional      $${Number(r.ntl).toFixed(2)}  (a leg with no position: never at risk)`);
    console.log(
      `  fee before    $${before.toFixed(2)}  (entry $${Number(r.fe).toFixed(2)} + exit $${Number(r.ne).toFixed(2)})`
    );
    console.log(`  fee after     $0.00`);
    if (!APPLY) {
      console.log("\nDRY RUN — nothing written. Re-run with --apply --dump=<path> to write.");
      return;
    }
    const n = await prisma.$executeRawUnsafe(
      `UPDATE PaperTrade SET feeUsd = 0, feeExitUsd = 0, feeBasis = 'unfilled'
        WHERE ${where}`
    );
    console.log(`\nwrote ${n} rows: feeUsd=0, feeExitUsd=0, feeBasis='unfilled' (feeRate kept, realizedPnl untouched).`);
    return;
  }

  const rows = await prisma.$queryRawUnsafe<Row[]>(
    `SELECT id, botId, marketId, status, entryPrice, simulatedPositionSize, realizedPnl, feeUsd, feeExitUsd, fillStatus
       FROM PaperTrade WHERE isDemo = 0`
  );
  const population = ONLY_NULL ? rows.filter((r) => needsFeeStamp(r)) : rows;
  console.log(
    `backfill:fee — ${APPLY ? "APPLY" : "DRY RUN"}${REVERT ? " (REVERT)" : ""} · basis=${BASIS}` +
      (ONLY_NULL ? ` · ONLY-NULL (settled rows with no fee: ${population.length} of ${rows.length})` : "")
  );
  console.log(
    `BASIS: population = PaperTrade isDemo=0 ` +
      (ONLY_NULL
        ? `settled (closed|resolved) rows with feeUsd IS NULL (${population.length} of ${rows.length} in the book) `
        : `(${rows.length} rows) `) +
      `· cost basis = simulatedPositionSize (dollars at risk) · rate = venue schedule where captured, ` +
      `else the slug-keyword proxy · exit fee only on status='closed'` +
      (ONLY_NULL ? ` · a leg the resolver proved unfilled books 0 (live law)` : "")
  );

  if (REVERT) {
    if (!APPLY) {
      console.log("revert is a no-op without --apply; nothing written.");
      return;
    }
    const n = await prisma.$executeRawUnsafe(
      `UPDATE PaperTrade SET feeUsd = NULL, feeExitUsd = NULL, feeRate = NULL, feeBasis = NULL`
    );
    console.log(`reverted ${n} rows: fee columns NULL (realizedPnl untouched, as it always was).`);
    return;
  }

  const vrates = venueRateMap();
  const dump: Array<Record<string, unknown>> = [];
  let feeEntry = 0;
  let feeExit = 0;
  let notional = 0;
  let gross = 0;
  let venueRows = 0;
  const byStatus = new Map<string, { n: number; fee: number }>();

  const priceRow = (r: Row) => {
    const leg = {
      entryPrice: Number(r.entryPrice),
      simulatedPositionSize: Number(r.simulatedPositionSize),
      realizedPnl: r.realizedPnl === null ? 0 : Number(r.realizedPnl),
      status: r.status,
      marketId: r.marketId,
      fillStatus: r.fillStatus ?? null,
    };
    // ONLY-NULL must match what the settlement path would have written; the
    // whole-book run keeps the era's own law so a re-run reproduces its numbers.
    if (ONLY_NULL) {
      const c = feeColumnsFor(leg, { basis: BASIS, venueRates: vrates });
      return { entry: c.feeUsd, exit: c.feeExitUsd, rate: c.feeRate, rateSource: c.feeBasis };
    }
    const f = bookedFee(leg, { basis: BASIS, venueRates: vrates });
    return { entry: f.entry, exit: f.exit, rate: f.rate, rateSource: f.rateSource };
  };

  for (const r of population) {
    const f = priceRow(r);
    feeEntry += f.entry;
    feeExit += f.exit;
    notional += Number(r.simulatedPositionSize);
    gross += Number(r.realizedPnl ?? 0);
    if (f.rateSource === "venue") venueRows += 1;
    const s = byStatus.get(r.status) ?? { n: 0, fee: 0 };
    s.n += 1;
    s.fee += f.entry + f.exit;
    byStatus.set(r.status, s);
    if (DUMP_PATH) {
      dump.push({
        id: r.id,
        before: { feeUsd: r.feeUsd, feeExitUsd: r.feeExitUsd },
        after: { feeUsd: f.entry, feeExitUsd: f.exit, feeRate: f.rate, feeBasis: f.rateSource },
        realizedPnl: r.realizedPnl,
      });
    }
  }

  const totalFee = feeEntry + feeExit;
  console.log("");
  console.log(
    `${"status".padEnd(10)} ${"rows".padStart(6)} ${"fee $".padStart(10)}`
  );
  for (const st of ["open", "closed", "resolved"]) {
    const s = byStatus.get(st);
    if (s) console.log(`${st.padEnd(10)} ${String(s.n).padStart(6)} ${s.fee.toFixed(2).padStart(10)}`);
  }
  console.log("");
  console.log(`rows priced          ${population.length}${ONLY_NULL ? ` (of ${rows.length} in the book)` : ""}`);
  console.log(`notional             $${notional.toFixed(2)}${ONLY_NULL ? "   (priced rows only)" : ""}`);
  console.log(`gross realizedPnl    $${gross.toFixed(2)}   (UNCHANGED by this script)`);
  // A zero-size population (e.g. --only-null once the gap is closed) must print
  // "n/a", not "NaN%": a percentage of nothing is not a number.
  const pctOf = (x: number) => (notional > 0 ? `${((100 * x) / notional).toFixed(2)}% of notional` : "n/a (no priced rows)");
  console.log(`entry fee            $${feeEntry.toFixed(2)}  = ${pctOf(feeEntry)}`);
  console.log(`exit fee (closed)    $${feeExit.toFixed(2)}`);
  console.log(`total fee            $${totalFee.toFixed(2)}  = ${pctOf(totalFee)}`);
  console.log(`net after fee        $${(gross - totalFee).toFixed(2)}   (${pctOf(gross - totalFee)})`);
  console.log(`venue-rate rows      ${venueRows} of ${population.length} (${((100 * venueRows) / Math.max(population.length, 1)).toFixed(2)}%)`);
  if (DUMP_PATH) {
    fs.writeFileSync(DUMP_PATH, JSON.stringify({ generatedAt: new Date().toISOString(), basis: BASIS, rows: dump }, null, 2));
    console.log(`dump written         ${DUMP_PATH} (${dump.length} rows)`);
  }

  if (!APPLY) {
    console.log("");
    console.log("DRY RUN — nothing written. Re-run with --apply (and --dump=<path>) to stamp the rows.");
    return;
  }

  let written = 0;
  for (let i = 0; i < population.length; i += BATCH) {
    const chunk = population.slice(i, i + BATCH);
    await prisma.$transaction(
      chunk.map((r) => {
        const f = priceRow(r);
        return prisma.$executeRawUnsafe(
          `UPDATE PaperTrade SET feeUsd = ?, feeExitUsd = ?, feeRate = ?, feeBasis = ? WHERE id = ?`,
          f.entry,
          f.exit,
          f.rate,
          f.rateSource,
          r.id
        );
      })
    );
    written += chunk.length;
  }
  const check = await prisma.$queryRawUnsafe<Array<{ n: bigint | number; fee: number | null; pnl: number | null }>>(
    `SELECT COUNT(*) AS n, SUM(feeUsd) AS fee, SUM(realizedPnl) AS pnl FROM PaperTrade WHERE isDemo = 0 AND feeUsd IS NOT NULL`
  );
  console.log("");
  console.log(`WROTE ${written} rows.`);
  console.log(
    `VERIFY (whole book, isDemo=0): ${Number(check[0]?.n ?? 0)} rows carry a fee, ` +
      `SUM(feeUsd)=$${Number(check[0]?.fee ?? 0).toFixed(2)}, SUM(realizedPnl)=$${Number(check[0]?.pnl ?? 0).toFixed(2)}.`
  );
  if (ONLY_NULL) {
    // The falsifier this mode exists for: no settled leg may be left unpriced.
    const gap = await prisma.$queryRawUnsafe<Array<{ n: bigint | number }>>(
      `SELECT COUNT(*) AS n FROM PaperTrade WHERE isDemo=0 AND status IN ('closed','resolved') AND feeUsd IS NULL`
    );
    const left = Number(gap[0]?.n ?? 0);
    console.log(`settled legs still without a fee: ${left}${left === 0 ? " (gap closed)" : " -> GAP REMAINS"}`);
    if (left !== 0) process.exitCode = 1;
  }
  console.log("REVERT: npx tsx scripts/backfill-fee-usd.ts --revert --apply");
}

main()
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
