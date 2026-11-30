import type {
  Config,
  EventsPage,
  RequestSpec,
  RunMeta,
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
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Unknown error";
}
