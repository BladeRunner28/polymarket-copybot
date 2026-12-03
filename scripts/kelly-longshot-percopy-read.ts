/**
 * kelly-longshot-percopy-read — READ-ONLY: does the <0.20 per-copy edge that carried the Kelly
 * window survive at the live $100 cap? This is reading (2) of roadmap card
 * `kelly-oct15-lambda-refit-capture`; reading (1) — has λ̂(<0.20) risen toward zero — is printed
 * here as the refit series, so both readings come off one artifact.
 *
 * BASIS (printed in the artifact, never implied):
 *   population = settled main-lane C-200 copies (botId BANKROLL_200, isDemo=0, journal
 *                ruleSetVersion >= 49, reasonsJson not 'Short-TTR lane', entryPrice < 0.20)
 *   level      = one copy; clock = the copy's open time, split at the Kelly window close
 *                2026-10-08T23:59Z (settled-basis PnL is what is summed)
 *   PnL basis  = BOOKED realizedPnl — the basis every published C-200 figure and the card's own
 *                $68.21 reference use. The fillStatus decomposition is printed BESIDE it because a
 *                booked copy can carry PnL while the resolver stamped it unfilled, so the booked
 *                read is the COMPARABLE one, not the true one.
 *
 * Writes no DB row, no RuleSet, no published figure. Any sizer/λ̂/cap response to this read is
 * Lane A: propose, do not apply.
 *
 * Usage: npx tsx scripts/kelly-longshot-percopy-read.ts [--json] [--md drafts/x.md]
 */
import { execFileSync } from "child_process";
import fs from "fs";
import path from "path";
import { prisma } from "../src/lib/db";
import {
  EX_TOP,
  MIN_LEGS,
  bandOf,
  eraOf,
  lambdaMoves,
  longshotSurvivalVerdict,
  pct,
  summarise,
  usd,
  type BandLambda,
  type Leg,
} from "../src/lib/kelly-longshot-percopy";

const ROOT = path.join(__dirname, "..");
const args = process.argv.slice(2);
const asJson = args.includes("--json");
const mdIdx = args.indexOf("--md");
const mdPath = mdIdx >= 0 ? args[mdIdx + 1] : null;

interface LegRow extends Leg {
  price: number;
  fillStatus: string | null;
  notional: number;
}

async function loadLegs(): Promise<LegRow[]> {
  const djs = await prisma.decisionJournal.findMany({
    where: {
      ruleSetVersion: { gte: 49 },
      paperTrades: { some: { botId: "BANKROLL_200", isDemo: false, status: { in: ["closed", "resolved"] } } },
    },
    include: {
      paperTrades: { where: { botId: "BANKROLL_200", isDemo: false, status: { in: ["closed", "resolved"] } } },
    },
  });
  const out: LegRow[] = [];
  for (const dj of djs) {
    if ((dj.reasonsJson ?? "").includes("Short-TTR lane")) continue;
    for (const t of dj.paperTrades) {
      out.push({
        pnl: t.realizedPnl ?? 0,
        openedAtMs: t.openedAt.getTime(),
        market: t.marketId,
        wallet: t.walletAddress,
        price: t.entryPrice,
        fillStatus: t.fillStatus ?? null,
        notional: t.simulatedPositionSize,
      });
    }
  }
  return out;
}

interface Refit {
  sha: string;
  at: string;
  calibratedAt: string | null;
  bands: BandLambda[];
}

/** Every commit that touched the stored λ̂ table, oldest first (a refit only commits when it fires). */
function lambdaHistory(): Refit[] {
  let log: string;
  try {
    log = execFileSync("git", ["log", "--format=%H\t%cI", "--", "data/premium-calibration.json"], {
      cwd: ROOT,
      encoding: "utf8",
    });
  } catch {
    return [];
  }
  const refits: Refit[] = [];
  for (const line of log.split("\n")) {
    const [sha, at] = line.split("\t");
    if (!sha) continue;
    try {
      const raw = execFileSync("git", ["show", `${sha}:data/premium-calibration.json`], { cwd: ROOT, encoding: "utf8" });
      const j = JSON.parse(raw) as { calibratedAt?: string; bands?: BandLambda[] };
      if (!Array.isArray(j.bands) || j.bands.length === 0) continue;
      refits.push({ sha: sha.slice(0, 8), at, calibratedAt: j.calibratedAt ?? null, bands: j.bands });
    } catch {
      // Commit predates the file, or the blob cannot be read: skip, never guess.
    }
  }
  refits.reverse();
  // One row per refit: consecutive commits can carry the same field.
  return refits.filter((r, i) => i === 0 || r.calibratedAt !== refits[i - 1].calibratedAt);
}

