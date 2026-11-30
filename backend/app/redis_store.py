"""
Redis-backed storage for servers.
"""

from collections.abc import Iterable

from redis.asyncio import Redis

from app.errors import ConflictError, NotFoundError
from app.models import Server


class ServerStore:
    """CRUD for servers stored as JSON values in a single Redis hash."""

    KEY = "servers"

    def __init__(self, client: Redis) -> None:
        self._client = client

    async def list(self) -> list[Server]:
        raw = await self._client.hgetall(self.KEY)
        servers = [Server.model_validate_json(value) for value in raw.values()]
        return sorted(servers, key=lambda server: server.id)

    async def get(self, server_id: str) -> Server | None:
        raw = await self._client.hget(self.KEY, server_id)
        return Server.model_validate_json(raw) if raw is not None else None

    async def create(self, server: Server) -> Server:
        added = await self._client.hsetnx(self.KEY, server.id, server.model_dump_json())
        if not added:
            raise ConflictError(f"Server '{server.id}' already exists")
        return server

    async def update(self, server_id: str, server: Server) -> Server:
        if not await self._client.hexists(self.KEY, server_id):
            raise NotFoundError(f"Server '{server_id}' not found")
        await self._client.hset(self.KEY, server_id, server.model_dump_json())
        return server

    async def delete(self, server_id: str) -> None:
        removed = await self._client.hdel(self.KEY, server_id)
        if not removed:
            raise NotFoundError(f"Server '{server_id}' not found")

    async def seed(self, servers: Iterable[Server]) -> int:
        """Create servers that don't already exist; return how many were added."""
        added = 0
        for server in servers:
            if await self._client.hsetnx(self.KEY, server.id, server.model_dump_json()):
                added += 1
        return added
