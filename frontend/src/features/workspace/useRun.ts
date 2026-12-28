import { useOutletContext } from "react-router-dom";

import type { Analysis } from "../../lib/api";

export interface RunContext {
  run: Analysis;
}

/** The completed run the current view belongs to. */
export function useRun(): Analysis {
  return useOutletContext<RunContext>().run;
}
