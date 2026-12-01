<p align="center">
  <img src="docs/images/juggler-universe.png" alt="The juggler is the Universe, by J.J. Grandville (1844)" width="360" />
  <br />
  <sub>Hero image: J.J. Grandville, <em>The juggler is the Universe</em>, from <em>Un autre monde</em> (1844) — public domain</sub>
</p>

# LBSim — Load Balancer Simulation

A **deterministic load-balancer simulator** that distributes incoming requests across a heterogeneous cluster of servers while respecting **CPU capacity**, **memory limits**, and **rate limits**. It ships a FastAPI backend, a Redis-backed server store, a deterministic simulation engine, and a React dashboard for managing servers and inspecting run traces.

## Overview

- **Simulation engine** — tick-based (1 tick = 1 second), assigns requests to servers, and emits a lifecycle trace (`REQUEST_ARRIVED`, `REQUEST_STARTED`, `REQUEST_FINISHED`, `REQUEST_DROPPED`).
- **Deterministic** — identical `servers.json` + `requests.csv` + configuration always produce a byte-identical `run.jsonl`; tie-breaking is explicit and documented.
- **Dashboard** — view, add, edit, and delete servers; trigger runs; inspect the summary, timeline, and paginated event trace. Dark and light modes.
- **History** — every run is kept, and the History page lists them with each run's own timeline and event trace. The History page lives at `/history`, and each run has its own shareable URL at `/history/<id>`.
- **Fully Dockerized** — everything runs with a single `docker compose up`.

## Quick start (Docker only)

Copy .env.example to .env and edit it if necessary.

```bash
docker compose up --build
```

Then open:

- **Dashboard:** http://localhost:3000
- **Backend API:** http://localhost:8000/api/health

No local Python, Node, or database setup is required. To stop:

```bash
docker compose down
```

## Architecture

Three services, wired with health checks and dependency ordering:

| Service    | Tech                                           | Purpose                                  |
|------------|------------------------------------------------|------------------------------------------|
| `frontend` | React + TypeScript + Mantine (Vite dev server) | Dashboard; proxies `/api` to the backend |
| `backend`  | FastAPI + Redis (`redis.asyncio`)              | APIs, server store, simulation engine    |
| `redis`    | Redis 8 (AOF persistence)                      | Durable datastore for the server list    |

The dashboard talks to the backend over HTTP (`/api`); the backend reads servers from Redis and requests/config from the shared `data/` directory.

## API reference

All endpoints are under `/api`:

| Method   | Path                                 | Purpose                                                       |
|----------|--------------------------------------|---------------------------------------------------------------|
| `GET`    | `/health`                            | Liveness probe                                                |
| `GET`    | `/config`                            | Tick/strategy info                                            |
| `GET`    | `/servers`                           | List servers                                                  |
| `POST`   | `/servers`                           | Create a server (`201` / `409` / `422`)                       |
| `PUT`    | `/servers/{id}`                      | Replace a server (`200` / `404` / `422`)                      |
| `DELETE` | `/servers/{id}`                      | Delete a server (`204` / `404`)                               |
| `GET`    | `/requests`                          | Parsed, sorted requests (read-only)                           |
| `POST`   | `/runs`                              | Run the simulation, overwrite `run.jsonl`, and persist history |
| `GET`    | `/runs/latest`                       | Latest run summary, event count, timestamp, input fingerprint |
| `GET`    | `/runs/latest/events?limit=&offset=` | Paginated trace rows                                          |
| `GET`    | `/runs/latest/download`              | Raw `run.jsonl` as an attachment                              |
| `GET`    | `/runs`                              | List all persisted runs, newest first                         |
| `GET`    | `/runs/{id}`                         | A single persisted run's metadata                             |
| `GET`    | `/runs/{id}/events?limit=&offset=`   | Paginated trace rows for a persisted run                      |
| `GET`    | `/runs/{id}/download`                | A persisted run's raw trace as an attachment                  |
| `GET`    | `/runs/{id}/servers`                 | Server snapshot used for a persisted run                      |
| `GET`    | `/runs/{id}/requests`                | Request snapshot used for a persisted run                     |

## Design decisions

- **Scheduling** — first-come-first-served (`fcfs`): each request is placed on the **smallest-id** eligible server. When several servers are equally eligible (a tie), the smallest `id` wins — a stable, documented tie-break.
- **Execution model** — a server may run **multiple requests concurrently**, bounded by a **concurrency limit of `min(cpu_units_per_tick, rate_limit_per_sec)`** so the even CPU split always gives every running request at least one unit and the rate limit caps simultaneous load. Each tick it splits its `cpu_units_per_tick` evenly across its running requests (integer even split, remainder to the earliest-started), and a request finishes when its remaining work reaches zero.
- **Rate limiting** — enforced as *at most* `rate_limit_per_sec` `REQUEST_STARTED` events per server per tick.
- **Memory** — reserved for a request's full duration; a request never starts unless the sum of running requests' memory plus its own fits within the server's `mem_mb`.
- **Determinism** — sorted iteration at every decision point, integer arithmetic only, and no timestamps/randomness in `run.jsonl`. Re-running overwrites the trace atomically and identically.
- **Persistence** — servers live in Redis with AOF on a named volume, so edits survive restarts; on startup missing servers are seeded idempotently from `data/servers.json`.
- **Run history** — every run is also written to `data/runs/<uuid7-id>/` (trace + metadata + input snapshot), so past runs survive restarts and are listed on the dashboard's History page with their own timeline, resource view, and trace; the top-level `run.jsonl`/`run_meta.json` still hold only the latest run.

## Assumptions & trade-offs

- **Tick = 1 second** (per the assignment).
- **Concurrent execution (`fcfs`)** — a server may run several requests at once, splitting its CPU evenly (§4 "Execution Model"). The provided `validate_run.py` originally enforced an exclusive model (`finish = start + ceil(work/cpu)`, no overlap), so it has been updated to replay the concurrent even-split model instead; see [`docs/plans/03.1-samples-vs-instructions.md`](docs/plans/03.1-samples-vs-instructions.md).
- **Unbounded queue** — requests that cannot start immediately are queued (only memory-infeasible requests are dropped), bounded by `MAX_TICKS`.
- **No request runs on multiple servers simultaneously** — a request is assigned to exactly one server.

## Running tests & validation

```bash
docker compose run --rm backend uv run pytest
```

The generated trace is validated with the provided `validate_run.py` (replay, lifecycle, resource, and rate-limit checks).

## How AI was used

This project was built with OpenCode (a Docker-sandboxed coding agent). Prompts, per-step plans, and verification steps are recorded in [`docs/AI Prompts.md`](docs/AI%20Prompts.md); step-by-step design documents live in [`docs/plans/`](docs/plans/).

## Project structure

```
.
├── backend/                 # FastAPI app, engine, tests
│   └── app/
│       ├── api/             # routers (servers, runs, system)
│       ├── simulation/      # engine, trace writer
│       ├── models.py        # pydantic domain models
│       ├── redis_store.py   # Redis-backed ServerStore
│       ├── run_store.py     # disk-backed run history
│       └── loaders.py       # CSV/config loading
├── frontend/                # React + Mantine dashboard
│   └── src/
│       ├── components/      # ServerTable, ServerForm, RunPanel, TimelineChart, TraceView, RequestsView, HistoryView
│       ├── api.ts           # typed fetch wrapper
│       ├── router.ts        # History-API based URL routing
│       └── types.ts         # API types
├── data/                    # shared inputs and generated run.jsonl
├── docs/                    # instructions, plans, sample data, hero image
├── docker-compose.yml
└── README.md
```
