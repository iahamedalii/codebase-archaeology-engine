import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { RouterProvider, createMemoryRouter } from "react-router-dom";

import { createQueryClient } from "../app/queryClient";
import { routes } from "../app/routes";
import { AuthProvider } from "../features/auth/AuthProvider";
import type { AuthGateway } from "../lib/auth/gateway";
import { TestAuthGateway } from "./authGateway";

export function jsonResponse(
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

export const COMMIT = "0123456789abcdef0123456789abcdef01234567";
export const HEALTH = { status: "ok", service: "cae-api", version: "0.1.0", commit: COMMIT };
export const READY = { status: "ready", checks: {} };

/** Stubs fetch with a handler keyed by URL path suffix. */
export function stubApi(handlers: Record<string, () => Response | Promise<Response>>): void {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      const key = Object.keys(handlers).find((suffix) => url.endsWith(suffix));
      if (key === undefined) return Promise.reject(new TypeError(`unexpected fetch: ${url}`));
      return Promise.resolve(handlers[key]?.() as Response);
    }),
  );
}

/** Pass null for a build without sign-in configured. */
export function renderApp(initialPath = "/", auth: AuthGateway | null = new TestAuthGateway()) {
  const router = createMemoryRouter(routes, { initialEntries: [initialPath] });
  return render(
    <QueryClientProvider client={createQueryClient({ retry: false })}>
      <AuthProvider gateway={auth}>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  );
}
