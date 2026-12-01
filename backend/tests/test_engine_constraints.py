"""
Constraint and correctness tests for the simulation engine (fcfs-exclusive).
"""

import pytest
from app.errors import InputError
from app.models import RequestSpec, Server, SimConfig
from app.simulation.engine import Simulator
from app.simulation.trace import read_trace, write_trace


def make_servers():
    return [
        Server(id="s1", cpu_units_per_tick=10, mem_mb=1024, rate_limit_per_sec=2),
        Server(id="s2", cpu_units_per_tick=5, mem_mb=512, rate_limit_per_sec=1),
    ]


def run(servers, requests, max_ticks=100000):
    config = SimConfig(max_ticks=max_ticks)
    return Simulator().run(servers, requests, config)


def test_reference_trace():
    requests = [
        RequestSpec(request_id="r1", t=0, work_units=20, mem_mb=200),
        RequestSpec(request_id="r2", t=0, work_units=10, mem_mb=100),
        RequestSpec(request_id="r3", t=1, work_units=15, mem_mb=300),
        RequestSpec(request_id="r4", t=2, work_units=5, mem_mb=100),
    ]

    events = run(make_servers(), requests)

    got = [(event.t, event.event, event.request_id, event.server_id) for event in events]
    assert got == [
        (0, "REQUEST_ARRIVED", "r1", None),
        (0, "REQUEST_ARRIVED", "r2", None),
        (0, "REQUEST_STARTED", "r1", "s1"),
        (0, "REQUEST_STARTED", "r2", "s2"),
        (1, "REQUEST_ARRIVED", "r3", None),
        (2, "REQUEST_ARRIVED", "r4", None),
        (2, "REQUEST_FINISHED", "r1", "s1"),
        (2, "REQUEST_FINISHED", "r2", "s2"),
        (2, "REQUEST_STARTED", "r3", "s1"),
        (2, "REQUEST_STARTED", "r4", "s2"),
        (3, "REQUEST_FINISHED", "r4", "s2"),
        (4, "REQUEST_FINISHED", "r3", "s1"),
    ]


def test_finish_time_is_start_plus_ceil():
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=1024, rate_limit_per_sec=2)]
    requests = [RequestSpec(request_id="r1", t=0, work_units=25, mem_mb=200)]

    events = run(servers, requests)

    finish = next(e for e in events if e.event == "REQUEST_FINISHED")
    assert finish.t == 3  # start 0 + ceil(25 / 10) = 3


def test_no_overlap_serializes_requests():
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=1000, rate_limit_per_sec=10)]
    requests = [
        RequestSpec(request_id="r1", t=0, work_units=20, mem_mb=100),  # 2 ticks
        RequestSpec(request_id="r2", t=0, work_units=10, mem_mb=100),  # queues behind r1
    ]

    events = run(servers, requests)

    starts = [e.t for e in events if e.event == "REQUEST_STARTED" and e.request_id == "r2"]
    assert starts == [2]  # r2 waits for r1 to finish


def test_memory_infeasible_request_dropped():
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=100, rate_limit_per_sec=1)]
    requests = [
        RequestSpec(request_id="small", t=0, work_units=10, mem_mb=50),
        RequestSpec(request_id="big", t=0, work_units=10, mem_mb=500),
    ]

    events = run(servers, requests)

    assert any(e.event == "REQUEST_DROPPED" and e.request_id == "big" for e in events)
    assert any(e.event == "REQUEST_STARTED" and e.request_id == "small" for e in events)


def test_max_ticks_guard():
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=1000, rate_limit_per_sec=1)]
    requests = [RequestSpec(request_id="r1", t=0, work_units=100, mem_mb=100)]

    with pytest.raises(InputError):
        run(servers, requests, max_ticks=5)


def test_trace_round_trip(tmp_path):
    events = run(
        make_servers(),
        [
            RequestSpec(request_id="r1", t=0, work_units=20, mem_mb=200),
            RequestSpec(request_id="r2", t=0, work_units=10, mem_mb=100),
        ],
    )

    path = tmp_path / "run.jsonl"
    write_trace(path, events)

    assert read_trace(path) == events
    # No blank lines, one object per line, compact separators.
    assert path.read_text() == (
        '{"t":0,"event":"REQUEST_ARRIVED","request_id":"r1"}\n'
        '{"t":0,"event":"REQUEST_ARRIVED","request_id":"r2"}\n'
        '{"t":0,"event":"REQUEST_STARTED","request_id":"r1","server_id":"s1"}\n'
        '{"t":0,"event":"REQUEST_STARTED","request_id":"r2","server_id":"s2"}\n'
        '{"t":2,"event":"REQUEST_FINISHED","request_id":"r1","server_id":"s1"}\n'
        '{"t":2,"event":"REQUEST_FINISHED","request_id":"r2","server_id":"s2"}\n'
    )
