import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState, type ReactNode } from "react";

import type { AuthGateway, Session } from "../../lib/auth/gateway";
import { AuthContext, type Auth, type AuthStatus } from "./useAuth";

function statusOf(gateway: AuthGateway | null, session: Session | null | undefined): AuthStatus {
  if (gateway === null) return "unconfigured";
  if (session === undefined) return "loading";
  return session === null ? "signed_out" : "signed_in";
}

export function AuthProvider({
  gateway,
  children,
}: {
  gateway: AuthGateway | null;
  children: ReactNode;
}) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const queryClient = useQueryClient();
  const status = statusOf(gateway, session);
  const userId = session?.userId ?? null;

  useEffect(() => gateway?.subscribe(setSession), [gateway]);

  // When the user changes or signs out, drop what was cached for the previous one.
  useEffect(() => {
    if (userId === null) return;
    return () => {
      queryClient.removeQueries({ queryKey: ["account", userId] });
    };
  }, [queryClient, userId]);

  const auth = useMemo<Auth>(
    () => ({
      status,
      userId,
      getAccessToken: () => gateway?.getAccessToken() ?? Promise.resolve(null),
      signIn: (provider, redirectTo) =>
        gateway?.signIn(provider, redirectTo) ?? Promise.reject(new Error("not configured")),
      signOut: () => gateway?.signOut() ?? Promise.resolve(),
    }),
    [gateway, status, userId],
  );

  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}
