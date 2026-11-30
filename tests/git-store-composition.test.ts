/**
 * git-store-composition — the read-only instrument behind git-backup-data-rotation.
 *
 * Fixtures are synthetic on purpose. The LIVE figures (and their population/clock/level) are
 * printed by scripts/git-store-composition.ts on every run and written to
 * data/git-store-composition.json.
 *
 * One arm here is a MUTATION CONTROL: the parser must read `size-in-pack` from field 3, never
 * from field 4. A positional read of field 4 returns the object's OFFSET, which on the first
 * draft of this instrument turned a 2.0 GiB store into "26,975,418 MiB" — a number large enough
 * that nobody would have checked it. Fields on a delta line are
 * "sha type size size-in-pack offset depth base-sha".
 */

import { describe, it, expect } from "vitest";
import {
  classReclaim,
  composeStore,
  parseFsckUnreachable,
  parseHeadTree,
  parseRevListObjects,
  parseVerifyPack,
  prefixReclaim,
  reclaimCeilings,
  reclaimDurability,
  rotationTargets,
  type BlobCost,
  type StoreComposition,
} from "../src/lib/git-store-composition";

const MB = 1048576;

describe("parseVerifyPack", () => {
  const text = [
    "aaa111 commit 3450 1831 12",
    "bbb222 blob 5000 1200 1843",
    "ccc333 blob 9000 40 3000000 12 bbb222",
    "non delta: 0 objects",
    "",
  ].join("\n");

  it("reads size-in-pack from field 3 on both plain and delta lines", () => {
    const { blobs } = parseVerifyPack(text);
    expect(blobs.get("bbb222")?.inPackBytes).toBe(1200);
    expect(blobs.get("ccc333")?.rawBytes).toBe(9000);
  });

  it("MUTATION CONTROL: a positional read of field 4 (the offset) is refused by this fixture", () => {
    const { blobs } = parseVerifyPack(text);
    const delta = blobs.get("ccc333")!;
    expect(delta.inPackBytes).toBe(40);
    expect(delta.inPackBytes).not.toBe(3000000); // the offset trap
    const total = [...blobs.values()].reduce((a, b) => a + b.inPackBytes, 0);
    expect(total).toBeLessThan(MB); // would be > 2.8 MB on the buggy read
  });

  it("keeps non-blob objects out of the blob map but in the object total", () => {
    const r = parseVerifyPack(text);
    expect(r.blobs.has("aaa111")).toBe(false);
    expect(r.nonBlobObjects).toBe(1);
    expect(r.objectBytesInPack).toBe(1831 + 1200 + 40);
  });

  it("ignores the trailing summary lines verify-pack appends", () => {
    const r = parseVerifyPack("delta chain length = 48: 10 objects\npack.pack: ok\n");
    expect(r.blobs.size).toBe(0);
    expect(r.objectBytesInPack).toBe(0);
  });
});

describe("parseRevListObjects / parseHeadTree", () => {
  it("keeps spaces in a path and tolerates entries with no path (commits, tags)", () => {
    const m = parseRevListObjects("sha1 data/a b c.jsonl\nsha2\nsha3 README.md");
    expect(m.get("sha1")).toBe("data/a b c.jsonl");
    expect(m.get("sha2")).toBe("");
    expect(m.get("sha3")).toBe("README.md");
  });

  it("maps path -> HEAD blob sha", () => {
    const h = parseHeadTree("abc123 data/x y.jsonl\ndef456 src/lib/a.ts");
    expect(h.get("data/x y.jsonl")).toBe("abc123");
    expect(h.get("src/lib/a.ts")).toBe("def456");
  });
});

describe("parseFsckUnreachable", () => {
  it("counts unreachable and dangling objects — the only bytes gc --prune=now returns", () => {
    const r = parseFsckUnreachable(
      ["unreachable blob 1111", "unreachable commit 2222", "dangling blob 3333", "notice: something", ""].join("\n"),
    );
    expect(r.count).toBe(3);
    expect(r.byType).toEqual({ blob: 2, commit: 1 });
  });

  it("an empty fsck means prune returns nothing", () => {
    expect(parseFsckUnreachable("").count).toBe(0);
  });
});

