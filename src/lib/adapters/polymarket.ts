/**
 * Live Polymarket adapter using public, keyless APIs:
 *  - Leaderboard:   https://data-api.polymarket.com/v2/leaderboard (v1 is 410, retired)
 *  - User activity: https://data-api.polymarket.com/v2/activity
 *  - Markets:       https://gamma-api.polymarket.com/markets
 *
 * READ ONLY. This adapter only performs HTTP GET requests. It cannot place
 * orders, sign anything, or move funds. If an API fails, it throws an
 * AdapterError with the real status/message — no fake data, ever.
 */

import {
  AdapterError,
  DataAdapter,
  LeaderboardEntry,
  MarketState,
  WalletActivityTrade,
  WalletDepth,
} from "../types";
import { didOutcomeWin, normalizeOutcomeLabel, settledWinFromMark } from "../resolution";
import { measureDepth } from "../scoring/wallet-depth";
import { classifyMarketCategory } from "../market-category";
import { gammaProvenance, laggedDataApiProvenance, withProvenance } from "../provenance";
import { filterTradeRows, isKnownRowType } from "../print-types";
import { gammaSlugEndpointOrder, gammaSlugUrl, normalizeGammaMarketPayload, type GammaSlugEndpoint } from "./gamma-market-payload";

const DATA_API = "https://data-api.polymarket.com";
const GAMMA_API = "https://gamma-api.polymarket.com";

/**
 * Category fields for a wallet-activity row: the RAW event-slug token (v45
 * blacklist / per-slug cap granularity — unchanged) plus the REAL market
 * category, which is what anything calling itself a category feature must use.
 * See src/lib/market-category.ts for the measured defect this closes.
 */
function categoryFields(slug: unknown, question: unknown, eventSlug: unknown) {
  const cls = classifyMarketCategory(
    slug === undefined || slug === null ? null : String(slug),
    question === undefined || question === null ? null : String(question)
  );
  // v45 token: the event slug's first segment. When the activity row omits
  // eventSlug (observed 2026-12-25 20:00:01 CDT on a cs2 row — blank
  // marketCategory disabled BOTH the v45 blacklist and the per-slug cap) fall
  // back to the market slug's own first segment. Guarded so a conditionId
  // (hex, no dash) never becomes a slug family.
  const eventTok = eventSlug ? String(eventSlug).trim() : "";
  const slugTok = slug === undefined || slug === null ? "" : String(slug).trim();
  const fallbackTok = /^0x/i.test(slugTok) || !slugTok.includes("-") ? "" : slugTok;
  return {
    marketCategory: (eventTok || fallbackTok).split("-")[0] || undefined,
    marketCategoryClass: cls.coarse,
    marketCategoryFine: cls.fine,
  };
}

const DELAY_MS = Number(process.env.API_DELAY_MS ?? 250);

/**
 * What the client-side print-type guard dropped on one activity read. Emitted
 * only when it dropped something, so a quiet run stays quiet — and a non-empty
 * report is by construction a change in the venue's tape, not routine noise
 * (measured baseline 2026-09-28: zero drops over 14,500 rows).
 */
export type { PrintFilterReport } from "../print-types";
import type { PrintFilterReport } from "../print-types";

