import { NextRequest } from "next/server";
import { approveGuard, labelForChoice, choiceLabel, choiceVerdict, normalizeOptions } from "../../../lib/approvals-choice";
import { inboxRowIds } from "../../../lib/approvals-inbox-link";
import { readFileSync, writeFileSync, renameSync, existsSync } from "fs";
import { execFileSync } from "child_process";
import { join } from "path";

export const dynamic = "force-dynamic";

/**
 * /approvals/decide
 *
 * GET  ?id=<id>&d=approve|decline|undo   — one item, one click, from a bookmark or a phone.
 * POST (form) id=<id>&id=<id>…&d=approve|decline — bulk submit from the queue page.
 *
 * WHY A GET WITH SIDE EFFECTS: the requirement is a clickable approval that never expires, readable
 * from a bookmark, an email or a phone. A platform interaction token (Discord: ~15 min) cannot do
 * that; a plain URL against our own LAN server can. There is no nonce: the exposure is a CSRF-shaped
 * GET, mitigated by LAN-only binding, idempotency (a second click is a no-op that creates nothing)
 * and a one-click Undo on the result page. Anything stricter would break bookmarked links, which is
 * the whole point of the page.
 *
 * OPTION 3 SEMANTICS: approving does not just record an opinion, it STARTS the work —
 *   - roadmap item  -> create a medusa task (idempotency key = item id + attempt), assign, dispatch
 *   - blocked card  -> unblock the existing card and dispatch it
 * FAIL LOUD: if the CLI call fails the item stays PENDING. A recorded approval whose task was never
 * created is the exact defect class this inbox exists to kill.
 *
 * ONE DECISION PATH: GET and POST both go through decideOne(). A bulk submit that behaved even
 * slightly differently from a single click would be two implementations of one policy, and the
 * second one is always the one that rots.
 */

const STORE = join(process.cwd(), "data", "approvals.json");
const HERMES = "/Users/xsnyde2/.hermes/hermes-agent/.hermes/bin/hermes";

type Item = {
  id: string;
  lane?: string;
  status?: string;
  title?: string;
  proposal?: string;
  evidence?: string;
  revert?: string;
  source?: string;
  origin?: string;
  // Set for items rebuilt from the canonical inbox / research queue: the id of the record in the
  // SOURCE file, so a decision on the page can be written back to the store it came from.
  refId?: string;
  // The recommendation-inbox row this item was LINKED to by the intake when a roadmap card and an
  // inbox raise share one ask (same id, two id-spaces). See src/lib/approvals-inbox-link.ts.
  inboxId?: string;
  report?: string;
  blockKind?: string;
  attempt?: number;
  decidedAt?: string | null;
  decidedVia?: string | null;
  kanbanTaskId?: string | null;
  // PICK-SHAPED ASKS (2026-12-06). An ask whose answer is one of N options declares them here and
  // records the chosen key. Before this the store had nowhere to put the answer, so "PICK (a) or
  // (b)" could only be recorded as a bare APPROVED — indistinguishable from an answered question,
  // and the store is sticky, so the ask was dead-ended. See src/lib/approvals-choice.ts.
  options?: unknown;
  choice?: string | null;
};
type Store = { version?: number; updatedAt?: string; counts?: Record<string, number>; items: Item[] };
type Action = "approve" | "decline" | "undo";

type Outcome = {
  id: string;
  title: string;
  lane: string;
  ok: boolean;
  changed: boolean;
  message: string;
  warn: string;
  taskId: string | null;
  /** true when this outcome produced or released a task and a dispatch is warranted */
  needsDispatch: boolean;
};

function loadStore(): Store {
  if (!existsSync(STORE)) throw new Error(`approvals store missing at ${STORE}`);
  return JSON.parse(readFileSync(STORE, "utf8")) as Store;
}

