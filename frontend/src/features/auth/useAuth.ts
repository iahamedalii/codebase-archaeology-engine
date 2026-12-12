import { createContext, useContext } from "react";

import type { Provider } from "../../lib/auth/gateway";

export type AuthStatus = "unconfigured" | "loading" | "signed_out" | "signed_in";

export interface Auth {
  status: AuthStatus;
  userId: string | null;
  getAccessToken: () => Promise<string | null>;
  signIn: (provider: Provider, redirectTo: string) => Promise<void>;
  signOut: () => Promise<void>;
}

export const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (auth === null) throw new Error("useAuth must be used inside AuthProvider");
  return auth;
}
