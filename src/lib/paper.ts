/**
 * Paper trading engine. Creates simulated positions ($.25–$20), updates their
 * PnL, and resolves them. All functions call assertPaperOnly() as a tripwire.
 * PnL model for a BUY of outcome O at price p with $S: shares = S/p,
 * value = shares * currentPrice, pnl = value - S. On resolution the price is
 * 1 (won) or 0 (lost). SELL is modeled as buying the opposite outcome.
 */

import { prisma } from "./db";
import { assertPaperOnly, clampPaperSize, checkCircuitBreaker } from "./safety";
import { applyMaturitySizeFactor, type MaturityFactors } from "./maturity-size";
import { recordFillIntent, stampIntentLink } from "./fill-intent";
import { appendCloseReason } from "./close-log";
import { feeColumnsFor } from "./fee";

/**
 * FILL-AWARE BOOKING — approved 2026-10-27 ("I approve your recommendations") and re-affirmed
 * 2026-10-28 ("All 5 are approved"). The resolver's >=80% coverage floor is WAIVED.
 *
 * The C-200 lane hands the Rust sidecar `max(0.01, price - 0.02)` and then books every leg at
 * `p(fill) = 1`. That is not a modelling choice, it is a fiction with a measured size: 61% of booked
 * C-200 PnL ($802.73 of $1,313.66) sits on legs that never filled, and the booked-vs-fill-aware ratio
 * is 2.87x.
 *
 * WHY WAIVING THE FLOOR IS SAFE — the misspecification is ONE-SIDED. `fillStatus` is only stamped
 * when the resolver holds positive evidence:
 *   "filled"   -> book window showed the level reachable, or the tape cleared it under the flat model
 *   "unfilled" -> book window showed it NOT reachable, or the tape proved the deeper level never printed
 *   NULL       -> "unresolved": no book window AND silent tape. 26.4% of intents sit here today.
 * An unresolved leg books exactly as it did before (p(fill)=1, the optimistic number). So flipping
 * this can only REMOVE PnL that provably never existed; it can never manufacture a worse book from
 * ignorance. That is why the 80% floor protects against nothing here, and why a partially-resolved
 * book is still strictly more truthful than an un-resolved one.
 */
export function fillAwareBookingEnabled(): boolean {
  // DEFAULT ON since 2026-10-28. The approved flip is implemented as the CODE default rather than an
  // env var set at the call sites, because nothing in this repo loads .env automatically (no dotenv
  // import anywhere) and the three PnL-writing sites are reached from several entrypoints -- the hourly
  // update-pnl cron, score-trades, and the EOD report. Setting a var in one of those shells would flip
  // MARKS on one process and SETTLEMENTS on another, producing a book internally inconsistent about
  // whether a leg was ever a position. A code default cannot be partially applied.
  // Opt out with FILL_AWARE_BOOKING=0 (also accepts "false"/"off") to restore p(fill)=1 exactly.
  const v = (process.env.FILL_AWARE_BOOKING ?? "").trim().toLowerCase();
  return !(v === "0" || v === "false" || v === "off");
}

/** Booked PnL for one leg. Unstamped legs pass through untouched — see the note above. */
export function bookedPnl(leg: { fillStatus?: string | null }, pnl: number): number {
  if (!fillAwareBookingEnabled()) return pnl;
  if (leg.fillStatus === "unfilled") return 0;
  return pnl;
}

/**
 * True only when fill-aware booking is ON and the resolver proved this leg was never a position.
 *
 * 2026-12-07 (self-audit): this predicate exists because `bookedPnl` alone is not enough. Zeroing an
 * unfilled leg's PnL removes it from a SUM but leaves it inside every population that is counted
 * rather than added — a win-rate denominator and a ROI cost base. Measured on live C-200 the day
 * after the fill-aware EOD fix: n stayed 3,344, win rate fell 39.23% -> 34.96% (908 legs we never
 * bought became losses) and ROI fell 12.84% -> 7.92% ($14,059.85 of stake charged on legs that were
 * never positions). A leg that was never a position is not an outcome to score — it is excluded.
 */
