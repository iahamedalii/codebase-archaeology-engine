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
  },
};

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

  it("shows what a run acquired without calling it an analysis", async () => {
    stubApi({
      [`/analyses/${ID}`]: () => jsonResponse(analysis),
      "/files?limit=100": () =>
        jsonResponse({
          items: [
            {
              path: ".env",
              kind: "file",
              size_bytes: 9,
              language: null,
              exclusion_reason: "sensitive_name",
            },
          ],
          next_cursor: null,
        }),
    });
    renderApp(`/analyses/${ID}`, signedIn());

    expect(await screen.findByText(/Acquired, not analysed/)).toBeInTheDocument();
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
