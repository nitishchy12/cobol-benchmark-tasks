export type TaskSummary = {
  id: string;
  title: string;
  type: string;
  difficulty: string;
};

export type ModeName = "oracle" | "noop" | "shortcut" | "alternative";

export type ModeResult = {
  expected: string;
  result: string;
  pytest: string;
};

export type MutantResult = ModeResult & {
  description: string;
};

export type HarborRun = {
  expectedReward: number;
  reward: number;
  errors: number;
};

export type SolverTrial = {
  solver: string;
  attempts: number;
  reward: number;
  pytest: string;
  toolCalls: number;
  stuckOn: string;
  ambiguities: string[];
  date: string;
};

export type TaskResults = {
  runDate: string;
  modes: Partial<Record<ModeName, ModeResult>>;
  mutants: Record<string, MutantResult> | null;
  harbor: { oracle: HarborRun; nop: HarborRun } | null;
  solverTrial: SolverTrial | null;
  notes: string | null;
};

export type TaskDetail = TaskSummary & {
  category: string;
  tags: string[];
  environment: string;
  difficultyNote: string;
  expertMinutes: number;
  juniorMinutes: number;
  statement: string;
  results: TaskResults | null;
};

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(body?.error ?? `Request failed with status ${response.status}`);
  }
  return body as T;
}

export async function fetchTasks(): Promise<TaskSummary[]> {
  const body = await getJson<{ tasks: TaskSummary[] }>("/api/tasks");
  return body.tasks;
}

export function fetchTask(id: string): Promise<TaskDetail> {
  return getJson<TaskDetail>(`/api/tasks/${encodeURIComponent(id)}`);
}
