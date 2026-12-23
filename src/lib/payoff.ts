/**
 * The payoff companions — win rate, average win, average loss and ROI on ONE population.
 *
 * Card `winrate-payoff-companion-reporting` (2026-11-03). WHY: on 2026-10-27 a win-rate drop was
 * read as a profitability collapse. It was neither. Win rate fell 71.7% (Jul) -> 41.2% (Oct) while
 * ROI rose to the best month on record, because average win went $6.67 -> $23.30 against average
 * loss -$9.05 -> -$12.80. A win rate printed alone cannot separate that from a collapse, in either
 * direction — so every block that prints one prints these three beside it, from the SAME rows.
 *
 * Single source of truth: `src/lib/report.ts` (EOD), `src/lib/rule-updater.ts` (rule-change
 * evidence), `src/app/page.tsx` (dashboard home) and `scripts/research-collect.py` (fact sheet)
 * all call THIS function or its Python twin, so the four surfaces cannot drift apart.
 *
 * Pure: no DB, no clock of its own. The caller supplies the rows and (optionally) the date format,
 * because the EOD report prints local-calendar dates while the other surfaces print UTC.
 */
export type Payoff = {
  n: number;
  wins: number;
  winRate: number;
  avgWin: number;
  avgLoss: number;
  roi: number;
  cost: number;
  since: Date | null;
};

/** One settled leg: realized PnL, the stake it was staked at, and when it settled. */
export type PayoffRow = { pnl: number | null; stake: number | null; at: Date | null };

/**
 * Win rate and companions from the same rows, at the same level (the leg), on the same clock
 * (the caller's settlement clock). A zero-PnL leg counts as a NON-win, exactly as the win rate
 * does — if the two denominators disagreed, avg loss would silently drop the flat legs.
 */
export function payoffSummary(rows: PayoffRow[]): Payoff {
  const pnlOf = (r: PayoffRow) => r.pnl ?? 0;
  const wins = rows.filter((r) => pnlOf(r) > 0);
  const nonWins = rows.filter((r) => pnlOf(r) <= 0);
  const total = rows.reduce((a, r) => a + pnlOf(r), 0);
  // `stake` null/absent is NOT zero-cost: `cost` stays 0 and ROI is reported as n/a, never 0%.
  const cost = rows.reduce((a, r) => a + (r.stake ?? 0), 0);
  let since: Date | null = null;
  for (const r of rows) {
    if (r.at && (!since || r.at < since)) since = r.at;
  }
  return {
    n: rows.length,
    wins: wins.length,
    winRate: rows.length ? wins.length / rows.length : 0,
    avgWin: wins.length ? wins.reduce((a, r) => a + pnlOf(r), 0) / wins.length : 0,
    avgLoss: nonWins.length ? nonWins.reduce((a, r) => a + pnlOf(r), 0) / nonWins.length : 0,
    roi: cost ? (100 * total) / cost : 0,
    cost,
    since,
  };
}

/**
 * Break-even companions — win rate against the price actually paid (Lane B ask rec-fec1bfe73fd5,
 * approved 2026-12-22). WHY: a raw win rate is a MIX statistic. C-200's booked-basis win rate fell
 * 56.1% (Aug) -> 41.5% (Dec) while its outcome excess stayed inside +/-3pp, because the mean entry
 * price fell 0.527 -> 0.427 and the band mix moved (legs below 0.40: 24% -> 64%). A rate printed
 * without its price is therefore unreadable in both directions: it falls when the book simply buys
 * cheaper claims, and it says nothing about edge.
 *
 * `excessPp` is win rate minus mean entry price, in percentage points, per band and overall — the
 * price the band was priced at, not a fee-adjusted return. `mixAdjustedWinRate` is the mean of the
 * per-band win rates over the bands that HAVE legs (each present band weighted equally), a comparator
 * across days that does not move when the mix does. Pure: no DB, no clock.
 *
 * 2026-12-23 (self-audit, Lane B): the identity "break-even win rate = the price paid" holds only
 * where the payoff is 0/1 — a leg held to settlement. The first version of this line ran on
 * closed|resolved together, and 7,369 of STANDARD's 10,289 finished legs (and 1,563 of C-200's
 * 2,564) are EARLY EXITS (status='closed'), where a win is a profitable sale, not a settlement.
 * MEASURED on live data before the fix: C-200 closed legs win 38.7% at a 46.6% mean price (excess
 * -7.9pp) and still book +$1,569.53 (+9.15% ROI); STANDARD closed 0.60-1.00 wins 79.2% vs 85.4% px
 * (-6.2pp) and books -$429.93. So the printed excess tracked the exit mix, not edge: the line read
 * STANDARD +2.0pp (n=10,289) and C-200 -0.3pp (n=2,564) where the settled-at-expiry population
 * reads STANDARD +11.0pp (n=2,920) and C-200 +8.5pp (n=1,001). The caller now passes resolved legs
 * only and the count of early exits it left out, which the line prints.
 */
