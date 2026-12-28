import type { Analysis } from "../../lib/api";

const control =
  "rounded-sm border px-3 py-1.5 text-secondary disabled:cursor-not-allowed disabled:opacity-60";
export const buttonClass = `${control} border-border-strong bg-surface hover:bg-surface-subtle`;
export const primaryButtonClass = `${control} border-accent bg-accent font-semibold text-accent-ink`;
export const inputClass = "rounded-sm border border-border-strong bg-surface px-2 py-1.5";
export const linkClass = "text-accent underline underline-offset-4";

export interface RunState {
  words: string;
  /** Colours the mark beside the words; the words alone carry the meaning. */
  tone: "ok" | "warn" | "error" | "idle";
}

/** What the API says about a run, in words. Nothing here is guessed or remembered. */
export function runState(run: Analysis): RunState {
  if (run.status === "pending") return { words: "Waiting", tone: "idle" };
  if (run.status === "running") return { words: "Running", tone: "idle" };
  if (run.status === "core_failed") return { words: "Failed", tone: "error" };
  if (run.status === "cancelled") return { words: "Cancelled", tone: "idle" };
  if (run.availability !== "degraded") return { words: "Completed", tone: "ok" };
  if (run.graph_status === "failed") return { words: "Completed, graph failed", tone: "warn" };
  if (run.graph_status === "none") return { words: "Completed, no graph", tone: "warn" };
  return { words: "Completed, graph being built", tone: "warn" };
}

export function revisionWords(revision: Analysis["revision"]): string {
  if (revision.name === null) return "default branch";
  return `${revision.type} ${revision.type === "commit" ? revision.name.slice(0, 12) : revision.name}`;
}
