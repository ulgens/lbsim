"""
Integration tests for the /servers API, backed by an in-memory fakeredis.
"""

import httpx
import pytest
from app.dependencies import get_store
from app.main import app
from app.redis_store import ServerStore
from fakeredis import aioredis
from starlette import status

SERVER = {"id": "s1", "cpu_units_per_tick": 2, "mem_mb": 1024, "rate_limit_per_sec": 10}


@pytest.fixture(autouse=True)
def override_store():
    redis = aioredis.FakeRedis(decode_responses=True)
    store = ServerStore(redis)
    app.dependency_overrides[get_store] = lambda: store
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.anyio
async def test_list_servers_empty(client):
    response = await client.get("/api/servers")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


@pytest.mark.anyio
async def test_create_and_list_servers(client):
    response = await client.post("/api/servers", json=SERVER)
    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == SERVER

    response = await client.get("/api/servers")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == [SERVER]


@pytest.mark.anyio
async def test_create_duplicate_conflict(client):
    await client.post("/api/servers", json=SERVER)
    response = await client.post("/api/servers", json=SERVER)
    assert response.status_code == status.HTTP_409_CONFLICT


@pytest.mark.anyio
async def test_create_invalid_payload(client):
    response = await client.post(
        "/api/servers",
        json={"id": "s1", "cpu_units_per_tick": 0, "mem_mb": 1024, "rate_limit_per_sec": 10},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


@pytest.mark.anyio
async def test_update_server(client):
    await client.post("/api/servers", json=SERVER)
    updated = {**SERVER, "cpu_units_per_tick": 8}
    response = await client.put("/api/servers/s1", json=updated)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == updated


@pytest.mark.anyio
async def test_update_missing_404(client):
    response = await client.put("/api/servers/nope", json={**SERVER, "id": "nope"})
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.anyio
async def test_update_id_mismatch(client):
    await client.post("/api/servers", json=SERVER)
    response = await client.put("/api/servers/s1", json={**SERVER, "id": "other"})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


@pytest.mark.anyio
async def test_delete_server(client):
    await client.post("/api/servers", json=SERVER)
    response = await client.delete("/api/servers/s1")
    assert response.status_code == status.HTTP_204_NO_CONTENT

    response = await client.get("/api/servers")
    assert response.json() == []


@pytest.mark.anyio
async def test_delete_missing_404(client):
    response = await client.delete("/api/servers/nope")
    assert response.status_code == status.HTTP_404_NOT_FOUND