function saveStore(store: Store): void {
  store.updatedAt = new Date().toISOString();
  store.items = store.items ?? [];
  store.counts = {
    pending: store.items.filter((i) => !i.status || i.status === "pending").length,
    approved: store.items.filter((i) => i.status === "approved").length,
    declined: store.items.filter((i) => i.status === "declined").length,
  };
  const tmp = `${STORE}.tmp`;
  writeFileSync(tmp, JSON.stringify(store, null, 2) + "\n");
  renameSync(tmp, STORE);
}

function run(args: string[]): { ok: boolean; out: string } {
  try {
    const out = execFileSync(HERMES, args, {
      encoding: "utf8",
      timeout: 180_000,
      stdio: ["ignore", "pipe", "pipe"],
    });
    return { ok: true, out: String(out).trim() };
  } catch (e) {
    const err = e as { stdout?: unknown; stderr?: unknown; message?: string };
    const detail = String(err.stderr ?? "").trim() || String(err.stdout ?? "").trim() || err.message || "unknown error";
    return { ok: false, out: detail };
  }
}

function esc(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function html(body: string): Response {
  return new Response(
    `<!doctype html><html><head><meta charset="utf-8"><title>Approval</title>
     <meta name="viewport" content="width=device-width,initial-scale=1">
     <style>
       body{background:#0a0a0a;color:#e5e5e5;font:16px/1.55 ui-sans-serif,system-ui,-apple-system,sans-serif;
            margin:0;padding:2rem;max-width:52rem}
       a{color:#7dd3fc} h1{font-size:1.25rem;margin:0 0 .25rem}
       .box{border:1px solid #262626;border-radius:.5rem;padding:1rem 1.25rem;margin:1rem 0;background:#111}
       .ok{border-color:#065f46;background:#052e2b} .bad{border-color:#991b1b;background:#2a0f0f}
       .warn{border-color:#92400e;background:#2a1c05} code{color:#a3a3a3}
       .btn{display:inline-block;margin:.5rem .5rem 0 0;padding:.5rem .9rem;border-radius:.375rem;
            text-decoration:none;font-weight:600}
       .pri{background:#059669;color:#fff} .sec{background:#262626;color:#d4d4d4}
       table{width:100%;border-collapse:collapse;margin-top:.5rem}
       td{padding:.4rem .5rem;border-bottom:1px solid #1f1f1f;vertical-align:top}
       .new{color:#6ee7b7} .fail{color:#fca5a5} .skip{color:#a3a3a3}
     </style></head><body>${body}</body></html>`,
    { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } }
  );
}

function nav(): string {
  return `<p><a href="/approvals">← back to the queue</a></p>`;
}

function taskStatus(id: string): string {
  const res = run(["kanban", "--board", "medusa", "show", id]);
  if (!res.ok) return "unknown";
  const m = res.out.match(/status:\s*([a-z_-]+)/i);
  return m ? m[1].toLowerCase() : "unknown";
}

function parseTaskId(out: string): string | null {
  try {
    const parsed = JSON.parse(out) as Record<string, unknown>;
    const cand = parsed.id ?? parsed.task_id ?? parsed.taskId;
    if (typeof cand === "string" && cand.startsWith("t_")) return cand;
  } catch {
    /* not JSON — fall through to the regex */
  }
  const m = out.match(/t_[0-9a-f]{6,}/);
  return m ? m[0] : null;
}

const RESEARCH_QUEUE = join(process.cwd(), "data", "research-asset-queue.json");
const INBOX = join(process.cwd(), "data", "recommendation-inbox.jsonl");

/**
 * Write a decision back to the store a recommendation CAME FROM.
 *
 * Without this, approving a research/inbox item on the page only moved data/approvals.json: the
 * source file kept saying "pending", so the next daily brief would re-list the same ask as awaiting
 * a call and the two stores would disagree forever. Returns '' on success, or a warning string.
 */
