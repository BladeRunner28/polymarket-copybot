/**
 * page-budget-order-check.ts — does the 4 x 500 cap actually LOSE prints?
 *
 * READ-ONLY, one or two requests per wallet. The monitor fetches
 * `/v2/activity?...&limit=500&start=<24h ago>` and stops after 4 pages. Whether that
 * truncation costs a print depends entirely on the ORDER the venue returns and on how
 * many rows sit inside one rotation interval (~8.6 h):
 *
 *   newest-first + rows_in_interval <= 2000  -> the cap re-drops rows every earlier
 *                                               sweep already stored: 0 real loss
 *   rows_in_interval > 2000                  -> real loss, bounded by the excess
 *
 * Prints, per wallet: first/last row timestamp on page 1 (order), rows in the full
 * 24 h window, rows inside the last N hours (one interval), and the inferred loss.
 *
 * Usage: npx tsx scripts/page-budget-order-check.ts --wallets 10 --interval-hours 8.6 \
 *          [--from-log logs/cron/copybot-monitor-score.log]
 */
import { readFileSync } from "node:fs";

const DATA_API = "https://data-api.polymarket.com";
const PAGE_SIZE = 500;
const HARD_PAGE_CAP = 40;
const DELAY_MS = Number(process.env.API_DELAY_MS ?? 250);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

function arg(flag: string, dflt: string): string {
  const i = process.argv.indexOf(flag);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : dflt;
}
function rowsOf(p: unknown): Record<string, unknown>[] {
  if (Array.isArray(p)) return p as Record<string, unknown>[];
  if (p && typeof p === "object") {
    const d = (p as Record<string, unknown>).data;
    if (Array.isArray(d)) return d as Record<string, unknown>[];
  }
  return [];
}
function nextCursor(p: unknown): string | null {
  if (!p || typeof p !== "object") return null;
  const pg = (p as Record<string, unknown>).pagination;
  if (!pg || typeof pg !== "object") return null;
  const c = (pg as Record<string, unknown>).next_cursor;
  return c === null || c === undefined ? null : String(c);
}

async function main() {
  const limit = Number(arg("--wallets", "10"));
  const intervalHours = Number(arg("--interval-hours", "8.6"));
  const fromLog = arg("--from-log", "logs/cron/copybot-monitor-score.log");
  const since = Math.floor(Date.now() / 1000) - 24 * 3600;
  const cut = Math.floor(Date.now() / 1000) - intervalHours * 3600;

  const text = readFileSync(fromLog, "utf8").split("\n");
  const prefixes: string[] = [];
  for (let i = text.length - 1; i >= 0 && prefixes.length < limit; i--) {
    const m = /ALERT page cap: (0x[0-9a-fA-F]+)/.exec(text[i]);
    if (m && !prefixes.includes(m[1])) prefixes.push(m[1]);
  }
  const { prisma } = await import("../src/lib/db");
  const addrs: string[] = [];
  for (const p of prefixes.reverse()) {
    const hit = await prisma.$queryRawUnsafe<{ address: string }[]>(
      `SELECT address FROM WalletProfile WHERE address LIKE '${p.toLowerCase()}%' LIMIT 1`
    );
    if (hit[0]) addrs.push(String(hit[0].address));
  }
  await prisma.$disconnect();

  console.log(`order check — ${addrs.length} wallets, 24 h window, interval ${intervalHours} h`);
  console.log("wallet                                      page1_first  page1_last   in24h  in_interval  order  real_loss");
  let totalLoss = 0;
  for (const a of addrs) {
    let cursor: string | null = null;
    let total = 0;
    let inInterval = 0;
    let firstTs: number | null = null;
    let lastTs: number | null = null;
    let page1First: number | null = null;
    let page1Last: number | null = null;
    for (let page = 0; page < HARD_PAGE_CAP; page++) {
      const url =
        `${DATA_API}/v2/activity?user=${a}&type=TRADE&limit=${PAGE_SIZE}&start=${since}` +
        (cursor ? `&cursor=${encodeURIComponent(cursor)}` : "");
      const res = await fetch(url, { headers: { accept: "application/json" } });
      if (!res.ok) {
        console.log(`${a}  HTTP ${res.status} — skipped`);
        break;
      }
      const payload = (await res.json()) as unknown;
      const rows = rowsOf(payload);
      for (const r of rows) {
        const ts = Number((r as Record<string, unknown>).timestamp ?? 0);
        if (!ts) continue;
        total++;
        if (!firstTs || ts < firstTs) firstTs = ts;
        if (!lastTs || ts > lastTs) lastTs = ts;
        if (ts >= cut) inInterval++;
        if (page === 0) {
          if (page1First === null) page1First = ts;
          page1Last = ts;
        }
      }
      cursor = nextCursor(payload);
      if (!cursor || rows.length === 0) break;
      await sleep(DELAY_MS);
    }
    const order = page1First && page1Last && page1First >= page1Last ? "desc" : "ASC/unknown";
    // Newest-first + a cap of 2000 keeps the newest 2000 -> loss is the interval excess only.
    const realLoss = Math.max(0, inInterval - PAGE_SIZE * 4);
    totalLoss += realLoss;
    const iso = (t: number | null) => (t ? new Date(t * 1000).toISOString().slice(5, 16).replace("T", " ") : "?");
    console.log(
      `${a} ${iso(page1First).padStart(12)} ${iso(page1Last).padStart(12)} ` +
        `${String(total).padStart(7)} ${String(inInterval).padStart(12)} ${order.padStart(6)} ${String(realLoss).padStart(10)}`
    );
  }
  console.log(`TOTAL real loss across sample: ${totalLoss} row(s) per rotation interval`);
}

main().catch((e) => {
  console.error("order check failed:", e?.message ?? e);
  process.exit(1);
});