describe("composeStore", () => {
  const blobs = new Map<string, BlobCost>([
    ["h1", { sha: "h1", rawBytes: 1000, inPackBytes: 300 }], // HEAD version of p1
    ["o1", { sha: "o1", rawBytes: 1000, inPackBytes: 200 }], // older version of p1
    ["o2", { sha: "o2", rawBytes: 1000, inPackBytes: 100 }], // oldest version of p1
    ["d1", { sha: "d1", rawBytes: 1000, inPackBytes: 500 }], // p2, deleted since
    ["h2", { sha: "h2", rawBytes: 1000, inPackBytes: 400 }], // HEAD version of p3 (loose twin)
    ["z1", { sha: "z1", rawBytes: 1000, inPackBytes: 700 }], // p4: HEAD blob itself is loose
    ["t1", { sha: "t1", rawBytes: 10, inPackBytes: 10 }], // a tree, absent from the path map
  ]);
  const shaToPath = new Map([
    ["h1", "data/p1.jsonl"],
    ["o1", "data/p1.jsonl"],
    ["o2", "data/p1.jsonl"],
    ["d1", "data/p2.jsonl"],
    ["h2", "src/p3.ts"],
    ["z1", "data/p4.jsonl"],
  ]);
  const head = new Map([
    ["data/p1.jsonl", "h1"],
    ["src/p3.ts", "h2"],
    ["data/p4.jsonl", "hz-loose"],
  ]);

  it("splits the pack three ways: HEAD-needed, superseded, deleted", () => {
    const c = composeStore(blobs, shaToPath, head);
    expect(c.headBytes).toBe(300 + 400);
    expect(c.supersededBytes).toBe(200 + 100 + 700); // 700 = all packed versions of p4
    expect(c.deletedBytes).toBe(500);
    expect(c.deletedPaths).toBe(1);
    expect(c.totalBlobBytes).toBe(300 + 200 + 100 + 500 + 400 + 700);
    expect(c.paths).toBe(4);
  });

  it("MUTATION CONTROL: the HEAD blob's own bytes are never counted as reclaimable", () => {
    const c = composeStore(blobs, shaToPath, head);
    const p1 = c.rows.find((r) => r.path === "data/p1.jsonl")!;
    expect(p1.reclaimableBytes).toBe(300);
    expect(p1.reclaimableBytes).toBeLessThan(p1.inPackBytes);
    // a buggy arm that ignores the HEAD mapping would return 600 for p1
    expect(p1.reclaimableBytes).not.toBe(600);
  });

  it("flags a HEAD path whose current blob is loose instead of calling it free", () => {
    const c = composeStore(blobs, shaToPath, head);
    expect(c.headBlobNotInPack).toBe(1);
    const p4 = c.rows.find((r) => r.path === "data/p4.jsonl")!;
    expect(p4.headBlobNotInPack).toBe(true);
    expect(p4.headBytes).toBe(0);
    expect(p4.status).toBe("superseded"); // its packed versions are still all superseded
  });

  it("ignores objects with no path (commits, trees, tags)", () => {
    const c = composeStore(blobs, shaToPath, head);
    expect(c.rows.some((r) => r.path === "")).toBe(false);
    expect(c.totalBlobBytes).toBe(2200); // t1's 10 bytes never enter
  });
});

describe("reclaimCeilings", () => {
  const composition = {
    blobObjects: 0,
    paths: 2,
    totalBlobBytes: 1000 * MB,
    headBytes: 700 * MB,
    supersededBytes: 200 * MB,
    deletedBytes: 100 * MB,
    deletedPaths: 1,
    headBlobNotInPack: 0,
    rows: [
      {
        path: "data/a.jsonl",
        blobClass: "tape-other" as const,
        versions: 3,
        inPackBytes: 300 * MB,
        headBytes: 100 * MB,
        reclaimableBytes: 200 * MB,
        status: "superseded" as const,
        headBlobNotInPack: false,
      },
      {
        path: "data/b.jsonl",
        blobClass: "tape-other" as const,
        versions: 1,
        inPackBytes: 100 * MB,
        headBytes: 0,
        reclaimableBytes: 100 * MB,
        status: "deleted" as const,
        headBlobNotInPack: false,
      },
      {
        path: "docs/keep.md",
        blobClass: "code" as const,
        versions: 1,
        inPackBytes: 50 * MB,
        headBytes: 50 * MB,
        reclaimableBytes: 0,
        status: "head" as const,
        headBlobNotInPack: false,
      },
    ],
  };

  it("prune returns zero when nothing is unreachable — no gc run needed to know", () => {
    const m = reclaimCeilings({ unreachableCount: 0, unreachableBytesInPack: 0, composition });
    expect(m[0].returnsBytes).toBe(0);
    expect(m[0].measured).toBe(true);
  });

  it("scopes the rewrite ceiling to the named prefix and never calls it a repair", () => {
    const m = reclaimCeilings({ unreachableCount: 0, unreachableBytesInPack: 0, composition });
    const rewrite = m.find((x) => x.mechanism.includes("history rewrite"))!;
    expect(rewrite.returnsBytes).toBe(300 * MB); // data/ only, docs/ excluded
    expect(rewrite.note).toMatch(/decision, not a repair/);
  });

  it("marks the unmeasured mechanism as unmeasured rather than 0", () => {
    const m = reclaimCeilings({ unreachableCount: 0, unreachableBytesInPack: 0, composition });
    const repack = m.find((x) => x.mechanism.includes("repack"))!;
    expect(repack.measured).toBe(false);
  });
});

