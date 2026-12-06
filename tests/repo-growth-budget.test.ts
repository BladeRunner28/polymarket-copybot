/**
 * repo-growth-budget — the measurement behind kalshi-tape-repo-size-policy.
 *
 * The numbers in these tests are synthetic on purpose; the LIVE figures (and their
 * population/clock/level) are printed by scripts/repo-growth-budget.ts on every run
 * and written to data/repo-growth-budget-read.json.
 */

import { describe, it, expect } from "vitest";
import {
  attributeByPath,
  packingRegime,
  selectWindow,
  WHOLE_BLOB_RATIO,
  budgetVerdict,
  churnBytes,
  classTotals,
  classifyTrackedPath,
  daysToCeiling,
  summariseGrowth,
  topContributors,
} from "../src/lib/repo-growth-budget";

const MB = 1048576;

describe("classifyTrackedPath", () => {
  it("separates the classes the growth report acts on", () => {
    expect(classifyTrackedPath("data/kalshi-macro-quotes.jsonl")).toBe("tape-kalshi");
    expect(classifyTrackedPath("data/kalshi-1c-queue/snaps-2026-10-30.jsonl.gz")).toBe("tape-kalshi");
    expect(classifyTrackedPath("data/jev-shadow.jsonl")).toBe("tape-shadow");
    expect(classifyTrackedPath("data/lowconf-shadow.jsonl")).toBe("tape-shadow");
    expect(classifyTrackedPath("data/wallet-sells.jsonl")).toBe("tape-other");
    expect(classifyTrackedPath("data/archive-analysis/asset-labels-2026_04.parquet")).toBe("dataset");
    expect(classifyTrackedPath("data/ml/decisions.csv")).toBe("dataset");
    expect(classifyTrackedPath("training_data.csv")).toBe("dataset");
    expect(classifyTrackedPath("data/l2/54182850929628351640608730901839648941414372369142005155365066950018033015874.jsonl")).toBe("orderbook");
    expect(classifyTrackedPath("data/cache/data-feed-scout/9b09fbb4a373bf30.body")).toBe("cache");
    expect(classifyTrackedPath("prisma/dev.db")).toBe("db");
    expect(classifyTrackedPath("src/lib/repo-growth-budget.ts")).toBe("code");
    expect(classifyTrackedPath("package.json")).toBe("code");
});

  it("does not call a parquet under data/ tape just because it lives in data/", () => {
    expect(classifyTrackedPath("data/foo.parquet")).toBe("dataset");
    expect(classifyTrackedPath("data/foo.jsonl")).toBe("tape-other");
  });
});

describe("classTotals", () => {
  it("groups files and bytes, and omits classes that are absent", () => {
    const out = classTotals([
      { path: "data/kalshi-tape/bars.jsonl", bytes: 10 },
      { path: "data/kalshi-macro-quotes.jsonl", bytes: 5 },
      { path: "src/a.ts", bytes: 1 },
    ]);
    expect(out["tape-kalshi"]).toEqual({ files: 2, bytes: 15 });
    expect(out["code"]).toEqual({ files: 1, bytes: 1 });
    expect(out["db"]).toBeUndefined();
  });
});

describe("summariseGrowth", () => {
  it("reports median, mean and the concentration checks on the live shape", () => {
    const s = summariseGrowth([34, 38, 45, 38, 44, 50, 65].map((v) => v * MB));
    expect(s.n).toBe(7);
    expect(s.median).toBe(44 * MB);
    expect(s.max).toBe(65 * MB);
    expect(s.p90).toBe(65 * MB);
    expect(s.mean).toBeCloseTo(((34 + 38 + 45 + 38 + 44 + 50 + 65) / 7) * MB, 0);
    // ex-top-1 must not collapse to zero: the growth is a class, not one day
    expect(s.exTop1Mean).toBeCloseTo(((34 + 38 + 45 + 38 + 44 + 50) / 6) * MB, 0);
  });

  it("keeps zero days in the population and counts them", () => {
    const s = summariseGrowth([0, 0, 40 * MB, 0]);
    expect(s.idleDays).toBe(3);
    expect(s.median).toBe(0);
    expect(s.max).toBe(40 * MB);
  });

  it("returns an empty summary for no data", () => {
    const s = summariseGrowth([]);
    expect(s).toEqual({ n: 0, idleDays: 0, mean: 0, median: 0, trimmedMean: 0, p90: 0, max: 0, exTop1Mean: 0 });
  });

  it("drops out-of-range values instead of letting them set the headline", () => {
    const s = summariseGrowth([10, -5, Number.NaN, 20]);
    expect(s.n).toBe(2);
    expect(s.median).toBe(15);
  });
});

describe("daysToCeiling", () => {
  it("projects forward, returns 0 when already past, null on no growth", () => {
    expect(daysToCeiling(1000, 100, 1500)).toBe(5);
    expect(daysToCeiling(1000, 100, 1000)).toBe(0);
    expect(daysToCeiling(2000, 100, 1000)).toBe(0);
    expect(daysToCeiling(1000, 0, 1500)).toBeNull();
    expect(daysToCeiling(1000, -5, 1500)).toBeNull();
  });
});

