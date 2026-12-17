/**
 * monitor:trades — detect new trades from tracked wallets since the last
 * check and store them as ObservedTrade rows (deduped).
 */

import { prisma } from "../src/lib/db";
import { getAdapter } from "../src/lib/adapters";
import { log, logError } from "../src/lib/redact";
import { appendSellPrint } from "../src/lib/sell-log";
import { toProvenanceColumns } from "../src/lib/provenance-persistence";
import { fillIdentityKey } from "../src/lib/outcome-identity";
import { fetchFailLine, isTotalFetchFailure } from "../src/lib/monitor-fetch-fail";
import { priceForOutcome } from "../src/lib/outcome-price";
import {
  MAX_OBSERVE,
  MAX_TRACKED,
  OBSERVE_LOOKBACK_DAYS,
  copyWalletSet,
  observeEligibleCount,
  observeOnlyWallets,
  stampObserved,
} from "../src/lib/wallet-universe";

const MONITOR_HOURS = Number(process.env.MONITOR_HOURS ?? 24);

type MonitorWallet = { address: string; observationOnly: boolean };

async function main() {
  const adapter = getAdapter();
  // v61 (tuning review #33 rec 1, user-approved 2026-09-22): the monitored
  // universe is now COPY ∪ OBSERVE. COPY is the read-time top-N cap that already
  // existed (only these wallets can book a copy); OBSERVE adds the wallets the
  // hourly cap rotated out but that held `track` inside the trailing window —
  // their trades are stored with observationOnly=true and never scored.
  const copyWallets = await copyWalletSet(adapter.isDemo);
  if (copyWallets.length === 0) {
    log("No tracked wallets. Run scan:wallets first (wallets need status=track).");
    return;
  }
  const observeWallets = await observeOnlyWallets(adapter.isDemo);
  if (observeWallets.length >= MAX_OBSERVE) {
    // The sweep is bounded (a 7d window of hourly churn can list hundreds of
    // wallets); say so out loud rather than letting the tail look complete.
    // v62: the remainder is no longer starved — the sweep rotates, so a wallet
    // deferred this cycle is at the front of the next one.
    log(
      `[OBSERVE-CAP] observation set hit its ${MAX_OBSERVE}-wallet cap — the least-recently-observed remainder waits its turn in the rotation`
    );
  }

  log(
    `Monitoring ${copyWallets.length} copy-eligible tracked + ${observeWallets.length} observation-only ` +
      `(demoted within ${OBSERVE_LOOKBACK_DAYS}d, copy cap ${MAX_TRACKED}) wallets for new trades ` +
      `(last ${MONITOR_HOURS}h)${adapter.isDemo ? " [DEMO DATA]" : ""}…`
  );
  const since = Date.now() - MONITOR_HOURS * 3600_000;
  let newTrades = 0;
  let newObserved = 0;
  let blankMarket = 0;
  const failures: string[] = [];
  /** v62: observation wallets whose fetch completed this cycle — stamped after
   *  the pool drains so the next cycle starts from the least recently observed. */
  const sweptObserve: string[] = [];

  // v44 (tuning review #13, approved): bounded-concurrency wallet monitoring —
  // 5 clean 429 windows justified a 4-at-a-time pool (was strictly serial; run
  // duration is the cadence bind). Per-wallet work stays serial inside each
  // task so the API burst stays bounded.
  // tuning #32 rec 1 (user-approved 2026-09-21): 4 -> 2 after 10 data-api 429s
  // across 7 of 109 runs (the first non-clean window in 7). Each wallet in flight
  // is one `/activity` page fetch plus its market reads, so the pool IS the burst
  // width — API_DELAY_MS paces pagination inside one wallet, not across wallets.
  // The run is no longer the cadence bind (13.0 m median vs a 10 m schedule), so
  // trading burst width for headroom is the right side of that trade.
  const CONCURRENCY = Number(process.env.MONITOR_CONCURRENCY ?? 2);
  const processWallet = async (w: MonitorWallet) => {
    try {
      // Pre-filter EVERY wallet against the rows already stored — the key below
      // is exactly `@@unique([walletAddress, marketId, outcome, side, timestamp])`,
      // so an already-stored fill can only ever end in that rejection.
      //
      // Was observation-only until tuning #42 rec 1 (user-approved 2026-10-01).
      // In the COPY lane the re-offer was not free: a stored copy-eligible fill
      // re-paid `adapter.fetchMarket()` + a `marketSnapshot.create()` on every
      // cycle before the unique index discarded the insert — measured 156,418
      // MarketSnapshot rows/24 h for 779 real fills (~201x, ~1,194 re-heats per
      // cycle, DB +0.141 GB/day). Skipping it up front changes no decision, no
      // count and no journal row: nothing reads MarketSnapshot for a copy
      // decision, and `detectedPrice` for a duplicate only ever reached a row
      // that the index refused. Revert = wrap this block in `if (w.observationOnly)`.
      // ONE key shape for both the DB seed and the in-loop check. A blank
      // marketId is "" for every parlay leg, so keying on it alone would
      // collapse distinct legs and silently drop them; the question stands in
      // for the missing slug. This function must stay the only place the shape
      // is defined, or the seed and the loop drift apart and every existing
      // blank row is re-attempted each cycle.
      //
      // 2026-10-29 (Lane B, data-api-v2-outcome-normalisation): the SHAPE now
      // lives in src/lib/outcome-identity.ts, and the outcome participates as an
      // IDENTITY (letters+digits, uppercased) rather than as raw venue text. The
      // venue respells a token across fetches (measured: 14 twin pairs, e.g.
      // PORTLAND FIRE / PORTLANDFIRE), and text-keyed dedupe would store the same
      // fill twice under two spellings at one timestamp. Zero rows change today.
      const seenKey = (marketId: string, question: string, outcome: string, side: string, ts: number) =>
        fillIdentityKey({ marketId, marketQuestion: question, outcome, side, ts });
      const existing = await prisma.observedTrade.findMany({
        where: { walletAddress: w.address, timestamp: { gte: new Date(since) } },
        select: { marketId: true, marketQuestion: true, outcome: true, side: true, timestamp: true },
      });
      const seen = new Set(
        existing.map((r) => seenKey(r.marketId, r.marketQuestion, r.outcome, r.side, r.timestamp.getTime()))
      );
      const activity = await adapter.fetchWalletActivity(
        w.address,
        Math.ceil(MONITOR_HOURS / 24) || 1,
        // Print-type guard (audit §P6, approved 2026-09-28). Silent in the
        // measured steady state (0 drops / 14,500 rows); anything it prints is a
        // real change in the venue tape and must not be absorbed quietly.
        (r) => {
          // Page-cap alarm (card t_4c9847c9, Lane B): a capped read means the wallet's 24 h
          // window held MORE rows than 4 x 500 could carry, so prints inside the window were
          // never seen this cycle. Before this line the sweep was silently short: every other
          // number in the run stayed clean. It has not fired at luciebot's measured 1.1-1.5k
          // rows/24 h (2.9 pages max) and is only reachable on a burst day or after a long gap.
          if (r.cappedAtPageLimit) {
            logError(
              `[monitor] ALERT page cap: ${r.address.slice(0, 10)}… read ${r.rowsFetched} activity rows ` +
                `(8 x 500 — 4, then 5-8 only when the 4th page came back full, v78) and the venue still had more — prints inside the ${MONITOR_HOURS} h window were ` +
                `NOT seen this cycle; raise the page budget only after pricing it (Lane A, t_4c9847c9)`
            );
          }
          if (r.dropped > 0) {
            log(
              `[monitor] print-type guard: ${r.address.slice(0, 10)}… dropped ${r.dropped} non-fill row(s) ` +
                `${JSON.stringify(r.droppedByType)}`
            );
          }
          if (r.uncataloguedTypes.length > 0) {
            logError(
              `[monitor] ALERT print-type guard saw UNCATALOGUED tape type(s) ${r.uncataloguedTypes.join(", ")} — ` +
                `classify before trusting this lane's counts`
            );
          }
        }
      );
      for (const t of activity) {
        if (t.timestamp.getTime() < since) continue;
        if (t.side !== "BUY") {
          // 2026-10-29 (Lane B, instrument): keep the print, copy nothing. The exit side of
          // the flow is the only thesis-linked signal the book could have, and it was being
          // dropped with no record (ObservedTrade: 4,660,889 BUY vs 10 SELL). Append-only
          // sidecar, no prisma write, no scoring input -- see src/lib/sell-log.ts.
          appendSellPrint({
            walletAddress: w.address,
            marketId: t.marketId,
            outcome: t.outcome,
            side: t.side,
            price: t.price,
            size: t.size,
            printTs: t.timestamp.getTime(),
            observationOnly: w.observationOnly,
            ...toProvenanceColumns(t.provenance),
          });
          continue; // copy entries only, not exits
        }
        // tuning review #64 Rec 1 (user-approved 2026-10-23): a blank marketId
        // cannot be scored. Polymarket "AND" parlay legs ship with no slug, so
        // /markets/slug/ 404s, the legacy ?slug= fallback returns the WHOLE
        // board, and fetchMarket('') returns payload[0] — the row would be
        // priced off a DIFFERENT market with no error line. Stamp it
        // observationOnly here, at intake, so no reader can ever copy it.
        // Order matters: doing the fetch guard FIRST would zero the drift gate
        // and start ADMITTING parlays. Intake first, fail-loud second.
        const isBlankMarket = !t.marketId || t.marketId.trim() === "";
        // Blank rows also need the question in the key: t.marketId is "" for
        // every parlay, so two legs with the same outcome/side would collapse
        // into one `seen` entry and one would be silently dropped.
        const dedupeKey = seenKey(t.marketId, t.marketQuestion, t.outcome, t.side, t.timestamp.getTime());
        if (seen.has(dedupeKey)) continue;
        try {
          // Detected price: current market price at detection time — COPY set
          // only. An observation-only row keeps the wallet's own fill price: the
          // market read plus its MarketSnapshot write is the per-fill cost that
          // makes a large sweep expensive, and these rows can never be copied.
          let detectedPrice = t.price;
          if (!w.observationOnly && !isBlankMarket) {
            try {
              const m = await adapter.fetchMarket(t.marketId);
              // price-side-inversion (2026-11-09, user-approved): the detection
              // price is stored on ObservedTrade and is what every booking falls
              // back to, so it must be the price of THIS leg's token by label.
              const p = priceForOutcome(m, t.outcome);
              if (p !== undefined) detectedPrice = p;
              await prisma.marketSnapshot.create({
                data: {
                  marketId: m.marketId,
                  conditionId: m.conditionId,
                  question: m.question,
                  category: m.category,
                  yesPrice: m.yesPrice,
                  noPrice: m.noPrice,
                  bestBid: m.bestBid,
                  bestAsk: m.bestAsk,
                  spread: m.spread,
                  liquidity: m.liquidity,
                  volume: m.volume,
                  timeToResolution: m.timeToResolutionHours,
                  isDemo: adapter.isDemo,
                  rawMarketJson: "{}",
                },
              });
            } catch {
              // Market lookup failure is non-fatal for detection; scoring will retry.
            }
          }
          await prisma.observedTrade.create({
            data: {
              walletAddress: w.address,
              marketId: t.marketId,
              conditionId: t.conditionId,
              marketQuestion: t.marketQuestion,
              marketCategory: t.marketCategory,
              // observed-trade-category-field (2026-09-23, approved): the token
              // above is the raw event-slug segment (v45 blacklist / per-slug cap
              // granularity); these two are the REAL category, so no reader has
              // to re-classify free text to get one.
              marketCategoryClass: t.marketCategoryClass,
              marketCategoryFine: t.marketCategoryFine,
              outcome: t.outcome,
              side: t.side,
              walletEntryPrice: t.price,
              detectedPrice,
              size: t.size,
              timestamp: t.timestamp,
              rawTradeJson: "{}",
              isDemo: adapter.isDemo,
              observationOnly: w.observationOnly || isBlankMarket,
              // polyterm-p1-provenance-persistence (2026-11-09, Lane B): persist the stamp
              // the adapter attached AT INGEST (src/lib/provenance.ts). Before this the label
              // died with the process, so a stored data-api print was indistinguishable from
              // a live CLOB tape row to every later reader. NULL here = the fetched row
              // carried no stamp, which is a fact worth keeping rather than papering over.
              ...toProvenanceColumns(t.provenance),
            },
          });
          seen.add(dedupeKey);
          if (isBlankMarket) blankMarket++;
          if (w.observationOnly || isBlankMarket) newObserved++;
          else newTrades++;
        } catch (e) {
          // Unique constraint = already seen; anything else is real.
          if (!(e instanceof Error && e.message.includes("Unique constraint"))) throw e;
        }
      }
      if (w.observationOnly) sweptObserve.push(w.address);
    } catch (e) {
      failures.push(`${w.address}: ${e instanceof Error ? e.message : e}`);
    }
  };
  const queue: MonitorWallet[] = [
    ...copyWallets.map((w) => ({ address: w.address, observationOnly: false })),
    ...observeWallets.map((w) => ({ address: w.address, observationOnly: true })),
  ];
  // rec-45076ed8d5d8 (approved 2026-12-02, Lane B): the cycle's own wallet count, captured
  // before the pool drains `queue`. Every later comparison that uses `queue.length` after
  // this point reads 0 — which is why a total fetch failure could read as a clean cycle.
  const walletCount = queue.length;
  const workers = Array.from({ length: Math.min(CONCURRENCY, queue.length) }, async () => {
    while (queue.length > 0) {
      const w = queue.shift()!;
      await processWallet(w);
    }
  });
  await Promise.all(workers);

  // v62 (tuning review #34 rec 1, user-approved 2026-09-23): stamp the wallets
  // this sweep covered, so the next cycle takes the LEAST recently observed
  // ones. Without the stamp the cap re-takes the newest demotions every cycle
  // and the trailing-7d window behaves as a ~4 h window (measured 09-23: 108 of
  // 175 eligible wallets observed zero rows in 24 h). Non-fatal: a stamp failure
  // must never fail a monitor run that already stored its trades.
  let stamped = 0;
  try {
    stamped = await stampObserved(sweptObserve);
  } catch (e) {
    logError(`OBSERVE stamp failed (rotation will re-sweep the same wallets): ${e instanceof Error ? e.message : e}`);
  }

  log(
    `Trade monitor complete: ${newTrades + newObserved} new observed trades ` +
      `(${newTrades} copy-eligible, ${newObserved} observation-only).`
  );
  if (blankMarket > 0) {
    log(
      `[BLANK-MARKET] ${blankMarket} row(s) stored observationOnly — no marketId, so they cannot be ` +
        `priced or copied (Polymarket AND-parlay legs). Counted, not silent.`
    );
  }
  if (sweptObserve.length > 0) {
    const eligible = await observeEligibleCount(adapter.isDemo);
    const cycles = Math.max(1, Math.ceil(eligible / MAX_OBSERVE));
    log(
      `[OBSERVE-ROTATION] swept ${sweptObserve.length}/${eligible} eligible (least-recently-observed first, ` +
        `stamped ${stamped}); full pool every ~${cycles} cycles ≈ ${cycles * 11} min`
    );
  }
  if (failures.length) {
    // One line per failed cycle, so a lossy cycle is countable from the log alone
    // (headers == complete + fetch-fail). Additive output only: retry counts, timeouts
    // and MONITOR_CONCURRENCY are deliberately untouched.
    const outcome = { wallets: walletCount, failed: failures.length, newTrades, newObserved };
    log(fetchFailLine(outcome) as string);
    logError(`Failures (${failures.length}):\n` + failures.slice(0, 5).join("\n"));
    // The guard read `failures.length === queue.length`, and `queue` is EMPTY by the time the
    // pool has drained — so 65 failures against 0 queued compared false and a total fetch
    // failure was recorded as a completed cycle (the 12-01 window: 3 cycles). It now reads the
    // wallet count the cycle started with, through the unit-tested predicate.
    if (newTrades + newObserved === 0 && isTotalFetchFailure(outcome)) {
      throw new Error(`All ${walletCount} wallet activity fetches failed — see errors above.`);
    }
  }
}

main()
  .catch((e) => {
    logError("monitor:trades FAILED:", e);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
