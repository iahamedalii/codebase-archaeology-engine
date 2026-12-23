import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { completeGitHubConnect, isGitHubUrl } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { linkClass } from "../repositories/shared";
import { ErrorLine } from "../system/ErrorLine";

/** Where GitHub sends the person back. The server checks the state; this page only carries it. */
export function GitHubCallbackPage() {
  const [params] = useSearchParams();
  const code = params.get("code");
  const state = params.get("state");
  const { userId } = useAuth();
  const token = useApiToken();
  const client = useQueryClient();
  // A query, not an effect: the state works once, and one key means one request.
  const result = useQuery({
    queryKey: ["github-complete", state],
    enabled: code !== null && state !== null,
    retry: false,
    staleTime: Infinity,
    refetchOnMount: false,
    refetchOnReconnect: false,
    refetchOnWindowFocus: false,
    queryFn: async () => completeGitHubConnect(await token(), code ?? "", state ?? ""),
  });
  const done = result.data !== undefined;
  useEffect(() => {
    if (done) void client.invalidateQueries({ queryKey: ["account", userId] });
  }, [done, client, userId]);
  const data = result.data;

  return (
    <div className="space-y-4">
      <h1 className="text-title font-semibold">GitHub connection</h1>
      {(code === null || state === null) && (
        <p className="text-secondary">
          GitHub did not send an authorisation. Nothing was connected.
        </p>
      )}
      {result.isFetching && (
        <p className="text-secondary text-ink-secondary">Checking with GitHub…</p>
      )}
      {result.isError && <ErrorLine error={result.error} />}
      {data?.connected === true && (
        <p className="text-secondary">Connected to the GitHub account {data.account_login}.</p>
      )}
      {data?.connected === false && (
        <p className="max-w-prose text-secondary">
          The app is not installed on your account {data.account_login} yet.{" "}
          {isGitHubUrl(data.install_url) && (
            <a className={linkClass} href={data.install_url}>
              Install it and choose repositories
            </a>
          )}
        </p>
      )}
      <p className="text-secondary">
        <Link className={linkClass} to="/repositories">
          Back to repositories
        </Link>
      </p>
    </div>
  );
}
