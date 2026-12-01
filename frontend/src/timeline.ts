import type { RequestSpec, RunEvent, Server, TimelineData, TimelineRequest } from "./types";

export interface ResourceUsage {
  server_id: string;
  cpu_units_per_tick: number;
  mem_total_mb: number;
  rate_limit_per_sec: number;
  running_request_ids: string[];
  mem_used_mb: number;
}

export interface QueueAssignment {
  rows: Map<string, number>;
  depth: number;
}

export interface ServerRowAssignment {
  /** request_id -> row index within its server's lane group. */
  rows: Map<string, number>;
  /** server_id -> number of rows needed for that server (min 1). */
  depthByServer: Map<string, number>;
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
 * Assign each started request to a row within its server's lane group so that
 * concurrent (overlapping) requests on the same server are stacked vertically
 * instead of drawn on top of each other. Rows are filled greedily (first-fit)
 * in start order; `depthByServer` is the number of rows each server needs.
 */
export function assignServerRows(requests: TimelineRequest[]): ServerRowAssignment {
  const byServer = new Map<string, TimelineRequest[]>();
  for (const request of requests) {
    if (request.server_id === null || request.start_t === null || request.finish_t === null) {
      continue;
    }
    const list = byServer.get(request.server_id) ?? [];
    list.push(request);
    byServer.set(request.server_id, list);
  }

  const rows = new Map<string, number>();
  const depthByServer = new Map<string, number>();

  for (const [serverId, list] of byServer) {
    list.sort((a, b) => (a.start_t! - b.start_t!) || a.request_id.localeCompare(b.request_id));
    const rowEnds: number[] = [];
    for (const request of list) {
      const row = rowEnds.findIndex((end) => end <= request.start_t!);
      if (row === -1) {
        rows.set(request.request_id, rowEnds.length);
        rowEnds.push(request.finish_t!);
      } else {
        rows.set(request.request_id, row);
        rowEnds[row] = request.finish_t!;
      }
    }
    depthByServer.set(serverId, Math.max(1, rowEnds.length));
  }

  return { rows, depthByServer };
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
 * Compute per-server resource usage at a single tick: which requests are
 * running concurrently and how much memory they collectively reserve.
 */
export function buildResourceUsage(
  timeline: TimelineData,
  specs: Map<string, RequestSpec>,
  servers: Server[],
  tick: number,
): ResourceUsage[] {
  const running = new Map<string, string[]>();
  const memUsed = new Map<string, number>();

  for (const request of timeline.requests) {
    if (request.server_id === null || request.start_t === null || request.finish_t === null) {
      continue;
    }
    if (request.start_t <= tick && tick < request.finish_t) {
      const ids = running.get(request.server_id) ?? [];
      ids.push(request.request_id);
      running.set(request.server_id, ids);
      memUsed.set(
        request.server_id,
        (memUsed.get(request.server_id) ?? 0) + (specs.get(request.request_id)?.mem_mb ?? 0),
      );
    }
  }

  return servers.map((server) => {
    const runningIds = running.get(server.id) ?? [];
    runningIds.sort((a, b) => a.localeCompare(b));
    return {
      server_id: server.id,
      cpu_units_per_tick: server.cpu_units_per_tick,
      mem_total_mb: server.mem_mb,
      rate_limit_per_sec: server.rate_limit_per_sec,
      running_request_ids: runningIds,
      mem_used_mb: memUsed.get(server.id) ?? 0,
    };
  });
}
