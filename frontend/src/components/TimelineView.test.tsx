import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MantineProvider } from "@mantine/core";

import { TimelineView } from "./TimelineView";
import { api } from "../api";
import type { RunMeta } from "../types";

vi.mock("../api", () => ({
  api: {
    getEvents: vi.fn(),
    listRequests: vi.fn().mockResolvedValue([]),
  },
  errorMessage: (error: unknown) =>
    error instanceof Error ? error.message : "Unknown error",
}));

const latestRun: RunMeta = {
  generated_at: "2026-01-01T00:00:00+00:00",
  fingerprint: "abc",
  event_count: 3,
  summary: { total_requests: 1, started: 1, finished: 1, dropped: 0 },
};

function renderTimeline(run: RunMeta | null) {
  return render(
    <MantineProvider>
      <TimelineView latestRun={run} servers={[]} />
    </MantineProvider>,
  );
}

describe("TimelineView", () => {
  it("shows an empty state without a run", () => {
    renderTimeline(null);
    expect(screen.getByText(/Run a simulation/)).toBeInTheDocument();
  });

  it("renders the gantt chart for a run", async () => {
    vi.mocked(api.getEvents).mockResolvedValue({
      items: [
        { t: 0, event: "REQUEST_ARRIVED", request_id: "r1" },
        { t: 0, event: "REQUEST_STARTED", request_id: "r1", server_id: "s1" },
        { t: 2, event: "REQUEST_FINISHED", request_id: "r1", server_id: "s1" },
      ],
      total: 3,
    });

    renderTimeline(latestRun);

    const svg = await screen.findByRole("img", { name: /Gantt timeline/ });
    expect(svg).toBeInTheDocument();
    // One execution bar (and no wait segment, since r1 starts at its arrival).
    expect(svg.querySelectorAll("rect")).toHaveLength(1);
  });

  it("renders a wait segment when a request queues", async () => {
    vi.mocked(api.getEvents).mockResolvedValue({
      items: [
        { t: 0, event: "REQUEST_ARRIVED", request_id: "r1" },
        { t: 0, event: "REQUEST_ARRIVED", request_id: "r2" },
        { t: 0, event: "REQUEST_STARTED", request_id: "r1", server_id: "s1" },
        { t: 2, event: "REQUEST_FINISHED", request_id: "r1", server_id: "s1" },
        { t: 2, event: "REQUEST_STARTED", request_id: "r2", server_id: "s1" },
        { t: 4, event: "REQUEST_FINISHED", request_id: "r2", server_id: "s1" },
      ],
      total: 6,
    });

    renderTimeline(latestRun);

    const svg = await screen.findByRole("img", { name: /Gantt timeline/ });
    // Two execution bars + one wait segment (r2 waited from t=0 to t=2).
    expect(svg.querySelectorAll("rect")).toHaveLength(3);

    // Waiting requests live in a single shared "queue" lane.
    const labels = [...svg.querySelectorAll("text")].map((node) => node.textContent ?? "");
    expect(labels.some((label) => label.includes("queue"))).toBe(true);
  });

  it("includes work units and memory in request tooltips", async () => {
    vi.mocked(api.getEvents).mockResolvedValue({
      items: [
        { t: 0, event: "REQUEST_ARRIVED", request_id: "r1" },
        { t: 0, event: "REQUEST_STARTED", request_id: "r1", server_id: "s1" },
        { t: 3, event: "REQUEST_FINISHED", request_id: "r1", server_id: "s1" },
      ],
      total: 3,
    });
    vi.mocked(api.listRequests).mockResolvedValue([
      { request_id: "r1", t: 0, work_units: 20, mem_mb: 200 },
    ]);

    renderTimeline(latestRun);

    const svg = await screen.findByRole("img", { name: /Gantt timeline/ });
    const titles = [...svg.querySelectorAll("title")].map((node) => node.textContent ?? "");
    expect(titles.some((title) => title.includes("20 work units") && title.includes("200 MB"))).toBe(true);
  });
});
