# Step 6 — Validation & Documentation

**Goal:** Verify traces with `validate_run.py`, add a validation test, and finalize Docker-only docs with design decisions, assumptions, and AI usage notes.

**Depends on:** Steps 1–5.

**Outcome:** Evaluator can run, validate, and understand the project with Docker alone; AI usage is documented.

## Validation

- `docs/validate_run.py` (provided) replays a `run.jsonl` trace and checks lifecycle correctness, resource constraints (memory + CPU), and per-tick rate limits; it prints a summary (including wait percentiles) and `RESULT: VALID ✅` / `RESULT: INVALID ❌` (exit 0 / 2).
- CLI: `python docs/validate_run.py --servers data/servers.json --requests data/requests.csv --run data/run.jsonl`.
- `backend/tests/test_validator_integration.py` runs the validator against a generated trace (passes) and a deliberately corrupted one (fails).
- The validator enforces the **exclusive** execution model (see `03.1`): `finish = start + ceil(work/cpu)`, no overlapping runs.

## Tests

All run via `uv run pytest` in `backend/` (47 tests), plus `npm run test` in `frontend/` (11 Vitest tests):

- `test_health.py`, `test_servers.py`, `test_seed.py` — health, Redis-backed server CRUD, startup seeding.
- `test_models.py`, `test_loaders.py`, `test_system.py` — models, CSV/config loading, `/config` + `/requests`.
- `test_engine_determinism.py`, `test_engine_constraints.py` — determinism + exclusive constraint/finish-time checks.
- `test_runs.py` — run/summary/events/download endpoints.
- `test_validator_integration.py` — trace validator (pass + fail cases).

## Documentation

- **`README.md`** — hero image, overview, Docker-only quick start, architecture, API reference, design decisions, assumptions & trade-offs, testing/validation, AI usage, project structure.
- **`docs/AI Notes.md`** — tools, prompts (links `docs/AI Prompts.md`), verification steps, corrections.
- **`docs/plans/`** — per-step plans + decision records (`01`, `01.1`, `02`, `03`, `03.1`, `04`, `05`, `05.1`, `06`).

## Acceptance criteria

- Validator reports `RESULT: VALID ✅` for `data/run.jsonl`; backend + frontend tests pass.
- README contains no local Python/Node setup.
- Design docs cover scheduling, rate limiting, architecture, assumptions/trade-offs, and AI usage.
- Re-running the same simulation overwrites `run.jsonl` with identical bytes.

## Risks / follow-ups

- **Concurrency (bonus):** the exclusive policy serializes requests per server; a concurrent, even-CPU-split policy is a documented extension point but would require revisiting the finish-time model and the validator.
- **Committed generated file:** `data/run.jsonl` is both an example and a runtime artifact; re-generate it after any engine change.
- **Validator strictness:** the validator requires `tick_seconds == 1` and forbids overlapping runs; keep these documented.
- Keep documentation in sync if endpoints or defaults change.
