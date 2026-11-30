"""
Server CRUD endpoints backed by Redis.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.dependencies import get_store
from app.errors import InputError
from app.models import Server
from app.redis_store import ServerStore

router = APIRouter(prefix="/servers", tags=["servers"])

StoreDep = Annotated[ServerStore, Depends(get_store)]


@router.get("", response_model=list[Server])
async def list_servers(store: StoreDep) -> list[Server]:
    """List all servers, sorted by id."""
    return await store.list()


@router.post("", response_model=Server, status_code=status.HTTP_201_CREATED)
async def create_server(payload: Server, store: StoreDep) -> Server:
    """Create a server."""
    return await store.create(payload)


@router.put("/{server_id}", response_model=Server)
async def update_server(server_id: str, payload: Server, store: StoreDep) -> Server:
    """Fully replace an existing server."""
    if payload.id != server_id:
        raise InputError(f"Body id '{payload.id}' does not match path id '{server_id}'")
    return await store.update(server_id, payload)


@router.delete("/{server_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_server(server_id: str, store: StoreDep) -> None:
    """Delete a server."""
    await store.delete(server_id)
