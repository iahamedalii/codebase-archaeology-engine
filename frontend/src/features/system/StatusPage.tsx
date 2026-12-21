import { useQuery } from "@tanstack/react-query";

import { getHealth, getReadiness } from "../../lib/api";
import { ErrorLine } from "./ErrorLine";
import { useAfterDelay } from "./useAfterDelay";
import { SLOW_NOTICE_AFTER_MS, WAKE_UP_TIMEOUT_MS } from "./wakeUp";

function SlowNotice() {
  return (
    <p role="status" className="text-secondary text-ink-secondary">
      The API is taking longer than usual to respond. On the free demo hosting it sleeps when idle
      and can take about a minute to wake up. This page keeps waiting.
    </p>
  );
}

function shortCommit(commit: string | null): string {
  return commit === null ? "unknown (local run)" : commit.slice(0, 7);
}

export function StatusPage() {
  const health = useQuery({
    queryKey: ["system", "health"],
    queryFn: ({ signal }) => getHealth({ signal, timeoutMs: WAKE_UP_TIMEOUT_MS }),
  });
  const readiness = useQuery({
    queryKey: ["system", "readiness"],
    queryFn: ({ signal }) => getReadiness({ signal, timeoutMs: WAKE_UP_TIMEOUT_MS }),
  });
  const refreshing = health.isFetching || readiness.isFetching;
  const slow = useAfterDelay(health.isFetching || readiness.isFetching, SLOW_NOTICE_AFTER_MS);

  return (
    <div className="space-y-8">
      <header className="space-y-2">
        <h1 className="text-title font-semibold">System status</h1>
        <p className="text-secondary text-ink-secondary">
          Read live from the API. <em>Health</em> says the process is running. <em>Readiness</em>{" "}
          says what it depends on is usable: the sign-in signing keys and the database.
        </p>
      </header>

      <section aria-labelledby="health-heading" className="space-y-2 border-t border-border pt-4">
        <h2 id="health-heading" className="text-heading font-semibold">
          Health (liveness)
        </h2>
        {health.isPending && <p className="text-secondary text-ink-secondary">Checking…</p>}
        {slow && (health.isPending || readiness.isPending) && <SlowNotice />}
        {health.isError && <ErrorLine error={health.error} />}
        {health.data && (
          <dl className="grid grid-cols-[8rem_1fr] gap-y-1 text-secondary">
            <dt className="text-ink-secondary">Status</dt>
            <dd className="text-status-ok font-semibold">Alive ({health.data.status})</dd>
            <dt className="text-ink-secondary">Service</dt>
            <dd className="font-mono">{health.data.service}</dd>
            <dt className="text-ink-secondary">Version</dt>
            <dd className="font-mono">{health.data.version}</dd>
            <dt className="text-ink-secondary">Build</dt>
            <dd className="font-mono">{shortCommit(health.data.commit)}</dd>
          </dl>
        )}
      </section>

      <section aria-labelledby="ready-heading" className="space-y-2 border-t border-border pt-4">
        <h2 id="ready-heading" className="text-heading font-semibold">
          Readiness
        </h2>
        {readiness.isPending && <p className="text-secondary text-ink-secondary">Checking…</p>}
        {readiness.isError && <ErrorLine error={readiness.error} />}
        {readiness.data && (
          <div className="space-y-2 text-secondary">
            <p
              className={
                readiness.data.status === "ready"
                  ? "text-status-ok font-semibold"
                  : "text-status-error font-semibold"
              }
            >
              {readiness.data.status === "ready" ? "Ready" : "Not ready"}
            </p>
            {Object.keys(readiness.data.checks).length === 0 ? (
              <p className="text-ink-secondary">No dependency checks are registered yet.</p>
            ) : (
              <ul className="space-y-1">
                {Object.entries(readiness.data.checks).map(([name, result]) => (
                  <li key={name}>
                    <span className="font-mono">{name}</span>:{" "}
                    <span
                      className={
                        result === "ok"
                          ? "text-status-ok"
                          : result === "degraded"
                            ? "text-status-warn"
                            : "text-status-error"
                      }
                    >
                      {result === "ok" ? "ok" : result === "degraded" ? "degraded" : "failing"}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <button
        type="button"
        disabled={refreshing}
        onClick={() => {
          void health.refetch();
          void readiness.refetch();
        }}
        className="rounded-sm border border-border-strong px-3 py-1.5 text-secondary hover:bg-surface-subtle disabled:text-ink-secondary"
      >
        {refreshing ? "Checking…" : "Check again"}
      </button>
    </div>
  );
}
