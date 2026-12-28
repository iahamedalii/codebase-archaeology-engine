import { Link } from "react-router-dom";

export function HomePage() {
  return (
    <div className="space-y-4">
      <h1 className="text-title font-semibold">Codebase Archaeology Engine</h1>
      <p className="max-w-prose">
        Explore an unfamiliar GitHub repository: how its files are laid out, what they declare, what
        they import, and how much of it could be read.
      </p>
      <p className="max-w-prose text-secondary text-ink-secondary">
        Cycles, unused-code candidates, architecture, history, search and questions to an assistant
        are not built yet. Where submitting is switched off, the Repositories page says so.
      </p>
      <p>
        <Link to="/status" className="text-accent underline underline-offset-2">
          View system status
        </Link>
      </p>
    </div>
  );
}
