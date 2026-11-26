import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import {
  fetchTask,
  type DescribedResult,
  type ModeName,
  type TaskDetail as Task,
} from "./api";

const MODE_ORDER: ModeName[] = ["oracle", "noop", "shortcut", "alternative"];

const MODE_LABEL: Record<ModeName, string> = {
  oracle: "Reference solution",
  noop: "No changes",
  shortcut: "Shortcut attempt",
  alternative: "Independent solution",
};

function minutes(value: number): string {
  if (value < 60) return `${value} min`;
  const hours = value / 60;
  return `${Number.isInteger(hours) ? hours : hours.toFixed(1)} h`;
}

function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

// A named run with a one-line description: a mutant or a shortcut check.
function DescribedTable({ label, runs }: { label: string; runs: Record<string, DescribedResult> }) {
  return (
    <div className="table-wrap">
      <table className="results">
        <thead>
          <tr>
            <th>{label}</th>
            <th>What it does</th>
            <th>Result</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(runs).map(([name, run]) => (
            <tr key={name}>
              <td>
                <code>{name}</code>
              </td>
              <td>{run.description}</td>
              <td className={run.result === run.expected ? "ok" : "bad"}>{run.result}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Results({ task }: { task: Task }) {
  const results = task.results;
  if (!results) return null;
  const modes = MODE_ORDER.filter((mode) => results.modes[mode]);

  return (
    <section>
      <h2>Verification</h2>
      <p className="status">Last full run: {results.runDate}.</p>

      {modes.length > 0 && (
        <div className="table-wrap">
          <table className="results">
            <thead>
              <tr>
                <th>Run</th>
                <th>Expected</th>
                <th>Result</th>
                <th>pytest</th>
              </tr>
            </thead>
            <tbody>
              {modes.map((mode) => {
                const run = results.modes[mode]!;
                return (
                  <tr key={mode}>
                    <td>{MODE_LABEL[mode]}</td>
                    <td>{run.expected}</td>
                    <td className={run.result === run.expected ? "ok" : "bad"}>{run.result}</td>
                    <td>{run.pytest}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {results.checks && Object.keys(results.checks).length > 0 && (
        <>
          <h3>More shortcut checks</h3>
          <p>Each one tries to get a passing reward without solving the task. All must fail.</p>
          <DescribedTable label="Check" runs={results.checks} />
        </>
      )}

      {results.mutants && Object.keys(results.mutants).length > 0 && (
        <>
          <h3>Mutants</h3>
          <p>
            Each mutant is the reference solution with one small, realistic mistake. All of them
            must fail the grader.
          </p>
          <DescribedTable label="Mutant" runs={results.mutants} />
        </>
      )}

      {results.harbor && (
        <p>
          Harbor:{" "}
          {Object.entries(results.harbor)
            .map(
              ([agent, run]) =>
                `${agent} agent ${run.reward === null ? "not run" : `scored ${run.reward}`} (expected ${run.expectedReward})`,
            )
            .join(", ")}
          .
        </p>
      )}

      {results.solverTrial && (
        <>
          <h3>Blind solver trial</h3>
          <p>
            {results.solverTrial.solver}. {plural(results.solverTrial.attempts, "attempt")},
            reward {results.solverTrial.reward} ({results.solverTrial.pytest}) in{" "}
            {plural(results.solverTrial.toolCalls, "tool call")}, on {results.solverTrial.date}.
          </p>
          <p>
            <strong>Where it lost time:</strong> {results.solverTrial.stuckOn}
          </p>
          {results.solverTrial.ambiguities.length > 0 && (
            <>
              <p>
                <strong>Ambiguities it raised</strong> (each one is now answered in the
                statement):
              </p>
              <ul>
                {results.solverTrial.ambiguities.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </>
          )}
          <p className="status">
            One attempt by one solver shows the statement is complete enough to pass the real
            grader without seeing the tests. It does not show a pass rate or a difficulty
            estimate.
          </p>
        </>
      )}

      {results.notes && <p>{results.notes}</p>}
    </section>
  );
}

export default function TaskDetail({ id }: { id: string }) {
  const [task, setTask] = useState<Task | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchTask(id)
      .then((data) => {
        if (!cancelled) setTask(data);
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  useEffect(() => {
    document.title = task ? `${task.title} - Tasks` : "Tasks";
    return () => {
      document.title = "Tasks";
    };
  }, [task]);

  const backLink = (
    <p className="back">
      <a href="#/">← All tasks</a>
    </p>
  );

  if (error) {
    return (
      <>
        {backLink}
        <p className="status error">Could not load this task: {error}</p>
      </>
    );
  }
  if (!task) return <p className="status">Loading task…</p>;

  return (
    <article className="task-detail">
      {backLink}
      <h1>{task.title}</h1>
      <div className="meta">
        <span className="badge">{task.type}</span>
        <span>{task.difficulty}</span>
        <span>{task.category}</span>
        {task.tags.map((tag) => (
          <span key={tag} className="tag">
            {tag}
          </span>
        ))}
      </div>

      <section>
        <h2>Statement</h2>
        <div className="statement">
          <Markdown>{task.statement}</Markdown>
        </div>
      </section>

      <section>
        <h2>Environment</h2>
        <p>{task.environment}</p>
      </section>

      <section>
        <h2>Difficulty</h2>
        <p>
          About {minutes(task.expertMinutes)} for someone who knows the language,{" "}
          {minutes(task.juniorMinutes)} for someone new to it.
        </p>
        <p>{task.difficultyNote}</p>
      </section>

      <Results task={task} />
    </article>
  );
}
