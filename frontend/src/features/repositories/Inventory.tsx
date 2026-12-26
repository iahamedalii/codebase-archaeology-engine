import { useInfiniteQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";

import { listAnalysisFiles, type Coverage, type InventoryFile } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { FileDetail, FileText } from "./FileDetail";
import { buttonClass, linkClass } from "./shared";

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
const reasonWords = (reason: string): string => REASONS[reason] ?? reason;

const PARSE_NOTES: Record<string, string> = {
  resource_limit: "needed too much memory",
  timeout: "took too long",
  extractor_error: "could not be read",
  too_many_failures: "too many files before it failed",
};

/** What happened to a file: why it was left out, or what parsing found. */
const isParsed = (file: InventoryFile): boolean =>
  file.parse_status === "parsed" || file.parse_status === "partial";

function resultWords(file: InventoryFile): string {
  if (file.exclusion_reason !== null) return reasonWords(file.exclusion_reason);
  if (file.parse_status === null) return file.has_excerpt ? "Text kept" : "";
  if (file.parse_status === "failed" || file.parse_status === "skipped") {
    const note = file.parse_note === null ? "" : (PARSE_NOTES[file.parse_note] ?? file.parse_note);
    return `Not parsed: ${note}`;
  }
  const found = `${file.symbol_count ?? 0} declarations, ${file.import_count ?? 0} imports`;
  const lines = file.error_lines ?? 0;
  return file.parse_status === "partial" ? `${found}; ${lines} lines unreadable` : found;
}

const counted = (counts: Record<string, number>): string =>
  Object.entries(counts)
    .filter(([, count]) => count > 0)
    .map(([name, count]) => `${name.replaceAll("_", " ")} ${count}`)
    .join(", ");

function AnalysisTotals({ coverage }: { coverage: Coverage }) {
  const { parsing, symbols, imports, snippets } = coverage;
  if (!parsing || !symbols || !imports || !snippets) return null;
  const { parsed, partial, failed, skipped } = parsing;
  return (
    <>
      <p>Files parsed: {counted({ completely: parsed, partly: partial, failed, skipped })}.</p>
      <p>
        {symbols.total} declarations{symbols.total > 0 && `: ${counted(symbols.by_kind)}`}.
      </p>
      <p>
        {imports.total} imports{imports.total > 0 && `: ${counted(imports.by_resolution)}`}.
      </p>
      <p>
        {snippets.total} excerpts kept, {snippets.redacted} with something redacted.
        {snippets.left_out_by_account_limit > 0 &&
          ` ${snippets.left_out_by_account_limit} left out: your account's storage limit.`}
      </p>
      {(symbols.truncated || imports.truncated) && (
        <p className="text-status-warning">A per-run limit was reached: the lists are cut off.</p>
      )}
      {parsing.memory_capped === false && (
        <p className="text-status-warning">This worker could not limit the parser's memory.</p>
      )}
    </>
  );
}

export function CoverageSummary({ coverage }: { coverage: Coverage }) {
  const { files, history } = coverage;
  const languages = Object.entries(coverage.languages);
  return (
    <section aria-labelledby="coverage" className="space-y-2 text-secondary">
      <h2 id="coverage" className="text-heading font-semibold">
        Coverage
      </h2>
      <p>
        {files.total} entries: {files.included} to analyse, {files.excluded} left out.
      </p>
      <p>
        {languages.length === 0
          ? "No file in a supported language."
          : languages.map(([language, count]) => `${language} ${count}`).join(", ")}
      </p>
      <p>
        History copied: {history.commits} {history.commits === 1 ? "commit" : "commits"}
        {history.truncated ? ` (limited to a depth of ${history.requested_depth})` : ""}.
      </p>
      <AnalysisTotals coverage={coverage} />
      {coverage.documents && (
        <p>
          {coverage.documents.kept} of {coverage.documents.eligible} configuration and document
          files kept as text, {coverage.documents.redacted} with something redacted.
          {coverage.documents.kept < coverage.documents.eligible &&
            " The rest are past the storage limits, or empty."}
        </p>
      )}
      {files.excluded > 0 && (
        <ul className="list-disc pl-5 text-ink-secondary">
          {Object.entries(files.excluded_by_reason).map(([reason, count]) => (
            <li key={reason}>
              {reasonWords(reason)}: {count}
            </li>
          ))}
          {files.unsafe_paths > 0 && <li>Unsafe or unreadable names: {files.unsafe_paths}</li>}
        </ul>
      )}
    </section>
  );
}

const FILTERS = [
  { label: "All", excluded: null },
  { label: "To analyse", excluded: false },
  { label: "Left out", excluded: true },
] as const;

export function FileList({ analysisId }: { analysisId: string }) {
  const { userId } = useAuth();
  const token = useApiToken();
  const [excluded, setExcluded] = useState<boolean | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const files = useInfiniteQuery({
    queryKey: ["account", userId, "files", analysisId, excluded],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) =>
      listAnalysisFiles(await token(), analysisId, { excluded, cursor: pageParam }, { signal }),
    getNextPageParam: (page) => page.next_cursor,
  });
  const items = files.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <section aria-labelledby="files" className="space-y-2">
      <h2 id="files" className="text-heading font-semibold">
        Files
      </h2>
      <div className="flex gap-2">
        {FILTERS.map((filter) => (
          <button
            key={filter.label}
            type="button"
            aria-pressed={excluded === filter.excluded}
            className={`${buttonClass} aria-pressed:border-accent aria-pressed:font-semibold`}
            onClick={() => {
              setExcluded(filter.excluded);
            }}
          >
            {filter.label}
          </button>
        ))}
      </div>
      {files.isError && <ErrorLine error={files.error} />}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-secondary">
          <thead className="border-b border-border text-ink-secondary">
            <tr>
              <th className="py-1 pr-4 font-normal">Path</th>
              <th className="py-1 pr-4 font-normal">Language</th>
              <th className="py-1 pr-4 text-right font-normal">Bytes</th>
              <th className="py-1 font-normal">Result</th>
            </tr>
          </thead>
          <tbody>
            {items.map((file) => (
              <Fragment key={file.path}>
                <tr className="border-b border-border">
                  <td className="break-all py-1 pr-4 font-mono">
                    {isParsed(file) || file.has_excerpt ? (
                      <button
                        type="button"
                        className={`${linkClass} text-left`}
                        aria-expanded={open === file.id}
                        onClick={() => {
                          setOpen(open === file.id ? null : file.id);
                        }}
                      >
                        {file.path}
                      </button>
                    ) : (
                      file.path
                    )}
                  </td>
                  <td className="py-1 pr-4">{file.language ?? ""}</td>
                  <td className="py-1 pr-4 text-right">{file.size_bytes.toLocaleString()}</td>
                  <td className="py-1">{resultWords(file)}</td>
                </tr>
                {open === file.id && (
                  <tr className="border-b border-border">
                    <td colSpan={4} className="py-2 pl-4">
                      {isParsed(file) ? (
                        <FileDetail analysisId={analysisId} fileId={file.id} />
                      ) : (
                        <FileText analysisId={analysisId} fileId={file.id} />
                      )}
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      {files.hasNextPage && (
        <button
          type="button"
          className={buttonClass}
          disabled={files.isFetchingNextPage}
          onClick={() => {
            void files.fetchNextPage();
          }}
        >
          Show more
        </button>
      )}
    </section>
  );
}
