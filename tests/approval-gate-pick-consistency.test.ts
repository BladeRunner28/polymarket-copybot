/**
 * ONE RULE, TWO IMPLEMENTATIONS — this test pins them to each other.
 *
 * The pick rule lives twice on purpose: src/lib/approvals-choice.ts (what the page and the decide
 * route use) and scripts/cron-gates/approval-queue-signature.py (what the digest and the 30-min
 * alert job read). A second implementation of one policy is the one that always rots, so this test
 * runs the REAL gate over a fixture roadmap+store and asserts every card's printed state equals the
 * verdict the TypeScript module gives for the same item.
 *
 * The fixture is the measured defect itself plus its controls: an approved pick with no choice, an
 * approved pick with a choice, a pending pick, a one-option ask (not a pick), a rotten choice, and
 * a plain approved item that must not change behaviour.
 */
import { describe, it, expect } from "vitest";
import { execFileSync } from "node:child_process";
import { mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { choiceVerdict } from "../src/lib/approvals-choice";

const ROOT = resolve(__dirname, "..");
const GATE = join(ROOT, "scripts", "cron-gates", "approval-queue-signature.py");

const opts = ["a|one", "b|two"];

const STORE_ITEMS = [
  { id: "apr-pick-blank", status: "approved", decidedAt: "2026-12-03T10:00:00Z", options: opts, choice: null },
  { id: "apr-pick-chosen", status: "approved", decidedAt: "2026-12-03T11:00:00Z", options: opts, choice: "b" },
  { id: "apr-pick-open", status: "pending", options: opts },
  { id: "apr-pick-rot", status: "approved", decidedAt: "2026-12-03T12:00:00Z", options: opts, choice: "zz" },
  { id: "apr-single", status: "approved", decidedAt: "2026-12-03T13:00:00Z", options: ["a|only"] },
  { id: "apr-plain", status: "approved", decidedAt: "2026-12-03T14:00:00Z" },
  { id: "apr-declined-pick", status: "declined", decidedAt: "2026-12-03T15:00:00Z", options: opts },
];

const card = (id: string) => ({
  id: id.replace(/^apr-/, ""),
  title: `card ${id}`,
  column: "Backlog",
  tags: ["awaiting-approval"],
  note: "",
});

function runGate(): Map<string, string> {
  const dir = mkdtempSync(join(tmpdir(), "apgate-"));
  try {
    const roadmap = join(dir, "roadmap.json");
    const store = join(dir, "approvals.json");
    writeFileSync(roadmap, JSON.stringify({ columns: ["Backlog", "Done"], cards: STORE_ITEMS.map((i) => card(i.id)) }));
    writeFileSync(store, JSON.stringify({ version: 1, items: STORE_ITEMS, excluded: [], retired: [] }));
    const out = execFileSync("python3", [GATE], {
      encoding: "utf8",
      env: { ...process.env, APPROVAL_QUEUE_CARD: roadmap, APPROVAL_QUEUE_STORE: store },
    });
    const rows = new Map<string, string>();
    for (const line of out.split("\n")) {
      if (!line.trim()) continue;
      const [state, id] = line.split(" | ");
      rows.set(id.trim(), state.trim());
    }
    return rows;
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function expectedState(item: (typeof STORE_ITEMS)[number]): string {
  const v = choiceVerdict(item);
  const day = String(item.decidedAt ?? "").slice(0, 10);
  if (v.kind === "pick-missing") return `PICK-MISSING:${day}`;
  if (v.kind === "pick-invalid") return `PICK-INVALID:${day}`;
  const status = String(item.status ?? "pending");
  if (status === "approved") return `APPROVED:${day}`;
  if (status === "declined") return "DECLINED";
  return "PENDING";
}

describe("the gate and src/lib/approvals-choice.ts agree on every pick state", () => {
  it("prints exactly the state the TypeScript rule gives, for every fixture item", () => {
    const rows = runGate();
    for (const item of STORE_ITEMS) {
      const id = item.id.replace(/^apr-/, "");
      expect(rows.get(id), `card ${id} was not printed by the gate`).toBeDefined();
      expect(rows.get(id), `card ${id}: gate vs lib disagree`).toBe(expectedState(item));
    }
  });

  it("the blank pick does NOT print as APPROVED (the measured dead end)", () => {
    const rows = runGate();
    expect(rows.get("pick-blank")).toBe("PICK-MISSING:2026-12-03");
    expect(rows.get("pick-blank")).not.toContain("APPROVED");
  });

  it("controls are unchanged: a chosen pick is APPROVED, a plain item is APPROVED", () => {
    const rows = runGate();
    expect(rows.get("pick-chosen")).toBe("APPROVED:2026-12-03");
    expect(rows.get("single")).toBe("APPROVED:2026-12-03");
    expect(rows.get("plain")).toBe("APPROVED:2026-12-03");
  });

  it("a rotten choice is PICK-INVALID on both sides", () => {
    expect(runGate().get("pick-rot")).toBe("PICK-INVALID:2026-12-03");
  });
});