function persistSourceDecision(item: Item, state: "approved" | "declined" | "pending", note = "", choiceOverride?: string | null): string {
  const origin = item.origin ?? "";
  const ref = item.refId ?? "";
  // A linked roadmap item has NO refId and NO inbox origin, but it still owns an inbox row: the
  // guard below used to return here and that is precisely how the two stores drifted apart.
  if (!ref && !item.inboxId && origin !== "research" && origin !== "inbox") return "";
  const now = new Date().toISOString();
  const decidedNote = state === "pending" ? null : note || "decided via the approvals inbox";
  // The answer is recorded HERE, before item.choice is written: a pick whose source file says
  // "approved, choice: null" is exactly the dead end this module removes, and it would make the
  // producer re-advertise an answered ask. The caller passes the choice the guard accepted.
  const recordedChoice = state === "pending" ? null : choiceOverride !== undefined ? choiceOverride : (item.choice ?? null);
  try {
    if (origin === "research") {
      const raw = JSON.parse(readFileSync(RESEARCH_QUEUE, "utf8"));
      const rows: Record<string, unknown>[] = Array.isArray(raw) ? raw : raw.items ?? raw.queue ?? [];
      let hit = false;
      for (const r of rows) {
        if (r && (r as { id?: string }).id === ref) {
          (r as { approval?: unknown }).approval = {
            ...(((r as { approval?: object }).approval) ?? {}),
            state,
            decided: state === "pending" ? null : now,
            decided_note: decidedNote,
            choice: recordedChoice,
          };
          hit = true;
        }
      }
      if (!hit) return `source write skipped: ${ref} no longer in the research queue`;
      const tmp = `${RESEARCH_QUEUE}.tmp`;
      writeFileSync(tmp, JSON.stringify(raw, null, 1) + "\n");
      renameSync(tmp, RESEARCH_QUEUE);
      return "";
    }
    // A decision reaches EVERY inbox row the item came from: the source id for an origin-inbox
    // item, plus the linked row when a roadmap card and an inbox raise share the ask. One row id is
    // the common case; the loop exists so a linked item cannot silently stop at the store (that is
    // the defect card recommend-list-inbox-store-divergence measured 2026-12-11).
    const rowIds = inboxRowIds(item);
    if (!rowIds.length) return "";
    const lines = readFileSync(INBOX, "utf8").split("\n").filter((l) => l.trim());
    const hit: string[] = [];
    const outLines = lines.map((l) => {
      try {
        const r = JSON.parse(l);
        if (r && rowIds.includes(String(r.id))) {
          hit.push(String(r.id));
          r.state = state;
          r.decided = state === "pending" ? null : now;
          r.decided_note = decidedNote;
          // The chosen option travels with the decision, or the source keeps advertising an
          // approved pick with no answer in it.
          r.choice = recordedChoice;
          return JSON.stringify(r);
        }
      } catch {
        /* unparseable line: keep it verbatim */
      }
      return l;
    });
    if (!hit.length) return `source write skipped: ${rowIds.join(", ")} no longer in the inbox`;
    const tmp = `${INBOX}.tmp`;
    writeFileSync(tmp, outLines.join("\n") + "\n");
    renameSync(tmp, INBOX);
    const missed = rowIds.filter((r) => !hit.includes(r));
    return missed.length ? `source write PARTIAL: ${missed.join(", ")} not in the inbox` : "";
  } catch (e) {
    return `source write FAILED for ${ref}: ${(e as Error).message}`;
  }
}

