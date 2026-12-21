import { apiRequest, isRecord, type RequestOptions } from "./client";
import { ApiError } from "./errors";
import type {
  Analysis,
  AnalysisStatus,
  CancelResult,
  CurrentUser,
  Health,
  JobStage,
  JobState,
  JobStatus,
  Readiness,
  SubmitAccepted,
  SubmitOutcome,
  SubmitRequest,
  Usage,
  UsageEntry,
} from "./types";

/** operationId -> path, mirrored from backend/openapi/openapi.json (checked by operations.test.ts). */
export const API_OPERATIONS = {
  getHealth: "/health",
  getReadiness: "/ready",
  getCurrentUser: "/users/me",
  submitAnalysis: "/analyses",
  listAnalyses: "/analyses",
  getAnalysis: "/analyses/{analysis_id}",
  deleteAnalysis: "/analyses/{analysis_id}",
  retryAnalysis: "/analyses/{analysis_id}/retry",
  getJob: "/jobs/{job_id}",
  cancelJob: "/jobs/{job_id}/cancel",
  getUsage: "/usage",
} as const;

/** Fills a documented path. Ids are UUIDs from the API; anything else is refused before a request. */
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
function path(template: string, ids: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (_match, name: string) => {
    const value = ids[name];
    if (value === undefined || !UUID.test(value)) throw new TypeError(`${name} is not an id`);
    return value;
  });
}

function invalid(): ApiError {
  return new ApiError(200, "INVALID_RESPONSE", "The API returned an unexpected response.");
}

export async function getHealth(options?: RequestOptions): Promise<Health> {
  const data = await apiRequest(API_OPERATIONS.getHealth, options);
  if (
    !isRecord(data) ||
    data["status"] !== "ok" ||
    typeof data["service"] !== "string" ||
    typeof data["version"] !== "string" ||
    (data["commit"] !== null && typeof data["commit"] !== "string")
  ) {
    throw invalid();
  }
  return {
    status: "ok",
    service: data["service"],
    version: data["version"],
    commit: data["commit"],
  };
}

/** /ready answers 503 when not ready; that is a result to display, not a transport failure. */
export async function getReadiness(options?: RequestOptions): Promise<Readiness> {
  const data = await apiRequest(API_OPERATIONS.getReadiness, {
    ...options,
    acceptStatuses: [200, 503],
  });
  if (
    !isRecord(data) ||
    (data["status"] !== "ready" && data["status"] !== "not_ready") ||
    !isRecord(data["checks"])
  ) {
    throw invalid();
  }
  const checks: Record<string, "ok" | "fail" | "degraded"> = {};
  for (const [name, value] of Object.entries(data["checks"])) {
    if (value !== "ok" && value !== "fail" && value !== "degraded") throw invalid();
    checks[name] = value;
  }
  return { status: data["status"], checks };
}

