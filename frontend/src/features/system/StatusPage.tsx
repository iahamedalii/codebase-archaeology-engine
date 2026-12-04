import { useQuery } from "@tanstack/react-query";

import { ApiError, getHealth, getReadiness } from "../../lib/api";

function ErrorLine({ error }: { error: unknown }) {
  const apiError = error instanceof ApiError ? error : null;
  return (
    <p role="alert" className="text-secondary text-status-error">
      {apiError?.message ?? "Something went wrong."}
      {apiError?.correlationId != null && (
        <>
          {" "}
          Reference: <span className="font-mono">{apiError.correlationId}</span>
        </>
      )}
    </p>
  );
}

export function StatusPage() {
  const health = useQuery({
    queryKey: ["system", "health"],
    queryFn: ({ signal }) => getHealth({ signal }),
  });
  const readiness = useQuery({
    queryKey: ["system", "readiness"],
    queryFn: ({ signal }) => getReadiness({ signal }),
  });
  const refreshing = health.isFetching || readiness.isFetching;

  return (
    <div className="space-y-8">
      <header className="space-y-2">
        <h1 className="text-title font-semibold">System status</h1>
        <p className="text-secondary text-ink-secondary">
          Read live from the API. <em>Health</em> says the process is running. <em>Readiness</em>{" "}
          says its dependencies are usable; none are connected yet, so it has nothing to check.
        </p>
      </header>

      <section aria-labelledby="health-heading" className="space-y-2 border-t border-border pt-4">
        <h2 id="health-heading" className="text-heading font-semibold">
          Health (liveness)
        </h2>
        {health.isPending && <p className="text-secondary text-ink-secondary">Checking…</p>}
        {health.isError && <ErrorLine error={health.error} />}
        {health.data && (
          <dl className="grid grid-cols-[8rem_1fr] gap-y-1 text-secondary">
            <dt className="text-ink-secondary">Status</dt>
            <dd className="text-status-ok font-semibold">Alive ({health.data.status})</dd>
            <dt className="text-ink-secondary">Service</dt>
            <dd className="font-mono">{health.data.service}</dd>
            <dt className="text-ink-secondary">Version</dt>
            <dd className="font-mono">{health.data.version}</dd>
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
                    <span className={result === "ok" ? "text-status-ok" : "text-status-error"}>
                      {result === "ok" ? "ok" : "failing"}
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