function taskBody(item: Item, choice: string | null = null): string {
  // LANE A GUARD: an approval authorises a PROPOSAL, not an apply. Without this the generated task
  // body said nothing about it and a worker could legitimately read "approved" as "go ahead and ship".
  // The two-lane policy is instruction-enforced (a worktree isolates code, not prisma/dev.db).
  const laneGuard =
    item.lane === "A"
      ? [
          "## LANE A CONSTRAINT — PROPOSAL ONLY",
          "",
          "This approval authorises a PROPOSAL, not an apply. Write a `drafts/` document.",
          "You MUST NOT run `scripts/apply-vNN.ts`, MUST NOT write `prisma/dev.db`, and MUST NOT merge to",
          "main. The apply step belongs to the operator after he reads the proposal.",
          "",
        ].join("\n")
      : "";
  return [
    `Approved via the approvals inbox at ${new Date().toISOString()}.`,
    "",
    laneGuard,
    `## Proposal`,
    item.proposal ?? item.title ?? "(none recorded)",
    ...(labelForChoice(item, choice) ? [`\n## CHOSEN OPTION\n${labelForChoice(item, choice)}\n`] : []),
    "",
    item.evidence ? `## Evidence\n${item.evidence}\n` : "",
    item.revert ? `## Revert\n${item.revert}\n` : "",
    `## Provenance`,
    `- approvals id: \`${item.id}\``,
    `- lane: ${item.lane ?? "?"}`,
    `- source: ${item.source ?? "unknown"}`,
    `- decision: APPROVED by the operator (clicked link, no expiry)`,
  ].join("\n");
}

/**
 * Apply one decision to one item, in place. Does NOT save the store — the caller saves once so a
 * bulk submit is a single atomic write and a partial failure cannot leave the file half-decided.
 */
