import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";

import { listAnalysisFiles, type Coverage } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { buttonClass } from "./shared";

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
              <th className="py-1 font-normal">Left out because</th>
            </tr>
          </thead>
          <tbody>
            {items.map((file) => (
              <tr key={file.path} className="border-b border-border">
                <td className="break-all py-1 pr-4 font-mono">{file.path}</td>
                <td className="py-1 pr-4">{file.language ?? ""}</td>
                <td className="py-1 pr-4 text-right">{file.size_bytes.toLocaleString()}</td>
                <td className="py-1">
                  {file.exclusion_reason === null ? "" : reasonWords(file.exclusion_reason)}
                </td>
              </tr>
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
