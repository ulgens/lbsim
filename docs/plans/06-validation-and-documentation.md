# Step 6 — Validation & Documentation

**Goal:** Verify traces with `validate_run.py`, add determinism/constraint tests, and write Docker-only docs with design decisions, assumptions, and AI usage notes.

**Depends on:** Steps 1–5 (working end-to-end system).

**Outcome:** Evaluator can run, validate, and understand the project with Docker alone; AI usage is documented with prompts and verification steps.

## Validation strategy

- Treat `../../validate_run.py` as the **unchanged single source of truth** (no schema changes were made). It is mounted read-only at `/app/docs:ro` in the backend container.
- Backend adapter `backend/app/validation.py` imports that module (via `importlib.util` from the configured docs path) and exposes `validate_trace(servers, requests, events) -> (ok, issues, summary)`. Both the CLI and any API validation endpoint use this one implementation.
- Manual CLI check from the host:
  `docker compose exec backend python /app/docs/validate_run.py --servers /app/data/servers.json --requests /app/data/requests.csv --run /app/data/run.jsonl`
  Expected exit code `0` and `RESULT: VALID ✅`.
- Optional UI/API addition: `GET /api/runs/latest/validate` returns `ok`, issues, and the validator summary, reusing the adapter.

## Tests (`backend/app/tests/`, pytest)

- `test_engine_determinism.py` — two in-process runs byte-identical; subprocess runs with different `PYTHONHASHSEED` byte-identical; shuffled server order in input does not change decisions.
- `test_engine_constraints.py` — rate limit never exceeded; memory-infeasible request dropped; no overlapping intervals per server; finish time follows the even-CPU-split model (remaining work reaches zero); FIFO order by `(arrival_t, request_id)`; tie-break picks fewest-running-then-id; `max_ticks` guard.
- `test_loaders_store.py` — CSV/JSON validation, duplicate ids, atomic CRUD, cache invalidation.
- `test_api.py` (TestClient with temp `DATA_DIR`) — CRUD status codes, no partial writes on bad input, run → latest → paginated events, repeated run overwrites the same file.
- `test_validator_integration.py` — generated sample trace passes `validate_run.py`; a deliberately corrupted copy fails.
- Run tests only via Docker: `docker compose exec backend pytest -q`.

## Documentation

**`README.md`** sections:

1. Overview + architecture sketch (React → nginx `/api` proxy → FastAPI → file store → engine → `run.jsonl`).
2. **How to run (Docker only):** `docker compose up --build`, open `http://localhost:3000`, click Run (or `curl -X POST http://localhost:3000/api/runs`); where inputs/trace live (`data/`); how to reset data; how to run tests and the validator with `docker compose exec`.
3. API quick reference (table from step 4) and sample curl commands.
4. Design decisions: FCFS queue with least-loaded server selection, deterministic tie-breaks, per-tick phase order, drop policy, rate limiting as starts/tick, atomic writes, Redis datastore.
5. **Assumptions & trade-offs:** tick = 1 second; concurrent requests per server with even CPU split (per the assignment's execution model); integer-division CPU split (`cpu_units_per_tick // running_count`); unbounded queue until `max_ticks`; memory reserved for full duration; rate limit 0 rejected.
6. Extension points: interchangeable policies, request upload endpoint, run history/versioning, metrics dashboard.
7. AI usage: short summary linking `docs/AI Notes.md`.

**`docs/AI Notes.md`** — append, factually: tools used (OpenCode with Docker SBX), the prompts used for PDF→Markdown extraction, summary, short plan, per-step plans, implementation, and verification; the verification steps performed (validator exit code, determinism reruns, pytest results, manual UI check); and any corrections made after review.

## Implementation tasks

1. Add `validation.py` adapter and (optionally) the validate endpoint.
2. Add all test files; run them inside the backend container.
3. Generate and commit the final `data/run.jsonl` example; confirm it passes the validator.
4. Write `README.md` and update `docs/AI Notes.md`.
5. Final acceptance pass: clean `docker compose down -v && docker compose up --build`, UI add/edit/delete, run, validate, tests.

## Acceptance criteria

- Validator exits 0 for `data/run.jsonl` with the seeded inputs; all pytest tests pass in-container.
- README contains no commands requiring local Python/Node installation.
- Design docs cover scheduling, rate limiting, architecture, assumptions/trade-offs, and AI usage with prompts + verification.
- Re-running the same simulation overwrites `run.jsonl` with identical bytes.

## Risks / follow-ups

- **CPU-split rounding:** `cpu_units_per_tick // running_count` drops the remainder each tick; documented as an assumption. Revisit if the validator requires exact fractional accounting.
- **Committed generated file:** `data/run.jsonl` is both an example and a runtime artifact; re-generate it after any engine change.
- Keep documentation in sync if endpoints or defaults change in earlier steps.
