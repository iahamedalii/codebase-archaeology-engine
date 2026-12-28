import { useId, type ReactNode } from "react";

/** A bordered region with a named header row: the one surface the workspace is built from. */
export function Panel({
  title,
  aside,
  children,
}: {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="min-w-0 rounded-md border border-border">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border bg-surface-subtle px-3 py-2">
        <h2 id={id} className="text-secondary font-semibold">
          {title}
        </h2>
        {aside !== undefined && <div className="text-meta text-ink-secondary">{aside}</div>}
      </div>
      <div className="p-3 text-secondary">{children}</div>
    </section>
  );
}

export function Facts({ rows }: { rows: readonly (readonly [string, ReactNode])[] }) {
  return (
    <dl className="grid grid-cols-[minmax(7rem,max-content)_1fr] gap-x-4 gap-y-1">
      {rows.map(([name, value]) => (
        <div key={name} className="contents">
          <dt className="text-ink-secondary">{name}</dt>
          <dd className="min-w-0 break-words">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Loading() {
  return <p className="text-secondary text-ink-secondary">Loading…</p>;
}

export function MoreButton({ busy, onClick }: { busy: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      className="mt-1 text-meta text-accent underline underline-offset-4 disabled:text-ink-secondary"
      disabled={busy}
      onClick={onClick}
    >
      Show more
    </button>
  );
}
