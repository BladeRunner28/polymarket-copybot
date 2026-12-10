/**
 * page-budget-read.ts — PRICE the 4 x 500 activity page budget (card t_4c9847c9, rec
 * apr-rec-edca9c3909a0 raised by tuning review #110 and approved 2026-12-09).
 *
 * READ-ONLY. For each sampled wallet it walks data-api `/v2/activity` to exhaustion
 * using THE SAME request shape the monitor uses (`type=TRADE&limit=500&start=<since>`,
 * cursor pagination), and reports:
 *
 *   rows_available  every TRADE row the venue holds inside the monitor's 24 h window
 *   rows_fetched    the first 2000 (the live 4 x 500 budget)
 *   dropped         rows_available - rows_fetched
 *   requests        HTTP requests the exhaustion walk cost
 *
 * It prints the extra requests/day a 6 x 500 or 8 x 500 budget would add, and the
 * rows per sweep a wallet prints (the monitor re-visits an observation wallet every
 * ~47 cycles / ~8.6 h, so only the rows inside one sweep interval can be lost).
 *
 * No rule, threshold, lane or cap is touched. Nothing is written to the DB.
 *
 * Usage:
 *   npx tsx scripts/page-budget-read.ts [--wallets 10] [--hours 24] [--out data/page-budget-read.json]
 *   npx tsx scripts/page-budget-read.ts --from-log logs/cron/copybot-monitor-score.log --wallets 10
 */
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";

const DATA_API = "https://data-api.polymarket.com";
const PAGE_SIZE = 500;
const LIVE_PAGE_CAP = 4;
const HARD_PAGE_CAP = 40;
const DELAY_MS = Number(process.env.API_DELAY_MS ?? 250);

