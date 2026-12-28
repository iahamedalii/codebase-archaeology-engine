import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { HEALTH, READY, jsonResponse, renderApp, stubApi } from "../test/helpers";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("routing and shell", () => {
  it("renders the home page inside the landmarks", () => {
    renderApp("/");
    expect(
      screen.getByRole("heading", { level: 1, name: "Codebase Archaeology Engine" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Primary" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveAttribute("href", "#main");
  });

  it("does not claim the views that are still to come", () => {
    renderApp("/");
    expect(screen.getByText(/questions to an assistant\s+are not built yet/)).toBeInTheDocument();
  });

  it("navigates to the status page from the navigation", async () => {
    stubApi({ "/health": () => jsonResponse(HEALTH), "/ready": () => jsonResponse(READY) });
    renderApp("/");
    await userEvent.click(screen.getByRole("link", { name: "System status" }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "System status" }),
    ).toBeInTheDocument();
  });

  it("renders a not-found page for unknown addresses", () => {
    renderApp("/no/such/page");
    expect(screen.getByRole("heading", { level: 1, name: "Page not found" })).toBeInTheDocument();
  });
});