describe("rotationTargets / classReclaim", () => {
  const rows = [
    { path: "data/a.jsonl", blobClass: "tape-other" as const, versions: 3, inPackBytes: 300, headBytes: 100, reclaimableBytes: 200, status: "superseded" as const, headBlobNotInPack: false },
    { path: "data/b.parquet", blobClass: "dataset" as const, versions: 1, inPackBytes: 900, headBytes: 0, reclaimableBytes: 900, status: "deleted" as const, headBlobNotInPack: false },
    { path: "src/x.ts", blobClass: "code" as const, versions: 1, inPackBytes: 50, headBytes: 50, reclaimableBytes: 0, status: "head" as const, headBlobNotInPack: false },
  ];
  const composition = {
    blobObjects: 3, paths: 3, totalBlobBytes: 1250, headBytes: 150,
    supersededBytes: 200, deletedBytes: 900, deletedPaths: 1, headBlobNotInPack: 0, rows,
  };

  it("orders rotation targets by reclaimable bytes and drops paths with nothing to reclaim", () => {
    const t = rotationTargets(composition);
    expect(t.map((r) => r.path)).toEqual(["data/b.parquet", "data/a.jsonl"]);
    expect(rotationTargets(composition, { minReclaimableBytes: 500 }).map((r) => r.path)).toEqual(["data/b.parquet"]);
    expect(rotationTargets(composition, { limit: 1 }).map((r) => r.path)).toEqual(["data/b.parquet"]);
  });

  it("attributes reclaim to classes so a rewrite's blast radius is not one anonymous number", () => {
    expect(classReclaim(composition)).toEqual([
      { cls: "dataset", bytes: 900, paths: 1 },
      { cls: "tape-other", bytes: 200, paths: 1 },
    ]);
  });
});

/**
 * DURABILITY — what a reclaim is worth in DAYS, not bytes.
 *
 * The bytes answer ("a data/ rewrite could return 678 MiB") was already on the board and it read
 * like a fix. Joined to the measured write rate it buys single-digit days, which is the number the
 * destructive decision actually turns on. These arms pin the arithmetic and the two ways a printed
 * day-count can lie: a mechanism that does NOT clear the ceiling must report 0 days (never a
 * positive remainder), and an unusable rate must report null (never Infinity, and never 0, which
 * would read as "no headroom" when the truth is "unknown").
 */
