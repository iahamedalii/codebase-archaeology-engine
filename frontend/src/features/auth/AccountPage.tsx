import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError, getCurrentUser, type CurrentUser } from "../../lib/api";
import { ErrorLine } from "../system/ErrorLine";
import { useAfterDelay } from "../system/useAfterDelay";
import { SLOW_NOTICE_AFTER_MS, WAKE_UP_TIMEOUT_MS } from "../system/wakeUp";
import { useAuth } from "./useAuth";

const PROVIDER_NAMES = { google: "Google", github: "GitHub" } as const;

function Details({ account }: { account: CurrentUser }) {
  const joined = new Date(account.created_at).toLocaleDateString(undefined, { dateStyle: "long" });
  return (
    <dl className="grid grid-cols-[8rem_1fr] gap-y-1 text-secondary">
      <dt className="text-ink-secondary">Name</dt>
      <dd>{account.display_name ?? "Not provided"}</dd>
      <dt className="text-ink-secondary">Email</dt>
      <dd className="break-all">{account.email ?? "Not provided"}</dd>
      <dt className="text-ink-secondary">Signed in with</dt>
      <dd>{PROVIDER_NAMES[account.provider]}</dd>
      <dt className="text-ink-secondary">Member since</dt>
      <dd>{joined}</dd>
      <dt className="text-ink-secondary">Account id</dt>
      <dd className="break-all font-mono">{account.id}</dd>
    </dl>
  );
}

export function AccountPage() {
  const { userId, getAccessToken, signOut } = useAuth();
  const [signOutFailed, setSignOutFailed] = useState(false);
  const account = useQuery({
    queryKey: ["account", userId, "me"],
    queryFn: async ({ signal }) => {
      const token = await getAccessToken();
      if (token === null) throw new ApiError(401, "UNAUTHENTICATED", "Your sign-in has ended.");
      return getCurrentUser(token, { signal, timeoutMs: WAKE_UP_TIMEOUT_MS });
    },
  });
  const slow = useAfterDelay(account.isFetching, SLOW_NOTICE_AFTER_MS);
  const expired = account.error instanceof ApiError && account.error.status === 401;

  const leave = async (): Promise<void> => {
    setSignOutFailed(false);
    try {
      await signOut();
    } catch {
      setSignOutFailed(true);
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-title font-semibold">Account</h1>
      {account.isPending && <p className="text-secondary text-ink-secondary">Loading…</p>}
      {slow && account.isPending && (
        <p role="status" className="text-secondary text-ink-secondary">
          The API is taking longer than usual. On the free demo hosting it sleeps when idle and can
          take about a minute to wake up.
        </p>
      )}
      {account.isError && <ErrorLine error={account.error} />}
      {account.data && <Details account={account.data} />}
      <button
        type="button"
        onClick={() => {
          void leave();
        }}
        className="rounded-sm border border-border-strong px-3 py-1.5 text-secondary hover:bg-surface-subtle"
      >
        {expired ? "Sign in again" : "Sign out"}
      </button>
      {signOutFailed && (
        <p role="alert" className="text-secondary text-status-error">
          Sign-out could not reach the sign-in service. Try again.
        </p>
      )}
      <p className="max-w-prose text-secondary text-ink-secondary">
        Deleting your account from inside the application is not available yet. Ask the owner of
        this deployment to remove it.
      </p>
    </div>
  );
}
