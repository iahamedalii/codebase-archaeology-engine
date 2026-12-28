import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, NavLink, Outlet, useParams } from "react-router-dom";

import { cancelJob, getAnalysis, type Analysis, type JobStatus } from "../../lib/api";
import { isTerminal } from "../analyses/polling";
import { useJobStatus } from "../analyses/useJobStatus";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { buttonClass, linkClass, revisionWords } from "../repositories/shared";
import { StateMark } from "../repositories/StateMark";
import { ErrorLine } from "../system/ErrorLine";
import { Loading, Panel } from "../ui/Panel";
import { DeleteRun, RetryRun } from "./actions";
import type { RunContext } from "./useRun";
import { STAGE_WORDS } from "./words";

const GRAPH_POLL_MS = 5_000;

const tabClass = ({ isActive }: { isActive: boolean }): string =>
  `-mb-px border-b-2 px-1 py-2 text-secondary ${isActive ? "border-accent font-semibold" : "border-transparent text-ink-secondary hover:text-ink"}`;

function Progress({ job }: { job: JobStatus }) {
  const token = useApiToken();
  const client = useQueryClient();
  const cancel = useMutation({
    mutationFn: async () => cancelJob(await token(), job.id),
    onSuccess: () => client.invalidateQueries({ queryKey: ["job", job.id] }),
  });
  const over = isTerminal(job.state);
  return (
    <div role="status" className="space-y-2">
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

/** A run without results: what it is doing, or how it ended. No empty views are offered. */
function Unfinished({ run, job }: { run: Analysis; job: ReturnType<typeof useJobStatus> }) {
  const ended = run.status === "core_failed" || run.status === "cancelled";
  const title = run.status === "core_failed" ? "This run failed" : "Progress";
  return (
    <Panel title={run.status === "cancelled" ? "This run was cancelled" : title}>
      <div className="space-y-3">
        {job.data && <Progress job={job.data} />}
        {job.isError && <ErrorLine error={job.error} />}
        {ended && !run.can_retry && (
          <p>
            To make a new attempt, submit the repository again from{" "}
            <Link className={linkClass} to="/repositories">
              Repositories
            </Link>
            .
          </p>
        )}
        {run.can_retry && <RetryRun analysisId={run.id} />}
        {ended && <DeleteRun analysisId={run.id} />}
      </div>
    </Panel>
  );
}

/** The workspace of one run: identity on top, then its views once there are results. */
export function RunLayout() {
  const { analysisId = "" } = useParams();
  const { userId } = useAuth();
  const token = useApiToken();
  const client = useQueryClient();
  const run = useQuery({
    queryKey: ["account", userId, "analysis", analysisId],
    queryFn: async ({ signal }) => getAnalysis(await token(), analysisId, { signal }),
    // The graph is built after the results: ask again until it is settled.
    refetchInterval: (query) => {
      const graph = query.state.data?.graph_status;
      return graph === "pending" || graph === "writing" ? GRAPH_POLL_MS : false;
    },
  });
  // A finished run needs no polling: opening a saved result only reads it.
  const unfinished = run.data !== undefined && run.data.status !== "core_completed";
  const job = useJobStatus(unfinished ? run.data.job_id : null);
  const jobState = job.data?.state;
  useEffect(() => {
    // The job ended: read the run again for its status, commit and coverage.
    if (jobState !== undefined && isTerminal(jobState)) {
      void client.invalidateQueries({ queryKey: ["account", userId, "analysis", analysisId] });
    }
  }, [jobState, client, userId, analysisId]);
  const data = run.data;

  return (
    <div className="space-y-4">
      <p className="text-meta">
        <Link className={linkClass} to="/repositories">
          All repositories
        </Link>
      </p>
      {run.isPending && <Loading />}
      {run.isError && <ErrorLine error={run.error} />}
      {data && (
        <>
          <header className="space-y-1">
            <h1 className="break-all font-mono text-title font-semibold">
              {data.repository ?? "Repository"}
            </h1>
            <p className="flex flex-wrap gap-x-5 gap-y-1 text-secondary text-ink-secondary">
              <StateMark run={data} />
              <span className="break-all">{revisionWords(data.revision)}</span>
              {data.resolved_commit !== null && (
                <span className="font-mono" title={data.resolved_commit}>
                  {data.resolved_commit.slice(0, 12)}
                </span>
              )}
              {data.visibility !== "unknown" && (
                <span>{data.visibility === "private" ? "Private" : "Public"}</span>
              )}
            </p>
          </header>
          {data.status === "core_completed" ? (
            <>
              <nav aria-label="Result views" className="flex gap-5 border-b border-border">
                <NavLink to="." end className={tabClass}>
                  Overview
                </NavLink>
                <NavLink to="files" className={tabClass}>
                  Files
                </NavLink>
                <NavLink to="coverage" className={tabClass}>
                  Coverage
                </NavLink>
              </nav>
              <Outlet context={{ run: data } satisfies RunContext} />
            </>
          ) : (
            <Unfinished run={data} job={job} />
          )}
        </>
      )}
    </div>
  );
}
