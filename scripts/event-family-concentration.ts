/**
 * event-family-concentration — READ-ONLY: how much of the C-200 OPEN book's cost
 * sits in its top-3 EVENT FAMILIES.
 *
 * Tuning review #38 rec 2 (user-approved 2026-09-28), carried from #36 R1 for a
 * 3rd cycle. Why it exists: the open book is four single-leg $100 positions, one
 * per FAMILY, and **v55 (per-market) and v59 (per-wallet) both read 0** because
 * the exposure is correlated ACROSS markets, not stacked inside one of them. The
 * −$300 realisation #37 documented came from exactly that shape (three adjacent
 * elon tweet-count bands, one wallet). The line prices the shape daily instead of
 * being re-derived by hand each cycle.
 *
 * FAMILY RULE (pre-registered — do NOT silently re-derive it; a reviewer's
 * cross-check and this line must agree):
 *   1. if the slug carries an ISO date (`<key>-YYYY-MM-DD[-<market suffix>]`),
 *      the family is everything up to and including that date — league/weather
 *      events are date-scoped (unl-nor-prt-2026-09-27-nor + -prt = ONE family);
 *   2. otherwise the first 3 dash tokens — will-<entity>-…, elon-musk-of-…,
 *      i.e. the entity an event set hangs off.
 * The rec's own verify clause asked for `substr(marketId,1,30)` instead; that SQL
 * cannot produce the id it quoted (`will-xavier-becerra` — `substr(…,1,30)` gives
 * `will-xavier-becerra-win-the-ca`) AND it splits same-event legs, so the
 * corrected form is the 3-token/ISO rule above. The 30-char prefix re-run is
 * printed on its own cross-check line so the original command still reconciles.
 *
 * FILL BASIS (2026-12-18 self-audit, Lane B — printed population only): the headline used to
 * count every status='open' row as "open legs / open cost", including rows the fill resolver
 * stamped fillStatus='unfilled' — legs the EOD's own win-rate line calls "resolved as never
 * filled, so not a position and not an outcome". Live 2026-12-18 06:5x: 10 open rows / $59.33,
 * of which 6 rows / $42.17 were unfilled — and the TOP family (dota2-ic-pckcp-2026-12-18,
 * $20.00) was one of them. The headline is now the POSITIONS arm (fillStatus <> 'unfilled';
 * NULL fillStatus = unresolved is kept, the query_bankroll.js convention) and the booked open
 * book is printed beside it, so neither number is hidden.
 *
 * Writes nothing. Reads PaperTrade only (open, non-demo, BANKROLL_200). The three
 * figures that must be read TOGETHER ship on one line: the family share, the
 * denominator (open cost + legs) and the family count.
 *
 * WALLET DIMENSION (tuning #48 rec 1, user-approved 2026-10-07 — measurement-only, no
 * cap/sizing/threshold touched): the family line cannot tell eight independent city bets
 * from one wallet's weather book, which is exactly the shape the 10-07 review found
 * (highest-temperature-in = 64.6% of open cost, 12 legs, ONE wallet). Two extra lines now
 * price that: the TOP family's wallet split, and the whole open book's wallet
 * concentration. Both are pure helpers from src/lib/event-family.ts, ordered cost DESC then
 * wallet ASC so a re-run at a fixed instant is byte-identical.
 *
 * AS-OF SNAPSHOT: this reads OPEN positions, so the population moves between runs (legs open
 * and resolve). The line is the immovable record of the instant it printed; the satisfiable
 * determinism test is two consecutive runs at a fixed instant, never equality with history.
 *
 * Verify (7 d post-apply): `grep -c "by event family" logs/cron/copybot-eod.log`
 * >= 1, and the newest printed top-3 equals a re-run of this script (deterministic)
 * or of the printed SQL for the 30-char prefix, and the EOD still exits 0.
 */
import { prisma } from "../src/lib/db";
import { describeSplit, eventFamily, shortWallet, walletSplit } from "../src/lib/event-family";

const SQL = `SELECT marketId, walletAddress, simulatedPositionSize AS cost, fillStatus
FROM PaperTrade
WHERE botId = 'BANKROLL_200' AND isDemo = 0 AND status = 'open'`;

const money = (v: number) => `${v >= 0 ? "+" : "-"}$${Math.abs(v).toFixed(2)}`;

type Row = { marketId: string; walletAddress: string | null; cost: number | null; fillStatus: string | null };

function groupFamilies(rows: Row[]) {
  const map = new Map<string, { legs: number; cost: number; members: Row[] }>();
  let total = 0;
  for (const r of rows) {
    const cost = Number(r.cost ?? 0);
    total += cost;
    const k = eventFamily(r.marketId);
    const cur = map.get(k) ?? { legs: 0, cost: 0, members: [] };
    cur.members.push(r);
    map.set(k, { legs: cur.legs + 1, cost: cur.cost + cost, members: cur.members });
  }
  const ranked = [...map.entries()].sort((a, b) => b[1].cost - a[1].cost);
  return { ranked, total };
}

function shareOf(v: number, total: number) {
  return total > 0 ? `${((100 * v) / total).toFixed(1)}%` : "n/a";
}

