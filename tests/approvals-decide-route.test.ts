/**
 * THE ROUTE ITSELF, NOT THE RULE — card t_d0a19fb8 (selftest, 2026-12-06).
 *
 * tests/approvals-choice.test.ts pins `approveGuard` (the pure rule). It cannot tell whether
 * /approvals/decide actually APPLIES that rule: the route reads `o=` off the query string, calls the
 * guard BEFORE it mutates anything, and saves the store only when the outcome changed. A wiring bug
 * there — guard called with the wrong argument, or called after the create — would record an
 * approval for a question with no answer while every unit test stayed green. That is the exact
 * defect class the pick guard was added for, so this test drives the real GET handler with the
 * hermes CLI mocked and asserts on the STORE BYTES, not just the response HTML.
 *
 * The refused arms assert `execFileSync` was NEVER called: "nothing was recorded" has to mean no
 * board task was created, not just that the page said so.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { mkdtempSync, writeFileSync, readFileSync, mkdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const execMock = vi.fn();

vi.mock("child_process", () => ({
  execFileSync: (...args: unknown[]) => execMock(...args),
  // the route imports only execFileSync, but a partial mock must not break other importers
  exec: vi.fn(),
  spawn: vi.fn(),
}));

type StoreItem = {
  id: string;
  lane?: string;
  status?: string;
  title?: string;
  proposal?: string;
  source?: string;
  options?: unknown;
  choice?: string | null;
  kanbanTaskId?: string | null;
  decidedAt?: string | null;
};

const OPTIONS = ["a|alpha", "b|beta"];

function store(items: StoreItem[]) {
  return { version: 1, updatedAt: null, counts: {}, items };
}

const PENDING_PICK: StoreItem = {
  id: "apr-route-pick",
  lane: "B",
  status: "pending",
  title: "PICK (a) or (b) — throwaway fixture",
  proposal: "fixture: declares options",
  source: "selftest",
  options: OPTIONS,
  choice: null,
  kanbanTaskId: null,
};

const PENDING_PLAIN: StoreItem = {
  id: "apr-route-plain",
  lane: "B",
  status: "pending",
  title: "a plain proposal with no options",
  proposal: "fixture: no options",
  source: "selftest",
  options: undefined,
  choice: null,
  kanbanTaskId: null,
};

let dir = "";
let cwd = "";

function write(items: StoreItem[]) {
  mkdirSync(join(dir, "data"), { recursive: true });
  writeFileSync(join(dir, "data", "approvals.json"), JSON.stringify(store(items), null, 2) + "\n");
}

function readItems(): StoreItem[] {
  return JSON.parse(readFileSync(join(dir, "data", "approvals.json"), "utf8")).items as StoreItem[];
}

/** Import the route handler AFTER chdir: STORE is resolved from process.cwd() at module load. */
async function handler() {
  vi.resetModules();
  const mod = await import("../src/app/approvals/decide/route");
  const { NextRequest } = await import("next/server");
  return async (query: string) => {
    const res = await mod.GET(new NextRequest(`http://localhost:3013/approvals/decide?${query}`));
    return { status: res.status, html: await res.text() };
  };
}

beforeEach(() => {
  dir = mkdtempSync(join(tmpdir(), "aproute-"));
  cwd = process.cwd();
  process.chdir(dir);
  execMock.mockReset();
  execMock.mockImplementation((_bin: string, args: string[]) => {
    if (args.includes("create")) return '{"id":"t_feedface"}';
    return "";
  });
});

afterEach(() => {
  process.chdir(cwd);
  rmSync(dir, { recursive: true, force: true });
});

