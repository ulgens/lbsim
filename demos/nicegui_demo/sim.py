"""Very small deterministic simulation for demo purposes.

This is intentionally simplified, but keeps the core concepts:
- discrete ticks
- FIFO queue
- deterministic server selection
- CPU/memory/rate constraints
- JSONL trace output
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Server:
    id: str
    cpu_units_per_tick: int
    mem_mb: int
    rate_limit_per_sec: int


@dataclass
class Request:
    id: str
    arrival_t: int
    work_units: int
    mem_mb: int
    remaining_work: int | None = None
    started_t: int | None = None
    server_id: str | None = None


@dataclass
class RunningRequest:
    request: Request
    server_id: str


def load_servers(path: Path) -> tuple[int, list[Server]]:
    data = json.loads(path.read_text())
    servers = [Server(**s) for s in data["servers"]]
    servers.sort(key=lambda s: s.id)
    return int(data.get("tick_seconds", 1)), servers


def load_requests(path: Path) -> list[Request]:
    rows = []
    lines = path.read_text().splitlines()
    for line in lines[1:]:
        if not line.strip():
            continue
        t, request_id, work_units, mem_mb = line.split(",")
        rows.append(
            Request(
                id=request_id,
                arrival_t=int(t),
                work_units=int(work_units),
                mem_mb=int(mem_mb),
            )
        )
    rows.sort(key=lambda r: (r.arrival_t, r.id))
    return rows


def simulate(servers: list[Server], requests: list[Request]) -> list[dict]:
    events: list[dict] = []
    queue: list[Request] = []
    running: list[RunningRequest] = []
    arrived_idx = 0
    finished_ids: set[str] = set()
    dropped_ids: set[str] = set()

    max_t = max([r.arrival_t for r in requests], default=0)
    t = 0

    while arrived_idx < len(requests) or queue or running:
        # 1) arrivals
        while arrived_idx < len(requests) and requests[arrived_idx].arrival_t == t:
            req = requests[arrived_idx]
            arrived_idx += 1
            events.append({"t": t, "event": "REQUEST_ARRIVED", "request_id": req.id})
            queue.append(req)

        # 2) completions
        completed: list[RunningRequest] = []
        still_running: list[RunningRequest] = []
        for rr in running:
            if rr.request.remaining_work is not None and rr.request.remaining_work <= 0:
                completed.append(rr)
            else:
                still_running.append(rr)
        running = still_running
        completed.sort(key=lambda rr: (rr.server_id, rr.request.id))
        for rr in completed:
            events.append({
                "t": t,
                "event": "REQUEST_FINISHED",
                "request_id": rr.request.id,
                "server_id": rr.server_id,
            })
            finished_ids.add(rr.request.id)

        # 3) schedule from queue
        starts_this_tick: dict[str, int] = {s.id: 0 for s in servers}
        mem_used: dict[str, int] = {s.id: 0 for s in servers}
        for rr in running:
            mem_used[rr.server_id] += rr.request.mem_mb

        next_queue: list[Request] = []
        for req in queue:
            # deterministic server choice: most available mem, then most cpu, then id
            candidates = []
            for s in servers:
                if starts_this_tick[s.id] >= s.rate_limit_per_sec:
                    continue
                if mem_used[s.id] + req.mem_mb > s.mem_mb:
                    continue
                candidates.append(s)
            if not candidates:
                next_queue.append(req)
                continue
            candidates.sort(
                key=lambda s: (
                    -(s.mem_mb - mem_used[s.id]),
                    -s.cpu_units_per_tick,
                    s.id,
                )
            )
            chosen = candidates[0]
            req.remaining_work = req.work_units
            req.started_t = t
            req.server_id = chosen.id
            starts_this_tick[chosen.id] += 1
            mem_used[chosen.id] += req.mem_mb
            running.append(RunningRequest(request=req, server_id=chosen.id))
            events.append({
                "t": t,
                "event": "REQUEST_STARTED",
                "request_id": req.id,
                "server_id": chosen.id,
            })
        queue = next_queue

        # 4) CPU allocation (equal share across running requests on server)
        by_server: dict[str, list[RunningRequest]] = {s.id: [] for s in servers}
        for rr in running:
            by_server.setdefault(rr.server_id, []).append(rr)
        for s in servers:
            s_running = by_server.get(s.id, [])
            if not s_running:
                continue
            # deterministic order
            s_running.sort(key=lambda rr: rr.request.id)
            share = s.cpu_units_per_tick / len(s_running)
            for rr in s_running:
                rr.request.remaining_work = (rr.request.remaining_work or 0) - share

        t += 1
        if t > max_t + 10000:  # safety guard for demo
            break

    # mark unscheduled as dropped in summary only (demo keeps it simple)
    for req in requests:
        if req.id not in finished_ids and req.started_t is None:
            dropped_ids.add(req.id)
    return events


def summarize(events: list[dict]) -> dict:
    started = [e for e in events if e["event"] == "REQUEST_STARTED"]
    finished = [e for e in events if e["event"] == "REQUEST_FINISHED"]
    arrived = [e for e in events if e["event"] == "REQUEST_ARRIVED"]
    dropped = [e for e in events if e["event"] == "REQUEST_DROPPED"]
    start_by_req = {e["request_id"]: e["t"] for e in started}
    waits = [start_by_req[r] - next(a["t"] for a in arrived if a["request_id"] == r) for r in start_by_req]
    waits_sorted = sorted(waits)

    def pct(p):
        if not waits_sorted:
            return 0
        i = round((p / 100) * (len(waits_sorted) - 1))
        return waits_sorted[i]

    return {
        "total_requests": len(arrived),
        "started": len(started),
        "finished": len(finished),
        "dropped": len(dropped),
        "avg_wait": round(sum(waits) / len(waits), 2) if waits else 0,
        "p95_wait": pct(95),
        "max_wait": max(waits) if waits else 0,
    }


def run_simulation(data_dir: Path) -> dict:
    _, servers = load_servers(data_dir / "servers.json")
    requests = load_requests(data_dir / "requests.csv")
    events = simulate(servers, requests)
    out = data_dir / "run.jsonl"
    out.write_text("".join(json.dumps(e) + "\n" for e in events))
    return {"events": events, "summary": summarize(events), "output": str(out)}
