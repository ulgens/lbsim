# Step 3 — Deterministic Simulation Engine

**Goal:** Tick-based scheduler with a documented deterministic ordering, resource/rate enforcement, concurrent even-split execution, and lifecycle events written to `run.jsonl`.

**Depends on:** Step 2 (typed inputs, config, store).

**Outcome:** Same `servers.json` + `requests.csv` + config always produce byte-identical `run.jsonl` that passes `../../validate_run.py`.

## Scheduling policy: `fcfs`

Requests are served first-come-first-served. A server may run **multiple requests concurrently**, bounded by a **concurrency limit of `cpu_units_per_tick`** (so the even split always gives each request at least one unit), splitting its `cpu_units_per_tick` evenly across them each tick; a request finishes when its remaining work reaches zero. Placement is **smallest-id first-fit**: a queued request goes to the smallest-id server that has a free concurrency slot, room in memory, and rate budget. When several servers are equally eligible (a tie), the **smallest `id`** wins.

This implements `Instructions.md` §4 ("Execution Model"). The even split is integer-only for determinism: each request gets `cpu_units_per_tick // n` (≥ 1, since `n ≤ cpu_units_per_tick`), and any indivisible remainder is given one extra unit to the earliest-started requests (tie-broken by request id), so the total allocated per tick equals `cpu_units_per_tick` exactly.

## Per-tick algorithm

For `t = 0, 1, 2, ...` until no pending arrivals, an empty queue, and no running requests:

1. **Arrivals** — requests with `t == current` (sorted by `(t, request_id)`) enter the queue; emit `REQUEST_ARRIVED` in `(t, request_id)` order.
2. **Drops** — a newly-arrived request that can never be scheduled (its `mem_mb` exceeds every server's `mem_mb`) is emitted as `REQUEST_DROPPED` and not queued.
3. **Completions** — for each server in ascending `id` order, emit `REQUEST_FINISHED` for every running request whose `remaining_work ≤ 0`, sorted by `(start_t, request_id)`, and free its memory.
4. **Scheduling** — scan the queue in `(arrival_t, request_id)` order. A request starts on a server when the server has fewer than `cpu_units_per_tick` running requests (concurrency limit), `reserved_mem + request.mem_mb ≤ server.mem_mb`, and it has started fewer than `rate_limit_per_sec` requests this tick. Among eligible servers, choose the smallest `id` (tie-break). Emit `REQUEST_STARTED`, and add the request with `remaining_work = work_units`.
5. **CPU allocation** — for each server, split `cpu_units_per_tick` evenly (integer) across its running requests and decrement each one's `remaining_work`.
6. Advance to `t + 1`; stop at `max_ticks` with an `InputError` if work remains.

**Event ordering within a tick:** `REQUEST_ARRIVED → REQUEST_DROPPED → REQUEST_FINISHED → REQUEST_STARTED`, with a stable order within each type. This is a documented deterministic ordering (the assignment only requires a documented tie-breaking strategy).

## Determinism rules

- Never iterate over unordered sets/dicts; sort explicitly by `id` at every decision point.
- Integer arithmetic only (`divmod` for the even split, `ceil` avoided); no floats, timestamps, random numbers, or wall-clock values in the trace.
- `trace.py` writes compact JSON (`separators=(",", ":")`), one object per line, fixed field order, UTF-8, LF endings, no blank lines, no trailing metadata.
- Write via temp file + `os.replace` so re-runs overwrite atomically; metadata (`generated_at`, input fingerprint) goes to `data/run_meta.json`, never into `run.jsonl`.

## Files

- `backend/app/simulation/engine.py` — `Simulator.run(servers, requests, config) -> list[RunEvent]`.
- `backend/app/simulation/trace.py` — event writing/reading helpers shared with the API.
- `backend/app/simulation/models.py` — internal `RunningRequest` state (request_id, start_t, mem_mb, remaining_work).
- `backend/tests/test_engine_determinism.py`, `test_engine_constraints.py`.

## Implementation tasks

1. Implement the queue/state and the tick phases above with `SimConfig` passed in.
2. Implement the documented tie-breaks (arrival order, server selection, completion order, remainder distribution).
3. Implement trace writing, including the infeasible-request drop path and the `max_ticks` guard.
4. Add tests: the seeded inputs produce the expected concurrent trace; two runs are byte-identical; identical results under different `PYTHONHASHSEED`; rate-limit, memory-fit, even-split finish-time, FIFO-order, and tie-break cases; an infeasible request is dropped.

## Acceptance criteria

- Running the seeded inputs yields the expected concurrent trace and passes `../../validate_run.py` (`RESULT: VALID ✅`).
- Re-running with unchanged inputs produces an identical file; changing server order in the input does not change decisions (sorted by id).
- Every started request has exactly one matching finish on the same server; no server exceeds its rate limit, memory, or CPU capacity.

## Risks / follow-ups

- **Same-tick finish/start:** completions are processed before scheduling, so a just-freed request's memory may start a queued request at the same tick — expected.
- **Starvation when `cpu_units_per_tick < concurrent requests`:** some requests get zero CPU that tick; deterministic and documented.
- **Long queues:** bounded by `max_ticks`; future work could add configurable queue caps with explicit drops.
- **Placement quality:** smallest-id first-fit can concentrate load on the smallest-id server that fits; richer placement policies are the subject of `08-multiple-scheduling-strategies.md`.
