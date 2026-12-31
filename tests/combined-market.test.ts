import { describe, expect, it } from "vitest";
import {
  INTAKE_EXCLUSION_EPOCH,
  classifyIngestRow,
  decisionEra,
  dedupeCollapse,
  isUnsluggableMarket,
  summarizeUnsluggableLegs,
  textAndLookalike,
} from "../src/lib/combined-market";

describe("isUnsluggableMarket", () => {
  it("fires on every shape of missing slug, and only those", () => {
    expect(isUnsluggableMarket({ marketId: "" })).toBe(true);
    expect(isUnsluggableMarket({ marketId: "   " })).toBe(true);
    expect(isUnsluggableMarket({ marketId: null })).toBe(true);
    expect(isUnsluggableMarket({})).toBe(true);
    expect(isUnsluggableMarket({ marketId: "will-ann-kao-win-hsinchu-city-and-cheng" })).toBe(false);
  });
});

describe("classifyIngestRow", () => {
  it("calls an unsluggable row that is still copyable a LEAK", () => {
    expect(classifyIngestRow({ marketId: "", observationOnly: false })).toEqual({
      untradeable: true,
      excludedAtIntake: false,
      leakedAsCopyable: true,
    });
  });

  it("does not call the post-fix state a leak", () => {
    expect(classifyIngestRow({ marketId: "", observationOnly: true })).toEqual({
      untradeable: true,
      excludedAtIntake: true,
      leakedAsCopyable: false,
    });
  });

  it("never flags a slugged market, even when observation-only", () => {
    expect(classifyIngestRow({ marketId: "some-slug", observationOnly: true }).leakedAsCopyable).toBe(false);
    expect(classifyIngestRow({ marketId: "some-slug", observationOnly: false }).untradeable).toBe(false);
  });
});

describe("decisionEra", () => {
  const epoch = "2026-10-24T02:55:48Z";

  it("splits on the intake fix to the millisecond", () => {
    expect(INTAKE_EXCLUSION_EPOCH).toBe(epoch);
    expect(decisionEra(new Date(Date.parse(epoch) - 1))).toBe("pre-fix");
    expect(decisionEra(new Date(Date.parse(epoch)))).toBe("post-fix");
    expect(decisionEra(Date.parse(epoch) + 1000)).toBe("post-fix");
  });

  it("accepts the ISO string and Date forms the reader sees", () => {
    expect(decisionEra("2026-10-24T02:50:34.424Z")).toBe("pre-fix");
    expect(decisionEra("2026-11-05T23:59:59Z")).toBe("post-fix");
  });
});

describe("textAndLookalike", () => {
  it("documents the false-positive class rather than excluding anything", () => {
    expect(textAndLookalike("Magic vs. Suns AND Heat vs. Warriors")).toBe(true);
    // the measured false positives — a rule keyed on this text would sweep these in
    expect(textAndLookalike("Will X be between 37m and 40m?")).toBe(false);
    expect(textAndLookalike("Will Ann Kao win Hsinchu City and Cheng Chao-fang win Hsinchu County?")).toBe(false);
    expect(textAndLookalike(null)).toBe(false);
  });
});

describe("summarizeUnsluggableLegs", () => {
  const legs = [
    { botId: "STANDARD", size: 10, realizedPnl: -10, entryPrice: 0.505, outcome: "" },
    { botId: "STANDARD", size: 12.5, realizedPnl: -12.5, entryPrice: 0.535, outcome: "" },
    { botId: "BANKROLL_200", size: 5, realizedPnl: -5, entryPrice: 0.5, outcome: "" },
  ];

  it("counts legs, not decisions, and carries the blank-label count", () => {
    const s = summarizeUnsluggableLegs(legs);
    expect(s.legs).toBe(3);
    expect(s.staked).toBe(27.5);
    expect(s.bookedPnl).toBe(-27.5);
    expect(s.lossShare).toBe(1);
    expect(s.blankOutcome).toBe(3);
    expect(s.byBot.STANDARD).toEqual({ legs: 2, staked: 22.5, pnl: -22.5 });
    expect(s.byBot.BANKROLL_200).toEqual({ legs: 1, staked: 5, pnl: -5 });
  });

  it("treats a null PnL as zero booked rather than as a win", () => {
    const s = summarizeUnsluggableLegs([{ botId: "STANDARD", size: 10, realizedPnl: null, entryPrice: 0.5, outcome: "" }]);
    expect(s.bookedPnl).toBe(0);
    expect(s.lossShare).toBe(0);
  });

  it("does not divide by zero on an empty population", () => {
    expect(summarizeUnsluggableLegs([])).toEqual({
      legs: 0,
      staked: 0,
      bookedPnl: 0,
      lossShare: 0,
      blankOutcome: 0,
      byBot: {},
    });
  });
});

