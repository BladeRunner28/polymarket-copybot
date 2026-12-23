/**
 * Trade scoring: given an observed wallet trade + current market state +
 * wallet profile + active rules, decide paper_copy / watchlist / skip.
 * Pure function — easy to test.
 */

import { MarketState } from "../types";
import { Rules, effectiveDriftTolerance } from "../rules";
import { clampPaperSize } from "../safety";

export interface TradeScoreInput {
  walletGlobalScore: number; // 0..100
  walletCategoryWinRate?: number; // 0..1 for this market's category
  walletEntryPrice: number; // 0..1
  currentPrice: number; // 0..1
  spread?: number;
  liquidity?: number;
  timeToResolutionHours?: number;
  // Feature: Phase 1 - Orderbook Imbalance (OBI) 
  // Defines if the current L2 orderbook is severely tilted against our side.
  // A positive number means OBI is in our favor, heavily negative is dangerous.
  orderbookImbalance?: number; 
  
  // Phase 7: Predictive ML features
  swarmCount?: number; // Number of distinct top wallets taking this side in the last hour
  tradeSize?: number; // USD size of the observed trade (to detect whales)
  // Phase 8: Regulatory/Political sentiment agreement. Signed: positive when
  // the latest regulatory sentiment aligns with this trade's direction.
  // Legacy path (sentimentEvidenceEnabled = 0); superseded by sentimentDelta.
  regulatoryAgreement?: number; // -1..1
  // Phase A2 (v39): calibrated sentiment evidence edge, signed for THIS trade's
  // direction, in probability points (posterior − market). Active when
  // rules.sentimentEvidenceEnabled = 1; replaces the legacy fixed boost.
  sentimentDelta?: number; // -1..1
}

export interface TradeScoreResult {
  decision: "paper_copy" | "watchlist" | "skip";
  /** Short-TTR lane copies are still paper_copy but flagged for routing/measurement. */
  lane?: "short_ttr";
  copyScore: number; // 0..100
  confidence: number; // 0..1
  /**
   * Real gate inputs (2026-09-20 daily report change 2, user-approved).
   *
   * `confidence` above is 0 BY CONSTRUCTION on skip/watchlist/lane paths (three
   * skip returns hardcode it), which left 99.2% of skip rows unable to answer
   * 'what did the minConfidence gate actually see?'. These two fields carry the
   * values the gates used: the confidence as computed (before any zeroing) and the
   * post-boost decision score at full precision.
   */
  rawConfidence: number; // 0..1 — as computed, before the skip paths zero it
  adjustedCopyScore: number; // post-boost score, unrounded
  simulatedPositionSize: number | null; // USD 5..20, only for paper_copy
  reasons: string[];
  risks: string[];
  breakdown: {
    walletQualityScore: number;
    categoryFitScore: number;
    entryTimingScore: number;
    spreadScore: number;
    liquidityScore: number;
    thesisScore: number;
  };
}

function clamp(v: number, lo = 0, hi = 100): number {
  return Math.min(hi, Math.max(lo, v));
}

/**
 * rec-7b517287d149 (user-approved 2026-12-22T14:13Z): the swarm boost is a CROWD signal, so the
 * trigger counts DISTINCT wallets in the prior hour, never ObservedTrade rows. One wallet filling
 * 3-35 times used to read as a swarm: 51/51 live-era swarm legs had 1 distinct wallet, 0/1,077
 * live-era C-200 decisions had >=3 distinct, and the tagged legs read -13.97pp outcome excess
 * CI [-24.81,-1.36] n=40 against +0.46pp for non-swarm.
 */
export function distinctSwarmCount(walletAddresses: Array<string | null | undefined>): number {
  const seen = new Set<string>();
  for (const w of walletAddresses) if (w) seen.add(w);
  return seen.size;
}

