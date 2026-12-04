import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="space-y-3">
      <h1 className="text-title font-semibold">Page not found</h1>
      <p className="text-ink-secondary">There is nothing at this address.</p>
      <p>
        <Link to="/" className="text-accent underline underline-offset-2">
          Back to the start
        </Link>
      </p>
    </div>
  );
}
