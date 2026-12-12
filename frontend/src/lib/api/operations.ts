import { apiRequest, isRecord, type RequestOptions } from "./client";
import { ApiError } from "./errors";
import type { CurrentUser, Health, Readiness } from "./types";

/** operationId -> path, mirrored from backend/openapi/openapi.json (checked by operations.test.ts). */
export const API_OPERATIONS = {
  getHealth: "/health",
  getReadiness: "/ready",
  getCurrentUser: "/users/me",
} as const;

function invalid(): ApiError {
  return new ApiError(200, "INVALID_RESPONSE", "The API returned an unexpected response.");
}

export async function getHealth(options?: RequestOptions): Promise<Health> {
  const data = await apiRequest(API_OPERATIONS.getHealth, options);
  if (
    !isRecord(data) ||
    data["status"] !== "ok" ||
    typeof data["service"] !== "string" ||
    typeof data["version"] !== "string" ||
    (data["commit"] !== null && typeof data["commit"] !== "string")
  ) {
    throw invalid();
  }
  return {
    status: "ok",
    service: data["service"],
    version: data["version"],
    commit: data["commit"],
  };
}

/** /ready answers 503 when not ready; that is a result to display, not a transport failure. */
export async function getReadiness(options?: RequestOptions): Promise<Readiness> {
  const data = await apiRequest(API_OPERATIONS.getReadiness, {
    ...options,
    acceptStatuses: [200, 503],
  });
  if (
    !isRecord(data) ||
    (data["status"] !== "ready" && data["status"] !== "not_ready") ||
    !isRecord(data["checks"])
  ) {
    throw invalid();
  }
  const checks: Record<string, "ok" | "fail"> = {};
  for (const [name, value] of Object.entries(data["checks"])) {
    if (value !== "ok" && value !== "fail") throw invalid();
    checks[name] = value;
  }
  return { status: data["status"], checks };
}

function isTextOrNull(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

export async function getCurrentUser(
  accessToken: string,
  options?: RequestOptions,
): Promise<CurrentUser> {
  const data = await apiRequest(API_OPERATIONS.getCurrentUser, { ...options, accessToken });
  if (!isRecord(data)) throw invalid();
  const { id, email, display_name, provider, status, created_at } = data;
  if (
    typeof id !== "string" ||
    !isTextOrNull(email) ||
    !isTextOrNull(display_name) ||
    (provider !== "google" && provider !== "github") ||
    status !== "active" ||
    typeof created_at !== "string"
  ) {
    throw invalid();
  }
  return { id, email, display_name, provider, status, created_at };
}
