"""
Tests for domain model validation.
"""

import pytest
from app.models import RequestSpec, RunEvent, Server, ServersFile, SimConfig
from pydantic import ValidationError


def test_server_valid():
    server = Server(id="s1", cpu_units_per_tick=10, mem_mb=1024, rate_limit_per_sec=2)
    assert server.id == "s1"
    assert server.cpu_units_per_tick == 10


@pytest.mark.parametrize(
    "override",
    [
        {"id": ""},
        {"cpu_units_per_tick": 0},
        {"mem_mb": -1},
        {"rate_limit_per_sec": 0},
    ],
)
def test_server_rejects_invalid(override):
    base = {"id": "s1", "cpu_units_per_tick": 10, "mem_mb": 1024, "rate_limit_per_sec": 2}
    with pytest.raises(ValidationError):
        Server(**{**base, **override})


def test_server_forbids_extra_fields():
    with pytest.raises(ValidationError):
        Server(id="s1", cpu_units_per_tick=1, mem_mb=1, rate_limit_per_sec=1, extra="nope")


def test_servers_file_rejects_duplicate_ids():
    with pytest.raises(ValidationError):
        ServersFile(
            tick_seconds=1,
            servers=[
                Server(id="s1", cpu_units_per_tick=1, mem_mb=1, rate_limit_per_sec=1),
                Server(id="s1", cpu_units_per_tick=2, mem_mb=2, rate_limit_per_sec=2),
            ],
        )


def test_request_spec_coerces_csv_strings():
    request = RequestSpec(request_id="r1", t="0", work_units="20", mem_mb="200")
    assert request.t == 0
    assert request.work_units == 20


def test_request_spec_rejects_negative_tick():
    with pytest.raises(ValidationError):
        RequestSpec(request_id="r1", t=-1, work_units=20, mem_mb=200)


def test_sim_config_is_frozen():
    config = SimConfig(tick_seconds=1, max_ticks=100)
    assert config.strategy == "fcfs-exclusive"
    with pytest.raises(ValidationError):
        config.max_ticks = 200


def test_run_event_omits_server_id():
    event = RunEvent(t=0, event="REQUEST_ARRIVED", request_id="r1")
    assert event.server_id is None
    assert event.model_dump(exclude_none=True) == {
        "t": 0,
        "event": "REQUEST_ARRIVED",
        "request_id": "r1",
    }
