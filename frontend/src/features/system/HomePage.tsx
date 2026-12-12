import { Link } from "react-router-dom";

export function HomePage() {
  return (
    <div className="space-y-4">
      <h1 className="text-title font-semibold">Codebase Archaeology Engine</h1>
      <p className="max-w-prose">
        Explore an unfamiliar GitHub repository: its structure, symbols, dependencies, cycles,
        potential unused code and inferred architecture, with every finding tied to evidence and
        stated limitations.
      </p>
      <p className="max-w-prose text-secondary text-ink-secondary">
        This build is early. Repository analysis is not available yet; sign-in, your account page
        and the API status page are what exists so far.
      </p>
      <p>
        <Link to="/status" className="text-accent underline underline-offset-2">
          View system status
        </Link>
      </p>
    </div>
  );
}
