/**
 * Hand-written mirror of backend/openapi/openapi.json (Phases 1 to 9). `operations.test.ts` fails if the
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

/** Where a run's dependency graph stands. The graph is a second copy; results never wait for it. */
export type GraphStatus = "none" | "pending" | "writing" | "validated" | "failed";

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
  /** "owner/name". */
  repository: string | null;
  /** What the run looked at and left out. Null until the inventory is stored. */
  coverage: Coverage | null;
  graph_status: GraphStatus;
  graph_error_code: string | null;
  /** "degraded": results without a validated graph. Null until finished, and when cancelled. */
  availability: "complete" | "degraded" | "failed" | null;
  /** As GitHub reported it when the repository was last read. */
  visibility: "unknown" | "public" | "private";
  /** The platform failed this run and the API would accept a retry. */
  can_retry: boolean;
}

export interface RunPage {
  items: Analysis[];
  next_cursor: string | null;
}

/** A directory of a run's inventory. Names are repository text: untrusted. */
export interface Folder {
  name: string;
  path: string;
  /** Files at any depth below it. */
  files: number;
  excluded: number;
  failed: number;
}

export interface TreePage {
  path: string;
  folders: Folder[];
  files: InventoryFile[];
  next_cursor: string | null;
}

export interface GraphNode {
  /** For a file node, the file's id. */
  id: string;
  type: "file" | "symbol";
  path: string;
  /** Imports in and out; null outside the overview. */
  imports: number | null;
}

/** The parts of the graph overview the workspace shows; drawing it is Phase 10. */
export interface GraphOverview {
  nodes: GraphNode[];
}

export interface Coverage {
  files: {
    total: number;
    included: number;
    excluded: number;
    excluded_by_reason: Record<string, number>;
    unsafe_paths: number;
  };
  languages: Record<string, number>;
  history: { requested_depth: number; commits: number; truncated: boolean };
  submodules: number;
  lfs_pointers: number;
  /** "completed", "no_supported_files", or "not_available" for a run made before parsing. */
  analysis: string;
  /** Configuration, build and documentation files shown as text; absent when there are none. */
  documents?: { eligible: number; kept: number; redacted: number };
  /** The next four are present only when the analysis completed. */
  parsing?: {
    parsed: number;
    partial: number;
    failed: number;
    skipped: number;
    memory_capped: boolean | null;
  };
  symbols?: { total: number; by_kind: Record<string, number>; truncated: boolean };
  imports?: { total: number; by_resolution: Record<string, number>; truncated: boolean };
  snippets?: { total: number; redacted: number; left_out_by_account_limit: number };
}

export interface InventoryFile {
  id: string;
  path: string;
  kind: "file" | "symlink" | "submodule";
  size_bytes: number;
  language: string | null;
  /** Null means the file is analysed if its language is supported. */
  exclusion_reason: string | null;
  /** Null for a file that was not given to the parser. */
  parse_status: "parsed" | "partial" | "failed" | "skipped" | null;
  parse_note: string | null;
  error_lines: number | null;
  symbol_count: number | null;
  import_count: number | null;
  /** A configuration, build or documentation file whose text was kept. */
  has_excerpt: boolean;
}

/** Stored text from a repository: capped, redacted and untrusted. */
export interface FileExcerpt {
  start_line: number;
  end_line: number;
  content: string;
  redacted: boolean;
}

/** Names, signatures and specifiers are text from the repository: untrusted. */
export interface SymbolEntry {
  id: string;
  file_id: string;
  path: string;
  parent_id: string | null;
  kind: string;
  name: string;
  qualified_name: string;
  signature: string;
  bases: string[];
  annotations: string[];
  start_line: number;
  end_line: number;
}

export interface SymbolPage {
  items: SymbolEntry[];
  next_cursor: string | null;
}

export interface SymbolDetail extends SymbolEntry {
  excerpt: { start_line: number; end_line: number; content: string; redacted: boolean } | null;
}

export interface ImportEntry {
  id: string;
  file_id: string;
  path: string;
  line: number;
  kind: string;
  specifier: string;
  names: string[];
  resolution: "internal" | "external" | "ambiguous" | "unresolved";
  target_file_id: string | null;
  target_path: string | null;
}

export interface ImportPage {
  items: ImportEntry[];
  next_cursor: string | null;
}

export interface FilePage {
  items: InventoryFile[];
  next_cursor: string | null;
}

export interface GitHubConnection {
  /** False when this server has no GitHub App, so nothing can be connected. */
  configured: boolean;
  connected: boolean;
  account_login: string | null;
  install_url: string | null;
}

export interface GitHubRepository {
  id: number;
  full_name: string;
  private: boolean;
  default_branch: string;
  size_kb: number;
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
  repository: { url: string } | { github_repository_id: number };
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
  submission_enabled: boolean;
  analyses: {
    limit: number;
    used: number;
    remaining: number;
    window_hours: number;
    next_available_at: string | null;
  };
  entries: UsageEntry[];
}
