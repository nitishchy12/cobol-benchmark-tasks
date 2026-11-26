import { cpSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import request from "supertest";
import { describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";

const repoRoot = path.resolve(import.meta.dirname, "../../..");
const app = createApp(repoRoot);

describe("GET /api/tasks", () => {
  it("lists both tasks sorted by id with summary fields only", async () => {
    const res = await request(app).get("/api/tasks").expect(200);
    expect(res.body).toEqual({
      tasks: [
        {
          id: "cobol-persist-balance",
          title: "Persist the COBOL account balance to a file",
          type: "language-driven",
          difficulty: "medium",
        },
        {
          id: "fix-teller-balance-errors",
          title: "Fix teller balance errors in a COBOL account program",
          type: "outcome-driven",
          difficulty: "medium",
        },
      ],
    });
  });
});

describe("GET /api/tasks/:id", () => {
  it("returns the task details and results", async () => {
    const res = await request(app).get("/api/tasks/cobol-persist-balance").expect(200);
    const task = res.body;
    expect(task.id).toBe("cobol-persist-balance");
    expect(task.title).toBe("Persist the COBOL account balance to a file");
    expect(task.type).toBe("language-driven");
    expect(task.difficulty).toBe("medium");
    expect(task.statement.startsWith("# ")).toBe(true);
    expect(task.difficultyNote).toMatch(/GnuCOBOL/);
    expect(task.environment).toMatch(/Ubuntu 24.04/);
    expect(task.results.modes.oracle.result).toBe("PASS");
    expect(task.results.harbor.oracle.expectedReward).toBe(1);
    expect(task.results.solverTrial).toMatchObject({ attempts: 1, toolCalls: 9 });
  });

  it("reports every mutant as failing the grader", async () => {
    const expectedCounts = { "cobol-persist-balance": 6, "fix-teller-balance-errors": 5 };
    for (const [id, count] of Object.entries(expectedCounts)) {
      const { mutants } = (await request(app).get(`/api/tasks/${id}`).expect(200)).body.results;
      expect(Object.keys(mutants)).toHaveLength(count);
      for (const mutant of Object.values(mutants) as { result: string }[]) {
        expect(mutant.result).toBe("FAIL");
      }
    }
  });

  it("returns 404 for an unknown id", async () => {
    const res = await request(app).get("/api/tasks/no-such-task").expect(404);
    expect(res.body).toEqual({ error: "Task not found: no-such-task" });
  });

  it.each(["..%2Fsecret", "Bad_ID", "%E0"])("returns 400 for invalid id %s", async (id) => {
    const res = await request(app).get(`/api/tasks/${id}`).expect(400);
    expect(res.body).toEqual({ error: "Invalid task id" });
  });

  it("returns null results when results.json is missing", async () => {
    const tempRoot = mkdtempSync(path.join(tmpdir(), "task-page-"));
    const id = "cobol-persist-balance";
    cpSync(path.join(repoRoot, "tasks", id), path.join(tempRoot, "tasks", id), { recursive: true });
    try {
      const res = await request(createApp(tempRoot)).get(`/api/tasks/${id}`).expect(200);
      expect(res.body.title).toBe("Persist the COBOL account balance to a file");
      expect(res.body.results).toBeNull();
    } finally {
      rmSync(tempRoot, { recursive: true, force: true });
    }
  });
});

describe("other /api paths", () => {
  it("returns a JSON 404", async () => {
    const res = await request(app).get("/api/unknown").expect(404);
    expect(res.body).toEqual({ error: "Not found" });
  });
});