function top3Text(b: ReturnType<typeof groupFamilies>) {
  const top3 = b.ranked.slice(0, 3);
  const top3Cost = top3.reduce((s, [, v]) => s + v.cost, 0);
  const multi = b.ranked.filter(([, v]) => v.legs > 1);
  return (
    top3.map(([k, v]) => `${k} ${money(v.cost)} (${shareOf(v.cost, b.total)})`).join(" | ") +
    ` → top-3 = ${money(top3Cost)} = ${shareOf(top3Cost, b.total)} of open cost` +
    ` | families with >1 leg: ${multi.length}` +
    (multi.length ? ` (${multi.map(([k, v]) => `${k} ${v.legs} legs ${money(v.cost)}`).join(" | ")})` : "")
  );
}

async function main() {
  const rows = await prisma.$queryRawUnsafe<Row[]>(SQL);
  if (rows.length === 0) {
    console.log("C-200 open concentration by event family: no open legs.");
    return;
  }
  const unfilled = rows.filter((r) => r.fillStatus === "unfilled");
  const pos = rows.filter((r) => r.fillStatus !== "unfilled");
  const unfilledCost = unfilled.reduce((s, r) => s + Number(r.cost ?? 0), 0);
  const all = groupFamilies(rows);
  const positions = groupFamilies(pos);

  // POSITIONS arm — the headline: legs that are (or may still be) real positions.
  if (pos.length === 0) {
    console.log(
      `C-200 open concentration by event family [basis POSITIONS: fillStatus <> 'unfilled']: ` +
        `no open positions — all ${rows.length} status='open' row(s) (${money(all.total)} cost) are ` +
        `unfilled, i.e. proven never filled.`
    );
  } else {
    console.log(
      `C-200 open concentration by event family [basis POSITIONS: fillStatus <> 'unfilled' — ` +
        `${unfilled.length} unfilled open leg(s) / $${unfilledCost.toFixed(2)} of the booked ${rows.length} legs / ` +
        `$${all.total.toFixed(2)} EXCLUDED as proven never filled]: ${pos.length} positions / ` +
        `$${positions.total.toFixed(2)} cost / ${positions.ranked.length} families — top-3: ${top3Text(positions)}`
    );
    console.log(
      "  family rule (pre-registered): slug cut at the ISO date when the slug carries one, " +
        "else the first 3 dash tokens — read the top-3 as a SHARE, not a leg count"
    );
    // WALLET DIMENSION (tuning #48 rec 1): a family can be eight independent city bets or one
    // wallet's weather book. These two lines say which, on the same rows as the line above.
    const top3 = positions.ranked.slice(0, 3);
    if (top3.length > 0) {
      const [topName, topVal] = top3[0];
      const split = walletSplit(topVal.members);
      console.log(
        `  top family wallet split (${topName}, ${topVal.legs} legs ${money(topVal.cost)}): ` +
          describeSplit(split, topVal.cost) +
          ` — wallets in family: ${split.length}` +
          (split.length === 1 ? " (SINGLE-WALLET family)" : "")
      );
    }
    const bookSplit = walletSplit(pos);
    const bookTop3 = bookSplit.slice(0, 3).reduce((s, w) => s + w.cost, 0);
    console.log(
      `  open-book wallet concentration: ${describeSplit(bookSplit, positions.total)}` +
        ` — top-3 wallets = ${money(bookTop3)} = ` +
        shareOf(bookTop3, positions.total) +
        ` of open cost | wallets in book: ${bookSplit.length}` +
        (bookSplit[0] && bookSplit[0].legs > 1
          ? ` | largest single wallet ${shortWallet(bookSplit[0].wallet)} ${bookSplit[0].legs} legs`
          : "")
    );
  }
  // BOOKED arm — every status='open' row (the ledger's open book), so the excluded legs stay
  // reconcilable with the EOD's "open leg(s)" count and the bankroll ledger invariant.
  console.log(
    `  booked open book (ALL status='open' rows, incl. ${unfilled.length} unfilled / $${unfilledCost.toFixed(2)}): ` +
      `${rows.length} legs / $${all.total.toFixed(2)} cost / ${all.ranked.length} families — top-3: ${top3Text(all)}`
  );
  console.log("  reproduce: npx tsx scripts/event-family-concentration.ts");
  console.log(
    `  sql cross-check (POSITIONS arm, 30-char prefix stem, the rec's original form): sqlite3 -readonly prisma/dev.db ` +
      `"SELECT substr(marketId,1,30) stem, COUNT(*) legs, ROUND(SUM(simulatedPositionSize),2) cost ` +
      `FROM PaperTrade WHERE botId='BANKROLL_200' AND isDemo=0 AND status='open' ` +
      `AND COALESCE(fillStatus,'')<>'unfilled' GROUP BY stem ORDER BY cost DESC LIMIT 3;"`
  );
  console.log(
    `  sql cross-check (BOOKED arm): sqlite3 -readonly prisma/dev.db ` +
      `"SELECT COUNT(*) legs, ROUND(SUM(simulatedPositionSize),2) cost FROM PaperTrade ` +
      `WHERE botId='BANKROLL_200' AND isDemo=0 AND status='open';"`
  );
}

main()
  .catch((e) => {
    console.error("event-family-concentration FAILED:", e);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
