import { apiRequest, isRecord, type RequestOptions } from "./client";
import { ApiError } from "./errors";
import type {
  Analysis,
  AnalysisStatus,
  Coverage,
  FileExcerpt,
  FilePage,
  Folder,
  GraphNode,
  GraphOverview,
  RunPage,
  TreePage,
  GitHubConnection,
  GitHubRepository,
  GraphStatus,
  InventoryFile,
  CancelResult,
  CurrentUser,
  Health,
  ImportEntry,
  ImportPage,
  JobStage,
  JobState,
  JobStatus,
  Readiness,
  SubmitAccepted,
  SubmitOutcome,
  SubmitRequest,
  SymbolDetail,
  SymbolEntry,
  SymbolPage,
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
  listAnalysisFiles: "/analyses/{analysis_id}/files",
  getAnalysisFile: "/analyses/{analysis_id}/files/{file_id}",
  getAnalysisTree: "/analyses/{analysis_id}/tree",
  listAnalysisSymbols: "/analyses/{analysis_id}/symbols",
  getAnalysisSymbol: "/analyses/{analysis_id}/symbols/{symbol_id}",
  listAnalysisImports: "/analyses/{analysis_id}/imports",
  getAnalysisFileExcerpt: "/analyses/{analysis_id}/files/{file_id}/excerpt",
  getAnalysisGraph: "/analyses/{analysis_id}/graph",
  expandAnalysisGraph: "/analyses/{analysis_id}/graph/expand",
  retryAnalysisGraph: "/analyses/{analysis_id}/graph/retry",
  getGitHubConnection: "/github/connection",
  disconnectGitHub: "/github/connection",
  beginGitHubConnect: "/github/connect",
  completeGitHubConnect: "/github/connect/complete",
  listGitHubRepositories: "/github/repositories",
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
const GRAPH_STATUSES: readonly GraphStatus[] = [
  "none",
  "pending",
  "writing",
  "validated",
  "failed",
];
const AVAILABILITY = ["complete", "degraded", "failed"] as const;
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

function isCounts(value: unknown): value is Record<string, number> {
  return isRecord(value) && Object.values(value).every((count) => typeof count === "number");
}

const isNumber = (value: unknown): value is number => typeof value === "number";

function parseDocumentCounts(data: unknown): Pick<Coverage, "documents"> {
  if (data === undefined) return {};
  if (
    !isRecord(data) ||
    !isNumber(data["eligible"]) ||
    !isNumber(data["kept"]) ||
    !isNumber(data["redacted"])
  ) {
    throw invalid();
  }
  const { eligible, kept, redacted } = data;
  return { documents: { eligible, kept, redacted } };
}

/** The parsing, symbol, import and excerpt totals: all there, or (nothing to parse) none. */
function parseAnalysisCounts(
  data: Record<string, unknown>,
): Pick<Coverage, "parsing" | "symbols" | "imports" | "snippets"> {
  if (data["analysis"] !== "completed") return {};
  const { parsing, symbols, imports, snippets } = data;
  if (!isRecord(parsing) || !isRecord(symbols) || !isRecord(imports) || !isRecord(snippets)) {
    throw invalid();
  }
  const { parsed, partial, failed, skipped, memory_capped } = parsing;
  const kinds = symbols["by_kind"];
  const answers = imports["by_resolution"];
  if (
    !isNumber(parsed) ||
    !isNumber(partial) ||
    !isNumber(failed) ||
    !isNumber(skipped) ||
    (memory_capped !== null && typeof memory_capped !== "boolean") ||
    !isNumber(symbols["total"]) ||
    !isCounts(kinds) ||
    typeof symbols["truncated"] !== "boolean" ||
    !isNumber(imports["total"]) ||
    !isCounts(answers) ||
    typeof imports["truncated"] !== "boolean" ||
    !isNumber(snippets["total"]) ||
    !isNumber(snippets["redacted"]) ||
    !isNumber(snippets["left_out_by_account_limit"])
  ) {
    throw invalid();
  }
  return {
    parsing: { parsed, partial, failed, skipped, memory_capped },
    symbols: { total: symbols["total"], by_kind: kinds, truncated: symbols["truncated"] },
    imports: { total: imports["total"], by_resolution: answers, truncated: imports["truncated"] },
    snippets: {
      total: snippets["total"],
      redacted: snippets["redacted"],
      left_out_by_account_limit: snippets["left_out_by_account_limit"],
    },
  };
}

function parseCoverage(data: unknown): Coverage | null {
  if (data === null) return null;
  if (!isRecord(data)) throw invalid();
  const files = data["files"];
  const history = data["history"];
  const languages = data["languages"];
  if (
    !isRecord(files) ||
    typeof files["total"] !== "number" ||
    typeof files["included"] !== "number" ||
    typeof files["excluded"] !== "number" ||
    typeof files["unsafe_paths"] !== "number" ||
    !isCounts(files["excluded_by_reason"]) ||
    !isCounts(languages) ||
    !isRecord(history) ||
    typeof history["requested_depth"] !== "number" ||
    typeof history["commits"] !== "number" ||
    typeof history["truncated"] !== "boolean" ||
    typeof data["submodules"] !== "number" ||
    typeof data["lfs_pointers"] !== "number" ||
    typeof data["analysis"] !== "string"
  ) {
    throw invalid();
  }
  return {
    ...parseDocumentCounts(data["documents"]),
    ...parseAnalysisCounts(data),
    analysis: data["analysis"],
    files: {
      total: files["total"],
      included: files["included"],
      excluded: files["excluded"],
      excluded_by_reason: files["excluded_by_reason"],
      unsafe_paths: files["unsafe_paths"],
    },
    languages,
    history: {
      requested_depth: history["requested_depth"],
      commits: history["commits"],
      truncated: history["truncated"],
    },
    submodules: data["submodules"],
    lfs_pointers: data["lfs_pointers"],
  };
}

function parseAnalysis(data: unknown): Analysis {
  if (!isRecord(data)) throw invalid();
  const revision = data["revision"];
  // The fields with defaults are absent from an older API, which a rolling deploy can briefly serve.
  const graphStatus = data["graph_status"] ?? "none";
  const graphError = data["graph_error_code"] ?? null;
  const availability = data["availability"] ?? null;
  const visibility = data["visibility"] ?? "unknown";
  const canRetry = data["can_retry"] ?? false;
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
    !isTextOrNull(data["job_state"]) ||
    !isTextOrNull(data["repository"]) ||
    !oneOf(GRAPH_STATUSES, graphStatus) ||
    !isTextOrNull(graphError) ||
    (availability !== null && !oneOf(AVAILABILITY, availability)) ||
    !oneOf(["unknown", "public", "private"] as const, visibility) ||
    typeof canRetry !== "boolean"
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
    repository: data["repository"],
    coverage: parseCoverage(data["coverage"]),
    graph_status: graphStatus,
    graph_error_code: graphError,
    availability,
    visibility,
    can_retry: canRetry,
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

const GITHUB_TIMEOUT_MS = 30_000;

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
    // The server asks GitHub about the repository before queuing it.
    timeoutMs: GITHUB_TIMEOUT_MS,
  });
  return parseAccepted(data);
}

