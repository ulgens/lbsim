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

- **Execution model:** `Instructions.md` §4 requires concurrent, even-CPU-split execution. The engine now implements it (a server may run several requests at once, finishing when remaining work ≤ 0), and `validate_run.py` was updated to replay that model instead of the original exclusive check (`finish = start + ceil(work/cpu)`, no overlap) — see `03.1`.
- **Mantine v9 API:** `useComputedColorScheme` moved from `@mantine/hooks` to `@mantine/core`.
- **TypeScript 7:** required `vite-env.d.ts` for CSS side-effect imports.
