"""
Tests for input loading (requests.csv and engine config).
"""

import pytest
from app.config import Settings
from app.errors import InputError
from app.loaders import load_config, load_requests
from app.models import RequestSpec, SimConfig


def test_load_requests_parses_and_sorts(tmp_path):
    path = tmp_path / "requests.csv"
    path.write_text("t,request_id,work_units,mem_mb\n2,r4,5,100\n0,r1,20,200\n0,r2,10,100\n")

    requests = load_requests(path)

    assert [request.request_id for request in requests] == ["r1", "r2", "r4"]
    assert all(isinstance(request, RequestSpec) for request in requests)


def test_load_requests_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "requests.csv"
    path.write_text("t,request_id,work_units,mem_mb\n0,r1,20,200\n1,r1,10,100\n")

    with pytest.raises(InputError):
        load_requests(path)


def test_load_requests_rejects_missing_column(tmp_path):
    path = tmp_path / "requests.csv"
    path.write_text("t,request_id,work_units\n0,r1,20\n")

    with pytest.raises(InputError):
        load_requests(path)


def test_load_config():
    config = load_config(Settings(max_ticks=500))

    assert isinstance(config, SimConfig)
    assert config.max_ticks == 500
    assert config.tick_seconds == 1
    assert config.strategy == "fcfs-exclusive"