function decideOne(item: Item, action: Action, requestedChoice?: string | null): Outcome {
  const base = {
    id: item.id,
    title: item.title ?? item.id,
    lane: item.lane ?? "?",
    taskId: item.kanbanTaskId ?? null,
  };
  const status = item.status ?? "pending";

  // ---------- undo ----------
  if (action === "undo") {
    if (status === "pending") {
      return { ...base, ok: false, changed: false, needsDispatch: false, message: "Already pending — nothing to undo.", warn: "" };
    }
    const prevTask = item.kanbanTaskId ?? null;
    const wasCreated = item.origin !== "kanban";
    let warn = "";
    if (prevTask && wasCreated) {
      const st = taskStatus(prevTask);
      if (st === "done" || st === "archived") {
        warn = `Task ${prevTask} already finished (${st}) — nothing was stopped. Re-approving will create a NEW task.`;
      } else {
        // NOTE: `kanban block` takes the reason as a POSITIONAL (there is no --reason flag; that exists
        // only on `unblock`). Passing --reason made argparse dump top-level usage and the block silently
        // failed while the store reverted — approval undone, work still running. Verified 2026-11-11.
        let blocked = run(["kanban", "--board", "medusa", "block", prevTask, "Approval undone via approvals inbox"]);
        if (!blocked.ok) {
          run(["kanban", "--board", "medusa", "reclaim", prevTask]);
          blocked = run(["kanban", "--board", "medusa", "block", prevTask, "Approval undone via approvals inbox"]);
        }
        if (!blocked.ok) {
          warn = `Store reverted, but parking ${prevTask} FAILED: ${blocked.out} — stop it by hand (hermes kanban --board medusa reclaim ${prevTask}).`;
        }
      }
    } else if (prevTask && !wasCreated) {
      warn = `Card ${prevTask} was unblocked and may have started. Re-block it by hand if that was not intended.`;
    }
    item.status = "pending";
    item.decidedAt = null;
    item.decidedVia = null;
    // The answer goes back with the status: a pending pick holds no choice, or a re-approve would
    // silently reuse the old one.
    item.choice = null;
    // Reset the SOURCE too, or the queue it came from still reads "decided" and the item vanishes
    // from the next brief while the page shows it pending again.
    const undoWarn = persistSourceDecision(item, "pending");
    if (undoWarn) warn = warn ? `${warn} ${undoWarn}` : undoWarn;
    // Bump the attempt so a re-approve gets a FRESH idempotency key. Without this the second approve
    // returned the already-finished task and the work never restarted. Verified 2026-11-11.
    item.attempt = (item.attempt ?? 0) + 1;
    if (wasCreated) item.kanbanTaskId = null;
    return {
      ...base,
      ok: true,
      changed: true,
      needsDispatch: false,
      message: `Returned to pending.${prevTask ? ` Previous task ${prevTask}.` : ""}`,
      warn,
      taskId: null,
    };
  }

  // ---------- decline ----------
  if (action === "decline") {
    if (status !== "pending") {
      return { ...base, ok: false, changed: false, needsDispatch: false, message: `Already ${status} — not changed. Use undo first to re-decide.`, warn: "" };
    }
    item.status = "declined";
    item.decidedAt = new Date().toISOString();
    item.decidedVia = "approvals-inbox";
    const declineWarn = persistSourceDecision(item, "declined");
    return { ...base, ok: true, changed: true, needsDispatch: false, message: "Declined. No task was created.", warn: declineWarn };
  }

  // ---------- approve ----------
  if (status === "approved") {
    return {
      ...base,
      ok: false,
      changed: false,
      needsDispatch: false,
      message: `Already approved${item.kanbanTaskId ? ` — task ${item.kanbanTaskId}` : ""}. Nothing new was created.`,
      warn: "",
    };
  }

  // PICK GUARD — one rule, applied here so GET and POST cannot disagree (this is the single
  // decision path). An ask that declares options is approved only with one of them named; anything
  // else leaves the item pending and says why. Non-pick items are unaffected.
  const guard = approveGuard(item, requestedChoice);
  if (!guard.ok) {
    return {
      ...base,
      ok: false,
      changed: false,
      needsDispatch: false,
      message: guard.error,
      warn: "Nothing was recorded — the item is still pending.",
    };
  }

  let taskId: string | null = item.kanbanTaskId ?? null;
  let message = "";

  // RESEARCH / INBOX ITEMS ARE DECIDED WHERE THEY LIVE, not on the board: their producer reads its
  // own file, so creating a kanban task here would dispatch work nobody asked for AND leave the
  // source still saying "pending".
  if (item.origin === "research" || item.origin === "inbox") {
    const warn = persistSourceDecision(item, "approved", "", guard.choice);
    if (warn) {
      return { ...base, ok: false, changed: false, needsDispatch: false, message: "SOURCE WRITE FAILED — item left pending, nothing recorded.", warn };
    }
    item.status = "approved";
    item.decidedAt = new Date().toISOString();
    item.decidedVia = "approvals-inbox";
    item.choice = guard.choice;
    return {
      ...base,
      ok: true,
      changed: true,
      needsDispatch: false,
      message:
        `Approved${choiceLabel(item) ? ` (${choiceLabel(item)})` : ""} and recorded in ` +
        `${item.origin === "research" ? "the research queue" : "the recommendation inbox"}. No board task created.`,
      warn: "",
      taskId: null,
    };
  }

  if (item.origin === "kanban") {
    if (!taskId) {
      return { ...base, ok: false, changed: false, needsDispatch: false, message: "Board-sourced item carries no task id — refusing to guess.", warn: "" };
    }
    const res = run(["kanban", "--board", "medusa", "unblock", taskId, "--reason", "Approved via approvals inbox"]);
    if (!res.ok) {
      return { ...base, ok: false, changed: false, needsDispatch: false, message: "UNBLOCK FAILED — item left pending, nothing recorded.", warn: res.out };
    }
    message = `Unblocked board card ${taskId}.`;
  } else {
    const res = run([
      "kanban", "--board", "medusa", "create", item.title ?? item.id,
      "--body", taskBody(item, guard.choice),
      "--assignee", "default",
      "--idempotency-key", `approvals:${item.id}:a${item.attempt ?? 0}`,
      "--json",
    ]);
    if (!res.ok) {
      return { ...base, ok: false, changed: false, needsDispatch: false, message: "TASK CREATION FAILED — item left pending, nothing recorded.", warn: res.out };
    }
    taskId = parseTaskId(res.out) ?? taskId;
    message = `Created and assigned board task${taskId ? ` ${taskId}` : ""}.`;
  }

  item.status = "approved";
  item.decidedAt = new Date().toISOString();
  item.decidedVia = "approvals-inbox";
  item.choice = guard.choice;
  item.kanbanTaskId = taskId;
  // A roadmap item that SHARES an ask with an inbox row still owns that row (card
  // recommend-list-inbox-store-divergence). Called only after the task exists: a decision that
  // failed to start its work must not be recorded in the source either.
  const linkedWarn = persistSourceDecision(item, "approved", "", guard.choice);
  return { ...base, ok: true, changed: true, needsDispatch: true, message, warn: linkedWarn, taskId };
}