function sleep(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

async function getJson(url: string): Promise<unknown> {
  // Retry transient failures with exponential backoff (1s/2s/4s) before
  // surfacing: Cloudflare 429s, 5xx (data-api overnight instability),
  // network errors, and truncated-body JSON parse failures.
  for (let attempt = 0; ; attempt++) {
    const retryable = attempt < 3;
    let res: Response;
    try {
      res = await fetch(url, {
        method: "GET",
        headers: { accept: "application/json", "user-agent": "copybot-research/0.1 (paper-trading-only)" },
        signal: AbortSignal.timeout(15000),
      });
    } catch (e) {
      if (retryable) {
        await sleep(1000 * 2 ** attempt);
        continue;
      }
      throw new AdapterError(url, null, e instanceof Error ? e.message : String(e));
    }
    if ((res.status === 429 || res.status >= 500) && retryable) {
      await sleep(1000 * 2 ** attempt);
      continue;
    }
    if (!res.ok) {
      const body = await res.text().catch(() => "");
      throw new AdapterError(url, res.status, body.slice(0, 300) || res.statusText);
    }
    try {
      return await res.json();
    } catch (e) {
      if (retryable) {
        await sleep(1000 * 2 ** attempt);
        continue;
      }
      throw new AdapterError(url, res.status, `invalid JSON: ${e instanceof Error ? e.message : e}`);
    }
  }
}

function num(v: unknown): number | undefined {
  if (v === null || v === undefined || v === "") return undefined;
  const n = Number(v);
  return Number.isFinite(n) ? n : undefined;
}

/**
 * Data API version — V1 NO LONGER EXISTS ON THE WIRE.
 *
 * Measured 2026-12-11 15:1xZ by direct probe: /v1/leaderboard, /activity,
 * /positions, /closed-positions and /trades ALL return HTTP 410
 * {"error":"Data API v1 has been retired"}. The cutover was documented for
 * 2026-10-24 and the venue has now removed the old routes rather than redirecting.
 *
 * CONSEQUENCE, and the reason this comment changed: the line that used to sit here
 * ("ROLLBACK IS ONE ENV VAR: DATA_API_VERSION=v1") was a footgun. Setting that env
 * var no longer rolls anything back -- it points every wallet scan, monitor read and
 * leaderboard fetch at a dead route, and the failure surfaces as an AdapterError per
 * call from deep inside a pagination loop. apiV2() now refuses to build a v1 URL at
 * all: if DATA_API_VERSION=v1 is set it throws immediately with the retirement named.
 *
 * THE v2 DEFAULT AND ITS EVIDENCE (unchanged): default v2 since 2026-10-19 on the
 * dual-read (scripts/data-api-v2-dual-read.ts) -- leaderboard parity exact, cursor
 * pagination exact (300/300 closed, 600/600 open, 12/12 requests), print tape a strict
 * SUPERSET of v1's (deep window: 0 fills only in v1, 7 only in v2).
 *
 * The `: <v1 url>` arms below are therefore unreachable by construction (this function
 * throws rather than returning false). They are kept as the migration record so the v2
 * path stays diffable against it; do not read them as a working fallback.
 *
 * Known v2 deviations, measured and accepted (see drafts/data-api-v2-cutover-20261019.md):
 *   1. outcome names lose punctuation -- v1 "Anyone's Legend" -> v2 "Anyones Legend"
 *      (HISTORICAL JOINS keyed on outcome text break across the cutover; live
 *      decisions are unaffected because a cycle reads one version consistently);
 *   2. sub-0.2-share dust residues are reported as extra OPEN rows;
 *   3. ~1% of profiling rows aggregate to a 4th-decimal price/PnL difference.
 */
export const DATA_API_V1_RETIRED_AT = "2026-10-24";

/** True when the environment still asks for the retired wire. Probe/guard helper. */
export function dataApiV1Requested(): boolean {
  return (process.env.DATA_API_VERSION ?? "v2").trim().toLowerCase() === "v1";
}

function apiV2(): boolean {
  if (dataApiV1Requested()) {
    throw new AdapterError(
      `${DATA_API}/v1`,
      410,
      `Data API v1 was retired ${DATA_API_V1_RETIRED_AT} and every v1 route answers 410 ` +
        `(measured 2026-12-11: leaderboard, activity, positions, closed-positions, trades). ` +
        `DATA_API_VERSION=v1 selects a dead wire, not a rollback — unset it or set v2.`
    );
  }
  return true;
}

/**
 * v2 wraps every list route in an envelope and reports a miss as `data: null`
 * (documented), where v1 returned a bare array. A miss is NOT an error.
 */
function rowsOf(payload: unknown, url: string): Record<string, unknown>[] {
  if (Array.isArray(payload)) return payload as Record<string, unknown>[];
  if (payload && typeof payload === "object") {
    const d = (payload as Record<string, unknown>).data;
    if (d === null || d === undefined) return [];
    if (Array.isArray(d)) return d as Record<string, unknown>[];
  }
  throw new AdapterError(url, null, `unexpected payload shape: ${typeof payload}`);
}

/** v2 pagination is cursor-only (`offset` is rejected outright by the API). */
function nextCursorOf(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") return null;
  const p = (payload as Record<string, unknown>).pagination;
  if (!p || typeof p !== "object") return null;
  const c = (p as Record<string, unknown>).next_cursor;
  return c === null || c === undefined ? null : String(c);
}

/**
 * v2 renames every field to snake_case. Rather than rewrite ~40 call sites we
 * ALIAS the v1 name onto the row, so every downstream reader is untouched and
 * `raw` still carries the venue's own shape. Values are numerically identical
 * (parity probe 2026-10-17: realizedPnl 0.0 delta on 5/5, totalBought exact).
 *
 * `user_id` -> `proxyWallet` matters most: `/v2/leaderboard` has NO `proxy_wallet`
 * field, so a blind rename would yield null addresses for every row.
 */
const V2_TO_V1_ALIASES: Record<string, string> = {
  token_id: "asset",
  condition_id: "conditionId",
  avg_price: "avgPrice",
  total_size: "totalBought",
  realized_pnl: "realizedPnl",
  current_price: "curPrice",
  event_slug: "eventSlug",
  outcome_index: "outcomeIndex",
  transaction_hash: "transactionHash",
  usdc_size: "usdcSize",
  initial_value: "initialValue",
  current_value: "currentValue",
  // v2 has NO `initial_value`; the open-positions reader needs `initialValue` and
  // the equivalent is `entry_cost_usdc` (verified equal on 3/3 live rows:
  // 322814.2853 / 12347.4084 / 140048.5646). It is NOT totalBought*avgPrice -- that
  // product differs by the fees (12320.00 vs 12347.41 on one row), so it must be
  // mapped, never recomputed. Without this every v2 OPEN row was skipped for lack of
  // a price basis, which the dual-read caught as 200 v1 rows vs 100 v2 rows.
  entry_cost_usdc: "initialValue",
  user_name: "userName",
  user_id: "proxyWallet",
  proxy_wallet: "proxyWallet",
  x_username: "xUsername",
  verified_badge: "verifiedBadge",
  volume: "vol",
};

function toV1Shape(row: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = { ...row };
  for (const [v2k, v1k] of Object.entries(V2_TO_V1_ALIASES)) {
    if (out[v1k] === undefined && row[v2k] !== undefined) out[v1k] = row[v2k];
  }
  return out;
}

/** Rows from either version, normalised to the v1 field names. */
function rowsNormalised(payload: unknown, url: string): Record<string, unknown>[] {
  return rowsOf(payload, url).map(toV1Shape);
}


export class PolymarketAdapter implements DataAdapter {
  readonly source = "polymarket";
  readonly isDemo = false;
  /** Process-lifetime cache of slugs that 404'd (dead/renamed markets). */
  private static notFound = new Set<string>();

  async fetchLeaderboard(limit: number): Promise<LeaderboardEntry[]> {
    const out: LeaderboardEntry[] = [];
    let seq = 0;

    const mapRows = (data: Record<string, unknown>[]) => {
      for (let i = 0; i < data.length; i++) {
        const row = data[i];
        const address = String(row.proxyWallet ?? row.address ?? row.wallet ?? "");
        if (!address) continue;
        out.push(
          withProvenance(
            {
              address: address.toLowerCase(),
              label: (row.userName as string) || (row.name as string) || undefined,
              rank: num(row.rank) ?? seq + i + 1,
              pnl: num(row.pnl) ?? num(row.amount),
              volume: num(row.vol) ?? num(row.volume),
              raw: row,
            },
            laggedDataApiProvenance(["leaderboard_endpoint"])
          )
        );
      }
      seq += data.length;
    };

    if (apiV2()) {
      // v2 rejects `offset` outright ("pages are cursor-only, pass 'cursor' from a
      // prior response's next_cursor") and has no 50-row cap (verified limit=100
      // -> 100 rows), so this is a cursor walk, not an offset walk.
      let cursor: string | null = null;
      for (let page = 0; page < 20 && seq < limit; page++) {
        const take = Math.min(100, limit - seq);
        const url =
          `${DATA_API}/v2/leaderboard?time_period=month&order_by=PNL&limit=${take}` +
          (cursor ? `&cursor=${encodeURIComponent(cursor)}` : "");
        const payload = await getJson(url);
        const data = rowsNormalised(payload, url);
        if (data.length === 0) break;
        mapRows(data);
        cursor = nextCursorOf(payload);
        if (!cursor) break;
        await sleep(DELAY_MS);
      }
      return out;
    }

    // data-api leaderboard caps page size at 50 per request; offset paginates.
    const pageSize = 50;
    for (let offset = 0; offset < limit; offset += pageSize) {
      const take = Math.min(pageSize, limit - offset);
      const url = `${DATA_API}/v1/leaderboard?timePeriod=month&orderBy=PNL&limit=${take}&offset=${offset}`;
      const payload = await getJson(url);
      const data = rowsNormalised(payload, url);
      if (data.length === 0) break;
      mapRows(data);
      if (data.length < take) break;
      await sleep(DELAY_MS);
    }
    return out;
  }

  /**
   * Wallet activity for PROFILING. Raw /activity is useless for scoring
   * hyperactive wallets (500-trade pages cover minutes, resolved markets never
   * appear), so we build the picture from the positions APIs instead:
   *   - /closed-positions  -> resolved trades with realized PnL
   *   - /positions         -> open (unresolved) exposure
   * Then enrich liquidity/spread for a sample of markets via gamma.
   */
  async fetchWalletActivity(
    address: string,
    days: number,
    onPrintFilter?: (report: PrintFilterReport) => void
  ): Promise<WalletActivityTrade[]> {
    // Short windows (trade monitoring) still use the raw activity feed.
    if (days <= 2) return this.fetchRecentTrades(address, days, onPrintFilter);

    const out: WalletActivityTrade[] = [];

    // Fetch BOTH tails of closed positions (best and worst realized PnL).
    // Taking only the top-100 winners would fake a ~100% win rate.
    const closedRows: Record<string, unknown>[] = [];
    const seenAssets = new Set<string>();
    for (const dir of ["DESC", "ASC"] as const) {
      // v2 folds /closed-positions away: it is /v2/positions?status=CLOSED, and
      // sortBy=REALIZEDPNL is rejected ("invalid position sortBy") in favour of
      // sort_by=REALIZED_PNL.
      const closedUrl = apiV2()
        ? `${DATA_API}/v2/positions?user=${address}&status=CLOSED&limit=50&sort_by=REALIZED_PNL&sort_direction=${dir}`
        : `${DATA_API}/closed-positions?user=${address}&limit=50&sortBy=REALIZEDPNL&sortDirection=${dir}`;
      const page = rowsNormalised(await getJson(closedUrl), closedUrl);
      for (const row of page) {
        const key = String(row.asset ?? row.conditionId ?? Math.random());
        if (seenAssets.has(key)) continue;
        seenAssets.add(key);
        closedRows.push(row);
      }
      await sleep(DELAY_MS);
    }
    for (const row of closedRows) {
      const avgPrice = num(row.avgPrice);
      const totalBought = num(row.totalBought);
      const realizedPnl = num(row.realizedPnl);
      if (avgPrice === undefined || totalBought === undefined || realizedPnl === undefined) continue;
      const sizeUsd = totalBought * avgPrice;
      if (sizeUsd <= 0) continue;
      out.push(
        withProvenance(
          {
            marketId: String(row.slug ?? row.conditionId ?? ""),
            conditionId: row.conditionId ? String(row.conditionId) : undefined,
            marketQuestion: String(row.title ?? "(unknown market)"),
            ...categoryFields(row.slug ?? row.conditionId, row.title, row.eventSlug),
            outcome: String(row.outcome ?? "YES").toUpperCase(),
            side: "BUY" as const,
            price: avgPrice,
            size: sizeUsd,
            timestamp: new Date(), // positions API has no timestamps; scoring doesn't use them
            resolved: true,
            // LABEL BASIS (label-integrity-wallet-win-filter, Lane B): a MARK
            // inside the terminal band is not an outcome and realizedPnl>0 is
            // our EXIT, so `won` is stated only when the mark is terminal and
            // is absent otherwise. `resolved` is deliberately left alone — it
            // is the scoring POPULATION, and changing it would change what the
            // bot admits (Lane A, separate approval).
            won: settledWinFromMark(num(row.curPrice)) ?? undefined,
            pnl: realizedPnl,
            raw: row,
          },
          laggedDataApiProvenance(["closed_positions"])
        )
      );
    }

    await sleep(DELAY_MS);
    const openUrl = apiV2()
      ? `${DATA_API}/v2/positions?user=${address}&status=OPEN&limit=100&sort_by=CURRENT_VALUE&sort_direction=DESC`
      : `${DATA_API}/positions?user=${address}&limit=100&sortBy=CURRENT&sortDirection=DESC`;
    const open = rowsNormalised(await getJson(openUrl), openUrl);
    {
      for (const row of open) {
        const avgPrice = num(row.avgPrice);
        const initialValue = num(row.initialValue);
        if (avgPrice === undefined || initialValue === undefined || initialValue <= 0) continue;
        out.push(
          withProvenance(
            {
              marketId: String(row.slug ?? row.conditionId ?? ""),
              conditionId: row.conditionId ? String(row.conditionId) : undefined,
              marketQuestion: String(row.title ?? "(unknown market)"),
              ...categoryFields(row.slug ?? row.conditionId, row.title, row.eventSlug),
              outcome: String(row.outcome ?? "YES").toUpperCase(),
              side: "BUY" as const,
              price: avgPrice,
              size: initialValue,
              timestamp: new Date(),
              resolved: false,
              raw: row,
            },
            laggedDataApiProvenance(["open_positions"])
          )
        );
      }
    }

    await this.enrichWithMarketState(out);
    return out;
  }

  /**
   * Depth of the wallet's position record, measured past the sampling ceilings
   * fetchWalletActivity truncates at (2 x 50 closed pages, 1 x 100 open page).
   *
   * The walk is a SEPARATE read in the DESC ordering only, so it double-counts
   * nothing and touches no scoring input; a wallet whose sample came back below
   * a ceiling costs ZERO extra requests. Budgets are page-count bounds, and a
   * capped result is returned flagged (`censored`) rather than silently passed
   * off as the true depth. Empirical 2026-09-23: /closed-positions caps a page
   * at 50 rows regardless of `limit` (and warns `Deprecated: use
   * /v1/closed-positions`), /positions honours limit >= 500, both honour
   * `offset`, and an out-of-range offset returns [].
   */
  async fetchWalletDepth(
    address: string,
    sample: { closed: number; open: number }
  ): Promise<WalletDepth> {
    const closedPageSize = 50;
    const openPageSize = 100;
    const cap = (v: string | undefined, d: number) => {
      const n = Number(v);
      return Number.isFinite(n) && n > 0 ? Math.floor(n) : d;
    };
    const maxClosedPages = cap(process.env.DEPTH_MAX_CLOSED_PAGES, 6); // <= 300 rows
    const maxOpenPages = cap(process.env.DEPTH_MAX_OPEN_PAGES, 6); // <= 600 rows

    // v2 paginates by CURSOR ONLY (`offset` is a 400), but measureDepth drives the
    // walk by page index. Keep its signature and translate inside: page N needs the
    // cursor page N-1 returned, so hold the chain across calls. A missing link means
    // the previous page was the last one -> an empty page terminates the walk, which
    // is what measureDepth already expects from an out-of-range offset.
    const closedCursors: (string | null)[] = [];
    const openCursors: (string | null)[] = [];

    const fetchClosedPage = async (offset: number) => {
      const pageNo = Math.floor(offset / closedPageSize);
      let url: string;
      if (apiV2()) {
        const cursor = pageNo === 0 ? null : closedCursors[pageNo - 1] ?? null;
        if (pageNo > 0 && !cursor) return [];
        url =
          `${DATA_API}/v2/positions?user=${address}&status=CLOSED&limit=${closedPageSize}` +
          `&sort_by=REALIZED_PNL&sort_direction=DESC` +
          (cursor ? `&cursor=${encodeURIComponent(cursor)}` : "");
      } else {
        url =
          `${DATA_API}/closed-positions?user=${address}&limit=${closedPageSize}&offset=${offset}` +
          `&sortBy=REALIZEDPNL&sortDirection=DESC`;
      }
      const payload = await getJson(url);
      closedCursors[pageNo] = nextCursorOf(payload);
      // A malformed payload must still throw rather than look like an empty page.
      const page = rowsNormalised(payload, url);
      await sleep(DELAY_MS);
      return page as unknown[];
    };
    const fetchOpenPage = async (offset: number) => {
      const pageNo = Math.floor(offset / openPageSize);
      let url: string;
      if (apiV2()) {
        const cursor = pageNo === 0 ? null : openCursors[pageNo - 1] ?? null;
        if (pageNo > 0 && !cursor) return [];
        url =
          `${DATA_API}/v2/positions?user=${address}&status=OPEN&limit=${openPageSize}` +
          `&sort_by=CURRENT_VALUE&sort_direction=DESC` +
          (cursor ? `&cursor=${encodeURIComponent(cursor)}` : "");
      } else {
        url = `${DATA_API}/positions?user=${address}&limit=${openPageSize}&offset=${offset}&sortBy=CURRENT&sortDirection=DESC`;
      }
      const payload = await getJson(url);
      openCursors[pageNo] = nextCursorOf(payload);
      const page = rowsNormalised(payload, url);
      await sleep(DELAY_MS);
      return page as unknown[];
    };

    return measureDepth(fetchClosedPage, fetchOpenPage, {
      sampledClosed: sample.closed,
      sampledOpen: sample.open,
      sampleClosedCap: 100, // DESC 50 + ASC 50
      sampleOpenCap: 100,
      closedPageSize,
      openPageSize,
      maxClosedPages,
      maxOpenPages,
    });
  }

  /** Raw recent trades from the activity feed — used for new-trade monitoring. */
  private async fetchRecentTrades(
    address: string,
    days: number,
    onPrintFilter?: (report: PrintFilterReport) => void
  ): Promise<WalletActivityTrade[]> {
    const since = Math.floor(Date.now() / 1000) - days * 86400;
    const out: WalletActivityTrade[] = [];
    const pageSize = 500;
    let offset = 0;
    let cursor: string | null = null;
    // v78 (operator-approved bundle, apr-rec-56c66eb1afcd option (b), decided 2026-12-14
    // 15:46Z and confirmed 2026-12-16 19:37Z on apr-rec-f22cc0090772): the page budget is
    // no longer a hard 4. When the 4th page comes back FULL (a cursor is still pending) the
    // walk continues to 8 pages; otherwise it stops at 4 exactly as before. Priced by
    // tuning #110 on the 10 capped wallets: +~1,050 requests/day for 2,993 rows recovered
    // per 8.6 h interval, 93% of it on one wallet (0xa0e72d55), 8 of 10 wallets losing zero.
    // The page-cap ALARM now means "8 x 500 exhausted and still pending" — the observation
    // lane's residual loss — and fires on the same flag as before. Revert = set
    // EXTENDED_PAGES = BASE_PAGES.
    const BASE_PAGES = 4;
    const EXTENDED_PAGES = 8;
    let pageLimit = BASE_PAGES;
    // Print-type guard accounting (audit §P6, approved + wired 2026-09-28).
    let dropped = 0;
    const droppedByType: Record<string, number> = {};
    const uncatalogued = new Set<string>();
    // Page-cap accounting (card t_4c9847c9, Lane B): the read is bounded at 4 x 500 rows. When
    // the venue still has a cursor after the last page, prints inside the caller's window were
    // NOT returned, and before this flag that was indistinguishable from a quiet wallet.
    let rowsFetched = 0;
    let pending = false;
    for (let page = 0; page < pageLimit; page++) {
      const url = apiV2()
        ? `${DATA_API}/v2/activity?user=${address}&type=TRADE&limit=${pageSize}&start=${since}` +
          (cursor ? `&cursor=${encodeURIComponent(cursor)}` : "")
        : `${DATA_API}/activity?user=${address}&type=TRADE&limit=${pageSize}&offset=${offset}&start=${since}`;
      const payload = await getJson(url);
      const data = rowsNormalised(payload, url);
      // Client-side print-type guard. The server-side `type=TRADE` filter is
      // what keeps position-management rows out TODAY — measured 2026-09-28 over
      // 30 wallets / 14,500 rows: 14,500 kept, 0 dropped. So this guard changes
      // no current count; it makes the guarantee ours instead of the query
      // string's, which matters because 17.4% of the SAME rows are non-fills
      // when the server filter is removed (redeem 1,359, conversion 571,
      // merge 542 of 2,519). Any drop this reports is therefore a change in the
      // tape, not noise — which is exactly what we want surfaced.
      const classified = filterTradeRows(data);
      rowsFetched += data.length;
      if (classified.skipped > 0) {
        dropped += classified.skipped;
        for (const [t, n] of Object.entries(classified.skippedByType)) {
          droppedByType[t] = (droppedByType[t] ?? 0) + n;
        }
        for (const row of data) {
          const raw = (row as Record<string, unknown>).type;
          if (!isKnownRowType(raw)) uncatalogued.add(String(raw ?? "").toLowerCase() || "(empty)");
        }
      }
      for (const row of classified.kept) {
        const ts = num(row.timestamp);
        if (!ts || ts < since) continue;
        const price = num(row.price);
        const usdc = num(row.usdcSize) ?? num(row.size);
        if (price === undefined || usdc === undefined) continue;
        out.push(
          withProvenance(
            {
              marketId: String(row.slug ?? row.market ?? row.conditionId ?? ""),
              conditionId: row.conditionId ? String(row.conditionId) : undefined,
              marketQuestion: String(row.title ?? row.question ?? "(unknown market)"),
              ...categoryFields(row.slug ?? row.market ?? row.conditionId, row.title ?? row.question, row.eventSlug),
              outcome: String(row.outcome ?? "YES").toUpperCase(),
              side: String(row.side ?? "BUY").toUpperCase() === "SELL" ? ("SELL" as const) : ("BUY" as const),
              price,
              size: usdc,
              timestamp: new Date(ts * 1000),
              raw: row,
            },
            // Short-window monitoring still reads the LAGGED activity surface —
            // the label travels with the row so a monitor cannot present it as
            // the live CLOB tape.
            laggedDataApiProvenance(["activity_endpoint", "short_window"])
          )
        );
      }
      // v2 terminates on next_cursor === null; v1 on a short page. The page-cap
      // check uses the RAW page length: the print guard must not make a full page
      // look short and stop pagination early.
      if (apiV2()) {
        cursor = nextCursorOf(payload);
        pending = Boolean(cursor);
        if (!cursor) break;
      } else {
        pending = data.length >= pageSize;
        if (!pending) break;
        offset += pageSize;
      }
      // choice (b): a FULL 4th page buys pages 5-8 (v78).
      if (page === BASE_PAGES - 1 && pending) pageLimit = EXTENDED_PAGES;
      await sleep(DELAY_MS);
    }
    if (onPrintFilter && (dropped > 0 || uncatalogued.size > 0 || pending)) {
      onPrintFilter({
        address,
        dropped,
        droppedByType,
        uncataloguedTypes: [...uncatalogued].sort(),
        cappedAtPageLimit: pending,
        rowsFetched,
      });
    }
    return out;
  }

  /**
   * The activity API has no resolution/PnL fields, so wallet scoring would see
   * every trade as unresolved. Enrich by fetching market state (resolution,
   * liquidity, spread) for the most-traded markets, one gamma call per market,
   * capped to keep API load sane.
   */
  private async enrichWithMarketState(trades: WalletActivityTrade[]): Promise<void> {
    const MAX_MARKETS = 15;
    const byMarket = new Map<string, WalletActivityTrade[]>();
    for (const t of trades) {
      if (!t.marketId) continue;
      const list = byMarket.get(t.marketId) ?? [];
      list.push(t);
      byMarket.set(t.marketId, list);
    }
    // Enrich a blend: markets from the OLDEST trades (most likely resolved —
    // needed for win-rate/ROI scoring) plus the highest-exposure markets.
    const entries = [...byMarket.entries()].map(([id, list]) => ({
      id,
      list,
      exposure: list.reduce((a, t) => a + t.size, 0),
      earliest: Math.min(...list.map((t) => t.timestamp.getTime())),
    }));
    const byAge = [...entries].sort((a, b) => a.earliest - b.earliest);
    const byExposure = [...entries].sort((a, b) => b.exposure - a.exposure);
    const chosen = new Map<string, (typeof entries)[number]>();
    for (const e of byAge.slice(0, Math.ceil(MAX_MARKETS * 0.6))) chosen.set(e.id, e);
    for (const e of byExposure) {
      if (chosen.size >= MAX_MARKETS) break;
      chosen.set(e.id, e);
    }
    const ranked = [...chosen.values()];

    for (const { id, list } of ranked) {
      let m: MarketState;
      try {
        m = await this.fetchMarket(id);
      } catch {
        continue; // enrichment is best-effort; scoring treats these as unresolved
      }
      for (const t of list) {
        t.liquidity = m.liquidity;
        t.spread = m.spread;
        // Only infer resolution for trades that don't already carry accurate
        // realized PnL (closed-positions data is authoritative).
        if (t.resolved === undefined && m.resolved && (m.winningLabel || m.winningOutcome)) {
          // A SELL of a token is a bet on the other side: flip to the sibling
          // label when the venue gave us both, else fall back to YES<->NO.
          const effectiveOutcome =
            t.side === "SELL"
              ? (m.outcomeLabels?.length === 2
                  ? m.outcomeLabels.find((l) => normalizeOutcomeLabel(l) !== normalizeOutcomeLabel(t.outcome)) ?? t.outcome
                  : t.outcome === "YES"
                    ? "NO"
                    : "YES")
              : t.outcome;
          const won = didOutcomeWin(effectiveOutcome, { winningLabel: m.winningLabel ?? m.winningOutcome, yesPrice: m.yesPrice });
          if (won === null) continue; // undeterminable — leave the trade unresolved rather than book a wrong loss
          t.resolved = true;
          t.won = won;
          // Realized PnL approximation for a $size position at entry price.
          t.pnl = t.price > 0 ? (won ? t.size * ((1 - t.price) / t.price) : -t.size) : 0;
        }
      }
      await sleep(DELAY_MS);
    }
  }

  async fetchMarket(marketId: string): Promise<MarketState> {
    // tuning review #64 Rec 1 (user-approved 2026-10-23) — FAIL LOUD on a blank
    // id. Without this, a blank slug falls through to the legacy `?slug=`
    // fallback, which ignores an empty slug and returns the WHOLE board, and
    // normalizeGammaMarketPayload then takes payload[0] — so fetchMarket("")
    // silently prices the caller off an unrelated market with no error line.
    // Intake (scripts/monitor-trades.ts) already stamps those rows
    // observationOnly; this guard is the SECOND line, not the first, because a
    // guard alone zeroes the drift gate and would start ADMITTING parlays.
    if (!marketId || marketId.trim() === "") {
      throw new AdapterError(
        marketId || "(blank)",
        400,
        "blank marketId — a market cannot be fetched without a slug"
      );
    }
    // Negative-cache: dead/expired slugs 404 forever — don't refetch each cycle.
    if (PolymarketAdapter.notFound.has(marketId)) {
      throw new AdapterError(marketId, 404, `market not found (cached): ${marketId}`);
    }
    // Current-contract-first: `/markets/slug/{slug}` (returns an OBJECT). The
    // legacy `/markets?slug=` offset form still answers but now sends
    // `deprecation: true` + `sunset: Fri, 01 May 2026` — verified live
    // 2026-09-28. Keep it only as a fallback, and record which one answered so a
    // silent regression is visible in the returned state.
    let m: Record<string, unknown> | null = null;
    let usedEndpoint: GammaSlugEndpoint | undefined;
    let lastError: unknown;
    for (const endpoint of gammaSlugEndpointOrder()) {
      const url = gammaSlugUrl(GAMMA_API, marketId, endpoint);
      try {
        const normalized = normalizeGammaMarketPayload(await getJson(url));
        if (!normalized) {
          lastError = new AdapterError(url, 404, `market not found: ${marketId}`);
          continue;
        }
        m = normalized;
        usedEndpoint = endpoint;
        break;
      } catch (e) {
        lastError = e;
      }
    }
    if (!m || !usedEndpoint) {
      PolymarketAdapter.notFound.add(marketId);
      if (lastError instanceof AdapterError) throw lastError;
      throw new AdapterError(marketId, null, lastError instanceof Error ? lastError.message : String(lastError));
    }
    let yesPrice: number | undefined;
    let noPrice: number | undefined;
    // The venue returns the token LABELS next to their prices. Parse both: the
    // labels are the ground truth for resolution ("Vitality"/"9z"/"Under"), the
    // prices alone cannot name a winner.
    let outcomeLabels: string[] | undefined;
    let outcomePrices: number[] | undefined;
    try {
      const labels = JSON.parse(String(m.outcomes ?? "[]")) as unknown[];
      const prices = JSON.parse(String(m.outcomePrices ?? "[]")) as unknown[];
      if (Array.isArray(labels) && labels.length > 0) {
        outcomeLabels = labels.map((l) => String(l));
        outcomePrices = Array.isArray(prices) ? prices.map((p) => Number(p)) : undefined;
      }
    } catch {
      /* no labels on this payload — the yes/no fallback below still applies */
    }
    try {
      const prices = JSON.parse(String(m.outcomePrices ?? "[]")) as string[];
      yesPrice = num(prices[0]);
      noPrice = num(prices[1]);
    } catch {
      /* leave undefined */
    }
    const bestBid = num(m.bestBid);
    const bestAsk = num(m.bestAsk);
    const endDate = m.endDate ? new Date(String(m.endDate)) : undefined;
    const ttrHours =
      endDate && !isNaN(endDate.getTime())
        ? Math.max(0, (endDate.getTime() - Date.now()) / 3_600_000)
        : undefined;
    const resolved = m.closed === true || m.umaResolutionStatus === "resolved";
    // Name the winner from the venue's labels (ground truth). Only when the
    // payload carries no labels do we fall back to the binary price guess — that
    // guess is the bug that booked 70 phantom losses on label-named markets.
    let winningLabel: string | undefined;
    if (resolved) {
      if (outcomeLabels && outcomePrices && outcomePrices.length === outcomeLabels.length) {
        let best = 0;
        for (let i = 1; i < outcomePrices.length; i++) if (outcomePrices[i] > outcomePrices[best]) best = i;
        if (outcomePrices[best] > 0.5) winningLabel = outcomeLabels[best];
      }
      if (!winningLabel && !outcomeLabels && yesPrice !== undefined) {
        winningLabel = yesPrice > 0.5 ? "YES" : "NO";
      }
    }
    return {
      marketId,
      conditionId: m.conditionId ? String(m.conditionId) : undefined,
      question: String(m.question ?? marketId),
      category: m.category ? String(m.category) : undefined,
      yesPrice,
      noPrice,
      bestBid,
      bestAsk,
      spread: bestBid !== undefined && bestAsk !== undefined ? Math.max(0, bestAsk - bestBid) : num(m.spread),
      liquidity: num(m.liquidityNum) ?? num(m.liquidity),
      volume: num(m.volumeNum) ?? num(m.volume),
      // 24h volume is what the hygiene scores read (polyterm risk_score.py:287-311,
      // wash_trade_detector.py:195-225). Kept separate from lifetime `volume`.
      volume24hr: num(m.volume24hr) ?? num(m.volume24Hour),
      timeToResolutionHours: ttrHours,
      resolved,
      winningLabel,
      winningOutcome: winningLabel,
      outcomeLabels,
      outcomePrices,
      provenance: gammaProvenance(),
      gammaEndpoint: usedEndpoint,
      raw: m,
    };
  }
}
