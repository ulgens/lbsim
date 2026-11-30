# Step 3 — Deterministic Simulation Engine

**Goal:** Tick-based scheduler that implements the assignment's execution model (concurrent requests with even CPU split), a documented deterministic ordering, resource/rate enforcement, and lifecycle events written to `run.jsonl`.

**Depends on:** Step 2 (typed inputs, config, store).

**Outcome:** Same `servers.json` + `requests.csv` + config always produce byte-identical `run.jsonl` that passes `../../validate_run.py`.

## Execution model (follows the assignment)

The engine implements the assignment's "Execution Model" section directly — no deviation:

- A server may run multiple requests concurrently, subject to: total reserved memory ≤ `mem_mb`, per-tick CPU allocation ≤ `cpu_units_per_tick`, and starts per tick ≤ `rate_limit_per_sec`.
- Memory is reserved for a request's full execution duration.
- Each tick, a server distributes `cpu_units_per_tick` evenly across its running requests; each request's remaining work is reduced by its allocated share.
- A request finishes when its remaining work reaches zero or below.

## Per-tick algorithm

For `t = 0, 1, 2, ...` until no pending arrivals, an empty queue, and no running requests:

1. **Arrivals** — requests with `t == current` (heap keyed by `(t, request_id)`) enter the queue; emit `REQUEST_ARRIVED` in `(t, request_id)` order.
2. **Completions** — for each running request (in `(server_id, request_id)` order) whose remaining work is `≤ 0`, emit `REQUEST_FINISHED` and free its reserved memory.
3. **Scheduling** — scan the queue in `(arrival_t, request_id)` order. A request starts on a server when `reserved_mem + request.mem_mb ≤ server.mem_mb` and the server has started fewer than `rate_limit_per_sec` requests this tick. Among eligible servers, choose the one with the fewest running requests, breaking ties by smallest `id`. Emit `REQUEST_STARTED`, reserve memory, and increment the server's start count for this tick.
4. **CPU allocation** — for every running request in `(server_id, request_id)` order, reduce `remaining_work` by `cpu_units_per_tick // running_count` (integer floor; the dropped remainder is a documented rounding assumption). No events are emitted here.
5. Advance to `t + 1`; stop at `max_ticks` with an `InputError` if work remains.

**Drop policy:** a request that can never be scheduled (its `mem_mb` exceeds every server's `mem_mb`) is emitted as `REQUEST_DROPPED`; otherwise it is queued indefinitely, and the `max_ticks` guard handles overload. Drops are emitted after arrivals, before completions/starts of the same tick.

**Event ordering within a tick:** `REQUEST_ARRIVED → REQUEST_DROPPED → REQUEST_FINISHED → REQUEST_STARTED`, with a stable `(request_id)` / `(server_id, request_id)` order within each type. The assignment only requires a *documented* tie-breaking strategy, not a specific order, so this ordering is chosen and documented here.

## Determinism rules

- Never iterate over unordered sets/dicts; sort explicitly by `id` at every decision point.
- Integer arithmetic only (`//` for the even CPU split); no floats, timestamps, random numbers, or wall-clock values in the trace.
- `trace.py` writes compact JSON (`separators=(",", ":")`), one object per line, fixed field order, UTF-8, LF endings, no blank lines, no trailing metadata.
- Write via temp file + `os.replace` so re-runs overwrite atomically; metadata (`generated_at`, input fingerprint) goes to `data/run_meta.json`, never into `run.jsonl`.

## Files

- `backend/app/simulation/engine.py` — `Simulator.run(servers, requests, config) -> list[RunEvent]` (tick loop, queue state, scheduling, CPU allocation).
- `backend/app/simulation/trace.py` — event writing/reading helpers shared with the API.
- `backend/app/simulation/models.py` — internal `RunningRequest` state (request_id, server_id, remaining_work, reserved memory).
- `backend/tests/test_engine_determinism.py`, `test_engine_constraints.py`.

## Implementation tasks

1. Implement the queue/state and the tick phases above with `SimConfig` passed in.
2. Implement the documented tie-breaks (arrival order, server selection, completion/CPU order).
3. Implement trace writing, including the infeasible-request drop path and the `max_ticks` guard.
4. Add tests: the seeded inputs produce a valid trace; two runs are byte-identical; identical results under different `PYTHONHASHSEED`; rate-limit, memory-fit, CPU-split, finish-time, FIFO-ordering, and tie-break cases; an infeasible request is dropped.

## Acceptance criteria

- Running the seeded inputs yields a trace equivalent to `../example-data/run.jsonl` (r1/r2 start at t=0, r3 waits until t=2, all finish by t=4).
- `../../validate_run.py` reports `RESULT: VALID ✅` for the generated trace.
- Re-running with unchanged inputs produces an identical file; changing server order in the input does not change decisions (sorted by id).
- Every started request has exactly one matching finish on the same server; no server exceeds its rate limit, memory, or CPU capacity.

## Risks / follow-ups

- **CPU-split rounding:** `cpu_units_per_tick // running_count` drops the remainder each tick; documented as an assumption. If the validator requires exact fractional accounting, revisit in step 6 once `validate_run.py` is available.
- **Same-tick finish/start:** completions are processed before scheduling, so a just-freed server may start a queued request at the same tick — expected.
- **Long queues:** bounded by `max_ticks`; future work could add configurable queue caps with explicit drops.
- **Interchangeable strategies (bonus):** out of scope for step 3; extract a strategy interface later if the bonus feature is pursued.