type Args = { wallets: number; hours: number; out: string; fromLog: string | null };
function parseArgs(): Args {
  const argv = process.argv.slice(2);
  const get = (flag: string, dflt: string): string => {
    const i = argv.indexOf(flag);
    return i >= 0 && argv[i + 1] ? argv[i + 1] : dflt;
  };
  return {
    wallets: Number(get("--wallets", "10")),
    hours: Number(get("--hours", "24")),
    out: get("--out", "data/page-budget-read.json"),
    fromLog: argv.includes("--from-log") ? get("--from-log", "") : null,
  };
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

function rowsOf(payload: unknown): Record<string, unknown>[] {
  if (Array.isArray(payload)) return payload as Record<string, unknown>[];
  if (payload && typeof payload === "object") {
    const d = (payload as Record<string, unknown>).data;
    if (d === null || d === undefined) return [];
    if (Array.isArray(d)) return d as Record<string, unknown>[];
  }
  return [];
}
function nextCursor(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") return null;
  const p = (payload as Record<string, unknown>).pagination;
  if (!p || typeof p !== "object") return null;
  const c = (p as Record<string, unknown>).next_cursor;
  return c === null || c === undefined ? null : String(c);
}

type WalletRead = {
  address: string;
  rowsAvailable: number;
  rowsFetched: number;
  dropped: number;
  requests: number;
  pages: number;
  ms: number;
  capped: boolean;
  error?: string;
};

let rateLimitSeen = false;

async function readWallet(address: string, since: number): Promise<WalletRead> {
  const started = Date.now();
  let cursor: string | null = null;
  let rowsAvailable = 0;
  let requests = 0;
  let pages = 0;
  let capped = false;
  for (let page = 0; page < HARD_PAGE_CAP; page++) {
    const url =
      `${DATA_API}/v2/activity?user=${address}&type=TRADE&limit=${PAGE_SIZE}&start=${since}` +
      (cursor ? `&cursor=${encodeURIComponent(cursor)}` : "");
    requests++;
    const res = await fetch(url, { headers: { accept: "application/json" } });
    if (res.status === 429 || res.status === 1015) rateLimitSeen = true;
    if (!res.ok) {
      return {
        address,
        rowsAvailable,
        rowsFetched: Math.min(rowsAvailable, PAGE_SIZE * LIVE_PAGE_CAP),
        dropped: Math.max(0, rowsAvailable - PAGE_SIZE * LIVE_PAGE_CAP),
        requests,
        pages,
        ms: Date.now() - started,
        capped,
        error: `HTTP ${res.status}`,
      };
    }
    const payload = (await res.json()) as unknown;
    const data = rowsOf(payload);
    pages++;
    // The monitor counts RAW page length toward its cap, so count raw here too.
    rowsAvailable += data.length;
    cursor = nextCursor(payload);
    if (!cursor || data.length === 0) break;
    if (page === HARD_PAGE_CAP - 1) capped = true;
    await sleep(DELAY_MS);
  }
  const rowsFetched = Math.min(rowsAvailable, PAGE_SIZE * LIVE_PAGE_CAP);
  return {
    address,
    rowsAvailable,
    rowsFetched,
    dropped: Math.max(0, rowsAvailable - rowsFetched),
    requests,
    pages,
    ms: Date.now() - started,
    capped,
  };
}

/** Addresses that actually hit the live cap, newest last, from the monitor log. */
function cappedAddressesFromLog(path: string, limit: number): string[] {
  const text = readFileSync(path, "utf8");
  const lines = text.split("\n");
  const seen: string[] = [];
  for (let i = lines.length - 1; i >= 0 && seen.length < limit; i--) {
    const m = /ALERT page cap: (0x[0-9a-fA-F]+)/.exec(lines[i]);
    if (m && !seen.includes(m[1])) seen.push(m[1]);
  }
  return seen.reverse();
}

async function main() {
  const args = parseArgs();
  const since = Math.floor(Date.now() / 1000) - args.hours * 3600;
  let addresses: string[];
  let source: string;
  if (args.fromLog) {
    addresses = cappedAddressesFromLog(args.fromLog, args.wallets);
    source = `capped wallets in ${args.fromLog}`;
  } else {
    const { prisma } = await import("../src/lib/db");
    const rows = await prisma.$queryRawUnsafe<{ wallet_address: string }[]>(
      `SELECT wallet_address FROM ObservedTrade WHERE observationOnly = 1 AND createdAt > (strftime('%s','now') - 7*86400) * 1000 GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT ${Math.max(1, args.wallets)}`
    );
    await prisma.$disconnect();
    addresses = rows.map((r) => String(r.wallet_address));
    source = "busiest observation-only wallets, last 7d";
  }
  // The monitor log prints a TRUNCATED address (`0xe8d68fd2…`), so a prefix must be
  // resolved against WalletProfile before any fetch — an unresolved prefix returns an
  // empty activity page, which would misread as "nothing dropped".
  if (addresses.some((a) => a.length < 42)) {
    const { prisma } = await import("../src/lib/db");
    const resolved: string[] = [];
    for (const a of addresses) {
      if (a.length >= 42) {
        resolved.push(a);
        continue;
      }
      const hit = await prisma.$queryRawUnsafe<{ address: string }[]>(
        `SELECT address FROM WalletProfile WHERE address LIKE '${a.toLowerCase()}%' LIMIT 1`
      );
      if (hit[0]) resolved.push(String(hit[0].address));
      else console.warn(`page-budget-read: could not resolve prefix ${a} — skipped`);
    }
    await prisma.$disconnect();
    addresses = resolved;
  }
  if (!addresses.length) {
    console.error("page-budget-read: no wallets to sample");
    process.exit(1);
  }

  const reads: WalletRead[] = [];
  for (const a of addresses) reads.push(await readWallet(a, since));

  const sum = (f: (r: WalletRead) => number) => reads.reduce((s, r) => s + f(r), 0);
  const avail = sum((r) => r.rowsAvailable);
  const fetched = sum((r) => r.rowsFetched);
  const dropped = sum((r) => r.dropped);
  const requests = sum((r) => r.requests);
  const reconciles = fetched + dropped === avail;

  console.log(`page-budget-read — ${addresses.length} wallets, ${source}, window ${args.hours} h`);
  console.log("wallet                                      available  fetched  dropped  req  pages     ms  note");
  for (const r of reads) {
    console.log(
      `${r.address} ${String(r.rowsAvailable).padStart(10)} ${String(r.rowsFetched).padStart(8)} ` +
        `${String(r.dropped).padStart(8)} ${String(r.requests).padStart(4)} ${String(r.pages).padStart(6)} ` +
        `${String(r.ms).padStart(6)}  ${r.error ? "ERROR " + r.error : r.capped ? "hit hard page cap" : ""}`
    );
  }
  console.log(
    `TOTAL available ${avail} | fetched ${fetched} | dropped ${dropped} | requests ${requests} | ` +
      `reconciles ${reconciles ? "YES" : "NO"} (fetched + dropped == available)`
  );
  const avgRequestsPerWallet = requests / Math.max(1, reads.length);
  for (const budget of [6, 8]) {
    const extraPages = Math.min(budget, HARD_PAGE_CAP) - LIVE_PAGE_CAP;
    const extra = Math.max(0, extraPages) * reads.length;
    console.log(
      `at ${budget}x500: +${extraPages} request(s)/wallet/fetch → +${extra} request(s) for this sample per sweep; ` +
        `+${Math.round(extra * (1440 / 8.6))} request(s)/day across ${reads.length} wallets at the ~8.6 h revisit interval`
    );
  }
  console.log(
    `live budget cost ${LIVE_PAGE_CAP * reads.length} request(s) for this sample per sweep ` +
      `(avg exhaustion walk ${avgRequestsPerWallet.toFixed(1)} request(s)/wallet for ${args.hours} h)`
  );
  if (rateLimitSeen) console.log("⚠️ RATE LIMIT SEEN (429/1015) — stop and re-read before raising the budget");
  else console.log("rate limits: 0 (429/1015) during this read");

  mkdirSync(dirname(args.out), { recursive: true });
  writeFileSync(
    args.out,
    JSON.stringify(
      { at: new Date().toISOString(), hours: args.hours, source, reads, total: { available: avail, fetched, dropped, requests, reconciles }, rateLimitSeen },
      null,
      2
    ) + "\n"
  );
  console.log(`wrote ${args.out}`);
}

main().catch((e) => {
  console.error("page-budget-read failed:", e?.message ?? e);
  process.exit(1);
});
