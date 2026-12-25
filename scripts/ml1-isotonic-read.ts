/**
 * ML-1 ISOTONIC-PRICE READ — the pre-registered replay on card `research-approved-reads-execution`
 * (asset approval YichengYang-Ethan/oracle3-prediction-market-agent, approved 2026-12-01T16:21Z).
 *
 * THE QUESTION (verbatim from drafts/oracle3-reaudit-20261113.md §5, fixed BEFORE this run):
 *   an isotonic map fitted on TRAIN legs (price -> pnl_net_entry>0) lowers TEST-leg Brier by
 *   >= 0.002 vs raw price on the frozen 2026-08-21 boundary — i.e. is part of any measured
 *   ML-1 "edge over price" recalibration rather than new information?
 *   DECISION RULE: if isotonic-price beats raw price by >= 0.002 Brier on the test legs, propose
 *   restating BAR in src/lib/ml1-read.ts as candidate-vs-price+isotonic and re-read the gate;
 *   ELSE record raw price as defended and close the question.
 *
 * WHAT THIS IS: read-only. Fits the isotonic map on each split's TRAIN rows only, scores it on the
 * same test rows the gate uses, and runs it through the same `readArms` harness (same clustered
 * bootstrap, same relative bar print) so nothing is re-derived by a forked copy. It reads:
 *   1. data/decision-dataset.csv — the ML-1 bar population, frozen time split (the decision rule's
 *      "test legs").
 *   2. training_data.csv — the re-pointed acted book the fit actually uses (new evidence, not the bar).
 *
 * WHAT IT IS NOT: no promotion, no BAR change, no rule/threshold/size touched. It writes
 * `data/ml1-isotonic-read.json` and prints the read. Nothing published by the gate changes;
 * `data/ml1-gate-read.json` is not opened.
 *
 * Usage:  npx tsx scripts/ml1-isotonic-read.ts [--iters 2000]
 */

import * as fs from "fs";
import { clusteredBootstrapDelta, brier, mean } from "../src/lib/metrics";
import {
  BAR,
  BOUNDARY,
  fmt,
  loadDecisionDataset,
  loadTrainingData,
  readArms,
  type CandidateSpec,
  type Leg,
} from "../src/lib/ml1-read";
import { fitIsotonic, predictIsotonic } from "../src/lib/isotonic";

/** The pre-registered threshold, copied from the audit's decision rule — not fitted here. */
const ISOTONIC_BAR = 0.002;

const isotonicCandidate: CandidateSpec = {
  name: "price_isotonic",
  fit: (train) => {
    const usable = train.filter((l) => Number.isFinite(l.price));
    if (usable.length === 0) return () => Number.NaN;
    const model = fitIsotonic(
      usable.map((l) => l.price),
      usable.map((l) => l.y)
    );
    return (l: Leg) => predictIsotonic(model, l.price);
  },
  probability: true,
  note:
    "isotonic PAVA fitted on THIS split's train rows only, price -> y; label basis EXIT (y = pnl_net_entry > 0); " +
    "linear interpolation between knots, flat outside the train range, clipped to [0,1]",
};

type ArmRow = { arm: string; n: number; auc: number | null; brier: number | null };

function armFrom(artifact: Record<string, unknown>, label: string, name: string): ArmRow {
  const block = artifact[label] as { arms?: ArmRow[] } | undefined;
  const row = block?.arms?.find((a) => a.arm === name);
  if (!row) throw new Error(`ml1-isotonic-read: arm ${name} missing under ${label}`);
  return row;
}

