# Step 5 — Dashboard

**Goal:** Server table with add/edit/delete forms, a run button, and a basic trace/metrics view.

**Depends on:** Step 4 (API).

**Outcome:** All mandatory dashboard operations work through the browser; optional visualization is included at a basic level.

## Design

- `frontend/src/types.ts` mirrors the step 2/4 API models (`Server`, `ServersResponse`, `RequestSpec`, `RunSummary`, `RunEvent`, `LatestRun`).
- `frontend/src/api.ts` is a thin typed `fetch` wrapper with base `/api`, JSON parsing, and an `ApiError` carrying status + backend `detail`.
- Components (React component library — see `05.1-react-ui-library-options.md`):
  - `ServerTable.tsx` — lists id, CPU, memory, rate limit; Edit/Delete buttons per row; empty and loading states.
  - `ServerForm.tsx` — used for both add and edit; validates non-empty id and integer fields client-side, then calls `POST`/`PUT`; on success refreshes the table.
  - `RunPanel.tsx` — "Run simulation" button, disabled while running; shows API errors; displays the summary from `GET /api/runs/latest` (total/started/finished/dropped; wait percentiles follow the validator in step 6).
  - `TraceView.tsx` — paginated event table (`GET /runs/latest/events`), with simple filters by event type, request id, and server id applied to the current page.
  - `RequestsView.tsx` — optional read-only list from `GET /api/requests` to make queue behavior understandable.
- `App.tsx` owns server list, latest run, loading/error state, and refresh callbacks; layout is a simple header + sections. Fetch `/servers` and `/runs/latest` on mount (treat 404 latest run as "no run yet", not an error).
- All requests go through nginx `/api` proxy; no API host configuration in the UI.

## Implementation tasks

1. Add `types.ts`, `api.ts`, and a minimal `styles.css`.
2. Implement `ServerTable` + `ServerForm` with optimistic-free refresh: after each mutation, call `GET /servers` again.
3. Implement `RunPanel` and `TraceView`; refresh both after a successful run.
4. Handle API failures with a single banner component and per-form error text; never leave the UI in an ambiguous state.
5. Verify inside the container: `npm run build` in the frontend image, then exercise add → edit → delete → run → view trace in a browser against `http://localhost:3000`.

## Acceptance criteria

- Every server can be viewed, added, edited, and deleted from the UI; changes persist after a browser refresh.
- Changes made in the UI affect the next simulation run (verified by re-running and checking the trace).
- The Run button triggers `POST /api/runs` and displays summary metrics plus trace rows.
- No console errors; `docker compose up --build` still succeeds with the full frontend.

## Risks / follow-ups

- **API shape drift:** keep `types.ts` in sync with backend models; if a field changes, update both in the same change.
- **Stale latest run:** always refetch after a run; the backend does not push updates.
- **Deleting all servers:** backend should allow an empty list to be saved, but `POST /api/runs` must return a clear 422 ("no servers configured") — verify this path in step 6 tests.
- Filters are client-side on the current paginated page only; documented as a basic view, not analytics.
