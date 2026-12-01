import { describe, expect, it } from "vitest";

import { assignQueueRows, assignServerRows, buildResourceUsage, buildTimeline } from "./timeline";
import type { RequestSpec, RunEvent, Server, TimelineRequest } from "./types";

describe("buildTimeline", () => {
  it("derives arrivals, starts, and finishes", () => {
    const events: RunEvent[] = [
      { t: 0, event: "REQUEST_ARRIVED", request_id: "r1" },
      { t: 0, event: "REQUEST_STARTED", request_id: "r1", server_id: "s1" },
      { t: 2, event: "REQUEST_FINISHED", request_id: "r1", server_id: "s1" },
    ];

    const timeline = buildTimeline(events);

    expect(timeline.servers).toEqual(["s1"]);
    expect(timeline.max_t).toBe(2);
    expect(timeline.requests).toHaveLength(1);
    expect(timeline.requests[0]).toMatchObject({
      request_id: "r1",
      arrival_t: 0,
      start_t: 0,
      finish_t: 2,
      server_id: "s1",
      dropped: false,
    });
  });

  it("derives dropped requests", () => {
    const events: RunEvent[] = [
      { t: 0, event: "REQUEST_ARRIVED", request_id: "big" },
      { t: 0, event: "REQUEST_DROPPED", request_id: "big" },
    ];

    const timeline = buildTimeline(events);

    expect(timeline.requests).toHaveLength(1);
    expect(timeline.requests[0]).toMatchObject({
      request_id: "big",
      arrival_t: 0,
      start_t: null,
      finish_t: null,
      server_id: null,
      dropped: true,
    });
  });

  it("sorts servers and requests deterministically", () => {
    const events: RunEvent[] = [
      { t: 1, event: "REQUEST_ARRIVED", request_id: "r3" },
      { t: 0, event: "REQUEST_ARRIVED", request_id: "r1" },
      { t: 0, event: "REQUEST_ARRIVED", request_id: "r2" },
      { t: 0, event: "REQUEST_STARTED", request_id: "r2", server_id: "s2" },
      { t: 0, event: "REQUEST_STARTED", request_id: "r1", server_id: "s1" },
      { t: 1, event: "REQUEST_STARTED", request_id: "r3", server_id: "s1" },
      { t: 2, event: "REQUEST_FINISHED", request_id: "r1", server_id: "s1" },
      { t: 2, event: "REQUEST_FINISHED", request_id: "r2", server_id: "s2" },
      { t: 3, event: "REQUEST_FINISHED", request_id: "r3", server_id: "s1" },
    ];

    const timeline = buildTimeline(events);

    expect(timeline.servers).toEqual(["s1", "s2"]);
    expect(timeline.max_t).toBe(3);
    expect(timeline.requests.map((request) => request.request_id)).toEqual(["r1", "r2", "r3"]);
    expect(timeline.requests[2].start_t).toBe(1); // r3 waits one tick
  });
});

describe("assignQueueRows", () => {
  const request = (request_id: string, arrival_t: number, start_t: number): TimelineRequest => ({
    request_id,
    arrival_t,
    start_t,
    finish_t: start_t + 1,
    server_id: "s1",
    dropped: false,
  });

  it("puts non-overlapping waits on a single row", () => {
    const requests = [request("r1", 0, 2), request("r2", 2, 3)];
    const queue = assignQueueRows(requests);

    expect(queue.depth).toBe(1);
    expect(queue.rows.get("r1")).toBe(0);
    expect(queue.rows.get("r2")).toBe(0);
  });

  it("spreads overlapping waits across rows", () => {
    const requests = [request("r1", 0, 2), request("r2", 1, 3)];
    const queue = assignQueueRows(requests);

    expect(queue.depth).toBe(2);
    expect(queue.rows.get("r1")).toBe(0);
    expect(queue.rows.get("r2")).toBe(1);
  });

  it("ignores requests that did not wait", () => {
    const requests = [request("r1", 0, 0), request("r2", 1, 2)];
    const queue = assignQueueRows(requests);

    expect(queue.depth).toBe(1);
    expect(queue.rows.has("r1")).toBe(false);
    expect(queue.rows.get("r2")).toBe(0);
  });
});

