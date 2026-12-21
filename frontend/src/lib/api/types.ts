/**
 * Hand-written mirror of backend/openapi/openapi.json (Phases 1 to 5). `operations.test.ts` fails if the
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
  /** "degraded" is an advisory dependency (the queue, a worker) that is down: the API stays ready. */
  checks: Record<string, "ok" | "fail" | "degraded">;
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

export type JobState =
  "queued" | "running" | "cancel_requested" | "cancelled" | "completed" | "failed";

export type JobStage =
  | "queued"
  | "acquiring"
  | "inventory"
  | "parsing"
  | "analysis"
  | "persistence"
  | "graph_projection"
  | "cleanup";

export interface JobStatus {
  id: string;
  analysis_id: string;
  state: JobState;
  stage: JobStage;
  /** Always null until a stage can report measured progress: never invent a percentage. */
  progress: null;
  cancel_requested: boolean;
  attempt: number;
  max_attempts: number;
  started_at: string | null;
  updated_at: string;
  finished_at: string | null;
  /** When a waiting retry may start. */
  retry_at: string | null;
  failure: { code: string; message: string } | null;
  correlation_id: string | null;
}

export type AnalysisStatus = "pending" | "running" | "core_completed" | "core_failed" | "cancelled";

export interface Analysis {
  id: string;
  repository_source_id: string;
  revision: { type: string; name: string | null };
  resolved_commit: string | null;
  engine_version: string;
  status: AnalysisStatus;
  retry_of: string | null;
  created_at: string;
  job_id: string | null;
  job_state: string | null;
}

export type SubmitOutcome = "created" | "replayed" | "already_active" | "already_completed";

export interface SubmitAccepted {
  outcome: SubmitOutcome;
  analysis_id: string;
  job_id: string | null;
  status_url: string | null;
  analysis_url: string;
}

export interface SubmitRequest {
  repository: { owner: string; name: string };
  revision?: { type: "default_branch" | "branch" | "tag" | "commit"; name?: string | null };
  reanalyze?: boolean;
}

export interface CancelResult {
  /** False when a cancel was already requested or the job was already over. */
  accepted: boolean;
  job: JobStatus;
}

export interface UsageEntry {
  id: string;
  kind: "reservation" | "refund";
  reason: string;
  analysis_id: string;
  created_at: string;
}

export interface Usage {
  analyses: {
    limit: number;
    used: number;
    remaining: number;
    window_hours: number;
    next_available_at: string | null;
  };
  entries: UsageEntry[];
}
