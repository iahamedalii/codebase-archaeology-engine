import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { TestAuthGateway } from "../../test/authGateway";
import { jsonResponse, renderApp } from "../../test/helpers";
import { safeReturnTo } from "./returnTo";

const ME = {
  id: "6f1c0f0e-6d1b-4a53-9b0b-6a4a9f1f2b10",
  email: "person@example.test",
  display_name: "Test Person",
  provider: "github",
  status: "active",
  created_at: "2026-12-11T10:00:00+00:00",
};

function stubMe(respond: () => Response) {
  const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(() =>
    Promise.resolve(respond()),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

function problem(code: string, message: string, status: number): Response {
  return jsonResponse({ error: { code, message, details: null, correlation_id: "ref-1" } }, status);
}

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("signing in", () => {
  it("sends a signed-out visitor from the account page to sign-in, without calling the API", async () => {
    const fetch = stubMe(() => jsonResponse(ME));
    renderApp("/account");
    expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });

  it.each([
    ["Continue with Google", "google"],
    ["Continue with GitHub", "github"],
  ])("%s starts that provider and returns to the callback page", async (label, provider) => {
    const gateway = new TestAuthGateway();
    renderApp("/signin", gateway);
    await userEvent.click(screen.getByRole("button", { name: label }));
    expect(gateway.signIns).toEqual([
      { provider, redirectTo: `${window.location.origin}/auth/callback` },
    ]);
  });

  it("says plainly that signing in does not grant repository access", () => {
    renderApp("/signin");
    expect(screen.getByText(/access to any of your repositories/)).toBeInTheDocument();
  });

  it("goes on to the account page when the callback has a session", async () => {
    stubMe(() => jsonResponse(ME));
    renderApp("/auth/callback", new TestAuthGateway("user-1"));
    expect(await screen.findByText("person@example.test")).toBeInTheDocument();
  });

  it("reports a cancelled sign-in without showing text taken from the address", () => {
    renderApp("/auth/callback?error=access_denied&error_description=Call+this+number");
    expect(screen.getByRole("alert")).toHaveTextContent("Sign-in was cancelled.");
    expect(screen.queryByText(/Call this number/)).not.toBeInTheDocument();
  });

  it("says so when the callback ends without a session", () => {
    renderApp("/auth/callback?code=expired");
    expect(screen.getByRole("alert")).toHaveTextContent("Sign-in did not complete.");
  });

  it("explains a build without sign-in and hides the navigation link", () => {
    renderApp("/signin", null);
    expect(screen.getByText("Sign-in is not configured in this build.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sign in" })).not.toBeInTheDocument();
  });
});

describe("the account page", () => {
  it("shows the account the API returns for this user's token", async () => {
    const fetch = stubMe(() => jsonResponse(ME));
    renderApp("/account", new TestAuthGateway("user-1"));
    expect(await screen.findByText("Test Person")).toBeInTheDocument();
    expect(screen.getByText("GitHub")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith(
      "/api/v1/users/me",
      expect.objectContaining({
        headers: { Accept: "application/json", Authorization: "Bearer token-of-user-1" },
      }),
    );
  });

  it("signs out and leaves the protected page", async () => {
    stubMe(() => jsonResponse(ME));
    const gateway = new TestAuthGateway("user-1");
    renderApp("/account", gateway);
    await screen.findByText("Test Person");
    await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(gateway.signOuts).toBe(1);
    expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByText("Test Person")).not.toBeInTheDocument();
  });

  it("offers to sign in again when the API says the session is not valid", async () => {
    stubMe(() => problem("INVALID_TOKEN", "Your sign-in has expired or is not valid.", 401));
    renderApp("/account", new TestAuthGateway("user-1"));
    expect(await screen.findByRole("alert")).toHaveTextContent("expired or is not valid");
    expect(screen.getByRole("button", { name: "Sign in again" })).toBeInTheDocument();
  });

  it("shows a suspension with its reference", async () => {
    stubMe(() => problem("ACCOUNT_SUSPENDED", "This account is suspended.", 403));
    renderApp("/account", new TestAuthGateway("user-1"));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This account is suspended. Reference: ref-1",
    );
  });
});

describe("return path", () => {
  it.each([
    ["/account", "/account"],
    ["/status", "/status"],
    ["//evil.example", "/account"],
    ["/\\evil.example", "/account"],
    ["https://evil.example", "/account"],
    ["/auth/callback", "/account"],
    ["/signin", "/account"],
    [undefined, "/account"],
  ])("accepts only internal destinations: %s", (input, expected) => {
    expect(safeReturnTo(input)).toBe(expected);
  });
});
