import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MantineProvider } from "@mantine/core";

import App from "./App";
import { api } from "./api";
import type { RunEvent, RunRecord } from "./types";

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
    listRuns: vi.fn(),
    getRun: vi.fn(),
    getRunEvents: vi.fn(),
    getRunEventsAll: vi.fn(),
    getRunServers: vi.fn(),
    getRunRequests: vi.fn(),
    runDownloadUrl: (id: string) => `/api/runs/${id}/download`,
  },
  errorMessage: (error: unknown) =>
    error instanceof Error ? error.message : "Unknown error",
}));

const run: RunRecord = {
  id: "01937f29-6b5a-7c1d-9e2f-3a4b5c6d7e8f",
  generated_at: "2026-12-01T01:31:02.866191+00:00",
  fingerprint: "abc123",
  event_count: 3,
  summary: { total_requests: 1, started: 1, finished: 1, dropped: 0 },
};

const events: RunEvent[] = [
  { t: 0, event: "REQUEST_ARRIVED", request_id: "r1" },
  { t: 0, event: "REQUEST_STARTED", request_id: "r1", server_id: "s1" },
  { t: 2, event: "REQUEST_FINISHED", request_id: "r1", server_id: "s1" },
];

function renderApp() {
  return render(
    <MantineProvider>
      <App />
    </MantineProvider>,
  );
}

describe("App", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
    vi.mocked(api.listServers).mockResolvedValue([]);
    vi.mocked(api.listRequests).mockResolvedValue([]);
    vi.mocked(api.getLatestRun).mockRejectedValue(new Error("no run"));
    vi.mocked(api.listRuns).mockResolvedValue([]);
    vi.mocked(api.getRunServers).mockResolvedValue([]);
    vi.mocked(api.getRunRequests).mockResolvedValue([]);
    vi.mocked(api.getRunEventsAll).mockResolvedValue([]);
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

  it("navigates to the history page via the tab", async () => {
    const user = userEvent.setup();
    renderApp();

    await user.click(screen.getByRole("tab", { name: "History" }));

    expect(window.location.pathname).toBe("/history");
    expect(await screen.findByText("Run history")).toBeInTheDocument();
  });

  it("renders the history page directly from its URL", async () => {
    window.history.replaceState(null, "", "/history");
    renderApp();

    expect(await screen.findByText("Run history")).toBeInTheDocument();
  });

  it("selects a run from a deep link", async () => {
    window.history.replaceState(null, "", "/history/01937f29-6b5a-7c1d-9e2f-3a4b5c6d7e8f");
    vi.mocked(api.listRuns).mockResolvedValue([run]);
    vi.mocked(api.getRunEventsAll).mockResolvedValue(events);
    renderApp();

    expect(await screen.findByText("Timeline · 01937f29-6b5a-7c1d-9e2f-3a4b5c6d7e8f")).toBeInTheDocument();
  });
});
