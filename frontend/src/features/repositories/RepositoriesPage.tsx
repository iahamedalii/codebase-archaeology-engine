import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { getGitHubConnection, getUsage, listAnalyses, type Analysis } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { WAKE_UP_TIMEOUT_MS } from "../system/wakeUp";
import { Loading, MoreButton } from "../ui/Panel";
import { GitHubAccess } from "./GitHubAccess";
import { linkClass, revisionWords } from "./shared";
import { StateMark } from "./StateMark";
import { SubmitForm } from "./SubmitForm";

function Runs({ runs }: { runs: Analysis[] }) {
  if (runs.length === 0) {
    return <p className="text-secondary text-ink-secondary">Nothing yet.</p>;
  }
  return (
    <ul className="divide-y divide-border rounded-md border border-border text-secondary">
      {runs.map((run) => (
        <li
          key={run.id}
          className="flex flex-col gap-1 px-3 py-2 sm:flex-row sm:items-baseline sm:justify-between sm:gap-4"
        >
          <div className="min-w-0">
            <Link
              className={`${linkClass} break-all font-mono font-semibold`}
              to={`/analyses/${run.id}`}
            >
              {run.repository ?? "Removed repository"}
            </Link>
            <p className="flex flex-wrap gap-x-4 text-meta text-ink-secondary">
              <span className="break-all">{revisionWords(run.revision)}</span>
              {run.resolved_commit !== null && (
                <span className="font-mono">{run.resolved_commit.slice(0, 12)}</span>
              )}
              {run.coverage && <span>{run.coverage.files.total} files</span>}
              <span>Engine {run.engine_version}</span>
              <span>{new Date(run.created_at).toLocaleString()}</span>
            </p>
          </div>
          <span className="shrink-0">
            <StateMark run={run} />
          </span>
        </li>
      ))}
    </ul>
  );
}

export function RepositoriesPage() {
  const { userId } = useAuth();
  const token = useApiToken();
  const connection = useQuery({
    queryKey: ["account", userId, "github"],
    queryFn: async ({ signal }) =>
      getGitHubConnection(await token(), { signal, timeoutMs: WAKE_UP_TIMEOUT_MS }),
  });
  const usage = useQuery({
    queryKey: ["account", userId, "usage"],
    queryFn: async ({ signal }) =>
      getUsage(await token(), { signal, timeoutMs: WAKE_UP_TIMEOUT_MS }),
  });
  const runs = useInfiniteQuery({
    queryKey: ["account", userId, "analyses"],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) =>
      listAnalyses(await token(), pageParam, { signal, timeoutMs: WAKE_UP_TIMEOUT_MS }),
    getNextPageParam: (page) => page.next_cursor,
  });

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-title font-semibold">Repositories</h1>
        <p className="max-w-prose text-secondary text-ink-secondary">
          A repository is copied, read and parsed, and the copy is deleted. Code is never run.{" "}
          <Link className={linkClass} to="/privacy">
            What is stored
          </Link>
        </p>
      </div>
      <GitHubAccess connection={connection} />
      {usage.isError && <ErrorLine error={usage.error} />}
      {usage.data && (
        <SubmitForm usage={usage.data} connected={connection.data?.connected === true} />
      )}
      <section aria-labelledby="runs" className="space-y-2">
        <h2 id="runs" className="text-heading font-semibold">
          Saved results
        </h2>
        {runs.isPending && <Loading />}
        {runs.isError && <ErrorLine error={runs.error} />}
        {runs.data && <Runs runs={runs.data.pages.flatMap((page) => page.items)} />}
        {runs.hasNextPage && (
          <MoreButton
            busy={runs.isFetchingNextPage}
            onClick={() => {
              void runs.fetchNextPage();
            }}
          />
        )}
      </section>
    </div>
  );
}
