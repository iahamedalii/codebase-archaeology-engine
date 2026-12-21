import { QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";

import { createQueryClient } from "../../app/queryClient";
import { AuthProvider } from "../auth/AuthProvider";
import { TestAuthGateway } from "../../test/authGateway";
import { jsonResponse, stubApi } from "../../test/helpers";
import { useJobStatus } from "./useJobStatus";

const JOB_ID = "5f3a2c1e-8b7d-4e6f-9a0b-1c2d3e4f5a6b";

function job(state: string, stage = "queued") {
  return {
    id: JOB_ID,
    analysis_id: "0f3a2c1e-8b7d-4e6f-9a0b-1c2d3e4f5a6b",
    state,
    stage,
    progress: null,
    cancel_requested: false,
    attempt: 1,
    max_attempts: 3,
    started_at: null,
    updated_at: "2026-12-17T10:00:00Z",
    finished_at: null,
    retry_at: null,
    failure: null,
    correlation_id: null,
  };
}

function wrapper({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={createQueryClient({ retry: false })}>
      <AuthProvider gateway={new TestAuthGateway("user-1")}>{children}</AuthProvider>
    </QueryClientProvider>
  );
}

describe("useJobStatus", () => {
  it("returns the job as the API reports it, with no invented progress", async () => {
    stubApi({ [`/jobs/${JOB_ID}`]: () => jsonResponse(job("completed", "cleanup")) });

    const { result } = renderHook(() => useJobStatus(JOB_ID), { wrapper });

    await waitFor(() => {
      expect(result.current.data?.state).toBe("completed");
    });
    expect(result.current.data?.progress).toBeNull();
  });

  it("does nothing without a job id", () => {
    stubApi({});

    const { result } = renderHook(() => useJobStatus(null), { wrapper });

    expect(result.current.fetchStatus).toBe("idle");
  });

  it("refuses an answer that does not match the contract", async () => {
    stubApi({ [`/jobs/${JOB_ID}`]: () => jsonResponse({ ...job("running"), state: "exploding" }) });

    const { result } = renderHook(() => useJobStatus(JOB_ID), { wrapper });

    await waitFor(() => {
      expect(result.current.isError).toBe(true);
    });
  });
});
