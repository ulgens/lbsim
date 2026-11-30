"""
FastAPI dependency providers.
"""

import asyncio

from fastapi import Request

from app.config import Settings
from app.redis_store import ServerStore


def get_settings(request: Request) -> Settings:
    """Return the application settings held on application state."""
    return request.app.state.settings


def get_store(request: Request) -> ServerStore:
    """Return the Redis-backed server store held on application state."""
    return request.app.state.store


def get_run_lock(request: Request) -> asyncio.Lock:
    """Return the run-serialization lock held on application state."""
    return request.app.state.run_lock
