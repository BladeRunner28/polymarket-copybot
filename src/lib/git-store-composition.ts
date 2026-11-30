/**
 * git-store-composition — what the object store is MADE OF, in the bytes git actually pays.
 *
 * WHY THIS EXISTS (2026-11-29, git-backup-data-rotation, Lane B):
 * The card's own gate says "`git gc --prune=now` runs FIRST and is measured" — a local repack
 * is not a rewrite, so it was the one cheap attempt to try before any history decision. The
 * measurement that settles it does not need gc to run at all: gc can only return (a) objects
 * unreachable from every ref, and (b) the compression a fresh repack buys on objects that stay.
 * (a) is countable read-only (`git fsck --unreachable`), so the gate's first branch is answered
 * without writing to the live repo — and it returns 0, because nothing is unreachable.
 * (b) is NOT measured here; a repack of a store that is already one pack buys little, and the
 * probe that would prove it is a write, so it stays a named open question rather than a guess.
 *
 * The other half of the card — "growth is charged twice" — is a claim about COMPOSITION, and
 * repo-growth-budget measures only the RATE. Composition says: of the blob bytes in the pack,
 * how many are needed by HEAD (irreducible without untracking), how many are superseded
 * versions of a path HEAD still carries (a rewrite would drop them, a rotation would stop
 * adding more), and how many belong to paths that no longer exist at HEAD at all (a rewrite
 * returns these and nothing else does).
 *
 * BASIS, stated once: every size here is the object's `size-in-pack` from
 * `git verify-pack -v` on the repo's pack file(s), i.e. on-disk compressed/delta bytes, not
 * raw content. Comparing a HEAD size from `ls-tree -l` (raw) against these would be a basis
 * error of ~6x, so HEAD cost is taken from the HEAD blob's OWN size-in-pack. Level = one blob.
 * Clock = the moment the three listings were produced in the same run.
 */
import { classifyTrackedPath, type PathClass } from "./repo-growth-budget";

export type BlobCost = { sha: string; rawBytes: number; inPackBytes: number };

/** `git rev-list --objects --all`: "<sha> <path>", path absent for commits/tags. */
export function parseRevListObjects(text: string): Map<string, string> {
  const out = new Map<string, string>();
  for (const line of text.split("\n")) {
    if (!line) continue;
    const sp = line.indexOf(" ");
    // a bare sha is a commit/tag entry, not a path: keep it with an empty path so the caller
    // can tell "no path" from "not in this listing" and never attributes its bytes to a file.
    if (sp < 0) out.set(line, "");
    else out.set(line.slice(0, sp), line.slice(sp + 1));
  }
  return out;
}

/**
 * `git verify-pack -v <idx>`. Non-delta lines are "sha type size size-in-pack offset"; a
 * delta object appends "<depth> <base-sha>", so the parser must not read fields positionally
 * past index 3 — the trap this function exists to avoid (a positional read of f[4] returns
 * the OFFSET, which inflated a first read of this repo to 26 TB).
 */
export function parseVerifyPack(text: string): {
  blobs: Map<string, BlobCost>;
  objectBytesInPack: number;
  nonBlobObjects: number;
} {
  const blobs = new Map<string, BlobCost>();
  let objectBytesInPack = 0;
  let nonBlobObjects = 0;
  for (const line of text.split("\n")) {
    const f = line.trim().split(/ +/);
    if (f.length < 5) continue;
    const rawBytes = Number(f[2]);
    const inPackBytes = Number(f[3]);
    if (!Number.isFinite(rawBytes) || !Number.isFinite(inPackBytes)) continue;
    objectBytesInPack += inPackBytes;
    if (f[1] !== "blob") {
      nonBlobObjects += 1;
      continue;
    }
    blobs.set(f[0], { sha: f[0], rawBytes, inPackBytes });
  }
  return { blobs, objectBytesInPack, nonBlobObjects };
}

/** `git ls-tree -r HEAD --format='%(objectname) %(path)'` → path -> HEAD blob sha. */
export function parseHeadTree(text: string): Map<string, string> {
  const out = new Map<string, string>();
  for (const line of text.split("\n")) {
    const sp = line.indexOf(" ");
    if (sp < 0) continue;
    out.set(line.slice(sp + 1), line.slice(0, sp));
  }
  return out;
}

/** `git fsck --unreachable --dangling`: the ONLY bytes `gc --prune=now` can return. */
export function parseFsckUnreachable(text: string): { count: number; byType: Record<string, number> } {
  const byType: Record<string, number> = {};
  let count = 0;
  for (const line of text.split("\n")) {
    const f = line.trim().split(/ +/);
    if (f.length < 2) continue;
    if (f[0] !== "unreachable" && f[0] !== "dangling") continue;
    count += 1;
    byType[f[1]] = (byType[f[1]] ?? 0) + 1;
  }
  return { count, byType };
}