describe("dedupeCollapse", () => {
  // card empty-marketid-legs-joinblind (Lane B, 2026-12-30): the repo's stack dedupe keys on
  // botId|walletAddress|marketId|outcome. With marketId AND outcome blank the key degenerates
  // to (bot, wallet) and distinct unsluggable markets collapse into one "stack".
  const leg = (wallet: string, openedAt: number, realizedPnl: number | null, marketId = "", outcome = "") => ({
    botId: "STANDARD",
    walletAddress: wallet,
    marketId,
    outcome,
    openedAt,
    realizedPnl,
  });

  it("drops repeats of the same (wallet, market, outcome) and keeps the first leg by openedAt", () => {
    const c = dedupeCollapse([
      leg("0xa", 300, -3), // later row handed in first
      leg("0xa", 100, -10), // first leg, must be the one kept
      leg("0xb", 200, -8),
    ]);
    expect(c.rawLegs).toBe(3);
    expect(c.keptLegs).toBe(2);
    expect(c.keptPnl).toBe(-18);
    expect(c.droppedLegs).toBe(1);
    expect(c.droppedPnl).toBe(-3);
    expect(c.droppedShareOfPnl).toBe(0.1429); // round4(3/21)
  });

  it("on a blank key, distinct wallets survive and each wallet's every leg collapses to one — the measured shape", () => {
    // 5 legs over 3 wallets with blank marketId/outcome: 3 groups, 2 legs dropped
    const c = dedupeCollapse([
      leg("0xa", 1, -10),
      leg("0xa", 2, -12),
      leg("0xa", 3, -8),
      leg("0xb", 4, -5),
      leg("0xc", 5, -20),
    ]);
    expect(c.keptLegs).toBe(3);
    expect(c.droppedLegs).toBe(2);
    expect(c.keptPnl).toBe(-35);
    expect(c.droppedPnl).toBe(-20);
    expect(c.keptPnl + c.droppedPnl).toBe(-55);
  });

  it("does NOT collapse two legs with a real slug and different outcomes", () => {
    const c = dedupeCollapse([
      leg("0xa", 1, -10, "some-slug", "Yes"),
      leg("0xa", 2, 5, "some-slug", "No"),
      leg("0xa", 3, -1, "other-slug", "Yes"),
    ]);
    expect(c.keptLegs).toBe(3);
    expect(c.droppedLegs).toBe(0);
    expect(c.droppedShareOfPnl).toBe(0);
  });

  it("accepts Date/ISO openedAt and treats a null PnL as zero booked", () => {
    const c = dedupeCollapse([
      { ...leg("0xa", 0, null), openedAt: "2026-07-16T15:22:14.421Z" },
      { ...leg("0xa", 0, -4), openedAt: new Date("2026-07-17T00:00:00Z") },
    ]);
    expect(c.keptLegs).toBe(1);
    expect(c.keptPnl).toBe(0);
    expect(c.droppedPnl).toBe(-4);
    expect(c.droppedShareOfPnl).toBe(1);
  });

  it("does not divide by zero on an empty population", () => {
    expect(dedupeCollapse([])).toEqual({
      rawLegs: 0,
      keptLegs: 0,
      keptPnl: 0,
      droppedLegs: 0,
      droppedPnl: 0,
      droppedShareOfPnl: 0,
    });
  });
});
