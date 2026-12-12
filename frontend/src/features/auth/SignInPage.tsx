import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";

import type { Provider } from "../../lib/auth/gateway";
import { rememberReturnTo, safeReturnTo } from "./returnTo";
import { Unconfigured } from "./Unconfigured";
import { useAuth } from "./useAuth";

const PROVIDERS: readonly (readonly [Provider, string])[] = [
  ["google", "Continue with Google"],
  ["github", "Continue with GitHub"],
];

function requestedPath(state: unknown): string {
  const from =
    typeof state === "object" && state !== null && "from" in state ? state.from : undefined;
  return safeReturnTo(from);
}

export function SignInPage() {
  const { status, signIn } = useAuth();
  const returnTo = requestedPath(useLocation().state);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  if (status === "signed_in") return <Navigate to={returnTo} replace />;

  const start = async (provider: Provider): Promise<void> => {
    setPending(true);
    setFailed(false);
    rememberReturnTo(returnTo);
    try {
      await signIn(provider, `${window.location.origin}/auth/callback`);
    } catch {
      setFailed(true);
      setPending(false);
    }
  };

  return (
    <div className="max-w-prose space-y-4">
      <h1 className="text-title font-semibold">Sign in</h1>
      {status === "unconfigured" ? (
        <Unconfigured />
      ) : (
        <>
          <p>
            Signing in identifies you. It does <strong>not</strong> give this application access to
            any of your repositories. Connecting repositories will be a separate step with its own
            permission screen, and is not built yet.
          </p>
          <div className="flex flex-wrap gap-3">
            {PROVIDERS.map(([provider, label]) => (
              <button
                key={provider}
                type="button"
                disabled={pending || status === "loading"}
                onClick={() => {
                  void start(provider);
                }}
                className="rounded-sm border border-border-strong px-4 py-2 hover:bg-surface-subtle disabled:text-ink-secondary"
              >
                {label}
              </button>
            ))}
          </div>
          {failed && (
            <p role="alert" className="text-secondary text-status-error">
              Sign-in could not be started. Check your connection and try again.
            </p>
          )}
          <p className="text-secondary text-ink-secondary">
            This application stores your email address, display name, the provider you used and when
            you joined and were last seen.
          </p>
        </>
      )}
    </div>
  );
}
