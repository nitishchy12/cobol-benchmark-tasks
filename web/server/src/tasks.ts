import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { parse } from "smol-toml";

const TASK_ID_PATTERN = /^[a-z0-9][a-z0-9-]*$/;

export function isValidTaskId(id: string): boolean {
  return TASK_ID_PATTERN.test(id);
}

interface TaskMetadata {
  title: string;
  type: string;
  category: string;
  difficulty: string;
  tags: string[];
  environment: string;
  difficulty_note: string;
  expert_time_estimate_min: number;
  junior_time_estimate_min: number;
}

interface RawResultsFile {
  run_date: string;
  tasks: RawTaskResults[];
}

interface ModeResult {
  expected: string;
  result: string;
  pytest: string;
}

// A mutant or an extra shortcut check.
interface DescribedResult extends ModeResult {
  description: string;
}

interface RawTaskResults {
  id: string;
  modes: Record<string, ModeResult>;
  mutants?: Record<string, DescribedResult>;
  checks?: Record<string, DescribedResult>;
  harbor?: Record<string, { expected_reward: number; reward: number | null; errors: number | null }>;
  solver_trial?: {
    solver: string;
    attempts: number;
    reward: number;
    pytest: string;
    tool_calls: number;
    stuck_on: string;
    ambiguities: string[];
    date: string;
  };
  notes?: string;
}

export interface TaskSummary {
  id: string;
  title: string;
  type: string;
  difficulty: string;
}

// The API response types. web/client/src/api.ts holds the same shapes for the
// browser; keep the two in step (web/API.md documents them).
export interface TaskResults {
  runDate: string;
  modes: Record<string, ModeResult>;
  mutants: Record<string, DescribedResult> | null;
  checks: Record<string, DescribedResult> | null;
  harbor: Record<string, { expectedReward: number; reward: number | null; errors: number | null }> | null;
  solverTrial: {
    solver: string;
    attempts: number;
    reward: number;
    pytest: string;
    toolCalls: number;
    stuckOn: string;
    ambiguities: string[];
    date: string;
  } | null;
  notes: string | null;
}

export interface TaskDetail extends TaskSummary {
  category: string;
  tags: string[];
  environment: string;
  difficultyNote: string;
  expertMinutes: number;
  juniorMinutes: number;
  statement: string;
  results: TaskResults | null;
}

function isNotFound(error: unknown): boolean {
  return (error as NodeJS.ErrnoException).code === "ENOENT";
}

// Returns null when the file does not exist.
async function readOptional(file: string): Promise<string | null> {
  try {
    return await readFile(file, "utf8");
  } catch (error) {
    if (isNotFound(error)) return null;
    throw error;
  }
}

async function readMetadata(repoRoot: string, id: string): Promise<TaskMetadata | null> {
  const text = await readOptional(path.join(repoRoot, "tasks", id, "task.toml"));
  if (text === null) return null;
  return (parse(text) as unknown as { metadata: TaskMetadata }).metadata;
}

export async function listTasks(repoRoot: string): Promise<TaskSummary[]> {
  const entries = await readdir(path.join(repoRoot, "tasks"), { withFileTypes: true });
  const ids = entries
    .filter((entry) => entry.isDirectory() && isValidTaskId(entry.name))
    .map((entry) => entry.name)
    .sort();

  const tasks: TaskSummary[] = [];
  for (const id of ids) {
    const meta = await readMetadata(repoRoot, id);
    if (meta) tasks.push({ id, title: meta.title, type: meta.type, difficulty: meta.difficulty });
  }
  return tasks;
}

// The caller must validate the id with isValidTaskId first.
export async function getTask(repoRoot: string, id: string): Promise<TaskDetail | null> {
  const meta = await readMetadata(repoRoot, id);
  if (!meta) return null;
  const statement = await readFile(path.join(repoRoot, "tasks", id, "instruction.md"), "utf8");

  return {
    id,
    title: meta.title,
    type: meta.type,
    category: meta.category,
    difficulty: meta.difficulty,
    tags: meta.tags,
    environment: meta.environment,
    difficultyNote: meta.difficulty_note,
    expertMinutes: meta.expert_time_estimate_min,
    juniorMinutes: meta.junior_time_estimate_min,
    statement,
    results: await readResults(repoRoot, id),
  };
}

async function readResults(repoRoot: string, id: string): Promise<TaskResults | null> {
  const text = await readOptional(path.join(repoRoot, "results", "results.json"));
  if (text === null) return null;
  const file = JSON.parse(text) as RawResultsFile;
  const entry = file.tasks.find((task) => task.id === id);
  if (!entry) return null;

  const trial = entry.solver_trial;
  return {
    runDate: file.run_date,
    modes: entry.modes,
    mutants: entry.mutants ?? null,
    checks: entry.checks ?? null,
    harbor: entry.harbor
      ? Object.fromEntries(
          Object.entries(entry.harbor).map(([name, run]) => [
            name,
            { expectedReward: run.expected_reward, reward: run.reward, errors: run.errors },
          ]),
        )
      : null,
    solverTrial: trial
      ? {
          solver: trial.solver,
          attempts: trial.attempts,
          reward: trial.reward,
          pytest: trial.pytest,
          toolCalls: trial.tool_calls,
          stuckOn: trial.stuck_on,
          ambiguities: trial.ambiguities,
          date: trial.date,
        }
      : null,
    notes: entry.notes ?? null,
  };
}
