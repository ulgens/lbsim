"""
Integration tests for the run endpoints.
"""

import asyncio

import httpx
import pytest
from app.config import Settings
from app.dependencies import get_run_lock, get_settings, get_store
from app.main import app
from app.models import Server
from app.redis_store import ServerStore
from fakeredis import aioredis


@pytest.fixture
async def setup(tmp_path):
    settings = Settings(data_dir=tmp_path)
    settings.requests_path.write_text(
        "t,request_id,work_units,mem_mb\n0,r1,20,200\n0,r2,10,100\n1,r3,15,300\n2,r4,5,100\n"
    )
    store = ServerStore(aioredis.FakeRedis(decode_responses=True))
    await store.seed([
        Server(id="s1", cpu_units_per_tick=10, mem_mb=1024, rate_limit_per_sec=2),
        Server(id="s2", cpu_units_per_tick=5, mem_mb=512, rate_limit_per_sec=1),
    ])
    lock = asyncio.Lock()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_run_lock] = lambda: lock
    yield settings
    app.dependency_overrides.clear()


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.anyio
async def test_latest_404_before_run(client, setup):
    response = await client.get("/api/runs/latest")
    assert response.status_code == 404


@pytest.mark.anyio
async def test_run_and_latest(client, setup):
    response = await client.post("/api/runs")
    assert response.status_code == 200
    body = response.json()
    assert body["event_count"] == 12
    assert body["summary"] == {"total_requests": 4, "started": 4, "finished": 4, "dropped": 0}

    response = await client.get("/api/runs/latest")
    assert response.status_code == 200
    latest = response.json()
    assert latest["event_count"] == 12
    assert latest["summary"]["finished"] == 4
    assert latest["generated_at"]
    assert latest["fingerprint"]


@pytest.mark.anyio
async def test_run_is_deterministic(client, setup):
    await client.post("/api/runs")
    first = setup.run_path.read_text()

    await client.post("/api/runs")
    second = setup.run_path.read_text()

    assert first == second


@pytest.mark.anyio
async def test_latest_events_pagination(client, setup):
    await client.post("/api/runs")

    response = await client.get("/api/runs/latest/events", params={"limit": 5, "offset": 0})
    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 12
    assert len(body["items"]) == 5

    response = await client.get("/api/runs/latest/events", params={"limit": 5, "offset": 10})
    body = response.json()
    assert len(body["items"]) == 2


@pytest.mark.anyio
async def test_download(client, setup):
    await client.post("/api/runs")

    response = await client.get("/api/runs/latest/download")

    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    assert len(response.text.strip().splitlines()) == 12
