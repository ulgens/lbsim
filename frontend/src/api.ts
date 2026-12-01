import type {
  Config,
  EventsPage,
  RequestSpec,
  RunEvent,
  RunMeta,
  RunRecord,
  RunResult,
  Server,
} from "./types";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // non-JSON error body; keep statusText
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  listServers: () => request<Server[]>("/servers"),
  createServer: (server: Server) =>
    request<Server>("/servers", { method: "POST", body: JSON.stringify(server) }),
  updateServer: (id: string, server: Server) =>
    request<Server>(`/servers/${id}`, { method: "PUT", body: JSON.stringify(server) }),
  deleteServer: (id: string) => request<void>(`/servers/${id}`, { method: "DELETE" }),
  getConfig: () => request<Config>("/config"),
  listRequests: () => request<RequestSpec[]>("/requests"),
  createRun: () => request<RunResult>("/runs", { method: "POST" }),
  getLatestRun: () => request<RunMeta>("/runs/latest"),
  getEvents: (limit: number, offset: number) =>
    request<EventsPage>(`/runs/latest/events?limit=${limit}&offset=${offset}`),
  listRuns: () => request<RunRecord[]>("/runs"),
  getRun: (id: string) => request<RunRecord>(`/runs/${encodeURIComponent(id)}`),
  getRunEvents: (id: string, limit: number, offset: number) =>
    request<EventsPage>(`/runs/${encodeURIComponent(id)}/events?limit=${limit}&offset=${offset}`),
  getRunEventsAll: async (id: string): Promise<RunEvent[]> => {
    const pageSize = 1000;
    const all: RunEvent[] = [];
    let offset = 0;
    for (;;) {
      const page = await request<EventsPage>(
        `/runs/${encodeURIComponent(id)}/events?limit=${pageSize}&offset=${offset}`,
      );
      all.push(...page.items);
      if (all.length >= page.total) return all;
      offset += pageSize;
    }
  },
  getRunServers: (id: string) => request<Server[]>(`/runs/${encodeURIComponent(id)}/servers`),
  getRunRequests: (id: string) =>
    request<RequestSpec[]>(`/runs/${encodeURIComponent(id)}/requests`),
  runDownloadUrl: (id: string) => `/api/runs/${encodeURIComponent(id)}/download`,
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Unknown error";
}
