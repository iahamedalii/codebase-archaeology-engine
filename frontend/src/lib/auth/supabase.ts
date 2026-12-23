import { AuthClient } from "@supabase/auth-js";

import type { AuthGateway } from "./gateway";

export interface AuthConfig {
  url: string;
  publishableKey: string;
}

/** Null when this build has no sign-in configured (for example a plain local run). */
export function readAuthConfig(): AuthConfig | null {
  const url = import.meta.env.VITE_SUPABASE_URL?.trim() ?? "";
  const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY?.trim() ?? "";
  return url === "" || publishableKey === "" ? null : { url, publishableKey };
}

/**
 * Supabase Auth with the PKCE flow, through the auth-only client that supabase-js wraps: this
 * application never uses Supabase's data, storage or realtime APIs, so it does not ship them.
 * The library keeps the session in localStorage, its documented behaviour for single-page apps;
 * the Content-Security-Policy added at build time limits what a script injection could do with it
 * (ADR-0013).
 */
export function createSupabaseGateway(config: AuthConfig): AuthGateway {
  const project = new URL(config.url);
  // The same endpoint, headers and storage key that supabase-js would use.
  const client = new AuthClient({
    url: new URL("auth/v1", `${project.origin}/`).href,
    headers: { apikey: config.publishableKey, Authorization: `Bearer ${config.publishableKey}` },
    storageKey: `sb-${project.hostname.split(".")[0] ?? "project"}-auth-token`,
    flowType: "pkce",
    persistSession: true,
    autoRefreshToken: true,
    // GitHub's repository connection also returns with ?code=; that one is not Supabase's.
    detectSessionInUrl: !window.location.pathname.startsWith("/github/"),
  });
  return {
    subscribe(listener) {
      const { data } = client.onAuthStateChange((_event, session) => {
        // Must stay synchronous: calling the client from inside this callback can deadlock it.
        listener(session === null ? null : { userId: session.user.id });
      });
      return () => {
        data.subscription.unsubscribe();
      };
    },
    async getAccessToken() {
      const { data } = await client.getSession();
      return data.session?.access_token ?? null;
    },
    async signIn(provider, redirectTo) {
      const { error } = await client.signInWithOAuth({ provider, options: { redirectTo } });
      if (error !== null) throw error;
    },
    async signOut() {
      const { error } = await client.signOut();
      if (error !== null) throw error;
    },
  };
}