export type PriceExcessRow = { pnl: number | null; entryPrice: number | null };

const EXCESS_BANDS: Array<{ label: string; lo: number; hi: number }> = [
  { label: "0.00-0.20", lo: 0, hi: 0.2 },
  { label: "0.20-0.40", lo: 0.2, hi: 0.4 },
  { label: "0.40-0.60", lo: 0.4, hi: 0.6 },
  { label: "0.60-1.00", lo: 0.6, hi: 1.01 },
];

export type PriceExcessBand = { label: string; n: number; winRate: number; meanPrice: number; excessPp: number };
export type PriceExcess = {
  overall: { n: number; winRate: number; meanPrice: number; excessPp: number } | null;
  bands: PriceExcessBand[];
  mixAdjustedWinRate: number | null;
};

export function priceExcess(rows: PriceExcessRow[]): PriceExcess {
  const clean = rows.filter((r) => r.entryPrice != null && Number.isFinite(r.entryPrice));
  const agg = (rs: PriceExcessRow[]) => {
    const n = rs.length;
    if (!n) return null;
    const wins = rs.filter((r) => (r.pnl ?? 0) > 0).length;
    const meanPrice = rs.reduce((a, r) => a + (r.entryPrice as number), 0) / n;
    const winRate = wins / n;
    return { n, winRate, meanPrice, excessPp: 100 * (winRate - meanPrice) };
  };
  const bands: PriceExcessBand[] = EXCESS_BANDS.map((b) => {
    const a = agg(clean.filter((r) => (r.entryPrice as number) >= b.lo && (r.entryPrice as number) < b.hi));
    return { label: b.label, ...(a ?? { n: 0, winRate: NaN, meanPrice: NaN, excessPp: NaN }) };
  });
  const present = bands.filter((b) => b.n > 0);
  return {
    overall: agg(clean),
    bands,
    mixAdjustedWinRate: present.length ? present.reduce((a, b) => a + b.winRate, 0) / present.length : null,
  };
}

/**
 * One line, printed beside the win rate so the rate cannot be read without its price.
 *
 * `rows` MUST be hold-to-settlement legs only (status='resolved') — see the 2026-12-23 note above.
 * `excludedEarlyExits` is the count of status='closed' legs the caller left out; it is printed so
 * the reader sees the population the break-even claim is made on.
 */
export function priceExcessLine(rows: PriceExcessRow[], label = "Break-even check", excludedEarlyExits = 0): string {
  const { overall, bands, mixAdjustedWinRate } = priceExcess(rows);
  if (!overall) return `• ${label}: no settled leg carries an entry price to compare against`;
  const sign = (v: number) => `${v >= 0 ? "+" : ""}${v.toFixed(1)}pp`;
  const parts = bands
    .filter((b) => b.n > 0)
    .map((b) => `${b.label}: ${(b.winRate * 100).toFixed(1)}% vs px ${(b.meanPrice * 100).toFixed(1)}% = ${sign(b.excessPp)} (n=${b.n})`);
  const mixTxt = mixAdjustedWinRate == null ? "n/a" : `${(mixAdjustedWinRate * 100).toFixed(1)}%`;
  const excl = excludedEarlyExits > 0
    ? `; ${excludedEarlyExits.toLocaleString("en-US")} early-exit leg(s) EXCLUDED — a sale's win is not a 0/1 settlement, so win rate minus price is not a break-even there`
    : "";
  return `• ${label} (win rate vs price paid, HOLD-TO-SETTLEMENT legs only${excl}): ${(overall.winRate * 100).toFixed(1)}% vs mean entry price ` +
    `${(overall.meanPrice * 100).toFixed(1)}% = excess ${sign(overall.excessPp)} (n=${overall.n}); equal-weight band mix would read ${mixTxt} | ${parts.join(" · ")}`;
}

const signed = (n: number) => `${n >= 0 ? "+" : "-"}$${Math.abs(n).toFixed(2)}`;

/**
 * The companion fragment: clock + population + level, then average win, average loss and ROI.
 * Rendered on the SAME LINE as the win rate it accompanies, so no reader can lift the rate off
 * the line without the three numbers that make it readable.
 */
export function payoffCompanionText(p: Payoff, fmtDate: (d: Date) => string = isoDate): string {
  if (!p.n) return `no settled legs yet — win rate is undefined here, not 0%`;
  const since = p.since ? `, since ${fmtDate(p.since)}` : "";
  const roi = p.cost
    ? `ROI ${p.roi >= 0 ? "+" : ""}${p.roi.toFixed(1)}% on $${Math.round(p.cost).toLocaleString("en-US")} cost`
    : `ROI n/a (no stake recorded)`;
  return (
    `LIFETIME settled, level=leg, n=${p.n.toLocaleString("en-US")}${since} | ` +
    `avg win ${signed(p.avgWin)} / avg loss ${signed(p.avgLoss)} / ${roi}`
  );
}

export const isoDate = (d: Date) => d.toISOString().slice(0, 10);
