import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

import {
  deleteAnalysis,
  getUsage,
  retryAnalysis,
  retryAnalysisGraph,
  submitAnalysis,
  type Analysis,
} from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { buttonClass } from "../repositories/shared";
import { ErrorLine } from "../system/ErrorLine";

/** A second click before anything that costs a run or cannot be undone. */
export function Confirm({
  label,
  question,
  yes,
  busy,
  danger = false,
  onConfirm,
}: {
  label: string;
  question: ReactNode;
  yes: string;
  busy: boolean;
  danger?: boolean;
  onConfirm: () => void;
}) {
  const [asked, setAsked] = useState(false);
  if (!asked) {
    return (
      <button
        type="button"
        className={buttonClass}
        onClick={() => {
          setAsked(true);
        }}
      >
        {label}
      </button>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-3">
      <span>{question}</span>
      <button
        type="button"
        className={`${buttonClass} ${danger ? "text-status-error" : ""}`}
        disabled={busy}
        onClick={onConfirm}
      >
        {yes}
      </button>
      <button
        type="button"
        className={buttonClass}
        onClick={() => {
          setAsked(false);
        }}
      >
        Not now
      </button>
    </span>
  );
}

export function DeleteRun({ analysisId }: { analysisId: string }) {
  const token = useApiToken();
  const navigate = useNavigate();
  const client = useQueryClient();
  const remove = useMutation({
    mutationFn: async () => deleteAnalysis(await token(), analysisId),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["account"] });
      await navigate("/repositories");
    },
  });
  return (
    <div className="space-y-2">
      <Confirm
        label="Delete result"
        question="Delete this result? It cannot be undone and does not give back a run."
        yes="Yes, delete"
        danger
        busy={remove.isPending}
        onConfirm={() => {
          remove.mutate();
        }}
      />
      {remove.isError && <ErrorLine error={remove.error} />}
    </div>
  );
}

export function RetryRun({ analysisId }: { analysisId: string }) {
  const token = useApiToken();
  const navigate = useNavigate();
  const client = useQueryClient();
  const key = useRef(crypto.randomUUID());
  const retry = useMutation({
    mutationFn: async () => retryAnalysis(await token(), analysisId, key.current),
    onSuccess: async (accepted) => {
      await client.invalidateQueries({ queryKey: ["account"] });
      await navigate(`/analyses/${accepted.analysis_id}`);
    },
  });
  return (
    <div className="space-y-2">
      <button
        type="button"
        className={buttonClass}
        disabled={retry.isPending}
        onClick={() => {
          retry.mutate();
        }}
      >
        Try again
      </button>
      {retry.isError && <ErrorLine error={retry.error} />}
    </div>
  );
}

/** A new run of the same request (FR-18). Offered only where submitting is on. */
export function AnalyseAgain({ run }: { run: Analysis }) {
  const token = useApiToken();
  const { userId } = useAuth();
  const navigate = useNavigate();
  const client = useQueryClient();
  const key = useRef(crypto.randomUUID());
  const usage = useQuery({
    queryKey: ["account", userId, "usage"],
    queryFn: async ({ signal }) => getUsage(await token(), { signal }),
  });
  const again = useMutation({
    mutationFn: async (repository: string) =>
      submitAnalysis(
        await token(),
        {
          repository: { url: `https://github.com/${repository}` },
          revision: {
            type: run.revision.type as "default_branch" | "branch" | "tag" | "commit",
            name: run.revision.name,
          },
          reanalyze: true,
        },
        key.current,
      ),
    onSuccess: async (accepted) => {
      await client.invalidateQueries({ queryKey: ["account"] });
      await navigate(`/analyses/${accepted.analysis_id}`);
    },
  });
  const repository = run.repository;
  if (repository === null || usage.data?.submission_enabled !== true) return null;
  return (
    <div className="space-y-2">
      <Confirm
        label="Analyse again"
        question={`This makes a new result and uses 1 of your ${usage.data.analyses.remaining} remaining runs. This one is kept.`}
        yes="Start new run"
        busy={again.isPending}
        onConfirm={() => {
          again.mutate(repository);
        }}
      />
      {again.isError && <ErrorLine error={again.error} />}
    </div>
  );
}

export function RetryGraph({ analysisId }: { analysisId: string }) {
  const token = useApiToken();
  const client = useQueryClient();
  const retry = useMutation({
    mutationFn: async () => retryAnalysisGraph(await token(), analysisId),
    onSuccess: () => client.invalidateQueries({ queryKey: ["account"] }),
  });
  return (
    <div className="space-y-2">
      <button
        type="button"
        className={buttonClass}
        disabled={retry.isPending}
        onClick={() => {
          retry.mutate();
        }}
      >
        Retry graph
      </button>
      {retry.isError && <ErrorLine error={retry.error} />}
    </div>
  );
}
