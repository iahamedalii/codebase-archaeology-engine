import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import {
  cancelJob,
  deleteAnalysis,
  getAnalysis,
  retryAnalysisGraph,
  type GraphStatus,
  type JobStatus,
} from "../../lib/api";
import { isTerminal } from "../analyses/polling";
import { useJobStatus } from "../analyses/useJobStatus";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { CoverageSummary, FileList } from "./Inventory";
import { buttonClass, linkClass, revisionWords, statusWord } from "./shared";

const STAGE_WORDS: Record<JobStatus["stage"], string> = {
  queued: "Waiting for a worker",
  acquiring: "Copying the repository",
  inventory: "Listing files",
  parsing: "Parsing",
  analysis: "Analysing",
  persistence: "Saving",
  graph_projection: "Building the graph",
  cleanup: "Removing the temporary copy",
};

const ANALYSIS_WORDS: Record<string, string> = {
  completed:
    "Declarations and imports as written in the code. Nothing was run, so anything decided while a program runs is not here. Choose a file to see them.",
  no_supported_files:
    "No file here is in a language that can be parsed (Python, JavaScript, TypeScript, Java, C, C++, Shell). Kept configuration and documents can still be opened.",
  not_available: "Listed, not parsed: this run was made before code analysis existed.",
};

const GRAPH_WORDS: Record<GraphStatus, string> = {
  none: "Not built",
  pending: "Waiting to be built",
  writing: "Being built",
  validated: "Built",
  failed: "Could not be built. The results on this page are not affected.",
};
const GRAPH_POLL_MS = 5_000;

const isBuilding = (status: GraphStatus | undefined) =>
  status === "pending" || status === "writing";

function GraphLine({ analysisId, status }: { analysisId: string; status: GraphStatus }) {
  const token = useApiToken();
  const client = useQueryClient();
  const retry = useMutation({
    mutationFn: async () => retryAnalysisGraph(await token(), analysisId),
    onSuccess: () => client.invalidateQueries({ queryKey: ["account"] }),
  });
  return (
    <div className="space-y-2">
      <p role="status">{GRAPH_WORDS[status]}</p>
      {status === "failed" && (
        <button
          type="button"
          className={buttonClass}
          disabled={retry.isPending}
          onClick={() => {
            retry.mutate();
          }}
        >
          Retry graph
        </button>
      )}
      {retry.isError && <ErrorLine error={retry.error} />}
    </div>
  );
}

function Progress({ job }: { job: JobStatus }) {
  const token = useApiToken();
  const client = useQueryClient();
  const cancel = useMutation({
    mutationFn: async () => cancelJob(await token(), job.id),
    onSuccess: () => client.invalidateQueries({ queryKey: ["job", job.id] }),
  });
  const over = isTerminal(job.state);
  return (
    <div role="status" className="space-y-2 text-secondary">
      {!over && (
        <p>
          {job.cancel_requested
            ? "Cancelling. This takes a few seconds."
            : `${STAGE_WORDS[job.stage]}…`}
          {job.retry_at !== null &&
            ` A retry may start after ${new Date(job.retry_at).toLocaleTimeString()}.`}
        </p>
      )}
      {job.failure && (
        <p className="text-status-error">
          {job.failure.message}
          {job.correlation_id !== null && (
            <span className="font-mono"> Reference: {job.correlation_id}</span>
          )}
        </p>
      )}
      {!over && !job.cancel_requested && (
        <button
          type="button"
          className={buttonClass}
          disabled={cancel.isPending}
          onClick={() => {
            cancel.mutate();
          }}
        >
          Cancel
        </button>
      )}
      {cancel.isError && <ErrorLine error={cancel.error} />}
    </div>
  );
}

function Delete({ analysisId }: { analysisId: string }) {
  const token = useApiToken();
  const navigate = useNavigate();
  const client = useQueryClient();
  const [asked, setAsked] = useState(false);
  const remove = useMutation({
    mutationFn: async () => deleteAnalysis(await token(), analysisId),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["account"] });
      await navigate("/repositories");
    },
  });
  return (
    <div className="space-y-2 border-t border-border pt-4 text-secondary">
      {asked ? (
        <div className="flex flex-wrap items-center gap-3">
          <span>Delete this result? It cannot be undone and does not give back a run.</span>
          <button
            type="button"
            className={`${buttonClass} text-status-error`}
            disabled={remove.isPending}
            onClick={() => {
              remove.mutate();
            }}
          >
            Yes, delete
          </button>
          <button
            type="button"
            className={buttonClass}
            onClick={() => {
              setAsked(false);
            }}
          >
            Keep it
          </button>
        </div>
      ) : (
        <button
          type="button"
          className={buttonClass}
          onClick={() => {
            setAsked(true);
          }}
        >
          Delete
        </button>
      )}
      {remove.isError && <ErrorLine error={remove.error} />}
    </div>
  );
}

export function AnalysisPage() {
  const { analysisId = "" } = useParams();
  const { userId } = useAuth();
  const token = useApiToken();
  const client = useQueryClient();
  const run = useQuery({
    queryKey: ["account", userId, "analysis", analysisId],
    queryFn: async ({ signal }) => getAnalysis(await token(), analysisId, { signal }),
    // The graph is built after the results: ask again until it is settled.
    refetchInterval: (query) =>
      isBuilding(query.state.data?.graph_status) ? GRAPH_POLL_MS : false,
  });
  const job = useJobStatus(run.data?.job_id ?? null);
  const jobState = job.data?.state;
  useEffect(() => {
    // The job ended: read the run again for its commit and coverage.
    if (jobState !== undefined && isTerminal(jobState)) {
      void client.invalidateQueries({ queryKey: ["account", userId, "analysis", analysisId] });
    }
  }, [jobState, client, userId, analysisId]);
  const data = run.data;

  return (
    <div className="space-y-6">
      <p className="text-secondary">
        <Link className={linkClass} to="/repositories">
          All repositories
        </Link>
      </p>
      {run.isPending && <p className="text-secondary text-ink-secondary">Loading…</p>}
      {run.isError && <ErrorLine error={run.error} />}
      {data && (
        <>
          <h1 className="break-all text-title font-semibold">{data.repository ?? "Repository"}</h1>
          <dl className="grid grid-cols-[8rem_1fr] gap-y-1 text-secondary">
            <dt className="text-ink-secondary">Status</dt>
            <dd>{statusWord(data.status)}</dd>
            <dt className="text-ink-secondary">Revision</dt>
            <dd className="break-all font-mono">{revisionWords(data.revision)}</dd>
            <dt className="text-ink-secondary">Commit</dt>
            <dd className="break-all font-mono">{data.resolved_commit ?? "Not known yet"}</dd>
            <dt className="text-ink-secondary">Submitted</dt>
            <dd>{new Date(data.created_at).toLocaleString()}</dd>
            {data.status === "core_completed" && (
              <>
                <dt className="text-ink-secondary">Dependency graph</dt>
                <dd>
                  <GraphLine analysisId={data.id} status={data.graph_status} />
                </dd>
              </>
            )}
          </dl>
          {job.data && <Progress job={job.data} />}
          {job.isError && <ErrorLine error={job.error} />}
          {data.status === "core_completed" && data.coverage && (
            <>
              <p className="max-w-prose text-secondary text-ink-secondary">
                {ANALYSIS_WORDS[data.coverage.analysis] ?? ANALYSIS_WORDS["not_available"]}
              </p>
              <CoverageSummary coverage={data.coverage} />
              <FileList analysisId={data.id} />
            </>
          )}
          <Delete analysisId={data.id} />
        </>
      )}
    </div>
  );
}
