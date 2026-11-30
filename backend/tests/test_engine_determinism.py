"""
Determinism tests for the simulation engine.
"""

from app.models import RequestSpec, Server, SimConfig
from app.simulation.engine import Simulator
from app.simulation.trace import serialize_event


def make_servers():
    return [
        Server(id="s1", cpu_units_per_tick=10, mem_mb=1024, rate_limit_per_sec=2),
        Server(id="s2", cpu_units_per_tick=5, mem_mb=512, rate_limit_per_sec=1),
    ]


def make_requests():
    return [
        RequestSpec(request_id="r1", t=0, work_units=20, mem_mb=200),
        RequestSpec(request_id="r2", t=0, work_units=10, mem_mb=100),
        RequestSpec(request_id="r3", t=1, work_units=15, mem_mb=300),
        RequestSpec(request_id="r4", t=2, work_units=5, mem_mb=100),
    ]


def run(servers, requests):
    config = SimConfig(max_ticks=100000)
    return Simulator().run(servers, requests, config)


def test_two_runs_are_byte_identical():
    first = [serialize_event(event) for event in run(make_servers(), make_requests())]
    second = [serialize_event(event) for event in run(make_servers(), make_requests())]
    assert first == second


def test_server_order_does_not_matter():
    servers = make_servers()
    shuffled = [servers[1], servers[0]]
    assert run(servers, make_requests()) == run(shuffled, make_requests())


def test_request_order_does_not_matter():
    requests = make_requests()
    shuffled = list(reversed(requests))
    assert run(make_servers(), requests) == run(make_servers(), shuffled)
