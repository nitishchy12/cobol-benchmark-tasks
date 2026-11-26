import { useEffect, useState } from "react";
import { fetchTasks, type TaskSummary } from "./api";

export default function TaskList() {
  const [tasks, setTasks] = useState<TaskSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchTasks()
      .then((data) => !cancelled && setTasks(data))
      .catch((err: Error) => !cancelled && setError(err.message));
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) return <p className="status error">Could not load tasks: {error}</p>;
  if (!tasks) return <p className="status">Loading tasks…</p>;
  if (tasks.length === 0) return <p className="status">No tasks found.</p>;

  return (
    <ul className="task-list">
      {tasks.map((task) => (
        <li key={task.id}>
          <a href={`#/tasks/${encodeURIComponent(task.id)}`}>{task.title}</a>
          <div className="meta">
            <span className="badge">{task.type}</span>
            <span>{task.difficulty}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}