function fillSplit(rows: LegRow[]): string {
  const groups = new Map<string, LegRow[]>();
  for (const l of rows) {
    const k = l.fillStatus ?? "(null)";
    groups.set(k, [...(groups.get(k) ?? []), l]);
  }
  if (groups.size === 0) return "no copies";
  return [...groups.entries()]
    .sort((a, b) => b[1].length - a[1].length)
    .map(([k, v]) => {
      const sum = v.reduce((a, l) => a + l.pnl, 0);
      return `${k} n=${v.length} ${usd(sum)} (${usd(sum / v.length)}/copy)`;
    })
    .join(" | ");
}

function render(legs: LegRow[], refits: Refit[]): { text: string; payload: unknown } {
  const windowLegs = legs.filter((l) => eraOf(l.openedAtMs) === "WINDOW");
  const postLegs = legs.filter((l) => eraOf(l.openedAtMs) === "POST");
  const wLs = windowLegs.filter((l) => l.price < 0.2);
  const pLs = postLegs.filter((l) => l.price < 0.2);
  const wStats = summarise(wLs);
  const pStats = summarise(pLs);
  const verdict = longshotSurvivalVerdict(wStats.mean, wStats.n, pStats);

  // Every band, for context: the decay claim is about <0.20, and the other bands must not move with it.
  const bandCtx = ["<0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", ">=0.80"].map((b) => {
    const w = summarise(windowLegs.filter((l) => bandOf(l.price) === b));
    const p = summarise(postLegs.filter((l) => bandOf(l.price) === b));
    return { band: b, window: w, post: p };
  });

  const lines: string[] = [];
  lines.push("# Kelly long-shot per-copy read — is the <0.20 edge still there at cap $100?");
  lines.push("");
  lines.push("READ-ONLY. basis: population = settled main-lane C-200 copies (journal v>=49, not");
  lines.push("'Short-TTR lane', entryPrice < 0.20); level = one copy; clock = open time, split at");
  lines.push("2026-10-08T23:59Z (official Kelly window close); PnL = BOOKED realizedPnl.");
  lines.push("");
  lines.push(`copies loaded: window ${windowLegs.length}, post ${postLegs.length} (settled, all bands)`);
  lines.push(`<0.20 band: window n=${wStats.n}, post n=${pStats.n} (bar for any verdict: ${MIN_LEGS} post copies)`);
  lines.push("");
  lines.push("| era | n | booked PnL | per copy | median |");
  lines.push("| --- | --- | --- | --- | --- |");
  lines.push(`| WINDOW (<0.20) | ${wStats.n} | ${usd(wStats.sum)} | ${usd(wStats.mean)} | ${usd(wStats.median)} |`);
  lines.push(`| POST (<0.20) | ${pStats.n} | ${usd(pStats.sum)} | ${usd(pStats.mean)} | ${usd(pStats.median)} |`);
  lines.push("");
  lines.push("ALL BANDS, same basis (context — only <0.20 is the card's watch item):");
  for (const c of bandCtx) {
    if (c.window.n === 0 && c.post.n === 0) continue;
    lines.push(
      `  ${c.band}: window n=${c.window.n} ${usd(c.window.mean)}/copy ${usd(c.window.sum)} | post n=${c.post.n} ${usd(c.post.mean)}/copy ${usd(c.post.sum)}`,
    );
  }
  lines.push("");
  lines.push("CONCENTRATION (a big number is a reason to check, not to report):");
  for (const [era, s] of [["WINDOW", wStats], ["POST", pStats]] as const) {
    lines.push(
      `  ${era}: trimmed mean ${usd(s.trimmedMean)} (n=${s.trimmedN}) | ex-top-${EX_TOP} ${usd(s.exTopMean)} (n=${s.exTopN}) | ` +
        `positive ${pct(s.positiveShare)} | top-10 |pnl| share ${pct(s.top10AbsShare)} | biggest ${usd(s.biggest)} | ` +
        `top market ${pct(s.topMarketShare)} (${s.topMarket ?? "n/a"}) | top wallet ${pct(s.topWalletShare)}`,
    );
  }
  lines.push("");
  lines.push("FILL-STATUS DECOMPOSITION of the same <0.20 copies (booked PnL by resolver stamp):");
  lines.push(`  WINDOW: ${fillSplit(wLs)}`);
  lines.push(`  POST:   ${fillSplit(pLs)}`);
  lines.push("");
  lines.push("λ̂ REFIT SERIES (data/premium-calibration.json as committed; sign convention: a NEGATIVE λ̂");
  lines.push("RAISES the fair probability, so |λ̂| shrinking = a SMALLER long-shot edge and size factor):");
  if (refits.length === 0) lines.push("  UNDETERMINED — git history of the stored table is unreadable here");
  for (let i = 0; i < refits.length; i++) {
    const r = refits[i];
    const band0 = r.bands.find((b) => b.lo === 0);
    const prev = i > 0 ? refits[i - 1] : null;
    const move = prev ? (lambdaMoves(prev.bands, r.bands) ?? []).find((m) => m.band.startsWith("0.00")) : undefined;
    lines.push(
      `  ${r.calibratedAt ?? r.at} (${r.sha}) <0.20 λ̂ ${band0 ? band0.lambda.toFixed(4) : "n/a"} n=${band0 ? band0.n : "?"}` +
        (move
          ? ` | delta ${move.delta >= 0 ? "+" : ""}${move.delta.toFixed(4)} ${move.absShrank ? "toward zero" : "away from zero"}`
          : " | first stored table"),
    );
  }
  lines.push("");
  lines.push(`VERDICT (pre-registered, non-blind on sign — see src/lib/kelly-longshot-percopy.ts): ${verdict.verdict}`);
  lines.push(`  half-bar $${verdict.halfBar.toFixed(2)}/copy. ${verdict.reason}`);
  lines.push("");
  lines.push("WHAT THIS DOES NOT SAY: the booked read credits copies the resolver stamped 'unfilled', in");
  lines.push("both eras. Card fill-verdict-from-tape measured that stamp at 29.3% false-negative, so");
  lines.push("neither basis is authoritative and neither figure may be quoted as a fill-aware edge.");

  const payload = {
    basis: {
      population: "settled main-lane C-200 copies, entryPrice<0.20, journal v>=49",
      level: "copy",
      clock: "open time, split at 2026-10-08T23:59Z",
      pnl: "booked realizedPnl",
      readAt: new Date().toISOString(),
    },
    window: wStats,
    post: pStats,
    bandContext: bandCtx.map((c) => ({ band: c.band, window: { n: c.window.n, mean: c.window.mean, sum: c.window.sum }, post: { n: c.post.n, mean: c.post.mean, sum: c.post.sum } })),
    verdict,
    lambdaRefits: refits.map((r) => ({ sha: r.sha, calibratedAt: r.calibratedAt, bands: r.bands })),
  };
  return { text: lines.join("\n"), payload };
}

async function main() {
  const legs = await loadLegs();
  const refits = lambdaHistory();
  const { text, payload } = render(legs, refits);
  console.log(asJson ? JSON.stringify(payload, null, 2) : text);
  if (mdPath) {
    fs.writeFileSync(path.join(ROOT, mdPath), text + "\n");
    console.error(`[kelly-longshot] wrote ${mdPath}`);
  }
}

main()
  .catch((e) => {
    console.error(`[kelly-longshot] FAILED: ${e instanceof Error ? e.message : String(e)}`);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
