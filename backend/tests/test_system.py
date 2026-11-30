"""
Tests for the system smoke endpoints (/config and /requests).
"""

import httpx
import pytest
from app.config import Settings
from app.dependencies import get_settings
from app.main import app


@pytest.fixture
def settings(tmp_path):
    settings = Settings(data_dir=tmp_path)
    app.dependency_overrides[get_settings] = lambda: settings
    yield settings
    app.dependency_overrides.clear()


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.anyio
async def test_get_config(client, settings):
    response = await client.get("/api/config")

    assert response.status_code == 200
    body = response.json()
    assert body["tick_seconds"] == 1
    assert body["max_ticks"] == 100000
    assert body["strategy"] == "fcfs-exclusive"


@pytest.mark.anyio
async def test_get_requests(client, settings):
    settings.requests_path.write_text("t,request_id,work_units,mem_mb\n2,r4,5,100\n0,r1,20,200\n0,r2,10,100\n")

    response = await client.get("/api/requests")

    assert response.status_code == 200
    assert [item["request_id"] for item in response.json()] == ["r1", "r2", "r4"]
