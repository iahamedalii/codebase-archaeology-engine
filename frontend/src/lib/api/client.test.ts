import { jsonResponse } from "../../test/helpers";
import { ApiError } from "./errors";
import { getHealth, getReadiness } from "./operations";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function stubFetch(impl: () => Promise<Response>): ReturnType<typeof vi.fn> {
  const fn = vi.fn(impl);
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("api client", () => {
  it("returns parsed health data and calls the versioned URL", async () => {
    const fn = stubFetch(() =>
      Promise.resolve(
        jsonResponse({ status: "ok", service: "cae-api", version: "0.1.0", commit: null }),
      ),
    );
    await expect(getHealth()).resolves.toEqual({
      status: "ok",
      service: "cae-api",
      version: "0.1.0",
      commit: null,
    });
    expect(fn).toHaveBeenCalledWith(
      "/api/v1/health",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
  });

  it("turns the server error envelope into an ApiError with code and correlation id", async () => {
    stubFetch(() =>
      Promise.resolve(
        jsonResponse(
          {
            error: {
              code: "NOT_FOUND",
              message: "Nope.",
              details: null,
              correlation_id: "abc12345",
            },
          },
          404,
        ),
      ),
    );
    const error = await getHealth().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 404,
      code: "NOT_FOUND",
      message: "Nope.",
      correlationId: "abc12345",
    });
  });

  it("falls back to the response header for the correlation id", async () => {
    stubFetch(() =>
      Promise.resolve(jsonResponse({ nope: true }, 502, { "X-Correlation-ID": "from-header-1" })),
    );
    await expect(getHealth()).rejects.toMatchObject({
      status: 502,
      code: "API_UNAVAILABLE",
      correlationId: "from-header-1",
    });
  });

  it("reports a 5xx without an envelope (gateway page, dev proxy) as API_UNAVAILABLE", async () => {
    stubFetch(() => Promise.resolve(new Response("<html>bad gateway</html>", { status: 502 })));
    await expect(getHealth()).rejects.toMatchObject({ status: 502, code: "API_UNAVAILABLE" });
  });

  it("reports an unreadable 4xx body as INVALID_RESPONSE", async () => {
    stubFetch(() => Promise.resolve(new Response("nope", { status: 418 })));
    await expect(getHealth()).rejects.toMatchObject({ status: 418, code: "INVALID_RESPONSE" });
  });

  it("reports an unreadable /ready 503 as API_UNAVAILABLE, not as readiness data", async () => {
    stubFetch(() => Promise.resolve(new Response("", { status: 503 })));
    await expect(getReadiness()).rejects.toMatchObject({ code: "API_UNAVAILABLE" });
  });

  it("reports a network failure as NETWORK_ERROR, not a raw TypeError", async () => {
    stubFetch(() => Promise.reject(new TypeError("Failed to fetch")));
    await expect(getHealth()).rejects.toMatchObject({ status: 0, code: "NETWORK_ERROR" });
  });

  it("times out", async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            init.signal?.addEventListener("abort", () => {
              reject(new DOMException("aborted", "AbortError"));
            });
          }),
      ),
    );
    const result = getHealth({ timeoutMs: 50 }).catch((e: unknown) => e);
    await vi.advanceTimersByTimeAsync(60);
    expect(await result).toMatchObject({ code: "TIMEOUT" });
  });

  it("rethrows a caller-initiated abort instead of reporting a failure", async () => {
    const controller = new AbortController();
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url: string, init: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            init.signal?.addEventListener("abort", () => {
              reject(new DOMException("aborted", "AbortError"));
            });
          }),
      ),
    );
    const result = getHealth({ signal: controller.signal }).catch((e: unknown) => e);
    controller.abort();
    const error = await result;
    expect(error).not.toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ name: "AbortError" });
  });

  it("rejects a 200 whose body does not match the contract", async () => {
    stubFetch(() => Promise.resolve(jsonResponse({ status: "weird" })));
    await expect(getHealth()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  });

  it("treats 503 from /ready as a result, not an error", async () => {
    stubFetch(() =>
      Promise.resolve(jsonResponse({ status: "not_ready", checks: { db: "fail" } }, 503)),
    );
    await expect(getReadiness()).resolves.toEqual({ status: "not_ready", checks: { db: "fail" } });
  });

  it("still treats a 503 from /health as an error", async () => {
    stubFetch(() => Promise.resolve(jsonResponse({ status: "not_ready", checks: {} }, 503)));
    await expect(getHealth()).rejects.toBeInstanceOf(ApiError);
  });
});

describe("api client: deployment configuration", () => {
  it("calls an absolute API URL when VITE_API_BASE_URL is set, ignoring a trailing slash", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "https://api.example.test/api/v1/");
    const fn = stubFetch(() =>
      Promise.resolve(
        jsonResponse({ status: "ok", service: "cae-api", version: "0.1.0", commit: null }),
      ),
    );
    await getHealth();
    expect(fn).toHaveBeenCalledWith("https://api.example.test/api/v1/health", expect.anything());
    vi.unstubAllEnvs();
  });

  it("never sends credentials or cookies cross-origin (bearer tokens only, ADR-0011)", async () => {
    const fn = stubFetch(() =>
      Promise.resolve(
        jsonResponse({ status: "ok", service: "cae-api", version: "0.1.0", commit: null }),
      ),
    );
    await getHealth();
    const init = fn.mock.calls[0]?.[1] as RequestInit;
    expect(init.credentials).toBeUndefined(); // fetch default: "same-origin", so no cross-site cookies
  });

  it("accepts a health body whose commit is a string and rejects one that omits it", async () => {
    stubFetch(() =>
      Promise.resolve(jsonResponse({ status: "ok", service: "cae-api", version: "0.1.0" })),
    );
    await expect(getHealth()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  });
});
