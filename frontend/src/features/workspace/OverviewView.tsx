import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { getAnalysisGraph, getAnalysisTree, type Analysis, type Coverage } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { linkClass, revisionWords } from "../repositories/shared";
import { ErrorLine } from "../system/ErrorLine";
import { Facts, Loading, Panel } from "../ui/Panel";
import { AnalyseAgain, DeleteRun, RetryGraph } from "./actions";
import { useRun } from "./useRun";
import { ANALYSIS_WORDS, GRAPH_WORDS, counted } from "./words";

const SHOWN = 8;

function Contents({ coverage }: { coverage: Coverage }) {
  const { files, parsing, symbols, imports } = coverage;
  const languages = counted(coverage.languages);
  const unread = parsing ? parsing.failed + parsing.partial + parsing.skipped : 0;
  return (
    <Panel title="Contents">
      <div className="space-y-3">
        <p>{ANALYSIS_WORDS[coverage.analysis] ?? ANALYSIS_WORDS["not_available"]}</p>
        <Facts
          rows={[
            ["Files", `${files.total} listed, ${files.excluded} left out`],
            ["Languages", languages || "None supported"],
            ...(symbols ? [["Declarations", symbols.total] as const] : []),
            ...(imports ? [["Imports", imports.total] as const] : []),
          ]}
        />
        {(unread > 0 || symbols?.truncated || imports?.truncated) && (
          <p className="text-status-warn">
            {unread > 0 && `${unread} files were not fully parsed. `}
            {(symbols?.truncated || imports?.truncated) && "A per-run limit cut the lists off."}
          </p>
        )}
        <p>
          <Link className={linkClass} to="coverage">
            What was covered
          </Link>
        </p>
      </div>
    </Panel>
  );
}

function TopFolders({ analysisId }: { analysisId: string }) {
  const { userId } = useAuth();
  const token = useApiToken();
  const root = useQuery({
    queryKey: ["account", userId, "tree-top", analysisId],
    queryFn: async ({ signal }) =>
      getAnalysisTree(await token(), analysisId, { path: "", cursor: null }, { signal }),
  });
  const folders = [...(root.data?.folders ?? [])].sort((a, b) => b.files - a.files);
  return (
    <Panel title="Largest top-level folders">
      {root.isPending && <Loading />}
      {root.isError && <ErrorLine error={root.error} />}
      {root.isSuccess && folders.length === 0 && <p>Every file is at the top level.</p>}
      <ul>
        {folders.slice(0, SHOWN).map((folder) => (
          <li key={folder.path} className="flex justify-between gap-3 py-0.5">
            <Link
              className={`${linkClass} min-w-0 break-all font-mono`}
              to={`files?${new URLSearchParams({ dir: folder.path }).toString()}`}
            >
              {folder.name}/
            </Link>
            <span className="shrink-0 text-ink-secondary">{folder.files} files</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Connected({ run }: { run: Analysis }) {
  const { userId } = useAuth();
  const token = useApiToken();
  const built = run.graph_status === "validated";
  const graph = useQuery({
    queryKey: ["account", userId, "graph", run.id],
    enabled: built,
    queryFn: async ({ signal }) => getAnalysisGraph(await token(), run.id, SHOWN, { signal }),
  });
  const files = graph.data?.nodes.filter((node) => node.type === "file") ?? [];
  return (
    <Panel title="Most connected files" aside={built ? "Imports in and out" : undefined}>
      {!built && (
        <div className="space-y-2">
          <p role="status">Dependency graph: {GRAPH_WORDS[run.graph_status]}</p>
          {run.graph_status === "failed" && <RetryGraph analysisId={run.id} />}
        </div>
      )}
      {built && graph.isPending && <Loading />}
      {graph.isError && <ErrorLine error={graph.error} />}
      {graph.isSuccess && files.length === 0 && <p>No file imports another file here.</p>}
      <ul>
        {files.map((node) => (
          <li key={node.id} className="flex justify-between gap-3 py-0.5">
            <Link
              className={`${linkClass} min-w-0 break-all font-mono`}
              to={`files?file=${node.id}`}
            >
              {node.path}
            </Link>
            <span className="shrink-0 text-ink-secondary">{node.imports}</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

export function OverviewView() {
  const run = useRun();
  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="This result">
          <Facts
            rows={[
              ["Revision", revisionWords(run.revision)],
              ["Commit", <span className="font-mono">{run.resolved_commit}</span>],
              ["Submitted", new Date(run.created_at).toLocaleString()],
              ["Engine version", run.engine_version],
              ["Source", run.visibility === "unknown" ? "Not recorded" : run.visibility],
            ]}
          />
        </Panel>
        {run.coverage && <Contents coverage={run.coverage} />}
        <TopFolders analysisId={run.id} />
        <Connected run={run} />
      </div>
      <div className="flex flex-wrap items-start gap-3 border-t border-border pt-4 text-secondary">
        <AnalyseAgain run={run} />
        <DeleteRun analysisId={run.id} />
      </div>
    </div>
  );
}