describe("churnBytes", () => {
  it("counts only the writes after a path first appearance in the day", () => {
    expect(
      churnBytes([
        { path: "data/a.jsonl", bytes: 100 },
        { path: "data/b.jsonl", bytes: 50 },
        { path: "data/a.jsonl", bytes: 100 },
      ]),
    ).toBe(100);
  });

  it("is zero when every path is written once, whatever the sizes", () => {
    expect(churnBytes([{ path: "a", bytes: 9 }, { path: "b", bytes: 900 }])).toBe(0);
    expect(churnBytes([])).toBe(0);
  });
});

describe("topContributors", () => {
  it("ranks by bytes and states each share of the population total", () => {
    const top = topContributors([
      { path: "data/a.jsonl", bytes: 60 },
      { path: "data/b.jsonl", bytes: 30 },
      { path: "data/a.jsonl", bytes: 10 },
      { path: "data/c.jsonl", bytes: 10 },
    ], 2);
    expect(top).toHaveLength(2);
    expect(top[0]).toEqual({ path: "data/a.jsonl", bytes: 70, share: 70 / 110 });
    expect(top[1].path).toBe("data/b.jsonl");
  });

  it("returns nothing for an empty window", () => {
    expect(topContributors([], 5)).toEqual([]);
  });
});

describe("attributeByPath", () => {
  it("ranks by DISK bytes, not raw — the order the rotation decision needs", () => {
    // A big raw tape that deltas cheaply must not outrank a smaller one the pack paid for.
    const rows = attributeByPath([
      { path: "data/jev-shadow.jsonl", raw: 83 * MB, disk: 5 * MB },
      { path: "data/kalshi-lip-programs.jsonl.gz", raw: 12 * MB, disk: 12 * MB },
      { path: "data/jev-shadow.jsonl", raw: 83 * MB, disk: 5 * MB },
    ]);
    expect(rows[0].path).toBe("data/kalshi-lip-programs.jsonl.gz");
    expect(rows[0].disk).toBe(12 * MB);
    expect(rows[1].path).toBe("data/jev-shadow.jsonl");
    expect(rows[1].raw).toBe(166 * MB);
    expect(rows[1].disk).toBe(10 * MB);
  });

  it("states a share of the DISK total and a share of the RAW total separately", () => {
    const rows = attributeByPath([
      { path: "a", raw: 90, disk: 10 },
      { path: "b", raw: 10, disk: 30 },
    ]);
    expect(rows[0]).toEqual({ path: "b", raw: 10, disk: 30, rawShare: 0.1, diskShare: 0.75 });
    expect(rows[1]).toEqual({ path: "a", raw: 90, disk: 10, rawShare: 0.9, diskShare: 0.25 });
  });

  it("returns nothing for an empty window and honours k", () => {
    expect(attributeByPath([], 5)).toEqual([]);
    expect(attributeByPath([
      { path: "a", raw: 1, disk: 3 },
      { path: "b", raw: 1, disk: 2 },
      { path: "c", raw: 1, disk: 1 },
    ], 2).map((r) => r.path)).toEqual(["a", "b"]);
  });
});

describe("budgetVerdict", () => {
  const GB2 = 2048 * MB;

  it("alarms when the median day crosses the ceiling inside the alarm window", () => {
    const v = budgetVerdict({
      currentGitBytes: 1344 * MB,
      daily: [34, 38, 45, 38, 44, 50, 65].map((x) => x * MB),
      ceilingBytes: GB2,
      dailyBudgetBytes: 40 * MB,
      alarmDaysToCeiling: 90,
    });
    expect(v.level).toBe("alarm");
    expect(v.daysAtMedian).toBe(16);
    expect(v.overBudget).toBe(true);
    expect(v.reasons.join(" ")).toContain("44.0 MB/day");
  });

  it("stays ok when growth is small and the ceiling is far", () => {
    const v = budgetVerdict({
      currentGitBytes: 500 * MB,
      daily: [10, 12, 11, 13, 12, 10, 11].map((x) => x * MB),
      ceilingBytes: GB2,
      dailyBudgetBytes: 40 * MB,
      alarmDaysToCeiling: 90,
    });
    expect(v.level).toBe("ok");
    expect(v.overBudget).toBe(false);
  });

  it("warns when only the worst day is fast enough to matter", () => {
    const v = budgetVerdict({
      currentGitBytes: 200 * MB,
      daily: [20, 20, 20, 20, 20, 20, 120].map((x) => x * MB),
      ceilingBytes: GB2,
      dailyBudgetBytes: 40 * MB,
      alarmDaysToCeiling: 90,
    });
    expect(v.level).toBe("warn");
    expect(v.daysAtMax).toBe(16);
  });

  it("alarms at a ceiling already passed, without dividing by zero", () => {
    const v = budgetVerdict({ currentGitBytes: 3 * GB2, daily: [MB], ceilingBytes: GB2 });
    expect(v.level).toBe("alarm");
    expect(v.daysAtMedian).toBe(0);
  });

  // 2026-11-16 self-audit: live .git was 2518 MB against a 2048 MB ceiling, and the
  // cron line read "crosses the ... ceiling in 0 days" — which is not a forecast, it is
  // "already over", and it printed identically every night after the crossing. The
  // breach has to carry its magnitude or the alarm cannot report progress.
  it("states the breach and its size once the ceiling has been passed", () => {
    const v = budgetVerdict({ currentGitBytes: 3 * GB2, daily: [MB], ceilingBytes: GB2 });
    const r = v.reasons.join("; ");
    expect(r).toContain("ALREADY EXCEEDED");
    expect(r).not.toContain("in 0 days");
  });

  it("still forecasts in days when the ceiling is ahead", () => {
    const v = budgetVerdict({ currentGitBytes: 0, daily: [MB], ceilingBytes: GB2, alarmDaysToCeiling: 9000 });
    expect(v.reasons.join("; ")).toContain("crosses the");
    expect(v.reasons.join("; ")).not.toContain("ALREADY EXCEEDED");
  });
});

