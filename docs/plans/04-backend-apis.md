# Step 4 — Backend APIs

**Goal:** Server CRUD backed by Redis, a run endpoint that overwrites `run.jsonl`, and read endpoints for the dashboard.

**Depends on:** Steps 2–3 (store/loaders, engine).

**Outcome:** The frontend has a stable typed API; all mutation paths go through the backend so the engine always reads the current inputs.

## API surface (all under `/api`)

| Method   | Path                                 | Purpose                                                                  | Notable responses                                |
|----------|--------------------------------------|--------------------------------------------------------------------------|--------------------------------------------------|
| `GET`    | `/health`                            | Liveness                                                                 | `200 {"status":"ok"}`                            |
| `GET`    | `/config`                            | Tick/strategy info for UI (no host paths)                                | `200`                                            |
| `GET`    | `/servers`                           | List servers (sorted by id)                                              | `200`                                            |
| `POST`   | `/servers`                           | Create server                                                            | `201` created; `409` duplicate id; `422` invalid |
| `PUT`    | `/servers/{server_id}`               | Full replacement of one server                                           | `200`; `404` missing; `422` invalid              |
| `DELETE` | `/servers/{server_id}`               | Delete server                                                            | `204`; `404` missing                             |
| `GET`    | `/requests`                          | Parsed, sorted requests (read-only)                                      | `200`                                            |
| `POST`   | `/runs`                              | Load current inputs, run engine, overwrite `run.jsonl` + `run_meta.json` | `200 {"summary": {...}, "event_count": N}`       |
| `GET`    | `/runs/latest`                       | Last run's summary, event count, generated_at, input fingerprint         | `200`; `404` if no run yet                       |
| `GET`    | `/runs/latest/events?limit=&offset=` | Paginated trace rows for the dashboard                                   | `200 {"items":[...],"total":N}`                  |
| `GET`    | `/runs/latest/download`              | Raw `run.jsonl` as attachment                                            | `200` file response                              |

Validation is optional for step 4; step 6 may add `GET /runs/latest/validate` reusing `validate_run.py`.

## Design

- Split routers into `backend/app/api/servers.py`, `runs.py`, and `system.py`, registered by `main.py` with prefix `/api`. Keep `main.py` limited to app setup, exception handlers, and dependency wiring.
- Store `Settings`, `ServerStore`, and an `asyncio.Lock` on `app.state` at startup; dependency functions (`get_settings`, `get_store`, `get_run_lock`) provide them to routes and can be overridden in tests.
- `ServerStore` is backed by Redis: servers are JSON values in a single hash (`servers`), written through a `redis.asyncio.Redis` client. A `redis` service in `docker-compose.yml` provides it, with AOF persistence on a named volume so server data is disk-backed and survives restarts. `REDIS_URL` defaults to `redis://redis:6379/0`.
- On startup the app reads `data/servers.json` (resolved from `DATA_DIR`/`SERVERS_FILE`) and seeds any servers that are missing from Redis; existing servers are left untouched, so the seed is idempotent.
- `POST /runs` is synchronous from the caller's perspective (inputs are small). Acquire the run lock, invalidate caches, load servers + requests + config, call `Simulator.run`, write the trace atomically via `trace.write_trace`, write `run_meta.json`, then return the summary. A failed run leaves the previous `run.jsonl` intact.
- `run_meta.json` holds display-only metadata (`generated_at`, sha256 fingerprint of servers + requests + config, event count). Never put timestamps into `run.jsonl` — determinism depends on it.
- Register exception handlers mapping `NotFoundError → 404`, `ConflictError → 409`, `InputError → 422` with a consistent `{"detail": "..."}` body.
- Enable permissive CORS for local development; nginx keeps the browser on the same origin anyway.
- Pagination defaults to `limit=100`, capped at `1000`; events are read from `run.jsonl` in file order (do not re-sort — the engine's order is already deterministic).

## Implementation tasks

1. Create `api/` package and routers; move the temporary smoke endpoints from step 2 into them.
2. Implement CRUD with the typed models from step 2 and run-serialization with the lock.
3. Implement `run_meta.json` read/write and the latest-run/pagination endpoints.
4. Add integration tests: server CRUD against `fakeredis`, and run/summary/event tests against a temporary `DATA_DIR` — full CRUD cycle, invalid payloads, duplicate/404 paths, run → latest summary → paginated events, and two sequential runs overwriting the same file.
5. Document curl examples in the README (step 6).

## Acceptance criteria

- A server added through the API is stored in Redis and is used by the next `POST /api/runs`.
- `POST /api/runs` twice produces an identical `run.jsonl`; metadata may change but the trace does not.
- `/runs/latest/events` returns the trace in deterministic order and supports pagination.
- Invalid or missing inputs return documented 4xx responses without corrupting files.
- Frontend can implement all required screens using only these endpoints.

## Risks / follow-ups

- **Stale caches:** invalidate loader caches on any server mutation and before each run.
- **Concurrent runs:** the lock serializes them; if runs grow large, move to a task queue with run ids (out of scope).
- **Trace size:** full in-memory events are fine for the sample; streaming/pagination server-side can be added later.