export function isUnfilledLeg(leg: { fillStatus?: string | null }): boolean {
  return fillAwareBookingEnabled() && leg.fillStatus === "unfilled";
}

export function computePnl(entryPrice: number, currentPrice: number, sizeUsd: number): number {
  if (entryPrice <= 0) return 0;
  const shares = sizeUsd / entryPrice;
  return Math.round((shares * currentPrice - sizeUsd) * 100) / 100;
}

/**
 * v41 (2026-08-31 report, user-approved): C-200 (BANKROLL_200) size mapping.
 * Maps the STANDARD-scale parent size (0.25-20) into the C-200 band
 * ($0.20-$20 - overall cap raised from $10) and applies calibration-band
 * multipliers from the N=1,076 C-200 calibration analysis:
 *   entry < 0.20  x2.0  - the only significant positive edge (excess +0.31,
 *                         z=+4.47; current regime z=+4.82 +$400.83) — v51
 *                         (2026-09-07 report, approved): reinforced from x1.5
 *   0.20-0.40     x1.0  - positive excess (z=+2.72) but dollar-negative; watch
 *   0.40-0.60     x0.25 - dead zone: 48% of volume, -$271.70 = 99.9% of total
 *                         drag; current regime z=-3.75 -$205.01 — v51
 *                         (2026-09-07 report, approved): deepened from x0.5
 *                         (was x0.75 v42, x1.0 pre-v42)
 *   entry >= 0.60 x0.5  - significant premium drag on favorites (z=-2.49/-2.42;
 *                         current-regime fixed — leave alone)
 * Band sizing lives HERE (single source of truth); the v37 rules-layer
 * factors (deadZoneSizeFactor / longshotSizeFactor) are neutralized at 1.0
 * (RuleSet v39) so the bands apply exactly once. Caller clamps the result.
 * Applies to the LEGACY path + short-TTR lane copies (lane bypasses Kelly);
 * Kelly-sized main-lane copies bypass this map but get the v51 band rails
 * (applyKellyBandRails) so the two paths cannot contradict on the dead zone
 * and the long-shot band.
 */
/** Shipped band constants — the defaults when no ruleset factors are passed. */
export const C200_BAND_DEFAULTS = { longshot: 2.0, deadZone: 0.25, premium: 0.5 } as const;

export function mapBankroll200Size(
  standardScaleSize: number,
  entryPrice: number,
  // v54 (2026-09-15 Rec 1, user-approved): band multipliers are rule fields.
  // Omitted → the shipped constants, byte-identical to pre-v54 behavior.
  // v71 (2026-11-03 profit-recs #1, user-approved): `premium` joined the override
  // set. It was the only band still read straight from C200_BAND_DEFAULTS, so the
  // >=0.60 tilt could not be lane-scoped at all.
  factors: { longshot?: number; deadZone?: number; premium?: number; longshotFloor?: number } = {}
): number {
  const longshot = factors.longshot ?? C200_BAND_DEFAULTS.longshot;
  const deadZone = factors.deadZone ?? C200_BAND_DEFAULTS.deadZone;
  const premium = factors.premium ?? C200_BAND_DEFAULTS.premium;
  const longshotFloor = factors.longshotFloor ?? 0; // v67: 0 = no floor (legacy)
  // v67 (profit-recs #1, user-approved 2026-10-24): the long-shot multiplier needs a
  // LOWER bound. It was `entryPrice < 0.2` with nothing underneath, so the ruleset's
  // largest factor (3.5x) applied hardest at the smallest prices -- i.e. the book put its
  // biggest clip on its longest odds. Measured below 0.05 (66 legs, 33 markets, $1,694):
  // clip $25.66 (largest in the book), avgP 0.034, settlement hit 0.0% against a 3.39%
  // break-even, -$1,041 realized (-61%); C-200 alone averaged $47.62 with a $100 max.
  // The 0.05-0.20 cell earns +98% to +102% on truth and is untouched.
  // Default 0 => no floor => byte-identical to pre-v67 behaviour, so landing this code
  // changes nothing until a RuleSet version sets the field.
  const percent = (standardScaleSize - 0.25) / (20.0 - 0.25);
  let size = 0.2 + percent * (20.0 - 0.2);
  // Only apply band multipliers to sane prices (0..1 markets); non-finite or
  // <=0 entries (bad data) fall through at x1.0.
  if (Number.isFinite(entryPrice) && entryPrice > 0) {
    if (entryPrice < 0.2 && entryPrice >= longshotFloor) size *= longshot; // v51 x1.5 → v54 field → v67 floor
    else if (entryPrice >= 0.6) size *= premium;
    else if (entryPrice >= 0.4) size *= deadZone; // v51 x0.5 → v54 rule field
  }
  return size;
}