/** One page of the caller's runs, newest first. */
export async function listAnalyses(
  accessToken: string,
  cursor: string | null = null,
  options?: RequestOptions,
): Promise<RunPage> {
  const query = cursor === null ? "" : `?cursor=${encodeURIComponent(cursor)}`;
  const data = await apiRequest(`${API_OPERATIONS.listAnalyses}${query}`, {
    ...options,
    accessToken,
  });
  if (!isRecord(data) || !Array.isArray(data["items"])) throw invalid();
  const next = data["next_cursor"] ?? null;
  if (!isTextOrNull(next)) throw invalid();
  return { items: (data["items"] as unknown[]).map(parseAnalysis), next_cursor: next };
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

/** Queues a rebuild of the run's dependency graph. Uses no quota. */
export async function retryAnalysisGraph(
  accessToken: string,
  analysisId: string,
  options?: RequestOptions,
): Promise<void> {
  const route = path(API_OPERATIONS.retryAnalysisGraph, { analysis_id: analysisId });
  const data = await apiRequest(route, {
    ...options,
    accessToken,
    method: "POST",
    acceptStatuses: [202],
  });
  if (!isRecord(data) || typeof data["job_id"] !== "string") throw invalid();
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
  if (
    !isRecord(data) ||
    typeof data["submission_enabled"] !== "boolean" ||
    !isRecord(data["analyses"]) ||
    !Array.isArray(data["entries"])
  ) {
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
    submission_enabled: data["submission_enabled"],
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

// --- Phase 6: the inventory and the GitHub connection ----------------------------------------------

const FILE_KINDS: readonly InventoryFile["kind"][] = ["file", "symlink", "submodule"];

const PARSE_STATUSES = ["parsed", "partial", "failed", "skipped"] as const;
const RESOLUTIONS: readonly ImportEntry["resolution"][] = [
  "internal",
  "external",
  "ambiguous",
  "unresolved",
];

const isNumberOrNull = (value: unknown): value is number | null =>
  value === null || typeof value === "number";
const isTexts = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");

function parseFile(data: unknown): InventoryFile {
  if (!isRecord(data)) throw invalid();
  const status = data["parse_status"];
  if (
    typeof data["id"] !== "string" ||
    typeof data["path"] !== "string" ||
    !oneOf(FILE_KINDS, data["kind"]) ||
    typeof data["size_bytes"] !== "number" ||
    !isTextOrNull(data["language"]) ||
    !isTextOrNull(data["exclusion_reason"]) ||
    (status !== null && !oneOf(PARSE_STATUSES, status)) ||
    !isTextOrNull(data["parse_note"]) ||
    !isNumberOrNull(data["error_lines"]) ||
    !isNumberOrNull(data["symbol_count"]) ||
    !isNumberOrNull(data["import_count"]) ||
    typeof data["has_excerpt"] !== "boolean"
  ) {
    throw invalid();
  }
  return {
    id: data["id"],
    path: data["path"],
    kind: data["kind"],
    size_bytes: data["size_bytes"],
    language: data["language"],
    exclusion_reason: data["exclusion_reason"],
    parse_status: status,
    parse_note: data["parse_note"],
    error_lines: data["error_lines"],
    symbol_count: data["symbol_count"],
    import_count: data["import_count"],
    has_excerpt: data["has_excerpt"],
  };
}

function parseSymbol(data: unknown): SymbolEntry {
  if (
    !isRecord(data) ||
    typeof data["id"] !== "string" ||
    typeof data["file_id"] !== "string" ||
    typeof data["path"] !== "string" ||
    !isTextOrNull(data["parent_id"]) ||
    typeof data["kind"] !== "string" ||
    typeof data["name"] !== "string" ||
    typeof data["qualified_name"] !== "string" ||
    typeof data["signature"] !== "string" ||
    !isTexts(data["bases"]) ||
    !isTexts(data["annotations"]) ||
    typeof data["start_line"] !== "number" ||
    typeof data["end_line"] !== "number"
  ) {
    throw invalid();
  }
  return {
    id: data["id"],
    file_id: data["file_id"],
    path: data["path"],
    parent_id: data["parent_id"],
    kind: data["kind"],
    name: data["name"],
    qualified_name: data["qualified_name"],
    signature: data["signature"],
    bases: data["bases"],
    annotations: data["annotations"],
    start_line: data["start_line"],
    end_line: data["end_line"],
  };
}

function parseExcerpt(data: unknown): FileExcerpt {
  if (
    !isRecord(data) ||
    typeof data["start_line"] !== "number" ||
    typeof data["end_line"] !== "number" ||
    typeof data["content"] !== "string" ||
    typeof data["redacted"] !== "boolean"
  ) {
    throw invalid();
  }
  return {
    start_line: data["start_line"],
    end_line: data["end_line"],
    content: data["content"],
    redacted: data["redacted"],
  };
}

export async function getAnalysisFileExcerpt(
  accessToken: string,
  analysisId: string,
  fileId: string,
  options?: RequestOptions,
): Promise<FileExcerpt> {
  const route = path(API_OPERATIONS.getAnalysisFileExcerpt, {
    analysis_id: analysisId,
    file_id: fileId,
  });
  return parseExcerpt(await apiRequest(route, { ...options, accessToken }));
}

function parseSymbolDetail(data: unknown): SymbolDetail {
  const symbol = parseSymbol(data);
  const excerpt = (data as Record<string, unknown>)["excerpt"];
  return { ...symbol, excerpt: excerpt === null ? null : parseExcerpt(excerpt) };
}

function parseImport(data: unknown): ImportEntry {
  if (
    !isRecord(data) ||
    typeof data["id"] !== "string" ||
    typeof data["file_id"] !== "string" ||
    typeof data["path"] !== "string" ||
    typeof data["line"] !== "number" ||
    typeof data["kind"] !== "string" ||
    typeof data["specifier"] !== "string" ||
    !isTexts(data["names"]) ||
    !oneOf(RESOLUTIONS, data["resolution"]) ||
    !isTextOrNull(data["target_file_id"]) ||
    !isTextOrNull(data["target_path"])
  ) {
    throw invalid();
  }
  return {
    id: data["id"],
    file_id: data["file_id"],
    path: data["path"],
    line: data["line"],
    kind: data["kind"],
    specifier: data["specifier"],
    names: data["names"],
    resolution: data["resolution"],
    target_file_id: data["target_file_id"],
    target_path: data["target_path"],
  };
}

/** One page of a file's symbols or imports. */
async function filePage<T>(
  accessToken: string,
  template: string,
  analysisId: string,
  filter: { fileId: string; cursor: string | null },
  parse: (item: unknown) => T,
  options?: RequestOptions,
): Promise<{ items: T[]; next_cursor: string | null }> {
  const query = new URLSearchParams({ file_id: filter.fileId, limit: "100" });
  if (filter.cursor !== null) query.set("cursor", filter.cursor);
  const route = path(template, { analysis_id: analysisId });
  const data = await apiRequest(`${route}?${query.toString()}`, { ...options, accessToken });
  if (!isRecord(data) || !Array.isArray(data["items"]) || !isTextOrNull(data["next_cursor"])) {
    throw invalid();
  }
  return { items: (data["items"] as unknown[]).map(parse), next_cursor: data["next_cursor"] };
}

export function listAnalysisSymbols(
  accessToken: string,
  analysisId: string,
  filter: { fileId: string; cursor: string | null },
  options?: RequestOptions,
): Promise<SymbolPage> {
  const template = API_OPERATIONS.listAnalysisSymbols;
  return filePage(accessToken, template, analysisId, filter, parseSymbol, options);
}

export function listAnalysisImports(
  accessToken: string,
  analysisId: string,
  filter: { fileId: string; cursor: string | null },
  options?: RequestOptions,
): Promise<ImportPage> {
  const template = API_OPERATIONS.listAnalysisImports;
  return filePage(accessToken, template, analysisId, filter, parseImport, options);
}

export async function getAnalysisSymbol(
  accessToken: string,
  analysisId: string,
  symbolId: string,
  options?: RequestOptions,
): Promise<SymbolDetail> {
  const route = path(API_OPERATIONS.getAnalysisSymbol, {
    analysis_id: analysisId,
    symbol_id: symbolId,
  });
  return parseSymbolDetail(await apiRequest(route, { ...options, accessToken }));
}

export async function listAnalysisFiles(
  accessToken: string,
  analysisId: string,
  filter: { excluded: boolean | null; cursor: string | null },
  options?: RequestOptions,
): Promise<FilePage> {
  const query = new URLSearchParams({ limit: "100" });
  if (filter.excluded !== null) query.set("excluded", String(filter.excluded));
  if (filter.cursor !== null) query.set("cursor", filter.cursor);
  const route = path(API_OPERATIONS.listAnalysisFiles, { analysis_id: analysisId });
  const data = await apiRequest(`${route}?${query.toString()}`, { ...options, accessToken });
  if (!isRecord(data) || !Array.isArray(data["items"]) || !isTextOrNull(data["next_cursor"])) {
    throw invalid();
  }
  return { items: (data["items"] as unknown[]).map(parseFile), next_cursor: data["next_cursor"] };
}

function parseConnection(data: unknown): GitHubConnection {
  if (
    !isRecord(data) ||
    typeof data["configured"] !== "boolean" ||
    typeof data["connected"] !== "boolean" ||
    !isTextOrNull(data["account_login"]) ||
    !isTextOrNull(data["install_url"])
  ) {
    throw invalid();
  }
  return {
    configured: data["configured"],
    connected: data["connected"],
    account_login: data["account_login"],
    install_url: data["install_url"],
  };
}

export async function getGitHubConnection(
  accessToken: string,
  options?: RequestOptions,
): Promise<GitHubConnection> {
  const data = await apiRequest(API_OPERATIONS.getGitHubConnection, { ...options, accessToken });
  return parseConnection(data);
}

export async function disconnectGitHub(accessToken: string): Promise<GitHubConnection> {
  const data = await apiRequest(API_OPERATIONS.disconnectGitHub, {
    accessToken,
    method: "DELETE",
  });
  return parseConnection(data);
}

/** Returns the GitHub page to send the person to. Anything but github.com is refused. */
export async function beginGitHubConnect(accessToken: string): Promise<string> {
  const data = await apiRequest(API_OPERATIONS.beginGitHubConnect, {
    accessToken,
    method: "POST",
  });
  if (!isRecord(data) || !isGitHubUrl(data["authorize_url"])) throw invalid();
  return data["authorize_url"];
}

export function isGitHubUrl(value: unknown): value is string {
  return typeof value === "string" && value.startsWith("https://github.com/");
}

export async function completeGitHubConnect(
  accessToken: string,
  code: string,
  state: string,
): Promise<GitHubConnection> {
  const data = await apiRequest(API_OPERATIONS.completeGitHubConnect, {
    accessToken,
    method: "POST",
    body: { code, state },
    timeoutMs: GITHUB_TIMEOUT_MS,
  });
  return parseConnection(data);
}

export async function listGitHubRepositories(
  accessToken: string,
  options?: RequestOptions,
): Promise<GitHubRepository[]> {
  const data = await apiRequest(API_OPERATIONS.listGitHubRepositories, {
    ...options,
    accessToken,
    timeoutMs: GITHUB_TIMEOUT_MS,
  });
  if (!isRecord(data) || !Array.isArray(data["items"])) throw invalid();
  return (data["items"] as unknown[]).map((item) => {
    if (
      !isRecord(item) ||
      typeof item["id"] !== "number" ||
      typeof item["full_name"] !== "string" ||
      typeof item["private"] !== "boolean" ||
      typeof item["default_branch"] !== "string" ||
      typeof item["size_kb"] !== "number"
    ) {
      throw invalid();
    }
    return {
      id: item["id"],
      full_name: item["full_name"],
      private: item["private"],
      default_branch: item["default_branch"],
      size_kb: item["size_kb"],
    };
  });
}

function parseFolder(data: unknown): Folder {
  if (
    !isRecord(data) ||
    typeof data["name"] !== "string" ||
    typeof data["path"] !== "string" ||
    !isNumber(data["files"]) ||
    !isNumber(data["excluded"]) ||
    !isNumber(data["failed"])
  ) {
    throw invalid();
  }
  const { name, path: folderPath, files, excluded, failed } = data;
  return { name, path: folderPath, files, excluded, failed };
}

export async function getAnalysisTree(
  accessToken: string,
  analysisId: string,
  at: { path: string; cursor: string | null },
  options?: RequestOptions,
): Promise<TreePage> {
  // The directory is repository text: it goes in the query, encoded, never in the path.
  const query = new URLSearchParams({ path: at.path });
  if (at.cursor !== null) query.set("cursor", at.cursor);
  const route = path(API_OPERATIONS.getAnalysisTree, { analysis_id: analysisId });
  const data = await apiRequest(`${route}?${query.toString()}`, { ...options, accessToken });
  if (
    !isRecord(data) ||
    typeof data["path"] !== "string" ||
    !Array.isArray(data["folders"]) ||
    !Array.isArray(data["files"]) ||
    !isTextOrNull(data["next_cursor"])
  ) {
    throw invalid();
  }
  return {
    path: data["path"],
    folders: (data["folders"] as unknown[]).map(parseFolder),
    files: (data["files"] as unknown[]).map(parseFile),
    next_cursor: data["next_cursor"],
  };
}

export async function getAnalysisFile(
  accessToken: string,
  analysisId: string,
  fileId: string,
  options?: RequestOptions,
): Promise<InventoryFile> {
  const route = path(API_OPERATIONS.getAnalysisFile, {
    analysis_id: analysisId,
    file_id: fileId,
  });
  return parseFile(await apiRequest(route, { ...options, accessToken }));
}

function parseNode(data: unknown): GraphNode {
  if (
    !isRecord(data) ||
    typeof data["id"] !== "string" ||
    (data["type"] !== "file" && data["type"] !== "symbol") ||
    typeof data["path"] !== "string" ||
    !(data["imports"] === null || isNumber(data["imports"]))
  ) {
    throw invalid();
  }
  return { id: data["id"], type: data["type"], path: data["path"], imports: data["imports"] };
}

/** The most connected files of a validated graph. */
export async function getAnalysisGraph(
  accessToken: string,
  analysisId: string,
  limit: number,
  options?: RequestOptions,
): Promise<GraphOverview> {
  const route = path(API_OPERATIONS.getAnalysisGraph, { analysis_id: analysisId });
  const data = await apiRequest(`${route}?limit=${limit}`, { ...options, accessToken });
  if (!isRecord(data) || !Array.isArray(data["nodes"])) throw invalid();
  return { nodes: (data["nodes"] as unknown[]).map(parseNode) };
}