export type PathComposition = {
  path: string;
  blobClass: PathClass;
  versions: number;
  inPackBytes: number;
  headBytes: number;
  reclaimableBytes: number;
  status: "head" | "superseded" | "deleted";
  headBlobNotInPack: boolean;
};

export type StoreComposition = {
  blobObjects: number;
  paths: number;
  totalBlobBytes: number;
  headBytes: number;
  supersededBytes: number;
  deletedBytes: number;
  deletedPaths: number;
  headBlobNotInPack: number;
  rows: PathComposition[];
};

/**
 * Split the pack's blob bytes three ways. `headBytes` is the cost of the blob HEAD actually
 * carries (0 when that blob is loose, which is flagged rather than counted as free); everything
 * else on a path is superseded; a path absent from HEAD is deleted and all of it is reclaimable.
 */
export function composeStore(
  blobs: Map<string, BlobCost>,
  shaToPath: Map<string, string>,
  headByPath: Map<string, string>,
): StoreComposition {
  const byPath = new Map<string, { versions: number; inPack: number; head: number; headInPack: boolean }>();
  for (const [sha, cost] of blobs) {
    const p = shaToPath.get(sha);
    if (p === undefined || p === "") continue; // commit/tree churn, not a file
    const cur = byPath.get(p) ?? { versions: 0, inPack: 0, head: 0, headInPack: false };
    cur.versions += 1;
    cur.inPack += cost.inPackBytes;
    if (headByPath.get(p) === sha) {
      cur.head += cost.inPackBytes;
      cur.headInPack = true;
    }
    byPath.set(p, cur);
  }
  const rows: PathComposition[] = [];
  let headBytes = 0;
  let supersededBytes = 0;
  let deletedBytes = 0;
  let deletedPaths = 0;
  let headBlobNotInPack = 0;
  let totalBlobBytes = 0;
  for (const [path, v] of byPath) {
    const inHead = headByPath.has(path);
    if (inHead && !v.headInPack) headBlobNotInPack += 1;
    const reclaimable = inHead ? Math.max(0, v.inPack - v.head) : v.inPack;
    const status: PathComposition["status"] = !inHead ? "deleted" : reclaimable > 0 ? "superseded" : "head";
    rows.push({
      path,
      blobClass: classifyTrackedPath(path),
      versions: v.versions,
      inPackBytes: v.inPack,
      headBytes: v.head,
      reclaimableBytes: reclaimable,
      status,
      headBlobNotInPack: inHead && !v.headInPack,
    });
    totalBlobBytes += v.inPack;
    headBytes += v.head;
    if (!inHead) {
      deletedBytes += v.inPack;
      deletedPaths += 1;
    } else supersededBytes += reclaimable;
  }
  return {
    blobObjects: blobs.size,
    paths: byPath.size,
    totalBlobBytes,
    headBytes,
    supersededBytes,
    deletedBytes,
    deletedPaths,
    headBlobNotInPack,
    rows,
  };
}

export type Mechanism = {
  mechanism: string;
  returnsBytes: number;
  /** false when the number is NOT measured by this instrument and must not be quoted as one. */
  measured: boolean;
  note: string;
};

/**
 * The ceiling per mechanism. Deliberately ordered cheapest-and-safest first, and every entry
 * that this instrument cannot measure is marked `measured: false` so no reader can quote it as
 * a result. A rewrite is NOT a repair: it is a history change with a blast radius (every clone
 * and every pinned sha), so its number is an upper bound on what it could return, never a plan.
 */
export function reclaimCeilings(input: {
  unreachableCount: number;
  unreachableBytesInPack: number;
  composition: StoreComposition;
  excludeDataPrefix?: string;
}): Mechanism[] {
  const dataReclaim = input.composition.rows
    .filter((r) => r.path.startsWith(input.excludeDataPrefix ?? "data/"))
    .reduce((a, r) => a + r.reclaimableBytes, 0);
  return [
    {
      mechanism: "gc --prune=now (unreachable objects)",
      returnsBytes: input.unreachableCount === 0 ? 0 : input.unreachableBytesInPack,
      measured: true,
      note:
        input.unreachableCount === 0
          ? "0 unreachable objects: gc's prune half returns exactly nothing"
          : `${input.unreachableCount} unreachable objects`,
    },
    {
      mechanism: "repack delta re-compression of reachable objects",
      returnsBytes: 0,
      measured: false,
      note: "not measured — a repack writes to the live store; already one pack, so the expected gain is small but unproven",
    },
    {
      mechanism: `history rewrite of ${input.excludeDataPrefix ?? "data/"} only`,
      returnsBytes: dataReclaim,
      measured: true,
      note: "upper bound: every superseded version + every deleted path under that prefix; rewrites every sha, so it is a decision, not a repair",
    },
  ];
}

