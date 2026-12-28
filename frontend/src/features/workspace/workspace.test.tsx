import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import type { Analysis } from "../../lib/api";
import { TestAuthGateway } from "../../test/authGateway";
import { jsonResponse, renderApp, stubApi } from "../../test/helpers";
import { ID, analysed, analysis, file, usage } from "../../test/runs";
import { runState } from "../repositories/shared";

const signedIn = () => new TestAuthGateway("user-1");
const run = `/analyses/${ID}`;
const CLASS = "11111111-1111-4111-8111-111111111111";
const METHOD = "22222222-2222-4222-8222-222222222222";
const FILE = "33333333-3333-4333-8333-333333333333";

const tree = (folders: string[], files: Record<string, unknown>[] = [], path = "") =>
  jsonResponse({
    path,
    folders: folders.map((name) => ({
      name,
      path: path === "" ? name : `${path}/${name}`,
      files: 2,
      excluded: 0,
      failed: 0,
    })),
    files: files.map(file),
    next_cursor: null,
  });

const sentMethods = () => vi.mocked(fetch).mock.calls.map(([, init]) => init?.method ?? "GET");
const asked = () =>
  vi
    .mocked(fetch)
    .mock.calls.map(([input]) => (input instanceof Request ? input.url : input.toString()));

describe("what a run's state says", () => {
  it.each([
    [{ status: "pending", availability: null }, "Waiting"],
    [{ status: "running", availability: null }, "Running"],
    [{ status: "core_failed", availability: "failed" }, "Failed"],
    [{ status: "cancelled", availability: null }, "Cancelled"],
    [{ status: "core_completed", availability: "complete" }, "Completed"],
    [
      { status: "core_completed", availability: "degraded", graph_status: "failed" },
      "Completed, graph failed",
    ],
    [
      { status: "core_completed", availability: "degraded", graph_status: "pending" },
      "Completed, graph being built",
    ],
    [
      { status: "core_completed", availability: "degraded", graph_status: "none" },
      "Completed, no graph",
    ],
  ])("%o reads %s", (over, words) => {
    expect(runState({ ...analysis, ...over } as unknown as Analysis).words).toBe(words);
  });
});

describe("opening a saved result", () => {
  it("only reads: nothing is submitted and no job is polled", async () => {
    stubApi({
      [run]: () => jsonResponse({ ...analysed, job_id: ID, job_state: "completed" }),
      "/tree?path=": () => tree(["src"]),
      "/graph?limit=8": () =>
        jsonResponse({ nodes: [{ id: FILE, type: "file", path: "src/core.py", imports: 7 }] }),
      "/usage": () => usage(true),
    });
    renderApp(run, signedIn());

    expect(await screen.findByRole("link", { name: "src/core.py" })).toHaveAttribute(
      "href",
      `${run}/files?file=${FILE}`,
    );
    expect(await screen.findByRole("link", { name: "src/" })).toHaveAttribute(
      "href",
      `${run}/files?dir=src`,
    );
    expect(screen.getByRole("navigation", { name: "Result views" })).toBeInTheDocument();
    expect(new Set(sentMethods())).toEqual(new Set(["GET"]));
    expect(asked().some((url) => url.includes("/jobs/"))).toBe(false);
  });

  it("asks before spending a run on a new analysis", async () => {
    stubApi({
      [run]: () => jsonResponse(analysis),
      "/usage": () => usage(true),
      "/tree?path=": () => tree([]),
      "/graph?limit=8": () => jsonResponse({ nodes: [] }),
    });
    renderApp(run, signedIn());

    await userEvent.click(await screen.findByRole("button", { name: "Analyse again" }));

    expect(screen.getByText(/uses 1 of your 2 remaining runs/)).toBeInTheDocument();
    expect(sentMethods()).not.toContain("POST");
  });

  it("offers no new analysis where submitting is off", async () => {
    stubApi({
      [run]: () => jsonResponse(analysis),
      "/usage": () => usage(false),
      "/tree?path=": () => tree([]),
      "/graph?limit=8": () => jsonResponse({ nodes: [] }),
    });
    renderApp(run, signedIn());

    expect(await screen.findByText("Every file is at the top level.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Analyse again" })).not.toBeInTheDocument();
  });
});

