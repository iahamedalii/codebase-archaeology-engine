import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { TestAuthGateway } from "../../test/authGateway";
import { COMMIT, jsonResponse, renderApp, stubApi } from "../../test/helpers";

const ID = "5f3a2c1e-8b7d-4e6f-9a0b-1c2d3e4f5a6b";
const signedIn = () => new TestAuthGateway("user-1");

const connection = (over: Record<string, unknown> = {}) =>
  jsonResponse({
    configured: true,
    connected: false,
    account_login: null,
    install_url: "https://github.com/apps/codeatlas/installations/new",
    ...over,
  });

const usage = (enabled: boolean) =>
  jsonResponse({
    submission_enabled: enabled,
    analyses: { limit: 2, used: 0, remaining: 2, window_hours: 24, next_available_at: null },
    entries: [],
  });

const analysis = {
  id: ID,
  repository_source_id: ID,
  revision: { type: "default_branch", name: null },
  resolved_commit: COMMIT,
  engine_version: "0.6.0",
  status: "core_completed",
  retry_of: null,
  created_at: "2026-12-22T10:00:00Z",
  job_id: null,
  job_state: null,
  repository: "octo/demo",
  graph_status: "validated",
  graph_error_code: null,
  availability: "complete",
  coverage: {
    files: {
      total: 3,
      included: 2,
      excluded: 1,
      excluded_by_reason: { sensitive_name: 1 },
      unsafe_paths: 0,
    },
    languages: { python: 2 },
    history: { requested_depth: 100, commits: 100, truncated: true },
    submodules: 0,
    lfs_pointers: 0,
    analysis: "not_available",
  },
};

const file = (over: Record<string, unknown>) => ({
  id: ID,
  path: "a.py",
  kind: "file",
  size_bytes: 9,
  language: null,
  exclusion_reason: null,
  parse_status: null,
  parse_note: null,
  error_lines: null,
  symbol_count: null,
  import_count: null,
  has_excerpt: false,
  ...over,
});

const analysed = {
  ...analysis,
  engine_version: "0.7.0",
  coverage: {
    ...analysis.coverage,
    analysis: "completed",
    parsing: { parsed: 1, partial: 1, failed: 0, skipped: 0, memory_capped: true },
    symbols: { total: 2, by_kind: { class: 1, method: 1 }, truncated: false },
    imports: { total: 1, by_resolution: { internal: 1, external: 0 }, truncated: false },
    snippets: { total: 2, redacted: 1, left_out_by_account_limit: 0 },
  },
};

