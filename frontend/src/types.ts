export interface Server {
  id: string;
  cpu_units_per_tick: number;
  mem_mb: number;
  rate_limit_per_sec: number;
}

export interface RequestSpec {
  request_id: string;
  t: number;
  work_units: number;
  mem_mb: number;
}

export interface RunSummary {
  total_requests: number;
  started: number;
  finished: number;
  dropped: number;
}

export type EventType =
  | "REQUEST_ARRIVED"
  | "REQUEST_STARTED"
  | "REQUEST_FINISHED"
  | "REQUEST_DROPPED";

export interface RunEvent {
  t: number;
  event: EventType;
  request_id: string;
  server_id?: string | null;
}

export interface RunMeta {
  generated_at: string;
  fingerprint: string;
  event_count: number;
  summary: RunSummary;
}

export interface RunResult {
  summary: RunSummary;
  event_count: number;
}

export interface EventsPage {
  items: RunEvent[];
  total: number;
}

export interface Config {
  tick_seconds: number;
  max_ticks: number;
  strategy: string;
}
