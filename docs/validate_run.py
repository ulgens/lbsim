#!/usr/bin/env python3
"""
validate_run.py

Usage:
  python validate_run.py --servers servers.json --requests requests.csv --run run.jsonl

Exit codes:
  0 = valid
  2 = invalid
"""

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ServerSpec:
    id: str
    cpu_units_per_tick: int
    mem_mb: int
    rate_limit_per_sec: int  # treated as max starts per tick (tick_seconds=1)


@dataclass(frozen=True)
class RequestSpec:
    id: str
    arrival_t: int
    work_units: int
    mem_mb: int


@dataclass
class ValidationIssue:
    level: str  # "ERROR" or "WARN"
    msg: str


def load_servers(path: Path) -> tuple[int, dict[str, ServerSpec]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tick_seconds = int(data.get("tick_seconds", 1))
    servers_raw = data.get("servers", [])
    servers: dict[str, ServerSpec] = {}

    for s in servers_raw:
        sid = s["id"]
        if sid in servers:
            raise ValueError(f"Duplicate server id in servers.json: {sid}")
        servers[sid] = ServerSpec(
            id=sid,
            cpu_units_per_tick=int(s["cpu_units_per_tick"]),
            mem_mb=int(s["mem_mb"]),
            rate_limit_per_sec=int(s["rate_limit_per_sec"]),
        )

    if not servers:
        raise ValueError("servers.json contains no servers")
    if tick_seconds != 1:
        # You *can* support different tick sizes, but then rate limiting semantics get ambiguous.
        # Keep it strict unless you really need it.
        raise ValueError("This validator currently requires tick_seconds = 1")

    return tick_seconds, servers


def load_requests(path: Path) -> dict[str, RequestSpec]:
    reqs: dict[str, RequestSpec] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        required_cols = {"t", "request_id", "work_units", "mem_mb"}
        if not required_cols.issubset(reader.fieldnames or set()):
            raise ValueError(f"requests.csv must contain columns: {sorted(required_cols)}")

        for row in reader:
            rid = row["request_id"].strip()
            if rid in reqs:
                raise ValueError(f"Duplicate request_id in requests.csv: {rid}")
            reqs[rid] = RequestSpec(
                id=rid,
                arrival_t=int(row["t"]),
                work_units=int(row["work_units"]),
                mem_mb=int(row["mem_mb"]),
            )

    if not reqs:
        raise ValueError("requests.csv contains no requests")
    return reqs


def parse_run_jsonl(path: Path) -> list[dict]:
    events: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON on line {i}: {e}") from e
            if not isinstance(ev, dict):
                raise TypeError(f"Event on line {i} is not a JSON object")
            events.append(ev)
    if not events:
        raise ValueError("run.jsonl is empty")
    return events


def _check_concurrent_resources(
    servers: dict[str, ServerSpec],
    requests: dict[str, RequestSpec],
    events_sorted: list[dict],
) -> list[ValidationIssue]:
    """Replay the concurrent even-split model to validate memory, CPU, and finish times.

    Events are already sorted by `(t, event)`, which matches the engine's per-tick
    phase order (ARRIVED → DROPPED → FINISHED → STARTED); CPU is allocated at the
    end of each tick. Concurrency is allowed, so there is no overlap restriction —
    instead we verify the total reserved memory never exceeds a server's capacity
    and that each request finishes exactly when its remaining work reaches zero.
    """
    issues: list[ValidationIssue] = []
    # server_id -> {request_id: [start_t, mem_mb, remaining_work]}
    running: dict[str, dict[str, list[int]]] = {sid: {} for sid in servers}
    reserved_mem = {sid: 0 for sid in servers}

    def add_error(msg: str) -> None:
        issues.append(ValidationIssue("ERROR", msg))

    i = 0
    n = len(events_sorted)
    if n == 0:
        return issues
    max_tick = events_sorted[-1]["t"]

    # Replay every tick (including ticks with no events) so CPU is allocated on
    # idle-looking ticks too — matching the engine, which runs every tick.
    for tick in range(max_tick + 1):
        while i < n and events_sorted[i]["t"] == tick:
            ev = events_sorted[i]
            et = ev["event"]
            rid = ev.get("request_id")
            sid = ev.get("server_id")

            if et == "REQUEST_STARTED" and rid in requests and sid in servers:
                req = requests[rid]
                srv = servers[sid]
                if len(running[sid]) >= min(srv.cpu_units_per_tick, srv.rate_limit_per_sec):
                    add_error(
                        f"Concurrency limit exceeded on server '{sid}' at tick {tick}: "
                        f"{len(running[sid])} running >= limit "
                        f"min(cpu_units_per_tick={srv.cpu_units_per_tick}, rate_limit_per_sec={srv.rate_limit_per_sec})"
                    )
                if reserved_mem[sid] + req.mem_mb > srv.mem_mb:
                    add_error(
                        f"Memory limit exceeded on server '{sid}' at tick {tick}: "
                        f"reserved {reserved_mem[sid]} + request '{rid}' {req.mem_mb} > {srv.mem_mb}"
                    )
                reserved_mem[sid] += req.mem_mb
                running[sid][rid] = [tick, req.mem_mb, req.work_units]

            elif et == "REQUEST_FINISHED" and rid in requests and sid in servers:
                if rid not in running[sid]:
                    add_error(f"REQUEST_FINISHED for '{rid}' on '{sid}' but it is not running")
                else:
                    _start_t, mem_mb, remaining = running[sid][rid]
                    if remaining > 0:
                        add_error(
                            f"Finish time too early for '{rid}' on '{sid}' at tick {tick}: "
                            f"remaining work {remaining} > 0"
                        )
                    del running[sid][rid]
                    reserved_mem[sid] -= mem_mb

            i += 1

        # Any request whose work was depleted by a previous tick must finish now.
        for sid in servers:
            for rid, state in running[sid].items():
                if state[2] <= 0:
                    add_error(
                        f"Request '{rid}' on '{sid}' should have finished at tick {tick} (remaining work {state[2]})"
                    )

        # CPU allocation at the end of the tick (even split, remainder to earliest-started).
        for sid, value in servers.items():
            entries = list(running[sid].items())  # (request_id, [start_t, mem_mb, remaining_work])
            if not entries:
                continue
            entries.sort(key=lambda kv: (kv[1][0], kv[0]))  # (start_t, request_id)
            base, remainder = divmod(value.cpu_units_per_tick, len(entries))
            for k, (_rid, state) in enumerate(entries):
                state[2] -= base + (1 if k < remainder else 0)

    return issues


def validate(
    servers: dict[str, ServerSpec], requests: dict[str, RequestSpec], events: list[dict]
) -> tuple[bool, list[ValidationIssue], dict]:
    issues: list[ValidationIssue] = []

    # Basic schema checks + sorting
    for ev in events:
        if "t" not in ev or "event" not in ev:
            issues.append(ValidationIssue("ERROR", f"Missing required fields in event: {ev}"))
            continue
        if not isinstance(ev["t"], int):
            issues.append(ValidationIssue("ERROR", f"Event t must be int: {ev}"))
        if not isinstance(ev["event"], str):
            issues.append(ValidationIssue("ERROR", f"Event event must be str: {ev}"))

    events_sorted = sorted(events, key=lambda e: (e.get("t", 0), e.get("event", "")))

    # Track per-request lifecycle
    seen_arrival: dict[str, int] = {}
    started: dict[str, tuple[int, str]] = {}  # request_id -> (t_start, server_id)
    finished: dict[str, tuple[int, str]] = {}  # request_id -> (t_finish, server_id)
    dropped: dict[str, int] = {}

    # Rate limiting: starts per server per tick
    starts_per_server_tick: dict[tuple[str, int], int] = {}

    def add_error(msg: str) -> None:
        issues.append(ValidationIssue("ERROR", msg))

    def add_warn(msg: str) -> None:
        issues.append(ValidationIssue("WARN", msg))

    # Pass 1: read events and record lifecycle markers
    for ev in events_sorted:
        t = ev.get("t")
        et = ev.get("event")
        rid = ev.get("request_id")

        if et in ("REQUEST_ARRIVED", "REQUEST_STARTED", "REQUEST_FINISHED", "REQUEST_DROPPED"):
            if not isinstance(rid, str) or not rid:
                add_error(f"{et} missing/invalid request_id: {ev}")
                continue
            if rid not in requests:
                add_error(f"{et} references unknown request_id '{rid}' not in requests.csv")
                continue

        if et == "REQUEST_ARRIVED":
            if rid in seen_arrival:
                add_error(f"Duplicate REQUEST_ARRIVED for request '{rid}'")
                continue
            expected_t = requests[rid].arrival_t
            if t != expected_t:
                add_error(f"REQUEST_ARRIVED.t mismatch for '{rid}': got {t}, expected {expected_t}")
            seen_arrival[rid] = t

        elif et == "REQUEST_STARTED":
            sid = ev.get("server_id")
            if not isinstance(sid, str) or sid not in servers:
                add_error(f"REQUEST_STARTED invalid server_id '{sid}' for request '{rid}'")
                continue
            if rid not in seen_arrival:
                add_error(f"REQUEST_STARTED before REQUEST_ARRIVED for '{rid}'")
                continue
            if rid in started:
                add_error(f"Duplicate REQUEST_STARTED for '{rid}'")
                continue
            if rid in dropped:
                add_error(f"REQUEST_STARTED after REQUEST_DROPPED for '{rid}'")
                continue

            # Rate limit per server per tick
            key = (sid, t)
            starts_per_server_tick[key] = starts_per_server_tick.get(key, 0) + 1

            # Memory feasibility (simple model: request mem must fit server mem)
            req = requests[rid]
            srv = servers[sid]
            if req.mem_mb > srv.mem_mb:
                add_error(f"Request '{rid}' mem_mb={req.mem_mb} exceeds server '{sid}' mem_mb={srv.mem_mb}")

            started[rid] = (t, sid)

        elif et == "REQUEST_FINISHED":
            sid = ev.get("server_id")
            if not isinstance(sid, str) or sid not in servers:
                add_error(f"REQUEST_FINISHED invalid server_id '{sid}' for request '{rid}'")
                continue
            if rid not in started:
                add_error(f"REQUEST_FINISHED before REQUEST_STARTED for '{rid}'")
                continue
            if rid in finished:
                add_error(f"Duplicate REQUEST_FINISHED for '{rid}'")
                continue
            t_start, sid_start = started[rid]
            if sid != sid_start:
                add_error(f"REQUEST_FINISHED server mismatch for '{rid}': started on {sid_start}, finished on {sid}")
            finished[rid] = (t, sid)

        elif et == "REQUEST_DROPPED":
            if rid in dropped:
                add_error(f"Duplicate REQUEST_DROPPED for '{rid}'")
                continue
            if rid in started:
                add_error(f"REQUEST_DROPPED after REQUEST_STARTED for '{rid}'")
                continue
            dropped[rid] = t

        else:
            # Unknown events are allowed but ignored (forward-compatible)
            pass

    # Ensure all requests arrived exactly once
    for rid in requests:
        if rid not in seen_arrival:
            add_error(f"Missing REQUEST_ARRIVED for request '{rid}'")

    # Ensure every started request finished unless explicitly dropped (drop after start is invalid already)
    for rid, (t_start, sid) in started.items():
        if rid not in finished:
            add_error(f"Request '{rid}' started but never finished")

    # Rate limit enforcement
    for (sid, t), count in starts_per_server_tick.items():
        limit = servers[sid].rate_limit_per_sec
        if count > limit:
            add_error(f"Rate limit exceeded on server '{sid}' at tick {t}: starts={count} > limit={limit}")

    # Replay the concurrent even-split model to validate memory, CPU, and finish times.
    issues.extend(_check_concurrent_resources(servers, requests, events_sorted))

    total = len(requests)
    started_n = len(started)
    finished_n = len(finished)
    dropped_n = len(dropped)

    waits: list[int] = []
    for rid, (t_start, _sid) in started.items():
        waits.append(t_start - requests[rid].arrival_t)
    waits.sort()

    def pctl(vals: list[int], p: float) -> int | None:
        if not vals:
            return None
        idx = math.ceil(p * len(vals)) - 1
        idx = max(0, min(idx, len(vals) - 1))
        return vals[idx]

    summary = {
        "total_requests": total,
        "started": started_n,
        "finished": finished_n,
        "dropped": dropped_n,
        "avg_wait_ticks": (sum(waits) / len(waits)) if waits else None,
        "p50_wait_ticks": pctl(waits, 0.50),
        "p95_wait_ticks": pctl(waits, 0.95),
        "max_wait_ticks": max(waits) if waits else None,
    }

    ok = not any(i.level == "ERROR" for i in issues)
    return ok, issues, summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--servers", required=True, help="Path to servers.json")
    ap.add_argument("--requests", required=True, help="Path to requests.csv")
    ap.add_argument("--run", required=True, help="Path to run.jsonl")
    args = ap.parse_args()

    _tick_seconds, servers = load_servers(Path(args.servers))
    requests = load_requests(Path(args.requests))
    events = parse_run_jsonl(Path(args.run))

    ok, issues, summary = validate(servers, requests, events)

    # Print issues
    for it in issues:
        print(f"{it.level}: {it.msg}")

    # Print summary
    print("\nSUMMARY:")
    for k, v in summary.items():
        print(f"  {k}: {v}")

    if ok:
        print("\nRESULT: VALID ✅")
        return 0
    else:
        print("\nRESULT: INVALID ❌")
        return 2


if __name__ == "__main__":
    sys.exit(main())
