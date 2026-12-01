# Bonus — Multiple, Interchangeable Scheduling Strategies

**Goal:** Make the scheduling policy selectable and swappable without touching the engine core: a strategy abstraction + registry, and a set of concrete strategies modeled on the canonical load-balancing algorithms. Each strategy is deterministic; the chosen one is recorded and shown in the UI.

**Depends on:** Step 3 (engine, now concurrent even-split), Step 4 (API), Step 5 (dashboard), and run history/metadata.

**Reference:** [Load Balancing Algorithms — GeeksforGeeks](https://www.geeksforgeeks.org/system-design/load-balancing-algorithms/)

**Outcome:** A run can be triggered with a chosen strategy (default from config); the dashboard/history show which strategy each run used; each strategy deterministically yields the placement its algorithm specifies.

## Canonical taxonomy (source of truth)

GfG splits the algorithms into two families:

- **Static** (no runtime load measurement): Round Robin, Weighted Round Robin, Source IP Hash.
- **Dynamic** (uses runtime load): Least Connections, Weighted Least Connections, Least Response Time, Resource-Based.

## Mapping to LBSim's domain

LBSim has no network connections, clients, or measured latency, so each canonical concept maps onto a simulation analog. Since the engine now runs **concurrently** (even CPU split), "active load" is a real per-server quantity and every algorithm below is meaningful:

| Canonical concept | LBSim analog                                        | Notes                                                                                                                                              |
|-------------------|-----------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|
| "connection"      | a running request                                   | Meaningful — a server can hold several running requests at once.                                                                                   |
| "response time"   | deterministic duration (work / allocated CPU share) | No measurement needed — "least response time" = the server that drains this request fastest.                                                       |
| "weight"          | `cpu_units_per_tick` (capacity)                     | Servers have no explicit weight field; derive it from CPU to avoid a schema/validator change. An explicit `weight` field is an optional follow-up. |
| "source IP"       | `request_id`                                        | The domain has no client identity, so IP-hash affinity becomes a deterministic hash of `request_id` (weakest fit — lowest priority).               |

## Design

### Strategy abstraction (`backend/app/simulation/strategies.py`, new)

- `PlacementContext` — a snapshot handed to a strategy for one placement decision: `servers: dict[str, Server]`, `running: dict[str, list[RunningRequest]]`, `reserved_mem: dict[str, int]`, `starts_this_tick: dict[str, int]`, and `assigned: dict[str, int]` (cumulative, for load-aware policies).
- `SchedulingStrategy` — a `Protocol` with `name: str` and `select_server(request, ctx) -> str | None`.
- `STRATEGIES: dict[str, type[SchedulingStrategy]]` registry and `get_strategy(name)` (raises `InputError` on unknown names).

Strategies are **instantiated once per run** (so they may hold per-run state such as a round-robin cursor or smooth-WRR weights) but must be deterministic: fresh instance + deterministic state transitions + sorted iteration everywhere. Execution (FIFO queue + even CPU split) is shared and owned by the engine; a strategy only answers "which server?".

### Strategy set (all under concurrent execution)

| Strategy                     | Canonical algorithm        | Selection rule (eligible = room for the request's memory + rate budget)                         | Tie-break         |
|------------------------------|----------------------------|-------------------------------------------------------------------------------------------------|-------------------|
| `fcfs` (default)             | — (baseline first-fit)     | smallest server `id` among eligible                                                             | implicit          |
| `round-robin`                | Round Robin                | next eligible server after a rotating cursor (cursor advances on assignment, wraps in id order) | cursor order      |
| `weighted-round-robin`       | Weighted Round Robin       | smooth weighted round-robin (nginx-style), weight = `cpu_units_per_tick`                        | deterministic WRR |
| `least-connections`          | Least Connections          | fewest currently-running requests                                                               | smallest `id`     |
| `weighted-least-connections` | Weighted Least Connections | lowest `running / weight` ratio                                                                 | smallest `id`     |
| `least-response-time`        | Least Response Time        | highest `cpu_units_per_tick` (fewest expected ticks for the request)                            | smallest `id`     |
| `resource-based`             | Resource-Based             | most free memory (`reserved_mem` gap)                                                           | smallest `id`     |
| `request-hash` *(optional)*  | Source IP Hash             | deterministic hash of `request_id` → index into eligible servers                                | hash order        |

### Engine refactor

- `Simulator.run(servers, requests, config)` resolves `get_strategy(config.strategy)` once and delegates every placement to `strategy.select_server(request, ctx)`, building `PlacementContext` from the tick's state. Replace the hard-coded `_select_server`; the tick loop, event ordering, and CPU allocation are unchanged.

### Config, API & metadata

- `models.py` — widen `Strategy` to the implemented literal names; keep `SimConfig.strategy` default `"fcfs"`; add a test that the `Strategy` literal and `STRATEGIES` keys stay in sync.
- `config.py` — `Settings.strategy` default unchanged; validated against the registry at load.
- `system.py` — `GET /api/config` returns `strategy` (default) and `strategies` (available names).
- `runs.py` — `POST /api/runs` accepts an optional `strategy` (default = settings; unknown → `422`). `RunMeta`/`RunRecord` gain `strategy: str = "fcfs"` (defaulted for backward compat); `create_run` records the effective strategy.
- Fingerprint already hashes `config.model_dump()` (includes `strategy`), so runs differing only by strategy already have different fingerprints.

### UI

- `RunPanel` — a strategy `Select` (options from `GET /api/config`), passed to `createRun(strategy)`.
- `HistoryView` — a strategy column in the list and a line in the run detail.

## Files

- new: `backend/app/simulation/strategies.py`
- mod: `backend/app/simulation/engine.py`, `backend/app/models.py`, `backend/app/config.py`, `backend/app/loaders.py`, `backend/app/api/runs.py`, `backend/app/api/system.py`
- mod: `frontend/src/components/RunPanel.tsx`, `frontend/src/components/HistoryView.tsx`, `frontend/src/types.ts`, `frontend/src/api.ts`
- tests: new `backend/tests/test_strategies.py`; update `test_runs.py` and the RunPanel/HistoryView frontend tests.

## Implementation tasks

1. Add `strategies.py` (Protocol, `PlacementContext`, registry, `get_strategy`) and the strategies above, keeping `fcfs` as default.
2. Refactor `Simulator` to delegate to `get_strategy`, adding the rotation cursor and `assigned` state the policies need.
3. Widen `Strategy`, validate against the registry, and expose `strategies` via `GET /api/config`.
4. Add the optional `strategy` to `POST /api/runs`; record it in `RunMeta`/`RunRecord`; show it in history.
5. Add the strategy selector to `RunPanel`.
6. Tests: each strategy is deterministic (byte-identical re-run, `PYTHONHASHSEED`-invariant), passes `validate_run.py`, and produces the documented placement on a heterogeneous cluster; unknown strategy → `422`; `Strategy` literal matches the registry.

## Acceptance criteria

- `GET /api/config` lists `fcfs`, `round-robin`, `weighted-round-robin`, `least-connections`, `weighted-least-connections`, `least-response-time`, and `resource-based`.
- A run triggered with each strategy passes `validate_run.py` and matches its documented placement on the reference cluster (e.g., weighted-round-robin sends proportionally more traffic to the higher-CPU server; least-connections spreads concurrent load).
- Re-running with the same strategy and inputs is byte-identical; changing only the strategy changes the trace and fingerprint.
- The dashboard lets the user pick a strategy before running; history shows which strategy each run used.

## Risks / follow-ups

- **Weights.** Deriving weight from `cpu_units_per_tick` avoids a schema change; an explicit per-server `weight` field is a follow-up (schema + dashboard input).
- **IP-hash is a forced fit.** There is no client identity in the domain; `request-hash` is optional and low priority, kept only as a determinism/affinity demonstration.
- **Backward compatibility.** `RunMeta.strategy` must be defaulted so existing `run_meta.json`/history still parse (`extra="forbid"`).
- **Naming stability.** Strategy names appear in config, fingerprints, and the UI — keep them stable and lock the registry-vs-literal sync in a test.
