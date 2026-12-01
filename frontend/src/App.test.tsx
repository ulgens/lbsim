import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MantineProvider } from "@mantine/core";

import App from "./App";
import { api } from "./api";

vi.mock("./api", () => ({
  api: {
    listServers: vi.fn(),
    listRequests: vi.fn(),
    getLatestRun: vi.fn(),
    createServer: vi.fn(),
    updateServer: vi.fn(),
    deleteServer: vi.fn(),
    getConfig: vi.fn(),
    createRun: vi.fn(),
    getEvents: vi.fn(),
  },
  errorMessage: (error: unknown) =>
    error instanceof Error ? error.message : "Unknown error",
}));

function renderApp() {
  return render(
    <MantineProvider>
      <App />
    </MantineProvider>,
  );
}

describe("App", () => {
  beforeEach(() => {
    vi.mocked(api.listServers).mockResolvedValue([]);
    vi.mocked(api.listRequests).mockResolvedValue([]);
    vi.mocked(api.getLatestRun).mockRejectedValue(new Error("no run"));
  });

  it("renders the dashboard title", () => {
    renderApp();
    expect(screen.getByText("LBSim Dashboard")).toBeInTheDocument();
  });

  it("renders the main sections", async () => {
    renderApp();

    // Wait for the server list to load (shows the empty state).
    expect((await screen.findAllByText(/No servers configured/)).length).toBeGreaterThan(0);

    // Sections are present; Mantine may render them more than once under jsdom.
    for (const heading of ["Simulation", "Servers", "Trace", "Requests"]) {
      expect(screen.getAllByText(heading).length).toBeGreaterThan(0);
    }
  });
});
