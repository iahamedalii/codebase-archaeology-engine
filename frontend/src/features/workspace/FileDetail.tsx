import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  getAnalysisFileExcerpt,
  getAnalysisSymbol,
  listAnalysisImports,
  listAnalysisSymbols,
  type FileExcerpt,
  type ImportEntry,
  type SymbolEntry,
} from "../../lib/api";
import { useApiToken } from "../auth/useApiToken";
import { useAuth } from "../auth/useAuth";
import { ErrorLine } from "../system/ErrorLine";
import { buttonClass, linkClass } from "../repositories/shared";

// Everything shown here is text from a repository. React escapes it; it is never set as HTML.

function Stored({ excerpt }: { excerpt: FileExcerpt }) {
  return (
    <figure className="space-y-1">
      <figcaption className="text-ink-secondary">
        Lines {excerpt.start_line} to {excerpt.end_line}
        {excerpt.redacted && ", secrets redacted"}
      </figcaption>
      <pre className="overflow-x-auto border border-border bg-surface-subtle p-2 font-mono">
        {excerpt.content}
      </pre>
    </figure>
  );
}

function Excerpt({ analysisId, symbolId }: { analysisId: string; symbolId: string }) {
  const { userId } = useAuth();
  const token = useApiToken();
  const detail = useQuery({
    queryKey: ["account", userId, "symbol", analysisId, symbolId],
    queryFn: async ({ signal }) =>
      getAnalysisSymbol(await token(), analysisId, symbolId, { signal }),
  });
  if (detail.isPending) return <p className="text-ink-secondary">Loading…</p>;
  if (detail.isError) return <ErrorLine error={detail.error} />;
  const excerpt = detail.data.excerpt;
  if (excerpt === null) return <p className="text-ink-secondary">No excerpt was kept.</p>;
  return <Stored excerpt={excerpt} />;
}

/** A configuration, build or documentation file, as plain text: never rendered as markup. */
export function FileText({ analysisId, fileId }: { analysisId: string; fileId: string }) {
  const { userId } = useAuth();
  const token = useApiToken();
  const text = useQuery({
    queryKey: ["account", userId, "excerpt", analysisId, fileId],
    queryFn: async ({ signal }) =>
      getAnalysisFileExcerpt(await token(), analysisId, fileId, { signal }),
  });
  if (text.isPending) return <p className="text-ink-secondary">Loading…</p>;
  if (text.isError) return <ErrorLine error={text.error} />;
  return <Stored excerpt={text.data} />;
}

/** How far inside other declarations each one sits, from the ones loaded so far. */
function depths(symbols: SymbolEntry[]): Map<string, number> {
  const found = new Map<string, number>();
  for (const symbol of symbols) {
    const outer = symbol.parent_id === null ? -1 : (found.get(symbol.parent_id) ?? -1);
    found.set(symbol.id, outer + 1);
  }
  return found;
}

function Target({ item, onOpen }: { item: ImportEntry; onOpen: (fileId: string) => void }) {
  if (item.resolution !== "internal") return item.resolution;
  const { target_file_id: file, target_path: path } = item;
  if (file === null || path === null) return path ?? "a package in this repository";
  return (
    <button
      type="button"
      className={`${linkClass} break-all text-left font-mono`}
      onClick={() => {
        onOpen(file);
      }}
    >
      {path}
    </button>
  );
}

function More({ query }: { query: { hasNextPage: boolean; fetchNextPage: () => unknown } }) {
  if (!query.hasNextPage) return null;
  return (
    <button
      type="button"
      className={buttonClass}
      onClick={() => {
        void query.fetchNextPage();
      }}
    >
      Show more
    </button>
  );
}

export function FileDetail({
  analysisId,
  fileId,
  onOpen,
}: {
  analysisId: string;
  fileId: string;
  onOpen: (fileId: string) => void;
}) {
  const { userId } = useAuth();
  const token = useApiToken();
  const [shown, setShown] = useState<string | null>(null);
  const symbols = useInfiniteQuery({
    queryKey: ["account", userId, "symbols", analysisId, fileId],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) =>
      listAnalysisSymbols(await token(), analysisId, { fileId, cursor: pageParam }, { signal }),
    getNextPageParam: (page) => page.next_cursor,
  });
  const imports = useInfiniteQuery({
    queryKey: ["account", userId, "imports", analysisId, fileId],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) =>
      listAnalysisImports(await token(), analysisId, { fileId, cursor: pageParam }, { signal }),
    getNextPageParam: (page) => page.next_cursor,
  });
  const declared = symbols.data?.pages.flatMap((page) => page.items) ?? [];
  const imported = imports.data?.pages.flatMap((page) => page.items) ?? [];
  const depth = depths(declared);

  return (
    <div className="space-y-3">
      <div className="space-y-1">
        <h3 className="font-semibold">Declarations</h3>
        {symbols.isPending && <p className="text-ink-secondary">Loading…</p>}
        {symbols.isError && <ErrorLine error={symbols.error} />}
        {symbols.isSuccess && declared.length === 0 && <p className="text-ink-secondary">None.</p>}
        <ul>
          {declared.map((symbol) => (
            <li key={symbol.id} className="border-b border-border py-1 last:border-b-0">
              <div className="flex items-baseline gap-3">
                <span className="w-10 shrink-0 text-right font-mono text-meta text-ink-secondary">
                  <span className="sr-only">line </span>
                  {symbol.start_line}
                </span>
                <button
                  type="button"
                  className={`${linkClass} min-w-0 break-all text-left font-mono`}
                  style={{ marginLeft: `${Math.min(depth.get(symbol.id) ?? 0, 6)}rem` }}
                  aria-expanded={shown === symbol.id}
                  onClick={() => {
                    setShown(shown === symbol.id ? null : symbol.id);
                  }}
                >
                  {symbol.signature || symbol.name}
                </button>
                <span className="ml-auto hidden shrink-0 text-meta text-ink-secondary sm:block">
                  {symbol.kind.replaceAll("_", " ")}
                </span>
              </div>
              {shown === symbol.id && <Excerpt analysisId={analysisId} symbolId={symbol.id} />}
            </li>
          ))}
        </ul>
        <More query={symbols} />
      </div>
      <div className="space-y-1">
        <h3 className="font-semibold">Imports</h3>
        {imports.isError && <ErrorLine error={imports.error} />}
        {imports.isSuccess && imported.length === 0 && <p className="text-ink-secondary">None.</p>}
        <ul className="space-y-1">
          {imported.map((item) => (
            <li key={item.id} className="flex items-baseline gap-3 py-0.5">
              <span className="w-10 shrink-0 text-right font-mono text-meta text-ink-secondary">
                <span className="sr-only">line </span>
                {item.line}
              </span>
              <span className="min-w-0 break-all">
                <span className="font-mono">{item.specifier}</span>
                {item.names.length > 0 && (
                  <span className="font-mono"> ({item.names.join(", ")})</span>
                )}
                <span className="text-ink-secondary">
                  : <Target item={item} onOpen={onOpen} />
                </span>
              </span>
            </li>
          ))}
        </ul>
        <More query={imports} />
      </div>
    </div>
  );
}
