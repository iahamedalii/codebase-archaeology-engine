import { useMutation, useQueryClient, type UseQueryResult } from "@tanstack/react-query";

import {
  beginGitHubConnect,
  disconnectGitHub,
  isGitHubUrl,
  type GitHubConnection,
} from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { buttonClass, linkClass } from "./shared";

export function GitHubAccess({ connection }: { connection: UseQueryResult<GitHubConnection> }) {
  const token = useApiToken();
  const { userId } = useAuth();
  const client = useQueryClient();
  const connect = useMutation({
    mutationFn: async () => {
      window.location.assign(await beginGitHubConnect(await token()));
    },
  });
  const disconnect = useMutation({
    mutationFn: async () => disconnectGitHub(await token()),
    onSuccess: () => client.invalidateQueries({ queryKey: ["account", userId] }),
  });
  const data = connection.data;
  const install = data && isGitHubUrl(data.install_url) ? data.install_url : null;

  return (
    <section aria-labelledby="github-access" className="space-y-2">
      <h2 id="github-access" className="text-heading font-semibold">
        Private repository access
      </h2>
      {connection.isPending && <p className="text-secondary text-ink-secondary">Loading…</p>}
      {connection.isError && <ErrorLine error={connection.error} />}
      {data && !data.configured && (
        <p className="text-secondary text-ink-secondary">
          Connecting GitHub is not set up on this server. Public repositories are not affected.
        </p>
      )}
      {data?.configured && (
        <>
          <p className="max-w-prose text-secondary text-ink-secondary">
            {data.connected
              ? `Connected to the GitHub account ${data.account_login ?? ""}. Access is read-only and limited to the repositories you chose on GitHub.`
              : "Public repositories need nothing. For a private one, install the CodeAtlas GitHub App on your own account and choose which repositories it may read. Organisation accounts are not supported."}
          </p>
          <div className="flex flex-wrap items-center gap-4">
            {data.connected ? (
              <button
                type="button"
                className={buttonClass}
                disabled={disconnect.isPending}
                onClick={() => {
                  disconnect.mutate();
                }}
              >
                Disconnect
              </button>
            ) : (
              <button
                type="button"
                className={buttonClass}
                disabled={connect.isPending}
                onClick={() => {
                  connect.mutate();
                }}
              >
                Connect GitHub
              </button>
            )}
            {install !== null && (
              <a className={`${linkClass} text-secondary`} href={install}>
                {data.connected ? "Change which repositories" : "Install the App"}
              </a>
            )}
          </div>
          {data.connected && (
            <p className="text-secondary text-ink-secondary">
              Disconnecting stops future access and keeps your saved results.
            </p>
          )}
        </>
      )}
      {connect.isError && <ErrorLine error={connect.error} />}
      {disconnect.isError && <ErrorLine error={disconnect.error} />}
    </section>
  );
}
