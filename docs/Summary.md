# Assignment Summary

**Goal:** Build a deterministic load-balancer simulator that assigns incoming requests across heterogeneous servers while respecting CPU, memory, and rate limits. It must be a clean, extensible backend plus a server-management dashboard, with AI-tool usage documented.

## 1. Mandatory Deliverables

### Fully Dockerized Project

- `Dockerfile(s)`, `docker-compose.yml`
- Everything runs with `docker-compose up`; no manual local dependency setup
- Any database/Redis must also run as containers
- Clear Docker-only "How to Run" instructions

### Backend

- Preferred: Python (FastAPI/Flask/Django acceptable); justified Node.js also allowed
- APIs needed by the dashboard and simulation engine

### Server Management Dashboard

- View, add, edit, delete servers
- Changes affect future simulation runs
- Functional only — visual polish is not evaluated

### Simulation Execution

- A way to trigger runs
- Generated `example-data/run.jsonl`
- Re-runs overwrite/version output deterministically

### Docs and Submission

- GitHub repo link
- `example-data/run.jsonl` example
- Design docs covering:
  - Scheduling approach
  - Rate limiting strategy
  - System architecture
  - Key assumptions and trade-offs
  - How AI was used (prompts + verification steps)

## 2. Simulation / Execution Rules

- Discrete ticks: **1 tick = 1 second**
- Servers may run **multiple requests concurrently** if:
  - Total reserved memory ≤ `mem_mb`
  - Per-tick CPU allocation ≤ `cpu_units_per_tick`
  - Starts per server per tick ≤ `rate_limit_per_sec`
- Memory is held for the entire request execution.
- Each tick, a server splits CPU **evenly** across running requests; remaining work decreases by that share.
- A request finishes when remaining work reaches zero or below.
- Requests that cannot start immediately may be **queued or dropped** — the chosen strategy must be documented.
- Events at time `t` describe state at the **start of tick `t` / after tick `t-1`**.

## 3. Determinism (Critical)

Same `example-data/servers.json` + `example-data/requests.csv` + configuration must always produce identical `example-data/run.jsonl`.

- Explicit, documented tie-breaking for:
  - Competing requests at the same tick
  - Scheduling order
  - Completion/allocation checks within a tick
- Assumptions must be clearly documented.

## 4. Provided Data Format

- `example-data/servers.json`: servers with `id`, `cpu_units_per_tick`, `mem_mb`, `rate_limit_per_sec`
- `example-data/requests.csv`: columns `t`, `request_id`, `work_units`, `mem_mb`
- Duration estimate: `work_units / cpu_units_per_tick` ticks (seconds)
- Additional/modified test data may be introduced later; schema changes must be documented and `../validate_run.py` updated.

## 5. Output and Validation

`example-data/run.jsonl`: one JSON object per line with events:

- `REQUEST_ARRIVED`
- `REQUEST_STARTED`
- `REQUEST_FINISHED`
- `REQUEST_DROPPED` (optional)

`../validate_run.py` replays the trace, checks lifecycle correctness, resource constraints, rate limits, and computes metrics. **Your output must pass validation.**

## 6. Optional Bonuses

- Simulation visualization UI
- Interchangeable scheduling strategies
- Performance metrics dashboard
- Auto-scaling decision module

## 7. Evaluation and Deadline

Correctness (validator), architecture, code clarity, overload handling, documentation, extensibility during live discussion, and effective AI-tool use. **Timeline: one week.**