/**
 * v51 (2026-09-07 C-200 daily report changes 1+2, user-approved — explicit
 * Kelly-window freeze override, effective immediately): band rails on
 * Kelly-sized admits so the Kelly path cannot contradict the band map on the
 * two regime-robust findings while λ̂ tables sit between refits:
 *   dead zone [0.40, 0.60): cap at the legacy-equivalent (x0.25 map) size —
 *     Kelly must never ride a dead-band copy larger than the legacy path would
 *   long-shot <0.20: floor at the legacy-equivalent (x2.0 map) size — Kelly
 *     must never shrink the one proven winner below what legacy would book
 * Inert today: Kelly already skips the dead zone (lambda +0.03 -> f* <= 0)
 * and fully funds <0.20 (lambda -0.91) up to kellyMaxSizeUsd, so the rails
 * only bind if a refit (e.g. Sep 15) moves those band lambdas. Pure function.
 */
export function applyKellyBandRails(
  kellySizeUsd: number,
  legacyEquivUsd: number,
  entryPrice: number
): number {
  // v57 (2026-09-18 daily report change B, user-approved): the cap now covers
  // [0.20, 0.60) — the 0.20–0.40 band has a SIGNIFICANT POSITIVE entry edge
  // (+6.4pp, z=+2.37) yet −$429.77 realized all-time, and the 14d clip-size split
  // is the explanation: ≤$15 → +$149 on 84 trades · $15–30 → −$116 on 17 ·
  // ≥$30 → −$331 on 8. Its band map is ×1.0, so it fell through this rail to raw
  // kellySizeUsd and could ride to the $100 ceiling. Caps at the legacy-equivalent
  // size, exactly like the dead zone.
  if (entryPrice >= 0.2 && entryPrice < 0.6) return Math.min(kellySizeUsd, legacyEquivUsd);
  // v77 (2026-12-13, operator-approved `apr-rec-b3813a652181`): this branch used to be
  // Math.max — a size FLOOR on a rail whose every other branch is a CAP. It was justified by
  // "Kelly already skips the dead zone and fully funds <0.20 up to kellyMaxSizeUsd, so the
  // rails only bind if a refit moves those band lambdas", but the refit DID move them: the
  // sub-0.20 lambda is -0.5308, so half-Kelly runs to kellyMaxSizeUsd and the floor then
  // raised size to at least the legacy equivalent. Measured: the six $100 clips in the Kelly
  // cohort are exactly the six sub-0.20 Kelly legs (booked -$758.52 vs -$219.91 at a flat $18
  // clip vs -$122.17 at the lane's $10). A rail must never increase size. v77 also adds the
  // 0.20 admission floor (c200MainPathMinEntryPrice), which removes the need to size this
  // band on the main path at all; this fix is the belt-and-suspenders for any future refit.
  if (entryPrice < 0.2) return Math.min(kellySizeUsd, legacyEquivUsd);
  return kellySizeUsd;
}

