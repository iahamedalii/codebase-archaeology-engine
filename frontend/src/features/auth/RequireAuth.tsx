import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { Unconfigured } from "./Unconfigured";
import { useAuth } from "./useAuth";

/**
 * Keeps signed-out visitors off a page. This is convenience, not security: the API checks the
 * access token on every request and is the only thing that protects data.
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "unconfigured") return <Unconfigured />;
  if (status === "loading") {
    return <p className="text-secondary text-ink-secondary">Checking your sign-in…</p>;
  }
  if (status === "signed_out") {
    return <Navigate to="/signin" replace state={{ from: location.pathname }} />;
  }
  return children;
}
