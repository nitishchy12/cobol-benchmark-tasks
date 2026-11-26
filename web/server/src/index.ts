import path from "node:path";
import { createApp } from "./app.js";

// Both src/ and dist/ sit three levels below the repo root.
const repoRoot = process.env.REPO_ROOT ?? path.resolve(import.meta.dirname, "../../..");
const port = Number(process.env.PORT ?? 3000);
const clientDir = path.join(repoRoot, "web", "client", "dist");

createApp(repoRoot, clientDir).listen(port, (error) => {
  if (error) throw error;
  console.log(`Listening on http://localhost:${port}`);
});
