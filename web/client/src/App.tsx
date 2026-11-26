import { useEffect, useState } from "react";
import TaskList from "./TaskList";
import TaskDetail from "./TaskDetail";

// Returns the task id for "#/tasks/<id>", otherwise null (the list). A badly
// encoded id is passed on as typed, so the detail view shows the server's error.
function taskIdFromHash(hash: string): string | null {
  const match = hash.match(/^#\/tasks\/([^/]+)$/);
  if (!match) return null;
  try {
    return decodeURIComponent(match[1]);
  } catch {
    return match[1];
  }
}

export default function App() {
  const [hash, setHash] = useState(window.location.hash);

  useEffect(() => {
    const onHashChange = () => {
      setHash(window.location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const taskId = taskIdFromHash(hash);

  return (
    <div className="page">
      <header className="page-header">
        <a href="#/" className="site-title">
          Tasks
        </a>
      </header>
      <main>{taskId ? <TaskDetail key={taskId} id={taskId} /> : <TaskList />}</main>
    </div>
  );
}
