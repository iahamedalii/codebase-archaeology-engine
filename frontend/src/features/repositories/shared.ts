import type { Analysis } from "../../lib/api";

export const buttonClass =
  "rounded-sm border border-border-strong px-3 py-1.5 text-secondary hover:bg-surface-subtle disabled:cursor-not-allowed disabled:text-ink-secondary";
export const inputClass = "rounded-sm border border-border-strong bg-surface px-2 py-1.5";
export const linkClass = "text-accent underline underline-offset-4";

const STATUS_WORDS: Record<Analysis["status"], string> = {
  pending: "Waiting",
  running: "Running",
  core_completed: "Completed",
  core_failed: "Failed",
  cancelled: "Cancelled",
};

export function statusWord(status: Analysis["status"]): string {
  return STATUS_WORDS[status];
}

export function revisionWords(revision: Analysis["revision"]): string {
  if (revision.name === null) return "default branch";
  return `${revision.type} ${revision.type === "commit" ? revision.name.slice(0, 12) : revision.name}`;
}
