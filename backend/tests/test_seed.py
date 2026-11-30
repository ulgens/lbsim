"""
Tests for startup server seeding from a servers seed file.
"""

import pytest
from app.loaders import load_servers_file
from app.models import Server
from app.redis_store import ServerStore
from fakeredis import aioredis

SERVER_1 = {"id": "s1", "cpu_units_per_tick": 10, "mem_mb": 1024, "rate_limit_per_sec": 2}
SERVER_2 = {"id": "s2", "cpu_units_per_tick": 5, "mem_mb": 512, "rate_limit_per_sec": 1}


@pytest.mark.anyio
async def test_seed_creates_missing_servers():
    redis = aioredis.FakeRedis(decode_responses=True)
    store = ServerStore(redis)

    added = await store.seed([Server(**SERVER_1), Server(**SERVER_2)])
    assert added == 2

    # Seeding again is idempotent: nothing new is added.
    added = await store.seed([Server(**SERVER_1), Server(**SERVER_2)])
    assert added == 0

    assert [server.id for server in await store.list()] == ["s1", "s2"]


@pytest.mark.anyio
async def test_seed_preserves_existing_servers():
    redis = aioredis.FakeRedis(decode_responses=True)
    store = ServerStore(redis)
    await store.create(Server(**SERVER_1))

    # Only the missing server (s2) is created.
    added = await store.seed([Server(**SERVER_1), Server(**SERVER_2)])
    assert added == 1
    assert [server.id for server in await store.list()] == ["s1", "s2"]


def test_load_servers_file(tmp_path):
    path = tmp_path / "servers.json"
    path.write_text(
        '{"tick_seconds": 1, "servers": ['
        '{"id": "s1", "cpu_units_per_tick": 10, "mem_mb": 1024, "rate_limit_per_sec": 2}]}'
    )

    servers_file = load_servers_file(path)

    assert servers_file is not None
    assert servers_file.tick_seconds == 1
    assert [server.id for server in servers_file.servers] == ["s1"]


def test_load_servers_file_missing_returns_none(tmp_path):
    assert load_servers_file(tmp_path / "servers.json") is None