describe("a run without results", () => {
  const job = {
    id: ID,
    analysis_id: ID,
    state: "running",
    stage: "parsing",
    progress: null,
    cancel_requested: false,
    attempt: 1,
    max_attempts: 3,
    started_at: null,
    updated_at: "2026-12-28T10:00:00Z",
    finished_at: null,
    retry_at: null,
    failure: null,
    correlation_id: null,
  };
  const unfinished = { ...analysis, coverage: null, availability: null, graph_status: "none" };

  it("shows the job's stage, a cancel button and no empty views", async () => {
    stubApi({
      [run]: () => jsonResponse({ ...unfinished, status: "running", job_id: ID }),
      [`/jobs/${ID}`]: () => jsonResponse(job),
    });
    renderApp(run, signedIn());

    expect(await screen.findByText("Parsing…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Result views" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Delete result" })).not.toBeInTheDocument();
  });

  it("retries a platform failure when the API allows it", async () => {
    const next = "44444444-4444-4444-8444-444444444444";
    stubApi({
      [`${run}/retry`]: () =>
        jsonResponse(
          {
            outcome: "created",
            analysis_id: next,
            job_id: null,
            status_url: null,
            analysis_url: `/api/v1/analyses/${next}`,
          },
          202,
        ),
      [run]: () => jsonResponse({ ...unfinished, status: "core_failed", can_retry: true }),
      [`/analyses/${next}`]: () =>
        jsonResponse({ ...unfinished, id: next, status: "pending", repository: "octo/retried" }),
    });
    renderApp(run, signedIn());

    await userEvent.click(await screen.findByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("heading", { name: "octo/retried" })).toBeInTheDocument();
  });

  it("points back to submitting when no retry is allowed", async () => {
    stubApi({ [run]: () => jsonResponse({ ...unfinished, status: "cancelled" }) });
    renderApp(run, signedIn());

    expect(await screen.findByText(/submit the repository again/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete result" })).toBeInTheDocument();
  });
});

describe("files", () => {
  const symbol = (id: string, over: Record<string, unknown>) => ({
    id,
    file_id: FILE,
    path: "shop/cart.py",
    parent_id: null,
    kind: "class",
    name: "Cart",
    qualified_name: "Cart",
    signature: "class Cart",
    bases: [],
    annotations: [],
    start_line: 1,
    end_line: 4,
    ...over,
  });
  const cart = {
    id: FILE,
    path: "shop/cart.py",
    language: "python",
    parse_status: "partial",
    error_lines: 3,
    symbol_count: 2,
    import_count: 1,
  };

  it("opens folders one at a time, then a file to what was found in it", async () => {
    const method = symbol(METHOD, {
      parent_id: CLASS,
      kind: "method",
      signature: "def total(self)",
    });
    stubApi({
      [run]: () => jsonResponse(analysed),
      "/tree?path=": () => tree(["shop"]),
      "/tree?path=shop": () => tree([], [cart], "shop"),
      [`/files/${FILE}`]: () => jsonResponse(file(cart)),
      [`/symbols?file_id=${FILE}&limit=100`]: () =>
        jsonResponse({ items: [symbol(CLASS, {}), method], next_cursor: null }),
      [`/imports?file_id=${FILE}&limit=100`]: () =>
        jsonResponse({
          items: [
            {
              id: CLASS,
              file_id: FILE,
              path: "shop/cart.py",
              line: 1,
              kind: "from",
              specifier: "shop",
              names: ["money"],
              resolution: "internal",
              target_file_id: ID,
              target_path: "shop/money.py",
            },
          ],
          next_cursor: null,
        }),
      [`/symbols/${METHOD}`]: () =>
        jsonResponse({
          ...method,
          excerpt: {
            start_line: 2,
            end_line: 3,
            content: "def total(self):\n    return <b>1</b>",
            redacted: false,
          },
        }),
    });
    const user = userEvent.setup();
    renderApp(`${run}/files`, signedIn());

    const folder = await screen.findByRole("button", { name: /^shop\/\s*2$/ });
    expect(folder).toHaveAttribute("aria-expanded", "false");
    expect(asked().some((url) => url.endsWith("/tree?path=shop"))).toBe(false);
    await user.click(folder);
    await user.click(await screen.findByRole("button", { name: /cart\.py/ }));

    expect(await screen.findByText(/3 lines unreadable/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "shop/cart.py" })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "shop/money.py" })).toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: "def total(self)" }));
    // Repository text is shown as text, never as markup.
    expect(await screen.findByText(/return <b>1<\/b>/)).toBeInTheDocument();
    // The folder stayed open while the address changed to the file.
    expect(screen.getByRole("button", { name: /^shop\/\s*2$/ })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("restores the open folders and the file from the address", async () => {
    const config = { id: FILE, path: "deploy/env/config.yaml", has_excerpt: true };
    stubApi({
      [run]: () => jsonResponse(analysis),
      "/tree?path=": () => tree(["deploy"]),
      "/tree?path=deploy": () => tree(["env"], [], "deploy"),
      "/tree?path=deploy%2Fenv": () => tree([], [config], "deploy/env"),
      [`/files/${FILE}`]: () => jsonResponse(file(config)),
      [`/files/${FILE}/excerpt`]: () =>
        jsonResponse({
          start_line: 1,
          end_line: 2,
          content: "password: [redacted]\n<script>x()</script>",
          redacted: true,
        }),
    });
    renderApp(`${run}/files?file=${FILE}`, signedIn());

    expect(await screen.findByRole("button", { name: /config\.yaml/ })).toHaveAttribute(
      "aria-current",
      "true",
    );
    expect(await screen.findByText(/<script>x\(\)<\/script>/)).toBeInTheDocument();
    expect(screen.getByText(/Lines 1 to 2, secrets redacted/)).toBeInTheDocument();
    // Going back to the tree keeps the folders that led to the file open.
    await userEvent.click(screen.getByRole("button", { name: "Back to files" }));
    expect(await screen.findByRole("button", { name: /config\.yaml/ })).toBeInTheDocument();
  });

  it("says why a left-out file has nothing to show", async () => {
    const secret = { id: FILE, path: ".env", exclusion_reason: "sensitive_name" };
    stubApi({
      [run]: () => jsonResponse(analysis),
      "/tree?path=": () => tree([], [secret]),
      [`/files/${FILE}`]: () => jsonResponse(file(secret)),
    });
    renderApp(`${run}/files?file=${FILE}`, signedIn());

    expect(await screen.findByText("May hold secrets (never read)")).toBeInTheDocument();
    expect(screen.getByText("No content of this file was kept.")).toBeInTheDocument();
  });
});

describe("coverage", () => {
  it("states the limits of what was read and lists what was left out", async () => {
    stubApi({
      [run]: () => jsonResponse(analysed),
      "/files?limit=100&excluded=true": () =>
        jsonResponse({
          items: [file({ id: FILE, path: ".env", exclusion_reason: "sensitive_name" })],
          next_cursor: null,
        }),
    });
    renderApp(`${run}/coverage`, signedIn());

    expect(await screen.findByText(/completely 1, partly 1/)).toBeInTheDocument();
    expect(screen.getByText(/class 1, method 1/)).toBeInTheDocument();
    expect(screen.getByText(/limited to a depth of 100/)).toBeInTheDocument();
    const leftOut = screen.getByRole("region", { name: "Left out" });
    expect(await within(leftOut).findByRole("link", { name: ".env" })).toHaveAttribute(
      "href",
      `${run}/files?file=${FILE}`,
    );
  });
});

describe("dependency graph status", () => {
  const failed = {
    ...analysis,
    graph_status: "failed",
    graph_error_code: "GRAPH_UNAVAILABLE",
    availability: "degraded",
  };

  it("says a failed graph leaves the results alone and queues a retry", async () => {
    let current: Record<string, unknown> = failed;
    stubApi({
      [`${run}/graph/retry`]: () => {
        current = { ...failed, graph_status: "pending", graph_error_code: null };
        return jsonResponse({ accepted: true, job_id: ID, status_url: "/x" }, 202);
      },
      [run]: () => jsonResponse(current),
      "/tree?path=": () => tree([]),
      "/usage": () => usage(false),
    });
    renderApp(run, signedIn());

    expect(await screen.findByText(/other results are not affected/)).toBeInTheDocument();
    expect(screen.getByText("Completed, graph failed")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Retry graph" }));

    expect(await screen.findByText(/Waiting to be built/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry graph" })).not.toBeInTheDocument();
  });

  it("treats an older API's answer as not built, and asks for no graph", async () => {
    const added = ["graph_status", "graph_error_code", "availability", "visibility", "can_retry"];
    const older = Object.fromEntries(
      Object.entries(analysis).filter(([field]) => !added.includes(field)),
    );
    stubApi({
      [run]: () => jsonResponse(older),
      "/tree?path=": () => tree([]),
      "/usage": () => usage(false),
    });
    renderApp(run, signedIn());

    expect(await screen.findByText(/Dependency graph: Not built/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry graph" })).not.toBeInTheDocument();
    expect(asked().some((url) => url.includes("/graph"))).toBe(false);
  });
});