function main() {
  const i = process.argv.indexOf("--iters");
  const iters = i >= 0 ? Number(process.argv[i + 1]) : 2000;

  console.log("ML-1 ISOTONIC-PRICE READ (read-only; no BAR change, no promotion)");
  console.log("[basis EXIT: label y = pnl_net_entry > 0 (our leg made money at exit) — NOT the venue winner; population = the frozen ML-1 time split (train <= 2026-08-21, test after, purged on ticket-terminal stamp), level = one deduped leg, clock = decision_at; isotonic fitted on TRAIN rows only; Brier delta = raw-price Brier minus isotonic Brier, so POSITIVE means isotonic is better]");
  console.log(
    `  pre-registered rule: isotonic-price beats raw price by >= ${ISOTONIC_BAR} Brier on the frozen test legs [EXIT basis] -> ` +
      "propose restating BAR as candidate-vs-price+isotonic; else raw price is defended and the question closes"
  );
  console.log(`  boundary ${new Date(BOUNDARY).toISOString()} | bootstrap ${iters} iters, seed 20261011, clustered by market_id`);

  const artifact: Record<string, unknown> = {
    read: "ml1-isotonic-read",
    at: new Date().toISOString(),
    boundary: new Date(BOUNDARY).toISOString(),
    iters,
    preRegisteredBar: ISOTONIC_BAR,
    decisionRule:
      "if isotonic-price beats raw price by >= 0.002 Brier on the frozen ML-1 test legs, propose restating BAR in " +
      "src/lib/ml1-read.ts as candidate-vs-price+isotonic and re-read the gate; else record raw price as defended and close the question",
    gateBar: BAR,
    source: "drafts/oracle3-reaudit-20261113.md section 5",
  };

  const barLabel = "decision-dataset — the ML-1 bar population (frozen time split; the decision rule's test legs)";
  const tdLabel = "training_data.csv — the re-pointed acted book (new evidence, not the bar)";

  const dd = loadDecisionDataset();
  const ddSplit = readArms(dd, barLabel, iters, artifact, [isotonicCandidate], "time");

  const td = loadTrainingData() as unknown as Leg[];
  const tdSplit = readArms(td, tdLabel, iters, artifact, [isotonicCandidate], "time");

  /** Clustered delta on Brier (price - isotonic) so the point rule has an interval beside it. */
  const judge = (label: string, split: { train: Leg[]; test: Leg[] }) => {
    const priceRow = armFrom(artifact, label, "entry_price");
    const isoRow = armFrom(artifact, label, "price_isotonic");
    const priceBrier = priceRow.brier;
    const isoBrier = isoRow.brier;
    if (priceBrier === null || isoBrier === null) throw new Error(`ml1-isotonic-read: null Brier under ${label}`);
    const priceAuc = priceRow.auc ?? Number.NaN;
    const isoAuc = isoRow.auc ?? Number.NaN;
    const scorer = isotonicCandidate.fit(split.train);
    const ci = clusteredBootstrapDelta(
      [...split.test],
      (l) => l.market,
      (s) => brier(s.map((l) => l.price), s.map((l) => l.y)),
      (s) => brier(s.map(scorer), s.map((l) => l.y)),
      { iters, seed: 20261011 }
    );
    const delta = priceBrier - isoBrier;
    const passes = delta >= ISOTONIC_BAR;
    const verdict = {
      population: label,
      testN: isoRow.n,
      testBaseRate: mean(split.test.map((l) => l.y)),
      priceBrier,
      isotonicBrier: isoBrier,
      priceAuc,
      isotonicAuc: isoAuc,
      brierDelta: delta,
      brierDeltaCi: [ci.low, ci.high],
      brierDeltaP: ci.pGreater,
      clearsPreRegisteredBar: passes,
    };
    console.log(`\n  VERDICT (${label.split(" — ")[0]}): test n=${isoRow.n}`);
    console.log(`    raw price   Brier ${fmt(priceBrier)} AUC ${fmt(priceAuc)} [EXIT basis]`);
    console.log(`    isotonic    Brier ${fmt(isoBrier)} AUC ${fmt(isoAuc)} [EXIT basis]`);
    console.log(`    delta (price - isotonic) Brier ${fmt(delta)} CI [${fmt(ci.low)}, ${fmt(ci.high)}] P(>0) ${fmt(ci.pGreater, 3)} vs pre-registered bar ${ISOTONIC_BAR} [EXIT basis]: ${passes ? "PASS" : "FAIL"}`);
    return verdict;
  };

  const verdicts: Record<string, unknown> = {};
  verdicts[barLabel] = judge(barLabel, ddSplit);
  verdicts[tdLabel] = judge(tdLabel, tdSplit);

  const clears = (verdicts[barLabel] as { clearsPreRegisteredBar: boolean }).clearsPreRegisteredBar;
  artifact["verdicts"] = verdicts;
  artifact["verdict"] = clears
    ? "PASS — isotonic-price clears the pre-registered 0.002 Brier bar on the frozen test legs: propose the BAR restatement (Lane A) and re-read the gate"
    : "FAIL — raw price is defended: the isotonic recalibration does not beat raw price by 0.002 Brier on the frozen test legs; close the question";
  console.log(`\nisotonic read (bar population): ${String(artifact["verdict"])}`);

  fs.writeFileSync("data/ml1-isotonic-read.json", JSON.stringify(artifact, null, 2) + "\n");
  console.log(`wrote data/ml1-isotonic-read.json`);
  console.log("reproduce: npx tsx scripts/ml1-isotonic-read.ts");
}

main();
