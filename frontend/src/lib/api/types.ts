/**
 * Hand-written mirror of backend/openapi/openapi.json (Phases 1 to 3). `operations.test.ts` fails if the
 * set of operations here drifts from the contract. A generator (e.g. openapi-typescript) is deferred:
 * its current release requires TypeScript 5, while this project pins TypeScript 6 (see ADR-0008).
 */
export interface Health {
  status: "ok";
  service: string;
  version: string;
  /** Git commit the running API was built from; null for a local run without one. */
  commit: string | null;
}

export interface Readiness {
  status: "ready" | "not_ready";
  checks: Record<string, "ok" | "fail">;
}

export interface CurrentUser {
  id: string;
  email: string | null;
  display_name: string | null;
  provider: "google" | "github";
  status: "active";
  /** ISO 8601. */
  created_at: string;
}

export interface ErrorBody {
  code: string;
  message: string;
  details: Record<string, unknown> | null;
  correlation_id: string | null;
}
