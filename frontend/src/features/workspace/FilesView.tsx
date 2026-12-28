import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";

import { getAnalysisFile, type InventoryFile } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { linkClass } from "../repositories/shared";
import { ErrorLine } from "../system/ErrorLine";
import { Facts, Loading, Panel } from "../ui/Panel";
import { FileDetail, FileText } from "./FileDetail";
import { Directory } from "./Tree";
import { useRun } from "./useRun";
import { isParsed, resultWords } from "./words";

/** "a/b/c" opens "a", "a/b" and "a/b/c". */
function withAncestors(path: string): string[] {
  const parts = path === "" ? [] : path.split("/");
  return parts.map((_, index) => parts.slice(0, index + 1).join("/"));
}

function Selected({
  analysisId,
  file,
  onSelect,
}: {
  analysisId: string;
  file: InventoryFile;
  onSelect: (fileId: string) => void;
}) {
  return (
    <div className="space-y-4">
      <Facts
        rows={[
          ["Result", resultWords(file)],
          ["Language", file.language ?? "Not recognised"],
          ["Size", `${file.size_bytes.toLocaleString()} bytes`],
        ]}
      />
      {isParsed(file) && (
        <FileDetail key={file.id} analysisId={analysisId} fileId={file.id} onOpen={onSelect} />
      )}
      {!isParsed(file) && file.has_excerpt && <FileText analysisId={analysisId} fileId={file.id} />}
      {!isParsed(file) && !file.has_excerpt && (
        <p className="text-ink-secondary">No content of this file was kept.</p>
      )}
    </div>
  );
}

export function FilesView() {
  const run = useRun();
  const { userId } = useAuth();
  const token = useApiToken();
  const [params, setParams] = useSearchParams();
  const fileId = params.get("file");
  const directory = params.get("dir") ?? "";
  // What the person opened or closed by hand; the address opens the rest.
  const [toggled, setToggled] = useState<ReadonlyMap<string, boolean>>(new Map());

  const file = useQuery({
    queryKey: ["account", userId, "file", run.id, fileId],
    enabled: fileId !== null,
    queryFn: async ({ signal }) => getAnalysisFile(await token(), run.id, fileId ?? "", { signal }),
  });
  const path = file.data?.path;
  const open = new Set(
    withAncestors(
      path === undefined ? directory : path.slice(0, Math.max(0, path.lastIndexOf("/"))),
    ),
  );
  for (const [folder, expanded] of toggled) {
    if (expanded) open.add(folder);
    else open.delete(folder);
  }

  // Keep what is open now: the address is about to change.
  const keepOpen = (): void => {
    setToggled(new Map([...toggled, ...[...open].map((folder) => [folder, true] as const)]));
  };
  const select = (id: string): void => {
    keepOpen();
    setParams({ file: id });
  };
  const picked = fileId !== null;

  return (
    // On a narrow screen the tree and the file take turns; on a wide one they sit side by side.
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(16rem,22rem)_1fr]">
      <div
        className={`${picked ? "hidden lg:block" : ""} min-w-0 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto`}
      >
        <Panel title="Files">
          <div className="-m-3 py-1">
            <Directory
              analysisId={run.id}
              path=""
              open={open}
              selected={fileId}
              onSelect={select}
              onToggle={(folder) => {
                setToggled(new Map(toggled).set(folder, !open.has(folder)));
              }}
            />
          </div>
        </Panel>
      </div>
      <div className={`${picked ? "" : "hidden lg:block"} min-w-0 space-y-2`}>
        {picked && (
          <button
            type="button"
            className={`${linkClass} text-secondary lg:hidden`}
            onClick={() => {
              keepOpen();
              setParams({});
            }}
          >
            Back to files
          </button>
        )}
        <Panel title={file.data?.path ?? "No file selected"}>
          {!picked && <p>Choose a file to see what was found in it.</p>}
          {picked && file.isPending && <Loading />}
          {file.isError && <ErrorLine error={file.error} />}
          {file.data && <Selected analysisId={run.id} file={file.data} onSelect={select} />}
        </Panel>
      </div>
    </div>
  );
}
