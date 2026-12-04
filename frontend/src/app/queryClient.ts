import { QueryClient } from "@tanstack/react-query";

/** One factory so the app and the tests build identically configured clients. */
export function createQueryClient(overrides: { retry?: number | false } = {}): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: overrides.retry ?? 1, refetchOnWindowFocus: true, staleTime: 0 },
    },
  });
}