export async function openPaperTrade(params: {
  decisionJournalId: string;
  walletAddress: string;
  marketId: string;
  outcome: string;
  side: string;
  entryPrice: number;
  simulatedPositionSize: number;
  isDemo?: boolean;
  botId?: string; // <--- NEW
  venue?: string; // Phase 3: Multi-Venue expansion
  marketQuestion?: string; // TR-16: lets the Rust sidecar resolve a real Kalshi ticker
  // v49 Phase B: set on Kelly-sized copies. Bypasses the v41 calibration-band
  // remap (mapBankroll200Size — Kelly already sized from the same λ̂ bands;
  // applying both would double-size) and clamps at kellyMaxSizeUsd instead of
  // the legacy BOT_LIMITS $20 cap. Omitted → legacy path, byte-identical.
  kelly?: { maxSizeUsd: number };
  // v54: C-200 band multipliers from the active ruleset (see rules.ts).
  bandFactors?: { longshot?: number; deadZone?: number; premium?: number; longshotFloor?: number };
  // v68: STANDARD maturity schedule. ttrHours is time-to-resolution AT ENTRY (hours remaining,
  // decision-time variable — never the realised holding time). Both omitted => no change, which
  // is what every non-STANDARD caller and every pre-v68 caller does.
  maturityTtrHours?: number | null;
  maturityFactors?: MaturityFactors | null;
}) {
  assertPaperOnly("openPaperTrade");
  const botId = params.botId ?? "STANDARD";
  const venue = params.venue ?? "Polymarket";
  let size = params.simulatedPositionSize;

  // Enforce Phase 1 Safety: Circuit Breaker
  await checkCircuitBreaker(prisma, botId);

  if (botId === "BANKROLL_200" && !params.kelly) {
    // v41: calibration-band mapping + overall cap raise ($10 -> $20). Bypassed
    // for Kelly-sized copies (v49) — no double sizing with the sizer.
    size = mapBankroll200Size(size, params.entryPrice, params.bandFactors);
  } else if (botId !== "BANKROLL_200") {
    // v68: STANDARD maturity schedule, applied BEFORE clampPaperSize on purpose. The shadow that
    // justified it clamped at BOT_LIMITS.STANDARD {0.25, 20.00} before quoting +$4,397/90d, so the
    // clamp must stay downstream or the effect would be overstated: an $18 leg at 1.5x books $20,
    // not $27. C-200 is excluded — its size is the band map / Kelly on a different axis, and
    // applying both would double-size exactly the way v49's Kelly bypass exists to prevent.
    size = applyMaturitySizeFactor(size, params.maturityTtrHours, params.maturityFactors);
  }

  // Ensure absolute bounds enforcement. Kelly-sized copies clamp at the
  // rule-set kellyMaxSizeUsd (default $60) via the override.
  size = clampPaperSize(size, botId, params.kelly?.maxSizeUsd);

  // Feature: Phase 4 (Shadow Production)
  // Route the C-200 bot through the Rust FAK Execution API instead of direct DB write.
  if (botId === "BANKROLL_200") {
    console.log(`[Node.js] Dispatching Execution Intent to Rust Core for ${botId}...`);
    try {
      await fetch("http://127.0.0.1:3014/execute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          bot_id: botId,
          venue,
          market_id: params.marketId,
          market_question: params.marketQuestion ?? "",
          outcome: params.outcome,
          side: params.side,
          price: params.entryPrice,
          size_usd: size,
          decision_journal_id: params.decisionJournalId,
          wallet_address: params.walletAddress
        })
      });
      // c200-maker-fill-assumption option (b): remember the price this lane was
      // HANDED, so the sidecar's modelled `intent - 0.02` entry becomes a
      // measurement. Write-only shadow, own guard — recordFillIntent never throws,
      // so a shadow failure can never be reported as an execution-engine failure.
      await recordFillIntent({
        decisionJournalId: params.decisionJournalId,
        botId,
        venue,
        marketId: params.marketId,
        outcome: params.outcome,
        side: params.side,
        intentPrice: params.entryPrice,
        sizeUsd: size,
      });
      // Rust webhook will handle the DB write upon successful simulation
      return { id: "rust-pending" };
    } catch (e) {
      throw new Error(`Rust Execution Engine offline or failed: ${e}`);
    }
  }

  return await prisma.$transaction(async (tx) => {
    if (botId !== "STANDARD") {
      const bankroll = await tx.botBankroll.findUniqueOrThrow({ where: { botId } });
      if (bankroll.cashBalance < size) {
        throw new Error(`Insufficient capital for ${botId}: Available $${bankroll.cashBalance.toFixed(2)}, Required $${size.toFixed(2)}`);
      }
      await tx.botBankroll.update({
        where: { botId },
        data: { cashBalance: { decrement: size } }
      });
    }

    return await tx.paperTrade.create({
      data: {
        botId,
        venue,
        decisionJournalId: params.decisionJournalId,
        walletAddress: params.walletAddress,
        marketId: params.marketId,
        outcome: params.outcome,
        side: params.side,
        entryPrice: params.entryPrice,
        currentPrice: params.entryPrice,
        simulatedPositionSize: size,
        unrealizedPnl: 0,
        status: "open",
        isDemo: params.isDemo ?? false,
      },
    });
  });
}

