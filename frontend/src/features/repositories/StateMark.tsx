import type { Analysis } from "../../lib/api";
import { runState, type RunState } from "./shared";

const MARKS: Record<RunState["tone"], string> = {
  ok: "bg-status-ok",
  warn: "bg-status-warn",
  error: "bg-status-error",
  idle: "bg-border-strong",
};

export function StateMark({ run }: { run: Analysis }) {
  const state = runState(run);
  return (
    <span className="inline-flex items-center gap-1.5">
      <span aria-hidden="true" className={`inline-block h-2 w-2 ${MARKS[state.tone]}`} />
      {state.words}
    </span>
  );
}
