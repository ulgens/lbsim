"""
Integration tests for the trace validator (docs/validate_run.py).
"""

import json
import subprocess
import sys
from pathlib import Path

from app.models import RequestSpec, Server, SimConfig
from app.simulation.engine import Simulator
from app.simulation.trace import write_trace

VALIDATOR = Path(__file__).resolve().parents[2] / "docs" / "validate_run.py"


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


def run_engine():
    config = SimConfig(max_ticks=100000)
    return Simulator().run(make_servers(), make_requests(), config)


def invoke_validator(tmp_path, events, servers=None, requests=None):
    servers = servers or make_servers()
    requests = requests or make_requests()

    servers_path = tmp_path / "servers.json"
    servers_path.write_text(json.dumps({"tick_seconds": 1, "servers": [s.model_dump() for s in servers]}))

    requests_path = tmp_path / "requests.csv"
    requests_path.write_text(
        "t,request_id,work_units,mem_mb\n"
        + "".join(f"{r.t},{r.request_id},{r.work_units},{r.mem_mb}\n" for r in requests)
    )

    run_path = tmp_path / "run.jsonl"
    write_trace(run_path, events)

    return subprocess.run(
        [
            sys.executable,
            str(VALIDATOR),
            "--servers",
            str(servers_path),
            "--requests",
            str(requests_path),
            "--run",
            str(run_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )


def test_validator_accepts_valid_trace(tmp_path):
    result = invoke_validator(tmp_path, run_engine())

    assert result.returncode == 0, result.stdout + result.stderr
    assert "RESULT: VALID" in result.stdout


def test_validator_accepts_trace_with_idle_ticks(tmp_path):
    # A single long request creates ticks with no events; the validator must
    # still allocate CPU on those idle ticks when replaying finish times.
    servers = [Server(id="s1", cpu_units_per_tick=10, mem_mb=1024, rate_limit_per_sec=2)]
    requests = [RequestSpec(request_id="r1", t=0, work_units=30, mem_mb=200)]
    events = Simulator().run(servers, requests, SimConfig(max_ticks=100000))

    result = invoke_validator(tmp_path, events, servers=servers, requests=requests)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "RESULT: VALID" in result.stdout


def test_validator_rejects_corrupted_trace(tmp_path):
    events = run_engine()
    # Shift r3's finish earlier so it finishes before its remaining work is depleted.
    corrupted = [
        event.model_copy(update={"t": 5}) if event.event == "REQUEST_FINISHED" and event.request_id == "r3" else event
        for event in events
    ]

    result = invoke_validator(tmp_path, corrupted)

    assert result.returncode == 2
    assert "RESULT: INVALID" in result.stdout
