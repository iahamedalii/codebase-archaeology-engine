import { useMutation, useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  listGitHubRepositories,
  submitAnalysis,
  type SubmitRequest,
  type Usage,
} from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { buttonClass, inputClass, primaryButtonClass } from "./shared";

type RevisionType = "default_branch" | "branch" | "tag" | "commit";

export function SubmitForm({ usage, connected }: { usage: Usage; connected: boolean }) {
  const token = useApiToken();
  const { userId } = useAuth();
  const navigate = useNavigate();
  const [source, setSource] = useState<"url" | "github">("url");
  const [url, setUrl] = useState("");
  const [picked, setPicked] = useState("");
  const [filter, setFilter] = useState("");
  const [revision, setRevision] = useState<RevisionType>("default_branch");
  const [name, setName] = useState("");
  const fromGitHub = connected && source === "github";
  const [existing, setExisting] = useState<{ id: string; request: SubmitRequest } | null>(null);
  // One key per distinct request: repeating a submission returns the first outcome.
  const key = useRef({ request: "", value: "" });

  const repositories = useQuery({
    queryKey: ["account", userId, "github-repositories"],
    enabled: fromGitHub,
    queryFn: async ({ signal }) => listGitHubRepositories(await token(), { signal }),
  });
  const submit = useMutation({
    mutationFn: async (request: SubmitRequest) => {
      const text = JSON.stringify(request);
      if (key.current.request !== text) {
        key.current = { request: text, value: crypto.randomUUID() };
      }
      return submitAnalysis(await token(), request, key.current.value);
    },
    onSuccess: async (accepted, request) => {
      // An existing result is offered, not silently opened as if it were new.
      if (accepted.outcome === "already_completed") {
        setExisting({ id: accepted.analysis_id, request });
        return;
      }
      await navigate(`/analyses/${accepted.analysis_id}`);
    },
  });

  const send = (event: { preventDefault: () => void }): void => {
    event.preventDefault();
    setExisting(null);
    submit.mutate({
      repository: fromGitHub ? { github_repository_id: Number(picked) } : { url: url.trim() },
      revision: { type: revision, name: revision === "default_branch" ? null : name.trim() },
    });
  };
  const shown = (repositories.data ?? []).filter((item) =>
    item.full_name.toLowerCase().includes(filter.trim().toLowerCase()),
  );
  const open = usage.submission_enabled;

  return (
    <section aria-labelledby="new-analysis" className="space-y-2">
      <h2 id="new-analysis" className="text-heading font-semibold">
        Add a repository
      </h2>
      {!open && (
        <p className="max-w-prose text-secondary text-ink-secondary">
          Submitting is switched off on this deployment until analysis is available.
        </p>
      )}
      {open && (
        <p className="text-secondary text-ink-secondary">
          {usage.analyses.remaining} of {usage.analyses.limit} new runs left in this{" "}
          {usage.analyses.window_hours}-hour window.
        </p>
      )}
      <form onSubmit={send}>
        <fieldset disabled={!open || submit.isPending} className="space-y-3">
          {connected && (
            <div className="flex gap-4 text-secondary">
              {(["url", "github"] as const).map((value) => (
                <label key={value} className="flex items-center gap-1">
                  <input
                    type="radio"
                    name="source"
                    checked={source === value}
                    onChange={() => {
                      setSource(value);
                    }}
                  />
                  {value === "url" ? "By address" : "From my GitHub"}
                </label>
              ))}
            </div>
          )}
          {fromGitHub ? (
            <div className="flex flex-wrap gap-2">
              <input
                aria-label="Filter repositories"
                placeholder="Filter"
                className={inputClass}
                value={filter}
                onChange={(event) => {
                  setFilter(event.target.value);
                }}
              />
              <select
                aria-label="Repository"
                required
                className={inputClass}
                value={picked}
                onChange={(event) => {
                  setPicked(event.target.value);
                }}
              >
                <option value="">
                  {repositories.isPending ? "Loading…" : "Choose a repository"}
                </option>
                {shown.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.full_name}
                    {item.private ? " (private)" : ""}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <label className="block text-secondary">
              Public GitHub repository
              <input
                type="text"
                required
                maxLength={300}
                placeholder="https://github.com/owner/name"
                className={`${inputClass} mt-1 block w-full max-w-md`}
                value={url}
                onChange={(event) => {
                  setUrl(event.target.value);
                }}
              />
            </label>
          )}
          <div className="flex flex-wrap items-end gap-2 text-secondary">
            <label>
              Revision
              <select
                className={`${inputClass} mt-1 block`}
                value={revision}
                onChange={(event) => {
                  setRevision(event.target.value as RevisionType);
                  setName("");
                }}
              >
                <option value="default_branch">Default branch</option>
                <option value="branch">Branch</option>
                <option value="tag">Tag</option>
                <option value="commit">Commit</option>
              </select>
            </label>
            {revision !== "default_branch" && (
              <input
                aria-label={revision === "commit" ? "Full commit hash" : `${revision} name`}
                required
                maxLength={255}
                pattern={revision === "commit" ? "[0-9a-f]{40}" : undefined}
                placeholder={revision === "commit" ? "40-character hash" : "name"}
                className={`${inputClass} font-mono`}
                value={name}
                onChange={(event) => {
                  setName(event.target.value);
                }}
              />
            )}
            <button type="submit" className={primaryButtonClass}>
              {submit.isPending ? "Submitting…" : "Submit"}
            </button>
          </div>
        </fieldset>
      </form>
      {existing && (
        <div role="status" className="space-y-2 rounded-md border border-border p-3 text-secondary">
          <p>You already have a result for this request. Nothing was used.</p>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              className={buttonClass}
              onClick={() => {
                void navigate(`/analyses/${existing.id}`);
              }}
            >
              Open it
            </button>
            <button
              type="button"
              className={buttonClass}
              disabled={submit.isPending}
              onClick={() => {
                const request = { ...existing.request, reanalyze: true };
                setExisting(null);
                submit.mutate(request);
              }}
            >
              Analyse again (uses 1 run)
            </button>
          </div>
        </div>
      )}
      {repositories.isError && <ErrorLine error={repositories.error} />}
      {submit.isError && <ErrorLine error={submit.error} />}
    </section>
  );
}