function dispatch(times: number): { ok: boolean; out: string } {
  return run(["kanban", "--board", "medusa", "dispatch", "--max", String(Math.max(1, Math.min(times, 12)))]);
}

// ---------------------------------------------------------------------------------------------
// GET — one item, one click
// ---------------------------------------------------------------------------------------------
export async function GET(req: NextRequest): Promise<Response> {
  const id = req.nextUrl.searchParams.get("id") ?? "";
  const action = req.nextUrl.searchParams.get("d") ?? "";
  // `o=` names the chosen option for a pick-shaped ask. Ignored for every other item.
  const choice = req.nextUrl.searchParams.get("o");

  let store: Store;
  try {
    store = loadStore();
  } catch (e) {
    return html(
      `<h1>Store unavailable</h1><div class="box bad">${esc((e as Error).message)}</div>
       <p>Nothing was changed. Run <code>python3 scripts/approvals-intake.py</code>.</p>${nav()}`
    );
  }

  const item = store.items.find((i) => i.id === id);
  if (!id || !item) {
    return html(`<h1>Unknown approval id</h1><div class="box bad">No item matches <code>${esc(id)}</code>.</div>${nav()}`);
  }
  if (!["approve", "decline", "undo"].includes(action)) {
    return html(
      `<h1>Unknown action</h1><div class="box bad">Expected <code>d=approve</code>, <code>d=decline</code> or <code>d=undo</code>; got <code>${esc(action)}</code>.</div>${nav()}`
    );
  }

  const out = decideOne(item, action as Action, choice);
  if (out.changed) saveStore(store);

  const pickNote = (() => {
    const v = choiceVerdict(item);
    if (v.kind === "not-a-pick") return "";
    const opts = normalizeOptions(item.options)
      .map((o) => `<li><a href="/approvals/decide?id=${encodeURIComponent(item.id)}&d=approve&o=${encodeURIComponent(o.key)}">approve ${esc(o.key)}</a> — ${esc(o.label)}</li>`)
      .join("");
    return `<div class="box ${v.kind === "pick-missing" ? "warn" : ""}"><b>This ask is a PICK (${v.kind}).</b>
      <ul>${opts}</ul></div>`;
  })();

  const head = `<h1>${esc(out.title)}</h1><p><code>${esc(out.id)}</code> · lane ${esc(out.lane)} · ${esc(item.source ?? "")}</p>`;
  const cls = out.ok ? "ok" : "warn";
  const dispNote = out.needsDispatch
    ? (() => {
        const d = dispatch(1);
        return d.ok
          ? `<div class="box ok"><b>Dispatched.</b><pre>${esc(d.out.slice(0, 1200))}</pre></div>`
          : `<div class="box warn">Approval recorded and task exists, but dispatch FAILED — it will start on the next dispatcher tick.<pre>${esc(d.out)}</pre></div>`;
      })()
    : "";
  const undoLink = out.changed
    ? `<a class="btn sec" href="/approvals/decide?id=${encodeURIComponent(out.id)}&d=undo">undo</a>`
    : "";

  return html(
    `${head}${pickNote}<div class="box ${cls}">${out.ok ? "<b>" : "<b>No change.</b> "}${esc(out.message)}</div>
     ${out.warn ? `<div class="box warn">${esc(out.warn)}</div>` : ""}${dispNote}${undoLink}${nav()}`
  );
}

