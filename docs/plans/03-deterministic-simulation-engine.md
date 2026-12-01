# Step 3 — Deterministic Simulation Engine

**Goal:** Tick-based scheduler with a documented deterministic ordering, resource/rate enforcement, and lifecycle events written to `run.jsonl`.

**Depends on:** Step 2 (typed inputs, config, store).

**Outcome:** Same `servers.json` + `requests.csv` + config always produce byte-identical `run.jsonl` that passes `../../validate_run.py`.

## Scheduling policy: `fcfs-exclusive`

Requests are served first-come-first-served, running **at most one request per server at a time**. A running request receives the full `cpu_units_per_tick`, so its duration is `ceil(work_units / cpu_units_per_tick)` ticks — matching the assignment's data description ("it occupies it for `work_units/cpu_units_per_tick` ticks"), the reference trace, and the provided validator (which checks `finish = start + ceil(work/cpu)` and forbids overlapping runs).

The assignment *permits* concurrent requests per server (even CPU split) but does not *require* it ("may execute multiple requests concurrently"). The exclusive policy is a compliant subset — one running request trivially satisfies the memory, CPU, and no-overlap constraints — and it matches the reference trace and the validator. Concurrency remains a documented extension point (bonus), not the default policy.

## Per-tick algorithm

For `t = 0, 1, 2, ...` until no pending arrivals, an empty queue, and no running requests:

1. **Arrivals** — requests with `t == current` (heap keyed by `(t, request_id)`) enter the queue; emit `REQUEST_ARRIVED` in `(t, request_id)` order.
2. **Drops** — a newly-arrived request that can never be scheduled (its `mem_mb` exceeds every server's `mem_mb`) is emitted as `REQUEST_DROPPED` and not queued.
3. **Completions** — for each server in ascending `id` order whose running request's `finish_t == current`, emit `REQUEST_FINISHED` and free the server.
4. **Scheduling** — scan the queue in `(arrival_t, request_id)` order. A request starts on a free server when `request.mem_mb ≤ server.mem_mb` and the server has started fewer than `rate_limit_per_sec` requests this tick. Among eligible servers, choose the smallest `id`. Emit `REQUEST_STARTED`, record `finish_t = current + ceil_div(work_units, cpu_units_per_tick)`, and increment the server's start count for this tick.
5. Advance to `t + 1`; stop at `max_ticks` with an `InputError` if work remains.

**Event ordering within a tick:** `REQUEST_ARRIVED → REQUEST_DROPPED → REQUEST_FINISHED → REQUEST_STARTED`, with a stable order within each type. This is a documented deterministic ordering (the assignment only requires a documented tie-breaking strategy).

## Determinism rules

- Never iterate over unordered sets/dicts; sort explicitly by `id` at every decision point.
- Integer arithmetic only (`ceil_div(a, b) = (a + b - 1) // b`); no floats, timestamps, random numbers, or wall-clock values in the trace.
- `trace.py` writes compact JSON (`separators=(",", ":")`), one object per line, fixed field order, UTF-8, LF endings, no blank lines, no trailing metadata.
- Write via temp file + `os.replace` so re-runs overwrite atomically; metadata (`generated_at`, input fingerprint) goes to `data/run_meta.json`, never into `run.jsonl`.

## Files

- `backend/app/simulation/engine.py` — `Simulator.run(servers, requests, config) -> list[RunEvent]`.
- `backend/app/simulation/trace.py` — event writing/reading helpers shared with the API.
- `backend/app/simulation/models.py` — internal `RunningRequest` state (request_id, finish_t).
- `backend/tests/test_engine_determinism.py`, `test_engine_constraints.py`.

## Implementation tasks

1. Implement the queue/state and the tick phases above with `SimConfig` passed in.
2. Implement the documented tie-breaks (arrival order, server selection, completion order).
3. Implement trace writing, including the infeasible-request drop path and the `max_ticks` guard.
4. Add tests: the seeded inputs produce the reference trace; two runs are byte-identical; identical results under different `PYTHONHASHSEED`; rate-limit, memory-fit, no-overlap, finish-time, FIFO-order, and tie-break cases; an infeasible request is dropped.

## Acceptance criteria

- Running the seeded inputs yields a trace equivalent to `../example-data/run.jsonl` (r1/r2 start at t=0, r3 waits until t=2, all finish by t=4).
- `../../validate_run.py` reports `RESULT: VALID ✅` for the generated trace.
- Re-running with unchanged inputs produces an identical file; changing server order in the input does not change decisions (sorted by id).
- Every started request has exactly one matching finish on the same server; no server exceeds its rate limit, memory, or CPU capacity.

## Risks / follow-ups

- **Concurrency (bonus):** the exclusive policy serializes requests per server. Interchangeable strategies (including a concurrent, even-CPU-split policy) are a documented extension point; enabling one requires revisiting the finish-time model and the validator.
- **Same-tick finish/start:** completions are processed before scheduling, so a just-freed server may start a queued request at the same tick — expected.
- **Long queues:** bounded by `max_ticks`; future work could add configurable queue caps with explicit drops.
