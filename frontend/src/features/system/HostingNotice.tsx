/**
 * Discloses temporary demo-tier hosting (ADR-0010, D-034). Shown only when the build sets
 * VITE_HOSTING_TIER=demo, so a build on proper hosting simply omits it.
 */
export function HostingNotice({ width = "max-w-4xl" }: { width?: string }) {
  if (import.meta.env.VITE_HOSTING_TIER !== "demo") return null;
  return (
    <div className="border-b border-border bg-surface-subtle">
      <p className={`mx-auto px-4 py-2 text-meta text-ink-secondary ${width}`}>
        Demo-tier hosting: the API runs on a free plan that sleeps when idle, so the first request
        after a quiet period can take about a minute. Availability is not guaranteed.
      </p>
    </div>
  );
}
