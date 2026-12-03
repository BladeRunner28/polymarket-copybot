/**
 * The <0.20 per-copy read (card `kelly-oct15-lambda-refit-capture`, reading (2)). These pin the
 * two properties that make the verdict readable at all:
 *
 *   1. a book whose mean is carried by its largest winners must NOT read as an edge — ex-top-10
 *      is a veto, not a footnote (the window's own $75.64/copy is one leg); and
 *   2. a verdict cannot be printed on a population under the pre-registered n bar, and a λ̂ move
 *      cannot be printed when the two tables do not carry the same band edges.
 *
 * No assertion here encodes a market result — they are arithmetic and labelling.
 */
import { describe, expect, it } from "vitest";
import {
  KELLY_WINDOW_END_MS,
  bandOf,
  eraOf,
  lambdaMoves,
  longshotSurvivalVerdict,
  summarise,
  type BandLambda,
  type Leg,
} from "../src/lib/kelly-longshot-percopy";

function leg(pnl: number, i = 0, opts: { market?: string; wallet?: string; at?: number } = {}): Leg {
  return {
    pnl,
    openedAtMs: opts.at ?? KELLY_WINDOW_END_MS - 86_400_000,
    market: opts.market ?? `m-${i}`,
    wallet: opts.wallet ?? `w-${i}`,
  };
}

describe("eraOf / bandOf", () => {
  it("splits exactly at the window close, not a millisecond either side", () => {
    expect(eraOf(KELLY_WINDOW_END_MS - 1)).toBe("WINDOW");
    expect(eraOf(KELLY_WINDOW_END_MS)).toBe("POST");
  });

  it("uses the same band edges as kelly-window-report", () => {
    expect(bandOf(0.199)).toBe("<0.20");
    expect(bandOf(0.2)).toBe("0.20-0.40");
    expect(bandOf(0.799)).toBe("0.60-0.80");
    expect(bandOf(1)).toBe(">=0.80");
  });
});

describe("summarise", () => {
  it("computes the median for odd and even populations", () => {
    expect(summarise([leg(1), leg(3), leg(5)]).median).toBe(3);
    expect(summarise([leg(1), leg(3), leg(5), leg(7)]).median).toBe(4);
  });

  it("refuses a trimmed mean below 10 legs instead of printing a mean as one", () => {
    const s = summarise([leg(1), leg(-1), leg(2), leg(-2)]);
    expect(s.trimmedMean).toBeNull();
    expect(summarise(Array.from({ length: 40 }, (_, i) => leg(i % 2 ? 1 : -1))).trimmedMean).not.toBeNull();
  });

  it("drops the biggest SIGNED winners for ex-top-10, and reports n of what is left", () => {
    const legs = [...Array(12)].map((_, i) => leg(i === 0 ? 1000 : -1, i));
    const s = summarise(legs);
    expect(s.n).toBe(12);
    expect(s.exTopN).toBe(2);
    expect(s.exTopSum).toBe(-2);
    expect(s.exTopMean).toBe(-1);
    expect(s.mean).toBeGreaterThan(80); // the mean alone would still read as a win
  });

  it("returns null ex-top fields when there is nothing to remove", () => {
    const s = summarise([...Array(10)].map((_, i) => leg(1, i)));
    expect(s.exTopMean).toBeNull();
    expect(s.exTopSum).toBeNull();
    expect(s.exTopN).toBe(0);
  });

  it("measures concentration on |pnl| so a loss-heavy book still has a share", () => {
    const s = summarise([leg(-100, 0, { market: "one" }), leg(-1, 1, { market: "two" }), leg(-1, 2, { market: "three" })]);
    expect(s.topMarket).toBe("one");
    expect(s.topMarketShare).toBeCloseTo(100 / 102, 6);
    expect(s.top10AbsShare).toBeCloseTo(1, 6);
    expect(s.positiveShare).toBe(0);
  });
});

describe("longshotSurvivalVerdict", () => {
  const post = (pnls: number[]) => summarise(pnls.map((p, i) => leg(p, i, { at: KELLY_WINDOW_END_MS + 86_400_000 })));

  it("refuses a verdict under the pre-registered 40-copy bar", () => {
    const v = longshotSurvivalVerdict(68.21, 53, post([...Array(39)].map(() => 100)));
    expect(v.verdict).toBe("INSUFFICIENT_DATA");
    expect(v.reason).toContain("39");
  });

  it("SURVIVES only when the edge clears half the window bar AND survives its winners", () => {
    const v = longshotSurvivalVerdict(68.21, 53, post([...Array(40)].map(() => 40)));
    expect(v.verdict).toBe("SURVIVES");
    expect(v.halfBar).toBeCloseTo(34.105, 6);
  });

  it("DECAYS on a non-positive per-copy read", () => {
    const v = longshotSurvivalVerdict(68.21, 53, post([...Array(40)].map((_, i) => (i % 2 ? 5 : -10))));
    expect(v.verdict).toBe("DECAYED");
  });

  it("DECAYS when the mean is positive only because of its winners — the window's own shape", () => {
    // 50 legs, one huge winner, the rest averaging a loss: mean above the bar, ex-top-10 negative.
    const pnls = [2700, ...Array(49).fill(-20)];
    const s = post(pnls);
    expect(s.mean).toBeGreaterThan(34);
    expect(s.exTopMean).toBeLessThan(0);
    expect(longshotSurvivalVerdict(68.21, 53, s).verdict).toBe("DECAYED");
  });

  it("is INDETERMINATE between zero and the half bar", () => {
    const v = longshotSurvivalVerdict(100, 50, post([...Array(40)].map(() => 10)));
    expect(v.verdict).toBe("INDETERMINATE");
  });
});

describe("lambdaMoves", () => {
  const table = (v: number): BandLambda[] => [
    { lo: 0, hi: 0.2, lambda: v, n: 10 },
    { lo: 0.2, hi: 0.4, lambda: -0.2, n: 10 },
  ];

  it("reads a negative λ̂ moving to a smaller magnitude as toward zero", () => {
    const moves = lambdaMoves(table(-0.9099), table(-0.5308))!;
    expect(moves[0].delta).toBeCloseTo(0.3791, 6);
    expect(moves[0].absShrank).toBe(true);
  });

  it("reads a sign-crossing move as away from zero when |λ̂| grows", () => {
    const moves = lambdaMoves(table(0.1), table(0.5))!;
    expect(moves[0].absShrank).toBe(false);
  });

  it("returns null when the two tables do not carry the same band edges", () => {
    const recut = table(-0.5).slice(0, 1);
    expect(lambdaMoves(table(-0.9), recut)).toBeNull();
    expect(lambdaMoves(recut, table(-0.9))).toBeNull();
  });
});
