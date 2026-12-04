import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { HEALTH, READY, jsonResponse, renderApp, stubApi } from "../../test/helpers";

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
