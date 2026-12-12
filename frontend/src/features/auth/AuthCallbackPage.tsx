import { useEffect } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { readReturnTo } from "./returnTo";
import { useAuth } from "./useAuth";

/** Where the identity provider sends the browser back. The client library completes the exchange. */
export function AuthCallbackPage() {
  const { status } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  // Only the error code is used. Text from the URL is never shown: anyone can craft a link.
  const error = params.get("error");
  const done = error === null && status === "signed_in";

  useEffect(() => {
    if (done) void navigate(readReturnTo(), { replace: true });
  }, [done, navigate]);

  if (error === null && (status === "loading" || status === "signed_in")) {
    return <p role="status">Finishing sign-in…</p>;
  }
  return (
    <div className="max-w-prose space-y-3">
      <h1 className="text-title font-semibold">Not signed in</h1>
      <p role="alert">
        {error === "access_denied" ? "Sign-in was cancelled." : "Sign-in did not complete."}
      </p>
      <p>
        <Link to="/signin" className="text-accent underline underline-offset-2">
          Try again
        </Link>
      </p>
    </div>
  );
}