/** Rotation targets: paths whose bytes are mostly versions HEAD no longer needs. */
export function rotationTargets(
  composition: StoreComposition,
  opts: { minReclaimableBytes?: number; limit?: number } = {},
): PathComposition[] {
  const min = opts.minReclaimableBytes ?? 0;
  return composition.rows
    // a "target" with nothing to reclaim is noise: HEAD-only paths are not candidates.
    .filter((r) => r.reclaimableBytes > 0 && r.reclaimableBytes >= min)
    .sort((a, b) => b.reclaimableBytes - a.reclaimableBytes)
    .slice(0, opts.limit ?? 15);
}

/** Bytes and counts per class, so a rewrite's blast radius is not one anonymous number. */
export function classReclaim(composition: StoreComposition): { cls: PathClass; bytes: number; paths: number }[] {
  const m = new Map<PathClass, { bytes: number; paths: number }>();
  for (const r of composition.rows) {
    if (r.reclaimableBytes <= 0) continue;
    const cur = m.get(r.blobClass) ?? { bytes: 0, paths: 0 };
    cur.bytes += r.reclaimableBytes;
    cur.paths += 1;
    m.set(r.blobClass, cur);
  }
  return [...m.entries()]
    .map(([cls, v]) => ({ cls, ...v }))
    .sort((a, b) => b.bytes - a.bytes);
}

export type DurabilityRow = {
  mechanism: string;
  /** bytes the mechanism would return (its own ceiling, honest about unmeasured ones) */
  returnsBytes: number;
  measured: boolean;
  storeAfterBytes: number;
  /** bytes of ceiling left AFTER the reclaim; 0 when the mechanism does not clear it */
  headroomAfterBytes: number;
  /** days of headroom bought at the given rate; 0 when still over, null when the rate is unusable */
  daysOfHeadroom: number | null;
  /** true only when it clears the ceiling AND the headroom outlives the alarm window */
  coversAlarmWindow: boolean;
};

/**
 * WHAT A RECLAIM IS WORTH, IN DAYS — the join the two instruments never made.
 *
 * `reclaimCeilings` answers "how many bytes could this return" and `daysToCeiling`
 * (repo-growth-budget) answers "how long until the store hits the wall at this rate". Neither
 * answers the only question that decides a destructive mechanism: after the reclaim, how long
 * do I have before the wall is back? For an append-only capture that writes every night, the
 * answer is small and it is the whole argument — a rewrite that buys days is paid for with every
 * sha in the repo.
 *
 * Deliberately NOT a threshold: nothing here decides whether a term is acceptable. It reports
 * days and whether those days outlive `alarmDays` (the same window the nightly growth alarm
 * uses), so the decision stays with the operator. An unmeasured mechanism is carried through
 * with `measured: false` rather than dropped, so no reader can mistake its absence for a zero.
 */
export function reclaimDurability(input: {
  storeBytes: number;
  mechanisms: Mechanism[];
  bytesPerDay: number;
  ceilingBytes: number;
  alarmDays?: number;
}): DurabilityRow[] {
  const alarmDays = input.alarmDays ?? 90;
  const rate = input.bytesPerDay;
  return input.mechanisms.map((m) => {
    const storeAfterBytes = input.storeBytes - m.returnsBytes;
    const headroomAfterBytes = Math.max(0, input.ceilingBytes - storeAfterBytes);
    // A rate of 0 or less cannot be turned into a forecast: return null, never Infinity and
    // never 0-by-accident (0 would read as "no headroom", the opposite of the truth).
    const daysOfHeadroom =
      rate > 0 ? (headroomAfterBytes <= 0 ? 0 : headroomAfterBytes / rate) : null;
    return {
      mechanism: m.mechanism,
      returnsBytes: m.returnsBytes,
      measured: m.measured,
      storeAfterBytes,
      headroomAfterBytes,
      daysOfHeadroom,
      coversAlarmWindow:
        m.measured && daysOfHeadroom !== null && daysOfHeadroom > 0 && daysOfHeadroom >= alarmDays,
    };
  });
}

/**
 * Reclaimable bytes under one path prefix, so a SCOPED rewrite can be priced on the same terms as
 * the whole-prefix one. The blast radius of "rewrite only data/archive-analysis" is smaller than
 * "rewrite data/", and tonight's measurement turns on exactly that comparison; without this the
 * scoped number would have to be recomputed by hand and could not be re-checked.
 */
export function prefixReclaim(composition: StoreComposition, prefix: string): { bytes: number; paths: number } {
  let bytes = 0;
  let paths = 0;
  for (const r of composition.rows) {
    if (!r.path.startsWith(prefix) || r.reclaimableBytes <= 0) continue;
    bytes += r.reclaimableBytes;
    paths += 1;
  }
  return { bytes, paths };
}
