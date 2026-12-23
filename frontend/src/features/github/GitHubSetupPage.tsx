import { useMutation } from "@tanstack/react-query";

import { beginGitHubConnect } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { buttonClass } from "../repositories/shared";
import { ErrorLine } from "../system/ErrorLine";

/**
 * Where GitHub sends the person after installing the App. The installation id in the address can
 * be forged, so it is ignored: authorising again lets the server ask GitHub itself.
 */
export function GitHubSetupPage() {
  const token = useApiToken();
  const finish = useMutation({
    mutationFn: async () => {
      window.location.assign(await beginGitHubConnect(await token()));
    },
  });
  return (
    <div className="space-y-4">
      <h1 className="text-title font-semibold">Finish connecting</h1>
      <p className="max-w-prose text-secondary">
        GitHub has saved your installation. Confirm who you are on GitHub to finish.
      </p>
      <button
        type="button"
        className={buttonClass}
        disabled={finish.isPending}
        onClick={() => {
          finish.mutate();
        }}
      >
        Continue with GitHub
      </button>
      {finish.isError && <ErrorLine error={finish.error} />}
    </div>
  );
}
