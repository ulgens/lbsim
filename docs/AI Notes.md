# AI Usage Notes

## Tooling

This project was built with **OpenCode** (a Docker-sandboxed coding agent) as the primary AI tool. The assignment PDF was converted to Markdown (`docs/Instructions.md`).

## How AI was used

- **PDF → Markdown** extraction of the instructions.
- **Summary** (`docs/Summary.md`) and **implementation plan** (`docs/Plan.md`).
- **Per-step plans** (`docs/plans/`), including decision records (`01.1` frontend options, `03.1` execution-model conflict, `05.1` UI library options).
- **Implementation** of each step: backend (FastAPI + Redis), the simulation engine, the React/Mantine dashboard, tests, and CI workflows.
- **Verification** at each step.

Prompts are recorded in `docs/AI Prompts.md`.

## Verification steps performed

- `uv run pytest` (backend) — 47 tests passing.
- `npm run test` (frontend, Vitest) — 11 tests passing.
- `docker compose up --build` — backend, redis, and frontend healthy.
- `docs/validate_run.py` — `RESULT: VALID ✅` for the generated trace.
- Determinism: repeated runs produce byte-identical `run.jsonl`.

## Corrections made after review

- **Execution model:** initially planned `fcfs-exclusive`, briefly switched to concurrent (even CPU split) following `Instructions.md` §4, then reverted to `fcfs-exclusive` once the provided `validate_run.py` was restored — it enforces `finish = start + ceil(work/cpu)` and forbids overlapping runs (see `03.1`).
- **Mantine v9 API:** `useComputedColorScheme` moved from `@mantine/hooks` to `@mantine/core`.
- **TypeScript 7:** required `vite-env.d.ts` for CSS side-effect imports.
