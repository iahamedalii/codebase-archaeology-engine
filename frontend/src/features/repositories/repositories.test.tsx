import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { TestAuthGateway } from "../../test/authGateway";
import { jsonResponse, renderApp, stubApi } from "../../test/helpers";
import { ID, analysis, connection, usage } from "../../test/runs";

const signedIn = () => new TestAuthGateway("user-1");

describe("repositories page", () => {
  it("says submitting is off and disables the form", async () => {
    stubApi({
      "/github/connection": () => connection(),
      "/usage": () => usage(false),
      "/analyses": () => jsonResponse({ items: [], next_cursor: null }),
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
      "/analyses": () => jsonResponse({ items: [], next_cursor: null }),
    });
    renderApp("/repositories", signedIn());

    await userEvent.click(await screen.findByRole("radio", { name: "From my GitHub" }));

    expect(
      await screen.findByRole("option", { name: "octo/secret (private)" }),
    ).toBeInTheDocument();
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
    // Excerpts of source are stored, and the page must say so (ADR-0003, ADR-0006).
    expect(screen.getByText(/short excerpts of source/)).toBeInTheDocument();
  });

  it("loads older saved results with the cursor the API gave", async () => {
    const older = {
      ...analysis,
      id: "99999999-9999-4999-8999-999999999999",
      repository: "octo/old",
    };
    stubApi({
      "/github/connection": () => connection(),
      "/usage": () => usage(true),
      "/analyses": () => jsonResponse({ items: [analysis], next_cursor: "bmV4dA==" }),
      "/analyses?cursor=bmV4dA%3D%3D": () => jsonResponse({ items: [older], next_cursor: null }),
    });
    renderApp("/repositories", signedIn());

    await userEvent.click(await screen.findByRole("button", { name: "Show more" }));

    expect(await screen.findByRole("link", { name: "octo/old" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "octo/demo" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show more" })).not.toBeInTheDocument();
  });

  it("offers an existing result, and starts a new run only when asked", async () => {
    const sent: unknown[] = [];
    stubApi({
      "/github/connection": () => connection(),
      "/usage": () => usage(true),
      "/analyses": () => {
        const init = vi.mocked(fetch).mock.lastCall?.[1];
        if (init?.method !== "POST") return jsonResponse({ items: [], next_cursor: null });
        sent.push(JSON.parse(init.body as string));
        return jsonResponse({
          outcome: sent.length === 1 ? "already_completed" : "created",
          analysis_id: ID,
          job_id: null,
          status_url: null,
          analysis_url: `/api/v1/analyses/${ID}`,
        });
      },
      [`/analyses/${ID}`]: () => jsonResponse(analysis),
    });
    const user = userEvent.setup();
    renderApp("/repositories", signedIn());

    await user.type(await screen.findByLabelText("Public GitHub repository"), "octo/demo");
    await user.click(screen.getByRole("button", { name: "Submit" }));
    expect(await screen.findByText(/Nothing was used/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Repositories" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Analyse again (uses 1 run)" }));

    expect(await screen.findByRole("heading", { name: "octo/demo" })).toBeInTheDocument();
    expect(sent).toHaveLength(2);
    expect(sent[1]).toMatchObject({ reanalyze: true });
  });
});
