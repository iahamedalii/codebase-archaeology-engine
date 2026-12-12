import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "../lib/api";

/** One factory so the app and the tests build identically configured clients. */
export function createQueryClient(overrides: { retry?: number | false } = {}): QueryClient {
  const attempts = overrides.retry === false ? 0 : (overrides.retry ?? 1);
  // A 4xx is the server's considered answer (signed out, suspended): asking again cannot help.
  const retry = (failures: number, error: Error): boolean =>
    !(error instanceof ApiError && error.status >= 400 && error.status < 500) &&
    failures < attempts;
  return new QueryClient({
    defaultOptions: {
      queries: { retry, refetchOnWindowFocus: true, staleTime: 0 },
    },
  });
}
