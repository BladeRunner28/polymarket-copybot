/**
 * WHICH INBOX ROW A DECISION ON THE PAGE MUST BE WRITTEN BACK TO — card
 * `recommend-list-inbox-store-divergence` (Lane B, 2026-12-11).
 *
 * An ask can exist in TWO id-spaces at once:
 *
 *   roadmap card `X`      -> store item `apr-X`  (origin undefined: approving it CREATES a board task)
 *   inbox row  id `X`     -> store item `apr-X`  (origin "inbox": decided where it lives, no task)
 *
 * When both exist the store keys on the id, so the roadmap item wins the slot and the inbox row is
 * dropped from the rebuild. Before this module the write-back path only understood `origin: inbox`
 * items, so a decision on `apr-X` wrote `data/approvals.json` and left `data/recommendation-inbox.jsonl`
 * saying pending forever — measured 2026-12-11: `recommend.py --list --state pending` printed 1 item
 * (`fill-aware-model-inputs`, raised by this worker with `--rec-id` = the card id, exactly as the
 * intake requires) while the store carried the same ask as apr-fill-aware-model-inputs, approved at
 * 2026-12-09T15:24:07.349Z. An operator reading the list sees a decided ask and can re-decide it.
 *
 * `inboxId` is the link the intake stamps on the surviving item; `refId` remains the source id for
 * origin inbox/research items. This module is pure so the derivation is testable apart from the route.
 */

export type LinkedItem = {
  id?: string;
  origin?: string;
  refId?: string;
  inboxId?: string;
};

/** Strip the store's namespace prefix: the inbox row id is what the source file keys on. */
export function inboxRowIdFromStoreId(storeId: string): string {
  return storeId.replace(/^apr-/, "");
}

/**
 * Every `recommendation-inbox.jsonl` row id this store item's decision must be written back to.
 * Empty means: this item has no inbox source (a pure roadmap/board item, or a research row, which
 * lives in `data/research-asset-queue.json` and is handled by its own branch).
 *
 * Deliberately independent of `origin`: a linked roadmap item carries origin undefined AND an
 * `inboxId`, and its approval must still reach the inbox row or the two stores disagree forever.
 */
export function inboxRowIds(item: LinkedItem | null | undefined): string[] {
  if (!item || item.origin === "research") return [];
  const out: string[] = [];
  const push = (v: string | undefined) => {
    const s = (v ?? "").trim();
    if (s && !out.includes(s)) out.push(s);
  };
  push(item.inboxId);
  if (item.origin === "inbox") push(item.refId || inboxRowIdFromStoreId(item.id ?? ""));
  return out;
}