/**
 * Record an execution result coming back from the Rust execution engine
 * (execution-result webhook). The ONLY place — besides resolve/close — that
 * mutates BotBankroll, so the cash ledger stays consistent with paper.ts.
 */
export async function recordExecutionResult(body: {
  botId: string;
  venue: string;
  decisionJournalId: string;
  walletAddress: string;
  marketId: string;
  outcome: string;
  side: string;
  entryPrice: number;
  simulatedPositionSize: number;
}): Promise<void> {
  assertPaperOnly("recordExecutionResult");
  // c200-maker-fill-assumption option (b): the transaction RETURNS the leg it
  // created, so the shadow link below can stamp the intent price onto it.
  const trade = await prisma.$transaction(async (tx) => {
    // 1. If compounding bot, deduct cash
    if (body.botId !== "STANDARD") {
      const bankroll = await tx.botBankroll.findUniqueOrThrow({ where: { botId: body.botId } });
      if (bankroll.cashBalance < body.simulatedPositionSize) {
        throw new Error(`Insufficient capital`);
      }
      await tx.botBankroll.update({
        where: { botId: body.botId },
        data: { cashBalance: { decrement: body.simulatedPositionSize } },
      });
    }
    // 2. Write the trade based on Rust's FAK fill confirmation
    return await tx.paperTrade.create({
      data: {
        botId: body.botId,
        venue: body.venue,
        decisionJournalId: body.decisionJournalId,
        walletAddress: body.walletAddress,
        marketId: body.marketId,
        outcome: body.outcome,
        side: body.side,
        entryPrice: body.entryPrice,
        currentPrice: body.entryPrice,
        simulatedPositionSize: body.simulatedPositionSize,
      },
    });
  });
  // c200-maker-fill-assumption option (b): AFTER the booking commits (so the worst
  // case is a booked copy with no measurement), stamp the intent price this fill
  // came from onto the leg. Two shadow writes on a nullable column — no booked
  // figure, balance or PnL is touched, and it cannot throw.
  if (trade) {
    await stampIntentLink({
      paperTradeId: trade.id,
      decisionJournalId: body.decisionJournalId,
      marketId: body.marketId,
      outcome: body.outcome,
      side: body.side,
      venue: body.venue,
      botId: body.botId,
    });
  }
}

/**
 * 2026-09-17 (#28 rec 2): refuse a write whose inputs are missing BEFORE it
 * reaches Prisma, where an undefined String surfaces as the opaque
 * "Failed to convert JavaScript value 'Undefined' into rust type 'String'" and
 * aborts the whole hourly mark. Throwing here keeps it a per-trade failure that
 * update-pnl records and steps over — with the field named in the log.
 */
function assertWritableInputs(fn: string, tradeId: unknown, price?: unknown) {
  if (typeof tradeId !== "string" || tradeId.length === 0) {
    throw new Error(`${fn}: tradeId is ${String(tradeId)} — refusing the write`);
  }
  if (price !== undefined && (typeof price !== "number" || !Number.isFinite(price))) {
    throw new Error(`${fn}: price is ${String(price)} for trade ${tradeId} — refusing the write`);
  }
}

