import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { getGitHubConnection, getUsage, listAnalyses, type Analysis } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { WAKE_UP_TIMEOUT_MS } from "../system/wakeUp";
import { GitHubAccess } from "./GitHubAccess";
import { linkClass, revisionWords, statusWord } from "./shared";
import { SubmitForm } from "./SubmitForm";

function Runs({ runs }: { runs: Analysis[] }) {
  if (runs.length === 0) {
    return <p className="text-secondary text-ink-secondary">Nothing yet.</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-secondary">
        <thead className="border-b border-border text-ink-secondary">
          <tr>
            <th className="py-1 pr-4 font-normal">Repository</th>
            <th className="py-1 pr-4 font-normal">Revision</th>
            <th className="py-1 pr-4 font-normal">Status</th>
            <th className="py-1 font-normal">Submitted</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr key={run.id} className="border-b border-border">
              <td className="break-all py-1.5 pr-4">
                <Link className={linkClass} to={`/analyses/${run.id}`}>
                  {run.repository ?? "Removed repository"}
                </Link>
              </td>
              <td className="py-1.5 pr-4 font-mono">{revisionWords(run.revision)}</td>
              <td className="py-1.5 pr-4">{statusWord(run.status)}</td>
              <td className="py-1.5">{new Date(run.created_at).toLocaleString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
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
  const runs = useQuery({
    queryKey: ["account", userId, "analyses"],
    queryFn: async ({ signal }) =>
      listAnalyses(await token(), { signal, timeoutMs: WAKE_UP_TIMEOUT_MS }),
  });

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <h1 className="text-title font-semibold">Repositories</h1>
        <p className="max-w-prose text-secondary text-ink-secondary">
          A repository is copied, its files are listed and the copy is deleted. Code is never run.
          Analysis of the code is not built yet.{" "}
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
          Your repositories
        </h2>
        {runs.isPending && <p className="text-secondary text-ink-secondary">Loading…</p>}
        {runs.isError && <ErrorLine error={runs.error} />}
        {runs.data && <Runs runs={runs.data} />}
      </section>
    </div>
  );
}