describe("assignServerRows", () => {
  const exec = (
    request_id: string,
    server_id: string,
    start_t: number,
    finish_t: number,
  ): TimelineRequest => ({
    request_id,
    arrival_t: start_t,
    start_t,
    finish_t,
    server_id,
    dropped: false,
  });

  it("stacks concurrent requests on the same server into separate rows", () => {
    const rows = assignServerRows([exec("r1", "s1", 0, 3), exec("r2", "s1", 1, 2)]);

    expect(rows.rows.get("r1")).toBe(0);
    expect(rows.rows.get("r2")).toBe(1);
    expect(rows.depthByServer.get("s1")).toBe(2);
  });

  it("reuses a row for non-overlapping requests", () => {
    const rows = assignServerRows([exec("r1", "s1", 0, 2), exec("r2", "s1", 2, 4)]);

    expect(rows.rows.get("r1")).toBe(0);
    expect(rows.rows.get("r2")).toBe(0);
    expect(rows.depthByServer.get("s1")).toBe(1);
  });

  it("tracks depth independently per server", () => {
    const rows = assignServerRows([
      exec("r1", "s1", 0, 3),
      exec("r2", "s1", 1, 2),
      exec("r3", "s2", 0, 2),
    ]);

    expect(rows.depthByServer.get("s1")).toBe(2);
    expect(rows.depthByServer.get("s2")).toBe(1);
    expect(rows.rows.get("r3")).toBe(0);
  });
});

describe("buildResourceUsage", () => {
  const servers: Server[] = [
    { id: "s1", cpu_units_per_tick: 10, mem_mb: 200, rate_limit_per_sec: 2 },
    { id: "s2", cpu_units_per_tick: 5, mem_mb: 100, rate_limit_per_sec: 1 },
  ];
  const specs = new Map<string, RequestSpec>([
    ["r1", { request_id: "r1", t: 0, work_units: 20, mem_mb: 150 }],
    ["r2", { request_id: "r2", t: 0, work_units: 10, mem_mb: 80 }],
  ]);

  const buildTimelineFor = (requests: TimelineRequest[]) => ({
    requests,
    servers: ["s1", "s2"],
    max_t: 3,
  });

  it("reports a busy server with its running request's memory", () => {
    const timeline = buildTimelineFor([
      { request_id: "r1", arrival_t: 0, start_t: 0, finish_t: 2, server_id: "s1", dropped: false },
    ]);

    const usage = buildResourceUsage(timeline, specs, servers, 1);

    expect(usage).toHaveLength(2);
    expect(usage[0]).toMatchObject({
      server_id: "s1",
      running_request_ids: ["r1"],
      mem_used_mb: 150,
    });
    expect(usage[1]).toMatchObject({ server_id: "s2", running_request_ids: [], mem_used_mb: 0 });
  });

  it("sums memory across concurrent requests on the same server", () => {
    const timeline = buildTimelineFor([
      { request_id: "r1", arrival_t: 0, start_t: 0, finish_t: 3, server_id: "s1", dropped: false },
      { request_id: "r2", arrival_t: 0, start_t: 1, finish_t: 3, server_id: "s1", dropped: false },
    ]);

    const usage = buildResourceUsage(timeline, specs, servers, 2);

    expect(usage[0]).toMatchObject({
      server_id: "s1",
      running_request_ids: ["r1", "r2"],
      mem_used_mb: 150 + 80,
    });
  });

  it("shows idle servers before any request starts", () => {
    const timeline = buildTimelineFor([
      { request_id: "r1", arrival_t: 0, start_t: 2, finish_t: 3, server_id: "s1", dropped: false },
    ]);

    const usage = buildResourceUsage(timeline, specs, servers, 1);

    expect(usage[0]).toMatchObject({ running_request_ids: [], mem_used_mb: 0 });
    expect(usage[1]).toMatchObject({ running_request_ids: [] });
  });
});
