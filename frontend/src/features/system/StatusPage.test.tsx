import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { COMMIT, HEALTH, READY, jsonResponse, renderApp, stubApi } from "../../test/helpers";
import { SLOW_NOTICE_AFTER_MS, WAKE_UP_TIMEOUT_MS } from "./wakeUp";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("StatusPage", () => {
  it("shows health and readiness from the API", async () => {
    stubApi({ "/health": () => jsonResponse(HEALTH), "/ready": () => jsonResponse(READY) });
    renderApp("/status");
    expect(await screen.findByText(/Alive \(ok\)/)).toBeInTheDocument();
    expect(screen.getByText("0.1.0")).toBeInTheDocument();
    expect(await screen.findByText("Ready")).toBeInTheDocument();
    expect(screen.getByText(/No dependency checks are registered yet/)).toBeInTheDocument();
  });

  it("shows a failing check by name with text, not colour alone", async () => {
    stubApi({
      "/health": () => jsonResponse(HEALTH),
      "/ready": () => jsonResponse({ status: "not_ready", checks: { database: "fail" } }, 503),
    });
    renderApp("/status");
    expect(await screen.findByText("Not ready")).toBeInTheDocument();
    expect(screen.getByText("database")).toBeInTheDocument();
    expect(screen.getByText("failing")).toBeInTheDocument();
  });

  it("shows a degraded advisory check in words while the API is still ready", async () => {
    stubApi({
      "/health": () => jsonResponse(HEALTH),
      "/ready": () =>
        jsonResponse({ status: "ready", checks: { database: "ok", queue: "degraded" } }),
    });
    renderApp("/status");
    expect(await screen.findByText("Ready")).toBeInTheDocument();
    expect(screen.getByText("queue")).toBeInTheDocument();
    expect(screen.getByText("degraded")).toBeInTheDocument();
  });

  it("shows the error message and the correlation id when the API fails", async () => {
    stubApi({
      "/health": () =>
        jsonResponse(
          {
            error: {
              code: "INTERNAL_ERROR",
              message: "An unexpected error occurred.",
              details: null,
              correlation_id: "ref-123456",
            },
          },
          500,
        ),
      "/ready": () => jsonResponse(READY),
    });
    renderApp("/status");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("An unexpected error occurred.");
    expect(alert).toHaveTextContent("ref-123456");
  });

  it("explains an unreachable API without a stack trace", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))),
    );
    renderApp("/status");
    const alerts = await screen.findAllByRole("alert");
    expect(alerts[0]).toHaveTextContent("The API could not be reached.");
  });

  it("re-checks when the button is pressed", async () => {
    stubApi({ "/health": () => jsonResponse(HEALTH), "/ready": () => jsonResponse(READY) });
    renderApp("/status");
    await screen.findByText(/Alive/);
    const button = screen.getByRole("button", { name: "Check again" });
    await waitFor(() => {
      expect(button).toBeEnabled();
    });
    const fetchMock = vi.mocked(fetch);
    const before = fetchMock.mock.calls.length;
    await userEvent.click(button);
    await waitFor(() => {
      expect(fetchMock.mock.calls.length).toBeGreaterThan(before);
    });
  });
});

describe("StatusPage on sleeping free hosting", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllEnvs();
  });

  it("shows the build commit the API reports, shortened", async () => {
    stubApi({ "/health": () => jsonResponse(HEALTH), "/ready": () => jsonResponse(READY) });
    renderApp("/status");
    expect(await screen.findByText(COMMIT.slice(0, 7))).toBeInTheDocument();
  });

  it("says the build is unknown for a local run without a commit", async () => {
    stubApi({
      "/health": () => jsonResponse({ ...HEALTH, commit: null }),
      "/ready": () => jsonResponse(READY),
    });
    renderApp("/status");
    expect(await screen.findByText("unknown (local run)")).toBeInTheDocument();
  });

  it("explains a slow API only after a few seconds, and stops once it answers", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let release: (() => void) | undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    stubApi({
      "/health": async () => {
        await gate;
        return jsonResponse(HEALTH);
      },
      "/ready": () => jsonResponse(READY),
    });
    renderApp("/status");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(SLOW_NOTICE_AFTER_MS + 500);
    });
    expect(await screen.findByRole("status")).toHaveTextContent(/sleeps when idle/);

    await act(async () => {
      release?.();
      await gate;
    });
    await screen.findByText(/Alive \(ok\)/);
    await waitFor(() => {
      expect(screen.queryByRole("status")).not.toBeInTheDocument();
    });
  });

  it("waits much longer than the client default before giving up on a waking API", async () => {
    stubApi({ "/health": () => jsonResponse(HEALTH), "/ready": () => jsonResponse(READY) });
    renderApp("/status");
    await screen.findByText(/Alive/);
    expect(WAKE_UP_TIMEOUT_MS).toBeGreaterThanOrEqual(60_000);
  });
});

describe("HostingNotice", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("is hidden unless the build is marked as demo-tier", () => {
    renderApp("/");
    expect(screen.queryByText(/Demo-tier hosting/)).not.toBeInTheDocument();
  });

  it("discloses the temporary hosting limits when VITE_HOSTING_TIER is demo", () => {
    vi.stubEnv("VITE_HOSTING_TIER", "demo");
    renderApp("/");
    expect(screen.getByText(/Demo-tier hosting/)).toHaveTextContent(/about a minute/);
    expect(screen.getByText(/Demo-tier hosting/)).toHaveTextContent(/not guaranteed/);
  });

  it("keeps the notice outside the main landmark so it is read before the page content", () => {
    vi.stubEnv("VITE_HOSTING_TIER", "demo");
    renderApp("/");
    expect(screen.getByRole("main")).not.toContainElement(screen.getByText(/Demo-tier hosting/));
  });
});