/** Update an open paper trade with the latest price; snapshot PnL. */
export async function updatePaperTradePrice(tradeId: string, currentOutcomePrice: number) {
  assertPaperOnly("updatePaperTradePrice");
  assertWritableInputs("updatePaperTradePrice", tradeId, currentOutcomePrice);
  const trade = await prisma.paperTrade.findUniqueOrThrow({ where: { id: tradeId } });
  if (trade.status !== "open") return trade;
  const pnl = bookedPnl(trade, computePnl(trade.entryPrice, currentOutcomePrice, trade.simulatedPositionSize));
  const [updated] = await prisma.$transaction([
    prisma.paperTrade.update({
      where: { id: tradeId },
      data: { currentPrice: currentOutcomePrice, unrealizedPnl: pnl },
    }),
    prisma.pnlSnapshot.create({
      data: { paperTradeId: tradeId, price: currentOutcomePrice, pnl },
    }),
  ]);
  return updated;
}

/** Resolve a paper trade when the underlying market resolves. */
export async function resolvePaperTrade(tradeId: string, won: boolean) {
  assertWritableInputs("resolvePaperTrade", tradeId);
  if (typeof won !== "boolean") throw new Error(`resolvePaperTrade: won is ${String(won)} for trade ${tradeId} — refusing the write`);
  assertPaperOnly("resolvePaperTrade");
  const trade = await prisma.paperTrade.findUniqueOrThrow({ where: { id: tradeId } });
  if (trade.status === "resolved") return trade;
  const finalPrice = won ? 1 : 0;
  const pnl = bookedPnl(trade, computePnl(trade.entryPrice, finalPrice, trade.simulatedPositionSize));
  const payout = trade.simulatedPositionSize + pnl;
  // The fee columns are stamped HERE, at settlement, not at creation: a C-200 leg is
  // created by the Rust sidecar's webhook and its fill price only settles afterwards,
  // so the row's own entryPrice / size at this instant is the honest base.
  const fee = feeColumnsFor({
    entryPrice: trade.entryPrice,
    simulatedPositionSize: trade.simulatedPositionSize,
    realizedPnl: pnl,
    status: "resolved",
    marketId: trade.marketId,
    fillStatus: trade.fillStatus,
  });

  return prisma.$transaction(async (tx) => {
    if (trade.botId !== "STANDARD") {
      await tx.botBankroll.update({
        where: { botId: trade.botId },
        data: {
          cashBalance: { increment: payout },
          realizedPnl: { increment: pnl }
        }
      });
    }
    return tx.paperTrade.update({
      where: { id: tradeId },
      data: {
        status: "resolved",
        currentPrice: finalPrice,
        unrealizedPnl: 0,
        realizedPnl: pnl,
        resolvedAt: new Date(),
        feeUsd: fee.feeUsd,
        feeExitUsd: fee.feeExitUsd,
        feeRate: fee.feeRate,
        feeBasis: fee.feeBasis,
      },
    });
  });
}

/**
 * v53 (2026-09-13 daily report Change 1, user-approved): tier-1 stale exit
 * policy, extracted as a pure function so the rule is unit-testable.
 *
 * winMove = signed move toward the winning outcome. BUY: rising price wins.
 * SELL (modeled as buying the opposite outcome; future-proof): falling wins.
 */
export function winMovePct(side: string, entryPrice: number, price: number): number {
  if (entryPrice <= 0) return 0;
  return side === "SELL" ? (entryPrice - price) / entryPrice : (price - entryPrice) / entryPrice;
}

export type StaleExitAction = "none" | "tier1" | "hard_max_age";

export interface StaleExitRules {
  staleExitHours: number;
  staleExitMinMove: number;
  staleExitHardHours: number;
  staleExitAdverseOnly: number;
  staleExitAdverseMove: number;
}

export interface StandardStaleExitRules {
  standardStaleExitHours: number;
  standardStaleExitBandMin: number;
}

