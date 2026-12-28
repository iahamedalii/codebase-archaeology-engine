import { useInfiniteQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { listAnalysisFiles, type Coverage } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { linkClass } from "../repositories/shared";
import { ErrorLine } from "../system/ErrorLine";
import { Facts, Loading, MoreButton, Panel } from "../ui/Panel";
import { useRun } from "./useRun";
import { ANALYSIS_WORDS, counted, reasonWords } from "./words";

function Inventory({ coverage }: { coverage: Coverage }) {
  const { files, history, documents } = coverage;
  return (
    <Panel title="Files and history">
      <div className="space-y-2">
        <p>
          {files.total} entries: {files.included} to analyse, {files.excluded} left out.
        </p>
        <Facts
          rows={[
            ["Languages", counted(coverage.languages) || "No file in a supported language"],
            [
              "History copied",
              `${history.commits} ${history.commits === 1 ? "commit" : "commits"}${history.truncated ? ` (limited to a depth of ${history.requested_depth})` : ""}`,
            ],
            ["Submodules", `${coverage.submodules} (not fetched)`],
            ["Git LFS pointers", `${coverage.lfs_pointers} (not downloaded)`],
            ...(files.unsafe_paths > 0
              ? [["Unsafe or unreadable names", files.unsafe_paths] as const]
              : []),
          ]}
        />
        {documents && (
          <p>
            {documents.kept} of {documents.eligible} configuration and document files kept as text,{" "}
            {documents.redacted} with something redacted.
            {documents.kept < documents.eligible &&
              " The rest are past the storage limits, or empty."}
          </p>
        )}
      </div>
    </Panel>
  );
}

function Parsing({ coverage }: { coverage: Coverage }) {
  const { parsing, symbols, imports, snippets } = coverage;
  return (
    <Panel title="Parsing">
      <div className="space-y-2">
        <p>{ANALYSIS_WORDS[coverage.analysis] ?? ANALYSIS_WORDS["not_available"]}</p>
        {parsing && symbols && imports && snippets && (
          <>
            <p>
              Files parsed:{" "}
              {counted({
                completely: parsing.parsed,
                partly: parsing.partial,
                failed: parsing.failed,
                skipped: parsing.skipped,
              })}
              .
            </p>
            <p>
              {symbols.total} declarations{symbols.total > 0 && `: ${counted(symbols.by_kind)}`}.
            </p>
            <p>
              {imports.total} imports
              {imports.total > 0 && `: ${counted(imports.by_resolution)}`}.
            </p>
            <p>
              {snippets.total} excerpts kept, {snippets.redacted} with something redacted.
              {snippets.left_out_by_account_limit > 0 &&
                ` ${snippets.left_out_by_account_limit} left out: your account's storage limit.`}
            </p>
            {(symbols.truncated || imports.truncated) && (
              <p className="text-status-warn">
                A per-run limit was reached: the lists are cut off.
              </p>
            )}
            {parsing.memory_capped === false && (
              <p className="text-status-warn">This worker could not limit the parser's memory.</p>
            )}
          </>
        )}
      </div>
    </Panel>
  );
}

function LeftOut({ analysisId, coverage }: { analysisId: string; coverage: Coverage }) {
  const { userId } = useAuth();
  const token = useApiToken();
  const files = useInfiniteQuery({
    queryKey: ["account", userId, "left-out", analysisId],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) =>
      listAnalysisFiles(
        await token(),
        analysisId,
        { excluded: true, cursor: pageParam },
        { signal },
      ),
    getNextPageParam: (page) => page.next_cursor,
  });
  const items = files.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <Panel title="Left out" aside={counted(coverageReasons(coverage))}>
      {files.isPending && <Loading />}
      {files.isError && <ErrorLine error={files.error} />}
      {files.isSuccess && items.length === 0 && <p>Nothing was left out.</p>}
      <ul>
        {items.map((file) => (
          <li
            key={file.id}
            className="flex flex-wrap justify-between gap-x-3 border-b border-border py-1 last:border-b-0"
          >
            <Link
              className={`${linkClass} min-w-0 break-all font-mono`}
              to={`../files?file=${file.id}`}
              relative="path"
            >
              {file.path}
            </Link>
            <span className="text-ink-secondary">{reasonWords(file.exclusion_reason ?? "")}</span>
          </li>
        ))}
      </ul>
      {files.hasNextPage && (
        <MoreButton
          busy={files.isFetchingNextPage}
          onClick={() => {
            void files.fetchNextPage();
          }}
        />
      )}
    </Panel>
  );
}

const coverageReasons = (coverage: Coverage): Record<string, number> =>
  Object.fromEntries(
    Object.entries(coverage.files.excluded_by_reason).map(([reason, count]) => [
      reasonWords(reason),
      count,
    ]),
  );

export function CoverageView() {
  const run = useRun();
  if (run.coverage === null) return <p className="text-secondary">No coverage was recorded.</p>;
  return (
    <div className="space-y-4">
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Inventory coverage={run.coverage} />
        <Parsing coverage={run.coverage} />
      </div>
      <LeftOut analysisId={run.id} coverage={run.coverage} />
    </div>
  );
}
