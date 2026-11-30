# Step 2 — Domain Model & Configuration

**Goal:** Define typed models for servers, requests, config, and events; load `servers.json` / `requests.csv` from a configurable, API-managed store.

**Depends on:** Step 1 (layout, containers, `data/` mount).

**Outcome:** All later code uses validated types; dashboard edits to servers persist to the same file the engine reads.

## Design

### Models (`backend/app/models.py`, Pydantic v2)

| Model         | Fields                                                                                           | Validation                                                                                                           |
|---------------|--------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------|
| `Server`      | `id: str`, `cpu_units_per_tick: int`, `mem_mb: int`, `rate_limit_per_sec: int`                   | non-empty id, positive CPU/mem, rate limit >= 1 (a 0 limit would make queued requests unstartable); `extra="forbid"` |
| `ServersFile` | `tick_seconds: int`, `servers: list[Server]`                                                     | `tick_seconds == 1` for validator compatibility; unique server ids                                                   |
| `RequestSpec` | `request_id: str`, `t: int`, `work_units: int`, `mem_mb: int`                                    | non-empty id, `t >= 0`, positive work/mem; aliases match CSV column names                                            |
| `SimConfig`   | `tick_seconds: int = 1`, `max_ticks: int`, `strategy: Literal["fcfs-exclusive"]`                 | immutable/frozen; engine input only                                                                                  |
| `RunEvent`    | `t: int`, `event: Literal[...]`, `request_id: str`, `server_id: str \| None`                     | field order fixed as `t, event, request_id, server_id` for readable, stable JSONL                                    |
| `RunSummary`  | mirrors validator summary (`total_requests`, `started`, `finished`, `dropped`, wait percentiles) | reused from `validate_run.py` in step 6                                                                              |

The provided schemas are kept **unchanged** — no validator update is required. `RequestSpec` uses a CSV alias so `t,request_id,work_units,mem_mb` maps cleanly to typed fields.

### Configuration (`backend/app/config.py`)

`Settings` dataclass/Pydantic model built from the env vars listed in Step 1. It exposes resolved `Path`s (`servers_path`, `requests_path`, `run_path`, `run_meta_path`) and simulation constants. Settings are created once at startup and stored on `app.state.settings` so tests can override them with a temporary `data/` directory.

### Storage (`backend/app/storage.py`)

- `ServerStore` owns `data/servers.json`: `load() -> ServersFile`, `list()`, `get(id)`, `create(payload)`, `update(id, payload)`, `delete(id)`.
- All reads and read-modify-write cycles are guarded by a `threading.RLock`; writes use temp file in the same directory + `fsync` + `os.replace` so a crash cannot leave a half-written file.
- `tick_seconds` is preserved on every write; JSON is written with `indent=2`, stable field order, and a trailing newline.
- Domain errors: `NotFoundError` (404), `ConflictError` for duplicate ids (409), `InputError` for bad values (422/400). Routers translate them in step 4.

### Input loading (`backend/app/loaders.py`)

- `load_requests(path) -> list[RequestSpec]` using `csv.DictReader`; require the four columns, reject duplicate `request_id`s, and sort deterministically by `(t, request_id)`.
- `load_servers()` delegates to `ServerStore.load()`; `load_config(settings)` produces `SimConfig`.
- Small cache keyed by `(path, mtime_ns, size)` with `invalidate()` after any mutation; the engine calls `load_*` once per run so a dashboard edit always affects the next run.
- Parse failures surface as `InputError` with the offending row/file in the message.

## Implementation tasks

1. Add `models.py`, `config.py`, `storage.py`, `loaders.py`, and an `errors.py` with the exception hierarchy.
2. Wire `Settings` into `main.py` via app lifespan/startup; add temporary smoke endpoints `GET /api/config`, `GET /api/servers`, `GET /api/requests` (fleshed out in step 4).
3. Add unit tests for model validation, duplicate detection, CSV parsing, and atomic CRUD round-trips.
4. Confirm the seeded `data/servers.json` and `data/requests.csv` load without errors inside the container.

## Acceptance criteria

- `GET /api/servers` returns the two seeded servers; `GET /api/requests` returns `r1..r4` sorted by `(t, request_id)`.
- Creating/updating/deleting a server rewrites `data/servers.json` and a subsequent read reflects the change; invalid payloads never modify the file.
- All required env vars have working defaults; pointing `DATA_DIR` at a temp directory makes the app use that directory.
- No schema change to `servers.json` / `requests.csv`, so `../../validate_run.py` stays valid.

## Risks / follow-ups

- **API-managed requests:** step 2 implements read-only CSV loading. If the interview requires editing requests from the UI, add `GET/PUT /api/requests` using the same atomic-write helper — out of scope for the current plan.
- **Rate limit 0:** rejected at load time to guarantee progress; document as an explicit assumption.
- Pydantic aliases must not leak into `model_dump()` used for JSONL output; use `by_alias=False` where needed.
