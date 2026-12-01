"""
Tests for run history persistence and the history endpoints.
"""

import asyncio
import uuid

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
async def test_list_empty_before_any_run(client, setup):
    response = await client.get("/api/runs")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.anyio
async def test_run_persists_history(client, setup):
    response = await client.post("/api/runs")
    assert response.status_code == 200
    run_id = response.json()["id"]
    assert run_id
    assert uuid.UUID(run_id).version == 7

    response = await client.get("/api/runs")
    assert response.status_code == 200
    records = response.json()
    assert len(records) == 1
    assert records[0]["id"] == run_id
    assert records[0]["event_count"] == 12
    assert records[0]["summary"] == {"total_requests": 4, "started": 4, "finished": 4, "dropped": 0}


@pytest.mark.anyio
async def test_history_newest_first(client, setup):
    await client.post("/api/runs")
    await client.post("/api/runs")

    response = await client.get("/api/runs")
    records = response.json()
    assert len(records) == 2
    ids = [record["id"] for record in records]
    assert ids == sorted(ids, reverse=True)


@pytest.mark.anyio
async def test_get_run_and_404(client, setup):
    run_id = (await client.post("/api/runs")).json()["id"]

    response = await client.get(f"/api/runs/{run_id}")
    assert response.status_code == 200
    assert response.json()["id"] == run_id

    response = await client.get("/api/runs/20200101T000000.000000Z")
    assert response.status_code == 404

    # Path traversal must not resolve to a run.
    response = await client.get("/api/runs/..%2F..%2Fetc")
    assert response.status_code == 404


@pytest.mark.anyio
async def test_get_run_events_pagination(client, setup):
    run_id = (await client.post("/api/runs")).json()["id"]

    response = await client.get(f"/api/runs/{run_id}/events", params={"limit": 5, "offset": 0})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 12
    assert len(body["items"]) == 5

    response = await client.get(f"/api/runs/{run_id}/events", params={"limit": 5, "offset": 10})
    assert len(response.json()["items"]) == 2


@pytest.mark.anyio
async def test_get_run_download(client, setup):
    run_id = (await client.post("/api/runs")).json()["id"]

    response = await client.get(f"/api/runs/{run_id}/download")
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    assert len(response.text.strip().splitlines()) == 12


@pytest.mark.anyio
async def test_run_servers_and_requests_snapshot(client, setup):
    run_id = (await client.post("/api/runs")).json()["id"]

    response = await client.get(f"/api/runs/{run_id}/servers")
    assert response.status_code == 200
    assert [server["id"] for server in response.json()] == ["s1", "s2"]

    response = await client.get(f"/api/runs/{run_id}/requests")
    assert response.status_code == 200
    assert [request["request_id"] for request in response.json()] == ["r1", "r2", "r3", "r4"]

    response = await client.get("/api/runs/20200101T000000.000000Z/servers")
    assert response.status_code == 404