describe("reclaimDurability", () => {
  const MiB = 1048576;
  const ceiling = 2048 * MiB;
  const rate = 50 * MiB; // per day
  const mech = (name: string, bytes: number, measured = true) => ({
    mechanism: name,
    returnsBytes: bytes,
    measured,
    note: "",
  });

  it("converts bytes returned into days of headroom at the given rate", () => {
    const rows = reclaimDurability({
      storeBytes: 2360 * MiB,
      mechanisms: [mech("rewrite", 760 * MiB)],
      bytesPerDay: rate,
      ceilingBytes: ceiling,
    });
    expect(rows).toHaveLength(1);
    // 2360 - 760 = 1600 MiB; headroom 448 MiB / 50 MiB per day = 8.96 days
    expect(rows[0].storeAfterBytes).toBe(1600 * MiB);
    expect(rows[0].headroomAfterBytes).toBe(448 * MiB);
    expect(rows[0].daysOfHeadroom).toBeCloseTo(8.96, 6);
  });

  it("reports ZERO days for a mechanism that does not clear the ceiling, never a positive remainder", () => {
    const rows = reclaimDurability({
      storeBytes: 2360 * MiB,
      mechanisms: [mech("gc", 0), mech("small", 100 * MiB)],
      bytesPerDay: rate,
      ceilingBytes: ceiling,
    });
    expect(rows[0].headroomAfterBytes).toBe(0);
    expect(rows[0].daysOfHeadroom).toBe(0);
    expect(rows[1].headroomAfterBytes).toBe(0); // 2360 - 100 is still over 2048
    expect(rows[1].daysOfHeadroom).toBe(0);
    expect(rows.every((r) => !r.coversAlarmWindow)).toBe(true);
  });

  it("reports NULL, not Infinity or 0, when the rate is unusable", () => {
    for (const bad of [0, -5]) {
      const rows = reclaimDurability({
        storeBytes: 2360 * MiB,
        mechanisms: [mech("rewrite", 760 * MiB)],
        bytesPerDay: bad,
        ceilingBytes: ceiling,
      });
      expect(rows[0].daysOfHeadroom).toBeNull();
      expect(rows[0].coversAlarmWindow).toBe(false);
      // the byte arithmetic still stands on its own
      expect(rows[0].headroomAfterBytes).toBe(448 * MiB);
    }
  });

  it("carries an UNMEASURED mechanism through instead of dropping it, and never lets it cover the window", () => {
    const rows = reclaimDurability({
      storeBytes: 2360 * MiB,
      mechanisms: [mech("repack", 900 * MiB, false)],
      bytesPerDay: rate,
      ceilingBytes: ceiling,
    });
    expect(rows).toHaveLength(1);
    expect(rows[0].measured).toBe(false);
    expect(rows[0].daysOfHeadroom).not.toBeNull(); // arithmetic is shown...
    expect(rows[0].coversAlarmWindow).toBe(false); // ...but it may not be quoted as a result
  });

  it("only calls a reclaim durable when it outlives the alarm window", () => {
    const short = reclaimDurability({
      storeBytes: 2360 * MiB,
      mechanisms: [mech("rewrite", 760 * MiB)],
      bytesPerDay: rate,
      ceilingBytes: ceiling,
      alarmDays: 10,
    });
    expect(short[0].coversAlarmWindow).toBe(false); // 8.96 days < 10
    const long = reclaimDurability({
      storeBytes: 2360 * MiB,
      mechanisms: [mech("rewrite", 760 * MiB)],
      bytesPerDay: rate,
      ceilingBytes: ceiling,
      alarmDays: 5,
    });
    expect(long[0].coversAlarmWindow).toBe(true);
  });
});

describe("prefixReclaim", () => {
  it("sums only the paths under the prefix, and only their reclaimable bytes", () => {
    const rows = [
      { path: "data/archive-analysis/a.parquet", reclaimableBytes: 10, inPackBytes: 10, headBytes: 0, versions: 1, status: "deleted", blobClass: "dataset", headBlobNotInPack: false },
      { path: "data/archive-analysis/b.parquet", reclaimableBytes: 5, inPackBytes: 9, headBytes: 4, versions: 3, status: "superseded", blobClass: "dataset", headBlobNotInPack: false },
      // HEAD-only file under the prefix: nothing to reclaim, so it must not add a path
      { path: "data/archive-analysis/c.json", reclaimableBytes: 0, inPackBytes: 2, headBytes: 2, versions: 1, status: "head", blobClass: "dataset", headBlobNotInPack: false },
      // a sibling prefix that shares the string but not the boundary the caller asked about
      { path: "data/archive-analysis-other/d.parquet", reclaimableBytes: 100, inPackBytes: 100, headBytes: 0, versions: 1, status: "deleted", blobClass: "dataset", headBlobNotInPack: false },
    ] as unknown as StoreComposition["rows"];
    const comp = { rows } as StoreComposition;
    expect(prefixReclaim(comp, "data/archive-analysis/")).toEqual({ bytes: 15, paths: 2 });
    expect(prefixReclaim(comp, "data/archive-analysis")).toEqual({ bytes: 115, paths: 3 });
    expect(prefixReclaim(comp, "data/nothing")).toEqual({ bytes: 0, paths: 0 });
  });
});
