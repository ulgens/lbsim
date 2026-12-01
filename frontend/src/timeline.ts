import type { RequestSpec, RunEvent, Server, TimelineData, TimelineRequest } from "./types";

export interface ResourceUsage {
  server_id: string;
  cpu_units_per_tick: number;
  mem_total_mb: number;
  rate_limit_per_sec: number;
  busy: boolean;
  running_request_id: string | null;
  mem_used_mb: number;
  starts_this_tick: number;
}

export interface QueueAssignment {
  rows: Map<string, number>;
  depth: number;
}

/**
 * Assign each waiting request to a row in the shared (global) queue lane so no
 * two waiting intervals overlap on the same row. Rows are filled greedily
 * (first-fit) in arrival order; `depth` is the number of rows needed.
 */
export function assignQueueRows(requests: TimelineRequest[]): QueueAssignment {
  const waiting = requests
    .filter((request) => request.start_t !== null && request.start_t > request.arrival_t)
    .sort((a, b) => a.arrival_t - b.arrival_t || a.request_id.localeCompare(b.request_id));

  const rows = new Map<string, number>();
  const rowEnds: number[] = [];
  for (const request of waiting) {
    const row = rowEnds.findIndex((end) => end <= request.arrival_t);
    if (row === -1) {
      rows.set(request.request_id, rowEnds.length);
      rowEnds.push(request.start_t!);
    } else {
      rows.set(request.request_id, row);
      rowEnds[row] = request.start_t!;
    }
  }
  return { rows, depth: rowEnds.length };
}

/**
 * Derive a Gantt-style timeline from the raw run events: for each request, its
 * arrival tick, start/finish ticks (when it ran), the server it ran on, and
 * whether it was dropped.
 */
export function buildTimeline(events: RunEvent[]): TimelineData {
  const requests = new Map<string, TimelineRequest>();

  for (const event of events) {
    let request = requests.get(event.request_id);
    if (!request) {
      request = {
        request_id: event.request_id,
        arrival_t: -1,
        start_t: null,
        finish_t: null,
        server_id: null,
        dropped: false,
      };
      requests.set(event.request_id, request);
    }

    switch (event.event) {
      case "REQUEST_ARRIVED":
        request.arrival_t = event.t;
        break;
      case "REQUEST_STARTED":
        request.start_t = event.t;
        request.server_id = event.server_id ?? null;
        break;
      case "REQUEST_FINISHED":
        request.finish_t = event.t;
        break;
      case "REQUEST_DROPPED":
        request.dropped = true;
        break;
    }
  }

  const sorted = [...requests.values()].sort(
    (a, b) => a.arrival_t - b.arrival_t || a.request_id.localeCompare(b.request_id),
  );

  const servers = [
    ...new Set(
      sorted
        .map((request) => request.server_id)
        .filter((server_id): server_id is string => server_id !== null),
    ),
  ].sort();

  const max_t = sorted.reduce(
    (max, request) => Math.max(max, request.arrival_t, request.finish_t ?? 0),
    0,
  );

  return { requests: sorted, servers, max_t };
}

/**
 * Compute per-server resource usage at a single tick: whether the server is
 * busy (running a request), how much memory the running request consumes, and
 * how many requests started on it this tick (rate-limit consumption).
 */
export function buildResourceUsage(
  timeline: TimelineData,
  specs: Map<string, RequestSpec>,
  servers: Server[],
  tick: number,
): ResourceUsage[] {
  const running = new Map<string, string>();
  const memUsed = new Map<string, number>();
  const starts = new Map<string, number>();

  for (const request of timeline.requests) {
    if (request.server_id === null || request.start_t === null || request.finish_t === null) {
      continue;
    }
    if (request.start_t <= tick && tick < request.finish_t) {
      running.set(request.server_id, request.request_id);
      memUsed.set(request.server_id, specs.get(request.request_id)?.mem_mb ?? 0);
    }
    if (request.start_t === tick) {
      starts.set(request.server_id, (starts.get(request.server_id) ?? 0) + 1);
    }
  }

  return servers.map((server) => {
    const runningRequestId = running.get(server.id) ?? null;
    return {
      server_id: server.id,
      cpu_units_per_tick: server.cpu_units_per_tick,
      mem_total_mb: server.mem_mb,
      rate_limit_per_sec: server.rate_limit_per_sec,
      busy: runningRequestId !== null,
      running_request_id: runningRequestId,
      mem_used_mb: runningRequestId !== null ? (memUsed.get(server.id) ?? 0) : 0,
      starts_this_tick: starts.get(server.id) ?? 0,
    };
  });
}
