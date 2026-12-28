// API answers the page tests share, shaped as backend/openapi/openapi.json describes them.
import { COMMIT, jsonResponse } from "./helpers";

export const ID = "5f3a2c1e-8b7d-4e6f-9a0b-1c2d3e4f5a6b";
export const connection = (over: Record<string, unknown> = {}) =>
  jsonResponse({
    configured: true,
    connected: false,
    account_login: null,
    install_url: "https://github.com/apps/codeatlas/installations/new",
    ...over,
  });

export const usage = (enabled: boolean) =>
  jsonResponse({
    submission_enabled: enabled,
    analyses: { limit: 2, used: 0, remaining: 2, window_hours: 24, next_available_at: null },
    entries: [],
  });

export const analysis = {
  id: ID,
  repository_source_id: ID,
  revision: { type: "default_branch", name: null },
  resolved_commit: COMMIT,
  engine_version: "0.6.0",
  status: "core_completed",
  retry_of: null,
  created_at: "2026-12-22T10:00:00Z",
  job_id: null,
  job_state: null,
  repository: "octo/demo",
  graph_status: "validated",
  graph_error_code: null,
  availability: "complete",
  visibility: "public",
  can_retry: false,
  coverage: {
    files: {
      total: 3,
      included: 2,
      excluded: 1,
      excluded_by_reason: { sensitive_name: 1 },
      unsafe_paths: 0,
    },
    languages: { python: 2 },
    history: { requested_depth: 100, commits: 100, truncated: true },
    submodules: 0,
    lfs_pointers: 0,
    analysis: "not_available",
  },
};

export const file = (over: Record<string, unknown>) => ({
  id: ID,
  path: "a.py",
  kind: "file",
  size_bytes: 9,
  language: null,
  exclusion_reason: null,
  parse_status: null,
  parse_note: null,
  error_lines: null,
  symbol_count: null,
  import_count: null,
  has_excerpt: false,
  ...over,
});

export const analysed = {
  ...analysis,
  engine_version: "0.7.0",
  coverage: {
    ...analysis.coverage,
    analysis: "completed",
    parsing: { parsed: 1, partial: 1, failed: 0, skipped: 0, memory_capped: true },
    symbols: { total: 2, by_kind: { class: 1, method: 1 }, truncated: false },
    imports: { total: 1, by_resolution: { internal: 1, external: 0 }, truncated: false },
    snippets: { total: 2, redacted: 1, left_out_by_account_limit: 0 },
  },
};
