import { ApiError, cancelJob, deleteAnalysis, getJob, getUsage, submitAnalysis } from ".";

const ID = "5f3a2c1e-8b7d-4e6f-9a0b-1c2d3e4f5a6b";

function job(overrides: Record<string, unknown> = {}) {
  return {
    id: ID,
    analysis_id: ID,
    state: "queued",
    stage: "queued",
    progress: null,
    cancel_requested: false,
    attempt: 0,
    max_attempts: 3,
    started_at: null,
    updated_at: "2026-12-17T10:00:00Z",
    finished_at: null,
    retry_at: null,
    failure: null,
    correlation_id: null,
    ...overrides,
  };
}

function reply(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function stubFetch(response: Response) {
  const fn = vi.fn(() => Promise.resolve(response));
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("analyses, jobs and usage", () => {
  it("submits as a JSON POST with the caller's token and an idempotency key", async () => {
    const fn = stubFetch(
      reply(
        {
          outcome: "created",
          analysis_id: ID,
          job_id: ID,
          status_url: `/api/v1/jobs/${ID}`,
          analysis_url: `/api/v1/analyses/${ID}`,
        },
        202,
      ),
    );

    const accepted = await submitAnalysis(
      "tok",
      { repository: { url: "octo/widgets" } },
      "key-0123456789",
    );

    expect(accepted.outcome).toBe("created");
    const [url, init] = fn.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/analyses");
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ repository: { url: "octo/widgets" } }));
    expect(init.headers).toMatchObject({
      Authorization: "Bearer tok",
      "Content-Type": "application/json",
      "Idempotency-Key": "key-0123456789",
    });
  });

  it("turns the server's refusal into an ApiError carrying its code", async () => {
    stubFetch(
      reply({ error: { code: "ACTIVE_RUN_LIMIT", message: "Wait.", correlation_id: "c-1" } }, 429),
    );

    await expect(
      submitAnalysis("tok", { repository: { url: "o/n" } }, "key-0123456789"),
    ).rejects.toMatchObject({ code: "ACTIVE_RUN_LIMIT", status: 429 });
  });

  it("refuses an id that is not a UUID before any request is made", async () => {
    const fn = stubFetch(reply(job()));

    await expect(getJob("tok", "../users/me")).rejects.toThrow(TypeError);
    await expect(deleteAnalysis("tok", "not-an-id")).rejects.toThrow(TypeError);
    expect(fn).not.toHaveBeenCalled();
  });

  it("reads a job, and rejects a body that breaks the contract", async () => {
    stubFetch(reply(job({ state: "running", stage: "parsing" })));
    const status = await getJob("tok", ID);
    expect(status).toMatchObject({ state: "running", stage: "parsing", progress: null });

    stubFetch(reply(job({ progress: 40 })));
    await expect(getJob("tok", ID)).rejects.toBeInstanceOf(ApiError); // no invented percentages
  });

  it("tells a fresh cancel request from a repeated one", async () => {
    stubFetch(reply(job({ state: "cancel_requested", cancel_requested: true }), 202));
    expect((await cancelJob("tok", ID)).accepted).toBe(true);

    stubFetch(reply(job({ state: "cancelled", cancel_requested: true }), 200));
    const second = await cancelJob("tok", ID);
    expect(second.job.state).toBe("cancelled");
  });

  it("reads usage", async () => {
    stubFetch(
      reply({
        submission_enabled: false,
        analyses: {
          limit: 2,
          used: 1,
          remaining: 1,
          window_hours: 24,
          next_available_at: null,
        },
        entries: [
          {
            id: ID,
            kind: "reservation",
            reason: "new_analysis",
            analysis_id: ID,
            created_at: "2026-12-17T10:00:00Z",
          },
        ],
      }),
    );

    const usage = await getUsage("tok");

    expect(usage.analyses.remaining).toBe(1);
    expect(usage.entries[0]?.kind).toBe("reservation");
  });
});