// ---------------------------------------------------------------------------
// Window selection (added 2026-12-06 with --until on scripts/repo-growth-budget.ts).
// WHY: the 3-consecutive-night gate and the 2026-11-29 "shadow tapes buy 1.4 MB/day"
// decline both cite PAST windows, and the script could only ever read the trailing N
// days -- so neither figure could be re-read on the same basis. A read that cannot be
// repeated cannot be refuted.
// ---------------------------------------------------------------------------
describe("selectWindow", () => {
  const dates = ["2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01"];

  it("clamps the END to --until without shortening the window", () => {
    expect(selectWindow(dates, 7, { until: "2026-11-28", excludedPartialDay: "2026-12-01" })).toEqual([
      "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27", "2026-11-28",
    ]);
  });

  it("always drops the partial day, even when it is before --until", () => {
    // The recorder is still writing today: a day that is not finished must never be counted
    // as a complete day just because the window end sits after it.
    const w = selectWindow(dates, 3, { until: "2026-12-01", excludedPartialDay: "2026-12-01" });
    expect(w).toEqual(["2026-11-28", "2026-11-29", "2026-11-30"]);
  });

  it("returns a SHORT window rather than the wrong window when the history is shorter than asked", () => {
    const w = selectWindow(["2026-11-27", "2026-11-28"], 7, {});
    expect(w).toHaveLength(2);
    expect(w).not.toContain("2026-11-26");
  });

  it("dedupes, sorts, and refuses malformed dates instead of inventing a day", () => {
    expect(selectWindow(["2026-11-28", "2026-11-27", "2026-11-28", "not-a-date", ""], 7, {})).toEqual([
      "2026-11-27", "2026-11-28",
    ]);
  });
});

// ---------------------------------------------------------------------------
// Storage regime (added 2026-12-06). WHY: measured on this repo, one nightly version of
// data/jev-shadow.jsonl (86-94 MB, append-only) cost 2.4 KB on 2026-11-20 (delta-packed)
// and 5.1-7.9 MB from 2026-11-28 on (stored whole). Capture did not change; packing did.
// A raw-bytes view cannot see that, and the rotation decision points at the wrong file.
// ---------------------------------------------------------------------------
describe("packingRegime", () => {
  it("separates a delta from a whole-blob version at the measured scale", () => {
    // The two live pairs this instrument was built for, same file, same shape, 5 days apart.
    const r = packingRegime([
      { raw: 87_982_277, disk: 2_568 },      // 2026-11-26: delta against the previous version
      { raw: 93_913_369, disk: 7_966_892 },  // 2026-12-01: stored whole
    ]);
    expect(r.deltaCount).toBe(1);
    expect(r.wholeCount).toBe(1);
    expect(r.deltaDisk).toBe(2_568);
    expect(r.wholeDisk).toBe(7_966_892);
  });

  it("computes the share on DISK bytes, not raw bytes", () => {
    const r = packingRegime([
      { raw: 100 * MB, disk: 8 * MB }, // whole
      { raw: 100 * MB, disk: 1 },      // delta
    ]);
    // A raw-based share would read 50%; the budget is paid in disk, so it must read ~100%.
    expect(r.wholeDiskShare!).toBeGreaterThan(0.99);
    expect(r.wholeDiskShare!).toBeLessThanOrEqual(1);
  });

  it("never assumes a zero-raw blob is whole, and never divides by zero", () => {
    const r = packingRegime([{ raw: 0, disk: 4096 }]);
    expect(r.unmeasurable).toBe(1);
    expect(r.wholeCount).toBe(0);
    expect(r.wholeDiskShare).toBeNull();
  });

  it("returns a null share (not a comforting 0) on an empty window", () => {
    expect(packingRegime([]).wholeDiskShare).toBeNull();
  });

  it("uses a 1% cut, which sits three orders of magnitude above the delta arm", () => {
    expect(WHOLE_BLOB_RATIO).toBe(0.01);
    expect(packingRegime([{ raw: MB, disk: MB * 0.009 }]).deltaCount).toBe(1);
    expect(packingRegime([{ raw: MB, disk: MB * 0.011 }]).wholeCount).toBe(1);
  });
});