/**
 * Whether the SCOPED stale exit (v66) fires for an open STANDARD position.
 *
 * Deliberately a separate function from staleExitDecision, not another tier inside it:
 * the C-200 rail is unconditional and has a tier-1 adverse cut, while STANDARD gets
 * ONE rule -- a hard max-age, and only for positions ENTERED at or above the band
 * floor. Folding them together would let a future edit to the C-200 tiers silently
 * change what STANDARD exits on.
 *
 * The band floor is an ENTRY-price test, not a current-price test: the measurement is
 * "positions entered >= 0.60", and using the live mark would let a winner drift into
 * scope (or a loser out of it) after the fact, which is the lookahead the scope exists
 * to avoid.
 *
 * Disabled by convention: standardStaleExitHours = 0 means never fire.
 */
export function standardStaleExitFires(
  ageHours: number,
  entryPrice: number,
  rules: StandardStaleExitRules
): boolean {
  const hours = rules.standardStaleExitHours;
  if (!hours || hours <= 0) return false;
  if (!Number.isFinite(entryPrice) || entryPrice < rules.standardStaleExitBandMin) return false;
  return ageHours >= hours;
}

/**
 * Which stale-exit tier (if any) fires for an open C-200 position.
 *
 *   hard_max_age — age ≥ staleExitHardHours: unconditional close at last price.
 *   tier1        — age ≥ staleExitHours AND the move is bad enough:
 *                  legacy (staleExitAdverseOnly = 0): winMove < staleExitMinMove
 *                  ("flat is bad" — cut anything not already up ≥5%);
 *                  v53 (staleExitAdverseOnly = 1): winMove ≤ staleExitAdverseMove
 *                  (adverse only — flat/slightly-up positions run to max-age).
 */
export function staleExitDecision(
  ageHours: number,
  winMove: number,
  rules: StaleExitRules
): StaleExitAction {
  if (ageHours >= rules.staleExitHardHours) return "hard_max_age";
  if (ageHours < rules.staleExitHours) return "none";
  const tier1Fires =
    rules.staleExitAdverseOnly === 1
      ? winMove <= rules.staleExitAdverseMove
      : winMove < rules.staleExitMinMove;
  return tier1Fires ? "tier1" : "none";
}

/**
 * Close a paper trade early at the current market price (rule-driven exit).
 */
export async function closePaperTrade(tradeId: string, exitPrice: number, reason: string) {
  assertPaperOnly("closePaperTrade");
  assertWritableInputs("closePaperTrade", tradeId, exitPrice);
  const trade = await prisma.paperTrade.findUniqueOrThrow({ where: { id: tradeId } });
  if (trade.status !== "open") return trade;
  const pnl = bookedPnl(trade, computePnl(trade.entryPrice, exitPrice, trade.simulatedPositionSize));
  const payout = trade.simulatedPositionSize + pnl;
  appendCloseReason({
    id: tradeId,
    botId: trade.botId,
    marketId: trade.marketId,
    outcome: trade.outcome,
    entryPrice: trade.entryPrice,
    exitPrice,
    sizeUsd: trade.simulatedPositionSize,
    pnl,
    ageHours: Math.round((Date.now() - trade.openedAt.getTime()) / 3_600_000),
    reason,
  });

  const fee = feeColumnsFor({
    entryPrice: trade.entryPrice,
    simulatedPositionSize: trade.simulatedPositionSize,
    realizedPnl: pnl,
    status: "closed",
    marketId: trade.marketId,
    fillStatus: trade.fillStatus,
  });

  return prisma.$transaction(async (tx) => {
    if (trade.botId !== "STANDARD") {
      await tx.botBankroll.update({
        where: { botId: trade.botId },
        data: {
          cashBalance: { increment: payout },
          realizedPnl: { increment: pnl }
        }
      });
    }
    return tx.paperTrade.update({
      where: { id: tradeId },
      data: {
        status: "closed",
        currentPrice: exitPrice,
        unrealizedPnl: 0,
        realizedPnl: pnl,
        closedAt: new Date(),
        feeUsd: fee.feeUsd,
        feeExitUsd: fee.feeExitUsd,
        feeRate: fee.feeRate,
        feeBasis: fee.feeBasis,
      },
    });
  });
}
