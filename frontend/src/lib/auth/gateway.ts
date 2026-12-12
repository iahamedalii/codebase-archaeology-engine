/**
 * What the application needs from an identity provider, and nothing more. The Supabase
 * implementation is in `supabase.ts`; no other file imports the provider's library.
 */
export type Provider = "google" | "github";

export interface Session {
  /** The identity provider's user id. Used only to keep cached data apart between users. */
  userId: string;
}

export interface AuthGateway {
  /** Reports the current session (once it is known) and every later change. */
  subscribe(listener: (session: Session | null) => void): () => void;
  /** A currently valid access token, refreshed if necessary; null when signed out. */
  getAccessToken(): Promise<string | null>;
  /** Leaves the page for the provider's consent screen. */
  signIn(provider: Provider, redirectTo: string): Promise<void>;
  signOut(): Promise<void>;
}
