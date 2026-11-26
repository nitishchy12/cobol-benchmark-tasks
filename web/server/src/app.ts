import { existsSync } from "node:fs";
import express, { type ErrorRequestHandler } from "express";
import { getTask, isValidTaskId, listTasks } from "./tasks.js";

export class HttpError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const handleError: ErrorRequestHandler = (error, _req, res, _next) => {
  if (error instanceof HttpError) {
    res.status(error.status).json({ error: error.message });
    return;
  }
  // Express throws a URIError when :id is not valid percent-encoding.
  if (error instanceof URIError) {
    res.status(400).json({ error: "Invalid task id" });
    return;
  }
  console.error(error);
  res.status(500).json({ error: "Internal server error" });
};

export function createApp(repoRoot: string, clientDir?: string) {
  const app = express();

  app.get("/api/tasks", async (_req, res) => {
    res.json({ tasks: await listTasks(repoRoot) });
  });

  app.get("/api/tasks/:id", async (req, res) => {
    const { id } = req.params;
    if (!isValidTaskId(id)) throw new HttpError(400, "Invalid task id");
    const task = await getTask(repoRoot, id);
    if (!task) throw new HttpError(404, `Task not found: ${id}`);
    res.json(task);
  });

  app.use("/api", () => {
    throw new HttpError(404, "Not found");
  });

  if (clientDir && existsSync(clientDir)) app.use(express.static(clientDir));

  app.use(handleError);
  return app;
}