export function scoreTrade(input: TradeScoreInput, rules: Rules): TradeScoreResult {
  const reasons: string[] = [];
  const risks: string[] = [];

  // Drift is SIGNED (Lane A, approved 2026-10-26). Positive = the price moved AGAINST us
  // since the wallet's own entry, so we would pay MORE for the same position ("chasing").
  // Negative = the price fell, so we pay LESS for the same position — strictly better.
  //
  // The gate used to take Math.abs, which cannot tell a discount from a chase, so it
  // rejected bargains under the same "(too late)" rule as chasing. Measured on
  // data/drift-shadow.jsonl (settled, ex-$0.10-dust, deduped per wallet/market/outcome,
  // market-clustered CIs): FAVOURABLE n=4,303 net +31.9%, ADVERSE n=4,021 net -19.0%,
  // all-blocked +7.3% — the blend that hid the split. By magnitude the two halves are
  // OPPOSITE, not symmetric: adverse >=0.05 is -32.5% (n=2,434, rightly blocked) while
  // favourable >=0.05 is median +43.4% / trimmed +53.9%, top-10 legs only 7% of total.
  const driftSigned = input.currentPrice - input.walletEntryPrice;
  /** How far the price moved AGAINST us. A favourable move is 0, never adverse. */
  const adverseDrift = Math.max(0, driftSigned);
  /** Magnitude, kept for reporting and for the legacy absolute readings. */
  const drift = Math.abs(driftSigned);
  const spread = input.spread ?? 0.1; // unknown spread treated as bad
  const liquidity = input.liquidity ?? 0;
  const ttr = input.timeToResolutionHours;

  // Short-TTR lane eligibility: market resolves inside the lane window and the
  // entry is not stale beyond the lane's relaxed drift cap. Requires the lane
  // to be enabled (shortTtrMaxHours > 0).
  const laneEligible =
    rules.shortTtrMaxHours > 0 &&
    ttr !== undefined &&
    ttr >= rules.shortTtrMinHours &&
    ttr <= rules.shortTtrMaxHours &&
    // A favourable (cheaper) move cannot disqualify the lane — same sign defect as the
    // main gate. 2026-10-26.
    adverseDrift <= rules.shortTtrMaxDrift;

  // --- Hard gates (rules) -> skip ---
  const hardSkips: string[] = [];
  if (input.walletGlobalScore < rules.minWalletGlobalScore)
    hardSkips.push(`wallet score ${input.walletGlobalScore.toFixed(0)} < min ${rules.minWalletGlobalScore}`);
  if (spread > rules.maxSpread)
    hardSkips.push(`spread ${spread.toFixed(3)} > max ${rules.maxSpread}`);
  if (liquidity < rules.minLiquidity)
    hardSkips.push(`liquidity $${liquidity.toFixed(0)} < min $${rules.minLiquidity}`);
  // v57 change A: the tolerance is price-RELATIVE in the long-shot band, where a
  // flat 0.4¢ is 2–8% of price instead of 0.7%. longshotDriftPct 0 = legacy.
  const driftTolerance = effectiveDriftTolerance(rules, input.currentPrice);
  // Only a move AGAINST us is "too late". A price that fell since the wallet's entry is
  // the same position cheaper, so it is never skipped for drift (2026-10-26, Lane A).
  if (adverseDrift > driftTolerance)
    hardSkips.push(
      `price drifted ${adverseDrift.toFixed(3)} against us since entry > max ${driftTolerance.toFixed(4)} (too late)`
    );
  if (ttr !== undefined && ttr < rules.minTimeToResolutionHours)
    hardSkips.push(`resolves in ${ttr.toFixed(1)}h < min ${rules.minTimeToResolutionHours}h`);
  if (input.currentPrice > rules.maxEntryPrice || input.currentPrice < 1 - rules.maxEntryPrice)
    hardSkips.push(
      `price ${input.currentPrice.toFixed(3)} near certainty (band ${(1 - rules.maxEntryPrice).toFixed(2)}–${rules.maxEntryPrice.toFixed(2)}) — limited upside`
    );
  // Feature: Phase 1 - Orderbook Imbalance (OBI)
  // Protect against massive sell walls directly against our entry direction.
  if (input.orderbookImbalance !== undefined && input.orderbookImbalance < rules.minOrderbookImbalance) {
    hardSkips.push(`Orderbook Imbalance is severely hostile (${input.orderbookImbalance.toFixed(2)} < ${rules.minOrderbookImbalance.toFixed(2)}). Smart money sell-wall detected.`);
  }

  // --- Component scores ---
  const walletQualityScore = clamp(input.walletGlobalScore);
  const categoryFitScore = clamp(
    input.walletCategoryWinRate !== undefined
      ? input.walletCategoryWinRate * 130 - 15
      : 50
  );
  // v45 whale-liquidity guard (execution-leak Step 2, 2026-09-03): wallets
  // trading large size in their home category are often the liquidity, not the
  // edge — esports pros score 78–82 via category-fit but their trades don't
  // move markets (C-200 regular-funnel avg wallet trade $608 vs +EV lane $40).
  // Cap the category-fit component when the copied trade size is large.
  // whaleSizeUsd = 0 disables. The cap applies to the category-fit term only,
  // so a genuinely strong wallet still scores on its other components.
  const catFit =
    input.tradeSize !== undefined &&
    input.tradeSize > 0 &&
    rules.whaleSizeUsd > 0 &&
    input.tradeSize > rules.whaleSizeUsd
      ? Math.min(categoryFitScore, rules.whaleCategoryFitCap)
      : categoryFitScore;
  // Directional (2026-10-26). This term carries weight 0.2 in copyScore, so the old
  // absolute form zeroed it for ANY drift >=0.005 and a cheaper entry then failed
  // minCopyScore on the strength of being cheap. Measured: fixing the skip alone
  // recovers only $1,375 of the $4,819 available because the score still vetoes;
  // fixing this term recovers +$3,443 more (ex-top-10 +$2,816 over 1,206 legs).
  // A favourable move scores as PERFECT timing; only adverse drift decays the score.
  const entryTimingScore = clamp(
    driftSigned <= 0 ? 100 : 100 - (driftSigned / Math.max(rules.maxPriceDrift, 0.001)) * 80
  );
  const spreadScore = clamp(100 - (spread / Math.max(rules.maxSpread, 0.001)) * 70);
  const liquidityScore = clamp((liquidity / (rules.minLiquidity * 5)) * 100);
  // Thesis clarity: prices near 0.5 = genuinely uncertain market where a
  // sharp wallet's opinion carries information; extreme prices = little edge left.
  const p = input.currentPrice;
  const thesisScore = clamp(100 - Math.abs(p - 0.5) * 160);

  let copyScore = clamp(
    walletQualityScore * 0.3 +
      catFit * 0.15 +
      entryTimingScore * 0.2 +
      spreadScore * 0.1 +
      liquidityScore * 0.15 +
      thesisScore * 0.1
  );

  // v37: confidence computed here (before the hard-skip gate) so the
  // minConfidence gate can use it. Lane-eligible signals are exempt: the
  // short-TTR lane has its own score bar and fixed size, and is the proven
  // +EV channel.
  const confidence = Math.round(((copyScore - rules.watchlistScore) / (100 - rules.watchlistScore)) * 100) / 100;
  // v48 (2026-09-04 daily report, approved): band-aware admission — the
  // <longshotMaxPrice band (z=+3.81, the only +PnL band: +$94.59 on 64
  // trades) is structurally anti-selected by win-rate-derived bars (low win
  // rate is why it's priced at ~12¢): the global 80/0.7 floors admitted 3 of
  // 64 of its historical signals. Relax score/confidence floors for that band
  // only — spread/liquidity/drift and the v47 ≤0.80 cap stay global.
  const inLongshotBand = p < rules.longshotMaxPrice;
  const effMinConfidence =
    inLongshotBand && rules.longshotMinConfidence > 0 ? rules.longshotMinConfidence : rules.minConfidence;
  if (confidence < effMinConfidence && !laneEligible)
    hardSkips.push(`confidence ${confidence.toFixed(2)} < min ${effMinConfidence}${inLongshotBand ? " (long-shot floor)" : ""}`);

  const breakdown = {
    walletQualityScore,
    categoryFitScore: catFit,
    entryTimingScore,
    spreadScore,
    liquidityScore,
    thesisScore,
  };

  // Phase 7: Predictive Features (Swarm, Whale Wake, Trend) — applied before
  // the hard-skip gate so lane rescues and stored copy scores use the final,
  // adjusted score.
  if (input.swarmCount && input.swarmCount >= 3) {
    copyScore += 25; // Massive boost for cluster signals
    // rec-7b517287d149 (approved 2026-12-22): the count is DISTINCT wallets (score-trades.ts
    // counts distinct walletAddress), so the reason names that basis.
    reasons.push(`Swarm Detected: ${input.swarmCount} distinct wallets taking this side in the last hour`);
  }
  if (input.tradeSize && input.tradeSize > 10000) {
    reasons.push("Whale-Wake Front-Run: Deploying Maker limit order slightly ahead of flow");
  }
  // Directional (2026-10-26): only a move AGAINST us reads as momentum-chasing. A
  // cheaper entry is the same thesis at a better price, not a trend signal.
  if (ttr !== undefined && ttr > 168 && adverseDrift > 0.02) {
    reasons.push("Trend Following: Early macro signal gaining momentum");
  } else if (ttr !== undefined && ttr < 48 && input.currentPrice > 0.80) {
    risks.push("Mean Reversion Risk: High risk of late correction on expensive outcome");
    copyScore -= 10;
  }

  // Phase 8: Regulatory/Political Sentiment (C-200 research bot).
  // v39 (Phase A2): the calibrated evidence path replaces the fixed ±boost
  // when sentimentEvidenceEnabled. sentimentDelta is the trade-direction-signed
  // edge in probability points (posterior − market); scale converts it to
  // copyScore points. Sub-noise deltas (<0.005) are ignored. The legacy fixed
  // boost stays for the disabled path — revertible by one rule change.
  let regulatoryBoosted = false;
  if (rules.sentimentEvidenceEnabled === 1 && input.sentimentDelta !== undefined) {
    if (Math.abs(input.sentimentDelta) >= 0.005) {
      copyScore += input.sentimentDelta * rules.sentimentScale;
      // Only POSITIVE adjustments count as "boosted" for the v34 clamp — a
      // penalty that lands ≥ highScoreCapMin keeps its full (reduced) score.
      if (input.sentimentDelta > 0) regulatoryBoosted = true;
      reasons.push(
        `Sentiment evidence edge ${input.sentimentDelta >= 0 ? "+" : ""}${(input.sentimentDelta * 100).toFixed(1)}pp (calibrated)`
      );
    }
  } else if (input.regulatoryAgreement !== undefined) {
    if (input.regulatoryAgreement >= 0.7) {
      copyScore += 25;
      regulatoryBoosted = true;
      reasons.push("Regulatory sentiment aligns strongly");
    } else if (input.regulatoryAgreement >= 0.3) {
      copyScore += 10;
      regulatoryBoosted = true;
      reasons.push("Regulatory sentiment aligns");
    } else if (input.regulatoryAgreement <= -0.3) {
      copyScore -= 20;
      risks.push("Regulatory sentiment opposes");
    }
  }

  // Round once here so the late-entry filter, band sizing, and the stored
  // copyScore all agree on the same value. Without this, a raw 79.27 scores
  // "79.3" but falls through the 70–79 sweet-spot band (raw > 79) to the base
  // curve — a sizing hole at the top of the +EV band.
  copyScore = Math.round(copyScore * 10) / 10;

  // Lane rescue: the ONLY hard gates the lane may relax are price drift and
  // time-to-resolution (both replaced by the lane's own windows). Wallet,
  // spread, liquidity, price-band and OBI gates stay hard.
  const laneRescuesGateFailures =
    laneEligible &&
    hardSkips.length > 0 &&
    hardSkips.every((s) => s.includes("drift") || s.includes("resolves in")) &&
    copyScore >= rules.shortTtrMinCopyScore;

  if (hardSkips.length > 0 && !laneRescuesGateFailures) {
    return {
      decision: "skip",
      copyScore: Math.round(copyScore * 10) / 10,
      confidence: 0,
      rawConfidence: confidence,
      adjustedCopyScore: copyScore,
      simulatedPositionSize: null,
      reasons: [],
      risks: hardSkips,
      breakdown,
    };
  }

  if (walletQualityScore >= 70) reasons.push("High-quality wallet");
  if (entryTimingScore >= 70) reasons.push("Entry still close to wallet's price");
  if (liquidityScore >= 60) reasons.push("Liquid market — realistic to copy");
  if (categoryFitScore >= 65) reasons.push("Wallet is strong in this category");

  if (thesisScore < 30) risks.push("Price already near certainty — limited upside");
  if (spreadScore < 40) risks.push("Spread eats into edge");
  if (ttr !== undefined && ttr > 24 * 30) risks.push("Very long time to resolution — capital parked");

  // v29: late entries can't masquerade as high confidence — scores in the
  // capped band with drift beyond the strict ceiling are rejected. Lane-
  // eligible signals are exempt: the short-TTR lane has its own drift window.
  // Directional (2026-10-26). This ceiling is the SECOND gate the favourable cohort hit:
  // even with the skip fixed, a cheap entry with a high score was still rejected here as
  // a "late entry". Only adverse drift can make an entry late.
  if (copyScore >= rules.highScoreCapMin && adverseDrift > rules.highScoreMaxDrift && !laneEligible) {
    return {
      decision: "skip",
      copyScore: Math.round(copyScore * 10) / 10,
      confidence: 0,
      rawConfidence: confidence,
      adjustedCopyScore: copyScore,
      simulatedPositionSize: null,
      reasons: [],
      risks: [
        `score ${copyScore.toFixed(0)} ≥ ${rules.highScoreCapMin} but drift ${adverseDrift.toFixed(3)} against us > ${rules.highScoreMaxDrift} — late entry`,
      ],
      breakdown,
    };
  }

  // v34: never let a positive regulatory adjustment manufacture a copy in the
  // ≥ highScoreCapMin band (historically the worst bucket; boosted trades were
  // running unvalidated). The late-entry filter above already ran on the
  // PRE-clamp score, so a boosted late entry is still rejected; the clamp then
  // lands boosted signals in the 70–79 sweet spot for sizing. Negative
  // adjustments (penalties) are never clamped upward — they keep their full
  // reduced score.
  if (regulatoryBoosted && copyScore > rules.regulatoryScoreCap) {
    copyScore = rules.regulatoryScoreCap;
  }

  const effMinCopyScore =
    inLongshotBand && rules.longshotMinCopyScore > 0 ? rules.longshotMinCopyScore : rules.minCopyScore;
  if (inLongshotBand && copyScore >= effMinCopyScore && copyScore < rules.minCopyScore) {
    reasons.push(
      `Long-shot band (<$${(rules.longshotMaxPrice * 100).toFixed(0)}¢): admitted on relaxed floor ${effMinCopyScore} (score ${copyScore.toFixed(0)} vs global ${rules.minCopyScore})`
    );
  }
  if (copyScore >= effMinCopyScore) {
    // Band sizing: 70–79 sweet spot and ≥80 (best bucket per 2026-08-29 30d
    // data) both take the top allocation; 55–69 keeps the base curve.
    // Clamped $.25–$20.
    // v65 (approved 2026-10-21, profit-recs #3): wallet quality is an ADMISSION
    // signal, not a SIZE signal. Per-wallet ROI carries no forward information
    // (Spearman -0.018, p=0.942; H1-worst third earned +130% vs +31.8% for the
    // H1-best), so a 0.30-weight wallet term moving the size bucket sizes on
    // noise. `walletQualityInSize !== 0` keeps the legacy behaviour; 0 removes
    // the wallet contribution from the SIZE score and renormalises the other
    // 0.70 back to a 0-100 scale, while `copyScore` (admission, floors, the
    // long-shot relaxation) still includes it. Other additive adjustments
    // (cluster +25, regulatory cap) survive because they are carried in
    // copyScore and only the wallet term is subtracted.
    // Measured on 9,043 historical STANDARD legs re-computed under v64 rules:
    // notional $137,895.70 -> $130,697.91 (-5.2%), mean clip $15.25 -> $14.45,
    // 1,738 legs down / 632 up / 6,673 unchanged.
    const sizeScore =
      rules.walletQualityInSize === 0
        ? clamp((copyScore - walletQualityScore * 0.3) / 0.7)
        : copyScore;
    const sizeConfidence =
      rules.walletQualityInSize === 0
        ? Math.max(0, Math.min(1, (sizeScore - rules.watchlistScore) / (100 - rules.watchlistScore)))
        : confidence;
    let size: number;
    if (sizeScore >= rules.highScoreCapMin) {
      size = rules.highScoreCapUsd;
    } else if (sizeScore >= rules.sweetSpotMinScore && sizeScore < rules.highScoreCapMin) {
      // Sweet spot is everything below the cap band (rounded scores 70–79.9);
      // `<= sweetSpotMaxScore` would leave 79.1–79.9 in a dead zone that
      // falls through to the base curve.
      size = rules.sweetSpotSizeUsd;
    } else {
      size = rules.baseSizeUsd + Math.max(0, sizeConfidence - 0.5) * rules.confidenceSizeBonus;
    }
    // v37: entry-band sizing (2026-08-30 report) — the 0.2–0.6 entry band is
    // the all-time drain (−$227 on 71% of volume): halve size there. Entries
    // below longshotMaxPrice (the only +EV bucket per the bucket data:
    // <0.20 +$185.75) carry more size.
    // v41 (2026-08-31, approved): band sizing moved to the C-200 size mapping
    // (paper.ts mapBankroll200Size) — these factors are neutralized at 1.0
    // (RuleSet v39) so the bands apply exactly once.
    if (input.currentPrice >= rules.deadZoneMinPrice && input.currentPrice <= rules.deadZoneMaxPrice) {
      size *= rules.deadZoneSizeFactor;
    } else if (input.currentPrice < rules.longshotMaxPrice) {
      size *= rules.longshotSizeFactor;
    }
    const clamped = clampPaperSize(size);
    return {
      decision: "paper_copy",
      copyScore: Math.round(copyScore * 10) / 10,
      confidence: Math.max(0, Math.min(1, confidence)),
      rawConfidence: confidence,
      adjustedCopyScore: copyScore,
      simulatedPositionSize: Math.round(clamped * 100) / 100,
      reasons: reasons.length ? reasons : ["Score cleared paper_copy threshold"],
      risks,
      breakdown,
    };
  }

  // Short-TTR lane copy: fixed size, zero confidence (routing stays on
  // Polymarket), flagged with lane="short_ttr" so the executor can scope it
  // to the compounding bot. Relaxed gates are surfaced in risks for review.
  if (laneEligible && copyScore >= rules.shortTtrMinCopyScore) {
    return {
      decision: "paper_copy",
      lane: "short_ttr",
      copyScore: Math.round(copyScore * 10) / 10,
      confidence: 0,
      rawConfidence: confidence,
      adjustedCopyScore: copyScore,
      simulatedPositionSize: Math.round(clampPaperSize(rules.shortTtrSizeUsd) * 100) / 100,
      reasons: [...reasons, `Short-TTR lane: resolves in ${ttr !== undefined ? ttr.toFixed(1) : "?"}h — daily PnL channel`],
      risks: [...risks, ...hardSkips, "short-ttr lane (relaxed drift & score bar)"],
      breakdown,
    };
  }

  if (copyScore >= rules.watchlistScore) {
    return {
      decision: "watchlist",
      copyScore: Math.round(copyScore * 10) / 10,
      confidence: Math.max(0, Math.min(1, confidence)),
      rawConfidence: confidence,
      adjustedCopyScore: copyScore,
      simulatedPositionSize: null,
      reasons: reasons.length ? reasons : ["Interesting but below copy threshold"],
      risks: risks.length ? risks : ["Not clean enough to copy"],
      breakdown,
    };
  }
  return {
    decision: "skip",
    copyScore: Math.round(copyScore * 10) / 10,
    confidence: 0,
    rawConfidence: confidence,
    adjustedCopyScore: copyScore,
    simulatedPositionSize: null,
    reasons: [],
    risks: risks.length ? risks : ["Weak overall setup"],
    breakdown,
  };
}

export function marketStateToScoreInput(
  m: MarketState,
  walletEntryPrice: number,
  walletGlobalScore: number,
  walletCategoryWinRate?: number
): TradeScoreInput {
  return {
    walletGlobalScore,
    walletCategoryWinRate,
    walletEntryPrice,
    currentPrice: m.yesPrice ?? walletEntryPrice,
    spread: m.spread,
    liquidity: m.liquidity,
    timeToResolutionHours: m.timeToResolutionHours,
  };
}
