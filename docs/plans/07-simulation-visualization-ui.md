# Bonus — Simulation Visualization UI

**Goal:** A visual, Gantt-style timeline of the latest run, showing requests arriving, waiting, and running on each server over time.

**Depends on:** Step 4 (API) + Step 5 (dashboard).

**Outcome:** After a run, the dashboard renders a timeline where each request is a bar on its server's lane, with its wait (arrival → start) and execution (start → finish) visible at a glance.

## Design

### Data

- Reuse `GET /api/runs/latest/events?limit=&offset=`. The frontend already fetches the trace; fetch the full trace (the endpoint caps `limit` at 1000, ample for the sample) and derive per-request intervals **client-side** — no backend change required.
- Derive from the events, for each request: `arrival_t`, `start_t`, `finish_t`, `server_id` (or `dropped`).

### Component: `TimelineView.tsx`

- Rendered below the `TraceView` table (a visual complement to the tabular trace, not a replacement).
- A **custom SVG Gantt chart** (no new charting dependency):
  - **X axis** — simulation ticks (0 … max finish tick).
  - **Y axis** — one lane per server (sorted by id), plus a `dropped` lane at the bottom for requests that never start.
  - **Execution bars** — each started request is a `<rect>` spanning `[start_t, finish_t)` on its server's lane.
  - **Wait indicator** — a thin, muted segment from `arrival_t` to `start_t` immediately before the execution bar, showing queue time.
  - **Dropped markers** — a small marker at the arrival tick in the dropped lane.
- **Tooltip** on hover: request id, work units, memory, wait ticks, and server.
- Colors come from `useMantineTheme` so light/dark mode work automatically.

### Optional additions

- A queue-length-over-time line/area chart as a second panel (via `@mantine/charts`).
- A color legend mapping servers to colors.

## Implementation tasks

1. Add a `buildTimeline(events) -> TimelineData` helper (`types.ts` + a `timeline.ts` module) that derives arrivals, waits, executions, and drops from the trace.
2. Implement `TimelineView.tsx` (SVG Gantt + hover tooltip) and wire it into `App.tsx` below `TraceView`.
3. Add a `timeline.test.ts` unit test (derivation from a known trace: arrivals, waits, drops, finish ticks).
4. (Optional) Add `@mantine/charts` for the queue-length panel.

## Acceptance criteria

- After running the simulation, the timeline shows one lane per server, with each request as a bar from its start to finish tick and a visible wait segment from arrival to start.
- Dropped requests are visible in a dedicated lane.
- Hovering a bar shows its request id, wait ticks, and execution duration.
- The timeline renders in both light and dark modes and matches the generated (concurrent) trace.

## Risks / follow-ups

- **Trace size:** the sample is tiny, but a large trace could make the SVG heavy; add horizontal scrolling/zoom or cap the rendered ticks.
- **Overlapping bars:** with concurrent execution several requests can run on the same server at once, so bars in a lane may overlap; stack bars per server lane (or render sub-lanes) so concurrent requests stay visible.
- **Dependency choice:** custom SVG avoids a new charting dependency; adopt `@mantine/charts` only if the line/area charts are wanted.
