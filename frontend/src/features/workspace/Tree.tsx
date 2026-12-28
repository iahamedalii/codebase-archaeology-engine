import { useInfiniteQuery } from "@tanstack/react-query";

import { getAnalysisTree, type InventoryFile } from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { Loading, MoreButton } from "../ui/Panel";

interface TreeProps {
  analysisId: string;
  open: ReadonlySet<string>;
  selected: string | null;
  onToggle: (path: string) => void;
  onSelect: (fileId: string) => void;
}

const rowClass = "flex w-full items-baseline gap-2 px-2 py-1 text-left hover:bg-surface-subtle";

function note(file: InventoryFile): string {
  if (file.exclusion_reason !== null) return "left out";
  return file.parse_status === "failed" || file.parse_status === "skipped" ? "not parsed" : "";
}

/**
 * One directory. Its contents are asked for only when it is opened, a page at a time, so a
 * large repository never arrives all at once. Names are repository text, shown as text.
 */
export function Directory({ path, ...tree }: TreeProps & { path: string }) {
  const { userId } = useAuth();
  const token = useApiToken();
  const entries = useInfiniteQuery({
    queryKey: ["account", userId, "tree", tree.analysisId, path],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) =>
      getAnalysisTree(await token(), tree.analysisId, { path, cursor: pageParam }, { signal }),
    getNextPageParam: (page) => page.next_cursor,
  });
  if (entries.isPending) return <Loading />;
  const folders = entries.data?.pages.flatMap((page) => page.folders) ?? [];
  const files = entries.data?.pages.flatMap((page) => page.files) ?? [];

  return (
    <>
      {entries.isError && <ErrorLine error={entries.error} />}
      <ul className={path === "" ? "" : "ml-3 border-l border-border pl-1"}>
        {folders.map((folder) => {
          const expanded = tree.open.has(folder.path);
          return (
            <li key={folder.path}>
              <button
                type="button"
                className={rowClass}
                aria-expanded={expanded}
                onClick={() => {
                  tree.onToggle(folder.path);
                }}
              >
                <span aria-hidden="true" className="w-3 shrink-0 font-mono text-ink-secondary">
                  {expanded ? "−" : "+"}
                </span>
                <span className="min-w-0 break-all font-mono font-semibold">{folder.name}/</span>
                <span className="ml-auto shrink-0 text-meta text-ink-secondary">
                  {folder.files}
                </span>
              </button>
              {expanded && <Directory {...tree} path={folder.path} />}
            </li>
          );
        })}
        {files.map((file) => (
          <li key={file.id}>
            <button
              type="button"
              className={`${rowClass} aria-current:bg-accent/10 aria-current:font-semibold`}
              aria-current={tree.selected === file.id ? "true" : undefined}
              onClick={() => {
                tree.onSelect(file.id);
              }}
            >
              <span aria-hidden="true" className="w-3 shrink-0" />
              <span
                className={`min-w-0 break-all font-mono ${file.exclusion_reason === null ? "" : "text-ink-secondary"}`}
              >
                {file.path.slice(file.path.lastIndexOf("/") + 1)}
              </span>
              <span className="ml-auto shrink-0 text-meta text-ink-secondary">{note(file)}</span>
            </button>
          </li>
        ))}
      </ul>
      {entries.hasNextPage && (
        <MoreButton
          busy={entries.isFetchingNextPage}
          onClick={() => {
            void entries.fetchNextPage();
          }}
        />
      )}
    </>
  );
}
