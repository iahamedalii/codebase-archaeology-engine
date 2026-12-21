import { ApiError } from "./errors";
import type { ErrorBody } from "./types";

export const DEFAULT_BASE_URL = "/api/v1";
export const DEFAULT_TIMEOUT_MS = 10_000;

export type HttpMethod = "GET" | "POST" | "DELETE";

export interface RequestOptions {
  /** Defaults to GET. */
  method?: HttpMethod;
  /** Sent as JSON. */
  body?: unknown;
  /** Makes repeating a submission safe: the server returns the first outcome (Doc 04 s6.1). */
  idempotencyKey?: string;
  /** HTTP statuses whose JSON body is a normal result rather than an error (e.g. 503 from /ready). */
  acceptStatuses?: readonly number[];
  /** Sent as a bearer token. Only for endpoints that need the caller's identity. */
  accessToken?: string;
  signal?: AbortSignal;
  timeoutMs?: number;
}

function baseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL;
  return (configured !== undefined && configured !== "" ? configured : DEFAULT_BASE_URL).replace(
    /\/+$/,
    "",
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readErrorBody(payload: unknown): ErrorBody | null {
  if (!isRecord(payload) || !isRecord(payload["error"])) return null;
  const { code, message, correlation_id } = payload["error"];
  if (typeof code !== "string" || typeof message !== "string") return null;
  return {
    code,
    message,
    details: null,
    correlation_id: typeof correlation_id === "string" ? correlation_id : null,
  };
}

/**
 * The only place that calls fetch. Returns parsed JSON (typed by the caller and validated by the
 * caller's parser) or throws ApiError. Never throws a raw TypeError or SyntaxError.
 */
export async function apiRequest(path: string, options: RequestOptions = {}): Promise<unknown> {
  const {
    acceptStatuses = [],
    accessToken,
    body: requestBody,
    idempotencyKey,
    method = "GET",
    signal,
    timeoutMs = DEFAULT_TIMEOUT_MS,
  } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (requestBody !== undefined) headers["Content-Type"] = "application/json";
  if (idempotencyKey !== undefined) headers["Idempotency-Key"] = idempotencyKey;
  if (accessToken !== undefined) headers["Authorization"] = `Bearer ${accessToken}`;
  const controller = new AbortController();
  const state = { timedOut: false };
  const timer = setTimeout(() => {
    state.timedOut = true;
    controller.abort();
  }, timeoutMs);
  const onCallerAbort = (): void => {
    controller.abort();
  };
  signal?.addEventListener("abort", onCallerAbort, { once: true });

  let response: Response;
  try {
    response = await fetch(`${baseUrl()}${path}`, {
      method,
      headers,
      ...(requestBody !== undefined ? { body: JSON.stringify(requestBody) } : {}),
      signal: controller.signal,
    });
  } catch (cause) {
    if (state.timedOut) throw new ApiError(0, "TIMEOUT", "The API did not respond in time.");
    if (signal?.aborted === true) throw cause; // the caller cancelled; not a failure to report
    throw new ApiError(0, "NETWORK_ERROR", "The API could not be reached.");
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", onCallerAbort);
  }

  const correlationHeader = response.headers.get("X-Correlation-ID");
  let payload: unknown = null;
  try {
    payload = (await response.json()) as unknown;
  } catch {
    payload = null;
  }

  const accepted = response.ok || acceptStatuses.includes(response.status);
  if (accepted && payload !== null) return payload;

  const body = readErrorBody(payload);
  if (body !== null) {
    throw new ApiError(
      response.status,
      body.code,
      body.message,
      body.correlation_id ?? correlationHeader,
    );
  }
  // Our API always answers errors with the envelope, so a 5xx without one came from something in
  // between (a proxy or gateway) because the API is down or unreachable.
  if (response.status >= 500) {
    throw new ApiError(
      response.status,
      "API_UNAVAILABLE",
      "The API is not available right now.",
      correlationHeader,
    );
  }
  throw new ApiError(
    response.status,
    "INVALID_RESPONSE",
    "The API returned an unexpected response.",
    correlationHeader,
  );
}

export { isRecord };
