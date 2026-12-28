import type { GraphStatus, InventoryFile, JobStatus } from "../../lib/api";

export const STAGE_WORDS: Record<JobStatus["stage"], string> = {
  queued: "Waiting for a worker",
  acquiring: "Copying the repository",
  inventory: "Listing files",
  parsing: "Parsing",
  analysis: "Analysing",
  persistence: "Saving",
  graph_projection: "Building the graph",
  cleanup: "Removing the temporary copy",
};

export const ANALYSIS_WORDS: Record<string, string> = {
  completed:
    "Declarations and imports as written in the code. Nothing was run, so anything decided while a program runs is not here.",
  no_supported_files:
    "No file here is in a language that can be parsed (Python, JavaScript, TypeScript, Java, C, C++, Shell). Kept configuration and documents can still be opened.",
  not_available: "Listed, not parsed: this run was made before code analysis existed.",
};

export const GRAPH_WORDS: Record<GraphStatus, string> = {
  none: "Not built",
  pending: "Waiting to be built",
  writing: "Being built",
  validated: "Built",
  failed: "Could not be built. The other results are not affected.",
};

const REASONS: Record<string, string> = {
  binary: "Binary",
  build_output: "Build output",
  generated: "Generated",
  lfs_pointer: "Git LFS pointer (not downloaded)",
  lockfile: "Lock file",
  minified: "Minified",
  sensitive_name: "May hold secrets (never read)",
  submodule: "Submodule (not fetched)",
  symlink: "Symbolic link (not followed)",
  too_large: "Too large",
  vendored: "Third-party code",
};
export const reasonWords = (reason: string): string => REASONS[reason] ?? reason;

const PARSE_NOTES: Record<string, string> = {
  resource_limit: "needed too much memory",
  timeout: "took too long",
  extractor_error: "could not be read",
  too_many_failures: "too many files before it failed",
};

export const isParsed = (file: InventoryFile): boolean =>
  file.parse_status === "parsed" || file.parse_status === "partial";

/** What happened to a file: why it was left out, or what parsing found. */
export function resultWords(file: InventoryFile): string {
  if (file.exclusion_reason !== null) return reasonWords(file.exclusion_reason);
  if (file.parse_status === null) return file.has_excerpt ? "Text kept" : "Listed only";
  if (file.parse_status === "failed" || file.parse_status === "skipped") {
    const note = file.parse_note === null ? "" : (PARSE_NOTES[file.parse_note] ?? file.parse_note);
    return `Not parsed: ${note}`;
  }
  const found = `${file.symbol_count ?? 0} declarations, ${file.import_count ?? 0} imports`;
  const lines = file.error_lines ?? 0;
  return file.parse_status === "partial" ? `${found}; ${lines} lines unreadable` : found;
}

export const counted = (counts: Record<string, number>): string =>
  Object.entries(counts)
    .filter(([, count]) => count > 0)
    .sort((a, b) => b[1] - a[1])
    .map(([name, count]) => `${name.replaceAll("_", " ")} ${count}`)
    .join(", ");