const symbol = (id: string, over: Record<string, unknown>) => ({
  id,
  file_id: ID,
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

const CLASS = "11111111-1111-4111-8111-111111111111";
const METHOD = "22222222-2222-4222-8222-222222222222";

describe("analysis results", () => {
  it("opens a file to its declarations, imports and a stored excerpt", async () => {
    const method = symbol(METHOD, {
      parent_id: CLASS,
      kind: "method",
      signature: "def total(self)",
    });
    stubApi({
      [`/analyses/${ID}`]: () => jsonResponse(analysed),
      "/files?limit=100": () =>
        jsonResponse({
          items: [
            file({
              path: "shop/cart.py",
              language: "python",
              parse_status: "partial",
              error_lines: 3,
              symbol_count: 2,
              import_count: 1,
            }),
          ],
          next_cursor: null,
        }),
      [`/symbols?file_id=${ID}&limit=100`]: () =>
        jsonResponse({ items: [symbol(CLASS, {}), method], next_cursor: null }),
      [`/imports?file_id=${ID}&limit=100`]: () =>
        jsonResponse({
          items: [
            {
              id: CLASS,
              file_id: ID,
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
    renderApp(`/analyses/${ID}`, signedIn());

    expect(await screen.findByText(/completely 1, partly 1/)).toBeInTheDocument();
    expect(screen.getByText(/class 1, method 1/)).toBeInTheDocument();
    expect(await screen.findByText(/3 lines unreadable/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "shop/cart.py" }));
    expect(await screen.findByText(/shop\/money.py/)).toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: "def total(self)" }));

    // Repository text is shown as text, never as markup.
    expect(await screen.findByText(/return <b>1<\/b>/)).toBeInTheDocument();
  });
});

describe("kept documents", () => {
  it("opens a configuration file as plain text", async () => {
    stubApi({
      [`/analyses/${ID}`]: () =>
        jsonResponse({
          ...analysis,
          coverage: {
            ...analysis.coverage,
            analysis: "no_supported_files",
            documents: { eligible: 2, kept: 1, redacted: 1 },
          },
        }),
      "/files?limit=100": () =>
        jsonResponse({
          items: [file({ path: "deploy/config.yaml", has_excerpt: true })],
          next_cursor: null,
        }),
      [`/files/${ID}/excerpt`]: () =>
        jsonResponse({
          start_line: 1,
          end_line: 2,
          content: "password: [redacted]\n<script>x()</script>",
          redacted: true,
        }),
    });
    const user = userEvent.setup();
    renderApp(`/analyses/${ID}`, signedIn());

    expect(await screen.findByText(/1 of 2 configuration and document files/)).toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: "deploy/config.yaml" }));

    expect(await screen.findByText(/<script>x\(\)<\/script>/)).toBeInTheDocument();
    expect(screen.getByText(/Lines 1 to 2, secrets redacted/)).toBeInTheDocument();
  });
});

describe("repositories page", () => {
  it("says submitting is off and disables the form", async () => {
    stubApi({
      "/github/connection": () => connection(),
      "/usage": () => usage(false),
      "/analyses": () => jsonResponse({ items: [] }),
    });
    renderApp("/repositories", signedIn());

    expect(await screen.findByText(/Submitting is switched off/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Submit" })).toBeDisabled();
    expect(await screen.findByRole("button", { name: "Connect GitHub" })).toBeEnabled();
  });

  it("offers the picker only to a connected account", async () => {
    stubApi({
      "/github/connection": () => connection({ connected: true, account_login: "octo" }),
      "/github/repositories": () =>
        jsonResponse({
          items: [
            { id: 7, full_name: "octo/secret", private: true, default_branch: "main", size_kb: 1 },
          ],
        }),
      "/usage": () => usage(true),
      "/analyses": () => jsonResponse({ items: [] }),
    });
    renderApp("/repositories", signedIn());

    await userEvent.click(await screen.findByRole("radio", { name: "From my GitHub" }));

    expect(
      await screen.findByRole("option", { name: "octo/secret (private)" }),
    ).toBeInTheDocument();
  });

  it("says when a run listed files without parsing them", async () => {
    stubApi({
      [`/analyses/${ID}`]: () => jsonResponse(analysis),
      "/files?limit=100": () =>
        jsonResponse({
          items: [file({ path: ".env", exclusion_reason: "sensitive_name" })],
          next_cursor: null,
        }),
    });
    renderApp(`/analyses/${ID}`, signedIn());

    expect(await screen.findByText(/Listed, not parsed/)).toBeInTheDocument();
    expect(await screen.findByText(".env")).toBeInTheDocument();
    expect(screen.getByText(/limited to a depth of 100/)).toBeInTheDocument();
  });

  it("finishes a GitHub connection once and names the account", async () => {
    let calls = 0;
    stubApi({
      "/github/connect/complete": () => {
        calls += 1;
        return connection({ connected: true, account_login: "octo" });
      },
    });
    renderApp("/github/callback?code=abc&state=xyz", signedIn());

    expect(await screen.findByText(/Connected to the GitHub account octo/)).toBeInTheDocument();
    expect(calls).toBe(1);
  });

  it("explains what is stored without signing in", async () => {
    renderApp("/privacy", new TestAuthGateway());

    expect(await screen.findByRole("heading", { name: "What is stored" })).toBeInTheDocument();
  });
});

describe("dependency graph status", () => {
  const failed = {
    ...analysis,
    graph_status: "failed",
    graph_error_code: "GRAPH_UNAVAILABLE",
    availability: "degraded",
  };
  const files = () => jsonResponse({ items: [], next_cursor: null });

  it("says a failed graph leaves the results alone and queues a retry", async () => {
    let current: Record<string, unknown> = failed;
    stubApi({
      [`/analyses/${ID}/graph/retry`]: () => {
        current = { ...failed, graph_status: "pending", graph_error_code: null };
        return jsonResponse({ accepted: true, job_id: ID, status_url: "/x" }, 202);
      },
      [`/analyses/${ID}`]: () => jsonResponse(current),
      "/files?limit=100": files,
    });
    const user = userEvent.setup();
    renderApp(`/analyses/${ID}`, signedIn());

    expect(await screen.findByText(/results on this page are not affected/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry graph" }));

    expect(await screen.findByText("Waiting to be built")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry graph" })).not.toBeInTheDocument();
  });

  it("offers no retry for a built graph, and treats an older API's answer as not built", async () => {
    const older: Record<string, unknown> = { ...analysis };
    delete older["graph_status"];
    delete older["graph_error_code"];
    delete older["availability"];
    stubApi({ [`/analyses/${ID}`]: () => jsonResponse(older), "/files?limit=100": files });
    renderApp(`/analyses/${ID}`, signedIn());

    expect(await screen.findByText("Not built")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retry graph" })).not.toBeInTheDocument();
  });
});
