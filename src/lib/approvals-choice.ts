/**
 * Pick-shaped approvals — an ask whose answer is one of N options.
 *
 * Card `approval-pick-cannot-be-answered` (2026-12-06, Lane B instrument repair).
 *
 * THE DEFECT, MEASURED. The approvals page renders exactly one `✓ Approve` link per item, and
 * `data/approvals.json` has no field that can hold a chosen option (all 91 approved items carry
 * status/decidedAt/decidedVia and nothing else). An ask whose title says "PICK (a) or (b)" is
 * therefore recorded as APPROVED — indistinguishable from an answered question — and because the
 * store is sticky by design ("a decided item is never reopened"), that ask is dead-ended: the page
 * shows it decided, the gate prints `APPROVED:<date>`, and the operator never sees it again while
 * the work it gates stays unstarted. Two live items are in that state at 2026-12-06 (`measured`,
 * population = the 113 store items, level = one item, clock = decidedAt):
 *   - apr-repo-growth-budget-vs-irreducible-tape (approved 2026-11-29, offers a1/a2/a3)
 *   - apr-rec-3484cc78bf32 (approved 2026-12-03, "PICK (a) or (b)")
 *
 * WHAT THIS MODULE IS. One pure classifier both surfaces use, so "is this ask answered?" has a
 * single answer:
 *   - the page (src/app/approvals) refuses to record an approval that does not name an option,
 *     and renders one button per declared option;
 *   - the cron gate (scripts/cron-gates/approval-queue-signature.py) prints a pick that was
 *     approved without a choice as PICK-MISSING instead of APPROVED, so it keeps appearing in the
 *     digest and on the alert job until it is actually answered;
 *   - `scripts/recommend.py --option` is how a producer declares options in the first place.
 *
 * WHAT IT IS NOT. It does not choose an option, does not re-open anything, and changes no rule,
 * size, threshold or gate. An item with no declared options is untouched (`not-a-pick`) — this is
 * opt-in by the producer, deliberately: inferring "there is a pick here" from prose would guess.
 */

export interface ChoiceOption {
  /** Stable token recorded in the store, e.g. "a" — what a decision names. */
  key: string;
  /** Human label shown on the button. */
  label: string;
}

export type ChoiceVerdict =
  | { kind: "not-a-pick" }
  /** Pending, with options: may be approved, but only with a choice. */
  | { kind: "pick-open"; options: ChoiceOption[] }
  /** Approved and the recorded choice is one of the declared options. */
  | { kind: "pick-decided"; options: ChoiceOption[]; choice: string }
  /** Approved with NO chosen option — the dead end this module exists to make visible. */
  | { kind: "pick-missing"; options: ChoiceOption[] }
  /** A choice is recorded but it is not among the declared options (store edited by hand/rot). */
  | { kind: "pick-invalid"; options: ChoiceOption[]; choice: string };

export interface ChoiceItem {
  status?: string | null;
  options?: unknown;
  choice?: unknown;
}

/** Minimum number of options for an ask to be a pick. One option is just a proposal. */
export const MIN_PICK_OPTIONS = 2;

/**
 * Accepts `["a", "b"]` (key = label), `[{key,label}]`, or `["a|some label"]` — the form
 * `recommend.py --option "a|some label"` writes. Anything else is dropped rather than guessed;
 * a malformed option list must not silently become "no options" and let a pick through, so the
 * caller compares `normalizeOptions(raw).length` with `Array.isArray(raw) ? raw.length : 0` in
 * `choiceVerdict` and treats a mismatch as a pick with no options (missing, never approved).
 */
export function normalizeOptions(raw: unknown): ChoiceOption[] {
  if (!Array.isArray(raw)) return [];
  const out: ChoiceOption[] = [];
  const seen = new Set<string>();
  for (const entry of raw) {
    let key = "";
    let label = "";
    if (typeof entry === "string") {
      const s = entry.trim();
      if (!s) continue;
      const bar = s.indexOf("|");
      if (bar > 0) {
        key = s.slice(0, bar).trim();
        label = s.slice(bar + 1).trim();
      } else {
        key = s;
        label = s;
      }
    } else if (entry && typeof entry === "object") {
      const o = entry as { key?: unknown; label?: unknown };
      key = typeof o.key === "string" ? o.key.trim() : "";
      label = typeof o.label === "string" ? o.label.trim() : "";
      if (!label) label = key;
    }
    if (!key || seen.has(key)) continue;
    seen.add(key);
    out.push({ key, label: label || key });
  }
  return out;
}

/** True when the item declares at least two options — i.e. its answer is a choice, not a yes/no. */
export function isPick(item: ChoiceItem): boolean {
  return normalizeOptions(item.options).length >= MIN_PICK_OPTIONS;
}

export function choiceVerdict(item: ChoiceItem): ChoiceVerdict {
  const options = normalizeOptions(item.options);
  if (options.length < MIN_PICK_OPTIONS) return { kind: "not-a-pick" };
  const status = String(item.status ?? "pending");
  if (status === "declined") return { kind: "not-a-pick" };
  const choice = typeof item.choice === "string" ? item.choice.trim() : "";
  if (status !== "approved") return { kind: "pick-open", options };
  if (!choice) return { kind: "pick-missing", options };
  if (!options.some((o) => o.key === choice)) return { kind: "pick-invalid", options, choice };
  return { kind: "pick-decided", options, choice };
}

export type ApproveGuard =
  | { ok: true; choice: string | null }
  | { ok: false; error: string };

/**
 * The rule the decide route applies before it records an approval. A non-pick is approved exactly
 * as before (choice null); a pick is approved ONLY with one of its declared keys, so the store can
 * never again hold "approved" for a question that has no answer.
 */
export function approveGuard(item: ChoiceItem, requested?: string | null): ApproveGuard {
  if (!isPick(item)) return { ok: true, choice: null };
  const options = normalizeOptions(item.options);
  const wanted = String(requested ?? "").trim();
  const keys = options.map((o) => o.key).join(", ");
  if (!wanted) {
    return {
      ok: false,
      error:
        `PICK REQUIRED — this ask has ${options.length} options (${keys}) and approving it without ` +
        `naming one records "yes" to a question with no answer. Re-open it with d=approve&o=<key>.`,
    };
  }
  if (!options.some((o) => o.key === wanted)) {
    return {
      ok: false,
      error: `UNKNOWN OPTION "${wanted}" — this ask accepts ${keys}. Nothing was recorded.`,
    };
  }
  return { ok: true, choice: wanted };
}

/**
 * "a — raise the budget to 62 MB/day" — label for a choice that is ABOUT TO BE recorded.
 *
 * taskBody() runs before the store is written (an approved item whose task never got created must
 * stay pending), so the item it is handed still says `pending` with `choice: null`. Reading the
 * label off the ITEM there printed no CHOSEN OPTION at all — the operator picked (a) and the worker
 * was handed a pick with no answer. Verified 2026-12-06, card t_d0a19fb8.
 */
export function labelForChoice(item: ChoiceItem, choice: string | null | undefined): string | null {
  const key = typeof choice === "string" ? choice.trim() : "";
  if (!key) return null;
  const opt = normalizeOptions(item.options).find((o) => o.key === key);
  if (!opt) return null;
  return opt.label === opt.key ? opt.key : `${opt.key} — ${opt.label}`;
}

/** "a — raise the budget to 62 MB/day" — the label a decided pick prints so the answer is readable. */
export function choiceLabel(item: ChoiceItem): string | null {
  const v = choiceVerdict(item);
  if (v.kind !== "pick-decided") return null;
  return labelForChoice(item, v.choice);
}