// ---------------------------------------------------------------------------------------------
// POST — bulk submit (multi-select on the queue page)
// ---------------------------------------------------------------------------------------------
export async function POST(req: NextRequest): Promise<Response> {
  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return html(`<h1>Bad form</h1><div class="box bad">Could not read the submitted form.</div>${nav()}`);
  }

  const ids = form.getAll("id").map((v) => String(v)).filter(Boolean);
  const action = String(form.get("d") ?? "");

  if (!["approve", "decline"].includes(action)) {
    return html(
      `<h1>Unknown bulk action</h1><div class="box bad">Bulk submit accepts <code>approve</code> or <code>decline</code>; got <code>${esc(action)}</code>.
       Undo stays single-item on purpose — un-blocking a batch of tasks in one unverified click is not a feature.</div>${nav()}`
    );
  }
  if (ids.length === 0) {
    return html(`<h1>Nothing selected</h1><div class="box warn">Tick at least one item on the queue page, then submit.</div>${nav()}`);
  }

  let store: Store;
  try {
    store = loadStore();
  } catch (e) {
    return html(
      `<h1>Store unavailable</h1><div class="box bad">${esc((e as Error).message)}</div>
       <p>Nothing was changed.</p>${nav()}`
    );
  }

  const byId = new Map(store.items.map((i) => [i.id, i]));
  const outcomes: Outcome[] = [];

  for (const id of ids) {
    const item = byId.get(id);
    if (!item) {
      outcomes.push({
        id, title: id, lane: "?", ok: false, changed: false, needsDispatch: false,
        message: "Unknown id — not in the store (it may have been retired by the intake).", warn: "", taskId: null,
      });
      continue;
    }
    outcomes.push(decideOne(item, action as Action));
  }

  // ONE atomic write for the whole batch: a partial failure must not leave the file half-decided.
  const changed = outcomes.filter((o) => o.changed);
  if (changed.length > 0) saveStore(store);

  const dispensable = outcomes.filter((o) => o.needsDispatch).length;
  let dispNote = "";
  if (dispensable > 0) {
    const d = dispatch(dispensable);
    dispNote = d.ok
      ? `<div class="box ok"><b>Dispatched ${dispensable}.</b><pre>${esc(d.out.slice(0, 1200))}</pre></div>`
      : `<div class="box warn">Decisions recorded and tasks exist, but dispatch FAILED — they will start on the next dispatcher tick.<pre>${esc(d.out)}</pre></div>`;
  }

  const failed = outcomes.filter((o) => !o.ok);
  const verb = action === "approve" ? "Approved" : "Declined";
  const header =
    failed.length === 0
      ? `<div class="box ok"><b>${verb} ${changed.length} of ${outcomes.length}.</b> Every selected item was decided.</div>`
      : `<div class="box warn"><b>${verb} ${changed.length} of ${outcomes.length}.</b>
         ${failed.length} could not be decided and ${failed.length === 1 ? "is" : "are"} unchanged — listed below with the reason.
         A partial batch is reported as partial, never as done.</div>`;

  const rows = outcomes
    .map((o) => {
      const cls = !o.ok ? "fail" : o.changed ? "new" : "skip";
      const undo = o.changed && o.taskId
        ? ` <a href="/approvals/decide?id=${encodeURIComponent(o.id)}&d=undo">undo</a>`
        : o.changed
          ? ` <a href="/approvals/decide?id=${encodeURIComponent(o.id)}&d=undo">undo</a>`
          : "";
      return `<tr><td class="${cls}">${o.ok ? (o.changed ? "✓" : "·") : "✕"}</td>
        <td><code>${esc(o.id)}</code><br><span class="${cls}">${esc(o.title)}</span></td>
        <td>${esc(o.message)}${o.warn ? `<br><span class="fail">${esc(o.warn)}</span>` : ""}${undo}</td></tr>`;
    })
    .join("");

  return html(
    `<h1>Bulk ${action}</h1><p>${outcomes.length} selected · ${changed.length} decided · ${failed.length} unchanged</p>
     ${header}${dispNote}
     <table>${rows}</table>${nav()}`
  );
}
