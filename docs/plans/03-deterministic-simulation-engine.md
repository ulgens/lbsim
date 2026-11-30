# Step 3 — Deterministic Simulation Engine

**Goal:** Tick-based scheduler with fixed per-tick ordering, FIFO queue, deterministic server choice, resource/rate enforcement, and lifecycle events written to `run.jsonl`.

**Depends on:** Step 2 (typed inputs, config, store).

**Outcome:** Same `servers.json` + `requests.csv` + config always produce byte-identical `run.jsonl` that passes `../../validate_run.py`.

## Key design decision: validator compatibility

The assignment *allows* concurrent requests per server with CPU split evenly, but the provided validator enforces **one execution interval per server** and `finish_t = start_t + ceil(work_units / cpu_units_per_tick)`. The default policy is therefore **`fcfs-exclusive`**: one running request per server, which receives the full `cpu_units_per_tick`. This trivially satisfies CPU, memory, and overlap constraints and matches the validator's finish-time formula. Concurrency remains an extension point (`SchedulingPolicy` protocol); enabling it would require updating `validate_run.py`, which we deliberately avoid because the evaluator may use its own copy. Document this trade-off in the README (step 6).

## Per-tick algorithm

For `t = 0, 1, 2, ...` until no pending arrivals, empty queue, and no running requests:

1. **Arrivals** — move requests with `t == current` from a heap keyed by `(t, request_id)` into the FIFO queue; emit `REQUEST_ARRIVED` in `(t, request_id)` order.
2. **Completions** — for each server in ascending `id` order, if the running request's remaining work is `<= 0`, emit `REQUEST_FINISHED` (with `server_id`) and free the server.
3. **Scheduling** — scan the queue in `(arrival_t, request_id)` order. A request is eligible for a server if the server is free, `request.mem_mb <= server.mem_mb`, `cpu_units_per_tick > 0`, and starts at this tick are below `rate_limit_per_sec`. Choose the eligible server with the smallest `(running_count, id)` (today all eligible servers have `running_count == 0`, so smallest `id` wins). Emit `REQUEST_STARTED`, reserve memory, compute `finish_t = t + ceil_div(work_units, cpu_units_per_tick)`, and increment the server's start count for this tick.
4. **CPU allocation** — for every running request (including ones just started) in `(server_id, request_id)` order, subtract that server's per-tick share (`cpu_units_per_tick // running_count`, exclusive policy: full CPU). No events are emitted here.
5. Advance to `t + 1`; stop at `max_ticks` with an `InputError` if work remains.

**Drop policy:** emit `REQUEST_DROPPED` for a request that can never run (its `mem_mb` exceeds every server's `mem_mb`, or no server can ever start it). Otherwise queue it indefinitely; the unbounded queue plus the `max_ticks` guard handles overload without silent loss. Drops are emitted after arrivals, before completions/starts of the same tick.

**Event ordering:** emission order within a tick is `REQUEST_ARRIVED → REQUEST_DROPPED → REQUEST_FINISHED → REQUEST_STARTED`. This matches the validator's `(t, event)` lexicographic sort, so sorting the trace cannot change same-tick semantics. Within one event type, emission order is preserved.

## Determinism rules

- Never iterate over unordered sets/dicts; sort explicitly by `id` at every decision point.
- Integer arithmetic only (`ceil_div(a, b) = (a + b - 1) // b`); no floats, timestamps, random numbers, or wall-clock values in the trace.
- `trace.py` writes compact JSON (`separators=(",", ":")`), one object per line, fixed field order, UTF-8, LF endings, no blank lines, no trailing metadata.
- Write via temp file + `os.replace` so re-runs overwrite atomically; metadata (`generated_at`, input fingerprint) goes to `data/run_meta.json`, never into `run.jsonl`.

## Files

- `backend/app/simulation/engine.py` — `Simulator.run(servers, requests, config) -> list[RunEvent]`.
- `backend/app/simulation/policies.py` — `SchedulingPolicy` protocol + `FcfsExclusivePolicy` (eligibility + server selection; easy to swap later).
- `backend/app/simulation/trace.py` — event writing/reading helpers shared with the API.
- `backend/app/simulation/models.py` — internal `RunningRequest` state (request_id, remaining_work, start_t, finish_t).
- `backend/app/tests/test_engine_determinism.py`, `test_engine_constraints.py`.

## Implementation tasks

1. Implement the heap/queue/server state and the five phases above with `SimConfig` passed in.
2. Implement `FcfsExclusivePolicy` with the documented tie-breaks; keep policy logic separate from tick bookkeeping.
3. Implement trace writing, including the infeasible-request drop path and `max_ticks` guard.
4. Add tests: sample input passes `validate_run.py`; two runs are byte-identical; identical results under different `PYTHONHASHSEED`; rate limit, memory-fit, no-overlap, finish-time, FIFO ordering, and tie-break cases; infeasible request is dropped.

## Acceptance criteria

- Running the seeded inputs yields a trace equivalent to `../example-data/run.jsonl` (`r1`/`r2` start at t=0, `r3` waits until t=2, all finish by t=4).
- `../../validate_run.py` reports `RESULT: VALID ✅` for the generated trace.
- Re-running with unchanged inputs produces an identical file; changed server order in the input does not change decisions (sorted by id).
- Every started request has exactly one matching finish on the same server; no server exceeds its rate limit.

## Risks / follow-ups

- **Concurrency vs validator:** documented above; the policy interface is the extension point if the evaluator's validator is updated to support the CPU-split model.
- **Same-tick finish/start:** completions are processed before scheduling, so a just-freed server may start a queued request at the same tick — expected and validator-safe.
- **Long queues:** bounded by `max_ticks`; future work could add configurable queue caps with explicit drops.