function isTextOrNull(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

export async function getCurrentUser(
  accessToken: string,
  options?: RequestOptions,
): Promise<CurrentUser> {
  const data = await apiRequest(API_OPERATIONS.getCurrentUser, { ...options, accessToken });
  if (!isRecord(data)) throw invalid();
  const { id, email, display_name, provider, status, created_at } = data;
  if (
    typeof id !== "string" ||
    !isTextOrNull(email) ||
    !isTextOrNull(display_name) ||
    (provider !== "google" && provider !== "github") ||
    status !== "active" ||
    typeof created_at !== "string"
  ) {
    throw invalid();
  }
  return { id, email, display_name, provider, status, created_at };
}

// --- Phase 5: analyses, jobs and usage -------------------------------------------------------------

const JOB_STATES: readonly JobState[] = [
  "queued",
  "running",
  "cancel_requested",
  "cancelled",
  "completed",
  "failed",
];
const JOB_STAGES: readonly JobStage[] = [
  "queued",
  "acquiring",
  "inventory",
  "parsing",
  "analysis",
  "persistence",
  "graph_projection",
  "cleanup",
];
const ANALYSIS_STATUSES: readonly AnalysisStatus[] = [
  "pending",
  "running",
  "core_completed",
  "core_failed",
  "cancelled",
];
const OUTCOMES: readonly SubmitOutcome[] = [
  "created",
  "replayed",
  "already_active",
  "already_completed",
];

function oneOf<T extends string>(allowed: readonly T[], value: unknown): value is T {
  return typeof value === "string" && (allowed as readonly string[]).includes(value);
}

function parseJob(data: unknown): JobStatus {
  if (!isRecord(data)) throw invalid();
  const failure = data["failure"];
  const parsedFailure =
    failure === null
      ? null
      : isRecord(failure) &&
          typeof failure["code"] === "string" &&
          typeof failure["message"] === "string"
        ? { code: failure["code"], message: failure["message"] }
        : undefined;
  if (
    typeof data["id"] !== "string" ||
    typeof data["analysis_id"] !== "string" ||
    !oneOf(JOB_STATES, data["state"]) ||
    !oneOf(JOB_STAGES, data["stage"]) ||
    data["progress"] !== null ||
    typeof data["cancel_requested"] !== "boolean" ||
    typeof data["attempt"] !== "number" ||
    typeof data["max_attempts"] !== "number" ||
    !isTextOrNull(data["started_at"]) ||
    typeof data["updated_at"] !== "string" ||
    !isTextOrNull(data["finished_at"]) ||
    !isTextOrNull(data["retry_at"]) ||
    parsedFailure === undefined ||
    !isTextOrNull(data["correlation_id"])
  ) {
    throw invalid();
  }
  return {
    id: data["id"],
    analysis_id: data["analysis_id"],
    state: data["state"],
    stage: data["stage"],
    progress: null,
    cancel_requested: data["cancel_requested"],
    attempt: data["attempt"],
    max_attempts: data["max_attempts"],
    started_at: data["started_at"],
    updated_at: data["updated_at"],
    finished_at: data["finished_at"],
    retry_at: data["retry_at"],
    failure: parsedFailure,
    correlation_id: data["correlation_id"],
  };
}

function parseAnalysis(data: unknown): Analysis {
  if (!isRecord(data)) throw invalid();
  const revision = data["revision"];
  if (
    typeof data["id"] !== "string" ||
    typeof data["repository_source_id"] !== "string" ||
    !isRecord(revision) ||
    typeof revision["type"] !== "string" ||
    !isTextOrNull(revision["name"]) ||
    !isTextOrNull(data["resolved_commit"]) ||
    typeof data["engine_version"] !== "string" ||
    !oneOf(ANALYSIS_STATUSES, data["status"]) ||
    !isTextOrNull(data["retry_of"]) ||
    typeof data["created_at"] !== "string" ||
    !isTextOrNull(data["job_id"]) ||
    !isTextOrNull(data["job_state"])
  ) {
    throw invalid();
  }
  return {
    id: data["id"],
    repository_source_id: data["repository_source_id"],
    revision: { type: revision["type"], name: revision["name"] },
    resolved_commit: data["resolved_commit"],
    engine_version: data["engine_version"],
    status: data["status"],
    retry_of: data["retry_of"],
    created_at: data["created_at"],
    job_id: data["job_id"],
    job_state: data["job_state"],
  };
}

function parseAccepted(data: unknown): SubmitAccepted {
  if (
    !isRecord(data) ||
    !oneOf(OUTCOMES, data["outcome"]) ||
    typeof data["analysis_id"] !== "string" ||
    !isTextOrNull(data["job_id"]) ||
    !isTextOrNull(data["status_url"]) ||
    typeof data["analysis_url"] !== "string"
  ) {
    throw invalid();
  }
  return {
    outcome: data["outcome"],
    analysis_id: data["analysis_id"],
    job_id: data["job_id"],
    status_url: data["status_url"],
    analysis_url: data["analysis_url"],
  };
}

export async function submitAnalysis(
  accessToken: string,
  request: SubmitRequest,
  idempotencyKey: string,
  options?: RequestOptions,
): Promise<SubmitAccepted> {
  const data = await apiRequest(API_OPERATIONS.submitAnalysis, {
    ...options,
    accessToken,
    method: "POST",
    body: request,
    idempotencyKey,
  });
  return parseAccepted(data);
}

export async function listAnalyses(
  accessToken: string,
  options?: RequestOptions,
): Promise<Analysis[]> {
  const data = await apiRequest(API_OPERATIONS.listAnalyses, { ...options, accessToken });
  if (!isRecord(data) || !Array.isArray(data["items"])) throw invalid();
  return (data["items"] as unknown[]).map(parseAnalysis);
}

export async function getAnalysis(
  accessToken: string,
  analysisId: string,
  options?: RequestOptions,
): Promise<Analysis> {
  const data = await apiRequest(path(API_OPERATIONS.getAnalysis, { analysis_id: analysisId }), {
    ...options,
    accessToken,
  });
  return parseAnalysis(data);
}

export async function retryAnalysis(
  accessToken: string,
  analysisId: string,
  idempotencyKey: string,
  options?: RequestOptions,
): Promise<SubmitAccepted> {
  const data = await apiRequest(path(API_OPERATIONS.retryAnalysis, { analysis_id: analysisId }), {
    ...options,
    accessToken,
    method: "POST",
    idempotencyKey,
  });
  return parseAccepted(data);
}

/** Hidden at once; the worker removes the data afterwards (202). */
export async function deleteAnalysis(
  accessToken: string,
  analysisId: string,
  options?: RequestOptions,
): Promise<{ cleanup_id: string }> {
  const data = await apiRequest(path(API_OPERATIONS.deleteAnalysis, { analysis_id: analysisId }), {
    ...options,
    accessToken,
    method: "DELETE",
  });
  if (!isRecord(data) || typeof data["cleanup_id"] !== "string") throw invalid();
  return { cleanup_id: data["cleanup_id"] };
}

export async function getJob(
  accessToken: string,
  jobId: string,
  options?: RequestOptions,
): Promise<JobStatus> {
  const data = await apiRequest(path(API_OPERATIONS.getJob, { job_id: jobId }), {
    ...options,
    accessToken,
  });
  return parseJob(data);
}

/** Asks for a job to stop. The answer says "requested", never "stopped": see CancelResult. */
export async function cancelJob(
  accessToken: string,
  jobId: string,
  options?: RequestOptions,
): Promise<CancelResult> {
  const data = await apiRequest(path(API_OPERATIONS.cancelJob, { job_id: jobId }), {
    ...options,
    accessToken,
    method: "POST",
    acceptStatuses: [200, 202],
  });
  return { accepted: isRecord(data) && data["cancel_requested"] === true, job: parseJob(data) };
}

function parseEntry(data: unknown): UsageEntry {
  if (
    !isRecord(data) ||
    typeof data["id"] !== "string" ||
    (data["kind"] !== "reservation" && data["kind"] !== "refund") ||
    typeof data["reason"] !== "string" ||
    typeof data["analysis_id"] !== "string" ||
    typeof data["created_at"] !== "string"
  ) {
    throw invalid();
  }
  return {
    id: data["id"],
    kind: data["kind"],
    reason: data["reason"],
    analysis_id: data["analysis_id"],
    created_at: data["created_at"],
  };
}

export async function getUsage(accessToken: string, options?: RequestOptions): Promise<Usage> {
  const data = await apiRequest(API_OPERATIONS.getUsage, { ...options, accessToken });
  if (!isRecord(data) || !isRecord(data["analyses"]) || !Array.isArray(data["entries"])) {
    throw invalid();
  }
  const a = data["analyses"];
  if (
    typeof a["limit"] !== "number" ||
    typeof a["used"] !== "number" ||
    typeof a["remaining"] !== "number" ||
    typeof a["window_hours"] !== "number" ||
    !isTextOrNull(a["next_available_at"])
  ) {
    throw invalid();
  }
  return {
    analyses: {
      limit: a["limit"],
      used: a["used"],
      remaining: a["remaining"],
      window_hours: a["window_hours"],
      next_available_at: a["next_available_at"],
    },
    entries: (data["entries"] as unknown[]).map(parseEntry),
  };
}
