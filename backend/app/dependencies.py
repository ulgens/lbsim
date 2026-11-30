"""
FastAPI dependency providers.
"""

from fastapi import Request

from app.redis_store import ServerStore


def get_store(request: Request) -> ServerStore:
    """Return the Redis-backed server store held on application state."""
    return request.app.state.store
