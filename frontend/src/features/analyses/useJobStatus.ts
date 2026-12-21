import { useQuery } from "@tanstack/react-query";
import { useRef } from "react";

import { getJob, type JobStatus } from "../../lib/api";
import { useAuth } from "../auth/useAuth";
import { nextPollDelay } from "./polling";

/**
 * A job's status, polled until it is over (Doc 03 s11). The server's answer is the only truth: a
 * page reload or a revisit resumes from what the API says, never from client memory. Polling
 * stops at a terminal state and while the tab is hidden (TanStack Query pauses refetching then).
 */
export function useJobStatus(jobId: string | null) {
  const { getAccessToken } = useAuth();
  const unchanged = useRef({ updatedAt: "", count: 0 });
  return useQuery<JobStatus>({
    queryKey: ["job", jobId],
    enabled: jobId !== null,
    queryFn: async ({ signal }) => {
      const token = await getAccessToken();
      if (token === null || jobId === null) throw new Error("not signed in");
      return getJob(token, jobId, { signal });
    },
    refetchInterval: (query) => {
      const status = query.state.data;
      if (status === undefined) return false; // a failed first fetch is the caller's to retry
      const memory = unchanged.current;
      memory.count = status.updated_at === memory.updatedAt ? memory.count + 1 : 0;
      memory.updatedAt = status.updated_at;
      return nextPollDelay(status.state, memory.count);
    },
  });
}
