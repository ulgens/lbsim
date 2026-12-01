"""
Constraint and correctness tests for the simulation engine (concurrent even-split).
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
        (0, "REQUEST_STARTED", "r2", "s1"),
        (1, "REQUEST_ARRIVED", "r3", None),
        (1, "REQUEST_STARTED", "r3", "s2"),
        (2, "REQUEST_ARRIVED", "r4", None),
        (2, "REQUEST_FINISHED", "r2", "s1"),
        (2, "REQUEST_STARTED", "r4", "s1"),
        (3, "REQUEST_FINISHED", "r4", "s1"),
        (4, "REQUEST_FINISHED", "r1", "s1"),
        (4, "REQUEST_FINISHED", "r3", "s2"),
    ]


def test_single_request_receives_full_cpu():
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=1024, rate_limit_per_sec=2)]
    requests = [RequestSpec(request_id="r1", t=0, work_units=25, mem_mb=200)]

    events = run(servers, requests)

    finish = next(e for e in events if e.event == "REQUEST_FINISHED")
    assert finish.t == 3  # a lone request gets the full cpu: ceil(25 / 10) = 3 ticks


def test_concurrent_execution_shares_cpu_evenly():
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=1000, rate_limit_per_sec=10)]
    requests = [
        RequestSpec(request_id="r1", t=0, work_units=20, mem_mb=100),
        RequestSpec(request_id="r2", t=0, work_units=10, mem_mb=100),
    ]

    events = run(servers, requests)

    starts = {e.request_id: e.t for e in events if e.event == "REQUEST_STARTED"}
    finishes = {e.request_id: e.t for e in events if e.event == "REQUEST_FINISHED"}
    assert starts == {"r1": 0, "r2": 0}  # both start concurrently on s1
    assert finishes["r2"] == 2  # 10 work at half cpu (5/tick) drains in 2 ticks
    assert finishes["r1"] == 3  # 20 work: 5+5 while shared, then full 10 after r2 leaves


def test_concurrency_limit_caps_concurrent_requests():
    # min(cpu=2, rate_limit=10) = 2 caps the server at 2 concurrent requests.
    servers = [Server(id="s1", cpu_units_per_tick=2, mem_mb=1000, rate_limit_per_sec=10)]
    requests = [
        RequestSpec(request_id="r1", t=0, work_units=4, mem_mb=100),
        RequestSpec(request_id="r2", t=0, work_units=4, mem_mb=100),
        RequestSpec(request_id="r3", t=0, work_units=4, mem_mb=100),
    ]

    events = run(servers, requests)

    starts = {e.request_id: e.t for e in events if e.event == "REQUEST_STARTED"}
    assert starts == {"r1": 0, "r2": 0, "r3": 4}  # r3 waits for a free cpu slot


def test_concurrency_limit_respects_rate_limit():
    # min(cpu=10, rate_limit=2) = 2: the rate limit caps concurrency, not just starts.
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=1000, rate_limit_per_sec=2)]
    requests = [
        RequestSpec(request_id="r1", t=0, work_units=4, mem_mb=100),
        RequestSpec(request_id="r2", t=0, work_units=4, mem_mb=100),
        RequestSpec(request_id="r3", t=0, work_units=4, mem_mb=100),
    ]

    events = run(servers, requests)

    starts = {e.request_id: e.t for e in events if e.event == "REQUEST_STARTED"}
    assert starts == {"r1": 0, "r2": 0, "r3": 1}  # r3 waits: only 2 can run at once despite cpu=10


def test_tie_break_prefers_smallest_server_id():
    # Two identical servers: the smallest id (s1) wins every placement.
    servers = [
        Server(id="s1", cpu_units_per_tick=10, mem_mb=1000, rate_limit_per_sec=5),
        Server(id="s2", cpu_units_per_tick=10, mem_mb=1000, rate_limit_per_sec=5),
    ]
    requests = [RequestSpec(request_id="r1", t=0, work_units=10, mem_mb=100)]

    events = run(servers, requests)

    started = next(e for e in events if e.event == "REQUEST_STARTED")
    assert started.server_id == "s1"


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
        '{"t":0,"event":"REQUEST_STARTED","request_id":"r2","server_id":"s1"}\n'
        '{"t":2,"event":"REQUEST_FINISHED","request_id":"r2","server_id":"s1"}\n'
        '{"t":3,"event":"REQUEST_FINISHED","request_id":"r1","server_id":"s1"}\n'
    )
