import { beforeEach, describe, expect, it, vi } from "vitest";
import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MantineProvider } from "@mantine/core";

import { api } from "../api";
import { HistoryView } from "./HistoryView";
import type { RequestSpec, RunEvent, RunRecord, Server } from "../types";

vi.mock("../api", () => ({
  api: {
    listRuns: vi.fn(),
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

const servers: Server[] = [
  { id: "s1", cpu_units_per_tick: 10, mem_mb: 1024, rate_limit_per_sec: 2 },
];

const specs: RequestSpec[] = [{ request_id: "r1", t: 0, work_units: 20, mem_mb: 200 }];

function Harness() {
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  return <HistoryView selectedRunId={selectedRunId} onSelectRun={setSelectedRunId} />;
}

function renderHistory() {
  return render(
    <MantineProvider>
      <Harness />
    </MantineProvider>,
  );
}

describe("HistoryView", () => {
  beforeEach(() => {
    vi.mocked(api.listRuns).mockResolvedValue([run]);
    vi.mocked(api.getRunEventsAll).mockResolvedValue(events);
    vi.mocked(api.getRunServers).mockResolvedValue(servers);
    vi.mocked(api.getRunRequests).mockResolvedValue(specs);
  });

  it("lists past runs", async () => {
    renderHistory();
    expect(await screen.findByText("01937f29-6b5a-7c1d-9e2f-3a4b5c6d7e8f")).toBeInTheDocument();
  });

  it("shows an empty state when there are no runs", async () => {
    vi.mocked(api.listRuns).mockResolvedValue([]);
    renderHistory();
    expect(await screen.findByText(/No runs yet/)).toBeInTheDocument();
  });

  it("renders a timeline, resource view, and trace for a selected run", async () => {
    const user = userEvent.setup();
    renderHistory();

    await user.click(await screen.findByRole("button", { name: /View/ }));

    expect(await screen.findByRole("img", { name: /Gantt timeline/ })).toBeInTheDocument();
    expect(screen.getByText(/Resources at t=/)).toBeInTheDocument();
    expect(screen.getByText("REQUEST_STARTED")).toBeInTheDocument();
  });
});
