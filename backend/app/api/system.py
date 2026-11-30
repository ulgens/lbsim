"""
System read endpoints: configuration and parsed requests.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import Settings
from app.dependencies import get_settings
from app.loaders import load_requests
from app.models import RequestSpec

router = APIRouter(tags=["system"])

SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.get("/config")
def get_config(settings: SettingsDep) -> dict[str, int | str]:
    """Tick and strategy info for the UI (no host paths)."""
    return {
        "tick_seconds": settings.tick_seconds,
        "max_ticks": settings.max_ticks,
        "strategy": settings.strategy,
    }


@router.get("/requests", response_model=list[RequestSpec])
def list_requests(settings: SettingsDep) -> list[RequestSpec]:
    """Parsed, sorted requests (read-only)."""
    return load_requests(settings.requests_path)
