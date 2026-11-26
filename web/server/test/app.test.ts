import path from "node:path";
import request from "supertest";
import { describe, expect, it } from "vitest";
import { createApp } from "../src/app.js";

// The tests read the real tasks/ and results/ in this repo, so they also
// catch a task.toml that is missing a field the page needs.
const repoRoot = path.resolve(import.meta.dirname, "../../..");
const app = createApp(repoRoot);

describe("GET /api/tasks", () => {
  it("lists every task with the fields the list view uses", async () => {
    const response = await request(app).get("/api/tasks").expect(200);
    const { tasks } = response.body;

    expect(Array.isArray(tasks)).toBe(true);
    expect(tasks.length).toBeGreaterThanOrEqual(2);
    for (const task of tasks) {
      expect(Object.keys(task).sort()).toEqual(["difficulty", "id", "title", "type"]);
      expect(task.title).toBeTruthy();
      expect(["language-driven", "outcome-driven"]).toContain(task.type);
    }
  });

  it("sorts tasks by id", async () => {
    const { tasks } = (await request(app).get("/api/tasks").expect(200)).body;
    const ids = tasks.map((task: { id: string }) => task.id);
    expect(ids).toEqual([...ids].sort());
  });
});

describe("GET /api/tasks/:id", () => {
  it("returns the statement and difficulty for a known task", async () => {
    const { tasks } = (await request(app).get("/api/tasks").expect(200)).body;
    const { id } = tasks[0];
    const task = (await request(app).get(`/api/tasks/${id}`).expect(200)).body;

    expect(task.id).toBe(id);
    expect(task.statement).toContain("#");
    expect(task.statement.length).toBeGreaterThan(200);
    expect(task.difficultyNote.length).toBeGreaterThan(50);
    expect(task.environment).toBeTruthy();
    expect(Array.isArray(task.tags)).toBe(true);
    expect(task.expertMinutes).toBeGreaterThan(0);
    expect(task.juniorMinutes).toBeGreaterThan(0);
  });

  it("reports verification results when results.json has an entry", async () => {
    const task = (await request(app).get("/api/tasks/cobol-persist-balance").expect(200)).body;
    expect(task.results.modes.oracle.result).toBe("PASS");
    expect(task.results.modes.noop.result).toBe("FAIL");
    expect(task.results.harbor.oracle.reward).toBe(1);
    expect(task.results.harbor.nop.reward).toBe(0);
    expect(task.results.solverTrial.attempts).toBe(1);
  });

  it("rejects an id that is not a task id with 400", async () => {
    const response = await request(app).get("/api/tasks/..%2Fetc").expect(400);
    expect(response.body).toEqual({ error: "Invalid task id" });
  });

  it("returns 404 for an unknown task", async () => {
    const response = await request(app).get("/api/tasks/no-such-task").expect(404);
    expect(response.body).toEqual({ error: "Task not found: no-such-task" });
  });

  it("returns 404 JSON for any other api path", async () => {
    const response = await request(app).get("/api/nope").expect(404);
    expect(response.body).toEqual({ error: "Not found" });
  });
});