describe("GET /approvals/decide — the pick guard is applied by the route, not just the rule", () => {
  it("REFUSES a pick approval with no option, leaves the store pending, and creates no task", async () => {
    write([PENDING_PICK]);
    const get = await handler();

    const { html } = await get("id=apr-route-pick&d=approve");

    expect(html).toContain("PICK REQUIRED");
    expect(html).toContain("a, b");
    expect(html).toContain("still pending");
    // The store is the evidence, not the page.
    const [item] = readItems();
    expect(item.status).toBe("pending");
    expect(item.choice ?? null).toBeNull();
    expect(item.kanbanTaskId ?? null).toBeNull();
    expect(execMock).not.toHaveBeenCalled();
  });

  it("REFUSES an option key the ask does not declare, and still creates nothing", async () => {
    write([PENDING_PICK]);
    const get = await handler();

    const { html } = await get("id=apr-route-pick&d=approve&o=zzz");

    expect(html).toContain("UNKNOWN OPTION &quot;zzz&quot;");
    const [item] = readItems();
    expect(item.status).toBe("pending");
    expect(item.choice ?? null).toBeNull();
    expect(execMock).not.toHaveBeenCalled();
  });

  it("ACCEPTS a declared option and records the KEY in the store, binding the task to it", async () => {
    write([PENDING_PICK]);
    const get = await handler();

    await get("id=apr-route-pick&d=approve&o=b");

    const [item] = readItems();
    expect(item.status).toBe("approved");
    expect(item.choice).toBe("b");
    expect(item.kanbanTaskId).toBe("t_feedface");
    const create = execMock.mock.calls.find(([, args]) => (args as string[]).includes("create"));
    expect(create, "no kanban create was issued for an accepted pick").toBeDefined();
    // The chosen answer travels into the task body, or the worker gets a pick with no answer.
    const bodyIdx = (create![1] as string[]).indexOf("--body");
    expect((create![1] as string[])[bodyIdx + 1]).toContain("b — beta");
  });

  it("leaves a non-pick alone: approved as before, choice null, task created", async () => {
    write([PENDING_PLAIN]);
    const get = await handler();

    await get("id=apr-route-plain&d=approve");

    const [item] = readItems();
    expect(item.status).toBe("approved");
    expect(item.choice ?? null).toBeNull();
    expect(item.kanbanTaskId).toBe("t_feedface");
    const bodyIdx = (execMock.mock.calls.find(([, args]) => (args as string[]).includes("create"))![1] as string[]).indexOf("--body");
    expect((execMock.mock.calls.find(([, args]) => (args as string[]).includes("create"))![1] as string[])[bodyIdx + 1]).not.toContain("CHOSEN OPTION");
  });

  it("a second click on the same pick does not silently re-approve with a different answer", async () => {
    write([PENDING_PICK]);
    const get = await handler();

    await get("id=apr-route-pick&d=approve&o=a");
    const { html } = await get("id=apr-route-pick&d=approve&o=b");

    expect(html).toContain("Already approved");
    const [item] = readItems();
    expect(item.choice).toBe("a");
  });

  it("UNDO returns the pick to pending and clears the answer, so a re-approve cannot reuse it", async () => {
    write([PENDING_PICK]);
    const get = await handler();

    await get("id=apr-route-pick&d=approve&o=a");
    await get("id=apr-route-pick&d=undo");

    const [item] = readItems();
    expect(item.status).toBe("pending");
    expect(item.choice ?? null).toBeNull();
    expect(item.kanbanTaskId ?? null).toBeNull();
  });

  it("a research/inbox pick writes the CHOSEN KEY back to the source file, not just to the store", async () => {
    const inboxItem = { ...PENDING_PICK, id: "rec-pick-1", origin: "inbox", refId: "rec-pick-1" };
    write([inboxItem]);
    writeFileSync(
      join(dir, "data", "recommendation-inbox.jsonl"),
      JSON.stringify({ id: "rec-pick-1", state: "pending", title: "PICK (a) or (b)" }) + "\n"
    );
    const get = await handler();

    await get("id=rec-pick-1&d=approve&o=b");

    const line = JSON.parse(readFileSync(join(dir, "data", "recommendation-inbox.jsonl"), "utf8").trim());
    expect(line.state).toBe("approved");
    expect(line.choice).toBe("b");
    const [item] = readItems();
    expect(item.choice).toBe("b");
    // Decided where it lives: no board task, no dispatch.
    expect(execMock).not.toHaveBeenCalled();
  });
});
