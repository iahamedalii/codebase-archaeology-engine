import type { AuthGateway, Provider, Session } from "../lib/auth/gateway";

/** An identity provider the test drives by hand. */
export class TestAuthGateway implements AuthGateway {
  readonly signIns: { provider: Provider; redirectTo: string }[] = [];
  signOuts = 0;
  private session: Session | null;
  private readonly listeners = new Set<(session: Session | null) => void>();

  constructor(userId: string | null = null) {
    this.session = userId === null ? null : { userId };
  }

  subscribe(listener: (session: Session | null) => void): () => void {
    this.listeners.add(listener);
    listener(this.session);
    return () => {
      this.listeners.delete(listener);
    };
  }

  getAccessToken(): Promise<string | null> {
    return Promise.resolve(this.session === null ? null : `token-of-${this.session.userId}`);
  }

  signIn(provider: Provider, redirectTo: string): Promise<void> {
    this.signIns.push({ provider, redirectTo });
    return Promise.resolve();
  }

  signOut(): Promise<void> {
    this.signOuts += 1;
    this.session = null;
    for (const listener of this.listeners) listener(null);
    return Promise.resolve();
  }
}
