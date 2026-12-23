import { useCallback } from "react";

import { ApiError } from "../../lib/api";
import { useAuth } from "./useAuth";

/** The current access token, or the same error the API would give if the sign-in has ended. */
export function useApiToken(): () => Promise<string> {
  const { getAccessToken } = useAuth();
  return useCallback(async () => {
    const token = await getAccessToken();
    if (token === null) throw new ApiError(401, "UNAUTHENTICATED", "Your sign-in has ended.");
    return token;
  }, [getAccessToken]);
}
